"""Bağımsız futbol veri motorunun komut satırı."""
import argparse
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from time import time
from urllib.parse import urlsplit

from archive import Archive, iso_time, utc_stamp
from parsers import aware_time, dumps, parse
from reconcile import bot_rows, reconcile
from sources import FEEDS, ODBL
from transport import AccessError, Transport


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                         dir=path.parent, prefix="."+path.name+"-") as target:
            name = target.name
            json.dump(data, target, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            target.write("\n")
        os.replace(name, path)
        name = None
    finally:
        if name:
            Path(name).unlink(missing_ok=True)


def select_feeds(research, keys=None, league=None):
    feeds = [f for f in FEEDS if f.research == research and (league is None or f.league == league)]
    if keys:
        requested = set(keys.split(","))
        found = {f.key for f in feeds}
        if missing := requested - found:
            raise ValueError("Bu arşivde kaynak yok: " + ", ".join(sorted(missing)))
        feeds = [f for f in feeds if f.key in requested]
    if not feeds:
        raise ValueError("Uygun kaynak yok")
    return feeds


def collect_feed(archive, transport, feed, refresh=False):
    state = archive.state(feed.key)
    report = {"key": feed.key, "provider": feed.provider, "url": feed.url,
              "license": feed.license, "league": feed.league, "season": feed.season}
    if not refresh and state.get("checked") and time() - state["checked"] < feed.ttl:
        return report | {"status": "cached", "archived": state["count"], "last_checked": iso_time(state["checked"])}
    host = urlsplit(feed.url).hostname
    intervals = ["host:" + host, "provider:" + feed.provider]
    if feed.provider == "openligadb":
        intervals.append("league:" + feed.scope)
    for scope in intervals:
        if hold := archive.hold(scope):
            return report | {"status": "hold", "message": hold["reason"],
                             "retry_after": iso_time(hold["until_time"]), "archived": state.get("count", 0)}
    try:
        if feed.provider == "openligadb":
            archive.set_hold("league:" + feed.scope, 65, "OpenLigaDB lig başına asgari aralık")
        response = transport.fetch(feed, state.get("etag"), state.get("last_modified"))
        seen = utc_stamp()
        packet = {"http": response.status, "request_finished_at": seen, "bytes": len(response.body or b"")}
        if response.status == 304:
            if not state.get("digest"):
                raise ValueError("Önbelleksiz kaynak 304 döndürdü")
            archive.checked(feed.key, response.etag, response.last_modified)
            return report | packet | {"status": "not_modified", "archived": state["count"]}
        if sha256(response.body).hexdigest() == state.get("digest"):
            archive.checked(feed.key, response.etag, response.last_modified)
            return report | packet | {"status": "same_content", "archived": state["count"]}
        rows, stats = parse(response.body, feed)
        archive_details = archive.accept(feed, response, rows, seen)
        return report | packet | stats | archive_details | {"status": "updated", "archived": archive.state(feed.key)["count"]}
    except AccessError as error:
        if error.hold:
            scope = "host:" + host if error.kind == "rate_limited" else "provider:" + feed.provider
            archive.set_hold(scope, error.hold, str(error))
        return report | {"status": error.kind, "http": error.status, "message": str(error),
                         "archived": state.get("count", 0)}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError) as error:
        return report | locals().get("packet", {}) | {"status": "rejected", "message": str(error)[:240],
                                                     "archived": state.get("count", 0)}


def do_collect(args, archive):
    active = select_feeds(args.research, args.source, args.league)
    access = Transport()
    results = []
    for feed in active:
        result = collect_feed(archive, access, feed, args.refresh)
        results.append(result)
        print(feed.key, result["status"], result.get("archived", 0), result.get("message", ""), flush=True)
    successes = {"updated", "cached", "not_modified", "same_content"}
    archive_count = sum(r["archived"] for r in results)
    degraded = any(r["status"] not in successes for r in results)
    output = {"generated_at": utc_stamp(), "research": args.research, "degraded": degraded,
              "archive_record_count_for_selected_feeds": archive_count, "sources": results}
    atomic_json(args.output, output)
    return (3 if degraded else 0) if archive_count else 2


def do_report(args, archive):
    reports = []
    for feed in select_feeds(args.research, args.source, args.league):
        state = archive.state(feed.key)
        report = {"source": feed.key, "league": feed.league, "season": feed.season, "url": feed.url,
                  "license": feed.license, "last_checked": iso_time(state.get("checked")),
                  "archive_records": state.get("count", 0)}
        reports.append(report | archive.summary(feed.key))
    if args.output:
        atomic_json(args.output, {"generated_at": utc_stamp(), "sources": reports})
    else:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0


def do_export(args, archive):
    cutoff = None
    if args.as_of:
        cutoff = aware_time(args.as_of)
        if cutoff is None:
            raise ValueError("--as-of için saat dilimi zorunlu, ör. 2026-12-09T15:00:00Z")
        cutoff = datetime.fromisoformat(cutoff.replace("Z", "+00:00")).isoformat(
            timespec="microseconds").replace("+00:00", "Z")
    feeds = select_feeds(args.research, args.source, args.league)
    if args.format == "bot" and args.research:
        raise ValueError("StatsBomb araştırma arşivi ana proje dışa aktarımına dahil edilmez")
    if args.format == "bot" and not args.league:
        raise ValueError("Bot dışa aktarımı için --league zorunlu")
    if args.format == "bot" and any(feed.license == ODBL for feed in feeds) and not args.include_odbl:
        # İki kaynakla kontrol edin. Dışa aktarılan bot kaydı ve karşılaştırma ayrıntıları ayrı kalır.
        include_odbl = False
    else:
        include_odbl = True
    all_records = [row for feed in feeds for row in archive.current(feed.key, cutoff)]
    if not all_records:
        raise ValueError("Bu kaynaklar ve zaman kesiti için arşiv kaydı yok")
    notes = {"schema": 1, "generated_at": utc_stamp(), "as_of": args.as_of,
             "sources": [{"id": feed.key, "url": feed.url, "license": feed.license} for feed in feeds]}
    if args.research:
        notes["attribution"] = "StatsBomb Open Data. Yayın atfı ve logo koşullarını Hudl deposundan inceleyin."
    if args.format == "observations":
        atomic_json(args.output, notes | {"records": all_records})
        print(f"{len(all_records)} gözlem yazıldı")
        return 0
    matches, conflicts = reconcile(row for row in all_records if row["kind"] == "match")
    independent = sum(r.get("validation") == "score_agreement" for r in matches)
    if not include_odbl:
        # ODbL'li kayıt öncelikli seçilmişse CC0 eşini bulun. Çelişkili eşler zaten dışarıda.
        primary = {(r["source_key"], r["id"]): r for r in all_records if r["kind"] == "match"}
        filtered = []
        for row in matches:
            if row["license"] != ODBL:
                filtered.append(row)
                continue
            alternatives = [x for x in primary.values() if x["license"] != ODBL and
                            (x["league"], x["season"], x["date"], x["home"]["key"], x["away"]["key"]) ==
                            (row["league"], row["season"], row["date"], row["home"]["key"], row["away"]["key"])]
            if len(alternatives) == 1:
                filtered.append(alternatives[0] | {"canonical_id": row["canonical_id"],
                                                   "validation": row["validation"]})
        matches = filtered
    output_rows = bot_rows(matches) if args.format == "bot" else matches
    if not output_rows:
        raise ValueError("Yayımlanabilir kayıt yok; mevcut çıktı korunuyor. Lig, zaman kesiti ve lisans seçimini inceleyin.")
    if args.format == "bot":
        if not include_odbl:
            notes["sources"] = [entry for entry in notes["sources"] if entry["license"] != ODBL]
        atomic_json(args.output, output_rows)
        # Çelişen alternatif skorları bot dosyasına veya yan dosyasına taşımayın.
        from collections import Counter
        notes.update({"match_count": len(output_rows), "matched_scores": independent,
                      "conflict_counts": dict(Counter(c["type"] for c in conflicts))})
        atomic_json(str(args.output) + ".meta.json", notes)
    else:
        atomic_json(args.output, notes | {"matches": output_rows, "conflicts": conflicts})
    print(f"{len(output_rows)} maç yazıldı, {independent} skor eşleşmesi, {len(conflicts)} çelişkili/belirsiz eşleşme")
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    pp = argparse.ArgumentParser(description="Anahtarsız, yerel futbol veri motoru")
    pp.add_argument("--research", action="store_true", help="StatsBomb için ayrı araştırma arşivi")
    pp.add_argument("--db", type=Path, help="Farklı SQLite arşiv yolu")
    sub = pp.add_subparsers(dest="action", required=True)
    for command in ("collect", "report", "export"):
        parser = sub.add_parser(command)
        parser.add_argument("--source", help="Virgülle ayrılmış kaynak anahtarları")
        parser.add_argument("--league")
        if command == "collect":
            parser.add_argument("--refresh", action="store_true", help="TTL yerine koşullu HTTP kontrolü")
            parser.add_argument("--output", default="out/collection.json")
        elif command == "report":
            parser.add_argument("--output")
        else:
            parser.add_argument("--format", choices=("observations", "reconciled", "bot"), default="observations")
            parser.add_argument("--as-of", help="Saat dilimli ISO 8601 bilgi kesiti")
            parser.add_argument("--include-odbl", action="store_true", help="Bot çıktısına ODbL kaydı dahil et")
            parser.add_argument("--output", required=True)
    sub.add_parser("sources")
    history = sub.add_parser("history")
    history.add_argument("source")
    history.add_argument("record")
    raw = sub.add_parser("raw")
    raw.add_argument("digest")
    raw.add_argument("--output", required=True)
    args = pp.parse_args()
    if args.action == "sources":
        for f in select_feeds(args.research):
            print(f.key, f.league, f.season, f.license, f.url)
        return 0
    path = args.db or Path("data/research.sqlite3" if args.research else "data/archive.sqlite3")
    archive = Archive(path)
    try:
        if args.action == "history":
            for row in archive.history(args.source, args.record):
                print(dumps(row))
            return 0
        if args.action == "raw":
            target = Path(args.output)
            target.write_bytes(archive.raw(args.digest))
            return 0
        return {"collect": do_collect, "report": do_report, "export": do_export}[args.action](args, archive)
    except (KeyError, ValueError, OSError, sqlite3.Error) as error:
        print(f"İşlem tamamlanamadı. {error}", file=sys.stderr)
        return 2
    finally:
        archive.close()


if __name__ == "__main__":
    raise SystemExit(main())
