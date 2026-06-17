"""Tests for the ticket tracker. Run with: python -m pytest, or python tests/test_tracker.py"""

import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wctracker import matches as matches_mod
from wctracker.providers import MockProvider, cheapest, make_listing
from wctracker.storage import Storage
from wctracker.tracker import Tracker


class ScheduleTests(unittest.TestCase):
    def test_six_matches(self):
        self.assertEqual(len(matches_mod.all_matches()), 6)

    def test_lookup_case_insensitive(self):
        self.assertIsNotNone(matches_mod.get_match("sea2"))
        self.assertEqual(matches_mod.get_match("SEA2")["away"], "Australia")

    def test_unknown_match(self):
        self.assertIsNone(matches_mod.get_match("NOPE"))


class CheapestTests(unittest.TestCase):
    def setUp(self):
        self.listings = [
            make_listing(300, "Lower Side", 2, "x"),
            make_listing(120, "Upper Corner", 1, "x"),
            make_listing(150, "Upper Corner", 4, "x"),
        ]

    def test_overall_cheapest(self):
        self.assertEqual(cheapest(self.listings)["price"], 120)

    def test_section_filter(self):
        best = cheapest(self.listings, section="Lower Side")
        self.assertEqual(best["price"], 300)

    def test_min_qty_filter(self):
        # cheapest with >=4 seats together is the 150 listing
        self.assertEqual(cheapest(self.listings, min_qty=4)["price"], 150)

    def test_no_match_returns_none(self):
        self.assertIsNone(cheapest(self.listings, min_qty=10))


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Storage(os.path.join(self.tmp, "state.json"))

    def test_watch_roundtrip_persists(self):
        self.store.add_watch("SEA2", target=250, section="any", min_qty=2)
        reloaded = Storage(os.path.join(self.tmp, "state.json"))
        self.assertIn("SEA2", reloaded.watches())
        self.assertEqual(reloaded.get_watch("SEA2")["target"], 250.0)

    def test_remove_watch(self):
        self.store.add_watch("SEA1", target=100)
        self.assertTrue(self.store.remove_watch("SEA1"))
        self.assertFalse(self.store.remove_watch("SEA1"))

    def test_history_records(self):
        self.store.record_price("SEA1", make_listing(199, "Upper Corner", 1, "x"))
        self.assertEqual(len(self.store.history("SEA1")), 1)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Storage(os.path.join(self.tmp, "state.json"))
        self.provider = MockProvider(
            state_path=os.path.join(self.tmp, "mock.json"),
            today=date(2026, 6, 1),
        )
        self.tracker = Tracker(self.store, self.provider)

    def test_check_records_history_and_result(self):
        self.store.add_watch("SEA3", target=100000)  # impossibly high -> always hits
        r = self.tracker.check_match("SEA3")
        self.assertTrue(r.hit)
        self.assertIsNotNone(r.price)
        self.assertEqual(len(self.store.history("SEA3")), 1)

    def test_target_not_hit_when_too_low(self):
        self.store.add_watch("SEA2", target=1.0)  # impossibly low -> never hits
        r = self.tracker.check_match("SEA2")
        self.assertFalse(r.hit)

    def test_check_all_covers_every_watch(self):
        self.store.add_watch("SEA1", target=500)
        self.store.add_watch("SEA2", target=500)
        results = self.tracker.check_all()
        self.assertEqual(len(results), 2)

    def test_delta_tracks_previous(self):
        self.store.add_watch("SEA1", target=10)
        first = self.tracker.check_match("SEA1")
        self.assertIsNone(first.delta)  # no prior point
        second = self.tracker.check_match("SEA1")
        self.assertIsNotNone(second.delta)

    def test_host_match_pricier_than_group(self):
        usa = cheapest(self.provider.get_listings(matches_mod.get_match("SEA2")))
        grp = cheapest(self.provider.get_listings(matches_mod.get_match("SEA3")))
        self.assertGreater(usa["price"], grp["price"])

    def test_stats(self):
        hist = [{"price": 100}, {"price": 200}, {"price": 150}]
        s = Tracker.stats(hist)
        self.assertEqual(s["min"], 100)
        self.assertEqual(s["max"], 200)
        self.assertEqual(s["latest"], 150)
        self.assertEqual(s["avg"], 150.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
