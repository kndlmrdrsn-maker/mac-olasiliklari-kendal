"""Kaynaklar arası karşılaştırma ve İddia Botu uyumlu, zaman kesitli dışa aktarım."""
from collections import defaultdict
from datetime import date
from parsers import identity


def pair(row):
    return row["league"], row["season"], row["home"]["key"], row["away"]["key"]


def source_group(key):
    if key.startswith("of-"):
        return "openfootball"
    if key.startswith("ol-"):
        return "openligadb"
    return key


def reconcile(rows):
    by_pair = defaultdict(list)
    clean, issues = [], []
    for row in rows:
        by_pair[pair(row)].append(row)
    for key, candidates in by_pair.items():
        by_day = defaultdict(list)
        for row in candidates:
            by_day[row["date"]].append(row)
        providers = defaultdict(list)
        for row in candidates:
            providers[source_group(row["source_key"])].append(row)
        if len(providers) > 1 and len(by_day) == len(candidates) and all(len(v) == 1 for v in providers.values()):
            issues.append({"type": "date_conflict", "pair": key,
                           "values": [{"source": r["source_key"], "date": r["date"]} for r in candidates]})
            continue
        for day, group in by_day.items():
            if len(group) == 1:
                row = group[0]
                clean.append(row | {"validation": "single_source", "canonical_id": identity(*key, day)})
                continue
            srcs = {source_group(r["source_key"]) for r in group}
            if len(srcs) != len(group):
                issues.append({"type": "duplicate_or_ambiguous", "pair": key, "date": day,
                               "sources": [r["source_key"] for r in group]})
                continue
            conflict = [field for field in ("score_90", "score_final", "score_1h")
                        if len({tuple(r[field]) for r in group if r[field] is not None}) > 1]
            if len({r["kickoff_utc"] for r in group if r.get("kickoff_utc")}) > 1:
                conflict.append("kickoff_utc")
            if conflict:
                issues.append({"type": "field_conflict", "pair": key, "date": day, "fields": conflict,
                               "values": [{f: r[f] for f in conflict} | {"source": r["source_key"]} for r in group]})
                continue
            # Tamamlanmış maç, yalnızca planlı görünen kayda göre öncelikli.
            ranked = sorted(group, key=lambda r: (r["score_90"] is None, r["kickoff_utc"] is None,
                                                  r.get("goals") is None, r["source_key"]))
            primary = ranked[0]
            # Sağlayıcı lisansları karışmasın. Eksik alanlar başka bir lisansın kaydıyla doldurulmaz.
            confirmed = sum(r["score_90"] is not None for r in group) > 1
            row = primary | {"validation": "score_agreement" if confirmed else "fixture_agreement",
                             "canonical_id": identity(*key, day),
                             "verification": [{"source": r["source_key"], "url": r["source_url"],
                                               "license": r["license"], "available_at": r["available_at"]} for r in ranked]}
            row["validation_available_at"] = max(r["available_at"] for r in group)
            clean.append(row)
    return sorted(clean, key=lambda r: (r["date"], r["time"] or "", r["canonical_id"])), issues


def bot_rows(rows):
    emitted = []
    seen = defaultdict(int)
    for r in rows:
        if r["status"] != "finished" or r["score_90"] is None:
            continue
        if r["league"] in ("ucl", "dfb", "trcup", "intl-men", "intl-women", "euro"):
            continue
        h, a = r["home"], r["away"]
        key = r["league"], r["season"], h["key"], a["key"]
        seen[key] += 1
        identifier = "-".join(k.replace(" ", "_") for k in key)
        if seen[key] > 1:
            identifier += "-" + str(seen[key])
        ht = r["score_1h"] or [None, None]
        emitted.append({
            "id": identifier, "archive_match_id": r["canonical_id"], "league": r["league"], "season": r["season"],
            "date": r["date"], "time": r["time"], "round": r["round"],
            "home": h["key"], "away": a["key"], "home_name": h["name"], "away_name": a["name"],
            "hg": r["score_90"][0], "ag": r["score_90"][1], "hthg": ht[0], "htag": ht[1],
            "goals": [{"min": g["minute"], "extra": g.get("added"), "team": g["side"]}
                      for g in (r.get("goals") or []) if g.get("side") in ("H", "A")]
                     if r.get("goals") and r["details"].get("goal_list_complete", True) else None,
            "awarded": False, "date_approx": r["kickoff_utc"] is None,
            "source": source_group(r["source_key"]), "source_url": r["source_url"], "license": r["license"],
            "source_published_at": r["source_published_at"], "available_at": r["available_at"],
            "kickoff_utc": r["kickoff_utc"], "validation": r["validation"],
        })
    return emitted
