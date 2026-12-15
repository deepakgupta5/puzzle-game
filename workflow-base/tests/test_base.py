import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from intake.ledger import ingest, snapshot
from intake.receiver import lookup, send

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "history.jsonl"
EARLY = "2026-12-14T09:00:00Z"
LATE = "2026-12-14T12:00:00Z"


class BaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "state.sqlite"
        self.rows = FIXTURE.read_text().splitlines()

    def test_batch_and_replay_counts(self):
        self.assertEqual(ingest(self.db, self.rows), {"inserted": 20, "repeated": 1})
        self.assertEqual(ingest(self.db, self.rows), {"inserted": 0, "repeated": 21})

    def test_conflicting_revision_rolls_back_batch(self):
        row = json.loads(self.rows[0])
        ingest(self.db, self.rows[:1])
        with self.assertRaisesRegex(ValueError, "line 2: conflicting"):
            ingest(self.db, [self.rows[1], json.dumps(dict(row, data={}))])
        self.assertEqual(len(snapshot(self.db, "contractor", LATE)), 1)

    def test_bad_timestamp_rolls_back_batch(self):
        row = json.loads(self.rows[0])
        with self.assertRaisesRegex(ValueError, "line 2"):
            ingest(self.db, [self.rows[0], json.dumps(dict(row, observed="yesterday"))])
        self.assertEqual(snapshot(self.db, "contractor", LATE), [])

    def test_reversed_input_produces_identical_history(self):
        other = self.db.with_name("other.sqlite")
        ingest(self.db, self.rows)
        ingest(other, reversed(self.rows))
        for at in (EARLY, LATE):
            self.assertEqual(snapshot(self.db, "contractor", at), snapshot(other, "contractor", at))

    def test_page_and_price_revision(self):
        ingest(self.db, self.rows)
        def bid(at):
            return {row["source"]: row["data"] for row in snapshot(self.db, "contractor", at)
                    if row["case"] == "BID-17"}
        self.assertNotIn("11", bid(EARLY)["RFP"]["pages"])
        self.assertIn("11", bid(LATE)["RFP"]["pages"])
        self.assertEqual(bid(EARLY)["vendor-price"]["amount_cents"], 145000)
        self.assertEqual(bid(LATE)["vendor-price"]["amount_cents"], 193000)
        self.assertEqual(bid(LATE)["field-note"]["status"], "panel dimensions pending")

    def test_overlapping_case_ids(self):
        ingest(self.db, self.rows)
        clinic = snapshot(self.db, "clinic", LATE)
        self.assertEqual({row["kind"] for row in clinic}, {"recall"})
        self.assertEqual({row["case"] for row in clinic}, {"BID-17", "R-02", "R-03"})

    def test_lost_ack_does_not_undo_remote_commit(self):
        with self.assertRaises(TimeoutError):
            send(self.db, "keyed", "t", "a", "draft 1", lose_ack=True)
        self.assertEqual(lookup(self.db, "keyed", "t", "a"), [1])
        self.assertEqual(send(self.db, "keyed", "t", "a", "draft 1"), 1)
        with self.assertRaises(ValueError):
            send(self.db, "keyed", "t", "a", "draft 2")

    def test_concurrent_sends_keep_one_keyed_receipt_per_tenant(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda _: send(self.db, "keyed", "t", "a", "body"), range(12)))
        self.assertEqual(set(receipts), {1})
        self.assertEqual(send(self.db, "keyed", "other", "a", "body"), 2)

    def test_lookup_only_allows_duplicates(self):
        for _ in range(2):
            send(self.db, "lookup", "t", "a", "draft")
        self.assertEqual(lookup(self.db, "lookup", "t", "a"), [1, 2])

    def test_opaque_delivery_is_visible_only_to_test_observer(self):
        with self.assertRaises(TimeoutError):
            send(self.db, "opaque", "t", "a", "draft", lose_ack=True)
        with self.assertRaises(LookupError):
            lookup(self.db, "opaque", "t", "a")
        with self.assertRaises(ValueError):
            lookup(self.db, "keyed", "t", "a")
        with closing(sqlite3.connect(self.db)) as observer:
            self.assertEqual(observer.execute("SELECT count(*) FROM delivery").fetchone(), (1,))
