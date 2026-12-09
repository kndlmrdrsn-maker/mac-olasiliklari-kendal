import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError

from archive import Archive
from motor import collect_feed
from page_snapshot import events_from_page
from parsers import match, parse
from reconcile import bot_rows, reconcile
from sources import FEEDS
from transport import AccessError, Reply, Transport, check_body, retry_after

A = "2026-12-01T12:00:00.000000Z"
B = "2026-12-02T12:00:00.000000Z"


def feed(key, minimum=1):
    from dataclasses import replace
    return replace(next(f for f in FEEDS if f.key == key), min_rows=minimum)


def reply(raw):
    return Reply(200, raw, "test", None)


def fixture(f, date="2026-08-20", ft=(2, 1), stage="Matchday 1"):
    return match(f, date, "FC Bayern München", "VfB Stuttgart", stage=stage, ht=[1, 0], ft90=ft)


class ParserTests(unittest.TestCase):
    def test_flat_score_and_postponed(self):
        source = feed("of-eng1")
        base = {"date": "2026-08-29", "team1": "A", "team2": "B", "round": "2"}
        data = {"name": "Premier League", "matches": [
            base | {"score": [0, 0]}, base | {"round": "3", "status": "postponed"},
        ]}
        rows, _ = parse(json.dumps(data).encode(), source)
        scored, pending = rows.values()
        self.assertEqual(scored["score_90"], [0, 0])
        self.assertIsNone(scored["score_1h"])
        self.assertEqual(pending["status"], "postponed")
        self.assertIsNone(pending["score_90"])

    def test_txt_quarantine_penalty_and_extra(self):
        data = """= Cup
▪ Round 1
Fri Aug 14 2026
  14:00 Team A v Team B 0-3 (1-1)
  15:00 Team A v Team C 3-2 (1-0)
    (Player 12', 89', 90+6'; Player 70', 80')
  16:00 Team D v Team B 4-3 pen.
""".encode("utf-8")
        rows, stats = parse(data, feed("of-tr1-2026-27"))
        bad, good, penalty = rows.values()
        self.assertEqual(stats["quarantined"], 1)
        self.assertEqual(bad["kind"], "quarantine")
        self.assertEqual(good["goals"][-1]["added"], 6)
        self.assertEqual(good["score_2h"], [2, 2])
        self.assertEqual(penalty["status"], "finished_score_ambiguous")
        self.assertIsNone(penalty["score_90"])

    def test_different_international_scores_are_not_picked_silently(self):
        raw = b"""date,home_team,away_team,home_score,away_score,tournament,city,country,neutral
1974-02-17,Tahiti,New Caledonia,2,1,Friendly,Somewhere,Tahiti,FALSE
1974-02-17,Tahiti,New Caledonia,1,2,Friendly,Somewhere,Tahiti,FALSE
"""
        rows, stats = parse(raw, feed("intl-men"))
        row = next(iter(rows.values()))
        self.assertEqual(row["kind"], "quarantine")
        self.assertEqual(len(row["variants"]), 2)
        self.assertEqual(stats["quarantined"], 1)

    def test_source_schema_missing_and_small_rejected(self):
        with self.assertRaises(ValueError):
            parse(b"bad,csv\nx,y", feed("intl-men"))
        with self.assertRaises(ValueError):
            parse(b'{"name":"League","matches":[]}', feed("of-eng1"))

    def test_local_structured_sport_event_and_no_schema(self):
        html = """<script type="application/ld+json">{"@graph":[{"@type":"SportsEvent",
                  "startDate":"2026-12-09T18:00Z","homeTeam":{"name":"H"},"awayTeam":{"name":"A"}}]}</script>"""
        self.assertEqual(events_from_page(html)[0]["awayTeam"]["name"], "A")
        with self.assertRaises(ValueError):
            events_from_page("<html><p>No results</p></html>")
        with self.assertRaises(AccessError):
            events_from_page("<html><title>CAPTCHA</title></html>")


class AccessTests(unittest.TestCase):
    def test_challenge_html_error_and_empty_are_distinguished(self):
        with self.assertRaises(AccessError) as err:
            check_body(b"<html><meta>verify you are human</html>", "text/html")
        self.assertEqual(err.exception.kind, "blocked")
        self.assertGreater(err.exception.hold, 0)
        with self.assertRaises(AccessError) as err:
            check_body(b"<!doctype html><h1>404</h1>", "text/plain")
        self.assertEqual(err.exception.kind, "unexpected_html")
        with self.assertRaises(AccessError):
            check_body(b"", "text/plain")

    def test_url_policy_and_no_unapproved_redirect(self):
        from dataclasses import replace
        source = feed("of-eng1")
        http = Transport()
        fake = source.url.replace("raw.githubusercontent.com", "example.org")
        with self.assertRaises(AccessError):
            http.fetch(replace(source, url=fake))
        from transport import NoRedirect
        with self.assertRaises(AccessError) as err:
            NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org")
        self.assertEqual(err.exception.kind, "redirect")

    def test_http_429_not_retried_and_read_retry_after(self):
        t = Transport()
        t.opener = Mock()
        t.opener.open.side_effect = HTTPError("https://example.net", 429, "", {"Retry-After": "73"}, None)
        with self.assertRaises(AccessError) as err:
            t.fetch(feed("of-eng1"))
        self.assertEqual(err.exception.hold, 73)
        self.assertEqual(t.opener.open.call_count, 1)
        self.assertEqual(retry_after("x", 77), 77)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.archive = Archive(Path(self.tmp.name) / "test.sqlite3")
        self.source = feed("of-de1")

    def tearDown(self):
        self.archive.close()
        self.tmp.cleanup()

    def save(self, row, raw, when):
        return self.archive.accept(self.source, reply(raw), {row["id"]: row}, when)

    def test_timestamp_history_and_deduplicated_observations(self):
        first, corrected = fixture(self.source), fixture(self.source, ft=(2, 2))
        initial = self.save(first, b"body A", A)
        self.assertEqual(initial["changed"], 1)
        equal = self.save(first, b"body A changed metadata", B)
        self.assertEqual(equal["changed"], 0)
        self.save(corrected, b"body B", B)
        self.assertEqual(self.archive.raw(initial["digest"]), b"body A")
        self.assertEqual([r["score_90"] for r in self.archive.current(self.source.key, A)], [[2, 1]])
        self.assertEqual([r["score_90"] for r in self.archive.current(self.source.key)], [[2, 2]])
        self.assertEqual(len(list(self.archive.history(self.source.key, first["id"]))), 2)
        self.assertEqual(list(self.archive.current(self.source.key, "2000-01-01T00:00:00Z")), [])

    def test_invalid_update_preserves_last_success(self):
        first = fixture(self.source)
        self.save(first, b"valid", A)
        mock = Mock()
        mock.fetch.return_value = reply(b'{"name":"Broken","matches":[]}')
        failure = collect_feed(self.archive, mock, self.source, refresh=True)
        self.assertEqual(failure["status"], "rejected")
        self.assertEqual(list(self.archive.current(self.source.key))[0]["score_90"], [2, 1])
        pending = fixture(self.source) | {"score_final": None, "score_90": None, "status": "scheduled"}
        with self.assertRaises(ValueError):
            self.save(pending, b"regression", B)
        self.assertEqual(list(self.archive.current(self.source.key))[0]["available_at"], A)

    def test_incremental_ttl_and_conditional_request(self):
        self.save(fixture(self.source), b"valid", A)
        mock = Mock()
        self.assertEqual(collect_feed(self.archive, mock, self.source)["status"], "cached")
        mock.fetch.assert_not_called()
        mock.fetch.return_value = Reply(304, None, "test", None)
        self.assertEqual(collect_feed(self.archive, mock, self.source, True)["status"], "not_modified")
        mock.fetch.assert_called_once_with(self.source, "test", None)
        self.assertEqual(self.archive.summary(self.source.key)["fields"]["score_90"], 1)

    def test_block_stops_provider_and_other_provider_can_run(self):
        mock = Mock()
        mock.fetch.side_effect = AccessError("blocked", "CAPTCHA", 403, 86400)
        self.assertEqual(collect_feed(self.archive, mock, self.source, True)["status"], "blocked")
        self.assertEqual(collect_feed(self.archive, mock, feed("of-eng2"), True)["status"], "hold")
        self.assertEqual(mock.fetch.call_count, 1)
        mock.fetch.side_effect = None
        mock.fetch.return_value = reply(b"invalid-format")
        self.assertEqual(collect_feed(self.archive, mock, feed("intl-women"), True)["status"], "rejected")
        self.assertEqual(mock.fetch.call_count, 2)


class CrossSourceTests(unittest.TestCase):
    def tag(self, row, source):
        return row | {"source_key": source.key, "source_url": source.url, "license": source.license, "available_at": A}

    def test_independent_scores_match_and_bot_contract_has_time(self):
        a, b = feed("of-de1"), feed("ol-de1")
        rows, conflicts = reconcile([self.tag(fixture(a), a), self.tag(fixture(b), b)])
        self.assertFalse(conflicts)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["validation"], "score_agreement")
        out = bot_rows(rows)[0]
        self.assertEqual((out["hg"], out["ag"], out["hthg"], out["htag"]), (2, 1, 1, 0))
        self.assertEqual(out["available_at"], A)

    def test_wrong_score_and_date_are_quarantined_in_reconciliation(self):
        a, b = feed("of-de1"), feed("ol-de1")
        for variant, kind in [(fixture(b, ft=(3, 1)), "field_conflict"), (fixture(b, date="2026-08-22"), "date_conflict")]:
            rows, conflict = reconcile([self.tag(fixture(a), a), self.tag(variant, b)])
            self.assertFalse(rows)
            self.assertEqual(conflict[0]["type"], kind)


if __name__ == "__main__":
    unittest.main()
