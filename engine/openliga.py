"""OpenLigaDB bağdaştırıcısı (veri_motoru/ toplama katmanını kullanır).

Kaynak: https://api.openligadb.de — anahtarsız, ODbL-1.0 (atıf + aynı lisansla paylaşım).
Kullanım: Bundesliga / 2. Bundesliga / DFB-Pokal güncel sezon fikstürlerinin KESİN başlama saatleri
(OpenFootball'da saat yoksa ya da farklıysa) ve sonuçların bağımsız çapraz kontrolü. Sonuç/skor bu kaynaktan eğitime
YAZILMAZ; yalnızca uyuşmazlık raporlanır. Lig başına 12 saatlik önbellek; istekler arası en az 65 sn kuralı
önbellek sayesinde aşılmaz (bir derlemede lig başına en çok bir istek).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .config import RAW_DIR, ROOT
from .teams import canon

LICENSE = "ODbL-1.0 (OpenLigaDB; atıf: openligadb.de)"
SCOPES = {"de1": "bl1", "de2": "bl2", "decup": "dfb"}
CACHE_S = 12 * 3600
_VM = ROOT / "veri_motoru"


def _vm():
    if str(_VM) not in sys.path:
        sys.path.insert(0, str(_VM))
    import parsers  # noqa: E402  (veri_motoru)
    import sources
    import transport
    return parsers, sources, transport


def fetch(league: str, season: str, offline: bool = False) -> tuple[list[dict], dict]:
    """season: '2026-27' → OpenLigaDB sezonu 2026. Dönüş: ayrıştırılmış maç satırları, kaynak bilgisi."""
    parsers, sources, transport = _vm()
    scope, y = SCOPES[league], season[:4]
    feed = sources.Feed(f"ol-{league}", "openligadb", f"{sources.OPENLIGA}{scope}/{y}", "openliga", league if league != "decup" else "dfb",
                        f"{y}-{str(int(y) + 1)[2:]}", sources.ODBL, 1, CACHE_S, "Europe/Berlin", scope=scope)
    dest = RAW_DIR / "openligadb" / f"{scope}_{y}.json"
    meta = {"source": "OpenLigaDB", "url": feed.url, "license": LICENSE}
    fresh = dest.exists() and time.time() - dest.stat().st_mtime < CACHE_S
    if not offline and not fresh:
        rep = transport.Transport().fetch(feed)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(rep.body)
    if not dest.exists():
        raise RuntimeError("OpenLigaDB önbelleği yok")
    meta["fetched_at"] = datetime.fromtimestamp(dest.stat().st_mtime, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    rows = parsers.openliga(dest.read_bytes(), feed)
    return rows, meta


def _resolver(keys: set[str]):
    toks = {k: set(k.split()) for k in keys}

    def res(name: str) -> str | None:
        k = canon(name)
        if k in keys:
            return k
        t = set(k.split())
        c = [x for x, tx in toks.items() if t and (t <= tx or tx <= t)]
        if len(c) == 1:
            return c[0]
        c = [x for x, tx in toks.items() if len(t & tx) >= max(1, min(len(t), len(tx)) - 0) and len(t & tx) * 2 >= len(t | tx)]
        return c[0] if len(c) == 1 else None
    return res


def apply(league: str, season: str, matches: list[dict], report: dict, offline: bool = False) -> None:
    """Güncel sezon maçlarına OpenLigaDB başlama saatini ekler; sonuçları çapraz kontrol eder."""
    cur = [m for m in matches if m["season"] == season]
    if not cur or league not in SCOPES:
        return
    q = report.setdefault("quality", {"issues": []})
    try:
        rows, meta = fetch(league, season, offline)
    except Exception as e:  # kaynak kesintisi: saatler eksik kalır, raporlanır
        q["issues"].append(f"OpenLigaDB alınamadı: {str(e)[:120]}")
        return
    keys = {m["home"] for m in cur} | {m["away"] for m in cur}
    res = _resolver(keys)
    idx = {(m["home"], m["away"]): m for m in cur}
    unmapped, timed, fixed, moved, agree, mismatch, ex = set(), 0, 0, 0, 0, 0, []
    for r in rows:
        h, a = res(r["home"]["name"]), res(r["away"]["name"])
        if not h or not a:
            unmapped.update(x["name"] for x, k in ((r["home"], h), (r["away"], a)) if not k)
            continue
        m = idx.get((h, a))
        if m is None:
            continue
        if m["hg"] is None and r["status"] == "scheduled" and r.get("time"):
            if r["date"] != m["date"]:
                moved += 1  # OpenFootball tarihi eski; resmî program farklı
                m["date"] = r["date"]
            if m.get("time") != r["time"]:
                fixed += bool(m.get("time"))  # OpenFootball saati resmî programla çelişiyor
                timed += not m.get("time")
                m["time"] = r["time"]
                m["time_source"] = "openligadb"
        fin = r.get("score_90") or r.get("score_final")
        if m["hg"] is not None and fin is not None:
            if [m["hg"], m["ag"]] == list(fin):
                agree += 1
            else:
                mismatch += 1
                ex.append(f"{m['home_name'] if 'home_name' in m else h}-{a}: OF {m['hg']}-{m['ag']} OL {fin[0]}-{fin[1]}")
    report["sources"].append(meta | {"season": season, "use": "başlama saati + sonuç çapraz kontrolü"})
    q["openligadb"] = {"times_added": timed, "times_corrected": fixed, "dates_updated": moved, "crosscheck_agree": agree,
                       "crosscheck_mismatch": mismatch, "examples": ex[:5], "unmapped_teams": sorted(unmapped)[:10]}
    if fixed:
        q["issues"].append(f"OpenFootball'da {fixed} maçın saati resmî programla (OpenLigaDB) çelişiyordu; düzeltildi")
    if mismatch:
        q["issues"].append(f"OpenLigaDB ile {mismatch} sonuç uyuşmazlığı (ör. {ex[0]})")
    if unmapped:
        q["issues"].append(f"OpenLigaDB takım adı eşleşmedi: {', '.join(sorted(unmapped)[:5])}")
