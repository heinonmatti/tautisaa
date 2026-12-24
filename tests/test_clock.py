"""Finnish time without a time zone database."""

import datetime as dt
import unittest

import helpers  # noqa: F401  (puts pipeline/ on the path)

import clock


def utc(*parts):
    return dt.datetime(*parts, tzinfo=dt.timezone.utc)


class FinnishTime(unittest.TestCase):
    def test_winter_and_summer(self):
        self.assertEqual(clock.finnish(utc(2026, 12, 24, 0, 40)).isoformat(), "2026-12-24T02:40:00+02:00")
        self.assertEqual(clock.finnish(utc(2026, 7, 1, 4, 40)).isoformat(), "2026-07-01T07:40:00+03:00")

    def test_the_clocks_change_at_one_in_greenwich_on_the_last_sunday(self):
        self.assertEqual(clock.finnish(utc(2026, 3, 29, 0, 59)).isoformat(), "2026-03-29T02:59:00+02:00")
        self.assertEqual(clock.finnish(utc(2026, 3, 29, 1, 0)).isoformat(), "2026-03-29T04:00:00+03:00")
        self.assertEqual(clock.finnish(utc(2026, 10, 25, 0, 59)).isoformat(), "2026-10-25T03:59:00+03:00")
        self.assertEqual(clock.finnish(utc(2026, 10, 25, 1, 0)).isoformat(), "2026-10-25T03:00:00+02:00")

    def test_other_zones_are_turned_into_finnish_time(self):
        west = dt.timezone(dt.timedelta(hours=-5))
        self.assertEqual(clock.finnish(dt.datetime(2026, 12, 23, 20, 0, tzinfo=west)).date(), dt.date(2026, 12, 24))


if __name__ == "__main__":
    unittest.main()
