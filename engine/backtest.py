"""Kronolojik (ileri yürüyen) sınav.

Dönemler birbirinden ayrıdır:
  seçim       : hiperparametre seçimi (yalnızca bu dönemin skoruyla)
  kalibrasyon : seçilen modelin kalibrasyonu incelenir; düzeltme ancak burada
                kazanım gösterirse uygulanır
  son sınav   : seçilmiş + dondurulmuş model bir kez değerlendirilir
Her blokta model yalnızca blok başlangıcından ÖNCEKİ maçlarla eğitilir.
"""
from __future__ import annotations

import itertools
from datetime import date, timedelta

import numpy as np

from .baselines import Climatology, Elo
from .markets import from_joint
from .metrics import brier_multi, logloss, reliability, rps
from .model import Hyper, _state, fit, joint, known_before, live_state, newcomer_flags, stoppage_estimate

PERIODS = {
    "select": ("2023-07-01", "2024-07-01"),
    "calib": ("2024-07-01", "2025-07-01"),
    "test": ("2025-07-01", None),
}
GRID = {"xi": [0.001, 0.002, 0.003], "ridge": [2.0, 8.0, 20.0], "newcomer": [False, True],
        "alpha": [0.0, 0.25, 0.5, 0.75, 1.0]}


def _y(hg, ag) -> int:
    return 0 if hg > ag else (1 if hg == ag else 2)


def predict_one(fm, m, flags, h: Hyper):
    lh, la = fm.rates(m["home"], m["away"], flags.get((m["season"], m["home"]), False),
                      flags.get((m["season"], m["away"]), False), alpha=h.alpha)
    J = joint(lh, la, fm.half_for(h.alpha), fm.rho_for(h.alpha) if h.dc else 0.0)
    return lh, la, J


def walk_forward(matches, start: str, end: str | None, hypers: list[Hyper], refit_days: int = 7) -> dict:
    """Aynı (xi, ridge, newcomer) için tek fit; dc açık/kapalı varyantları aynı fit'i paylaşır."""
    flags = newcomer_flags(matches)
    s, e = date.fromisoformat(start), date.fromisoformat(end) if end else date.max
    test = sorted((m for m in matches if m["hg"] is not None and not m.get("awarded")
                   and s <= date.fromisoformat(m["date"]) < e), key=lambda m: (m["date"], m["id"]))
    out = {h.key(): [] for h in hypers}
    fit_groups: dict[tuple, list[Hyper]] = {}
    for h in hypers:
        fit_groups.setdefault((h.xi, h.ridge, h.newcomer, h.window_days), []).append(h)
    i = 0
    while i < len(test):
        cutoff = date.fromisoformat(test[i]["date"])
        block = [m for m in test[i:] if date.fromisoformat(m["date"]) < cutoff + timedelta(days=refit_days)]
        i += len(block)
        for (xi, ridge, new, win), hs in fit_groups.items():
            fm = fit(matches, cutoff, Hyper(xi=xi, ridge=ridge, newcomer=new, window_days=win), flags)
            train_max = max(m["date"] for m in matches if known_before(m, cutoff))
            assert train_max < block[0]["date"], "Veri sızıntısı: eğitim verisi tahmin anını geçiyor"
            for h in hs:
                for m in block:
                    lh, la, J = predict_one(fm, m, flags, h)
                    rec = _record(m, lh, la, J, cutoff, train_max)
                    rec["half"], rec["rho"] = _half_round(fm.half_for(h.alpha)), round(fm.rho_for(h.alpha) if h.dc else 0.0, 4)
                    out[h.key()].append(rec)
    return out


def _record(m, lh, la, J, cutoff, train_max) -> dict:
    mk = from_joint(J)
    ft = J["ft"]
    hg, ag = m["hg"], m["ag"]
    r = {"id": m["id"], "date": m["date"], "season": m["season"], "home": m["home_name"], "away": m["away_name"],
         "hg": hg, "ag": ag, "hthg": m.get("hthg"), "htag": m.get("htag"), "lh": lh, "la": la,
         "p": [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]], "ou25": mk["ou"]["2.5"]["over"],
         "btts": mk["btts"]["yes"], "p_score": float(ft[hg, ag]) if hg < ft.shape[0] and ag < ft.shape[1] else 1e-9,
         "cutoff": cutoff.isoformat(), "train_max": train_max,
         "date_approx": m.get("date_approx", False)}
    if m.get("hthg") is not None:
        r["ht_p"] = [mk["ht_1x2"]["H"], mk["ht_1x2"]["D"], mk["ht_1x2"]["A"]]
        r["htft_p"] = float(J["htft"][_state(m["hthg"] - m["htag"]), _state(hg - ag)])
    return r


def score_records(recs: list[dict]) -> dict:
    if not recs:
        return {"n": 0}
    P = np.array([r["p"] for r in recs])
    y = np.array([_y(r["hg"], r["ag"]) for r in recs])
    ou_o = np.array([(r["hg"] + r["ag"]) > 2.5 for r in recs], float)
    bt_o = np.array([(r["hg"] > 0 and r["ag"] > 0) for r in recs], float)
    ou = np.array([r["ou25"] for r in recs])
    bt = np.array([r["btts"] for r in recs])
    out = {"n": len(recs),
           "1x2_logloss": round(logloss(P[np.arange(len(y)), y]), 4),
           "1x2_brier": round(brier_multi(P, y), 4),
           "1x2_rps": round(rps(P, y), 4),
           "1x2_accuracy": round(float(np.mean(P.argmax(1) == y)), 4),
           "ou25_logloss": round(logloss(np.where(ou_o == 1, ou, 1 - ou)), 4),
           "ou25_brier": round(float(np.mean((ou - ou_o) ** 2)), 4),
           "btts_logloss": round(logloss(np.where(bt_o == 1, bt, 1 - bt)), 4),
           "btts_brier": round(float(np.mean((bt - bt_o) ** 2)), 4),
           "score_logloss": round(logloss(np.array([r["p_score"] for r in recs])), 4)}
    ht = [r for r in recs if "ht_p" in r]
    if ht:
        Ph = np.array([r["ht_p"] for r in ht])
        yh = np.array([_y(r["hthg"], r["htag"]) for r in ht])
        out["ht_n"] = len(ht)
        out["ht1x2_logloss"] = round(logloss(Ph[np.arange(len(yh)), yh]), 4)
        out["htft_logloss"] = round(logloss(np.array([r["htft_p"] for r in ht])), 4)
    return out


def baseline_records(matches, start, end) -> dict:
    """Aynı test maçları için frekans ve Elo kıyasları (aynı bilgi kesitiyle)."""
    s, e = date.fromisoformat(start), date.fromisoformat(end) if end else date.max
    test = sorted((m for m in matches if m["hg"] is not None and not m.get("awarded")
                   and s <= date.fromisoformat(m["date"]) < e), key=lambda m: (m["date"], m["id"]))
    clim = Climatology(matches, s)
    out = {"climatology": [], "elo": []}
    # Elo da modelle aynı haftalık bilgi kesitini kullanır (blok başından sonraki sonuçları görmez)
    elo_d, i = {}, 0
    while i < len(test):
        cutoff = date.fromisoformat(test[i]["date"])
        block = [m for m in test[i:] if date.fromisoformat(m["date"]) < cutoff + timedelta(days=7)]
        i += len(block)
        past = [m for m in matches if known_before(m, cutoff)]
        elo = Elo()
        pre = elo.run(past)
        tr = [m for m in past if m["id"] in pre]
        theta = Elo.fit_ordered(np.array([pre[m["id"]] for m in tr]), np.array([_y(m["hg"], m["ag"]) for m in tr]))
        for m in block:
            d = elo.ratings.get(m["home"], elo.new) - elo.ratings.get(m["away"], elo.new) + elo.hfa
            elo_d[m["id"]] = Elo.probs(theta, np.array([d]))[0]
    for m in test:
        hg, ag = m["hg"], m["ag"]
        base = {"id": m["id"], "date": m["date"], "hg": hg, "ag": ag, "hthg": m.get("hthg"), "htag": m.get("htag")}
        c = dict(base, p=clim.p1x2.tolist(), ou25=clim.ou25, btts=clim.btts,
                 p_score=float(clim.score[hg, ag]) if hg <= 10 and ag <= 10 else 1e-9)
        if m.get("hthg") is not None:
            c["ht_p"] = clim.ht1x2.tolist()
            c["htft_p"] = float(clim.htft[_state(m["hthg"] - m["htag"]), _state(hg - ag)])
        out["climatology"].append(c)
        pe = elo_d[m["id"]]
        out["elo"].append(dict(base, p=pe.tolist(), ou25=clim.ou25, btts=clim.btts, p_score=c["p_score"]))
    return out


def calibration(recs: list[dict]) -> dict:
    P = np.array([r["p"] for r in recs])
    y = np.array([_y(r["hg"], r["ag"]) for r in recs])
    out = {}
    for k, lab in enumerate(["H", "D", "A"]):
        out[lab] = reliability(P[:, k], (y == k).astype(float))
    ou = np.array([r["ou25"] for r in recs])
    out["OU2.5"] = reliability(ou, np.array([(r["hg"] + r["ag"]) > 2.5 for r in recs], float))
    bt = np.array([r["btts"] for r in recs])
    out["BTTS"] = reliability(bt, np.array([(r["hg"] > 0 and r["ag"] > 0) for r in recs], float))
    return out


def select_hyper(matches, log=print) -> tuple[Hyper, list[dict]]:
    """Seçim ölçütü: 1X2 log loss + skor log loss + alt/üst 2.5 log loss (toplam).
    Böylece yalnız 1X2'ye değil, ortak skor dağılımının bütününe uyum ödüllendirilir."""
    hypers = [Hyper(xi=xi, ridge=r, newcomer=n, alpha=a)
              for xi, r, n, a in itertools.product(GRID["xi"], GRID["ridge"], GRID["newcomer"], GRID["alpha"])]
    res = walk_forward(matches, *PERIODS["select"], hypers)
    table = [{"hyper": h.key(), **score_records(res[h.key()])} for h in hypers]

    def crit(r):
        return r["1x2_logloss"] + r["score_logloss"] + r["ou25_logloss"]
    for r in table:
        r["criterion"] = round(crit(r), 4)
    table.sort(key=crit)
    best = next(h for h in hypers if h.key() == table[0]["hyper"])
    # Dixon–Coles: yalnızca ölçülebilir kazanç (>0.002 nat) sağlarsa
    dch = Hyper(xi=best.xi, ridge=best.ridge, newcomer=best.newcomer, alpha=best.alpha, dc=True)
    rdc = {"hyper": dch.key(), **score_records(walk_forward(matches, *PERIODS["select"], [dch])[dch.key()])}
    rdc["criterion"] = round(crit(rdc), 4)
    table.append(rdc)
    if table[0]["criterion"] - rdc["criterion"] > 0.002:
        best = dch
    log(f"  seçilen: {best.key()}")
    return best, table


def live_eval(matches, hyper: Hyper, start: str, end: str | None, minutes=(0, 15, 30, 45, 60, 75)) -> dict:
    """Tarihsel yeniden oynatma: verilen dakikadaki skorla kalan maçı tahmin et.

    t=45 (devre arası) tüm devre skorlu maçlarda; diğer dakikalar yalnızca gol
    dakikası bilinen maçlarda yapılabilir. Gerçek canlı gecikme ÖLÇÜLMEZ: olay
    zamanları sonradan kaydedilmiş verilerden gelir.
    """
    flags = newcomer_flags(matches)
    s, e = date.fromisoformat(start), date.fromisoformat(end) if end else date.max
    test = sorted((m for m in matches if m["hg"] is not None and not m.get("awarded") and m.get("hthg") is not None
                   and s <= date.fromisoformat(m["date"]) < e), key=lambda m: (m["date"], m["id"]))
    res = {t: {"model": [], "prematch": [], "naive": []} for t in minutes}
    cache = {}
    clim = Climatology(matches, s)
    for m in test:
        cutoff = date.fromisoformat(m["date"])
        wk = cutoff - timedelta(days=cutoff.weekday())
        if wk not in cache:
            c = wk if wk > s else s
            cache[wk] = (fit(matches, c, hyper, flags), stoppage_estimate(matches, c))
        fm, stop = cache[wk]
        rho = fm.rho if hyper.dc else 0.0
        lh, la = fm.rates(m["home"], m["away"], flags.get((m["season"], m["home"]), False), flags.get((m["season"], m["away"]), False))
        y = _y(m["hg"], m["ag"])
        pre = joint(lh, la, fm.half, rho)
        pp = _p1x2(pre["ft"])
        for t in minutes:
            if t not in (0, 45) and m.get("goals") is None:  # [] = golsüz maç, dakika bilgisi tam
                continue
            if t == 45:
                cur = (m["hthg"], m["htag"])
                J = joint(lh, la, fm.half, rho, ht_rem=0.0, h2_rem=1.0, cur=cur, ht_score=cur)
            elif t == 0:
                cur = (0, 0)
                J = pre
            else:
                g = m["goals"]
                cur = (sum(1 for x in g if x["team"] == "H" and _gm(x) <= t),
                       sum(1 for x in g if x["team"] == "A" and _gm(x) <= t))
                st = live_state(t, cur, (m["hthg"], m["htag"]) if t > 45 else None, stop)
                J = joint(lh, la, fm.half, rho, ht_rem=st["ht_rem"], h2_rem=st["h2_rem"], cur=cur, ht_score=st["ht_score"])
            pm = _p1x2(J["ft"])
            res[t]["model"].append(pm[y])
            res[t]["prematch"].append(pp[y])
            # naif temel: mevcut skor durumuna koşullu tarihsel frekans
            res[t]["naive"].append(clim.ft_given_ht[_state(cur[0] - cur[1]), y] if t >= 45 else
                                   (clim.p1x2[y] if cur == (0, 0) else clim.ft_given_ht[_state(cur[0] - cur[1]), y]))
    return {t: {k: {"n": len(v), "logloss": round(logloss(np.array(v)), 4) if v else None} for k, v in d.items()}
            for t, d in res.items()}


def _gm(g) -> float:
    """Gol dakikası: 45+x ilk yarıya, 90+x maç sonuna sayılır."""
    return float(g["min"]) + (0.5 if g.get("extra") else 0.0)  # 45+x ilk yarı, 90+x maç sonu (t ≤ 90 için hariç)


def _p1x2(ft):
    n0, n1 = ft.shape
    D = np.arange(n0)[:, None] - np.arange(n1)[None, :]
    return np.array([ft[D > 0].sum(), ft[D == 0].sum(), ft[D < 0].sum()])


def _half_round(h: dict) -> dict:
    return {k: (round(v, 4) if isinstance(v, float) else [round(x, 4) for x in v] if isinstance(v, list) else v)
            for k, v in h.items()}
