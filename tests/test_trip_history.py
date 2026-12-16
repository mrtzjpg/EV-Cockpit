"""Run with python -m unittest discover -s tests (no HA instance required)."""
from datetime import datetime, timezone
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ev_cockpit"))
from trip_history import odometer_lead_seconds, recover_route, separate_odometer_ranges

ARRIVAL = 1_800_000_000


def point(seconds, x, accuracy=5):
    return SimpleNamespace(
        last_updated=datetime.fromtimestamp(ARRIVAL + seconds, timezone.utc),
        attributes={"latitude": 0, "longitude": x / 100_000, "gps_accuracy": accuracy},
    )


def distance(y0, x0, y1, x1):
    return abs(x1 - x0) * 100_000


class TripHistoryTests(unittest.TestCase):
    def setUp(self):
        self.car = [point(-3600, 0), point(-1, 10_000)]
        self.phone = [point(27 * (i - 36), 10_000 * i / 36) for i in range(37)]

    def recover(self):
        return recover_route(self.car, self.phone, [0, .1], ARRIVAL, 10, distance)

    def test_one_odometer_update(self):
        self.assertAlmostEqual(odometer_lead_seconds(3), 207)
        self.assertEqual(odometer_lead_seconds(.5), 120)
        self.assertEqual(odometer_lead_seconds(50), 1500)

    def test_consecutive_ranges(self):
        first = dict(startKm=100, endKm=102)
        second = dict(startKm=102, endKm=105)
        self.assertTrue(separate_odometer_ranges(first, second))
        self.assertTrue(separate_odometer_ranges(second, first))
        self.assertFalse(separate_odometer_ranges(first, first))
        self.assertFalse(separate_odometer_ranges(first, dict(startKm=101, endKm=103)))
        self.assertFalse(separate_odometer_ranges(first, dict(endKm=103)))

    def test_recovers_bound_trace(self):
        endpoints, samples = self.recover()
        self.assertEqual(endpoints, [[0, 0], [0, .1]])
        self.assertEqual(len(samples), 37)
        self.assertEqual(samples[0]["ts"], ARRIVAL - 972)

    def test_missing_or_stale_arrival(self):
        for car in ([], [point(-1, 10_000)], [point(-3600, 0), point(-300, 10_000)]):
            self.car = car
            self.assertEqual(self.recover(), ([], []))

    def test_rejects_unrelated_inaccurate_or_incomplete_phone_data(self):
        for phone in ([], self.phone[5:], self.phone[:-5], [point(-i, 0, 500) for i in range(10)],
                      self.phone[:10] + self.phone[24:], self.phone[:10] + [point(-710, 8000)] + self.phone[11:]):
            self.phone = phone
            self.assertEqual(self.recover(), ([[0, 0], [0, .1]], []))
