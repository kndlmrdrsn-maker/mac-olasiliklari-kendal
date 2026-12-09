"""v2 eklemeleri: ek pazarlar (Python↔JS), maç kutusu ayrıştırıcı, Sports table matrisi,
takım adı birleştirme, kulüp ve millî güç puanlarında sızıntı denetimi."""
import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from engine import clubs as C
from engine import intl as I
from engine.data import map_wiki_teams, merge_aliases
from engine.extras import extras
from engine.markets import from_joint
from engine.model import joint
from engine.parse_wikipedia import parse_football_boxes, parse_results_matrix

ROOT = Path(__file__).resolve().parent.parent
HALF = {"phi_h": 0.43, "phi_a": 0.44, "k_h": [0.82, 0.98, 1.19], "k_a": [1.21, 0.86, 0.91], "n": 800}
TIMING = [0.30, 0.33, 0.37, 0.31, 0.33, 0.36]  # yarı içi paylar


def _walk(a, b, path=""):
    worst = 0.0
    if isinstance(a, dict):
        assert set(a) <= set(b), (path, set(a) - set(b))
        for k in a:
            worst = max(worst, _walk(a[k], b[k], f"{path}/{k}"))
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            worst = max(worst, _walk(x, y, f"{path}[{i}]"))
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        worst = abs(a - b)
        assert worst < 1e-4, (path, a, b)
    return worst


def test_js_analyze_parity_with_extras():
    cases = [(1.6, 1.1, 0.0), (0.7, 2.3, 0.0), (1.3, 1.2, -0.08)]
    script = ("const F=require(process.argv[1]);const c=JSON.parse(process.argv[2]);const h=JSON.parse(process.argv[3]);"
              "const t=JSON.parse(process.argv[4]);console.log(JSON.stringify(c.map(x=>F.analyze(x[0],x[1],h,x[2],t,0.11))));")
    js = subprocess.run(["node", "-e", script, str(ROOT / "site" / "engine.js"), json.dumps(cases), json.dumps(HALF),
                         json.dumps(TIMING)], capture_output=True, text=True, check=True)
    for (lh, la, rho), out in zip(cases, json.loads(js.stdout)):
        J = joint(lh, la, HALF, rho)
        py = from_joint(J)
        py["extras"] = extras(lh, la, HALF, J, TIMING, 0.11)
        _walk(py, out)


@pytest.mark.parametrize("lh,la", [(1.5, 1.0), (0.6, 2.2)])
def test_extras_consistency(lh, la):
    J = joint(lh, la, HALF)
    mk = from_joint(J)
    e = extras(lh, la, HALF, J, TIMING, 0.1)
    assert abs(sum(e["total_goals"]) - 1) < 1e-3
    assert abs(sum(e["margin"].values()) - 1) < 1e-3
    assert abs(e["margin"]["D"] - mk["1x2"]["D"]) < 1e-3
    assert abs(e["odd_even"]["odd"] + e["odd_even"]["even"] - 1) < 1e-3
    assert abs(sum(e["first_goal"].values()) - 1) < 1e-3
    assert abs(e["first_goal"]["none"] - e["total_goals"][0]) < 2e-3
    assert e["win_to_nil"]["H"] <= e["clean_sheet"]["H"] + 1e-9
    fb = e["timing"]["first_goal_by"]
    assert all(a <= b + 1e-9 for a, b in zip(fb, fb[1:]))
    assert abs(fb[-1] - (1 - e["total_goals"][0])) < 2e-3
    assert 0 < e["penalty_goal"] < 1


FB = """
{{Football box
|date={{Start date|2026|11|25|df=y}}
|time=21:00 [[Central European Time|CET]]
|team1={{fbaicon|TUR}} [[Galatasaray S.K. (football)|Galatasaray]]
|score={{score link|2026–27 UEFA Champions League#Galatasaray v Ajax|2–1}}
|team2=[[AFC Ajax|Ajax]] {{fbaicon|NED}}
|goals1={{goal|12}} {{goal|45+2|pen.}}
|goals2={{goal|70}}
|stadium=[[Rams Park]], [[Istanbul]]
}}
{{Football box
|date=3 March 2027
|team1=[[Club A]] (2)
|score=1–1 ([[Overtime (sports)#Association football|a.e.t.]])
|team2=[[Club B]]
|goals1={{goal|30}}
|goals2={{goal|101}}
}}
{{Football box
|date=10 March 2027
|team1=[[Club C]]
|score=[[#Club C v Club D|v]]
|team2=[[Club D]]
}}
"""


def test_football_box_parser():
    r = parse_football_boxes(FB)
    assert len(r) == 3
    a, b, c = r
    assert (a["date"], a["time"], a["home_raw"], a["away_raw"]) == ("2026-11-25", "21:00", "Galatasaray", "Ajax")
    assert (a["home_cc"], a["away_cc"], a["hg"], a["ag"], a["hthg"], a["htag"], a["pens"]) == ("TUR", "NED", 2, 1, 2, 0, 1)
    assert a["home_target"] == "Galatasaray S.K. (football)"
    # uzatmalı maç: 90 dakikalık skor gol dakikalarından (101. dakika golü sayılmaz)
    assert b["aet"] and (b["hg"], b["ag"]) == (1, 0) and b["home_raw"] == "Club A"
    # oynanmamış maç
    assert (c["date"], c["hg"], c["ag"]) == ("2027-03-10", None, None)


SPORTS_TABLE = """
{{#invoke:Sports table|main|style=WDL
|team1=AAA |team2=BBB
|name_AAA=[[Alpha FC|Alpha]]
|name_BBB=[[Beta FC|Beta]]
|win_AAA=1 |draw_AAA=0 |loss_AAA=0
}}
{{#invoke:Sports table|main|style=WDL|showteam=AAA
|update=1 December 2026
|team1=AAA |team2=BBB
|name_AAA=[[Alpha FC|Alpha]]
|name_BBB=[[Beta FC|Beta]]
|match_AAA_BBB=3–0
|match_BBB_AAA=
}}"""


def test_sports_table_matrix_picks_block_with_matches():
    r = parse_results_matrix(SPORTS_TABLE)
    res = {(x["home_code"], x["away_code"]): (x["hg"], x["ag"]) for x in r["results"]}
    assert res == {("AAA", "BBB"): (3, 0)}


def test_merge_aliases_and_wiki_mapping():
    seasons = {"2022-23": {"union berlin", "hertha"}, "2023-24": {"1 union berlin", "hertha"},
               "2024-25": {"union berlin", "hertha"}}
    m = merge_aliases(seasons)
    assert m["1 union berlin"] == "union berlin" and m["hertha"] == "hertha"
    # birlikte görünen takımlar birleştirilmez
    m2 = merge_aliases({"s": {"inter", "inter milan"}})
    assert m2["inter"] == "inter" and m2["inter milan"] == "inter milan"
    code2key, unmapped = map_wiki_teams({"WOL": {"key": "wolverhampton wanderers", "key_target": "wolverhampton wanderers", "display": "Wolves"},
                                         "XYZ": {"key": "zzz", "key_target": "zzz", "display": "Zzz"}},
                                        {"wolves", "arsenal"})
    assert code2key.get("WOL") == "wolves" and "Zzz" in unmapped


def _club_matches(seed=3):
    rng = np.random.default_rng(seed)
    teams = {"aa": [f"a{i}" for i in range(6)], "bb": [f"b{i}" for i in range(6)]}
    out, d0 = [], np.datetime64("2024-08-01")
    for w in range(40):
        d = str(d0 + np.timedelta64(7 * w, "D"))
        for lg, ts in teams.items():
            p = rng.permutation(ts)
            for i in range(0, 6, 2):
                out.append({"id": f"{lg}-{w}-{i}", "date": d, "league": lg, "cup": None, "neutral": False,
                            "home_gid": f"{lg}:{p[i]}", "away_gid": f"{lg}:{p[i + 1]}",
                            "hg": int(rng.poisson(1.5)), "ag": int(rng.poisson(1.1))})
        if w % 4 == 2:   # ligler arası kupa maçı
            out.append({"id": f"cup-{w}", "date": d, "league": None, "cup": "ucl", "neutral": False,
                        "home_gid": f"aa:a{w % 6}", "away_gid": f"bb:b{w % 6}", "hg": int(rng.poisson(1.4)), "ag": int(rng.poisson(1.2))})
    return out


def test_club_ratings_no_leakage():
    ms = _club_matches()
    cut = "2025-01-02"
    a = copy.deepcopy(ms)
    C.run_ratings(a)
    b = copy.deepcopy(ms)
    for m in b:
        if m["date"] >= cut:   # gelecekteki (ve o günkü) sonuçları değiştir
            m["hg"], m["ag"] = m["ag"] + 3, m["hg"]
    C.run_ratings(b)
    pa = {m["id"]: m["_d"] for m in a if m["date"] <= cut}
    pb = {m["id"]: m["_d"] for m in b if m["date"] <= cut}
    assert pa and pa == pb


def test_intl_elo_no_leakage_and_turkish_names():
    rng = np.random.default_rng(5)
    teams = ["Turkey", "Germany", "Spain", "Italy"]
    ms = []
    for k in range(60):
        h, a = rng.choice(teams, 2, replace=False)
        ms.append({"id": f"i{k}", "date": f"2025-{1 + k // 6:02d}-{1 + 2 * (k % 6):02d}", "home": str(h), "away": str(a),
                   "neutral": bool(k % 3 == 0), "tournament": "Friendly" if k % 2 else "UEFA Nations League",
                   "hg": int(rng.poisson(1.3)), "ag": int(rng.poisson(1.1))})
    cut = "2025-06-01"
    a = copy.deepcopy(ms)
    I.run_elo(a)
    b = copy.deepcopy(ms)
    for m in b:
        if m["date"] >= cut:
            m["hg"], m["ag"] = 0, 5
    I.run_elo(b)
    assert {m["id"]: m["_d"] for m in a if m["date"] <= cut} == {m["id"]: m["_d"] for m in b if m["date"] <= cut}
    assert I.tr_name("Turkey") == "Türkiye"
    assert I.tournament_tr("FIFA World Cup qualification") == "Dünya Kupası elemeleri"
    assert I.tournament_tr("UEFA Nations League") == "UEFA Uluslar Ligi"
