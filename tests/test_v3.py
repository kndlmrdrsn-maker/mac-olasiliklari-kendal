"""v3: denetim düzeltmeleri — kullanılabilirlik, veri kalitesi, uzatma, karne, kesinti koruması."""
import json
from datetime import date

import numpy as np

from engine import model as M
from engine.data import _quality_pass
from engine.model import Hyper, fit, known_before, live_state, stoppage_estimate
from engine.scorecard import merge, scorecard
from tests.test_engine import HALF, _synthetic


def test_known_before_strict_vs_date():
    m = {"hg": 1, "ag": 0, "date": "2024-03-01", "avail": "2024-07-01"}
    assert not known_before(m, date(2024, 4, 1))
    M.AVAIL_MODE["mode"] = "date"
    try:
        assert known_before(m, date(2024, 4, 1))
    finally:
        M.AVAIL_MODE["mode"] = "strict"
    assert known_before(m, date(2024, 7, 2))
    assert not known_before({"hg": None, "ag": None, "date": "2024-01-01"}, date(2025, 1, 1))


def test_approx_dated_results_do_not_leak_into_fit():
    ms = _synthetic()
    cutoff = date(2023, 6, 1)
    h = Hyper(alpha=0.5)
    flags = M.newcomer_flags(ms)
    f1 = fit([m for m in ms if m["date"] < "2023-03-01"], cutoff, h, flags)
    # Mart–Mayıs sonuçları yaklaşık tarihli ve sezon sonunda bilinir → kesitte eğitime girmemeli
    ms2 = [dict(m, avail="2023-07-01", date_approx=True) if "2023-03-01" <= m["date"] < "2023-06-01" else m for m in ms]
    f2 = fit(ms2, cutoff, h, flags)
    assert f1.rates("t1", "t2") == f2.rates("t1", "t2") and f1.n_train == f2.n_train


def _mk(i, season, d, h, a, hg, ag, hth=None, hta=None, goals=None, src="openfootball"):
    return {"id": f"x{i}", "season": season, "date": d, "home": h, "away": a, "hg": hg, "ag": ag,
            "hthg": hth, "htag": hta, "goals": goals, "source": src, "time": None}


def test_quality_pass(tmp_path, monkeypatch):
    import engine.data as D
    monkeypatch.setattr(D, "STATE_DIR", tmp_path)
    ms = [_mk(1, "2025-26", "2025-09-01", "a", "b", 2, 1, 1, 0, []),
          _mk(2, "2025-26", "2025-09-01", "a", "b", 2, 1, 1, 0, []),          # yinelenen satır
          _mk(3, "2025-26", "2025-09-08", "c", "d", 1, 0, 2, 0, []),          # devre > maç sonu
          _mk(4, "2025-26", "2025-09-08", "b", "a", 0, 0, 0, 0, []),          # türetilmiş 0-0 devre
          _mk(5, "2025-26", "2025-09-15", "d", "c", 3, 1, None, None, None),  # devre verisi yok
          dict(_mk(6, "2025-26", "2025-09-20", "a", "c", 1, 1, src="wikipedia"), date_approx=True)]
    rep = {"seasons": {}, "errors": []}
    _quality_pass("xx", ms, rep, date(2025, 12, 1))
    assert len(ms) == 5 and "yinelenen" in rep["quality"]["issues"][0]
    m3 = next(m for m in ms if m["id"] == "x3")
    assert m3["hthg"] is None and m3["goals"] is None
    m4 = next(m for m in ms if m["id"] == "x4")
    assert m4["hthg"] is None  # sezonun diğer maçlarında devre kapsamı tam değil → türetilmiş 0-0 düşer
    m6 = next(m for m in ms if m["id"] == "x6")
    assert m6["avail"] == "2025-12-02"  # sistem ilk görmedi: bugün + 1 (sezon sonundan önce)


def test_stoppage_estimate_and_live_state():
    goals = [{"min": 30, "extra": 0, "team": "H"}] * 3 + [{"min": 45, "extra": 2, "team": "A"}]
    ms = [{"hg": 3, "ag": 1, "date": "2024-01-01", "goals": [g for g in goals]} for _ in range(100)]
    ms += [{"hg": 1, "ag": 0, "date": "2024-01-01", "goals": [{"min": 70, "extra": 0, "team": "H"}] * 3 + [{"min": 90, "extra": 4, "team": "H"}]} for _ in range(100)]
    u1, u2 = stoppage_estimate(ms)
    assert abs(u1 - 1 / (3 / 45)) < 0.01 and abs(u2 - 15.0) < 0.01
    st = live_state(90, (1, 0), (1, 0), (2.0, 5.0))
    assert abs(st["h2_rem"] - 5 / 50) < 1e-12        # 90. dakikada uzatma hâlâ oynanıyor
    assert live_state(96, (1, 0), (1, 0), (2.0, 5.0))["h2_rem"] == 0


def test_scorecard_counts_and_merge():
    recs = []
    for k in range(60):
        hg, ag = (2, 0) if k % 3 == 0 else ((1, 1) if k % 3 == 1 else (0, 1))
        recs.append({"lh": 1.6, "la": 0.9, "half": HALF, "rho": 0.0, "hg": hg, "ag": ag, "hthg": min(hg, 1), "htag": 0,
                     "date": f"2025-{1 + k // 28:02d}-{1 + k % 28:02d}"})
    sc = scorecard(recs, n_boot=0)
    c = sc["categories"]["1x2"]
    assert c["n"] == 60 and c["correct"] == 20 and c["correct"] + c["wrong"] == c["n"]  # model hep ev sahibini seçer
    assert sc["categories"]["btts"]["n"] == 60 and "htft" in sc["categories"]
    m = merge([sc, sc])
    assert m["1x2"]["n"] == 120 and m["1x2"]["correct"] == 40


def test_cached_league_keeps_last_healthy(tmp_path, monkeypatch):
    from engine import build
    monkeypatch.setattr(build, "SITE_DATA_DIR", tmp_path)
    pl = {"status": "ok", "generated_at": "2026-12-08T04:30:00Z", "freshness": {"last_result_date": "2026-12-07"},
          "fixtures": [{"id": "a", "status": "upcoming", "date": "2026-12-12", "home": "x", "away": "y", "markets": None},
                       {"id": "b", "status": "upcoming", "date": "2026-12-01", "home": "x", "away": "y", "markets": None}]}
    (tmp_path / "league_tr1.json").write_text(json.dumps(pl), encoding="utf-8")
    row, lights = build.cached_league("tr1", date(2026, 12, 9), "2026-12-09T04:30:00Z", "Veri alınamadı")
    assert row["status"] == "ok" and row["cached"] and [l["id"] for l in lights] == ["a"]
    row, lights = build.cached_league("tr1", date(2026, 12, 20), "2026-12-20T04:30:00Z", "Veri alınamadı")
    assert row["status"] == "outage" and lights == []   # 3 günden eski: tahmin yayımlanmaz


def test_rho_fitted_on_blended_rates():
    ms = _synthetic()
    fm = fit(ms, date(2023, 6, 1), Hyper(alpha=0.5, dc=True), M.newcomer_flags(ms))
    assert fm.rho == fm.rho_for(0.5) and -0.25 <= fm.rho <= 0.15
    assert np.isfinite(fm.rho_for(0.0)) and np.isfinite(fm.rho_for(1.0))
