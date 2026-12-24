"""Which public health centres count in the visits."""

import unittest

from helpers import PLACES

import centres
import rules

LAST = (2026, 51)
COAST = "Pohjanmaan hyvinvointialue/terveydenhuolto (1)"
SOUTH = "Etelä-Pohjanmaan hyvinvointialue/Kurikka (%d)"
CITY = "Helsingin sosiaali-, terveys- ja pelastustoimi/terveydenhuolto (9)"


def yearly(before, now, last=LAST):
    """`now` visits a week in the latest 52 weeks and `before` in the 104 weeks before them."""
    return {rules.add_weeks(last, -i): now if i < 52 else before for i in range(156)}


class LeftOut(unittest.TestCase):
    def left_out(self, before, now, others=(100, 100)):
        visits = {SOUTH % i: yearly(*others) for i in range(5)}
        visits[COAST] = yearly(before, now)
        return centres.left_out(visits, LAST)

    def test_steady_centres_all_count(self):
        self.assertEqual(self.left_out(100, 100), {})

    def test_over_167_per_cent_of_the_median_ratio_is_a_change(self):
        self.assertEqual(self.left_out(100, 167), {})
        self.assertEqual(self.left_out(100, 168), {COAST: (800, 1344)})

    def test_under_60_per_cent_of_the_median_ratio_is_a_change(self):
        self.assertEqual(self.left_out(100, 60), {})
        self.assertEqual(self.left_out(100, 59), {COAST: (800, 472)})

    def test_exactly_on_a_limit_is_no_change_whatever_the_median(self):
        for before, now in ((100, 70), (30, 41), (70, 90)):
            with self.subTest(before=before, now=now):
                self.assertEqual(self.left_out(100 * before, 60 * now, others=(before, now)), {})
                self.assertEqual(self.left_out(100 * before, 167 * now, others=(before, now)), {})
                self.assertIn(COAST, self.left_out(100 * before, 60 * now - 1, others=(before, now)))
                self.assertIn(COAST, self.left_out(100 * before, 167 * now + 1, others=(before, now)))

    def test_a_quiet_year_for_everyone_is_not_a_change(self):
        self.assertEqual(self.left_out(100, 40, others=(100, 40)), {})
        self.assertEqual(self.left_out(100, 66, others=(100, 40)), {})
        self.assertIn(COAST, self.left_out(100, 67, others=(100, 40)))

    def test_when_every_centre_has_stopped_there_is_nothing_to_compare_with(self):
        self.assertEqual(self.left_out(100, 0, others=(100, 0)), {})

    def test_a_small_centre_is_not_judged(self):
        self.assertEqual(self.left_out(5, 19), {})
        self.assertIn(COAST, self.left_out(5, 20))
        self.assertIn(COAST, self.left_out(20, 5))

    def test_no_visits_a_year_earlier_counts_as_a_change(self):
        self.assertEqual(self.left_out(0, 30), {COAST: (0, 240)})
        self.assertEqual(self.left_out(0, 19), {})

    def test_it_counts_even_when_most_centres_are_new(self):
        visits = {SOUTH % i: yearly(0, 100) for i in range(5)}
        self.assertEqual(len(centres.left_out(visits, LAST)), 5)

    def test_only_the_latest_eight_usable_weeks_are_compared(self):
        last = (2027, 2)
        visits = {SOUTH % i: yearly(100, 100, last) for i in range(5)}
        # Weeks 45-51 and 2 of both winters are the same; everything else is not.
        compared = {(y, w) for y in (2025, 2026) for w in range(45, 52)} | {(2026, 2), (2027, 2)}
        visits[COAST] = {week: 100 if week in compared else 5000 for week in yearly(0, 0, last)}
        self.assertEqual(centres.left_out(visits, last), {})
        visits[COAST][(2026, 45)] = 3000
        self.assertIn(COAST, centres.left_out(visits, last))


class LastClearVerdict(unittest.TestCase):
    """A centre near a limit must not go in and out from one night to the next."""

    def visits(self, coast):
        """The coast beside five steady centres; `coast` gives its latest weeks, and before them it had 100 visits."""
        weeks = rules.weeks_back(LAST, len(coast), rules.HOLIDAYS)
        return {**{SOUTH % i: yearly(100, 100) for i in range(5)}, COAST: {**yearly(100, 100), **dict(zip(weeks, coast))}}

    def test_near_a_limit_the_newest_week_decides_only_when_it_is_no_longer_the_newest(self):
        for count in (58, 170):
            with self.subTest(count=count):
                visits = self.visits([count] * 9)
                self.assertEqual(centres.left_out(visits, rules.add_weeks(LAST, -1)), {})
                self.assertEqual(centres.left_out(visits, LAST), {COAST: (800, 8 * count)})

    def test_far_beyond_a_limit_the_newest_week_is_enough(self):
        for count, out in ((56, True), (57, False), (175, False), (176, True)):
            with self.subTest(count=count):
                self.assertEqual(COAST in centres.left_out(self.visits([count] * 8), LAST), out)

    def test_a_centre_comes_back_when_it_is_clearly_steady_again(self):
        for changed, count, out in ((200, 157, True), (200, 156, False), (50, 63, True), (50, 64, False)):
            with self.subTest(changed=changed, count=count):
                visits = self.visits([changed] * 8 + [count] * 9)
                self.assertEqual(centres.left_out(visits, LAST), {COAST: (800, 8 * count)} if out else {})

    def test_the_newest_week_alone_does_not_bring_it_back(self):
        self.assertIn(COAST, centres.left_out(self.visits([200] * 8 + [156] * 8), LAST))

    def test_a_verdict_stands_for_52_usable_weeks(self):
        # The coast grows by 60 per cent a year, which is no clear verdict. One busier week makes it a change for as
        # long as that is among the latest eight; a year later the same week was as much busier.
        for ago, out in ((59, True), (60, False)):
            with self.subTest(ago=ago):
                year, week = rules.weeks_back(LAST, ago + 1, rules.HOLIDAYS)[0]
                coast = {rules.add_weeks(LAST, -i): (256, 160, 100)[i // 52] for i in range(156)}
                visits = {**self.visits([]), COAST: {**coast, (year, week): 240, (year + 1, week): 384}}
                self.assertEqual(COAST in centres.left_out(visits, LAST), out)

    def test_a_closed_centre_counts_in_the_past_again_when_the_year_earlier_weeks_are_empty_too(self):
        # The latest settled week is week 50, and the first of its eight weeks is week 43.
        for last_open, out in (((2025, 43), True), ((2025, 42), False)):
            with self.subTest(last_open=last_open):
                coast = {week: 100 for week in yearly(0, 0) if week <= last_open}
                self.assertEqual(centres.left_out({**self.visits([]), COAST: coast}, LAST), {COAST: (0, 0)} if out else {})

    def test_a_week_with_too_few_visits_gives_no_verdict(self):
        # Busy from spring to autumn, and then few visits: once as few as ever, once at a centre that is new.
        for earlier, pair in ((10, (80, 80)), (0, (0, 80))):
            with self.subTest(earlier=earlier):
                coast = {rules.add_weeks(LAST, -i): 10 if i < 12 else 30 if i < 40 else earlier for i in range(156)}
                self.assertEqual(centres.left_out({**self.visits([]), COAST: coast}, LAST), {COAST: pair})


class ByArea(unittest.TestCase):
    VISITS = {
        SOUTH % 1: {(2026, 50): 10, (2026, 51): 20, (2026, 52): 7},
        SOUTH % 2: {(2026, 51): 30},
        COAST: {(2026, 51): 5},
        CITY: {(2026, 50): 900, (2026, 51): 1000},
    }

    def test_an_area_is_the_sum_of_its_centres_and_the_country_of_all(self):
        self.assertEqual(centres.by_area(self.VISITS, PLACES), {
            "fi": {(2026, 50): 910, (2026, 51): 1055},
            "etelapohjanmaa": {(2026, 50): 10, (2026, 51): 50},
            "pohjanmaa": {(2026, 50): 0, (2026, 51): 5},
            "helsinki": {(2026, 50): 900, (2026, 51): 1000},
        })

    def test_a_centre_left_out_is_missing_from_its_area_and_from_the_country(self):
        found = centres.by_area(self.VISITS, PLACES, without={SOUTH % 1})
        self.assertEqual(found["etelapohjanmaa"], {(2026, 50): 0, (2026, 51): 30})
        self.assertEqual(found["fi"], {(2026, 50): 900, (2026, 51): 1035})

    def test_an_area_whose_centres_are_all_left_out_is_not_there(self):
        self.assertNotIn("pohjanmaa", centres.by_area(self.VISITS, PLACES, without={COAST}))

    def test_the_holiday_weeks_are_not_there(self):
        weeks = {(y, w): 1 for y in (2025, 2026) for w in range(1, rules.week_of(rules.last_day((y, 52)))[1] + 1)}
        weeks[(2026, 53)] = 1
        found = {w for _, w in centres.by_area({CITY: weeks}, PLACES)["fi"]}
        self.assertEqual(found, set(range(2, 52)))


class ShareLeftOut(unittest.TestCase):
    def test_the_share_of_the_past_52_weeks(self):
        visits = {SOUTH % 1: yearly(900, 60), SOUTH % 2: yearly(5, 40), CITY: yearly(100, 100)}
        self.assertEqual(centres.share_left_out(visits, PLACES, {SOUTH % 1}, LAST), {"etelapohjanmaa": 0.6})

    def test_half_is_not_most(self):
        visits = {SOUTH % 1: yearly(0, 40), SOUTH % 2: yearly(40, 40)}
        share = centres.share_left_out(visits, PLACES, {SOUTH % 1}, LAST)["etelapohjanmaa"]
        self.assertFalse(share > centres.MOST)
        visits[SOUTH % 1][LAST] += 1
        share = centres.share_left_out(visits, PLACES, {SOUTH % 1}, LAST)["etelapohjanmaa"]
        self.assertTrue(share > centres.MOST)

    def test_a_centre_that_ended_over_a_year_ago_costs_nothing(self):
        visits = {SOUTH % 1: yearly(100, 0), SOUTH % 2: yearly(40, 40)}
        self.assertEqual(centres.share_left_out(visits, PLACES, {SOUTH % 1}, LAST), {})


if __name__ == "__main__":
    unittest.main()
