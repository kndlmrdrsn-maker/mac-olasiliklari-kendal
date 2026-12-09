"""Kıyas (temel) modelleri: lig frekansları ve Elo + sıralı lojit."""
from __future__ import annotations

from datetime import date

import numpy as np
from scipy.optimize import minimize

ELO_K, ELO_HFA, ELO_NEW = 20.0, 60.0, 1450.0


def _state(diff: int) -> int:
    return 0 if diff > 0 else (1 if diff == 0 else 2)


class Climatology:
    """Eğitim dönemindeki (son ~2 yıl) göreli frekanslar. 'Bilgisiz' referans."""

    def __init__(self, matches, cutoff: date, days: int = 730):
        rows = [m for m in matches if m["hg"] is not None and not m.get("awarded")
                and 0 < (cutoff - date.fromisoformat(m["date"])).days <= days]
        if len(rows) < 50:
            rows = [m for m in matches if m["hg"] is not None and not m.get("awarded")
                    and date.fromisoformat(m["date"]) < cutoff]
        hg = np.array([m["hg"] for m in rows])
        ag = np.array([m["ag"] for m in rows])
        self.p1x2 = np.array([(hg > ag).mean(), (hg == ag).mean(), (hg < ag).mean()])
        self.ou25 = float(((hg + ag) > 2.5).mean())
        self.btts = float(((hg > 0) & (ag > 0)).mean())
        sc = np.full((11, 11), 0.5)  # Laplace yumuşatma
        for x, y in zip(hg, ag):
            if x <= 10 and y <= 10:
                sc[x, y] += 1
        self.score = sc / sc.sum()
        ht = [m for m in rows if m.get("hthg") is not None]
        if ht:
            d = np.array([m["hthg"] - m["htag"] for m in ht])
            self.ht1x2 = np.array([(d > 0).mean(), (d == 0).mean(), (d < 0).mean()])
            # İY durumuna koşullu maç sonucu (canlı temel model)
            cond = np.ones((3, 3))
            hf = np.full((3, 3), 0.5)
            for m in ht:
                s = _state(m["hthg"] - m["htag"])
                f = _state(m["hg"] - m["ag"])
                cond[s, f] += 1
                hf[s, f] += 1
            self.ft_given_ht = cond / cond.sum(1, keepdims=True)
            self.htft = hf / hf.sum()
        else:
            self.ht1x2 = np.array([1 / 3] * 3)
            self.ft_given_ht = np.full((3, 3), 1 / 3)
            self.htft = np.full((3, 3), 1 / 9)


class Elo:
    """Gol farkı ağırlıklı Elo; sezon başında ortalamaya 1/3 geri çekme.
    Olasılığa çeviri: eğitim verisinde tahmin edilen sıralı lojit (H/D/A)."""

    def __init__(self, k: float = ELO_K, hfa: float = ELO_HFA, new_rating: float = ELO_NEW):
        self.k, self.hfa, self.new = k, hfa, new_rating

    def run(self, matches) -> dict:
        """Her oynanmış maç için maç ÖNCESİ (ev − dep + hfa) farkını döndürür."""
        R: dict[str, float] = {}
        season = None
        pre = {}
        for m in sorted((m for m in matches if m["hg"] is not None and not m.get("awarded")),
                        key=lambda m: (m["date"], m["id"])):
            if m["season"] != season:
                season = m["season"]
                if R:
                    mean = np.mean(list(R.values()))
                    R = {t: r - (r - mean) / 3 for t, r in R.items()}
            rh = R.setdefault(m["home"], self.new)
            ra = R.setdefault(m["away"], self.new)
            d = rh - ra + self.hfa
            pre[m["id"]] = d
            e = 1 / (1 + 10 ** (-d / 400))
            s = 1.0 if m["hg"] > m["ag"] else (0.5 if m["hg"] == m["ag"] else 0.0)
            gd = abs(m["hg"] - m["ag"])
            g = 1 if gd <= 1 else (1.5 if gd == 2 else (11 + gd) / 8)
            R[m["home"]] = rh + self.k * g * (s - e)
            R[m["away"]] = ra - self.k * g * (s - e)
        self.ratings = R
        return pre

    @staticmethod
    def fit_ordered(d: np.ndarray, y: np.ndarray) -> np.ndarray:
        """y: 0=H,1=D,2=A. P(A)=σ(θ1−βd), P(A∪D)=σ(θ2−βd)."""
        def nll(p):
            t1, gap, b = p
            t2 = t1 + np.exp(gap)
            pa = 1 / (1 + np.exp(-(t1 - b * d)))
            pad = 1 / (1 + np.exp(-(t2 - b * d)))
            P = np.stack([1 - pad, pad - pa, pa], 1)
            return -np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-12, 1)))
        r = minimize(nll, [-1.0, 0.0, 0.005], method="Nelder-Mead", options={"maxiter": 4000, "xatol": 1e-6, "fatol": 1e-9})
        return r.x

    @staticmethod
    def probs(theta, d: np.ndarray) -> np.ndarray:
        t1, gap, b = theta
        t2 = t1 + np.exp(gap)
        pa = 1 / (1 + np.exp(-(t1 - b * d)))
        pad = 1 / (1 + np.exp(-(t2 - b * d)))
        return np.stack([1 - pad, pad - pa, pa], 1)
