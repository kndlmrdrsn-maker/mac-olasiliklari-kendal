"""Kaynakları birleştirir, doğrular ve veri kalite raporu üretir.

Kural: OpenFootball fikstürü (tarih + devre skoru + varsa gol dakikası) esastır.
OpenFootball'da sonucu eksik kalan geçmiş tarihli maçlar, aynı sezonun Wikipedia
sonuç matrisinden doldurulur. Her iki kaynakta da sonucu olan maçlar çapraz
kontrol edilir; uyuşmazlık oranı eşiği aşarsa Wikipedia o sezon için kullanılmaz.
"""
from __future__ import annotations

import glob
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from . import fetch
from .config import LEAGUES, STATE_DIR, wiki_page
from .parse_openfootball import parse_file, season_key
from .parse_wikipedia import parse_results_matrix, transcluded_tables
from .teams import canon, display

MAX_MISMATCH_RATE = 0.02
MIN_CROSSCHECK = 10        # Wikipedia tamamlaması için iki kaynakta ortak en az sonuç (yoksa yalnız tam eşleme ile)
DERIVE_COVERAGE = 0.95     # 0-0 maçta devre/gol listesi türetmek için sezonun diğer maçlarındaki kapsama
MAX_MISSING_RESULTS = 0.25 # güncel sezonda geçmiş tarihli fikstürlerde sonucu eksik oranı (veri kalitesi kapısı)
FIRST_SEASON = "2018-19"


def league_files(league: str, offline: bool = False) -> tuple[list[tuple[str, Path]], dict]:
    cfg = LEAGUES[league]
    d = fetch.sync_repo(cfg["repo"], offline=offline)
    pat = str(d / cfg["pattern"].replace("{s}", "*"))
    rx = re.compile(re.escape(cfg["pattern"]).replace(re.escape("{s}"), r"(\d{4}(?:-\d{2})?)") + "$")
    out = []
    for f in sorted(glob.glob(pat)):
        rel = Path(f).relative_to(d).as_posix()
        m = rx.search(rel)
        if m and season_key(m.group(1)) >= FIRST_SEASON:
            out.append((m.group(1), Path(f)))  # ham sezon adı: takvim yılı ("2026") ayrıştırıcıya olduğu gibi gider
    meta = {"source": f"openfootball/{cfg['repo']}", "url": f"https://github.com/openfootball/{cfg['repo']}",
            "license": "CC0-1.0 (kamu malı)", "fetched_at": fetch.utcnow_iso(),
            "source_updated_at": fetch.repo_updated_at(d), "source_commit": fetch.repo_commit(d)}
    return out, meta


def _tokens(k: str) -> set[str]:
    return set(k.split())


def merge_aliases(season_keys: dict[str, set[str]]) -> dict[str, str]:
    """Aynı lig içinde, hiçbir sezonda birlikte görünmeyen ve biri diğerinin kelime alt kümesi olan
    anahtarları birleştirir (ör. 'union berlin' ~ '1 union berlin'). Tek aday yoksa birleştirmez."""
    keys = sorted(set().union(*season_keys.values())) if season_keys else []
    seasons_of = {k: {s for s, ks in season_keys.items() if k in ks} for k in keys}
    parent = {}
    for a in keys:
        cands = [b for b in keys if b != a and not (seasons_of[a] & seasons_of[b])
                 and (_tokens(a) < _tokens(b) or _tokens(b) < _tokens(a))]
        if len(cands) == 1:
            b = cands[0]
            # sık görüneni (sonra en kısa olanı) kanonik say
            keep = max((a, b), key=lambda k: (len(seasons_of[k]), -len(k)))
            other = b if keep == a else a
            parent.setdefault(other, keep)
    out = {}
    for k in keys:
        r, seen = k, set()
        while r in parent and r not in seen:
            seen.add(r)
            r = parent[r]
        out[k] = r
    return out


def _sim(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    j = len(ta & tb) / len(ta | tb)
    if a in b or b in a:
        j = max(j, 0.75)
    # önek eşleşmesi (ör. 'wolves' ~ 'wolverhampton')
    if any(x[:5] == y[:5] and len(x) >= 5 and len(y) >= 5 for x in ta for y in tb):
        j = max(j, 0.5)
    return j


def map_wiki_teams(wteams: dict, teams: set[str]) -> tuple[dict, list]:
    """Wikipedia takım kodlarını fikstür anahtarlarına eşler: tam eşleşme, sonra tekil en iyi benzerlik."""
    code2key, unmapped = {}, []
    used = set()
    pending = []
    for code, t in wteams.items():
        k = t["key"] if t["key"] in teams else (t["key_target"] if t["key_target"] in teams else None)
        if k is None:
            pending.append(code)
        else:
            code2key[code] = k
            used.add(k)
    for code in pending:
        t = wteams[code]
        free = [k for k in teams if k not in used]
        sc = sorted(((max(_sim(t["key"], k), _sim(t["key_target"], k)), k) for k in free), reverse=True)
        if sc and sc[0][0] >= 0.5 and (len(sc) == 1 or sc[1][0] < sc[0][0]):
            code2key[code] = sc[0][1]
            used.add(sc[0][1])
        else:
            unmapped.append(t["display"])
    return code2key, unmapped


def wiki_matrix(league: str, season: str, offline: bool) -> tuple[dict, dict]:
    """Sezon sayfasındaki sonuç matrisi; sayfada yoksa çağrılan tablo şablonuna bakılır."""
    p = fetch.wikipedia_wikitext(wiki_page(league, season), league, season, offline=offline)
    text = p.read_text(encoding="utf-8")
    try:
        return parse_results_matrix(text), fetch.read_meta(p)
    except ValueError:
        for name in transcluded_tables(text):
            p2 = fetch.wikipedia_wikitext("Template:" + name, league + "_tpl", season, offline=offline)
            try:
                return parse_results_matrix(p2.read_text(encoding="utf-8")), fetch.read_meta(p2)
            except ValueError:
                continue
        raise


def load_league(league: str, today: date, offline: bool = False) -> tuple[list[dict], dict]:
    files, ofmeta = league_files(league, offline=offline)
    if not files:
        raise RuntimeError(f"{league}: OpenFootball dosyası yok")
    matches: list[dict] = []
    report = {"league": league, "seasons": {}, "sources": [ofmeta | {"files": [f.name for _, f in files]}],
              "errors": [], "wiki_targets": {}}
    for season, f in files:
        try:
            ms = parse_file(f, league, season)
        except ValueError as e:  # kaynaktaki hatalı satır: o sezon dosyası dışarıda kalır, raporlanır
            report["errors"].append(f"{season}: dosya okunamadı: {e}")
            continue
        for m in ms:
            m["home"] = canon(m["home_raw"])
            m["away"] = canon(m["away_raw"])
            m["date_approx"] = False
        matches.extend(ms)
    # aynı takımın farklı yazımlarını birleştir
    skeys: dict[str, set[str]] = {}
    for m in matches:
        skeys.setdefault(m["season"], set()).update((m["home"], m["away"]))
    amap = merge_aliases(skeys)
    names: dict[str, Counter] = {}
    for m in matches:
        m["home"], m["away"] = amap[m["home"]], amap[m["away"]]
        w = 3 if m["season"] == max(skeys) else 1  # görünen ad: güncel sezondaki yazım öncelikli
        names.setdefault(m["home"], Counter())[m["home_raw"]] += w
        names.setdefault(m["away"], Counter())[m["away_raw"]] += w
    report["merged_aliases"] = {k: v for k, v in amap.items() if k != v}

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
                parsed, wmeta = wiki_matrix(league, season, offline)
                report["sources"].append({k: wmeta.get(k) for k in ("source", "url", "license", "fetched_at", "source_updated_at", "page", "revid")} | {"page_update_field": parsed["update"], "season": season})
                code2key, unmapped = map_wiki_teams(parsed["teams"], teams)
                if unmapped:
                    raise ValueError(f"eşleşmeyen Wikipedia takımları: {unmapped}")
                for code, k in code2key.items():
                    if parsed["teams"][code]["target"]:
                        report["wiki_targets"][parsed["teams"][code]["target"]] = k
                idx: dict[tuple, list] = {}
                for m in sm:
                    idx.setdefault((m["home"], m["away"]), []).append(m)
                agree = mismatch = filled = not_in_fixture = ambiguous = 0
                mism = []
                for r in parsed["results"]:
                    key = (code2key[r["home_code"]], code2key[r["away_code"]])
                    lst = idx.get(key)
                    if not lst:
                        not_in_fixture += 1
                        continue
                    if len(lst) > 1:  # aynı eşleşme sezonda birden çok kez: matris hangisi olduğunu söylemez
                        ambiguous += 1
                        continue
                    m = lst[0]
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
                srep["crosscheck_low"] = checked < MIN_CROSSCHECK
                srep.update({"wikipedia_update": parsed["update"], "crosscheck_agree": agree,
                             "crosscheck_mismatch": mismatch, "crosscheck_examples": mism[:5],
                             "wikipedia_results_not_in_fixture": not_in_fixture,
                             "wikipedia_results_ambiguous": ambiguous})
                if checked and rate > MAX_MISMATCH_RATE:
                    srep["wikipedia_used"] = False
                    report["errors"].append(f"{season}: Wikipedia çapraz kontrol uyuşmazlığı {rate:.1%} > eşik; kullanılmadı")
                elif checked < MIN_CROSSCHECK and (unmapped or ambiguous or not_in_fixture):
                    # ortak sonuç az ve eşleme eksiksiz değil: doğrulanamayan tamamlama kabul edilmez
                    srep["wikipedia_used"] = False
                    report["errors"].append(f"{season}: Wikipedia ile ortak sonuç {checked} < {MIN_CROSSCHECK} ve eşleme "
                                            f"eksik ({not_in_fixture} fikstürde yok, {ambiguous} belirsiz); kullanılmadı")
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

    if league in ("de1", "de2"):
        from . import openliga
        from .config import CURRENT_SEASON
        openliga.apply(league, CURRENT_SEASON, matches, report, offline)
    _quality_pass(league, matches, report, today)
    team_names = {k: display(k, c.most_common(1)[0][0]) for k, c in names.items()}
    seen: Counter = Counter()
    for m in sorted(matches, key=lambda m: (m["date"], m.get("time") or "", m["home"], m["away"])):
        m["home_name"] = team_names[m["home"]]
        m["away_name"] = team_names[m["away"]]
        base = f"{league}-{m['season']}-{m['home']}-{m['away']}".replace(" ", "_")
        seen[base] += 1
        # aynı eşleşme sezonda birden çok kez oynanıyorsa (bölünmüş ligler) sıra eki
        m["id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
    ids = Counter(m["id"] for m in matches)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:  # kimlik çakışması kalmamalı; kalırsa ilk kayıt dışındakiler çıkarılır
        report["errors"].append(f"Yinelenen maç kimlikleri çıkarıldı: {dup[:5]}")
        keep, seen_id = [], set()
        for m in matches:
            if m["id"] not in seen_id:
                keep.append(m)
                seen_id.add(m["id"])
        matches[:] = keep
    matches.sort(key=lambda m: (m["date"], m["time"] or "", m["id"]))
    return matches, report


def _season_end(season: str) -> str:
    return f"{int(season[:4]) + 1}-07-01"


def _quality_pass(league: str, matches: list[dict], report: dict, today: date) -> None:
    """Otomatik veri denetimi: yinelenen maç, devre > maç sonu, türetilmiş devre/gol listesi kapsamı,
    sonucun sisteme ulaşma (kullanılabilirlik) zamanı, eksik sonuç oranı."""
    q = report.setdefault("quality", {"issues": []})
    # 1) aynı sezon + tarih + eşleşme iki kez: ikincisi çıkarılır (bölünmüş liglerde farklı tarihli tekrarlar meşrudur)
    seen, keep, dups = set(), [], 0
    for m in matches:
        k = (m["season"], m["date"], m["home"], m["away"])
        if k in seen:
            dups += 1
            continue
        seen.add(k)
        keep.append(m)
    matches[:] = keep
    if dups:
        q["issues"].append(f"{dups} yinelenen maç satırı çıkarıldı")
    # 2) devre skoru maç sonunu aşamaz
    bad_ht = 0
    for m in matches:
        if m["hg"] is not None and m.get("hthg") is not None and (m["hthg"] > m["hg"] or m["htag"] > m["ag"]):
            m["hthg"] = m["htag"] = None
            m["goals"] = None
            bad_ht += 1
    if bad_ht:
        q["issues"].append(f"{bad_ht} maçta devre skoru maç sonunu aşıyordu; devre verisi kullanılmadı")
    # 3) 0-0 maçlar için türetilmiş devre skoru / boş gol listesi yalnızca sezonun diğer maçlarında
    #    kapsama tamsa tutulur (aksi halde golsüz maçlar yarı ve dakika eğitiminde fazla temsil edilir)
    for season in sorted({m["season"] for m in matches}):
        pl = [m for m in matches if m["season"] == season and m["hg"] is not None and (m["hg"] + m["ag"]) > 0]
        if not pl:
            continue
        ht_cov = sum(m.get("hthg") is not None for m in pl) / len(pl)
        g_cov = sum(m.get("goals") is not None for m in pl) / len(pl)
        dropped = 0
        for m in matches:
            if m["season"] == season and m["hg"] == 0 and m["ag"] == 0 and m.get("source") == "openfootball":
                if ht_cov < DERIVE_COVERAGE and m.get("hthg") is not None:
                    m["hthg"] = m["htag"] = None
                    dropped += 1
                if g_cov < DERIVE_COVERAGE and m.get("goals") == []:
                    m["goals"] = None
        report["seasons"].setdefault(season, {})["ht_coverage_nonzero"] = round(ht_cov, 3)
        report["seasons"][season]["goal_minute_coverage_nonzero"] = round(g_cov, 3)
        if dropped:
            report["seasons"][season]["derived_ht_dropped"] = dropped
    # 4) kullanılabilirlik: tarihi yaklaşık (Wikipedia) sonuçlar, geçmiş sınavda ancak sistemin sonucu ilk
    #    gördüğü günden ya da sezon sonundan (hangisi önceyse) sonra eğitime girer
    fs_path = STATE_DIR / f"first_seen_{league}.json"
    fs = json.loads(fs_path.read_text(encoding="utf-8")) if fs_path.exists() else {}
    for m in matches:
        if m["hg"] is None or not m.get("date_approx"):
            continue
        seen_at = None
        base = f"{league}-{m['season']}-{m['home']}-{m['away']}".replace(" ", "_")
        for key in (base, base + "-2", base + "-3"):
            if key in fs and fs[key].get("score") == f"{m['hg']}-{m['ag']}":
                seen_at = fs[key]["seen"][:10]
                break
        seen_next = (date.fromisoformat(seen_at) + timedelta(days=1)).isoformat() if seen_at else (today + timedelta(days=1)).isoformat()
        m["avail"] = max(m["date"], min(_season_end(m["season"]), seen_next))
    # 5) güncel sezonda tarihi geçmiş fikstürlerde sonucu eksik oranı
    cur = max((m["season"] for m in matches), default=None)
    past = [m for m in matches if m["season"] == cur and date.fromisoformat(m["date"]) < today - timedelta(days=2)]
    miss = sum(1 for m in past if m["hg"] is None)
    q["missing_result_share"] = round(miss / len(past), 3) if past else None
    q["missing_results"] = miss
    if past and miss / len(past) > MAX_MISSING_RESULTS:
        q["issues"].append(f"güncel sezonda tarihi geçmiş {len(past)} fikstürün {miss} tanesinde sonuç yok")
    # 6) saat bilgisi
    up = [m for m in matches if m["season"] == cur and m["hg"] is None and date.fromisoformat(m["date"]) >= today]
    q["upcoming_time_known_share"] = round(sum(bool(m.get("time")) for m in up) / len(up), 3) if up else None
