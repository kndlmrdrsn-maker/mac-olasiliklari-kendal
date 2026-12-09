"""Ortak skor dağılımından tüm pazar olasılıkları (tek kaynaktan türetilir)."""
from __future__ import annotations

import numpy as np


def _r(x: float) -> float:
    return round(float(x), 5)


def from_joint(J: dict, cur=(0, 0), top_n: int = 8) -> dict:
    ft, ht, htft = J["ft"], J["ht"], J["htft"]
    n0, n1 = ft.shape
    X = np.arange(n0)[:, None]
    Y = np.arange(n1)[None, :]
    D, T = X - Y, X + Y
    pH, pD, pA = ft[D > 0].sum(), ft[D == 0].sum(), ft[D < 0].sum()
    out = {"1x2": {"H": _r(pH), "D": _r(pD), "A": _r(pA)},
           "dc": {"1X": _r(pH + pD), "12": _r(pH + pA), "X2": _r(pD + pA)}}
    out["ou"] = {str(l): {"over": _r(ft[T > l].sum()), "under": _r(ft[T < l].sum())} for l in (0.5, 1.5, 2.5, 3.5, 4.5)}
    out["btts"] = {"yes": _r(ft[(X > 0) & (Y > 0)].sum()), "no": _r(1 - ft[(X > 0) & (Y > 0)].sum())}
    out["team_goals"] = {
        "H": {str(l): _r(ft[(X > l) & (Y >= 0)].sum()) for l in (0.5, 1.5, 2.5)},
        "A": {str(l): _r(ft[(Y > l) & (X >= 0)].sum()) for l in (0.5, 1.5, 2.5)},
    }
    out["xg"] = {"H": _r((ft.sum(1) * np.arange(n0)).sum()), "A": _r((ft.sum(0) * np.arange(n1)).sum())}
    # handikap: Avrupa (3 yollu, ev −1 / ev +1) ve Asya yarım çizgileri
    out["handicap"] = {
        "eu_home_-1": {"H": _r(ft[D > 1].sum()), "D": _r(ft[D == 1].sum()), "A": _r(ft[D < 1].sum())},
        "eu_home_+1": {"H": _r(ft[D > -1].sum()), "D": _r(ft[D == -1].sum()), "A": _r(ft[D < -1].sum())},
        "ah": {str(l): _r(ft[D + l > 0].sum()) for l in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5)},
    }
    # skorlar
    flat = [((int(i), int(j)), ft[i, j]) for i in range(min(n0, 9)) for j in range(min(n1, 9))]
    flat.sort(key=lambda x: -x[1])
    out["scores"] = [{"h": s[0], "a": s[1], "p": _r(p)} for s, p in flat[:top_n]]
    grid = ft[:6, :6]
    out["score_grid"] = [[_r(v) for v in row] for row in grid]
    out["score_other"] = _r(1 - grid.sum())
    # yarılar
    hx, hy = np.arange(ht.shape[0])[:, None], np.arange(ht.shape[1])[None, :]
    hd, htt = hx - hy, hx + hy
    out["ht_1x2"] = {"H": _r(ht[hd > 0].sum()), "D": _r(ht[hd == 0].sum()), "A": _r(ht[hd < 0].sum())}
    out["ht_ou"] = {str(l): _r(ht[htt > l].sum()) for l in (0.5, 1.5, 2.5)}
    lab = ["1", "X", "2"]
    out["htft"] = {f"{lab[i]}/{lab[j]}": _r(htft[i, j]) for i in range(3) for j in range(3)}
    # ikinci yarı (yalnızca 2. yarı golleri) — ft ve ht'nin farkının dağılımı J["h2"] varsa
    if "h2" in J:
        h2 = J["h2"]
        a, b = np.arange(h2.shape[0])[:, None], np.arange(h2.shape[1])[None, :]
        out["h2_1x2"] = {"H": _r(h2[a > b].sum()), "D": _r(h2[a == b].sum()), "A": _r(h2[a < b].sum())}
        out["h2_ou"] = {str(l): _r(h2[(a + b) > l].sum()) for l in (0.5, 1.5, 2.5)}
        out["more_goals_half"] = {"first": _r(J["half_cmp"][0]), "equal": _r(J["half_cmp"][1]), "second": _r(J["half_cmp"][2])} if "half_cmp" in J else None
    return out
