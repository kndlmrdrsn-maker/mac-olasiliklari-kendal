import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from engine.markets import from_joint
from engine.model import Hyper, fit, joint, live_state, newcomer_flags, next_goal
from engine.parse_openfootball import parse_file
from engine.parse_wikipedia import parse_results_matrix

ROOT = Path(__file__).resolve().parent.parent
HALF = {"phi_h": 0.43, "phi_a": 0.44, "k_h": [0.82, 0.98, 1.19], "k_a": [1.21, 0.86, 0.91], "n": 800}


# ---------------------------------------------------------------- ayrıştırıcılar

OF_NEW = """= Turkey | Süper Lig 2026/27

▪ Regular Season - 1
Fri Aug 14 2026
  21:30   Galatasaray  2-2 (0-0)  Çorum
                  (Victor OSIMHEN 53', 90';
                   Alexandros Kyziridis 59', Jesus RAMIREZ 61')
Sat Aug 15
  19:00   Atiker Konyaspor  0-1 (0-0)  Çaykur Rizespor
                  (Qazim LACI 90+7'(p))
          Kasimpasa  1-1 (0-1)  Trabzonspor
                  (Adrian BENEDYCZAK 55'(p); Noah Saviolo 43')
▪ Regular Season - 2
Sun Aug 23
          Beşiktaş   v   Gaziantep FK
"""

OF_OLD = """= Turkish Süper Lig 2019/20
▪ Matchday 1
  Fri Aug 16 2019
    21:45  Galatasaray             v Denizlispor              2-0 (1-0)
  Fri Jul 3
    21:00  Göztepe                 v Adana Demirspor          3-0    [awarded]
           Sivasspor               v Alanyaspor               0-0
"""


def test_parse_new_format(tmp_path):
    p = tmp_path / "2026-27_tr1.txt"
    p.write_text(OF_NEW, encoding="utf-8")
    ms = parse_file(p, "tr1")
    assert len(ms) == 4
    g = ms[0]
    assert (g["hg"], g["ag"], g["hthg"], g["htag"]) == (2, 2, 0, 0)
    assert [x["team"] for x in g["goals"]] == ["H", "A", "A", "H"]
    assert ms[1]["goals"] == [{"min": 90, "extra": 7, "team": "A"}]
    assert ms[2]["goals"][0] == {"min": 43, "extra": 0, "team": "A"}
    assert ms[3]["hg"] is None and ms[3]["date"] == "2026-08-23"


def test_parse_old_format_year_and_awarded(tmp_path):
    p = tmp_path / "2019-20_tr1.txt"
    p.write_text(OF_OLD, encoding="utf-8")
    ms = parse_file(p, "tr1")
    assert ms[1]["date"] == "2020-07-03"          # COVID sonrası Temmuz maçı doğru yıla düşmeli
    assert ms[1]["awarded"] and ms[1]["away_raw"] == "Adana Demirspor"
    assert (ms[2]["hthg"], ms[2]["htag"]) == (0, 0)  # 0-0 maçta devre skoru çıkarımı


def test_goal_block_inconsistent_is_rejected(tmp_path):
    txt = OF_NEW.replace("Victor OSIMHEN 53', 90';", "Victor OSIMHEN 53';")
    p = tmp_path / "2026-27_tr1.txt"
    p.write_text(txt, encoding="utf-8")
    assert parse_file(p, "tr1")[0]["goals"] is None


WIKI = """{{#invoke:sports results|main
| update = 7 December 2026
|team1=GAL |team2=FEN
| name_GAL = [[Galatasaray S.K. (football)|Galatasaray]]
| name_FEN = [[Fenerbahçe S.K. (football)|Fenerbahçe]]
| match_GAL_FEN = 2–1<ref>x 3–3</ref>
| match_FEN_GAL = [[Fenerbahçe–Galatasaray rivalry|1−1]]
}}"""


def test_wikipedia_matrix():
    r = parse_results_matrix(WIKI)
    assert r["update"] == "7 December 2026"
    res = {(x["home_code"], x["away_code"]): (x["hg"], x["ag"]) for x in r["results"]}
    assert res == {("GAL", "FEN"): (2, 1), ("FEN", "GAL"): (1, 1)}
    assert r["teams"]["GAL"]["key"] == "galatasaray"


# ---------------------------------------------------------------- matematiksel tutarlılık

@pytest.mark.parametrize("lh,la,rho", [(1.6, 1.1, 0.0), (0.7, 2.4, 0.0), (1.3, 1.2, -0.08)])
def test_market_consistency(lh, la, rho):
    J = joint(lh, la, HALF, rho)
    mk = from_joint(J)
    x = mk["1x2"]
    assert abs(x["H"] + x["D"] + x["A"] - 1) < 1e-6
    assert abs(J["ft"].sum() - 1) < 1e-6 and abs(J["ht"].sum() - 1) < 1e-6
    # İY/MS sütun toplamları = maç sonucu; satır toplamları = ilk yarı (ρ≠0 iken de)
    htft = J["htft"]
    assert np.allclose(htft.sum(0), [x["H"], x["D"], x["A"]], atol=1e-4)
    h = mk["ht_1x2"]
    assert np.allclose(htft.sum(1), [h["H"], h["D"], h["A"]], atol=1e-5)
    assert abs(mk["dc"]["1X"] - (x["H"] + x["D"])) < 1e-4
    for l, v in mk["ou"].items():
        assert abs(v["over"] + v["under"] - 1) < 1e-4
    assert abs(mk["handicap"]["ah"]["-0.5"] - x["H"]) < 1e-4
    assert abs(mk["handicap"]["ah"]["0.5"] - (x["H"] + x["D"])) < 1e-4
    e = mk["handicap"]["eu_home_-1"]
    assert abs(e["H"] + e["D"] + e["A"] - 1) < 1e-4
    assert mk["team_goals"]["H"]["0.5"] >= mk["team_goals"]["H"]["1.5"] >= mk["team_goals"]["H"]["2.5"]
    assert mk["btts"]["yes"] <= min(mk["team_goals"]["H"]["0.5"], mk["team_goals"]["A"]["0.5"]) + 1e-9
    assert abs(sum(mk["more_goals_half"].values()) - 1) < 1e-4
    if True:  # maç sonu = ilk yarı + ikinci yarı (aynı yol ölçüsü; ρ≠0 iken de)
        ht_g = (J["ht"] * np.add.outer(np.arange(J["ht"].shape[0]), np.arange(J["ht"].shape[1]))).sum()
        h2_g = (J["h2"] * np.add.outer(np.arange(J["h2"].shape[0]), np.arange(J["h2"].shape[1]))).sum()
        assert abs(mk["xg"]["H"] + mk["xg"]["A"] - (ht_g + h2_g)) < 1e-3


def test_live_reduces_to_prematch_and_end():
    pre = joint(1.5, 1.0, HALF)
    st = live_state(0, (0, 0))
    j0 = joint(1.5, 1.0, HALF, ht_rem=st["ht_rem"], h2_rem=st["h2_rem"], cur=st["cur"], ht_score=st["ht_score"])
    assert np.allclose(pre["ft"], j0["ft"])
    st = live_state(90, (2, 1), (1, 1))
    j = joint(1.5, 1.0, HALF, ht_rem=st["ht_rem"], h2_rem=st["h2_rem"], cur=st["cur"], ht_score=st["ht_score"])
    assert abs(j["ft"][2, 1] - 1) < 1e-9
    ng = next_goal(1.5, 1.0, HALF, st["ht_rem"], st["h2_rem"], (2, 1), (1, 1))
    assert abs(ng["none"] - 1) < 1e-12
    for t in (10, 44, 46, 80):
        st = live_state(t, (1, 0), (1, 0) if t > 45 else None)
        ng = next_goal(1.5, 1.0, HALF, st["ht_rem"], st["h2_rem"], st["cur"], st["ht_score"])
        assert abs(ng["H"] + ng["A"] + ng["none"] - 1) < 1e-7


def test_live_monotone_in_time():
    """Önde olan takımın kazanma olasılığı süre ilerledikçe artmalı."""
    ps = []
    for t in (50, 60, 70, 80, 89):
        st = live_state(t, (1, 0), (1, 0))
        j = joint(1.3, 1.3, HALF, ht_rem=0, h2_rem=st["h2_rem"], cur=(1, 0), ht_score=(1, 0))
        ps.append(from_joint(j)["1x2"]["H"])
    assert all(b > a for a, b in zip(ps, ps[1:]))


# ---------------------------------------------------------------- veri sızıntısı

def _synthetic(n_weeks=80, seed=1):
    rng = np.random.default_rng(seed)
    teams = [f"t{i}" for i in range(10)]
    strength = {t: rng.normal(0, 0.3) for t in teams}
    ms, d0 = [], date(2022, 8, 1)
    for w in range(n_weeks):
        d = d0 + timedelta(days=7 * w)
        rng.shuffle(teams)
        for k in range(0, 10, 2):
            h, a = teams[k], teams[k + 1]
            hg = rng.poisson(np.exp(0.3 + strength[h] - strength[a]))
            ag = rng.poisson(np.exp(0.05 + strength[a] - strength[h]))
            ht = (min(hg, rng.binomial(hg, 0.45)), min(ag, rng.binomial(ag, 0.45)))
            ms.append({"id": f"x{w}-{k}", "season": "2022-23" if w < 40 else "2023-24", "date": d.isoformat(),
                       "home": h, "away": a, "hg": int(hg), "ag": int(ag), "hthg": int(ht[0]), "htag": int(ht[1])})
    return ms


def test_no_leakage_future_rows_do_not_change_fit():
    ms = _synthetic()
    cutoff = date(2023, 6, 1)
    past = [m for m in ms if m["date"] < cutoff.isoformat()]
    h = Hyper(alpha=0.5)
    f1 = fit(past, cutoff, h, newcomer_flags(past))
    poisoned = [dict(m, hg=9, ag=0) if m["date"] >= cutoff.isoformat() else m for m in ms]
    f2 = fit(poisoned, cutoff, h, newcomer_flags(past))
    assert f1.rates("t1", "t2") == f2.rates("t1", "t2")
    assert f1.half == f2.half and f1.elo == f2.elo


def test_walk_forward_trains_only_on_past():
    from engine import backtest as B
    ms = _synthetic()
    for m in ms:
        m["home_name"], m["away_name"] = m["home"], m["away"]
    res = B.walk_forward(ms, "2023-05-01", "2023-08-01", [Hyper()])
    recs = next(iter(res.values()))
    assert recs and all(r["train_max"] < r["date"] for r in recs)


# ---------------------------------------------------------------- tarayıcı motoru eşdeğerliği

STOP = (2.0, 4.5)


@pytest.mark.parametrize("rho", [0.0, -0.12])
def test_js_engine_parity(rho):
    """Canlı motor: Python ↔ JS, Dixon–Coles açık ve kapalı, uzatma süresi eşlemesiyle."""
    cases = [(1.5, 1.0, 0, (0, 0), None), (1.5, 1.0, 30, (0, 1), None), (1.2, 1.8, 60, (2, 1), (1, 1)),
             (0.9, 1.1, 45, (0, 0), (0, 0)), (2.1, 0.7, 85, (3, 0), (2, 0)), (1.3, 1.2, 70, (0, 0), (0, 0)),
             (1.3, 1.2, 20, (1, 0), None), (1.4, 1.1, 92, (1, 1), (0, 1))]
    script = (
        "const F=require(process.argv[1]);const cs=JSON.parse(process.argv[2]);const H=JSON.parse(process.argv[3]);"
        "const rho=+process.argv[4];const stop=JSON.parse(process.argv[5]);"
        "console.log(JSON.stringify(cs.map(c=>{const r=F.live({lh:c[0],la:c[1],half:H,rho,stop},c[2],c[3],c[4]);"
        "return [r.x.H,r.x.D,r.x.A,r.ou[2.5],r.btts,r.next.H,r.next.A,r.next.none];})))"
    )
    js = subprocess.run(["node", "-e", script, str(ROOT / "site" / "engine.js"), json.dumps(cases), json.dumps(HALF),
                         str(rho), json.dumps(STOP)], capture_output=True, text=True, check=True)
    out = json.loads(js.stdout)
    for c, o in zip(cases, out):
        st = live_state(c[2], c[3], c[4], STOP)
        J = joint(c[0], c[1], HALF, rho, ht_rem=st["ht_rem"], h2_rem=st["h2_rem"], cur=st["cur"], ht_score=st["ht_score"])
        mk = from_joint(J)
        ng = next_goal(c[0], c[1], HALF, st["ht_rem"], st["h2_rem"], st["cur"], st["ht_score"], dc=J["dc"])
        ft = J["ft"]
        tot = np.add.outer(np.arange(ft.shape[0]), np.arange(ft.shape[1]))
        btts = ft[1:, 1:].sum()
        py = [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"], ft[tot > 2.5].sum(), btts, ng["H"], ng["A"], ng["none"]]
        assert np.allclose(o, py, atol=2e-5), (c, o, py)
        # tek olasılık sözleşmesi: 'başka gol olmaz' = P(maç sonu = mevcut skor)
        assert abs(ng["none"] - ft[c[3][0], c[3][1]]) < 1e-7
        assert abs(ng["H"] + ng["A"] + ng["none"] - 1) < 1e-7


@pytest.mark.parametrize("rho", [0.0, -0.12, 0.1])
def test_live_minute_zero_equals_prematch(rho):
    """Denetim bulgusu: 0. dakika ve 0-0'da canlı hesap maç önü dağılımıyla birebir aynı olmalı."""
    pre = joint(1.45, 1.05, HALF, rho)
    st = live_state(0, (0, 0), None, STOP)
    j0 = joint(1.45, 1.05, HALF, rho, ht_rem=st["ht_rem"], h2_rem=st["h2_rem"], cur=st["cur"], ht_score=st["ht_score"])
    for k in ("ft", "ht", "htft", "h2"):
        assert np.allclose(pre[k], j0[k], atol=1e-12)
    ng = next_goal(1.45, 1.05, HALF, st["ht_rem"], st["h2_rem"], (0, 0), None, dc=j0["dc"])
    assert abs(ng["none"] - pre["ft"][0, 0]) < 1e-7  # yalnızca 10 gol kesme kuyruğu kadar
    # İY/MS satır/sütun toplamları, ilk yarı ve maç sonu ile aynı yol ölçüsünden gelir
    mk = from_joint(pre)
    assert np.allclose(pre["htft"].sum(0), [mk["1x2"]["H"], mk["1x2"]["D"], mk["1x2"]["A"]], atol=1e-5)
    assert np.allclose(pre["htft"].sum(1), [mk["ht_1x2"]["H"], mk["ht_1x2"]["D"], mk["ht_1x2"]["A"]], atol=1e-5)
    assert np.all(pre["ft"] >= 0) and np.isfinite(pre["ft"]).all()


def test_dc_rho_is_clamped_positive():
    from engine.model import tau_table
    for lh, la, rho in [(4.0, 3.0, 0.15), (0.2, 0.3, -0.25), (6.0, 0.1, -0.25)]:
        t = tau_table(lh, la, rho)
        assert all(v > 0 for v in t.values())
        J = joint(lh, la, HALF, rho)
        assert np.all(J["ft"] >= 0) and abs(J["ft"].sum() - 1) < 1e-9


# ---------------------------------------------------------------- tahmin kaydı zamanlaması

def test_prediction_log_timing(tmp_path, monkeypatch):
    from engine import build
    monkeypatch.setattr(build, "STATE_DIR", tmp_path)
    m_known = {"date": "2026-12-13", "time": "20:00"}
    m_unknown = {"date": "2026-12-13", "time": None}
    # saat bilinmiyorsa güvenli son an = tarih − 3 gün 00:00 yerel (TR: UTC+3)
    assert build.kickoff_guard_utc(m_unknown, "Europe/Istanbul") == "2026-12-09T21:00:00Z"
    assert build.kickoff_guard_utc(m_known, "Europe/Istanbul") == "2026-12-13T17:00:00Z"
    assert build.kickoff_utc(m_unknown, "Europe/Istanbul") is None  # saat bilinmiyorsa uydurulmaz
    mk = {"1x2": {"H": .5, "D": .3, "A": .2}, "ou": {"1.5": {"over": .7}, "2.5": {"over": .4}, "3.5": {"over": .2}},
          "btts": {"yes": .45}, "ht_1x2": {"H": .3, "D": .5, "A": .2}}
    base = {"status": "upcoming", "home": "a", "away": "b", "lh": 1, "la": 1, "markets": mk, "model_version": "v",
            "predicted_at": "2026-12-10T07:55:00Z"}
    preds = [dict(base, id="ok", kickoff_utc="2026-12-13T17:00:00Z", log_guard_utc="2026-12-13T17:00:00Z"),
             dict(base, id="late", kickoff_utc="2026-12-13T17:00:00Z", log_guard_utc="2026-12-09T21:00:00Z"),
             dict(base, id="notime", kickoff_utc=None, log_guard_utc="2026-12-09T21:00:00Z"),
             dict(base, id="unres", status="unresolved", kickoff_utc="2026-10-01T17:00:00Z", log_guard_utc="2026-10-01T17:00:00Z")]
    n = build.log_predictions("xx", preds, "2026-12-10T08:00:00Z", "sig1")
    assert n == 1
    assert build.log_predictions("xx", preds, "2026-12-10T09:00:00Z", "sig1") == 0   # aynı veri/model: tekrar yazılmaz
    assert build.log_predictions("xx", preds, "2026-12-10T09:00:00Z", "sig2") == 1   # yeni veri: yeni kayıt
    rows = [json.loads(l) for l in (tmp_path / "predictions_xx.jsonl").read_text(encoding="utf-8").splitlines()]
    # başlama saati ile kayıt sınırı ayrı alanlar; tahmin zamanı kayıt sınırından önce
    assert all(r["logged_at"] < r["log_guard_utc"] and r["predicted_at"] < r["log_guard_utc"] for r in rows)
    assert all(r["kickoff_utc"] == "2026-12-13T17:00:00Z" for r in rows)
    # değerlendirme: maç başına başlama anından önceki en son kayıt kullanılır; bütün kayıtlı pazarlar puanlanır
    ms = [{"id": "ok", "hg": 2, "ag": 0, "date": "2026-12-13", "hthg": 1, "htag": 0}]
    ev = build.prospective_eval("xx", ms)
    c = ev["categories"]
    assert c["p1x2"]["correct"] == 1 and c["ou25"]["correct"] == 1 and c["btts"]["correct"] == 1
    assert c["ou15"]["correct"] == 1 and c["ht1x2"]["wrong"] == 1
    assert ev["resolved"] == 1 and ev["recent"][0]["logged_at"] == "2026-12-10T09:00:00Z"
