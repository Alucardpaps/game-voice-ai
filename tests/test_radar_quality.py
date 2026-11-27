"""Deterministic radar regressions; no screen capture or network required."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from types import SimpleNamespace

from cs2_context import RadarTracker
from auto_tracker import AutoGameTracker
import cs2_gameplay


def dot(zone="B Site", x=100):
    return {"px": (x, 100), "loc_en": zone, "dir": "right", "dist_label": "near"}


class RadarQualityTests(unittest.TestCase):
    def confirmed_tracker(self):
        tracker = RadarTracker()
        for now in (10.0, 10.2, 10.4):
            tracks = tracker.update([dot()], now)
        self.assertEqual(len(tracks), 1)
        return tracker

    def test_single_flash_is_not_info(self):
        tracker = RadarTracker()
        self.assertEqual(tracker.update([dot()], 10), [])
        self.assertEqual(tracker.update([], 10.5), [])

    def test_expired_track_requires_confirmation_again(self):
        tracker = self.confirmed_tracker()
        old_id = tracker.tracks[0]["id"]
        self.assertEqual(tracker.update([dot()], 15.0), [])
        self.assertNotEqual(tracker.tracks[0]["id"], old_id)
        self.assertEqual(tracker.tracks[0]["hits"], 1)

    def test_unknown_location_replaces_stale_named_zone(self):
        tracker = self.confirmed_tracker()
        for now in (10.6, 10.8, 11.0, 11.2, 11.4, 11.6, 11.8):
            tracks = tracker.update([dot(zone="")], now)
        self.assertEqual(tracks[0]["zone"], "")

    def test_boundary_flicker_does_not_change_zone(self):
        tracker = self.confirmed_tracker()
        tracks = tracker.update([dot(zone="Mid")], 10.6)
        self.assertEqual(tracks[0]["zone"], "B Site")

    def test_reset_removes_count_history(self):
        tracker = self.confirmed_tracker()
        tracker.reset()
        self.assertEqual(tracker.tracks, [])
        self.assertEqual(tracker._raw_hist, [])

    def test_invalid_capture_clears_public_enemy_information(self):
        events = []
        tracker = AutoGameTracker(SimpleNamespace(_broadcast=events.append))
        tracker.radar_enemies = [dot()]
        tracker.last_radar_enemy_loc = "B Site"
        tracker.last_radar_enemy_time = 123.0
        tracker.is_enemy_on_radar = True
        tracker._clear_radar_observations()
        self.assertEqual(tracker.radar_enemies, [])
        self.assertEqual(tracker.last_radar_enemy_loc, "")
        self.assertEqual(tracker.last_radar_enemy_time, 0)
        self.assertFalse(tracker.is_enemy_on_radar)
        self.assertEqual(events, [{"type": "radar_enemy_spotted", "loc": "", "visible": False}])
        tracker._clear_radar_observations()
        self.assertEqual(len(events), 1)

    def test_enemy_buy_is_explicitly_uncertain(self):
        for lang, marker in (("tr", "bilinmiyor"), ("en", "unknown"), ("ru", "неизвестно")):
            line, _ = cs2_gameplay.round_start_call(lang, 4500, "CT", {"idx": 5}, 0, 3, True)
            self.assertIn(marker, line)


if __name__ == "__main__":
    unittest.main()
