"""Ortak dağılımdan türetilen ek analizler (site/engine.js analyze() ile birebir aynı matematik).

* Toplam gol ve fark dağılımı, gol yememe, gol yemeden kazanma, tek/çift, beraberlikte iade
* İlk golü kim atar (maç başında 'sıradaki gol')
* Yarılar: iki yarıda da gol, takımın iki yarıda da gol atması, iki yarıyı da kazanma
* Gol zamanları: 15'er dakikalık dilimlerde gol olasılığı ve 'ilk gol şu dakikaya kadar'
  (dilim payları, gol dakikası bilinen geçmiş maçlardan; yarı içi dağılım bu paylarla bölünür)
* Penaltı golü: gol beklentisi × geçmiş maçlardaki penaltı golü payı
"""
from __future__ import annotations

import numpy as np

from .model import _state, half_matrix, next_goal

BUCKETS = ["0-15", "16-30", "31-45+", "46-60", "61-75", "76-90+"]


def _r(x) -> float:
    return round(float(x), 5)


def timing_shares(matches) -> dict | None:
    """Gol dakikası eksiksiz maçlardan yarı içi dilim payları."""
    c = np.zeros(6)
    n = 0
    for m in matches:
        gl = m.get("goals")
        if not gl or m.get("hg") is None:
            continue
        n += 1
        for g in gl:
            mn = g["min"]
            k = 0 if mn <= 15 else 1 if mn <= 30 else 2 if mn <= 45 else 3 if mn <= 60 else 4 if mn <= 75 else 5
            c[k] += 1
    if n < 300 or c[:3].sum() == 0 or c[3:].sum() == 0:
        return None
    sh = np.concatenate([c[:3] / c[:3].sum(), c[3:] / c[3:].sum()])
    return {"shares": [round(float(x), 5) for x in sh], "matches": n, "goals": int(c.sum())}


def extras(lh: float, la: float, half: dict, ft: np.ndarray, timing: list | None = None,
           pen_share: float | None = None) -> dict:
    n0, n1 = ft.shape
    X, Y = np.arange(n0)[:, None], np.arange(n1)[None, :]
    T, D = X + Y, X - Y
    out = {}
    out["total_goals"] = [_r(ft[T == k].sum()) for k in range(6)] + [_r(ft[T >= 6].sum())]
    out["margin"] = {"H3+": _r(ft[D >= 3].sum()), "H2": _r(ft[D == 2].sum()), "H1": _r(ft[D == 1].sum()),
                     "D": _r(ft[D == 0].sum()), "A1": _r(ft[D == -1].sum()), "A2": _r(ft[D == -2].sum()),
                     "A3+": _r(ft[D <= -3].sum())}
    pH, pA = ft[D > 0].sum(), ft[D < 0].sum()
    out["dnb"] = {"H": _r(pH / (pH + pA)), "A": _r(pA / (pH + pA))}
    out["clean_sheet"] = {"H": _r(ft[:, 0].sum()), "A": _r(ft[0, :].sum())}
    out["win_to_nil"] = {"H": _r(ft[1:, 0].sum()), "A": _r(ft[0, 1:].sum())}
    out["odd_even"] = {"odd": _r(ft[T % 2 == 1].sum()), "even": _r(ft[T % 2 == 0].sum())}
    fg = next_goal(lh, la, half, 1.0, 1.0)
    out["first_goal"] = {"H": _r(fg["H"]), "A": _r(fg["A"]), "none": _r(fg["none"])}
    # yarılar
    P1 = half_matrix(lh * half["phi_h"], la * half["phi_a"])
    P2 = [half_matrix(lh * (1 - half["phi_h"]) * half["k_h"][s], la * (1 - half["phi_a"]) * half["k_a"][s]) for s in range(3)]
    a2, b2 = np.arange(P2[0].shape[0])[:, None], np.arange(P2[0].shape[1])[None, :]
    h2_goal = [1 - P2[s][0, 0] for s in range(3)]
    h2_home = [1 - P2[s][0, :].sum() for s in range(3)]
    h2_away = [1 - P2[s][:, 0].sum() for s in range(3)]
    h2_hwin = [P2[s][a2 > b2].sum() for s in range(3)]
    h2_awin = [P2[s][a2 < b2].sum() for s in range(3)]
    both = hb = ab = hwb = awb = 0.0
    pst = np.zeros(3)
    for a in range(P1.shape[0]):
        for b in range(P1.shape[1]):
            p = P1[a, b]
            s = _state(a - b)
            pst[s] += p
            if a + b > 0:
                both += p * h2_goal[s]
            if a > 0:
                hb += p * h2_home[s]
            if b > 0:
                ab += p * h2_away[s]
            if a > b:
                hwb += p * h2_hwin[s]
            if b > a:
                awb += p * h2_awin[s]
    out["halves"] = {"goal_both": _r(both), "home_scores_both": _r(hb), "away_scores_both": _r(ab),
                     "home_wins_both": _r(hwb), "away_wins_both": _r(awb)}
    if timing:
        t1 = lh * half["phi_h"] + la * half["phi_a"]
        t2 = [lh * (1 - half["phi_h"]) * half["k_h"][s] + la * (1 - half["phi_a"]) * half["k_a"][s] for s in range(3)]
        pb = [1 - np.exp(-t1 * timing[k]) for k in range(3)]
        pb += [sum(pst[s] * (1 - np.exp(-t2[s] * timing[k])) for s in range(3)) for k in range(3, 6)]
        cum, nog = [], 1.0
        for k in range(6):  # ilk golün k. dilimin sonuna kadar gelmiş olması (ilk yarı golsüzse durum = eşit)
            nog *= np.exp(-(t1 if k < 3 else t2[1]) * timing[k])
            cum.append(1 - nog)
        out["timing"] = {"buckets": BUCKETS, "goal_in": [_r(x) for x in pb], "first_goal_by": [_r(x) for x in cum]}
    if pen_share:
        out["penalty_goal"] = _r(1 - np.exp(-pen_share * (lh + la)))
    return out
