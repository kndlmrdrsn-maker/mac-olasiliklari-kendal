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

    @classmethod
    def from_key(cls, k: str, window_days: int = 1500) -> "Hyper":
        d = dict(x.split("=") for x in k.split(","))
        return cls(xi=float(d["xi"]), ridge=float(d["ridge"]), newcomer=d["new"] == "1", dc=d["dc"] == "1",
                   alpha=float(d["alpha"]), window_days=window_days)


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

    def rho_for(self, alpha: float) -> float:
        """Dixon–Coles ρ, tahminde kullanılan harmanlanmış λ'larla tahmin edilir."""
        cache = self.__dict__.setdefault("_rho_cache", {})
        if alpha not in cache:
            ms, lph, lpa, leh, lea, w = self._half_inputs
            lh = np.exp((1 - alpha) * np.log(lph) + alpha * leh)
            la = np.exp((1 - alpha) * np.log(lpa) + alpha * lea)
            yh = np.array([m["hg"] for m in ms], float)
            ya = np.array([m["ag"] for m in ms], float)
            cache[alpha] = _fit_rho(lh, la, yh, ya, w)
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


# Kullanılabilirlik kuralı. "strict": tarihi yaklaşık (Wikipedia'dan tamamlanmış) sonuçlar ancak
# sistemin sonucu ilk gördüğü günden / sezon sonundan sonra bilinir (m["avail"]). "date": eski varsayım,
# yalnızca duyarlılık sınavı için.
AVAIL_MODE = {"mode": "strict"}


def known_before(m: dict, cutoff: date) -> bool:
    """Sonuç, cutoff gününden önce (tahmin anında) biliniyor muydu?"""
    if m["hg"] is None or m["date"] >= cutoff.isoformat():
        return False
    if AVAIL_MODE["mode"] == "strict" and m.get("avail") and m["avail"] > cutoff.isoformat():
        return False
    return True


def stoppage_estimate(ms: list[dict], cutoff: date | None = None) -> tuple[float, float]:
    """Yarıların ortalama uzatma süresi (dakika), gol dakikası bilinen geçmiş maçlardan moment tahmini:
    uzatma golleri / (normal sürede dakika başına gol). Veri azsa (0, 0)."""
    n1 = s1 = n2 = s2 = 0
    for m in ms:
        if m.get("goals") is None or m["hg"] is None or (cutoff and not known_before(m, cutoff)):
            continue
        for g in m["goals"]:
            if g["min"] <= 45:
                if g["min"] == 45 and g.get("extra"):
                    s1 += 1
                else:
                    n1 += 1
            elif g["min"] <= 90:
                if g["min"] == 90 and g.get("extra"):
                    s2 += 1
                else:
                    n2 += 1
    if n1 < 200 or n2 < 200:
        return (0.0, 0.0)
    return (round(s1 / (n1 / 45), 2), round(s2 / (n2 / 45), 2))


def _train_rows(matches, cutoff: date, hyper: Hyper):
    rows = []
    for m in matches:
        if m["hg"] is None or m.get("awarded"):
            continue
        d = date.fromisoformat(m["date"])
        if not known_before(m, cutoff):
            continue  # sızıntı koruması: tahmin anında bilinmeyen hiçbir sonuç eğitime girmez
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
    res = minimize(nll, p0, jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    gmax = float(np.max(np.abs(res.jac))) if res.jac is not None else np.inf
    if not np.all(np.isfinite(res.x)) or (not res.success and gmax > 1e-4):
        raise ValueError(f"Model optimizasyonu yakınsamadı: {res.message} (|∇|max={gmax:.2e})")
    mu, h, att, dfn, pa, pd = unpack(res.x)
    fm = Fitted(hyper=hyper, teams=teams, mu=float(mu), home=float(h), att=np.array(att), dfn=np.array(dfn),
                new_att=float(pa), new_def=float(pd), trained_until=cutoff.isoformat(), n_train=len(rows))
    lam_h = np.exp(mu + h + att[hi] + nh * pa - dfn[ai] - na * pd)
    lam_a = np.exp(mu + att[ai] + na * pa - dfn[hi] - nh * pd)
    # Elo -> gol beklentisi (yalnızca kesitten önceki maçlar; her maçın farkı kendinden öncekilerle)
    from .baselines import Elo
    elo = Elo()
    pre = elo.run([m for m in matches if known_before(m, cutoff)])
    fm.elo = dict(elo.ratings)
    dd = np.array([pre.get(m["id"], 0.0) for m, _ in rows]) / 400
    fm.elo_coef = _fit_elo_goals(dd, yh, ya, w)
    ah, bh, aa, ba = fm.elo_coef
    fm._half_inputs = ([m for m, _ in rows], lam_h, lam_a, ah + bh * dd, aa - ba * dd, w)
    fm.half = fm.half_for(hyper.alpha)
    fm.rho = fm.rho_for(hyper.alpha)  # her zaman tahmin edilir; kullanımı hyper.dc'ye bağlı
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


def tau_table(lh: float, la: float, rho: float) -> dict:
    """Dixon–Coles düşük skor çarpanları. ρ, bütün çarpanlar pozitif kalacak aralığa kırpılır."""
    if not rho:
        return {}
    lo = -0.99 / max(lh, la, 1e-9)
    hi = 0.99 * min(1.0, 1.0 / max(lh * la, 1e-9))
    r = float(min(max(rho, lo), hi))
    return {(0, 0): 1 - lh * la * r, (0, 1): 1 + lh * r, (1, 0): 1 + la * r, (1, 1): 1 - r}


_I = np.arange(MAXG + 1)[:, None]
_J = np.arange(MAXG + 1)[None, :]


def joint(lam_h: float, lam_a: float, half: dict, rho: float = 0.0,
          ht_rem: float = 1.0, h2_rem: float = 1.0, cur=(0, 0), ht_score=None) -> dict:
    """Kalan maç için ortak dağılım (yarı yolları üzerinden).

    ht_rem / h2_rem: yarıların kalan oranı (0..1). cur: mevcut skor. ht_score: devre skoru (2. yarıdaysak).
    Dixon–Coles (ρ≠0) her yol için maç sonu skoruna bağlı τ(maç sonu) ile yeniden ağırlıklandırma olarak
    uygulanır; maç sonu, devre, İY/MS, 2. yarı, yarı karşılaştırması ve yarı olayları AYNI ağırlıklı
    yol ölçüsünden türetilir. Canlı durumda da aynı τ kullanılır; 0. dakika ve 0-0'da sonuç maç önü
    dağılımıyla birebir aynıdır. τ maç önü λ'larıyla hesaplanır.
    Dönüş: ht, ft, htft (3x3), h2 (kalan 2. yarı golleri), half_cmp, halves, dc (canlı sıradaki gol için).
    """
    phi_h, phi_a = half["phi_h"], half["phi_a"]
    kh, ka = half["k_h"], half["k_a"]
    tau = tau_table(lam_h, lam_a, rho)
    N = 2 * MAXG + 1 + max(cur)
    ft = np.zeros((N + MAXG, N + MAXG))
    ht = np.zeros((MAXG + 1 + cur[0], MAXG + 1 + cur[1]))
    htft = np.zeros((3, 3))
    h2 = np.zeros((MAXG + 1, MAXG + 1))
    half_cmp = np.zeros(3)                   # P(1Y gol > 2Y), eşit, 1Y < 2Y
    hv = np.zeros(5)                         # iki yarıda gol, ev/dep iki yarıda gol, ev/dep iki yarıyı kazanır
    if ht_score is None:
        P1 = half_matrix(lam_h * phi_h * ht_rem, lam_a * phi_a * ht_rem)
        base = (cur[0], cur[1])
    else:
        P1 = np.ones((1, 1))
        base = (ht_score[0], ht_score[1])
    P2 = {s: half_matrix(lam_h * (1 - phi_h) * kh[s] * h2_rem, lam_a * (1 - phi_a) * ka[s] * h2_rem) for s in range(3)}
    g2 = (cur[0] - ht_score[0], cur[1] - ht_score[1]) if ht_score is not None else (0, 0)
    G2h, G2a = _I + g2[0], _J + g2[1]        # 2. yarı golleri (önceden atılanlar dahil)
    base_low = {}
    for a in range(P1.shape[0]):
        for b in range(P1.shape[1]):
            p = P1[a, b]
            if p < 1e-14:
                continue
            H, A = base[0] + a, base[1] + b
            s = _state(H - A)
            fa, fb = H + g2[0], A + g2[1]
            blk = p * P2[s]
            if tau and fa <= 1 and fb <= 1:
                blk = blk.copy()
                for (x, y), t in tau.items():
                    if x >= fa and y >= fb:
                        base_low[(x, y)] = base_low.get((x, y), 0.0) + blk[x - fa, y - fb]
                        blk[x - fa, y - fb] *= t
            tot = blk.sum()
            ft[fa:fa + MAXG + 1, fb:fb + MAXG + 1] += blk
            ht[H, A] += tot
            h2 += blk
            D = (fa + _I) - (fb + _J)
            htft[s] += (blk[D > 0].sum(), blk[D == 0].sum(), blk[D < 0].sum())
            n2 = G2h + G2a
            g1 = H + A
            half_cmp += (blk[n2 < g1].sum(), blk[n2 == g1].sum(), blk[n2 > g1].sum())
            if g1 > 0:
                hv[0] += blk[n2 > 0].sum()
            if H > 0:
                hv[1] += blk[(G2h > 0) & (G2a >= 0)].sum()
            if A > 0:
                hv[2] += blk[(G2a > 0) & (G2h >= 0)].sum()
            if H > A:
                hv[3] += blk[G2h > G2a].sum()
            if A > H:
                hv[4] += blk[G2a > G2h].sum()
    Z = ft.sum()
    out = {"ht": ht / Z, "ft": ft / Z, "htft": htft / Z, "h2": h2 / Z, "half_cmp": half_cmp / Z,
           "halves": {"goal_both": hv[0] / Z, "home_scores_both": hv[1] / Z, "away_scores_both": hv[2] / Z,
                      "home_wins_both": hv[3] / Z, "away_wins_both": hv[4] / Z},
           "dc": {"tau": tau, "base_low": base_low, "Z": float(Z)}}
    return out


def to_dict(fm: Fitted) -> dict:
    return {"hyper": asdict(fm.hyper), "teams": fm.teams, "mu": fm.mu, "home": fm.home,
            "att": fm.att.tolist(), "def": fm.dfn.tolist(), "new_att": fm.new_att, "new_def": fm.new_def,
            "rho": fm.rho, "half": fm.half, "trained_until": fm.trained_until, "n_train": fm.n_train}


def next_goal(lam_h: float, lam_a: float, half: dict, ht_rem: float, h2_rem: float, cur=(0, 0), ht_score=None,
              dc: dict | None = None) -> dict:
    """Bir sonraki golü kim atar / başka gol olmaz. Parçalı sabit yoğunluk:
    (1) ilk yarının kalanı, (2) ikinci yarının kalanı (oranlar devre durumuna bağlı).
    dc verilirse (joint()['dc']) aynı τ yeniden ağırlıklandırması uygulanır: 'başka gol olmaz'
    olasılığı ortak dağılımdaki P(maç sonu = mevcut skor) ile birebir aynı olur."""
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
    pn = e1 * e2
    if dc and dc.get("tau"):
        ph, pa, pn = _dc_next(ph, pa, pn, tuple(cur), dc)
    return {"H": float(ph), "A": float(pa), "none": float(pn)}


def _dc_next(ph, pa, pn, cur, dc):
    """τ ağırlıklı yol ölçüsünde sıradaki gol. Düşük skorlu son durumlar için P(sıradaki=X, son=f):
    son = mevcut → gol yok; son = mevcut+(1,0)/(0,1) → tek gol, kesin; 0-0'dan 1-1 → iki takımın
    tek gollerinin sırası simetrik (½)."""
    tau, low, Z = dc["tau"], dc["base_low"], dc["Z"]
    for f, base_p in low.items():
        c = (tau[f] - 1) * base_p
        d = (f[0] - cur[0], f[1] - cur[1])
        if d == (0, 0):
            pn += c
        elif d == (1, 0):
            ph += c
        elif d == (0, 1):
            pa += c
        elif d == (1, 1):
            ph += c / 2
            pa += c / 2
    return ph / Z, pa / Z, pn / Z


def live_state(minute: float, cur=(0, 0), ht_score=None, stop=(0.0, 0.0)) -> dict:
    """Dakika → kalan yarı oranları. stop = yarıların beklenen uzatma süresi (dakika; veriden ölçülür).
    Yarı yoğunlukları uzatmalar dahil bütün yarıya aittir; bu yüzden 45' öncesi kalan oran
    (45+u1−t)/(45+u1), ikinci yarıda (90+u2−t)/(45+u2). 90' anında uzatma süresi hâlâ kalır;
    dakika > 90 + u2 maçın bitişidir."""
    u1, u2 = stop
    t = max(0.0, float(minute))
    if t < 45 and ht_score is None:
        return {"ht_rem": (45 + u1 - t) / (45 + u1), "h2_rem": 1.0, "cur": tuple(cur), "ht_score": None}
    hs = tuple(ht_score) if ht_score is not None else tuple(cur)
    rem = max(0.0, (90 + u2 - max(t, 45)) / (45 + u2))
    return {"ht_rem": 0.0, "h2_rem": rem, "cur": tuple(cur), "ht_score": hs}
