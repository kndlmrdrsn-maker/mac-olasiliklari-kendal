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

from . import __version__
from . import backtest as B
from .config import CURRENT_SEASON, LEAGUES, REPORTS_DIR, ROOT, SITE_DATA_DIR, STATE_DIR
from .data import load_league
from .explain import describe
from .fetch import utcnow_iso
from .markets import from_joint
from .metrics import logloss
from .model import Hyper, fit, joint, newcomer_flags

MODELS_DIR = ROOT / "models"
TZ = {"tr1": "Europe/Istanbul", "nl1": "Europe/Amsterdam", "pt1": "Europe/Lisbon"}
HORIZON_DAYS = 21
MAX_STALE_DAYS = 14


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


def data_signature(matches) -> str:
    h = hashlib.sha1()
    for m in matches:
        if m["hg"] is not None:
            h.update(f"{m['id']}:{m['hg']}-{m['ag']}:{m.get('hthg')}-{m.get('htag')};".encode())
    return h.hexdigest()[:12]


def kickoff_utc(m, tz: str) -> str | None:
    t = m.get("time") or "12:00"
    d = datetime.fromisoformat(f"{m['date']}T{t}").replace(tzinfo=ZoneInfo(tz))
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
        if per == "calib":
            out["temperature"] = _temperature(recs)
        else:
            test_recs = recs
            out["temperature"]["test_effect"] = _temp_effect(recs, out["temperature"]["T"])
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


def predict_fixtures(league, matches, fm: Fitted, hyper: Hyper, today: date, now_utc: str, model_version: str):
    flags = newcomer_flags(matches)
    cur = [m for m in matches if m["season"] == CURRENT_SEASON]
    table = {r["team"]: r for r in standings(matches, CURRENT_SEASON)}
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
        ctx = {"elo_rank": (elo_rank.get(m["home"]), elo_rank.get(m["away"]), len(teams_cur)),
               "form": (table.get(m["home_name"], {}).get("form", ""), table.get(m["away_name"], {}).get("form", "")),
               "newcomer": (hn, an)}
        status = "upcoming" if m in up else "unresolved"
        out.append({
            "id": m["id"], "status": status, "date": m["date"], "time": m.get("time"), "round": m.get("round"),
            "kickoff_utc": kickoff_utc(m, TZ[league]), "time_known": bool(m.get("time")),
            "log_guard_utc": kickoff_guard_utc(m, TZ[league]), "home": m["home_name"], "away": m["away_name"],
            "lh": round(lh, 4), "la": round(la, 4), "markets": mk,
            "explain": describe(m["home_name"], m["away_name"], mk, ctx),
            "elo": [round(fm.elo.get(m["home"], 0)), round(fm.elo.get(m["away"], 0))],
            "model_version": model_version, "predicted_at": now_utc,
        })
    out.sort(key=lambda r: (r["status"] != "upcoming", r["kickoff_utc"] or "", r["id"]))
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
            if p["status"] != "upcoming" or p["log_guard_utc"] <= now_utc:
                continue  # olası başlama anı geçmiş olabilir: kayda alma
            key = (p["id"], p["model_version"], data_sig)
            if key in seen:
                continue
            mk = p["markets"]
            f.write(json.dumps({"id": p["id"], "logged_at": now_utc, "kickoff_utc": p["log_guard_utc"],
                                "model_version": p["model_version"], "data_sig": data_sig,
                                "home": p["home"], "away": p["away"], "lh": p["lh"], "la": p["la"],
                                "p1x2": [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]],
                                "ou25": mk["ou"]["2.5"]["over"], "btts": mk["btts"]["yes"]},
                               ensure_ascii=False) + "\n")
            n += 1
    return n


def prospective_eval(league, matches) -> dict:
    """Kayıtlı (sonuçtan önce yapılmış) tahminlerin gerçekleşen sonuçlarla karşılaştırması."""
    path = STATE_DIR / f"predictions_{league}.jsonl"
    if not path.exists():
        return {"logged": 0, "resolved": 0}
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    res = {m["id"]: m for m in matches if m["hg"] is not None and not m.get("awarded")}
    last = {}
    for r in rows:  # maç başına başlama saatinden önceki EN SON tahmin
        if r["logged_at"] < r["kickoff_utc"]:
            if r["id"] not in last or r["logged_at"] > last[r["id"]]["logged_at"]:
                last[r["id"]] = r
    done = [(r, res[i]) for i, r in last.items() if i in res]
    out = {"logged": len(rows), "matches_with_prediction": len(last), "resolved": len(done),
           "first_logged_at": min((r["logged_at"] for r in rows), default=None)}
    if done:
        P = np.array([r["p1x2"] for r, _ in done])
        y = np.array([B._y(m["hg"], m["ag"]) for _, m in done])
        out["1x2_logloss"] = round(logloss(P[np.arange(len(y)), y]), 4)
        out["1x2_accuracy"] = round(float(np.mean(P.argmax(1) == y)), 4)
        out["recent"] = [{"home": r["home"], "away": r["away"], "p": r["p1x2"], "score": f"{m['hg']}-{m['ag']}",
                          "logged_at": r["logged_at"]} for r, m in sorted(done, key=lambda x: x[1]["date"])[-20:]]
    return out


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

def run(args):
    t0 = time.time()
    now_utc = utcnow_iso()
    leagues = args.leagues.split(",") if args.leagues else [k for k, v in LEAGUES.items() if v["enabled"]]
    index = {"generated_at": now_utc, "engine_version": __version__, "leagues": [], "disabled": [
        {"name": "TFF 1. Lig", "reason": "OpenFootball'da yalnızca 2019-20 sezonu var; güncel sezon ve tarihli geçmiş olmadığından kronolojik sınav yapılamıyor."},
        {"name": "Türkiye Kupası (tur atlama)", "reason": "Yalnızca 2024-25 kupa verisi var; tur atlama modelini sınayacak yeterli geçmiş yok."},
    ]}
    for lg in leagues:
        cfg = LEAGUES[lg]
        today = datetime.now(ZoneInfo(TZ[lg])).date() if not args.today else date.fromisoformat(args.today)
        try:
            matches, qrep = load_league(lg, today, offline=args.offline)
        except Exception as e:
            log(f"[{lg}] VERİ ALINAMADI: {e}")
            index["leagues"].append({"id": lg, "name": cfg["name"], "status": "outage", "reason": str(e)})
            continue
        sig = data_signature(matches)
        card_path = MODELS_DIR / f"{lg}.json"
        card = select(lg, matches) if (args.select or not card_path.exists()) else json.loads(card_path.read_text(encoding="utf-8"))
        hyper = Hyper(**card["hyper"])
        model_version = f"{__version__}|{card['hyper_key']}|{card['selected_at'][:10]}"
        ev_path = SITE_DATA_DIR / f"eval_{lg}.json"
        if args.evaluate or not ev_path.exists():
            ev, test_recs = evaluate(lg, matches, hyper)
            ev["data_quality"] = qrep
            ev["selection"] = {k: card[k] for k in ("selected_at", "hyper_key", "criterion", "grid_top", "dc_check", "periods")}
            jdump(ev_path, ev)
            jdump(SITE_DATA_DIR / f"backtest_{lg}.json", [{k: r[k] for k in ("id", "date", "home", "away", "hg", "ag", "hthg", "htag", "lh", "la", "p", "ou25", "btts", "cutoff")} for r in test_recs])
            write_report_md(lg, ev)
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
        # yayın kapısı: model son sınavda frekans temel modelini 1X2 log loss'ta geçmeli
        tm = ev["periods"]["test"]
        gate_ok = tm["model"]["n"] >= 100 and tm["model"]["1x2_logloss"] < tm["climatology"]["1x2_logloss"]
        fm = fit(matches, today, hyper, newcomer_flags(matches))
        preds = predict_fixtures(lg, matches, fm, hyper, today, now_utc, model_version)
        cur = qrep["seasons"].get(CURRENT_SEASON, {})
        last_res = cur.get("last_result_date")
        stale_days = (today - date.fromisoformat(last_res)).days if last_res else None
        # veri tazeliği kapısı: son sonuç 14 günden eskiyse tahminler bilgi amaçlıdır, kayda alınmaz
        fresh_ok = stale_days is not None and stale_days <= MAX_STALE_DAYS
        n_logged = log_predictions(lg, preds, now_utc, sig) if (gate_ok and fresh_ok) else 0
        fseen = track_first_seen(lg, matches, now_utc)
        # tarihsel yeniden oynatma verisi: gol dakikası bilinen maçlar + o maç için sınav tahmini
        bt = {r["id"]: r for r in json.loads((SITE_DATA_DIR / f"backtest_{lg}.json").read_text(encoding="utf-8"))}
        replay = []
        for m in matches:
            if m.get("goals") and m.get("hthg") is not None and m["id"] in bt:
                r = bt[m["id"]]
                replay.append({"id": m["id"], "date": m["date"], "home": m["home_name"], "away": m["away_name"],
                               "hg": m["hg"], "ag": m["ag"], "hthg": m["hthg"], "htag": m["htag"],
                               "goals": m["goals"], "lh": r["lh"], "la": r["la"], "cutoff": r["cutoff"]})
        recent = sorted((r for r in bt.values() if r["date"] >= (today - timedelta(days=28)).isoformat()),
                        key=lambda r: r["date"], reverse=True)
        payload = {
            "league": lg, "name": cfg["name"], "generated_at": now_utc, "today": today.isoformat(),
            "model_version": model_version, "hyper": card["hyper"], "data_sig": sig,
            "half": fm.half, "rho": fm.rho if hyper.dc else 0.0, "trained_until": fm.trained_until,
            "n_train": fm.n_train, "fixtures": preds, "standings": standings(matches, CURRENT_SEASON),
            "recent_backtest": recent[:40], "replay": replay,
            "freshness": {"last_result_date": last_res, "stale_days": stale_days,
                          "sources": qrep["sources"], "season_report": cur, "errors": qrep["errors"]},
            "prospective": prospective_eval(lg, matches), "first_seen": fseen,
            "gate": {"ok": gate_ok, "rule": "Son sınavda en az 100 maç ve 1X2 log loss < lig frekansı",
                     "fresh_ok": fresh_ok, "fresh_rule": f"Son sonuç en fazla {MAX_STALE_DAYS} gün önce"},
        }
        jdump(SITE_DATA_DIR / f"league_{lg}.json", payload)
        index["leagues"].append({"id": lg, "name": cfg["name"], "short": cfg["short"],
                                 "status": ("ok" if fresh_ok else "stale") if gate_ok else "gate_failed",
                                 "fixtures": sum(p["status"] == "upcoming" for p in preds),
                                 "last_result_date": last_res, "stale_days": stale_days,
                                 "test_logloss": tm["model"]["1x2_logloss"], "errors": qrep["errors"]})
        log(f"[{lg}] tamam: {len(preds)} fikstür, {n_logged} yeni kayıt, veri imzası {sig}, son sonuç {last_res}")
    jdump(SITE_DATA_DIR / "index.json", index)
    log(f"bitti ({time.time() - t0:.0f} sn)")


def write_report_md(lg, ev):
    L = [f"# Kronolojik sınav raporu — {LEAGUES[lg]['name']}", "",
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
