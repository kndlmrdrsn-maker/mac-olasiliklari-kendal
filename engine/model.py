"""Skor modelleri.

1) Takım gücü (tam maç): zaman ağırlıklı, ridge cezalı Poisson regresyonu
     log λ_ev  = μ + h + hücum_ev  − savunma_dep  (+ yeni takım etkisi)
     log λ_dep = μ     + hücum_dep − savunma_ev   (+ yeni takım etkisi)
   Ağırlık w = exp(−ξ · gün_farkı). Dixon–Coles ρ düzeltmesi isteğe bağlıdır ve
   yalnızca doğrulamada kazanım sağlarsa seçilir (bkz. backtest.py).

2) Yarı yapısı: İlk yarı golleri Poisson(λ·φ); ikinci yarı golleri
   Poisson(λ·(1−φ)·k[durum]) ve durum = devre sonu skor farkı (önde/eşit/geride).
   Tam maç skoru iki yarının toplamıdır. Böylece maç sonucu, yarı sonuçları,
   İY/MS, alt/üst, KG vb. TEK bir ortak olasılık tablosundan türetilir.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date

import numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson

MAXG = 10  # yarı başına takım gol üst sınırı (kuyruk olasılığı < 1e-6)


@dataclass
class Hyper:
    xi: float = 0.002          # günlük zaman sönümü (yarı ömür ≈ ln2/xi gün)
    ridge: float = 2.0         # hücum/savunma parametrelerine L2 ceza
    newcomer: bool = True      # lige yeni gelen takım için ortak ofset
    dc: bool = False           # Dixon–Coles düşük skor düzeltmesi
    alpha: float = 0.0         # log-oran harmanı: 0=yalnız Poisson güçleri, 1=yalnız Elo→gol
    window_days: int = 1500    # bu kadar eski maçlar eğitime girmez

    def key(self) -> str:
        return f"xi={self.xi},ridge={self.ridge},new={int(self.newcomer)},dc={int(self.dc)},alpha={self.alpha}"


@dataclass
class Fitted:
    hyper: Hyper
    teams: list[str]
    mu: float
    home: float
    att: np.ndarray
    dfn: np.ndarray
    new_att: float = 0.0
    new_def: float = 0.0
    rho: float = 0.0
    half: dict = field(default_factory=dict)
    trained_until: str = ""
    n_train: int = 0
    elo: dict = field(default_factory=dict)        # takım -> reyting (kesit anında)
    elo_coef: tuple = (0.0, 0.0, 0.0, 0.0)          # (a_h, b_h, a_a, b_a)

    def idx(self, t: str) -> int | None:
        try:
            return self.teams.index(t)
        except ValueError:
            return None

    def half_for(self, alpha: float) -> dict:
        """Yarı parametreleri, tahminde kullanılan (harmanlanmış) λ ile tutarlı biçimde tahmin edilir."""
        cache = self.__dict__.setdefault("_half_cache", {})
        if alpha not in cache:
            ms, lph, lpa, leh, lea, w = self._half_inputs
            lh = np.exp((1 - alpha) * np.log(lph) + alpha * leh)
            la = np.exp((1 - alpha) * np.log(lpa) + alpha * lea)
            cache[alpha] = fit_half_params(ms, lh, la, w)
        return cache[alpha]

    def elo_diff(self, home: str, away: str) -> float:
        from .baselines import ELO_HFA, ELO_NEW
        return self.elo.get(home, ELO_NEW) - self.elo.get(away, ELO_NEW) + ELO_HFA

    def rates(self, home: str, away: str, home_new: bool = False, away_new: bool = False,
              alpha: float | None = None) -> tuple[float, float]:
        alpha = self.hyper.alpha if alpha is None else alpha
        lph, lpa = self._prates(home, away, home_new, away_new)
        if alpha <= 0:
            return lph, lpa
        d = self.elo_diff(home, away) / 400
        ah, bh, aa, ba = self.elo_coef
        leh, lea = ah + bh * d, aa - ba * d
        return (float(np.exp((1 - alpha) * np.log(lph) + alpha * leh)),
                float(np.exp((1 - alpha) * np.log(lpa) + alpha * lea)))

    def _prates(self, home, away, home_new, away_new):
        i, j = self.idx(home), self.idx(away)
        ai = self.att[i] if i is not None else 0.0
        di = self.dfn[i] if i is not None else 0.0
        aj = self.att[j] if j is not None else 0.0
        dj = self.dfn[j] if j is not None else 0.0
        nh, na = float(home_new), float(away_new)
        lh = np.exp(self.mu + self.home + ai + nh * self.new_att - dj - na * self.new_def)
        la = np.exp(self.mu + aj + na * self.new_att - di - nh * self.new_def)
        return float(lh), float(la)


def newcomer_flags(matches: list[dict]) -> dict[tuple[str, str], bool]:
    """(sezon, takım) -> önceki (veride mevcut) sezonda ligde yoksa True."""
    by_season: dict[str, set] = {}
    for m in matches:
        by_season.setdefault(m["season"], set()).update((m["home"], m["away"]))
    seasons = sorted(by_season)
    out = {}
    for k, s in enumerate(seasons):
        prev = by_season[seasons[k - 1]] if k > 0 else None
        for t in by_season[s]:
            out[(s, t)] = bool(prev is not None and t not in prev)
    return out


def _train_rows(matches, cutoff: date, hyper: Hyper):
    rows = []
    for m in matches:
        if m["hg"] is None or m.get("awarded"):
            continue
        d = date.fromisoformat(m["date"])
        if d >= cutoff:
            continue  # sızıntı koruması: tahmin anından sonraki hiçbir maç eğitime girmez
        age = (cutoff - d).days
        if age > hyper.window_days:
            continue
        rows.append((m, np.exp(-hyper.xi * age)))
    return rows


def fit(matches: list[dict], cutoff: date, hyper: Hyper, newflags: dict | None = None) -> Fitted:
    rows = _train_rows(matches, cutoff, hyper)
    if len(rows) < 50:
        raise ValueError("Eğitim için yetersiz maç")
    newflags = newflags or {}
    teams = sorted({m["home"] for m, _ in rows} | {m["away"] for m, _ in rows})
    ix = {t: k for k, t in enumerate(teams)}
    n = len(teams)
    hi = np.array([ix[m["home"]] for m, _ in rows])
    ai = np.array([ix[m["away"]] for m, _ in rows])
    yh = np.array([m["hg"] for m, _ in rows], float)
    ya = np.array([m["ag"] for m, _ in rows], float)
    w = np.array([wt for _, wt in rows])
    nh = np.array([float(newflags.get((m["season"], m["home"]), False)) for m, _ in rows])
    na = np.array([float(newflags.get((m["season"], m["away"]), False)) for m, _ in rows])
    use_new = hyper.newcomer and (nh.sum() + na.sum()) > 0
    r = hyper.ridge
    W = w.sum()

    def unpack(p):
        mu, h = p[0], p[1]
        att, dfn = p[2:2 + n], p[2 + n:2 + 2 * n]
        pa, pd = (p[2 + 2 * n], p[3 + 2 * n]) if use_new else (0.0, 0.0)
        return mu, h, att, dfn, pa, pd

    def nll(p):
        mu, h, att, dfn, pa, pd = unpack(p)
        eh = mu + h + att[hi] + nh * pa - dfn[ai] - na * pd
        ea = mu + att[ai] + na * pa - dfn[hi] - nh * pd
        lh, la = np.exp(eh), np.exp(ea)
        f = (np.sum(w * (lh - yh * eh)) + np.sum(w * (la - ya * ea))) / W
        f += r * (np.sum(att ** 2) + np.sum(dfn ** 2)) / W
        rh, ra = w * (lh - yh) / W, w * (la - ya) / W  # dNLL/d eta
        g = np.zeros_like(p)
        g[0] = rh.sum() + ra.sum()
        g[1] = rh.sum()
        g[2:2 + n] = np.bincount(hi, rh, n) + np.bincount(ai, ra, n) + 2 * r * att / W
        g[2 + n:2 + 2 * n] = -np.bincount(ai, rh, n) - np.bincount(hi, ra, n) + 2 * r * dfn / W
        if use_new:
            g[2 + 2 * n] = np.sum(rh * nh) + np.sum(ra * na)
            g[3 + 2 * n] = -np.sum(rh * na) - np.sum(ra * nh)
        return f, g

    p0 = np.zeros(2 + 2 * n + (2 if use_new else 0))
    p0[0] = np.log(max(1e-3, (np.sum(w * yh) + np.sum(w * ya)) / (2 * W)))
    res = minimize(nll, p0, jac=True, method="L-BFGS-B", options={"maxiter": 500})
    mu, h, att, dfn, pa, pd = unpack(res.x)
    fm = Fitted(hyper=hyper, teams=teams, mu=float(mu), home=float(h), att=np.array(att), dfn=np.array(dfn),
                new_att=float(pa), new_def=float(pd), trained_until=cutoff.isoformat(), n_train=len(rows))
    lam_h = np.exp(mu + h + att[hi] + nh * pa - dfn[ai] - na * pd)
    lam_a = np.exp(mu + att[ai] + na * pa - dfn[hi] - nh * pd)
    fm.rho = _fit_rho(lam_h, lam_a, yh, ya, w)  # her zaman tahmin edilir; kullanımı hyper.dc'ye bağlı
    # Elo -> gol beklentisi (yalnızca kesitten önceki maçlar; her maçın farkı kendinden öncekilerle)
    from .baselines import Elo
    elo = Elo()
    pre = elo.run([m for m in matches if m["hg"] is not None and date.fromisoformat(m["date"]) < cutoff])
    fm.elo = dict(elo.ratings)
    dd = np.array([pre.get(m["id"], 0.0) for m, _ in rows]) / 400
    fm.elo_coef = _fit_elo_goals(dd, yh, ya, w)
    ah, bh, aa, ba = fm.elo_coef
    fm._half_inputs = ([m for m, _ in rows], lam_h, lam_a, ah + bh * dd, aa - ba * dd, w)
    fm.half = fm.half_for(hyper.alpha)
    return fm


def _fit_elo_goals(d, yh, ya, w):
    def glm(y, sign):
        def f(p):
            e = p[0] + sign * p[1] * d
            lam = np.exp(e)
            return np.sum(w * (lam - y * e)) / w.sum(), np.array([np.sum(w * (lam - y)), np.sum(w * (lam - y) * sign * d)]) / w.sum()
        r = minimize(f, [0.2, 0.5], jac=True, method="L-BFGS-B")
        return r.x
    a_h, b_h = glm(yh, 1.0)
    a_a, b_a = glm(ya, -1.0)
    return (float(a_h), float(b_h), float(a_a), float(b_a))


def _dc_tau(x, y, lh, la, rho):
    t = np.ones_like(lh)
    t = np.where((x == 0) & (y == 0), 1 - lh * la * rho, t)
    t = np.where((x == 0) & (y == 1), 1 + lh * rho, t)
    t = np.where((x == 1) & (y == 0), 1 + la * rho, t)
    t = np.where((x == 1) & (y == 1), 1 - rho, t)
    return t


def _fit_rho(lh, la, yh, ya, w) -> float:
    best, br = None, 0.0
    for rho in np.linspace(-0.25, 0.15, 41):
        t = _dc_tau(yh, ya, lh, la, rho)
        if np.any(t <= 0):
            continue
        v = -np.sum(w * np.log(t))
        if best is None or v < best:
            best, br = v, rho
    return float(br)


# ---- Yarı parametreleri -------------------------------------------------------

def _state(diff: int) -> int:
    """Ev sahibinin bakışıyla devre durumu: 0=ev önde, 1=eşit, 2=ev geride."""
    return 0 if diff > 0 else (1 if diff == 0 else 2)


DEFAULT_HALF = {"phi_h": 0.45, "phi_a": 0.45, "k_h": [1.0, 1.0, 1.0], "k_a": [1.0, 1.0, 1.0], "n": 0}


def fit_half_params(ms: list[dict], lam_h, lam_a, w) -> dict:
    """φ ve durum çarpanlarını devre skoru olan eğitim maçlarından (ağırlıklı ML) tahmin eder."""
    sel = [k for k, m in enumerate(ms) if m.get("hthg") is not None]
    if len(sel) < 150:
        return dict(DEFAULT_HALF)
    sel = np.array(sel)
    lh, la, ww = lam_h[sel], lam_a[sel], w[sel]
    h1 = np.array([ms[k]["hthg"] for k in sel], float)
    a1 = np.array([ms[k]["htag"] for k in sel], float)
    h2 = np.array([ms[k]["hg"] for k in sel], float) - h1
    a2 = np.array([ms[k]["ag"] for k in sel], float) - a1
    st = np.array([_state(int(x - y)) for x, y in zip(h1, a1)])
    # kapalı biçimli ML: φ = Σw·g1 / Σw·λ ;  k_s = Σw·g2 / Σw·λ(1−φ)  (durum içinde)
    out = {"n": int(len(sel))}
    for side, lam, g1, g2 in (("h", lh, h1, h2), ("a", la, a1, a2)):
        # ortak çözüm: φ ve k birbirine bağlı; birkaç sabit nokta iterasyonu yeterli
        phi, k = 0.45, np.ones(3)
        for _ in range(50):
            phi_prev = phi
            kk = k[st]
            # φ için tek boyutlu ML: türev = Σw[g1/φ − λ − g2/(1−φ) + λ·kk] = 0
            lo, hi_ = 0.2, 0.7
            for _ in range(60):
                mid = (lo + hi_) / 2
                dv = np.sum(ww * (g1 / mid - lam - g2 / (1 - mid) + lam * kk))
                lo, hi_ = (mid, hi_) if dv > 0 else (lo, mid)
            phi = (lo + hi_) / 2
            k = np.array([np.sum(ww[st == s] * g2[st == s]) / max(1e-9, np.sum(ww[st == s] * lam[st == s] * (1 - phi)))
                          if np.any(st == s) else 1.0 for s in range(3)])
            if abs(phi - phi_prev) < 1e-7:
                break
        out[f"phi_{side}"] = float(phi)
        out[f"k_{side}"] = [float(x) for x in k]
    return out


# ---- Ortak dağılım ------------------------------------------------------------

def _pmf(lam: float) -> np.ndarray:
    return poisson.pmf(np.arange(MAXG + 1), lam)


def half_matrix(lh: float, la: float) -> np.ndarray:
    return np.outer(_pmf(lh), _pmf(la))


def joint(lam_h: float, lam_a: float, half: dict, rho: float = 0.0,
          ht_rem: float = 1.0, h2_rem: float = 1.0, cur=(0, 0), ht_score=None) -> dict:
    """Kalan maç için ortak dağılım.

    ht_rem: ilk yarının kalan oranı (0..1), h2_rem: ikinci yarının kalan oranı.
    cur: mevcut skor. ht_score: devre skoru biliniyorsa (ikinci yarıdaysak) verilir.
    Dönüş: {"ht": P(devre skoru), "ft": P(maç sonu skoru), "htft": 3x3}
    Not: ρ (Dixon–Coles) yalnızca maç önünde (ht_rem=1, h2_rem=1) uygulanır.
    """
    phi_h, phi_a = half["phi_h"], half["phi_a"]
    kh, ka = half["k_h"], half["k_a"]
    N = 2 * MAXG + 1 + max(cur)
    ft = np.zeros((N + MAXG, N + MAXG))
    ht = np.zeros((MAXG + 1 + cur[0], MAXG + 1 + cur[1]))
    htft = np.zeros((3, 3))
    if ht_score is None:
        P1 = half_matrix(lam_h * phi_h * ht_rem, lam_a * phi_a * ht_rem)
        base = (cur[0], cur[1])
    else:
        P1 = np.zeros((1, 1))
        P1[0, 0] = 1.0
        base = (ht_score[0], ht_score[1])
    # ikinci yarı matrisleri: durum başına önceden hesapla
    P2 = {}
    for s in range(3):
        P2[s] = half_matrix(lam_h * (1 - phi_h) * kh[s] * h2_rem, lam_a * (1 - phi_a) * ka[s] * h2_rem)
    g2_off = (cur[0] - ht_score[0], cur[1] - ht_score[1]) if ht_score is not None else (0, 0)
    h2 = np.zeros((MAXG + 1, MAXG + 1))      # yalnızca (kalan) 2. yarı golleri
    T2 = {s: np.array([np.trace(np.fliplr(P2[s]), offset=MAXG - t) for t in range(2 * MAXG + 1)]) for s in range(3)}
    half_cmp = np.zeros(3)                   # P(1Y gol > 2Y), eşit, 1Y < 2Y
    for a in range(P1.shape[0]):
        for b in range(P1.shape[1]):
            p = P1[a, b]
            if p < 1e-14:
                continue
            H, A = base[0] + a, base[1] + b
            ht[H, A] += p
            s = _state(H - A)
            fa, fb = H + g2_off[0], A + g2_off[1]
            ft[fa:fa + MAXG + 1, fb:fb + MAXG + 1] += p * P2[s]
            h2 += p * P2[s]
            g1 = H + A
            half_cmp += p * np.array([T2[s][:g1].sum(), T2[s][g1] if g1 < len(T2[s]) else 0.0, T2[s][g1 + 1:].sum()])
    if rho and ht_rem == 1.0 and h2_rem == 1.0 and cur == (0, 0) and ht_score is None:
        # DC düzeltmesini tam maç düşük skorlarına uygula, İY/MS'yi orantılı yeniden ölçekle
        lh, la = lam_h, lam_a
        adj = {(0, 0): 1 - lh * la * rho, (0, 1): 1 + lh * rho, (1, 0): 1 + la * rho, (1, 1): 1 - rho}
        ft_old = ft.copy()
        for (x, y), t in adj.items():
            ft[x, y] *= t
        ft /= ft.sum()
        scale = np.divide(ft, ft_old, out=np.ones_like(ft), where=ft_old > 0)
    else:
        scale = None
    # İY/MS: ft'yi devre durumuna göre ayrıştırarak yeniden kur
    for a in range(P1.shape[0]):
        for b in range(P1.shape[1]):
            p = P1[a, b]
            if p < 1e-14:
                continue
            H, A = base[0] + a, base[1] + b
            s = _state(H - A)
            fa, fb = H + g2_off[0], A + g2_off[1]
            blk = p * P2[s]
            if scale is not None:
                blk = blk * scale[fa:fa + MAXG + 1, fb:fb + MAXG + 1]
            xs = np.arange(fa, fa + MAXG + 1)[:, None]
            ys = np.arange(fb, fb + MAXG + 1)[None, :]
            d = xs - ys
            htft[s, 0] += blk[d > 0].sum()
            htft[s, 1] += blk[d == 0].sum()
            htft[s, 2] += blk[d < 0].sum()
    if scale is not None:
        # DC yalnızca maç sonu tablosunu değiştirir: İY/MS'yi hem İY (satır) hem MS (sütun)
        # marjinallerine oransal uydurma (IPF) ile tam tutarlı hale getir
        X, Y = np.arange(ft.shape[0])[:, None], np.arange(ft.shape[1])[None, :]
        col = np.array([ft[X > Y].sum(), ft[X == Y].sum(), ft[X < Y].sum()])
        hx, hy = np.arange(ht.shape[0])[:, None], np.arange(ht.shape[1])[None, :]
        row = np.array([ht[hx > hy].sum(), ht[hx == hy].sum(), ht[hx < hy].sum()])
        for _ in range(200):
            htft *= (row / htft.sum(1))[:, None]
            htft *= (col / htft.sum(0))[None, :]
            if np.abs(htft.sum(1) - row).max() < 1e-10:
                break
    return {"ht": ht, "ft": ft, "htft": htft, "h2": h2, "half_cmp": half_cmp}


def to_dict(fm: Fitted) -> dict:
    return {"hyper": asdict(fm.hyper), "teams": fm.teams, "mu": fm.mu, "home": fm.home,
            "att": fm.att.tolist(), "def": fm.dfn.tolist(), "new_att": fm.new_att, "new_def": fm.new_def,
            "rho": fm.rho, "half": fm.half, "trained_until": fm.trained_until, "n_train": fm.n_train}


def next_goal(lam_h: float, lam_a: float, half: dict, ht_rem: float, h2_rem: float, cur=(0, 0), ht_score=None) -> dict:
    """Bir sonraki golü kim atar / başka gol olmaz. Parçalı sabit yoğunluk:
    (1) ilk yarının kalanı, (2) ikinci yarının kalanı (oranlar devre durumuna bağlı)."""
    if ht_score is None:
        a1, b1 = lam_h * half["phi_h"] * ht_rem, lam_a * half["phi_a"] * ht_rem
        s = _state(cur[0] - cur[1])  # 1. yarıda başka gol olmazsa devre durumu = mevcut durum
    else:
        a1 = b1 = 0.0
        s = _state(ht_score[0] - ht_score[1])
    a2 = lam_h * (1 - half["phi_h"]) * half["k_h"][s] * h2_rem
    b2 = lam_a * (1 - half["phi_a"]) * half["k_a"][s] * h2_rem
    t1, t2 = a1 + b1, a2 + b2
    e1, e2 = np.exp(-t1), np.exp(-t2)
    ph = (a1 / t1 * (1 - e1) if t1 > 0 else 0.0) + e1 * (a2 / t2 * (1 - e2) if t2 > 0 else 0.0)
    pa = (b1 / t1 * (1 - e1) if t1 > 0 else 0.0) + e1 * (b2 / t2 * (1 - e2) if t2 > 0 else 0.0)
    return {"H": float(ph), "A": float(pa), "none": float(e1 * e2)}


def live_state(minute: float, cur=(0, 0), ht_score=None) -> dict:
    """Dakika → kalan yarı oranları. 45+ uzatmalar 45'e, 90+ uzatmalar 90'a sayılır."""
    t = max(0.0, min(90.0, float(minute)))
    if t < 45 and ht_score is None:
        return {"ht_rem": (45 - t) / 45, "h2_rem": 1.0, "cur": tuple(cur), "ht_score": None}
    hs = tuple(ht_score) if ht_score is not None else tuple(cur)
    return {"ht_rem": 0.0, "h2_rem": (90 - max(t, 45)) / 45, "cur": tuple(cur), "ht_score": hs}
