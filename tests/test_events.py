"""Korner/kart modeli ve takvim yılı sezonu testleri."""
import random
from datetime import date, timedelta

import numpy as np

from engine import events as E
from engine.parse_openfootball import season_key, season_year


def _rows(n=900, seed=1):
    rnd = random.Random(seed)
    teams = [str(i) for i in range(18)]
    strong = {"0": 2.0, "1": 1.6}
    out, d = [], date(2023, 8, 1)
    for i in range(n):
        h, a = rnd.sample(teams, 2)
        ch = np.random.default_rng(i).poisson(5.2 * strong.get(h, 1.0))
        ca = np.random.default_rng(i + 10_000).poisson(4.3 * strong.get(a, 1.0))
        out.append({"id": str(i), "date": (d + timedelta(days=i // 9)).isoformat(), "home": h, "away": a, "neutral": False,
                    "cor": (int(ch), int(ca)), "yel": (rnd.randint(0, 4), rnd.randint(0, 4)), "red": (0, int(rnd.random() < .1)),
                    "pen": (int(rnd.random() < .12), 0), "spxg": (0.3, 0.25), "spg": (int(rnd.random() < .2), 0),
                    "box": (rnd.randint(4, 12), rnd.randint(3, 10))})
    return out


def test_nb_pmf_sums_to_one_and_mean():
    p = E.nb_pmf(5.0, 12.0, 60)
    assert abs(p.sum() - 1) < 1e-9
    assert abs((np.arange(60) * p).sum() - 5.0) < 1e-3


def test_backtest_has_no_leakage_and_learns_strong_teams():
    rows = _rows()
    summary, recs = E.backtest(rows, start=rows[600]["date"])
    assert recs and summary["leakage_check"]["max_train_date_lt_match_date"]
    assert all(r["train_max"] < r["date"] for r in recs)
    em = E.EventModel(rows, rows[-1]["date"])
    strong_home = em.predict("0", "5")["corners"]["exp"][0]
    weak_home = em.predict("7", "5")["corners"]["exp"][0]
    assert strong_home > weak_home * 1.4
    c = summary["categories"]["corners_ou95"]
    assert c["n"] == c["correct"] + c["wrong"]


def test_corner_probabilities_are_consistent():
    rows = _rows()
    pr = E.EventModel(rows, rows[-1]["date"]).predict("0", "1")
    for v in pr["corners"]["ou"].values():
        assert abs(v["over"] + v["under"] - 1) < 1e-3
    m = pr["corners"]["more"]
    assert abs(m["H"] + m["D"] + m["A"] - 1) < 1e-3


def test_unmapped_team_returns_none():
    rows = _rows()
    ev = {"find": lambda n: None, "model": E.EventModel(rows, rows[-1]["date"]),
          "summary": {"categories": {}, "base_recent": {}}, "source": {"last_match": rows[-1]["date"]}}
    assert E.for_fixture(ev, "X", "Y") is None


def test_failed_category_falls_back_to_labelled_average():
    rows = _rows()
    ev = {"comp": "en1", "find": lambda n: n, "model": E.EventModel(rows, rows[-1]["date"]),
          "summary": {"categories": {"red": {"pass": False}, "corners_ou95": {"pass": True}},
                      "base_recent": {"red": {"p": 0.1, "n": 300}}},
          "source": {"last_match": rows[-1]["date"]}}
    out = E.for_fixture(ev, "0", "1")
    assert out["red"] == {"p": 0.1, "model": False}
    assert "corners" in out


def test_calendar_year_season():
    assert season_key("2026") == "2026-27"
    assert season_key("2025-26") == "2025-26"
    assert season_year("2026", 2) == 2026 and season_year("2026", 11) == 2026
    assert season_year("2025-26", 2) == 2026


def test_prospective_events_use_only_pre_kickoff_records():
    rows = _rows()
    r = rows[-1]
    rec = {"id": "x", "kickoff_utc": r["date"] + "T18:00:00Z", "ev": {"ref": ["en1", r["home"], r["away"]], "red": 0.2}}
    late = dict(rec, logged_at=r["date"] + "T19:00:00Z")  # başlamadan sonra: sayılmaz
    assert E.prospective([late], {"en1": {"rows": rows}})["resolved"] == 0
    ok = dict(rec, logged_at=r["date"] + "T10:00:00Z")
    out = E.prospective([ok], {"en1": {"rows": rows}})
    assert out["resolved"] == 1 and out["categories"]["red"]["n"] == 1


def test_prospective_events_without_kickoff_time_use_guard():
    rows = _rows()
    r = rows[-1]
    rec = {"id": "y", "kickoff_utc": None, "log_guard_utc": r["date"] + "T00:00:00Z", "logged_at": r["date"][:8] + "01T00:00:00Z",
           "ev": {"ref": ["en1", r["home"], r["away"]], "red": 0.2}}
    assert E.prospective([rec, dict(rec, id="z", log_guard_utc=None)], {"en1": {"rows": rows}})["resolved"] == 1
