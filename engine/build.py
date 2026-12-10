"""Uçtan uca derleme: veri alımı → model → tahmin kaydı → site verisi.

Kullanım:
  python -m engine.build                 # günlük güncelleme (dondurulmuş hiperparametrelerle)
  python -m engine.build --evaluate      # + kronolojik sınav raporlarını yeniden üret
  python -m engine.build --select        # + hiperparametre seçimini yeniden yap (sezonda bir kez)
  python -m engine.build --offline       # ağ yok: data/raw önbelleğini kullan
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

from . import events as EV
from . import __version__
from . import backtest as B
from . import clubs as C
from . import intl as I
from .config import (CUPS, CURRENT_SEASON, INTL_CLUB, current_season, GIT_DIR, LEAGUES, REPORTS_DIR, ROOT, SITE_DATA_DIR, STATE_DIR,
                     COUNTRY_TR)
from .data import load_league
from .explain import describe
from .extras import extras, timing_shares
from .fetch import utcnow_iso
from .markets import from_joint
from .metrics import logloss
from .model import AVAIL_MODE, Fitted, Hyper, fit, joint, newcomer_flags, stoppage_estimate
from . import scorecard as SC

MODELS_DIR = ROOT / "models"
HORIZON_DAYS = 21
MAX_STALE_DAYS = 14
EVAL_SCHEMA = 3  # sınav dosyası biçimi; eski biçimdeki dosya bulunursa sınav kendiliğinden yeniden üretilir


def needs_eval(args, ev_path, data_core: str | None = None) -> bool:
    """Sınav yeniden üretilir: istenirse, dosya yoksa/eskiyse ya da son sınav yayın kapısını geçemediyse ve
    veri o günden beri değiştiyse (yeterli veri birikince sınav kendiliğinden yinelenir, haftayı beklemez)."""
    if args.evaluate or not ev_path.exists():
        return True
    try:
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
    except Exception:
        return True
    if ev.get("schema") != EVAL_SCHEMA:
        return True
    if data_core and ev.get("data_core") and ev["data_core"] != data_core:
        tm = ev.get("periods", {}).get("test", {})
        m, c = tm.get("model") or {}, tm.get("climatology") or {}
        return not (m.get("n", 0) >= 100 and c and m.get("1x2_logloss", 9) < c.get("1x2_logloss", 0))
    return False


def log(*a):
    print(*a, flush=True)


def jdump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=_np), encoding="utf-8")


def _np(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def data_signature(matches, sources=None, cutoff=None) -> str:
    """Tahminin dayandığı veri: bütün maçların tarih/saat/durum/skorları, kaynak sürümleri ve eğitim kesiti."""
    h = hashlib.sha1()
    for m in matches:
        h.update(f"{m['id']}|{m['date']}|{m.get('time')}|{m['hg']}-{m['ag']}|{m.get('hthg')}-{m.get('htag')}|"
                 f"{m.get('source')}|{m.get('avail')};".encode())
    for src in sources or []:
        h.update(f"{src.get('source')}@{src.get('source_commit') or src.get('revid') or src.get('source_updated_at')};".encode())
    if cutoff:
        h.update(str(cutoff).encode())
    return h.hexdigest()[:12]


def kickoff_utc(m, tz: str) -> str | None:
    """Gerçek başlama zamanı; saat kaynakta yoksa None (uydurulmaz)."""
    if not m.get("time"):
        return None
    d = datetime.fromisoformat(f"{m['date']}T{m['time']}").replace(tzinfo=ZoneInfo(tz))
    return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def kickoff_guard_utc(m, tz: str) -> str:
    """Tahmin kaydı için güvenli son an. Saat bilinmiyorsa (fikstür yalnızca hafta tarihini
    veriyorsa) maç o haftanın erken günlerinde oynanabilir: tarih − 3 gün 00:00 yerel."""
    if m.get("time"):
        return kickoff_utc(m, tz)
    d = datetime.fromisoformat(m["date"]) - timedelta(days=3)
    return d.replace(tzinfo=ZoneInfo(tz)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------- seçim / sınav

def select(league, matches) -> dict:
    log(f"[{league}] hiperparametre seçimi (dönem {B.PERIODS['select']})…")
    best, table = B.select_hyper(matches, log=log)
    card = {"league": league, "engine_version": __version__, "selected_at": utcnow_iso(),
            "periods": B.PERIODS, "hyper": best.__dict__, "hyper_key": best.key(),
            "criterion": "1X2 log loss + skor log loss + 2,5 alt/üst log loss (seçim dönemi)",
            "grid_top": table[:15], "dc_check": [r for r in table if "dc=1" in r["hyper"]]}
    jdump(MODELS_DIR / f"{league}.json", card)
    return card


def _crit_vec(recs):
    """Seçim ölçütünün maç başı bileşenleri: 1X2 + skor + 2,5 Ü/A log loss."""
    out = []
    for r in recs:
        y = B._y(r["hg"], r["ag"])
        o = (r["hg"] + r["ag"]) > 2.5
        out.append(-np.log(max(1e-12, r["p"][y])) - np.log(max(1e-12, r["p_score"]))
                   - np.log(max(1e-12, r["ou25"] if o else 1 - r["ou25"])))
    return np.array(out)


def challenge(league, matches, hyper: Hyper, champ_recs, card) -> dict:
    """Şampiyon/rakip: seçim tablosunda farklı harmanlı (α) en iyi aday, kalibrasyon döneminde aynı maçlarda
    karşılaştırılır. Rakip, ölçütte ortalama 0,005'ten fazla ve haftalık blok bootstrap %90 aralığının üst
    sınırı sıfırın altında kalacak biçimde daha iyiyse şampiyon olur (son sınav dönemi seçimde kullanılmaz)."""
    cands = [r for r in card.get("grid_top", []) if r["hyper"] != hyper.key()
             and Hyper.from_key(r["hyper"]).alpha != hyper.alpha]
    if not cands or not champ_recs:
        return {"challenger": None, "promoted": False, "reason": "aday yok"}
    ch = Hyper.from_key(cands[0]["hyper"], hyper.window_days)
    a, b = B.PERIODS["calib"]
    ch_recs = B.walk_forward(matches, a, b, [ch])[ch.key()]
    cm = {r["id"]: r for r in champ_recs}
    pairs = [(cm[r["id"]], r) for r in ch_recs if r["id"] in cm]
    if len(pairs) < 100:
        return {"challenger": ch.key(), "promoted": False, "reason": "ortak maç az"}
    d = _crit_vec([y for _, y in pairs]) - _crit_vec([x for x, _ in pairs])
    wk = np.array([date.fromisoformat(x["date"]).isocalendar()[:2] for x, _ in pairs])
    wks = sorted({tuple(w) for w in wk})
    idx = {w: np.where((wk[:, 0] == w[0]) & (wk[:, 1] == w[1]))[0] for w in wks}
    rng = np.random.default_rng(11)
    boots = [d[np.concatenate([idx[wks[k]] for k in rng.integers(0, len(wks), len(wks))])].mean() for _ in range(500)]
    hi = float(np.quantile(boots, 0.95))
    res = {"challenger": ch.key(), "champion": hyper.key(), "n": len(pairs), "mean_diff": round(float(d.mean()), 4),
           "ci90_hi": round(hi, 4), "checked_at": utcnow_iso()}
    res["promoted"] = bool(d.mean() < -0.005 and hi < 0)
    if res["promoted"]:
        card.setdefault("history", []).append({"at": utcnow_iso(), "from": hyper.key(), "to": ch.key(),
                                               "calib_diff": res["mean_diff"], "ci90_hi": res["ci90_hi"]})
        card["hyper"], card["hyper_key"] = ch.__dict__, ch.key()
        card["selected_at"] = utcnow_iso()
        jdump(MODELS_DIR / f"{league}.json", card)
        log(f"[{league}] rakip şampiyon oldu: {ch.key()} (fark {res['mean_diff']})")
    return res


def evaluate(league, matches, hyper: Hyper) -> dict:
    log(f"[{league}] kronolojik sınav…")
    out = {"league": league, "hyper": hyper.key(), "generated_at": utcnow_iso(), "periods": {}}
    test_recs = None
    for per in ("calib", "test"):
        a, b = B.PERIODS[per]
        recs = B.walk_forward(matches, a, b, [hyper])[hyper.key()]
        bl = B.baseline_records(matches, a, b)
        alpha0 = Hyper(**{**hyper.__dict__, "alpha": 0.0})
        p_only = B.walk_forward(matches, a, b, [alpha0])[alpha0.key()] if hyper.alpha > 0 else recs
        out["periods"][per] = {
            "range": [a, b or "bugün"],
            "model": B.score_records(recs),
            "poisson_only": B.score_records(p_only),
            "elo": B.score_records(bl["elo"]),
            "climatology": B.score_records(bl["climatology"]),
            "calibration": B.calibration(recs),
            "date_approx_share": round(float(np.mean([r["date_approx"] for r in recs])), 3) if recs else None,
            "leakage_check": {"max_train_date_lt_block_start": all(r["train_max"] < r["date"] for r in recs),
                              "n": len(recs)},
        }
        out["periods"][per]["scorecard"] = SC.scorecard(recs, matches, a)
        if per == "calib":
            out["temperature"] = _temperature(recs)
            out["_calib_recs"] = recs
        else:
            test_recs = recs
            out["temperature"]["test_effect"] = _temp_effect(recs, out["temperature"]["T"])
    # duyarlılık sınavı: tarihi yaklaşık sonuçların maç günü bilindiği (eski, iyimser) varsayımla
    a, b = B.PERIODS["test"]
    if any(m.get("avail") for m in matches):
        AVAIL_MODE["mode"] = "date"
        try:
            rs = B.walk_forward(matches, a, b, [hyper])[hyper.key()]
        finally:
            AVAIL_MODE["mode"] = "strict"
        out["sensitivity"] = {"rule": "Wikipedia'dan tamamlanan sonuçlar maç günü biliniyormuş gibi (iyimser)",
                              "model": B.score_records(rs)}
    out["availability_rule"] = ("Ana sınav: tarihi yaklaşık sonuçlar yalnızca sistemin ilk gördüğü günden ya da "
                                "sezon sonundan (hangisi önceyse) sonra eğitime girer.")
    # canlı (tarihsel yeniden oynatma) sınavı
    out["live"] = {per: B.live_eval(matches, hyper, *B.PERIODS[per]) for per in ("calib", "test")}
    out["live_minutes_test_cur_season"] = B.live_eval(matches, hyper, f"{CURRENT_SEASON[:4]}-07-01", None)
    out["coverage"] = _coverage(matches)
    return out, test_recs


def _temperature(recs) -> dict:
    """1X2 için sıcaklık ölçekleme kalibrasyon dönemi kazancı (bilgi amaçlı)."""
    P = np.array([r["p"] for r in recs])
    y = np.array([B._y(r["hg"], r["ag"]) for r in recs])
    best_T, best = 1.0, logloss(P[np.arange(len(y)), y])
    base = best
    for T in np.linspace(0.6, 1.6, 51):
        Q = P ** T
        Q /= Q.sum(1, keepdims=True)
        v = logloss(Q[np.arange(len(y)), y])
        if v < best:
            best, best_T = v, float(T)
    return {"T": round(best_T, 3), "calib_logloss_before": round(base, 4), "calib_logloss_after": round(best, 4),
            "applied": False,
            "reason": "Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar."}


def _temp_effect(recs, T) -> dict:
    P = np.array([r["p"] for r in recs])
    y = np.array([B._y(r["hg"], r["ag"]) for r in recs])
    Q = P ** T
    Q /= Q.sum(1, keepdims=True)
    return {"test_logloss_before": round(logloss(P[np.arange(len(y)), y]), 4),
            "test_logloss_after": round(logloss(Q[np.arange(len(y)), y]), 4)}


def _coverage(matches) -> dict:
    played = [m for m in matches if m["hg"] is not None and not m.get("awarded")]
    return {"played_matches": len(played), "seasons": sorted({m["season"] for m in matches}),
            "ht_share": round(np.mean([m.get("hthg") is not None for m in played]), 3),
            "goal_minutes": sum(bool(m.get("goals")) for m in played)}


# ---------------------------------------------------------------- tahmin

def standings(matches, season):
    t = defaultdict(lambda: {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0, "form": []})
    for m in sorted((m for m in matches if m["season"] == season and m["hg"] is not None), key=lambda m: m["date"]):
        for side, gf, ga in (("home", m["hg"], m["ag"]), ("away", m["ag"], m["hg"])):
            r = t[m[f"{side}_name"]]
            r["p"] += 1
            r["gf"] += gf
            r["ga"] += ga
            res = "G" if gf > ga else ("B" if gf == ga else "M")
            r["w" if res == "G" else ("d" if res == "B" else "l")] += 1
            r["pts"] += 3 if res == "G" else (1 if res == "B" else 0)
            r["form"].append(res)
    rows = [{"team": k, **v, "form": "".join(v["form"][-5:])} for k, v in t.items()]
    rows.sort(key=lambda r: (-r["pts"], -(r["gf"] - r["ga"]), -r["gf"], r["team"]))
    return rows


def predict_fixtures(league, matches, fm: Fitted, hyper: Hyper, today: date, now_utc: str, model_version: str,
                     timing=None, pen=None):
    flags = newcomer_flags(matches)
    cs = current_season(league, today)
    cur = [m for m in matches if m["season"] == cs]
    table = {r["team"]: r for r in standings(matches, cs)}
    teams_cur = sorted({m["home"] for m in cur} | {m["away"] for m in cur})
    elo_sorted = sorted(teams_cur, key=lambda t: -fm.elo.get(t, 0))
    elo_rank = {t: k + 1 for k, t in enumerate(elo_sorted)}
    up = [m for m in cur if m["hg"] is None and today <= date.fromisoformat(m["date"]) <= today + timedelta(days=HORIZON_DAYS)]
    unresolved = [m for m in cur if m["hg"] is None and date.fromisoformat(m["date"]) < today]
    out = []
    for m in up + unresolved:
        hn = flags.get((m["season"], m["home"]), False)
        an = flags.get((m["season"], m["away"]), False)
        lh, la = fm.rates(m["home"], m["away"], hn, an)
        J = joint(lh, la, fm.half, fm.rho if hyper.dc else 0.0)
        mk = from_joint(J)
        mk["extras"] = extras(lh, la, fm.half, J, timing, pen)
        ctx = {"elo_rank": (elo_rank.get(m["home"]), elo_rank.get(m["away"]), len(teams_cur)),
               "form": (table.get(m["home_name"], {}).get("form", ""), table.get(m["away_name"], {}).get("form", "")),
               "newcomer": (hn, an)}
        status = "upcoming" if m in up else "unresolved"
        out.append({
            "id": m["id"], "status": status, "date": m["date"], "time": m.get("time"), "round": m.get("round"),
            "kickoff_utc": kickoff_utc(m, LEAGUES[league]["tz"]), "time_known": bool(m.get("time")),
            "time_source": m.get("time_source"),
            "log_guard_utc": kickoff_guard_utc(m, LEAGUES[league]["tz"]), "home": m["home_name"], "away": m["away_name"],
            "lh": round(lh, 4), "la": round(la, 4), "markets": mk,
            "explain": describe(m["home_name"], m["away_name"], mk, ctx),
            "elo": [round(fm.elo.get(m["home"], 0)), round(fm.elo.get(m["away"], 0))],
            "model_version": model_version, "predicted_at": now_utc,
        })
    out.sort(key=lambda r: (r["status"] != "upcoming", r["kickoff_utc"] or r["log_guard_utc"], r["id"]))
    return out


# ---------------------------------------------------------------- tahmin kaydı (sonuçtan önce)

def log_predictions(league, preds, now_utc, data_sig) -> int:
    """Maç başlamadan önce yapılan tahminleri ekleme-yalnız kayda yazar."""
    path = STATE_DIR / f"predictions_{league}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            seen.add((r["id"], r["model_version"], r["data_sig"]))
    n = 0
    with path.open("a", encoding="utf-8") as f:
        for p in preds:
            # tahmin (veri alımı + model eğitimi sonrası) olası başlama anından önce olmalı
            if p["status"] != "upcoming" or p["log_guard_utc"] <= max(now_utc, p["predicted_at"]):
                continue
            key = (p["id"], p["model_version"], data_sig)
            if key in seen:
                continue
            mk = p["markets"]
            f.write(json.dumps({"id": p["id"], "logged_at": now_utc, "predicted_at": p["predicted_at"],
                                "kickoff_utc": p["kickoff_utc"], "log_guard_utc": p["log_guard_utc"],
                                "model_version": p["model_version"], "data_sig": data_sig,
                                "home": p["home"], "away": p["away"], "lh": p["lh"], "la": p["la"],
                                "half": p.get("half"), "rho": p.get("rho", 0.0),
                                "p1x2": [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]],
                                "ou15": mk["ou"]["1.5"]["over"], "ou25": mk["ou"]["2.5"]["over"],
                                "ou35": mk["ou"]["3.5"]["over"], "btts": mk["btts"]["yes"],
                                "ht1x2": [mk["ht_1x2"]["H"], mk["ht_1x2"]["D"], mk["ht_1x2"]["A"]],
                                "ev": EV.ledger_entry(mk.get("events"))},
                               ensure_ascii=False) + "\n")
            n += 1
    return n


def prospective_eval(league, matches) -> dict:
    """Kayıtlı (sonuçtan önce yapılmış) tahminlerin gerçekleşen sonuçlarla karşılaştırması: kayıtlı bütün pazarlar."""
    from .scorecard import prospective_summary
    path = STATE_DIR / f"predictions_{league}.jsonl"
    if not path.exists():
        return {"logged": 0, "resolved": 0}
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return prospective_summary(rows, matches)


def track_first_seen(league, matches, now_utc) -> dict:
    """Sonucun sistem tarafından ilk görüldüğü zaman (olay zamanından ayrı tutulur)."""
    path = STATE_DIR / f"first_seen_{league}.json"
    fs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    new = 0
    for m in matches:
        if m["hg"] is not None and m["id"] not in fs:
            fs[m["id"]] = {"seen": now_utc, "score": f"{m['hg']}-{m['ag']}", "source": m["source"]}
            new += 1
        elif m["hg"] is not None and fs[m["id"]]["score"] != f"{m['hg']}-{m['ag']}":
            # kaynak sonucu düzeltti (ör. hükmen, VAR sonrası yanlış giriş): iz bırak
            fs[m["id"]].setdefault("corrections", []).append({"at": now_utc, "from": fs[m["id"]]["score"],
                                                               "to": f"{m['hg']}-{m['ag']}"})
            fs[m["id"]]["score"] = f"{m['hg']}-{m['ag']}"
    jdump(path, fs)
    return {"new_results_seen": new, "tracked": len(fs)}


# ---------------------------------------------------------------- ana akış

def light(p, comp, comp_name, country, kind):
    """Maç listesi için hafif satır."""
    mk = p.get("markets")
    return {"id": p["id"], "comp": comp, "comp_name": comp_name, "country": country, "kind": kind,
            "date": p["date"], "time": p.get("time"), "kickoff_utc": p.get("kickoff_utc"), "status": p["status"],
            "home": p["home"], "away": p["away"], "round": p.get("round"),
            "p": [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]] if mk else None,
            "insufficient": p.get("insufficient")}


def _today(tz, args):
    return datetime.now(ZoneInfo(tz)).date() if not args.today else date.fromisoformat(args.today)


def build_league(lg, matches, qrep, args, now_utc, timing, pen, evm=None) -> tuple[dict, list]:
    cfg = LEAGUES[lg]
    today = _today(cfg["tz"], args)
    sig = data_signature(matches, qrep["sources"], today)
    card_path = MODELS_DIR / f"{lg}.json"
    card = select(lg, matches) if (args.select or not card_path.exists()) else json.loads(card_path.read_text(encoding="utf-8"))
    hyper = Hyper(**card["hyper"])
    model_version = f"{__version__}|{card['hyper_key']}|{card['selected_at'][:10]}"
    ev_path = SITE_DATA_DIR / f"eval_{lg}.json"
    core = data_signature(matches)
    if needs_eval(args, ev_path, core):
        ev, test_recs = evaluate(lg, matches, hyper)
        ev["data_core"] = core
        champ_calib = ev.pop("_calib_recs", None)
        ch = challenge(lg, matches, hyper, champ_calib, card) if args.evaluate else {"promoted": False}
        if ch.get("promoted"):
            hyper = Hyper(**card["hyper"])
            model_version = f"{__version__}|{card['hyper_key']}|{card['selected_at'][:10]}"
            ev, test_recs = evaluate(lg, matches, hyper)
            ev.pop("_calib_recs", None)
        ev["challenger"] = ch
        ev["history"] = card.get("history", [])
        ev["data_quality"] = qrep
        ev["selection"] = {k: card[k] for k in ("selected_at", "hyper_key", "criterion", "grid_top", "dc_check", "periods")}
        jdump(ev_path, ev | {"schema": EVAL_SCHEMA})
        jdump(SITE_DATA_DIR / f"backtest_{lg}.json", [{k: r.get(k) for k in ("id", "date", "home", "away", "hg", "ag", "hthg", "htag", "lh", "la", "half", "rho", "p", "ou25", "btts", "cutoff", "date_approx")} for r in test_recs])
        write_report_md(lg, ev)
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    # yayın kapısı: model son sınavda frekans temel modelini 1X2 log loss'ta geçmeli
    tm = ev["periods"]["test"]
    gate_ok = tm["model"]["n"] >= 100 and tm["model"]["1x2_logloss"] < tm["climatology"]["1x2_logloss"]
    cs = current_season(lg, today)
    cur = qrep["seasons"].get(cs, {})
    last_res = cur.get("last_result_date")
    stale_days = (today - date.fromisoformat(last_res)).days if last_res else None
    # veri tazeliği kapısı: son sonuç 14 günden eskiyse tahmin yayımlanmaz ve kayda alınmaz
    fresh_ok = stale_days is not None and stale_days <= MAX_STALE_DAYS
    fm = fit(matches, today, hyper, newcomer_flags(matches))
    rho = fm.rho if hyper.dc else 0.0
    stop = stoppage_estimate(matches, today)
    pred_at = utcnow_iso()  # veri alımı ve model eğitimi bittikten sonra
    preds = predict_fixtures(lg, matches, fm, hyper, today, pred_at, model_version, timing, pen)
    for p in preds:
        p["half"], p["rho"] = None, rho
        if evm and p.get("markets"):
            x = EV.for_fixture(evm, p["home"], p["away"])
            if x:
                p["markets"]["events"] = x
    n_logged = log_predictions(lg, [dict(p, half=B._half_round(fm.half)) for p in preds], utcnow_iso(), sig) if (gate_ok and fresh_ok) else 0
    for p in preds:
        p.pop("half", None), p.pop("rho", None)
    fseen = track_first_seen(lg, matches, now_utc)
    bt = {r["id"]: r for r in json.loads((SITE_DATA_DIR / f"backtest_{lg}.json").read_text(encoding="utf-8"))}
    replay = []
    for m in matches:
        if m.get("goals") is not None and m.get("hthg") is not None and m["id"] in bt and bt[m["id"]].get("half"):
            r = bt[m["id"]]
            replay.append({"id": m["id"], "date": m["date"], "home": m["home_name"], "away": m["away_name"],
                           "hg": m["hg"], "ag": m["ag"], "hthg": m["hthg"], "htag": m["htag"],
                           "goals": [{"min": g["min"], "extra": g["extra"], "team": g["team"]} for g in m["goals"]],
                           "lh": r["lh"], "la": r["la"], "half": r["half"], "rho": r.get("rho") or 0.0,
                           "cutoff": r["cutoff"]})
    recent = sorted((r for r in bt.values() if r["date"] >= (today - timedelta(days=28)).isoformat()),
                    key=lambda r: r["date"], reverse=True)
    status = ("ok" if fresh_ok else "stale") if gate_ok else "gate_failed"
    # yayında olmayan ligde maçlar listelenir, tahmin yerine veri durumu gösterilir
    why = (f"Veri eski: bu ligin son sonucu {last_res or 'yok'}" + (f" ({stale_days} gün önce)" if stale_days is not None else "")
           + ". Güncel sonuçlar gelene kadar tahmin gösterilmiyor." if status == "stale" else
           f"Sınav yetersiz: model son sınavda ({tm['model']['n']} maç) yayın koşulunu sağlamadı "
           "(en az 100 maç ve lig frekansından iyi olmak). Veri değiştikçe sınav kendiliğinden yinelenir.")
    held = [{k: p.get(k) for k in ("id", "status", "date", "time", "round", "kickoff_utc", "time_known", "home", "away")}
            | {"insufficient": why} for p in preds if p["status"] == "upcoming"] if status != "ok" else []
    payload = {
        "league": lg, "kind": "league", "name": cfg["name"], "country": cfg["country"], "tier": cfg["tier"],
        "generated_at": now_utc, "today": today.isoformat(), "status": status,
        "model_version": model_version, "hyper": card["hyper"], "data_sig": sig,
        "half": fm.half, "rho": rho, "stop": stop, "trained_until": fm.trained_until,
        "n_train": fm.n_train, "fixtures": preds if status == "ok" else held, "standings": standings(matches, cs),
        "recent_backtest": recent[:40], "replay": replay[-400:],
        "timing": timing, "pen_share": pen,
        "freshness": {"last_result_date": last_res, "stale_days": stale_days,
                      "sources": qrep["sources"], "season_report": cur, "errors": qrep["errors"],
                      "quality": qrep.get("quality")},
        "prospective": prospective_eval(lg, matches), "first_seen": fseen,
        "events_eval": ev_summary(evm),
        "gate": {"ok": gate_ok, "rule": "Son sınavda en az 100 maç ve 1X2 log loss < lig frekansı",
                 "fresh_ok": fresh_ok, "fresh_rule": f"Son sonuç en fazla {MAX_STALE_DAYS} gün önce"},
    }
    jdump(SITE_DATA_DIR / f"league_{lg}.json", payload)
    row = {"id": lg, "kind": "league", "name": cfg["name"], "country": cfg["country"], "tier": cfg["tier"],
           "status": status, "fixtures": sum(p["status"] == "upcoming" for p in preds) if status == "ok" else 0,
           "last_result_date": last_res, "stale_days": stale_days,
           "test_logloss": tm["model"]["1x2_logloss"], "clim_logloss": tm["climatology"]["1x2_logloss"],
           "test_n": tm["model"]["n"], "errors": qrep["errors"],
           "quality_issues": (qrep.get("quality") or {}).get("issues", []),
           "missing_result_share": (qrep.get("quality") or {}).get("missing_result_share"),
           "events": ev_summary(evm)}
    log(f"[{lg}] {status}: {len(preds)} fikstür, {n_logged} yeni kayıt, son sonuç {last_res}")
    lights = ([light(p, lg, cfg["name"], cfg["country"], "league") for p in preds if p["status"] == "upcoming"] if status == "ok"
              else [light(p, lg, cfg["name"], cfg["country"], "league") for p in held])
    return row, lights


MAX_CACHE_DAYS = 3


def ev_summary(evm):
    """Korner/kart/penaltı/duran top sınav özeti (site için)."""
    if not evm:
        return None
    return {"categories": evm["summary"]["categories"], "base_recent": evm["summary"].get("base_recent"),
            "leakage_check": evm["summary"]["leakage_check"], "source": evm["source"], "data_age_days": evm["data_age_days"]}


def build_events(today, offline) -> dict:
    out = {}
    for comp in EV.ASSETS:
        try:
            out[comp] = EV.build(comp, today, offline)
            c = out[comp]["summary"]["categories"]
            log(f"[olaylar {comp}] {out[comp]['source']['matches']} maç (son {out[comp]['source']['last_match']}), "
                f"sınavı geçen: {sorted(k for k, v in c.items() if v['pass'])}")
        except Exception as e:  # kaynak kesintisi: bu yarışmada olay tahmini yapılmaz
            log(f"[olaylar {comp}] VERİ ALINAMADI: {e}")
    return out


def cached_league(lg, today: date, now_utc: str, reason: str) -> tuple[dict, list]:
    """Kaynak/derleme kesintisi: son sağlıklı lig çıktısı korunur. Çıktı MAX_CACHE_DAYS günden eskiyse ya da
    yoksa tahmin yayımlanmaz. Geçmiş tarihli fikstürler çıkarılır; sayfada kesinti notu gösterilir."""
    cfg = LEAGUES[lg]
    base = {"id": lg, "kind": "league", "name": cfg["name"], "country": cfg["country"], "tier": cfg["tier"],
            "status": "outage", "reason": reason[:300]}
    path = SITE_DATA_DIR / f"league_{lg}.json"
    if not path.exists():
        return base, []
    try:
        pl = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return base, []
    prev = (pl.get("outage") or {}).get("last_ok_at") or pl.get("generated_at", "")
    age = (datetime.fromisoformat(now_utc.replace("Z", "+00:00")) - datetime.fromisoformat(prev.replace("Z", "+00:00"))).days if prev else 999
    keep = pl.get("status") == "ok" and age <= MAX_CACHE_DAYS
    pl["fixtures"] = [f for f in pl.get("fixtures", []) if keep and f["status"] == "upcoming" and f["date"] >= today.isoformat()]
    pl["outage"] = {"reason": reason[:300], "at": now_utc, "last_ok_at": prev, "age_days": age, "fixtures_kept": keep}
    if not keep and pl.get("status") == "ok":
        pl["status"] = "outage"
    jdump(path, pl)
    row = dict(base, status=pl["status"] if keep else "outage", cached=True, last_ok_at=prev,
               fixtures=len(pl["fixtures"]), last_result_date=pl.get("freshness", {}).get("last_result_date"))
    lights = [light(f, lg, cfg["name"], cfg["country"], "league") for f in pl["fixtures"]]
    return row, lights


def club_gid_matches(leagues_data) -> list[dict]:
    out = []
    for lg, (ms, _) in leagues_data.items():
        c = LEAGUES[lg]["country"]
        for m in ms:
            m["home_gid"], m["away_gid"] = f"{c}:{m['home']}", f"{c}:{m['away']}"
            m["league"] = lg
            out.append(m)
    return out


def _guard(m, tz):
    return kickoff_guard_utc(m, tz) if m.get("date") else None


def build_cups(leagues_data, args, now_utc, timing, pen_hint, evs=None) -> tuple[list, list, dict]:
    """Avrupa kupaları + yerel kupalar: küresel kulüp modeli."""
    res = C.Resolver(leagues_data)
    euro, s1 = C.european_matches(res, args.offline)
    dom, s2 = C.domestic_cups(res, args.offline)
    # kıta turnuvalarında iki takımı da tanınmayan maçlar modele girmez (yalnızca listelenir)
    known = lambda m: not (m["comp"] in INTL_CLUB and m["home_gid"].startswith("x:") and m["away_gid"].startswith("x:"))
    allm = club_gid_matches(leagues_data) + [m for m in euro + dom if known(m)]
    rt = C.run_ratings(allm)
    played = [m for m in allm if m["hg"] is not None and not m.get("awarded") and "_d" in m]
    played.sort(key=lambda m: (m["date"], m["id"]))
    today = _today("Europe/Istanbul", args)
    ev_path = SITE_DATA_DIR / "eval_cups.json"
    if needs_eval(args, ev_path):
        ev = {"generated_at": now_utc, "periods": {}}
        test_recs = []
        for per in ("calib", "test"):
            a, b = B.PERIODS[per]
            r, recs = C.backtest(played, a, b)
            ev["periods"][per] = r | {"range": [a, b or "bugün"],
                                      "scorecard": SC.scorecard(recs, [m for m in played if m.get("cup")], a)}
            if per == "test":
                test_recs = recs
        ev["sources"] = s1 + s2
        jdump(ev_path, ev | {"schema": EVAL_SCHEMA})
        jdump(SITE_DATA_DIR / "backtest_cups.json", [{k: r[k] for k in ("id", "date", "home", "away", "hg", "ag", "lh", "la", "p", "ou25", "btts", "comp")} for r in test_recs])
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    tm = ev["periods"]["test"]
    gate_ok = bool(tm["climatology"]) and tm["model"]["n"] >= 100 and tm["model"]["1x2_logloss"] < tm["climatology"]["1x2_logloss"]
    gm = C.fit_goal_model(played, today)
    pen = C.pen_share(played) or pen_hint
    model_version = f"{__version__}|kulup-reyting|K{C.K_TEAM:g}/{C.K_LEAGUE:g}"
    names = {m["home_gid"]: m["home_name"] for m in euro + dom} | {m["away_gid"]: m["away_name"] for m in euro + dom}
    names |= res.names
    preds_by = defaultdict(list)
    for m in euro + dom:
        if m["hg"] is not None or m.get("aet") and m["hg"] is None and m["date"] < today.isoformat():
            continue
        if not (today <= date.fromisoformat(m["date"]) <= today + timedelta(days=HORIZON_DAYS)):
            continue
        cfg = CUPS[m["comp"]]
        d, st = C.pre_state(rt, m, today.isoformat())
        rec = {"id": m["id"], "status": "upcoming", "date": m["date"], "time": m.get("time"), "round": m.get("round"),
               "kickoff_utc": kickoff_utc(m, cfg["tz"]), "time_known": bool(m.get("time")),
               "log_guard_utc": kickoff_guard_utc(m, cfg["tz"]),
               "home": names.get(m["home_gid"], m["home_name"]), "away": names.get(m["away_gid"], m["away_name"]),
               "model_version": model_version, "predicted_at": now_utc}
        weak = [n for n, side in ((rec["home"], "home"), (rec["away"], "away")) if st[side][1] < C.MIN_RECENT]
        if d is None or weak:
            rec["insufficient"] = ("Veri yetersiz: " + ", ".join(weak) +
                                   f" için son 365 günde kapsadığımız liglerde/kupalarda en az {C.MIN_RECENT} maç yok.")
        elif not gate_ok:
            rec["insufficient"] = "Kupa modeli son sınavda frekans modelini geçemedi; tahmin yayımlanmıyor."
        else:
            lh, la = gm.rates(d)
            J = joint(lh, la, gm.half)
            mk = from_joint(J)
            mk["extras"] = extras(lh, la, gm.half, J, timing, pen)
            x = EV.for_fixture((evs or {}).get(m["comp"]), rec["home"], rec["away"])
            if x:
                mk["events"] = x
            hp, ap = rt.pool.get(m["home_gid"]), rt.pool.get(m["away_gid"])
            ctx = {"cup": {"Rh": st["home"][0], "Ra": st["away"][0],
                           "lh_name": LEAGUES[hp]["name"] if hp in LEAGUES else None,
                           "la_name": LEAGUES[ap]["name"] if ap in LEAGUES else None}}
            rec.update({"lh": round(lh, 4), "la": round(la, 4), "markets": mk,
                        "explain": describe(rec["home"], rec["away"], mk, ctx),
                        "R": [round(st["home"][0]), round(st["away"][0])]})
        preds_by[m["comp"]].append(rec)
    rows, lights = [], []
    allp = []
    for comp, cfg in CUPS.items():
        ps = sorted(preds_by.get(comp, []), key=lambda r: (r["kickoff_utc"] or "", r["id"]))
        allp += ps
        lights += [light(p, comp, cfg["name"], cfg["country"], "cup") for p in ps]
        comp_ms = [m for m in euro + dom if m["comp"] == comp]
        rows.append({"id": comp, "kind": "cup", "name": cfg["name"], "country": cfg["country"],
                     "status": ("ok" if gate_ok else "gate_failed") if comp_ms else "no_data",
                     "fixtures": sum(1 for p in ps if not p.get("insufficient")),
                     "fixtures_insufficient": sum(1 for p in ps if p.get("insufficient")),
                     "last_result_date": max((m["date"] for m in comp_ms if m["hg"] is not None), default=None),
                     "known_matches": len(comp_ms)})
    sig = hashlib.sha1(json.dumps([[m["id"], m["hg"], m["ag"]] for m in played if m.get("cup")]).encode()).hexdigest()[:12]
    n_logged = log_predictions("cups", [p for p in allp if "markets" in p], now_utc, sig) if gate_ok else 0
    teams = C.team_table(rt, res, names, today.isoformat())
    payload = {"kind": "cups", "generated_at": now_utc, "today": today.isoformat(), "model_version": model_version,
               "gate": {"ok": gate_ok, "rule": "Son sınavda en az 100 kupa maçı ve 1X2 log loss < kupa maçları frekansı"},
               "coef": gm.coef, "half": gm.half, "hfa": C.HFA, "timing": timing, "pen_share": pen,
               "n_train": gm.n, "fixtures": allp, "teams": teams,
               "leagues_rating": {k: round(v, 1) for k, v in sorted(rt.L.items(), key=lambda x: -x[1]) if k in LEAGUES},
               "prospective": prospective_eval("cups", played),
               "events_eval": {k: ev_summary(v) for k, v in (evs or {}).items() if k in EV.UEFA}}
    jdump(SITE_DATA_DIR / "cups.json", payload)
    log(f"[kupalar] {'ok' if gate_ok else 'kapı geçilemedi'}: {len(allp)} maç ({sum('markets' in p for p in allp)} tahminli), {n_logged} yeni kayıt, {len(teams)} takım")
    return rows, lights, {"played": played}


def build_intl(args, now_utc, women: bool = False) -> tuple[dict, list]:
    cid = "intl_w" if women else "intl"
    cname = "Kadın millî takım maçları" if women else "Millî takım maçları"
    matches, _, meta = I.load(args.offline, women)
    R, hist = I.run_elo(matches)
    played = [m for m in matches if m["hg"] is not None and "_d" in m]
    today = _today("Europe/Istanbul", args)
    ev_path = SITE_DATA_DIR / f"eval_{cid}.json"
    if needs_eval(args, ev_path):
        ev = {"generated_at": now_utc, "periods": {}, "source": meta}
        for per in ("calib", "test"):
            a, b = B.PERIODS[per]
            r, recs = I.backtest(played, a, b)
            ev["periods"][per] = r | {"range": [a, b or "bugün"], "scorecard": SC.scorecard(recs, played, a)}
        jdump(ev_path, ev | {"schema": EVAL_SCHEMA})
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    tm = ev["periods"]["test"]
    gate_ok = bool(tm["climatology"]) and tm["model"]["n"] >= 100 and tm["model"]["1x2_logloss"] < tm["climatology"]["1x2_logloss"]
    gm = I.fit_goal_model(played, today)
    timing = timing_shares([m for m in played if m["date"] >= "2010-01-01"])
    tsh = timing["shares"] if timing else None
    model_version = f"{__version__}|{'kadin-' if women else ''}milli-elo"
    preds = []
    lo = (today - timedelta(days=1461)).isoformat()
    for m in matches:
        if m["hg"] is not None or not (today <= date.fromisoformat(m["date"]) <= today + timedelta(days=HORIZON_DAYS)):
            continue
        rec = {"id": m["id"], "status": "upcoming", "date": m["date"], "time": None, "round": I.tournament_tr(m["tournament"]),
               "kickoff_utc": None, "time_known": False, "log_guard_utc": kickoff_guard_utc(m, "UTC"),
               "home": I.tr_name(m["home"]), "away": I.tr_name(m["away"]), "model_version": model_version, "predicted_at": now_utc}
        nh = sum(1 for x in hist.get(m["home"], []) if x >= lo)
        na = sum(1 for x in hist.get(m["away"], []) if x >= lo)
        if nh < I.MIN_RECENT or na < I.MIN_RECENT or not gate_ok:
            rec["insufficient"] = "Veri yetersiz: takımlardan birinin son 4 yılda yeterli millî maçı yok." if gate_ok else "Millî takım modeli son sınavı geçemedi."
        else:
            d = (R[m["home"]] - R[m["away"]] + (0 if m["neutral"] else I.HFA)) / 400
            lh, la = gm.rates(d)
            J = joint(lh, la, gm.half)
            mk = from_joint(J)
            mk["extras"] = extras(lh, la, gm.half, J, tsh, gm.pen_share)
            rec.update({"lh": round(lh, 4), "la": round(la, 4), "markets": mk, "explain": describe(rec["home"], rec["away"], mk, {})})
        preds.append(rec)
    sig = hashlib.sha1(json.dumps([[m["id"], m["hg"], m["ag"]] for m in played[-3000:]]).encode()).hexdigest()[:12]
    n_logged = log_predictions(cid, [p for p in preds if "markets" in p], now_utc, sig) if gate_ok else 0
    teams = I.team_table(R, hist, today.isoformat())
    shares = I.scorer_shares(matches, today.isoformat())
    for t in teams:
        t["scorers"] = shares.get(t["id"], [])
    last = max(m["date"] for m in played)
    payload = {"kind": "intl", "generated_at": now_utc, "today": today.isoformat(), "model_version": model_version,
               "gate": {"ok": gate_ok, "rule": "Son sınavda en az 100 millî maç ve 1X2 log loss < millî maç frekansı"},
               "coef": gm.coef, "half": gm.half, "hfa": I.HFA, "timing": tsh, "timing_info": timing,
               "pen_share": gm.pen_share, "n_train": gm.n, "fixtures": preds, "teams": teams, "source": meta,
               "last_result_date": last, "prospective": prospective_eval(cid, played), "women": women}
    jdump(SITE_DATA_DIR / f"{cid}.json", payload)
    log(f"[{cid}] {'ok' if gate_ok else 'kapı geçilemedi'}: {len(preds)} fikstür, {n_logged} yeni kayıt, {len(teams)} takım, son sonuç {last}")
    row = {"id": cid, "kind": "intl", "name": cname, "country": "Dünya",
           "status": "ok" if gate_ok else "gate_failed", "fixtures": sum("markets" in p for p in preds),
           "last_result_date": last, "test_logloss": tm["model"].get("1x2_logloss"),
           "clim_logloss": (tm["climatology"] or {}).get("1x2_logloss"), "test_n": tm["model"]["n"]}
    return row, [light(p, cid, "Kadın millî maç" if women else "Millî maç", "Dünya", "intl") for p in preds]


def run(args):
    t0 = time.time()
    now_utc = utcnow_iso()
    leagues = args.leagues.split(",") if args.leagues else list(LEAGUES)
    index = {"generated_at": now_utc, "engine_version": __version__, "competitions": []}
    all_lights = []
    leagues_data = {}
    for lg in leagues:
        try:
            leagues_data[lg] = load_league(lg, _today(LEAGUES[lg]["tz"], args), offline=args.offline)
        except Exception as e:
            log(f"[{lg}] VERİ ALINAMADI: {e}")
            row, lights = cached_league(lg, _today(LEAGUES[lg]["tz"], args), now_utc, f"Veri alınamadı: {e}")
            index["competitions"].append(row)
            all_lights += lights
    evs = build_events(_today("Europe/Istanbul", args), args.offline)
    # kulüp gol zamanlaması: gol dakikası bilinen tüm lig maçları
    club_goals = [m for ms, _ in leagues_data.values() for m in ms if m.get("goals")]
    cup_rows, cup_lights, cupinfo = [], [], {}
    try:
        tmp_timing = timing_shares(club_goals)
        cup_rows, cup_lights, cupinfo = build_cups(leagues_data, args, now_utc, tmp_timing["shares"] if tmp_timing else None, None, evs)
    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[kupalar] HATA: {e}")
        cup_rows = [{"id": k, "kind": "cup", "name": v["name"], "country": v["country"], "status": "outage", "reason": str(e)[:300]} for k, v in CUPS.items()]
    club_played = cupinfo.get("played", [])
    timing = timing_shares(club_goals + [m for m in club_played if m.get("cup")])
    pen = C.pen_share(club_played) if club_played else None
    for lg, (ms, qrep) in leagues_data.items():
        try:
            row, lights = build_league(lg, ms, qrep, args, now_utc, timing["shares"] if timing else None, pen, evs.get(lg))
        except Exception as e:
            import traceback
            traceback.print_exc()
            row, lights = cached_league(lg, _today(LEAGUES[lg]["tz"], args), now_utc, f"Derleme hatası: {e}")
        index["competitions"].append(row)
        all_lights += lights
    index["competitions"] += cup_rows
    all_lights += cup_lights
    for women in (False, True):
        try:
            row, lights = build_intl(args, now_utc, women)
            index["competitions"].append(row)
            all_lights += lights
        except Exception as e:
            import traceback
            traceback.print_exc()
            index["competitions"].append({"id": "intl_w" if women else "intl", "kind": "intl", "country": "Dünya",
                                          "name": "Kadın millî takım maçları" if women else "Millî takım maçları",
                                          "status": "outage", "reason": str(e)[:300]})
    healthy = [c for c in index["competitions"] if c.get("status") in ("ok", "stale", "gate_failed") and not c.get("cached")]
    if not healthy and not args.leagues:
        log("BÜTÜN YARIŞMALAR KESİNTİDE: site verisi yazılmadı, yayın durduruldu")
        raise SystemExit(2)
    index["scorecard"] = league_scorecards(index["competitions"])
    index["events_scorecard"] = events_scorecard(evs)
    index["prospective"] = prospective_all(evs)
    index["timing"] = timing
    index["pen_share"] = pen
    all_lights.sort(key=lambda r: (r["kickoff_utc"] or r["date"], r["comp"], r["id"]))
    jdump(SITE_DATA_DIR / "fixtures.json", {"generated_at": now_utc, "fixtures": all_lights})
    jdump(SITE_DATA_DIR / "index.json", index)
    log(f"bitti ({time.time() - t0:.0f} sn)")


def prospective_all(evs) -> dict:
    """Bütün yarışmalarda sonuçtan önce kaydedilen tahminlerin gerçekleşen sonuçlarla birleşik karnesi."""
    acc, n_pred, n_res, first = {}, 0, 0, None
    for f in sorted(SITE_DATA_DIR.glob("*.json")):
        if not (f.name.startswith("league_") or f.name in ("cups.json", "intl.json", "intl_w.json")):
            continue
        pr = json.loads(f.read_text(encoding="utf-8")).get("prospective") or {}
        n_pred += pr.get("matches_with_prediction", 0); n_res += pr.get("resolved", 0)
        if pr.get("first_logged_at") and (first is None or pr["first_logged_at"] < first):
            first = pr["first_logged_at"]
        for c, v in (pr.get("categories") or {}).items():
            a = acc.setdefault(c, {"name": v["name"], "n": 0, "correct": 0, "ll": 0.0})
            a["n"] += v["n"]; a["correct"] += v["correct"]; a["ll"] += v["logloss"] * v["n"]
    goals = {c: {"name": a["name"], "n": a["n"], "correct": a["correct"], "wrong": a["n"] - a["correct"],
                 "accuracy": round(a["correct"] / a["n"], 4), "logloss": round(a["ll"] / a["n"], 4)} for c, a in acc.items() if a["n"]}
    recs = []
    for f in sorted(STATE_DIR.glob("predictions_*.jsonl")):
        recs += [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {"matches_with_prediction": n_pred, "resolved": n_res, "first_logged_at": first, "categories": goals,
            "events": EV.prospective(recs, evs)}


def events_scorecard(evs) -> dict:
    """Korner/kart/penaltı/duran top sınavı: yarışmalar birleşik ve yarışma bazında."""
    per = {k: v["summary"]["categories"] for k, v in evs.items()}
    allc = {}
    for cats in per.values():
        for c, v in cats.items():
            a = allc.setdefault(c, {"name": v["name"], "n": 0, "correct": 0, "ll": 0.0, "bl": 0.0, "ece": 0.0})
            a["n"] += v["n"]; a["correct"] += v["correct"]
            a["ll"] += v["logloss"] * v["n"]; a["bl"] += v["base_logloss"] * v["n"]; a["ece"] += v["ece"] * v["n"]
    out = {c: {"name": a["name"], "n": a["n"], "correct": a["correct"], "wrong": a["n"] - a["correct"],
               "accuracy": round(a["correct"] / a["n"], 4), "logloss": round(a["ll"] / a["n"], 4),
               "base_logloss": round(a["bl"] / a["n"], 4), "ece": round(a["ece"] / a["n"], 4)} for c, a in allc.items() if a["n"]}
    return {"all": out, "by_comp": per,
            "leakage_ok": all(v["summary"]["leakage_check"]["max_train_date_lt_match_date"] for v in evs.values())}


def league_scorecards(comps) -> dict:
    """Lig bazında ve bütün ligler birleşik kategori karnesi (son sınav dönemi)."""
    per, cards = {}, []
    for c in comps:
        cid = "cups" if c.get("kind") == "cup" else c["id"]
        f = SITE_DATA_DIR / f"eval_{cid}.json"
        if cid in per or not f.exists():
            continue
        sc = json.loads(f.read_text(encoding="utf-8"))["periods"]["test"].get("scorecard")
        if not sc or not sc.get("n"):
            continue
        cards.append(sc)
        per[cid] = {"name": f"{c['country']} · {c['name']}" if c.get("kind") == "league" else ("Kupalar (tümü)" if c.get("kind") == "cup" else c["name"]), "n": sc["n"],
                        "categories": {k: {x: v.get(x) for x in ("n", "correct", "wrong", "accuracy", "logloss", "base_logloss", "ece")}
                                       for k, v in sc["categories"].items()}}
    return {"all": SC.merge(cards), "leagues": per}


def write_report_md(lg, ev):
    L = [f"# Kronolojik sınav raporu — {LEAGUES[lg]['country']} {LEAGUES[lg]['name']}", "",
         f"Üretim: {ev['generated_at']} · Model: `{ev['hyper']}`", "",
         "Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).", ""]
    for per, d in ev["periods"].items():
        L += [f"## Dönem: {per} ({d['range'][0]} → {d['range'][1]}), n={d['model']['n']}", "",
              "| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for name, key in (("Seçilen model", "model"), ("Yalnız Poisson güçleri", "poisson_only"), ("Elo (sıralı lojit)", "elo"), ("Lig frekansı", "climatology")):
            s = d[key]
            L.append(f"| {name} | {s.get('1x2_logloss')} | {s.get('1x2_brier')} | {s.get('1x2_rps')} | {s.get('1x2_accuracy')} | "
                     f"{s.get('ou25_logloss')} | {s.get('btts_logloss')} | {s.get('score_logloss')} | {s.get('ht1x2_logloss', '—')} | {s.get('htft_logloss', '—')} |")
        cal = d["calibration"]
        L += ["", "Kalibrasyon (ECE): " + ", ".join(f"{k} {v['ece']}" for k, v in cal.items()),
              f"Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: {d['date_approx_share']}",
              f"Sızıntı kontrolü: {d['leakage_check']}", ""]
    t = ev["temperature"]
    L += ["## Kalibrasyon düzeltmesi", "", f"1X2 sıcaklık ölçekleme T={t['T']}: kalibrasyon dönemi {t['calib_logloss_before']} → {t['calib_logloss_after']}; "
          f"son sınavda {t['test_effect']['test_logloss_before']} → {t['test_effect']['test_logloss_after']}. Uygulanmadı: {t['reason']}", "",
          "## Canlı (tarihsel yeniden oynatma) sınavı", "",
          "Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.", ""]
    for per, d in ev["live"].items():
        L.append(f"**{per}**: " + "; ".join(f"t={t}: model {v['model']['logloss']} / maç önü {v['prematch']['logloss']} / naif {v['naive']['logloss']} (n={v['model']['n']})" for t, v in d.items() if v["model"]["n"]))
    L.append("")
    d = ev["live_minutes_test_cur_season"]
    L.append("**Güncel sezon (gol dakikalı maçlar)**: " + "; ".join(f"t={t}: model {v['model']['logloss']} / maç önü {v['prematch']['logloss']} (n={v['model']['n']})" for t, v in d.items() if v["model"]["n"]))
    L += ["", "Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir."]
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / f"sinav_{lg}.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    ap.add_argument("--leagues", default="")
    ap.add_argument("--today", default="")
    run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
