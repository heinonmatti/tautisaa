"""The rules of DESIGN.md: levels, usable week, direction, correction, season."""

import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))

import rules


class Weeks(unittest.TestCase):
    def test_a_year_with_53_weeks(self):
        self.assertEqual(rules.add_weeks((2026, 52), 1), (2026, 53))
        self.assertEqual(rules.add_weeks((2026, 53), 1), (2027, 1))
        self.assertEqual(rules.add_weeks((2027, 1), -2), (2026, 52))

    def test_the_last_day_is_a_sunday(self):
        self.assertEqual(rules.last_day((2026, 51)), dt.date(2026, 12, 20))
        self.assertEqual(rules.last_day((2026, 53)), dt.date(2027, 1, 3))

    def test_week_of_a_date_at_the_turn_of_the_year(self):
        self.assertEqual(rules.week_of(dt.date(2024, 12, 30)), (2025, 1))
        self.assertEqual(rules.week_of(dt.date(2027, 1, 1)), (2026, 53))

    def test_the_text_form(self):
        self.assertEqual(rules.week_id((2026, 5)), "2026-W05")
        self.assertEqual(rules.week_from_id("2026-W05"), (2026, 5))

    def test_a_season_starts_in_week_27(self):
        self.assertEqual(rules.season_of((2026, 27)), 2026)
        self.assertEqual(rules.season_of((2026, 26)), 2025)
        self.assertEqual(rules.season_of((2026, 53)), 2026)
        self.assertEqual(rules.season_of((2027, 1)), 2026)
        for week in ((2026, 26), (2026, 27), (2026, 53), (2027, 1)):
            self.assertEqual(rules.week_in(rules.season_of(week), week[1]), week)

    def test_steps_that_pass_over_the_holiday_weeks(self):
        self.assertEqual(rules.weeks_back((2027, 2), 3, rules.HOLIDAYS), [(2026, 50), (2026, 51), (2027, 2)])
        self.assertEqual(rules.weeks_back((2026, 2), 2, rules.HOLIDAYS), [(2025, 51), (2026, 2)])
        self.assertEqual(rules.weeks_back((2027, 2), 3), [(2026, 53), (2027, 1), (2027, 2)])

    def test_the_weeks_from_one_to_another(self):
        self.assertEqual(rules.weeks_between((2026, 52), (2027, 2)), [(2026, 52), (2026, 53), (2027, 1), (2027, 2)])
        self.assertEqual(rules.weeks_between((2026, 51), (2027, 2), rules.HOLIDAYS), [(2026, 51), (2027, 2)])
        self.assertEqual(rules.weeks_between((2026, 51), (2026, 51)), [(2026, 51)])


class Levels(unittest.TestCase):
    def test_exact_edges(self):
        expected = {0: 0, 49: 0, 50: 1, 74: 1, 75: 2, 89: 2, 90: 3, 96: 3, 97: 4, 100: 4}
        for lower, level in expected.items():
            with self.subTest(share=lower):
                self.assertEqual(rules.level(lower, 100), level)

    def test_just_under_an_edge_stays_under_it(self):
        for lower, level in {4999: 0, 7499: 1, 8999: 2, 9699: 3}.items():
            with self.subTest(share=lower / 100):
                self.assertEqual(rules.level(lower, 10000), level)

    def test_flu_has_edges_of_its_own(self):
        expected = {49: 0, 50: 1, 64: 1, 65: 2, 79: 2, 80: 3, 96: 3, 97: 4}
        for lower, level in expected.items():
            with self.subTest(share=lower):
                self.assertEqual(rules.level(lower, 100, rules.edges_of("flu")), level)

    def test_every_other_disease_has_the_common_edges(self):
        for name in ("covid", "rsv", "colds", "norovirus", "lyme", "tbe", "puumala", "pertussis"):
            self.assertEqual(rules.edges_of(name), (50, 75, 90, 97), name)

    def test_the_percentage_is_cut_and_not_rounded(self):
        # 96,9 % is level 3; showing it as 97 would contradict the icon.
        self.assertEqual(rules.percent(969, 1000), 96)
        self.assertEqual(rules.percent(97, 100), 97)

    def test_only_lower_weeks_count(self):
        standing = rules.compare(5, [1, 2, 5, 5, 9])
        self.assertEqual(standing.pct, 40)
        self.assertEqual(standing.level, 0)

    def test_record_for_an_area_beats_every_reference_week(self):
        self.assertTrue(rules.compare(10, [1, 2, 9.9]).record)
        self.assertFalse(rules.compare(10, [1, 2, 10]).record)

    def test_record_for_the_country_leaves_its_own_week_aside(self):
        self.assertTrue(rules.compare(10, [1, 2, 10], own=True).record)
        self.assertFalse(rules.compare(10, [1, 10, 10], own=True).record)
        self.assertFalse(rules.compare(10, [1, 2, 10, 11], own=True).record)


class Holding(unittest.TestCase):
    """A level goes up at its edge, but down only from two points under it."""

    def test_it_goes_down_only_from_two_points_under_the_edge(self):
        for before, share, expected in ((4, 96, 4), (4, 95.01, 4), (4, 95, 3),
                                        (3, 89, 3), (3, 88.01, 3), (3, 88, 2),
                                        (2, 74, 2), (2, 73, 1), (1, 49, 1), (1, 48, 0)):
            with self.subTest(before=before, share=share):
                self.assertEqual(rules.level(round(100 * share), 10000, before=before), expected)

    def test_it_goes_up_at_the_edge(self):
        for before, share, expected in ((2, 89.99, 2), (2, 90, 3), (0, 49.99, 0), (0, 50, 1), (1, 97, 4)):
            with self.subTest(before=before, share=share):
                self.assertEqual(rules.level(round(100 * share), 10000, before=before), expected)

    def test_a_deep_fall_stops_at_the_first_edge_that_holds(self):
        for share, expected in ((89, 3), (88, 2), (74, 2), (73, 1), (49, 1), (48, 0)):
            with self.subTest(share=share):
                self.assertEqual(rules.level(share, 100, before=4), expected)

    def test_without_a_level_before_only_the_edges_count(self):
        self.assertEqual([rules.level(share, 100) for share in (49, 74, 89, 96)], [0, 1, 2, 3])

    def test_the_edges_of_flu_hold_as_well(self):
        flu = rules.edges_of("flu")
        self.assertEqual([rules.level(share, 100, flu, before=3) for share in (80, 79, 78, 64, 63)], [3, 3, 2, 2, 1])

    def test_a_short_reference_does_not_hold_a_storm(self):
        reference = list(range(100))
        self.assertEqual(rules.compare(97.5, reference, before=4).level, 4)
        self.assertEqual(rules.compare(97.5, reference, short=True, before=4).level, 3)


class ShortReference(unittest.TestCase):
    def test_level_four_is_only_for_a_record(self):
        reference = list(range(100))
        self.assertEqual(rules.compare(98.5, reference).level, 4)
        self.assertEqual(rules.compare(98.5, reference, short=True).level, 3)
        self.assertEqual(rules.compare(98.5, reference, short=True).pct, 99)
        self.assertEqual(rules.compare(99.5, reference, short=True).level, 4)
        self.assertEqual(rules.compare(99, reference, own=True, short=True).level, 4)

    def test_lower_levels_are_as_ever(self):
        reference = list(range(100))
        for x in (10, 50, 75, 90, 96):
            with self.subTest(x=x):
                self.assertEqual(rules.compare(x, reference, short=True), rules.compare(x, reference))

    def days(self, first, last, every=7):
        return [first + dt.timedelta(days=i) for i in range(0, (last - first).days + 1, every)]

    def test_the_covid_samples_hold_one_full_winter(self):
        self.assertEqual(rules.full_winters(self.days(dt.date(2024, 12, 30), dt.date(2026, 12, 14))), 1)

    def test_the_colds_since_2023_hold_three(self):
        self.assertEqual(rules.full_winters(self.days(dt.date(2023, 1, 8), dt.date(2026, 12, 20))), 3)

    def test_a_winter_is_full_from_october_to_april(self):
        self.assertEqual(rules.full_winters(self.days(dt.date(2025, 10, 31), dt.date(2026, 4, 1), every=1)), 1)
        self.assertEqual(rules.full_winters(self.days(dt.date(2025, 11, 1), dt.date(2026, 4, 30), every=1)), 0)
        self.assertEqual(rules.full_winters(self.days(dt.date(2025, 10, 1), dt.date(2026, 3, 31), every=1)), 0)

    def test_a_winter_with_a_month_missing_is_not_full(self):
        days = [day for day in self.days(dt.date(2025, 9, 1), dt.date(2026, 6, 1)) if day.month != 2]
        self.assertEqual(rules.full_winters(days), 0)


class Starts(unittest.TestCase):
    """The figures above which the levels begin; the chart draws them as bands."""

    REFERENCE = sorted([1, 2, 2, 5, 5, 5, 8] * 12 + list(range(10, 60)))      # 134 figures, many of them alike

    def assert_agree(self, figures, own=False, **more):
        """Every figure must be above as many starts as its level says."""
        for x in figures:
            starts = rules.starts(self.REFERENCE, x if own else None, **more)
            with self.subTest(x=x, own=own, **more):
                self.assertEqual(sum(x > start for start in starts), rules.compare(x, self.REFERENCE, own, **more).level)

    def test_they_agree_with_the_level_of_any_figure(self):
        halves = [n / 2 for n in range(130)]
        self.assert_agree(halves)
        self.assert_agree(halves, edges=rules.edges_of("flu"))
        self.assert_agree(halves, short=True)

    def test_a_week_of_the_country_is_compared_with_the_others(self):
        self.assert_agree(self.REFERENCE, own=True)
        self.assert_agree(self.REFERENCE, own=True, edges=rules.edges_of("flu"))
        self.assert_agree(self.REFERENCE, own=True, short=True)

    def test_after_a_short_time_level_four_begins_at_the_highest_week(self):
        reference = list(range(100))
        self.assertEqual(rules.starts(reference), [49, 74, 89, 96])
        self.assertEqual(rules.starts(reference, short=True), [49, 74, 89, 99])
        # A record of the country is above the highest of its other weeks.
        self.assertEqual(rules.starts(reference, 99, short=True), [49, 74, 89, 98])

    def test_a_week_with_nothing_to_compare_with_has_none(self):
        self.assertIsNone(rules.starts([5], 5))


class TooOld(unittest.TestCase):
    def test_after_28_days(self):
        # Week 45 of 2026 ended on 8 November.
        self.assertFalse(rules.too_old((2026, 45), dt.date(2026, 12, 6), "lab"))
        self.assertTrue(rules.too_old((2026, 45), dt.date(2026, 12, 7), "lab"))
        self.assertTrue(rules.too_old((2026, 45), dt.date(2026, 12, 7), "visits"))

    def test_wastewater_after_35_days(self):
        self.assertFalse(rules.too_old((2026, 45), dt.date(2026, 12, 13), "wastewater"))
        self.assertTrue(rules.too_old((2026, 45), dt.date(2026, 12, 14), "wastewater"))

    def test_for_visits_week_51_stands_until_week_2_is_in(self):
        # Week 51 ended on 20 December; week 2 counts from 20 January.
        self.assertTrue(rules.too_old((2026, 51), dt.date(2027, 1, 20), "lab"))
        self.assertFalse(rules.too_old((2026, 51), dt.date(2027, 1, 20), "visits"))
        # The three holiday weeks add 21 days to the 28.
        self.assertFalse(rules.too_old((2026, 51), dt.date(2027, 2, 7), "visits"))
        self.assertTrue(rules.too_old((2026, 51), dt.date(2027, 2, 8), "visits"))


class UsableWeek(unittest.TestCase):
    def series(self, *values, last=(2026, 51)):
        first = rules.add_weeks(last, 1 - len(values))
        return {rules.add_weeks(first, i): v for i, v in enumerate(values)}

    def test_a_week_counts_from_three_days_after_it_ends(self):
        flu = self.series(555, 911, 1411)
        self.assertEqual(rules.usable_week(flu, dt.date(2026, 12, 22)), (2026, 50))
        self.assertEqual(rules.usable_week(flu, dt.date(2026, 12, 23)), (2026, 51))

    def test_the_newest_week_whose_figures_should_be_in(self):
        self.assertEqual(rules.newest_due(dt.date(2026, 12, 22)), (2026, 50))
        self.assertEqual(rules.newest_due(dt.date(2026, 12, 23)), (2026, 51))
        self.assertEqual(rules.newest_due(dt.date(2027, 1, 13)), (2027, 1))
        self.assertEqual(rules.newest_due(dt.date(2027, 1, 13), rules.HOLIDAYS), (2026, 51))

    def test_a_week_that_is_under_half_of_the_one_before_is_still_arriving(self):
        covid = self.series(90, 106, 149, 186, 6)
        self.assertEqual(rules.usable_week(covid, dt.date(2026, 12, 23)), (2026, 50))

    def test_exactly_half_is_enough(self):
        self.assertEqual(rules.usable_week(self.series(100, 100, 50), dt.date(2026, 12, 23)), (2026, 51))
        self.assertEqual(rules.usable_week(self.series(100, 100, 49), dt.date(2026, 12, 23)), (2026, 50))

    def test_at_most_two_steps_back(self):
        falling = self.series(1000, 400, 150, 60, 20)
        self.assertEqual(rules.usable_week(falling, dt.date(2026, 12, 23)), (2026, 49))

    def test_weeks_without_a_figure_are_passed_over(self):
        self.assertEqual(rules.usable_week(self.series(10, 12, None), dt.date(2026, 12, 23)), (2026, 50))

    def test_two_quiet_weeks_are_not_a_delay(self):
        self.assertEqual(rules.usable_week(self.series(2, 0, 0), dt.date(2026, 12, 23)), (2026, 51))

    def test_no_usable_week_at_all(self):
        self.assertIsNone(rules.usable_week({}, dt.date(2026, 12, 23)))
        self.assertIsNone(rules.usable_week(self.series(5), dt.date(2026, 12, 1)))


class SilentWeeks(unittest.TestCase):
    """A source that has stopped may go on writing zeros. They must not pass for good health."""

    series = UsableWeek.series

    def silent(self, *values, **more):
        """For every week in turn, whether it is silent."""
        found = rules.silent_weeks(self.series(*values), **more)
        return [week in found for week in sorted(self.series(*values))]

    def test_a_week_under_a_quarter_of_the_usual_week_is_silent(self):
        self.assertEqual(self.silent(*[100] * 8, 24), [False] * 8 + [True])
        self.assertEqual(self.silent(*[100] * 8, 25), [False] * 9)

    def test_the_usual_week_moves_with_the_season(self):
        # From 1000 to 14 in twenty weeks, a fifth less every week.
        falling = [int(1000 * 0.8 ** i) for i in range(20)]
        self.assertEqual(self.silent(*falling), [False] * 20)
        self.assertEqual(self.silent(*falling, weeks=26), [False] * 12 + [True] * 8)

    def test_a_single_odd_week_is_not_the_usual_one(self):
        self.assertEqual(self.silent(*[100] * 7, 900, 30), [False] * 9)

    def test_a_long_silence_does_not_become_the_usual(self):
        self.assertEqual(self.silent(*[100] * 8, *[0] * 30, 90), [False] * 8 + [True] * 30 + [False])

    def test_nothing_at_all_is_silence_even_when_no_better_week_is_known(self):
        # Two years later the good weeks are no longer in the answers.
        self.assertEqual(self.silent(*[0] * 60), [True] * 60)
        self.assertEqual(self.silent(0, 3, 90, 100), [True, False, False, False])

    def test_a_usual_week_that_is_too_small_says_nothing(self):
        self.assertEqual(self.silent(*[9] * 8, 0, least=10), [False] * 9)
        self.assertEqual(self.silent(*[10] * 8, 0, least=10), [False] * 8 + [True])

    def test_everything_reported_is_weighed_against_the_steady_part(self):
        steady = self.series(*[20] * 8, 0, 0)
        for latest, silent in ((4, True), (5, False)):
            with self.subTest(latest=latest):
                reported = self.series(*[50] * 8, latest, latest)
                self.assertEqual(rules.silent_weeks(steady, reported), {(2026, 50), (2026, 51)} if silent else set())


class RunningMeans(unittest.TestCase):
    def test_mean_of_a_week_and_the_one_before(self):
        series = {(2026, 52): 10, (2026, 53): 20, (2027, 1): 40}
        self.assertEqual(rules.running_means(series), {(2026, 53): 15, (2027, 1): 30})

    def test_a_missing_week_breaks_the_mean(self):
        series = {(2026, 1): 10, (2026, 2): None, (2026, 3): 20, (2026, 5): 30}
        self.assertEqual(rules.running_means(series), {})

    def test_left_out_weeks_are_in_no_mean(self):
        series = {(2020, w): w for w in range(9, 16)}
        means = rules.running_means(series, leave_out=rules.pandemic)
        self.assertEqual(sorted(means), [(2020, 10), (2020, 11)])

    def test_the_pandemic_weeks(self):
        self.assertFalse(rules.pandemic((2020, 11)))
        self.assertTrue(rules.pandemic((2020, 12)))
        self.assertTrue(rules.pandemic((2021, 30)))
        self.assertTrue(rules.pandemic((2022, 35)))
        self.assertFalse(rules.pandemic((2022, 36)))

    def test_four_weeks(self):
        series = {(2026, w): w for w in range(1, 6)}
        self.assertEqual(rules.running_means(series, size=4), {(2026, 4): 2.5, (2026, 5): 3.5})

    def test_a_mean_passes_over_the_holiday_weeks(self):
        series = {(2026, 50): 10, (2026, 51): 20, (2026, 52): 6, (2027, 2): 40}
        self.assertEqual(rules.running_means(series, skip=rules.HOLIDAYS), {(2026, 51): 15, (2027, 2): 30})
        self.assertEqual(rules.running_means(series), {(2026, 51): 15, (2026, 52): 13})


class Direction(unittest.TestCase):
    def test_edges_of_the_ratio(self):
        for now, expected in {2000: 2, 1999: 1, 1250: 1, 1249: 0, 1000: 0, 801: 0, 800: -1, 501: -1, 500: -2}.items():
            with self.subTest(now=now):
                self.assertEqual(rules.direction(now, 1000), expected)

    def test_small_counts_do_not_make_an_arrow(self):
        # 3 -> 6 doubles, but the change of 3 is under 1,64 x root of 9 = 4,92.
        self.assertEqual(rules.direction(6, 3, counts=(6, 3)), 0)
        self.assertEqual(rules.direction(6, 3), 2)

    def test_the_change_must_exceed_the_noise(self):
        # 1,64 x root of 100 = 16,4: a change of 16 is noise, one of 18 is not.
        self.assertEqual(rules.direction(58, 42, counts=(58, 42)), 0)
        self.assertEqual(rules.direction(59, 41, counts=(59, 41)), 1)

    def test_the_guard_works_on_the_way_down_too(self):
        self.assertEqual(rules.direction(3, 6, counts=(3, 6)), 0)
        self.assertEqual(rules.direction(30, 60, counts=(30, 60)), -2)

    def test_from_nothing(self):
        self.assertEqual(rules.direction(0, 0, counts=(0, 0)), 0)
        self.assertEqual(rules.direction(0, 0), 0)
        self.assertEqual(rules.direction(2, 0, counts=(2, 0)), 0)
        self.assertEqual(rules.direction(10, 0, counts=(10, 0)), 2)

    def test_no_arrow_without_both_values(self):
        self.assertIsNone(rules.direction(None, 5))
        self.assertIsNone(rules.direction(5, None))


class AreaCorrection(unittest.TestCase):
    def test_an_area_that_always_finds_twice_as_much_looks_like_the_country(self):
        self.assertEqual(rules.corrected(20, national_total=1000, area_total=2000), 10)

    def test_an_area_that_finds_little_is_raised(self):
        self.assertEqual(rules.corrected(5, national_total=1000, area_total=500), 10)

    def test_an_area_that_never_finds_anything_cannot_be_compared(self):
        self.assertIsNone(rules.corrected(0, national_total=1000, area_total=0))

    def test_under_a_quarter_of_the_national_incidence_is_too_little_testing(self):
        self.assertTrue(rules.too_little_testing(24.9, 100))
        self.assertFalse(rules.too_little_testing(25, 100))
        self.assertTrue(rules.too_little_testing(0, 100))


class InSeason(unittest.TestCase):
    def test_above_60_per_cent_of_the_reference_weeks(self):
        self.assertFalse(rules.in_season(lower=60, total=100, level=1))
        self.assertTrue(rules.in_season(lower=61, total=100, level=1))

    def test_level_two_is_enough(self):
        self.assertTrue(rules.in_season(lower=10, total=100, level=2))
        self.assertFalse(rules.in_season(lower=10, total=100, level=1))

    def test_fog_is_not_a_season(self):
        self.assertFalse(rules.in_season(lower=10, total=100, level=None))

    def test_ticks_are_active_in_weeks_17_to_45(self):
        self.assertFalse(rules.ticks_active(dt.date(2027, 4, 25)))
        self.assertTrue(rules.ticks_active(dt.date(2027, 4, 26)))
        self.assertTrue(rules.ticks_active(dt.date(2026, 11, 8)))
        self.assertFalse(rules.ticks_active(dt.date(2026, 11, 9)))


class IllOfTwenty(unittest.TestCase):
    def test_an_average_week(self):
        # 20 x 2 x 7 / 365 = 0,77 and 20 x 4 x 10 / 365 = 2,19
        self.assertEqual(rules.ill_of_20(1.0), (0.8, 2.2))

    def test_the_season_factor_scales_both_ends(self):
        self.assertEqual(rules.ill_of_20(2.0), (1.5, 4.4))


class Overall(unittest.TestCase):
    TODAY = dt.date(2026, 12, 24)

    def tile(self, level, direction=0, weeks=(), basis="lab", source="own"):
        return {"level": level, "dir": direction, "basis": basis, "from": source,
                "weeks": [{"week": w, "level": n} for w, n in weeks]}

    def test_the_highest_tile_decides(self):
        tiles = {"flu": self.tile(2, 2), "covid": self.tile(4, 1), "rsv": self.tile(0, 0), "colds": self.tile(1, 0)}
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"]), (4, ["covid"], 1))

    def test_a_tie_names_both_and_takes_the_steeper_arrow(self):
        tiles = {"flu": self.tile(3, -1), "covid": self.tile(3, 2), "rsv": self.tile(0), "colds": self.tile(1)}
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"]), (3, ["flu", "covid"], 2))

    def test_the_big_picture_of_an_area_is_about_what_is_measured_there(self):
        # The storm of the whole country's covid was read as the area's own. The page names it on a line of its own.
        tiles = {
            "flu": self.tile(3, 2, weeks=[("2026-W50", 2), ("2026-W51", 3)]),
            "covid": self.tile(4, 1, source="fi", weeks=[("2026-W50", 4), ("2026-W51", 4)]),
            "rsv": self.tile(0, weeks=[("2026-W50", 0), ("2026-W51", 0)]),
        }
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"]), (3, ["flu"], 2))
        self.assertEqual([p["level"] for p in result["weeks"]], [2, 3])

    def test_a_national_figure_on_the_same_level_is_not_among_the_worst_of_an_area(self):
        tiles = {"flu": self.tile(3, 1), "covid": self.tile(3, 2, source="fi")}
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"]), (3, ["flu"], 1))

    def test_the_national_figure_counts_where_an_area_has_no_level_of_its_own(self):
        weeks = [("2026-W50", 4), ("2026-W51", 4)]
        tiles = {
            "flu": self.tile(None, None, weeks=[("2026-W50", 1), ("2026-W51", None)]),
            "covid": self.tile(4, 1, source="fi", weeks=weeks),
            "colds": self.tile(None, None),
        }
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"]), (4, ["covid"], 1))
        self.assertEqual([p["level"] for p in result["weeks"]], [4, 4])

    def test_a_strip_never_mixes_the_weeks_of_an_area_with_those_of_the_whole_country(self):
        # Or the week in which an area begins to measure would look like a change in the weather.
        tiles = {
            "flu": self.tile(1, weeks=[("2026-W50", None), ("2026-W51", 1)]),
            "covid": self.tile(4, source="fi", weeks=[("2026-W50", 4), ("2026-W51", 4)]),
        }
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual([p["level"] for p in result["weeks"]], [None, 1])

    def test_fog_is_left_out_of_the_comparison(self):
        tiles = {"flu": self.tile(None, None), "covid": self.tile(1, 1), "rsv": self.tile(0), "colds": self.tile(None, None)}
        self.assertEqual(rules.overall(tiles, self.TODAY)["level"], 1)

    def test_all_fog(self):
        tiles = {d: self.tile(None, None) for d in ("flu", "covid", "rsv", "colds")}
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual((result["level"], result["worst"], result["dir"], result["weeks"]), (None, [], None, []))

    def test_past_weeks_take_the_highest_of_each_week(self):
        tiles = {
            "flu": self.tile(2, weeks=[("2026-W50", 1), ("2026-W51", 2)]),
            "covid": self.tile(3, weeks=[("2026-W50", 3), ("2026-W51", 3)]),
            "rsv": self.tile(0, weeks=[("2026-W50", 0), ("2026-W51", 0)]),
            "colds": self.tile(None, None, weeks=[("2026-W50", None), ("2026-W51", None)]),
        }
        self.assertEqual(rules.overall(tiles, self.TODAY)["weeks"], [{"week": "2026-W50", "level": 3}, {"week": "2026-W51", "level": 3}])

    def test_a_disease_that_is_a_week_behind_keeps_its_latest_level(self):
        # The last icon of the strip must equal the big icon.
        tiles = {
            "flu": self.tile(4, weeks=[("2026-W49", 3), ("2026-W50", 4)]),
            "covid": self.tile(1, weeks=[("2026-W50", 1), ("2026-W51", 1)]),
        }
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual(result["weeks"][-1], {"week": "2026-W51", "level": 4})
        self.assertEqual(result["level"], 4)

    def test_a_level_does_not_stand_in_the_strip_once_it_is_too_old(self):
        weeks = [("2026-W%d" % n, 0) for n in range(42, 52)]
        tiles = {
            "flu": self.tile(0, weeks=weeks),
            "covid": self.tile(None, None, weeks=[("2026-W41", 4), ("2026-W42", 4)], basis="wastewater"),
        }
        result = rules.overall(tiles, self.TODAY)
        self.assertEqual(result["level"], 0)
        # When the figures that follow week 46 were due, week 42 had ended 38 days before.
        self.assertEqual([p["level"] for p in result["weeks"]], [4, 4, 4, 4, 0, 0, 0, 0, 0, 0])

    def test_over_the_holidays_the_visits_of_week_51_stand(self):
        flu = [("2026-W%d" % n, 1) for n in range(46, 54)] + [("2027-W01", 1), ("2027-W02", 1)]
        tiles = {
            "flu": self.tile(1, weeks=flu),
            "colds": self.tile(3, weeks=[("2026-W50", 3), ("2026-W51", 3)], basis="visits"),
        }
        result = rules.overall(tiles, dt.date(2027, 1, 20))
        self.assertEqual([p["level"] for p in result["weeks"]], [1, 1, 1, 1, 3, 3, 3, 3, 3, 3])

    def test_a_strip_of_old_weeks_still_tells_what_they_were(self):
        weeks = [("2026-W%d" % n, 2) for n in range(40, 50)]
        result = rules.overall({"flu": self.tile(None, None, weeks=weeks)}, dt.date(2027, 3, 1))
        self.assertIsNone(result["level"])
        self.assertEqual([p["level"] for p in result["weeks"]], [2] * 10)

    def test_the_strip_has_at_most_ten_weeks(self):
        weeks = [("2026-W%02d" % n, 1) for n in range(30, 45)]
        self.assertEqual(len(rules.overall({"flu": self.tile(1, weeks=weeks)}, dt.date(2026, 11, 5))["weeks"]), 10)


if __name__ == "__main__":
    unittest.main()
