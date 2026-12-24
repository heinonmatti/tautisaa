"""From figures to the tiles of the page, with the guards."""

import datetime as dt
import unittest

from helpers import PLACES

import rules
import tiles

UPDATED = dt.date(2026, 12, 23)
LAST = (2026, 51)
HEADS = {place["id"]: {2026: 100000} for place in PLACES}
HEADS["fi"] = {2026: 1000000}
HEADS["ahvenanmaa"] = {2026: 5000}


def weekly(function, n=156, last=LAST):
    """A series of n weeks that ends with `last`; function(0) is the last week."""
    return {rules.add_weeks(last, -i): function(i) for i in range(n)}


def wave(i):
    """A year-long wave between 20 and 180; the last week is near the top."""
    return [180, 160, 140, 120, 100, 80, 60, 40, 30, 25, 22, 21, 20, 20][min(i % 52, 52 - i % 52) // 2]


def quiet(high):
    """The country at 100 a week, but for `high` weeks at 1000 over two years ago.

    So high + 1 of its two-week means are higher than any figure between 100
    and 550, and all the others are lower.
    """
    return lambda i: 1000 if 120 <= i < 120 + high else 100


def after_a_peak(i):
    """An area that comes down from a peak: weeks 3 and 4 at 3000, the latest three at 300."""
    return 300 if i < 3 else 3000 if i < 5 else 100


class LabTiles(unittest.TestCase):
    def tiles(self, areas, national=wave, **more):
        counts = {"fi": weekly(national)}
        counts.update({place: weekly(function) for place, function in areas.items()})
        return tiles.lab(counts, HEADS, UPDATED, PLACES, **more)

    def test_the_contract_of_a_tile(self):
        tile = self.tiles({})["fi"]
        self.assertEqual(
            set(tile), {"level", "pct", "dir", "from", "basis", "week", "cases", "per100k", "record", "edges", "weeks"}
        )
        self.assertEqual((tile["from"], tile["basis"], tile["week"]), ("own", "lab", "2026-W51"))
        self.assertEqual((tile["cases"], tile["per100k"]), (180, 18.0))
        self.assertEqual([w["week"] for w in tile["weeks"]], ["2026-W%d" % n for n in range(42, 52)])
        self.assertEqual(tile["weeks"][-1]["level"], tile["level"])

    def test_an_area_that_tests_twice_as_much_gets_the_national_level(self):
        both = self.tiles({"helsinki": lambda i: 2 * wave(i)})
        self.assertEqual(both["helsinki"]["level"], both["fi"]["level"])
        # 150 of the 155 national means are lower than the top of the wave: 96,8 %.
        self.assertEqual((both["fi"]["pct"], both["fi"]["level"]), (96, 3))

    def test_levels_compare_counts_so_a_growing_population_moves_nothing(self):
        # x is the plain mean of two weeks. The population of a new year may
        # arrive late, and no icon may change because of it.
        counts = {"fi": weekly(wave), "helsinki": weekly(lambda i: 2 * wave(i) + i % 3)}
        growing = {place: {2024: heads[2026] // 2, 2025: heads[2026] // 4 * 3, **heads} for place, heads in HEADS.items()}
        steady, moved = (tiles.lab(counts, heads, UPDATED, PLACES) for heads in (HEADS, growing))
        self.assertEqual(moved, steady)

    def test_an_area_in_a_quiet_time_of_its_own(self):
        both = self.tiles({"helsinki": lambda i: 5 if i < 4 else 2 * wave(i)})
        self.assertEqual(both["helsinki"]["level"], 0)

    def test_fewer_than_three_cases_is_at_most_level_one(self):
        # Two cases in two weeks would be a storm after the correction.
        rare = self.tiles({"ahvenanmaa": lambda i: 1 if i < 2 else (3 if i % 25 == 0 else 0)})
        self.assertGreaterEqual(rare["ahvenanmaa"]["pct"], 75)
        self.assertEqual(rare["ahvenanmaa"]["level"], 1)
        three = self.tiles({"ahvenanmaa": lambda i: 2 - i if i < 2 else (3 if i % 25 == 0 else 0)})
        self.assertGreater(three["ahvenanmaa"]["level"], 1)

    def test_fewer_than_ten_cases_is_at_most_level_two(self):
        def rare(newest):
            return lambda i: newest[i] if i < 2 else (3 if i % 25 == 0 else 0)
        nine, ten = (self.tiles({"ahvenanmaa": rare(newest)})["ahvenanmaa"] for newest in ([5, 4], [5, 5]))
        self.assertEqual((nine["pct"], nine["level"], nine["weeks"][-1]["level"]), (100, 2, 2))
        self.assertEqual((ten["pct"], ten["level"], ten["weeks"][-1]["level"]), (100, 4, 4))
        self.assertGreater(90, nine["edges"][3])        # the chart shows what was found: 4,5 a week among 5000 people

    def test_the_small_counts_of_the_whole_country_are_capped_too(self):
        few = tiles.lab({"fi": weekly(lambda i: 4 if i < 2 else 0, n=300)}, HEADS, UPDATED, PLACES)["fi"]
        self.assertEqual((few["record"], few["level"]), (True, 2))

    def test_a_short_reference_gives_level_four_only_to_a_record(self):
        # The last week is the second highest of its series.
        national = lambda i: 500 if i in (30, 31) else 300 - i
        short, long = (tiles.lab({"fi": weekly(national, n=n)}, HEADS, UPDATED, PLACES)["fi"] for n in (150, 250))
        self.assertEqual((short["pct"] >= 97, short["level"]), (True, 3))
        self.assertEqual((long["pct"] >= 97, long["level"]), (True, 4))

    def test_a_level_goes_down_only_from_two_points_under_its_edge(self):
        for high, share, expected in ((21, 89, [4, 4, 3, 3]), (23, 88, [4, 4, 2, 2])):
            with self.subTest(share=share):
                counts = {"fi": weekly(quiet(high), n=201), "helsinki": weekly(after_a_peak, n=201)}
                tile = tiles.lab(counts, HEADS, UPDATED, PLACES)["helsinki"]
                self.assertEqual([p["level"] for p in tile["weeks"]][-4:], expected)
                self.assertEqual((tile["pct"], tile["level"]), (share, expected[-1]))
                self.assertLess(300, tile["edges"][2])          # the bands of the chart know nothing of the hold

    def test_the_edges_are_the_starts_of_the_levels_in_the_unit_of_the_chart(self):
        # The two-week means of the country are 204, 208, ... 1000, the lowest of them now. Helsinki
        # finds half of all cases among a tenth of the people.
        counts = {"fi": weekly(lambda i: 4 * i + 202, n=201), "helsinki": weekly(lambda i: 2 * i + 101, n=201)}
        both = tiles.lab(counts, HEADS, UPDATED, PLACES)
        self.assertEqual(both["helsinki"]["edges"], [300, 400, 460, 488])       # half of 600, 800, 920 and 976
        # The country's own week is left aside, so each start is the next mean: 604, 804, 924 and 980.
        self.assertEqual(both["fi"]["edges"], [60.4, 80.4, 92.4, 98.0])

    def test_the_two_week_mean_of_an_area_stands_in_the_band_of_its_level(self):
        seen = set()
        for latest in range(150, 540, 10):
            counts = {"fi": weekly(lambda i: 4 * i + 202, n=201),
                      "helsinki": weekly(lambda i: latest if i < 2 else 2 * i + 101, n=201)}
            tile = tiles.lab(counts, HEADS, UPDATED, PLACES)["helsinki"]
            self.assertEqual(sum(latest > edge for edge in tile["edges"]), tile["level"], latest)
            seen.add(tile["level"])
        self.assertEqual(seen, {0, 1, 2, 3, 4})

    def test_a_level_on_its_way_up_is_not_lifted(self):
        counts = {"fi": weekly(quiet(21), n=201), "helsinki": weekly(lambda i: 300 if i < 3 else 100, n=201)}
        tile = tiles.lab(counts, HEADS, UPDATED, PLACES)["helsinki"]
        self.assertEqual((tile["pct"], tile["level"]), (89, 2))

    def test_the_edges_of_the_disease_are_used(self):
        counts = {"fi": weekly(quiet(41), n=201), "helsinki": weekly(lambda i: 300 if i < 3 else 100, n=201)}
        common, flu = (tiles.lab(counts, HEADS, UPDATED, PLACES, edges=rules.edges_of(name))["helsinki"]
                       for name in ("rsv", "flu"))
        self.assertEqual((common["pct"], common["level"]), (79, 2))
        self.assertEqual((flu["pct"], flu["level"]), (79, 2))
        counts["helsinki"] = weekly(after_a_peak, n=201)
        common, flu = (tiles.lab(counts, HEADS, UPDATED, PLACES, edges=rules.edges_of(name))["helsinki"]
                       for name in ("rsv", "flu"))
        self.assertEqual((common["level"], flu["level"]), (2, 3))

    def test_an_area_that_finds_under_a_quarter_is_in_fog(self):
        # The country: 100 cases a week per million, so 10 per 100 000.
        level = lambda i: 100
        both = self.tiles({"helsinki": lambda i: 2, "pohjanmaa": lambda i: 3}, national=level)
        self.assertEqual([both["helsinki"][key] for key in ("level", "dir", "edges")], [None, None, None])
        self.assertIsNotNone(both["pohjanmaa"]["level"])

    def test_the_quarter_is_counted_over_the_latest_52_weeks(self):
        level = lambda i: 100
        stopped = self.tiles({"helsinki": lambda i: 2 if i < 52 else 50}, national=level)
        self.assertIsNone(stopped["helsinki"]["level"])

    def test_an_area_is_in_fog_in_the_weeks_in_which_its_laboratories_were_silent(self):
        two_weeks_ago = rules.add_weeks(LAST, -2)
        both = self.tiles({"helsinki": wave, "pohjanmaa": wave}, silent={"helsinki": {two_weeks_ago, LAST}})
        self.assertIsNone(both["helsinki"]["level"])
        self.assertEqual([p["level"] is None for p in both["helsinki"]["weeks"]][-4:], [False, True, False, True])
        self.assertIsNotNone(both["pohjanmaa"]["level"])

    def test_a_place_without_figures_is_in_fog(self):
        tile = self.tiles({})["ahvenanmaa"]
        self.assertEqual([tile[key] for key in ("level", "dir", "cases", "edges")], [None, None, None, None])
        self.assertEqual(tile["weeks"], [])

    def test_small_area_counts_make_no_arrow(self):
        both = self.tiles({"helsinki": lambda i: 3 if i < 2 else (1 if i < 4 else 10)}, national=lambda i: 100)
        self.assertEqual(both["helsinki"]["dir"], 0)

    def test_an_unfinished_week_moves_every_place_back(self):
        both = self.tiles({"helsinki": wave}, national=lambda i: 10 if i == 0 else 200)
        self.assertEqual(both["fi"]["week"], "2026-W50")
        self.assertEqual(both["helsinki"]["week"], "2026-W50")
        self.assertEqual(both["fi"]["weeks"][-1]["week"], "2026-W50")

    def test_pandemic_weeks_are_not_in_the_reference(self):
        # Zeros during the pandemic would lift every later week.
        national = lambda i: 0 if rules.pandemic(rules.add_weeks(LAST, -i)) else (100 if i == 0 or i % 2 else 300)
        counts = {"fi": weekly(national, n=400)}
        without = tiles.lab(counts, HEADS, UPDATED, PLACES, leave_out=rules.pandemic)["fi"]
        with_them = tiles.lab(counts, HEADS, UPDATED, PLACES)["fi"]
        self.assertLess(without["pct"], with_them["pct"])

    def test_a_record_beats_the_weeks_left_out_of_the_reference_too(self):
        """The page says "highest on record (since 2018)", and the highest peak of RSV lies in those weeks. The level does not look at them."""
        def series(usual, now, peak=None):
            return {week: now if week >= (2026, 50) else peak if peak and week in ((2021, 50), (2021, 51)) else usual
                    for week in rules.weeks_between((2018, 1), LAST)}

        def tile(place, **areas):
            return tiles.lab(areas, HEADS, UPDATED, PLACES, leave_out=rules.pandemic)[place]

        for now, record in ((400, False), (500, False), (600, True)):
            with self.subTest("the country", now=now):
                found = tile("fi", fi=series(100, now, peak=500))
                self.assertEqual((found["level"], found["pct"], found["record"]), (4, 99, record))
        for now, record in ((200, False), (400, True)):             # 382 and 712 once corrected
            with self.subTest("an area", now=now):
                found = tile("helsinki", fi=series(100, 150, peak=500), helsinki=series(50, now))
                self.assertEqual((found["level"], found["pct"], found["record"]), (4, 100, record))


class SilentAreas(unittest.TestCase):
    """An area whose laboratories have stopped reporting while the rest of the country goes on."""

    def silent(self, steady, everything=None):
        return sorted(tiles.silent_areas({"helsinki": weekly(steady, n=60)},
                                         {"helsinki": weekly(everything or steady, n=60)})["helsinki"])

    def test_two_weeks_with_under_a_quarter_of_the_usual_reports(self):
        for latest, silent in (([2, 2], [LAST]), ([3, 2], []), ([0, 10], [])):
            with self.subTest(latest=latest):
                self.assertEqual(self.silent(lambda i: latest[i] if i < 2 else 10), silent)

    def test_findings_of_an_epidemic_are_a_sign_of_life_too(self):
        self.assertEqual(self.silent(lambda i: 0 if i < 2 else 10, lambda i: 40 if i < 2 else 10), [])

    def test_an_area_with_under_five_reports_a_week_is_not_judged(self):
        self.assertEqual(self.silent(lambda i: 0 if i < 2 else 4), [])

    def test_the_usual_week_is_the_median_of_26_weeks(self):
        # The week before the latest counts among them with its 0. So 12 weeks of 4 and 13 of 6 make a usual week of 5.
        self.assertEqual(self.silent(lambda i: 0 if i < 2 else 6 if 14 <= i < 27 else 4), [LAST])

    def test_a_long_silence_is_seen_to_its_end(self):
        self.assertEqual(self.silent(lambda i: 0 if i < 40 else 10), rules.weeks_back(LAST, 39))


def open_weeks(series):
    """The series without the holiday weeks, as the health centres give it."""
    return {week: count for week, count in series.items() if week[1] not in rules.HOLIDAYS}


class VisitTiles(unittest.TestCase):
    def tiles(self, areas, national=lambda i: 1000 + wave(i), last=LAST, updated=UPDATED):
        counts = {"fi": weekly(national, last=last)}
        counts.update({place: weekly(function, last=last) for place, function in areas.items()})
        return tiles.visits({place: open_weeks(series) for place, series in counts.items()}, HEADS, updated, PLACES)

    def test_under_five_visits_in_either_week_is_fog(self):
        both = self.tiles({
            "helsinki": lambda i: 4 if i == 0 else 30,
            "pohjanmaa": lambda i: 4 if i == 1 else 30,
            "etelapohjanmaa": lambda i: 5 if i < 2 else 30,
        })
        self.assertIsNone(both["helsinki"]["level"])
        self.assertIsNone(both["pohjanmaa"]["level"])
        self.assertIsNotNone(both["etelapohjanmaa"]["level"])

    def test_fog_in_a_past_week_is_only_in_that_week(self):
        strip = self.tiles({"helsinki": lambda i: 0 if i == 5 else 30})["helsinki"]["weeks"]
        self.assertEqual([p["level"] is None for p in strip], [i in (4, 5) for i in range(9, -1, -1)])

    def test_over_the_holidays_week_51_stands_until_week_2_is_in(self):
        # Seen on 13 January, when week 1 of 2027 is in, and on 20 January with week 2.
        before = self.tiles({}, last=(2027, 1), updated=dt.date(2027, 1, 13))["fi"]
        self.assertEqual(before["week"], "2026-W51")
        after = self.tiles({"helsinki": lambda i: 30 + i}, last=(2027, 2), updated=dt.date(2027, 1, 20))
        self.assertEqual(after["fi"]["week"], "2027-W02")
        self.assertEqual([p["week"] for p in after["fi"]["weeks"]][-3:], ["2026-W50", "2026-W51", "2027-W02"])
        self.assertEqual(len(after["fi"]["weeks"]), 10)
        self.assertIsNotNone(after["helsinki"]["level"])

    def test_after_the_holidays_the_mean_pairs_week_2_with_week_51(self):
        national = lambda i: {0: 3000, 4: 1000}.get(i, 1500)       # weeks 2 and 51
        tile = self.tiles({}, national=national, last=(2027, 2), updated=dt.date(2027, 1, 20))["fi"]
        # 2000 against the 1500 of weeks 49 and 50.
        self.assertEqual((tile["dir"], tile["record"]), (1, True))

    def test_a_week_in_fog_starts_the_level_afresh(self):
        def strip(second):
            """The past weeks of an area that had `second` visits two weeks ago."""
            area = lambda i: second if i == 2 else after_a_peak(i)
            counts = {"fi": weekly(quiet(21), n=201), "helsinki": weekly(area, n=201)}
            counts = {place: open_weeks(series) for place, series in counts.items()}
            return [p["level"] for p in tiles.visits(counts, HEADS, UPDATED, PLACES)["helsinki"]["weeks"]]
        self.assertEqual(strip(300)[-4:], [4, 3, 3, 3])
        self.assertEqual(strip(4)[-4:], [4, None, None, 2])

    def test_the_holiday_weeks_are_not_fog(self):
        # Week 2 is seen after week 51, whose level it holds.
        area = lambda i: {0: 300, 4: 300, 5: 3000, 6: 3000}.get(i, 100)
        counts = {"fi": weekly(quiet(21), n=201, last=(2027, 2)), "helsinki": weekly(area, n=201, last=(2027, 2))}
        counts = {place: open_weeks(series) for place, series in counts.items()}
        tile = tiles.visits(counts, HEADS, dt.date(2027, 1, 20), PLACES)["helsinki"]
        self.assertEqual([(p["week"], p["level"]) for p in tile["weeks"]][-3:],
                         [("2026-W50", 4), ("2026-W51", 3), ("2027-W02", 3)])
        self.assertEqual(tile["pct"], 88)

    def test_few_visits_per_head_are_not_fog(self):
        # Under a quarter of the national incidence is fog for laboratory cases only.
        both = self.tiles({"helsinki": lambda i: 10})
        self.assertIsNotNone(both["helsinki"]["level"])

    def test_the_window_of_the_correction_is_52_weeks(self):
        # A provider that joined over a year ago must not lift the area.
        joined = self.tiles({"helsinki": lambda i: 100 if i < 52 else 1}, national=lambda i: 1000)
        steady = self.tiles({"helsinki": lambda i: 100}, national=lambda i: 1000)
        self.assertEqual(joined["helsinki"]["level"], steady["helsinki"]["level"])

    def test_basis_and_figures(self):
        tile = self.tiles({"helsinki": lambda i: 30})["helsinki"]
        self.assertEqual((tile["basis"], tile["cases"], tile["per100k"]), ("visits", 30, 30.0))


class WastewaterTiles(unittest.TestCase):
    def samples(self, function, n=60, last=dt.date(2026, 12, 14), every=7):
        return {last - dt.timedelta(days=every * i): function(i) for i in range(n)}

    def tiles(self, **samples):
        return tiles.wastewater(samples, PLACES)

    def test_an_area_without_a_plant_shows_the_national_tile(self):
        both = self.tiles(fi=self.samples(lambda i: 1000 - i))
        self.assertEqual(both["ahvenanmaa"]["from"], "fi")
        self.assertEqual(both["fi"]["from"], "own")
        self.assertEqual({**both["ahvenanmaa"], "from": "own"}, both["fi"])

    def test_the_contract_of_the_tile(self):
        tile = self.tiles(fi=self.samples(lambda i: 1000 - i))["fi"]
        self.assertIsNone(tile["cases"])
        self.assertIsNone(tile["per100k"])
        self.assertEqual((tile["rna"], tile["basis"], tile["week"]), (1000, "wastewater", "2026-W51"))
        self.assertEqual(len(tile["weeks"]), 10)
        self.assertTrue(tile["record"])

    def test_a_plant_that_always_finds_more_is_corrected_over_shared_dates(self):
        national = self.samples(lambda i: 1000 + 10 * (i * 7 % 13))
        plant = {day: 3 * value for day, value in national.items()}
        plant[dt.date(2026, 1, 1)] = 10 ** 9      # a day without a national figure must not count
        both = self.tiles(fi=national, helsinki=plant)
        self.assertEqual(both["helsinki"]["from"], "own")
        self.assertEqual(both["helsinki"]["level"], both["fi"]["level"])
        self.assertEqual(both["helsinki"]["rna"], 3000)

    def test_an_area_is_a_record_only_above_the_present_national_week_too(self):
        # The country stands higher than ever. An area exactly like it does not
        # stand higher than every national week, so it gets no storm of its own.
        national = self.samples(lambda i: 1000 - i)
        both = self.tiles(fi=national, helsinki=dict(national), pohjanmaa={
            day: value + (50 if day == max(national) else 0) for day, value in national.items()})
        self.assertEqual((both["fi"]["record"], both["fi"]["level"]), (True, 4))
        self.assertEqual((both["helsinki"]["record"], both["helsinki"]["level"]), (False, 3))
        self.assertEqual((both["pohjanmaa"]["record"], both["pohjanmaa"]["level"]), (True, 4))

    def test_level_four_begins_at_the_highest_reference_week(self):
        # The means of the country are 1999, 1997, ...; the highest of them is now.
        national = self.samples(lambda i: 2000 - 2 * i)
        both = self.tiles(fi=national, helsinki={day: 3 * value for day, value in national.items()})
        self.assertEqual(both["helsinki"]["edges"][3], 3 * 1999)
        self.assertEqual(both["fi"]["edges"][3], 1997)          # the highest of the country's other weeks
        self.assertEqual(both["ahvenanmaa"]["edges"], both["fi"]["edges"])

    def test_a_plant_that_has_stopped_shows_the_national_tile(self):
        old = self.samples(lambda i: 50, last=dt.date(2026, 11, 23))
        both = self.tiles(fi=self.samples(lambda i: 1000 - i), helsinki=old)
        self.assertEqual(both["helsinki"]["from"], "fi")

    def test_two_winters_are_too_short_for_a_storm_that_is_no_record(self):
        # Only the oldest of the 100 samples was higher.
        peak = self.samples(lambda i: 5000 if i == 99 else 1000 - i, n=100)
        plant = {day: value + (9000 if day == max(peak) else 0) for day, value in peak.items()}
        both = self.tiles(fi=peak, helsinki=plant)
        self.assertEqual((both["fi"]["pct"], both["fi"]["record"], both["fi"]["level"]), (97, False, 3))
        self.assertEqual((both["helsinki"]["record"], both["helsinki"]["level"]), (True, 4))

    def test_the_level_of_a_plant_goes_down_only_from_two_points_under_its_edge(self):
        for high, expected in ((10, [4, 4, 3, 3]), (12, [4, 4, 2, 2])):
            with self.subTest(high=high):
                national = self.samples(lambda i: 1000 if 60 <= i < 60 + high else 100, n=100)
                plant = self.samples(lambda i: after_a_peak(i) if i < 5 else 1000 if 60 <= i < 60 + high else 100, n=100)
                tile = self.tiles(fi=national, helsinki=plant)["helsinki"]
                self.assertEqual([p["level"] for p in tile["weeks"]][-4:], expected)
                self.assertEqual(tile["level"], expected[-1])

    def test_two_weeks_earlier_is_counted_in_days(self):
        # Samples four weeks apart: the figure two weeks ago is the one before the latest.
        sparse = self.samples(lambda i: [800, 200, 100, 100][min(i, 3)], n=30, every=28)
        self.assertEqual(self.tiles(fi=sparse)["fi"]["dir"], 2)       # 500 against 150
        steady = self.samples(lambda i: 100, n=30, every=28)
        self.assertEqual(self.tiles(fi=steady)["fi"]["dir"], 0)


class AsOf(unittest.TestCase):
    TILE = {"level": 3, "pct": 92, "dir": 1, "from": "own", "basis": "lab", "week": "2026-W45",
            "cases": 40, "per100k": 5.0, "record": True, "edges": [0.5, 1.4, 3.8, 9.0],
            "weeks": [{"week": "2026-W45", "level": 3}]}

    def test_a_tile_turns_to_fog_when_it_is_too_old(self):
        self.assertEqual(tiles.as_of(self.TILE, dt.date(2026, 12, 6)), self.TILE)
        old = tiles.as_of(self.TILE, dt.date(2026, 12, 7))
        self.assertEqual((old["level"], old["pct"], old["dir"], old["record"]), (None, None, None, False))
        # What was measured then still holds.
        self.assertEqual({key: old[key] for key in ("week", "cases", "per100k", "edges", "weeks")},
                         {key: self.TILE[key] for key in ("week", "cases", "per100k", "edges", "weeks")})

    def test_wastewater_lasts_a_week_longer(self):
        water = {**self.TILE, "basis": "wastewater", "rna": 5}
        self.assertEqual(tiles.as_of(water, dt.date(2026, 12, 13))["level"], 3)
        self.assertIsNone(tiles.as_of(water, dt.date(2026, 12, 14))["level"])

    def test_fog_stays_fog(self):
        self.assertEqual(tiles.as_of(tiles.fog("visits"), dt.date(2026, 12, 7)), tiles.fog("visits"))


class Season(unittest.TestCase):
    def test_only_diseases_in_season_are_shown(self):
        high = {"fi": weekly(wave), "helsinki": weekly(lambda i: wave(i) // 10)}
        low = {"fi": weekly(lambda i: 200 - wave(i)), "helsinki": weekly(lambda i: 20 - wave(i) // 10)}
        season = tiles.season({"puumala": high, "lyme": low}, HEADS, UPDATED, PLACES)
        self.assertEqual(season["show"], ["puumala"])
        self.assertEqual(set(season["fi"]), {"puumala"})
        self.assertEqual(set(season["fi"]["puumala"]), {"level", "pct", "dir", "edges"})
        self.assertEqual(set(season["helsinki"]), {"puumala"})

    def test_a_place_without_figures_has_an_empty_entry(self):
        season = tiles.season({"tbe": {"fi": weekly(wave)}}, HEADS, UPDATED, PLACES)
        self.assertEqual(season["show"], ["tbe"])
        self.assertEqual(season["helsinki"], {})

    MADE = {"show": ["lyme", "tbe", "puumala"], "fi": {"lyme": 1, "tbe": 2, "puumala": 3}, "helsinki": {"lyme": 4}}

    def test_tick_borne_diseases_are_shown_only_when_ticks_are_active(self):
        self.assertEqual(tiles.season_today(self.MADE, False, dt.date(2026, 11, 8)), self.MADE)
        self.assertEqual(tiles.season_today(self.MADE, False, dt.date(2026, 11, 9)),
                         {"show": ["puumala"], "fi": {"puumala": 3}, "helsinki": {}})

    def test_figures_that_are_too_old_show_no_season(self):
        self.assertEqual(tiles.season_today(self.MADE, True, dt.date(2026, 7, 1)),
                         {"show": [], "fi": {}, "helsinki": {}})


class IllOfTwenty(unittest.TestCase):
    def test_own_visits_where_they_are_usable_and_national_elsewhere(self):
        visits = {"fi": open_weeks(weekly(lambda i: 1000)), "helsinki": open_weeks(weekly(lambda i: 20 if i < 2 else 10))}
        usable = {"fi": True, "helsinki": True}
        ill = tiles.ill_of_20(visits, UPDATED, PLACES, usable)
        self.assertEqual(ill["fi"], {"low": 0.8, "high": 2.2, "from": "own"})
        self.assertEqual(ill["helsinki"]["from"], "own")
        self.assertGreater(ill["helsinki"]["high"], 4)
        self.assertEqual(ill["ahvenanmaa"], {"low": 0.8, "high": 2.2, "from": "fi"})

    def test_after_the_holidays_the_two_latest_usable_weeks_count(self):
        # Weeks 2 and 51 at 2000, all others at 1000.
        visits = {"fi": open_weeks(weekly(lambda i: 2000 if i in (0, 4) else 1000, last=(2027, 2)))}
        ill = tiles.ill_of_20(visits, dt.date(2027, 1, 20), PLACES, {"fi": True})
        self.assertEqual(ill["fi"], {"low": 1.5, "high": 4.2, "from": "own"})


class Series(unittest.TestCase):
    def test_seasons_start_in_week_27_and_end_with_the_usable_week(self):
        counts = {"fi": weekly(lambda i: 10 if i == 0 else 200)}
        series = tiles.weekly_series(counts, HEADS, UPDATED)
        self.assertEqual(series["fi"]["2026"][0], [27, 20.0])
        self.assertEqual(series["fi"]["2026"][-1], [50, 20.0])
        self.assertEqual([w for w, _ in series["fi"]["2025"]], list(range(27, 53)) + list(range(1, 27)))

    def test_values_are_rounded_to_what_a_chart_can_show(self):
        self.assertEqual([tiles.tidy(v) for v in (0.0412, 3.456, 24.961, 794.6)], [0.04, 3.46, 25.0, 795])

    def test_wastewater_by_the_week_of_the_sample(self):
        series = tiles.sample_series({"fi": {dt.date(2024, 12, 30): 153857, dt.date(2026, 12, 14): 142220}})
        self.assertEqual(series, {"fi": {"2024": [[1, 153857]], "2026": [[51, 142220]]}})


if __name__ == "__main__":
    unittest.main()
