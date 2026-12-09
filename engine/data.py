"""Kaynakları birleştirir, doğrular ve veri kalite raporu üretir.

Kural: OpenFootball fikstürü (tarih + devre skoru + varsa gol dakikası) esastır.
OpenFootball'da sonucu eksik kalan geçmiş tarihli maçlar, aynı sezonun Wikipedia
sonuç matrisinden doldurulur. Her iki kaynakta da sonucu olan maçlar çapraz
kontrol edilir; uyuşmazlık oranı eşiği aşarsa Wikipedia o sezon için kullanılmaz.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from . import fetch
from .config import LEAGUES, wiki_page
from .parse_openfootball import parse_file
from .parse_wikipedia import parse_results_matrix
from .teams import canon, display

MAX_MISMATCH_RATE = 0.02


def load_league(league: str, today: date, offline: bool = False) -> tuple[list[dict], dict]:
    cfg = LEAGUES[league]
    files = fetch.openfootball_files(cfg["of_folder"], cfg["of_code"], offline=offline)
    if not files:
        raise RuntimeError(f"{league}: OpenFootball dosyası yok")
    matches: list[dict] = []
    report = {"league": league, "seasons": {}, "sources": [], "errors": []}
    names: dict[str, Counter] = {}
    for f in files:
        meta = fetch.read_meta(f)
        report["sources"].append({k: meta.get(k) for k in ("source", "url", "license", "fetched_at", "source_updated_at")})
        ms = parse_file(f, league)
        for m in ms:
            m["home"] = canon(m["home_raw"])
            m["away"] = canon(m["away_raw"])
            names.setdefault(m["home"], Counter())[m["home_raw"]] += 1
            names.setdefault(m["away"], Counter())[m["away_raw"]] += 1
            m["date_approx"] = False
        matches.extend(ms)

    seasons = sorted({m["season"] for m in matches})
    for season in seasons:
        sm = [m for m in matches if m["season"] == season]
        teams = {m["home"] for m in sm} | {m["away"] for m in sm}
        stale = [m for m in sm if m["hg"] is None and date.fromisoformat(m["date"]) < today]
        srep = {"fixtures": len(sm), "teams": len(teams),
                "played_openfootball": sum(m["hg"] is not None for m in sm),
                "stale_fixtures_before_supplement": len(stale)}
        if stale:
            try:
                p = fetch.wikipedia_wikitext(wiki_page(league, season), league, season, offline=offline)
                wmeta = fetch.read_meta(p)
                parsed = parse_results_matrix(p.read_text(encoding="utf-8"))
                report["sources"].append({k: wmeta.get(k) for k in ("source", "url", "license", "fetched_at", "source_updated_at")} | {"page_update_field": parsed["update"], "season": season})
                code2key = {}
                unmapped = []
                for code, t in parsed["teams"].items():
                    k = t["key"] if t["key"] in teams else (t["key_target"] if t["key_target"] in teams else None)
                    if k is None:
                        unmapped.append(t["display"])
                    else:
                        code2key[code] = k
                if unmapped:
                    raise ValueError(f"eşleşmeyen Wikipedia takımları: {unmapped}")
                idx = {(m["home"], m["away"]): m for m in sm}
                agree = mismatch = filled = not_in_fixture = 0
                mism = []
                for r in parsed["results"]:
                    key = (code2key[r["home_code"]], code2key[r["away_code"]])
                    m = idx.get(key)
                    if m is None:
                        not_in_fixture += 1
                        continue
                    if m["hg"] is not None:
                        if (m["hg"], m["ag"]) == (r["hg"], r["ag"]):
                            agree += 1
                        else:
                            mismatch += 1
                            mism.append(f"{key[0]}-{key[1]} OF {m['hg']}-{m['ag']} WP {r['hg']}-{r['ag']}")
                        continue
                    m["_wp"] = r
                checked = agree + mismatch
                rate = mismatch / checked if checked else 0.0
                srep.update({"wikipedia_update": parsed["update"], "crosscheck_agree": agree,
                             "crosscheck_mismatch": mismatch, "crosscheck_examples": mism[:5],
                             "wikipedia_results_not_in_fixture": not_in_fixture})
                if checked and rate > MAX_MISMATCH_RATE:
                    srep["wikipedia_used"] = False
                    report["errors"].append(f"{season}: Wikipedia çapraz kontrol uyuşmazlığı {rate:.1%} > eşik; kullanılmadı")
                else:
                    srep["wikipedia_used"] = True
                    fetched = date.fromisoformat((wmeta.get("fetched_at") or today.isoformat())[:10])
                    for m in sm:
                        r = m.pop("_wp", None)
                        if r is None:
                            continue
                        m["hg"], m["ag"] = r["hg"], r["ag"]
                        m["hthg"] = m["htag"] = None
                        m["goals"] = None
                        m["awarded"] = r["awarded"]
                        m["source"] = "wikipedia"
                        d = date.fromisoformat(m["date"])
                        if d >= fetched:  # planlanandan önce oynanmış/ertelenmiş: tarih bilinmiyor
                            m["date"] = (fetched - timedelta(days=1)).isoformat()
                        m["date_approx"] = True
                        filled += 1
                    srep["filled_from_wikipedia"] = filled
            except Exception as e:  # kaynak kesintisi: sezon eksik kalır, raporlanır
                srep["wikipedia_used"] = False
                report["errors"].append(f"{season}: Wikipedia tamamlaması başarısız: {e}")
            for m in sm:
                m.pop("_wp", None)
        played = [m for m in sm if m["hg"] is not None]
        srep["played_total"] = len(played)
        srep["ht_available"] = sum(m["hthg"] is not None for m in played)
        srep["goal_minutes_available"] = sum(bool(m.get("goals")) for m in played)
        srep["awarded"] = sum(bool(m.get("awarded")) for m in played)
        srep["unresolved_past_fixtures"] = sum(1 for m in sm if m["hg"] is None and date.fromisoformat(m["date"]) < today)
        srep["last_result_date"] = max((m["date"] for m in played), default=None)
        report["seasons"][season] = srep

    team_names = {k: display(k, c.most_common(1)[0][0]) for k, c in names.items()}
    for m in matches:
        m["home_name"] = team_names[m["home"]]
        m["away_name"] = team_names[m["away"]]
        m["id"] = f"{league}-{m['season']}-{m['home']}-{m['away']}".replace(" ", "_")
    ids = Counter(m["id"] for m in matches)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        report["errors"].append(f"Yinelenen maç kimlikleri: {dup[:5]}")
    matches.sort(key=lambda m: (m["date"], m["time"] or "", m["id"]))
    return matches, report
