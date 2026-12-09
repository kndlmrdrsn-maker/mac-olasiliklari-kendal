"""Sürüm geçmişi ve ham veri için işlem güvenli SQLite arşivi."""
import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import time
from zlib import compress, decompress

from parsers import dumps


SCHEMA = """
CREATE TABLE IF NOT EXISTS feed (
    key TEXT PRIMARY KEY, etag TEXT, last_modified TEXT, checked REAL,
    digest TEXT, count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS holds (scope TEXT PRIMARY KEY, until_time REAL, reason TEXT);
CREATE TABLE IF NOT EXISTS blobs (digest TEXT PRIMARY KEY, body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY, feed_key TEXT NOT NULL, digest TEXT NOT NULL, source_url TEXT NOT NULL,
    observed_at TEXT NOT NULL, license TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY, feed_key TEXT NOT NULL, record_id TEXT NOT NULL, digest TEXT NOT NULL,
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id), payload BLOB NOT NULL,
    observed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS version_history ON versions(feed_key, record_id, observed_at, id);
CREATE TABLE IF NOT EXISTS latest (
    feed_key TEXT NOT NULL, record_id TEXT NOT NULL,
    version_id INTEGER NOT NULL REFERENCES versions(id), PRIMARY KEY(feed_key, record_id)
);
"""


def utc_stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def iso_time(value):
    if value is None:
        return None
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Archive:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def state(self, key):
        row = self.db.execute("SELECT * FROM feed WHERE key=?", (key,)).fetchone()
        return dict(row) if row else {}

    def hold(self, scope):
        row = self.db.execute("SELECT * FROM holds WHERE scope=?", (scope,)).fetchone()
        return dict(row) if row and row["until_time"] > time() else None

    def set_hold(self, scope, seconds, reason):
        with self.db:
            self.db.execute("""
                INSERT INTO holds VALUES (?, ?, ?) ON CONFLICT(scope) DO UPDATE SET
                until_time=max(holds.until_time, excluded.until_time), reason=excluded.reason
            """, (scope, time() + seconds, reason))

    def checked(self, key, etag, modified):
        with self.db:
            self.db.execute("""UPDATE feed SET checked=?, etag=coalesce(?, etag),
                               last_modified=coalesce(?, last_modified) WHERE key=?""",
                            (time(), etag, modified, key))

    def current(self, key, as_of=None):
        if as_of is None:
            query = """SELECT v.*, s.source_url, s.license FROM latest l
                       JOIN versions v ON v.id=l.version_id JOIN snapshots s ON s.id=v.snapshot_id
                       WHERE l.feed_key=? ORDER BY v.record_id"""
            params = (key,)
        else:
            query = """SELECT v.*, s.source_url, s.license FROM versions v JOIN snapshots s ON s.id=v.snapshot_id
                       WHERE v.id IN (SELECT max(id) FROM versions WHERE feed_key=? AND observed_at<=?
                                      GROUP BY record_id) ORDER BY v.record_id"""
            params = (key, as_of)
        for row in self.db.execute(query, params):
            yield self._decoded(row)

    def history(self, key, record_id):
        params = (key, record_id)
        for row in self.db.execute("""
            SELECT v.*, s.source_url, s.license FROM versions v JOIN snapshots s ON s.id=v.snapshot_id
            WHERE v.feed_key=? AND v.record_id=? ORDER BY v.id
        """, params):
            yield self._decoded(row)

    @staticmethod
    def _decoded(row):
        return json.loads(decompress(row["payload"])) | {
            "source_url": row["source_url"], "license": row["license"],
            "available_at": row["observed_at"], "source_key": row["feed_key"],
        }

    def raw(self, digest):
        row = self.db.execute("SELECT body FROM blobs WHERE digest=?", (digest,)).fetchone()
        if row is None:
            raise KeyError(digest)
        return decompress(row["body"])

    def accept(self, feed, reply, records, observed_at):
        body = reply.body
        digest = sha256(body).hexdigest()
        changed = 0
        retained = 0
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            prev = {r["record_id"]: r for r in self.db.execute("""
                SELECT v.record_id, v.digest, v.payload FROM latest l JOIN versions v ON v.id=l.version_id
                WHERE l.feed_key=?
            """, (feed.key,))}
            missing = prev.keys() - records.keys()
            if len(missing) > max(2, int(len(prev) * 0.02)):
                raise ValueError(f"Kimlik kaybı şüphesi: önceki kayıtlardan {len(missing)} tanesi yok")
            for key in prev.keys() & records.keys():
                new = records[key]
                if new.get("kind") != "match" or new.get("score_final") is not None:
                    continue
                old = json.loads(decompress(prev[key]["payload"]))
                if old.get("score_final") is not None and new.get("status") not in ("awarded",):
                    raise ValueError(f"Doğrulanmış skor siliniyor: {key}")
            self.db.execute("INSERT OR IGNORE INTO blobs VALUES (?, ?)", (digest, compress(body, 5)))
            cur = self.db.execute("""INSERT INTO snapshots(feed_key,digest,source_url,observed_at,license)
                                    VALUES(?,?,?,?,?)""",
                                  (feed.key, digest, feed.url, observed_at, feed.license))
            snapshot = cur.lastrowid
            for key, value in records.items():
                encoded = dumps(value).encode()
                row_hash = sha256(encoded).hexdigest()
                if key in prev and prev[key]["digest"] == row_hash:
                    continue
                cur = self.db.execute("""INSERT INTO versions(feed_key,record_id,digest,snapshot_id,payload,observed_at)
                                        VALUES(?,?,?,?,?,?)""",
                                      (feed.key, key, row_hash, snapshot, compress(encoded, 3), observed_at))
                self.db.execute("""INSERT INTO latest VALUES(?,?,?) ON CONFLICT(feed_key,record_id)
                                  DO UPDATE SET version_id=excluded.version_id""", (feed.key, key, cur.lastrowid))
                changed += 1
            retained = len(missing)
            self.db.execute("""INSERT INTO feed VALUES(?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET
                               etag=excluded.etag,last_modified=excluded.last_modified,checked=excluded.checked,
                               digest=excluded.digest,count=excluded.count""",
                            (feed.key, reply.etag, reply.last_modified, time(), digest, len(records) + retained))
        return {"changed": changed, "retained": retained, "digest": digest}

    def summary(self, key):
        kinds = Counter()
        matches = Counter()
        dates = []
        for row in self.current(key):
            kinds[row["kind"]] += 1
            if row.get("date"):
                dates.append(row["date"])
            if row["kind"] == "match":
                for field in ("time", "kickoff_utc", "score_final", "score_90", "score_1h", "score_2h", "goals"):
                    matches[field] += row.get(field) is not None
                matches["goals_nonempty"] += bool(row.get("goals"))
            elif row["kind"] == "event_summary":
                matches["events"] += row["event_count"]
                matches["starting_elevens"] += len(row["starting_elevens"])
            elif row["kind"] == "lineups":
                matches["lineup_players"] += sum(len(side["lineup"]) for side in row["lineups"])
            elif row["kind"] == "match_goals":
                matches["goal_events"] += len(row["goals"])
        return {"kinds": dict(kinds), "fields": dict(matches),
                "date_min": min(dates, default=None), "date_max": max(dates, default=None)}
