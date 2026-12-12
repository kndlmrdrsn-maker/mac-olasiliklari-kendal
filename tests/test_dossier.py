"""Maç dosyası: yalnızca maç tarihinden önceki sonuçlar, doğru tablo ve dinlenme hesabı."""
from datetime import date

from engine.dossier import Dossier


def _m(i, d, h, a, hg, ag, lg="en1", season="2026-27"):
    return {"id": str(i), "date": d, "home_gid": f"İngiltere:{h}", "away_gid": f"İngiltere:{a}", "home_name": h,
            "away_name": a, "hg": hg, "ag": ag, "league": lg, "season": season}


def _data():
    teams = [chr(65 + i) for i in range(8)]
    ms, i = [], 0
    for k, h in enumerate(teams):
        for a in teams[k + 1:]:
            i += 1
            ms.append(_m(i, f"2026-09-{(i % 28) + 1:02d}", h, a, 2, 0))
    ms.append(_m(999, "2026-12-20", "A", "B", None, None))
    ms.append({"id": "c1", "date": "2026-12-16", "home_gid": "İngiltere:A", "away_gid": "x:Avrupa:z", "home_name": "A",
               "away_name": "Z", "hg": 1, "ag": 1, "comp": "ucl"})
    return ms


def test_no_future_results_and_rest():
    ds = Dossier(_data(), date(2026, 12, 18))
    out = ds.build("İngiltere:A", "İngiltere:B", "2026-12-20", "999")
    assert all(r[0] < "2026-12-20" for r in out["home"]["form"])
    assert out["home"]["form"][0][1] == "UEFA Şampiyonlar Ligi" and out["home"]["sched"]["rest"] == 4
    assert out["home"]["table"]["pos"] == 1 and out["home"]["table"]["goal"].startswith("Lider")
    assert out["h2h"]["n"] == 1 and out["h2h"]["w"] == 1
    early = ds.build("İngiltere:A", "İngiltere:B", "2026-09-01", "999")
    assert early["home"]["form"] == [] and early["h2h"] is None


def test_unknown_both_sides_skipped():
    ds = Dossier(_data(), date(2026, 12, 18))
    assert ds.build("x:a", "x:b", "2026-12-20", "q") is None
