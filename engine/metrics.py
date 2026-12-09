"""Olasılık değerlendirme ölçüleri (Gneiting & Raftery 2007 çerçevesi)."""
from __future__ import annotations

import numpy as np

EPS = 1e-12


def logloss(p_true: np.ndarray) -> float:
    return float(np.mean(-np.log(np.clip(p_true, EPS, 1))))


def brier_multi(P: np.ndarray, y: np.ndarray) -> float:
    """P: (n,k) olasılıklar, y: (n,) sınıf indeksleri. Sınıflar üzerinden kare toplamı."""
    Y = np.zeros_like(P)
    Y[np.arange(len(y)), y] = 1
    return float(np.mean(np.sum((P - Y) ** 2, axis=1)))


def rps(P: np.ndarray, y: np.ndarray) -> float:
    """Sıralı olasılık skoru (1X2 için H<D<A sırası)."""
    Y = np.zeros_like(P)
    Y[np.arange(len(y)), y] = 1
    cP, cY = np.cumsum(P, 1)[:, :-1], np.cumsum(Y, 1)[:, :-1]
    return float(np.mean(np.sum((cP - cY) ** 2, axis=1) / (P.shape[1] - 1)))


def reliability(p: np.ndarray, o: np.ndarray, bins: int = 10) -> dict:
    """İkili olaylar için güvenilirlik eğrisi ve ECE."""
    edges = np.linspace(0, 1, bins + 1)
    rows, ece = [], 0.0
    for i in range(bins):
        sel = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= edges[i + 1])
        n = int(sel.sum())
        if n == 0:
            continue
        mp, mo = float(p[sel].mean()), float(o[sel].mean())
        rows.append({"bin": i, "n": n, "pred": round(mp, 4), "obs": round(mo, 4)})
        ece += n / len(p) * abs(mp - mo)
    return {"bins": rows, "ece": round(float(ece), 4), "n": int(len(p))}
