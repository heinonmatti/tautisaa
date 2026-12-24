"""The whole build, with made-up sources that can fail one at a time."""

import contextlib
import datetime as dt
import io
import json
import pathlib
import tempfile
import unittest

from helpers import PLACES, jsonstat
from test_maripoc import SIX, chart
from test_wastewater import national, report, row

import build
import history
import rules
import thl
from errors import SourceError
from web import Answer

NOW = dt.datetime(2026, 12, 24, 2, 40, tzinfo=dt.timezone(dt.timedelta(hours=2)))
YEARS = {year: str(1000 + year) for year in range(2018, 2027)}
PROVIDERS = [("all", "Kaikki palveluntuottajat"), ("chain", "Yksityinen Oy/Lääkäriasemat (1)"),
             ("coast", "Pohjanmaan hyvinvointialue/terveydenhuolto (90763)"),
             ("kurikka", "Etelä-Pohjanmaan hyvinvointialue/Kurikka (90283)"),
             ("seinajoki", "Etelä-Pohjanmaan hyvinvointialue/Seinäjoki (90489)"),
             ("city", "Helsingin sosiaali-, terveys- ja pelastustoimi/terveydenhuolto (90152)")]


def weeks_in(year):
    return dt.date(year, 12, 28).isocalendar()[1]


class Sources:
    """Answers every address the build asks for; those named in `down` fail.

    `until` is the last week with figures, `years` the years in the cubes, and
    `heads_until` the last year with a population. `visits_of` tells the visits
    of a provider in a week for one diagnosis, where they are not 100.
    """

    def __init__(self, down=(), register_date="23.12.2026", visits_date="23.12.2026", flu=200,
                 until=(2026, 51), years=YEARS, heads_until=2026, visits_of=lambda provider, week: None):
        self.down, self.flu, self.visits_of = set(down), flu, visits_of
        self.dates = {"register": register_date, "visits": visits_date}
        self.until, self.years, self.heads_until = until, years, heads_until
        self.providers = PROVIDERS
        self.asked = []

    def __call__(self, url):
        self.asked.append(url)
        name, answer = self.find(url)
        if name in self.down:
            raise SourceError(f"{name} is down")
        body, headers = answer(url)
        return Answer(body if isinstance(body, bytes) else body.encode("utf-8"), headers)

    def find(self, url):
        if url.startswith(thl.REGISTER):
            return "register", lambda u: (self.cube("register", "yearweek", "Vuosi %d", u, self.register), {})
        if url.startswith(thl.VISITS):
            return "visits", lambda u: (self.cube("visits", "viikko", "%d", u, self.visits), {})
        if "api.github.com" in url:
            name = "Hengitystievirusten jätevesiseurannan viikkoraportti 2026-12-18.csv"
            return "wastewater", lambda u: (json.dumps([{"name": name, "download_url": "https://raw.example/" + name}]), {})
        if "raw.example" in url:
            return "wastewater", lambda u: (self.wastewater(), {})
        return "maripoc", lambda u: (chart(SIX), {"Last-Modified": "Mon, 21 Dec 2026 00:00:04 GMT"})

    def cube(self, source, dimension, label, url, facts):
        if url.endswith(".dimensions.json"):
            years = [{"sid": int(sid), "label": label % year, "children": [{}] * (year <= self.until[0])}
                     for year, sid in self.years.items()]
            return "thl.pivot.loadDimensions(%s);" % json.dumps([{"id": dimension, "children": [{"children": years}]}])
        if "?" not in url:
            return "<p>Tiedot päivitetty %s</p>" % self.dates[source]
        year = next(year for year, sid in self.years.items() if url.endswith("-" + sid))
        return json.dumps(facts(url, year))

    def weeks(self, year):
        """The cubes gain their weeks one by one."""
        return [w for w in range(1, weeks_in(year) + 1) if (year, w) <= self.until]

    def register(self, url, year):
        areas = [(p["id"], p["thl"]) for p in PLACES]
        weeks = [("w%d" % w, "Vuosi %d Viikko %02d" % (year, w)) for w in self.weeks(year)]
        weeks.append(("y", "Vuosi %d" % year))
        if str(thl.POPULATION) in url:
            cells = {(a, "877719", "m", "y"): "1000000" if a == "fi" else "100000"
                     for a, _ in areas if year <= self.heads_until}
            return jsonstat([("hva", areas), ("nidrreportgroup", [("877719", "Influenssa")]),
                             ("measure", [("m", "Väestö")]), ("yearweek", weeks)], cells)
        cells = {}
        for name, (code, _) in thl.DISEASES.items():
            for area, _ in areas:
                if name == "tbe" and area != "fi":
                    continue
                for w in self.weeks(year):
                    n = self.flu if (year, w) >= rules.add_weeks(self.until, -1) else 20 + w % 7
                    cells[(area, code, "m", "w%d" % w)] = str(n if area == "fi" else n // 5)
        return jsonstat([("hva", areas), ("nidrreportgroup", list(thl.DISEASES.values())),
                         ("measure", [("m", "Tapaukset")]), ("yearweek", weeks)], cells)

    def visits(self, url, year):
        weeks = [("w%d" % w, "%02d" % w) for w in self.weeks(year)] + [("y", str(year))]
        ids = {**thl.COLDS, **thl.OTHER_RESPIRATORY}
        name = next(n for n, code in ids.items() if "sairaus-%d&" % code in url)
        label = ("ICPC2: " if name.startswith("R") else "ICD10: ") + name + " Nimi"
        usual = {"all": 5400, "chain": 5000}
        cells = {
            (p, "d", "w%d" % w): str(self.visits_of(p, (year, w)) or usual.get(p, 100))
            for p, _ in self.providers for w in self.weeks(year)
        }
        return jsonstat([("palveluntuottaja", self.providers), ("sairaus", [("d", label)]), ("viikko", weeks)], cells)

    def wastewater(self):
        rows = []
        for i in range(30):
            day = (dt.date(2026, 12, 14) - dt.timedelta(weeks=i)).isoformat()
            rows += [national(day, str(3000 - 50 * i)), national(day, "7", virus="Influenssa A"),
                     row(day, "Viikinmäki", "Helsinki", "SARS-CoV-2", "Havaittiin", str(6000 - 100 * i))]
        return report(*rows)


class Building(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.stored = pathlib.Path(folder.name)
        with contextlib.redirect_stdout(io.StringIO()):
            build.save_history(Sources(), NOW, PLACES, cls.stored)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = pathlib.Path(folder.name) / "data"
        self.history = self.stored
        self.empty = pathlib.Path(folder.name) / "empty"
        self.empty.mkdir()

    def run_build(self, sources, now=NOW):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            build.build(sources, now, PLACES, self.data, self.history)
        return self.read("latest.json"), self.read("series.json"), output.getvalue()

    def read(self, name):
        raw = (self.data / name).read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        return json.loads(raw.decode("utf-8"))

    # The contract

    def test_the_contract_of_latest_json(self):
        latest, _, output = self.run_build(Sources())
        self.assertEqual(set(latest), {"generated", "updated", "places", "now", "season", "maripoc"})
        self.assertEqual(latest["generated"], "2026-12-24T02:40:00+02:00")
        self.assertEqual(latest["updated"], {"register": "2026-12-23", "visits": "2026-12-23",
                                             "wastewater": "2026-12-14", "maripoc": "2026-12-20"})
        self.assertEqual(latest["places"][0], {"id": "fi", "fi": "Koko Suomi", "en": "Finland", "pop": 1000000})
        self.assertEqual(list(latest["now"]), [p["id"] for p in PLACES])
        for place, entry in latest["now"].items():
            self.assertEqual(list(entry), ["overall", "ill20", "flu", "covid", "rsv", "colds"], place)
            self.assertEqual(set(entry["overall"]), {"level", "worst", "dir", "weeks"})
            self.assertEqual(set(entry["ill20"]), {"low", "high", "from"})
        self.assertEqual(set(latest["season"]), {"show"} | {p["id"] for p in PLACES})
        self.assertEqual(len(latest["maripoc"]["weeks"]), 6)
        self.assertEqual(latest["maripoc"]["weeks"][-1]["from"], "2026-12-14")
        self.assertEqual(latest["maripoc"]["weeks"][-1]["to"], "2026-12-20")
        self.assertNotIn("WARNING", output)

    def test_every_strip_ends_with_the_level_now(self):
        latest, _, _ = self.run_build(Sources())
        for entry in latest["now"].values():
            for name in ("overall", "flu", "covid", "rsv", "colds"):
                if entry[name]["weeks"]:
                    self.assertEqual(entry[name]["weeks"][-1]["level"], entry[name]["level"])

    def test_every_level_tells_where_the_steps_begin(self):
        latest, _, _ = self.run_build(Sources())
        for place in latest["now"]:
            four = {name: latest["now"][place][name] for name in ("flu", "covid", "rsv", "colds")}
            for name, tile in {**four, **latest["season"][place]}.items():
                with self.subTest(place=place, name=name):
                    self.assertEqual(tile["edges"] is None, tile["level"] is None)
                    if tile["edges"]:
                        self.assertEqual((len(tile["edges"]), sorted(tile["edges"])), (4, tile["edges"]))

    def test_flu_has_edges_of_its_own_and_the_others_the_common_ones(self):
        # Flu and RSV have the same figures here: 25 cases in both of the latest weeks.
        latest, _, _ = self.run_build(Sources(flu=25))
        flu, rsv = latest["now"]["fi"]["flu"], latest["now"]["fi"]["rsv"]
        self.assertEqual((flu["pct"], rsv["pct"]), (86, 86))
        self.assertEqual((flu["level"], rsv["level"]), (3, 2))

    def test_a_borrowed_covid_value_counts_in_full_in_the_overall_level(self):
        latest, _, _ = self.run_build(Sources(flu=20))
        area = latest["now"]["pohjanmaa"]
        self.assertEqual((area["covid"]["level"], area["covid"]["from"]), (3, "fi"))
        self.assertEqual([area[name]["level"] for name in ("flu", "rsv", "colds")], [0, 0, 0])
        self.assertEqual((area["overall"]["level"], area["overall"]["worst"]), (3, ["covid"]))
        self.assertEqual(area["overall"]["weeks"][-1]["level"], 3)

    def test_the_contract_of_series_json(self):
        _, series, _ = self.run_build(Sources())
        self.assertEqual(set(series), {"flu", "covid", "rsv", "colds", "norovirus", "lyme", "tbe", "puumala", "pertussis"})
        self.assertEqual(series["flu"]["fi"]["2026"][-1], [51, 20.0])
        self.assertEqual(series["covid"]["fi"]["2026"][-1], [51, 3000])
        self.assertEqual(list(series["tbe"]), ["fi"])
        self.assertNotIn("ahvenanmaa", series["covid"])

    def test_an_area_without_a_provider_is_in_fog_for_colds(self):
        latest, _, _ = self.run_build(Sources())
        self.assertIsNone(latest["now"]["ahvenanmaa"]["colds"]["level"])
        self.assertEqual(latest["now"]["ahvenanmaa"]["ill20"]["from"], "fi")
        self.assertEqual(latest["now"]["helsinki"]["ill20"]["from"], "own")

    # Which visits count

    def test_only_public_health_centres_count(self):
        latest, series, output = self.run_build(Sources())
        # Four centres, 100 visits for each of the two diagnoses.
        self.assertEqual(latest["now"]["fi"]["colds"]["cases"], 800)
        self.assertEqual(series["colds"]["fi"]["2026"][-1], [51, 80.0])
        self.assertIn("left out of the visits, because their reporting has changed: 0", output)

    def test_a_centre_whose_reporting_has_changed_is_left_out_and_named_in_the_log(self):
        tripled = lambda provider, week: (90 if week >= (2026, 30) else 30) if provider == "kurikka" else None
        latest, _, output = self.run_build(Sources(visits_of=tripled))
        self.assertEqual(latest["now"]["fi"]["colds"]["cases"], 600)
        self.assertEqual(latest["now"]["etelapohjanmaa"]["colds"]["cases"], 200)
        self.assertIsNotNone(latest["now"]["etelapohjanmaa"]["colds"]["level"])
        lines = output[output.index("left out of the visits"):].splitlines()
        self.assertEqual(lines[1:3], [
            "  Etelä-Pohjanmaa: 36 % of the past year's visits",
            "    Etelä-Pohjanmaan hyvinvointialue/Kurikka (90283): 60 -> 180 a week",
        ])

    def test_a_centre_that_has_got_a_new_name_keeps_its_past(self):
        # In January the comparison reaches a stored year, where the old name stands.
        sources = Sources(register_date="20.1.2027", visits_date="20.1.2027", until=(2027, 2),
                          years={**YEARS, 2027: "3027"})
        sources.providers = [(p, name.replace("Kurikka", "Kurikka ja Ilmajoki")) for p, name in PROVIDERS]
        latest, series, output = self.run_build(sources, NOW.replace(year=2027, month=1, day=20))
        self.assertIn("because their reporting has changed: 0", output)
        self.assertEqual(series["colds"]["etelapohjanmaa"]["2024"][0], [27, 400.0])

    def test_an_area_that_loses_most_of_its_visits_is_in_fog(self):
        fell = lambda provider, week: 20 if provider == "city" and week >= (2026, 40) else None
        latest, series, output = self.run_build(Sources(visits_of=fell))
        self.assertIsNone(latest["now"]["helsinki"]["colds"]["level"])
        self.assertIsNone(latest["now"]["helsinki"]["colds"]["cases"])
        self.assertEqual(latest["now"]["helsinki"]["ill20"], {**latest["now"]["fi"]["ill20"], "from": "fi"})
        self.assertNotIn("helsinki", series["colds"])
        self.assertIn("  Helsinki: 100 % of the past year's visits, so fog", output)

    # Figures that get old

    def test_figures_that_are_too_old_turn_to_fog(self):
        first, _, _ = self.run_build(Sources())
        everything = ["register", "visits", "wastewater", "maripoc"]
        # Week 51 ended on 20 December. On 18 January that is 29 days ago; the
        # wastewater lasts 35, and for visits the holiday weeks do not count.
        latest, _, _ = self.run_build(Sources(down=everything), NOW.replace(year=2027, month=1, day=18))
        entry = latest["now"]["fi"]
        self.assertEqual([entry[name]["level"] is None for name in ("flu", "rsv", "covid", "colds")],
                         [True, True, False, False])
        self.assertEqual(entry["overall"]["level"], max(entry["covid"]["level"], entry["colds"]["level"]))
        self.assertEqual(entry["overall"]["weeks"], first["now"]["fi"]["overall"]["weeks"])
        self.assertEqual(entry["ill20"], first["now"]["fi"]["ill20"])
        self.assertEqual(latest["season"], {"show": [], **{p["id"]: {} for p in PLACES}})
        # On 8 February nothing is left of it, but the past weeks still hold.
        latest, _, _ = self.run_build(Sources(down=everything), NOW.replace(year=2027, month=2, day=8))
        entry = latest["now"]["fi"]
        self.assertEqual((entry["overall"]["level"], entry["ill20"]), (None, None))
        self.assertEqual((entry["colds"]["cases"], entry["colds"]["week"]), (800, "2026-W51"))
        self.assertEqual(entry["overall"]["weeks"], first["now"]["fi"]["overall"]["weeks"])
        self.assertEqual(latest["updated"], first["updated"])

    def test_tick_borne_diseases_are_not_in_season_at_christmas(self):
        latest, series, _ = self.run_build(Sources())
        self.assertEqual(latest["season"]["show"], ["norovirus", "puumala", "pertussis"])
        self.assertEqual(set(latest["season"]["fi"]), {"norovirus", "puumala", "pertussis"})
        self.assertIn("lyme", series)

    # A source that fails

    def test_failing_visits_keep_their_last_good_values(self):
        first, first_series, _ = self.run_build(Sources(visits_date="22.12.2026"))
        latest, series, output = self.run_build(Sources(down=["visits"], flu=2000), NOW + dt.timedelta(days=1))
        self.assertIn("WARNING", output)
        self.assertIn("visits", output)
        self.assertEqual(latest["updated"]["visits"], "2026-12-22")
        self.assertEqual(latest["generated"], "2026-12-25T02:40:00+02:00")
        for place in latest["now"]:
            self.assertEqual(latest["now"][place]["colds"], first["now"][place]["colds"])
            self.assertEqual(latest["now"][place]["ill20"], first["now"][place]["ill20"])
        self.assertEqual(series["colds"], first_series["colds"])
        self.assertEqual(latest["now"]["fi"]["flu"]["cases"], 2000)

    def test_failing_wastewater_and_chart_keep_theirs(self):
        first, first_series, _ = self.run_build(Sources())
        latest, series, output = self.run_build(Sources(down=["wastewater", "maripoc"]))
        self.assertEqual(output.count("WARNING"), 2)
        self.assertEqual(latest["maripoc"], first["maripoc"])
        self.assertEqual(latest["now"]["helsinki"]["covid"], first["now"]["helsinki"]["covid"])
        self.assertEqual(latest["updated"], first["updated"])
        self.assertEqual(series["covid"], first_series["covid"])

    def test_a_failing_register_keeps_its_values_when_there_is_an_earlier_file(self):
        first, first_series, _ = self.run_build(Sources(register_date="22.12.2026"))
        latest, series, output = self.run_build(Sources(down=["register"]))
        self.assertIn("WARNING", output)
        self.assertEqual(latest["updated"]["register"], "2026-12-22")
        self.assertEqual(latest["updated"]["visits"], "2026-12-23")
        self.assertEqual(latest["places"], first["places"])
        self.assertEqual(latest["season"], first["season"])
        self.assertEqual(latest["now"]["fi"]["flu"], first["now"]["fi"]["flu"])
        self.assertEqual(series["puumala"], first_series["puumala"])
        self.assertEqual(latest["now"]["fi"]["colds"]["cases"], 800)

    def test_a_failing_register_without_an_earlier_file_stops_the_build(self):
        with self.assertRaises(SystemExit) as stop:
            self.run_build(Sources(down=["register"]))
        self.assertNotIn(stop.exception.code, (0, None))
        self.assertFalse((self.data / "latest.json").exists())

    def test_the_overall_level_is_made_again_from_old_and_new_tiles(self):
        self.run_build(Sources(flu=20))
        latest, _, _ = self.run_build(Sources(down=["wastewater", "visits"], flu=5000))
        entry = latest["now"]["fi"]
        self.assertEqual(entry["overall"]["level"], max(entry[d]["level"] for d in ("flu", "covid", "rsv", "colds")))

    def test_other_sources_that_fail_on_the_first_run_leave_fog(self):
        latest, series, output = self.run_build(Sources(down=["wastewater", "visits", "maripoc"]))
        self.assertEqual(output.count("WARNING"), 3)
        self.assertIsNone(latest["now"]["fi"]["covid"]["level"])
        self.assertIsNone(latest["now"]["fi"]["colds"]["level"])
        self.assertIn("rna", latest["now"]["fi"]["covid"])
        self.assertIsNone(latest["now"]["fi"]["ill20"])
        self.assertEqual(latest["maripoc"], {"weeks": []})
        self.assertEqual(latest["updated"]["visits"], None)
        self.assertEqual(series["colds"], {})

    def test_an_earlier_file_that_is_broken_is_as_good_as_none(self):
        self.data.mkdir()
        (self.data / "latest.json").write_text("{", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_build(Sources(down=["register"]))
        latest, _, _ = self.run_build(Sources())
        self.assertEqual(latest["now"]["fi"]["flu"]["cases"], 200)

    # History

    def test_only_two_years_are_fetched_when_the_history_is_whole(self):
        sources = Sources()
        self.run_build(sources)
        asked = [url for url in sources.asked if "yearweek-" in url or "viikko-" in url]
        self.assertEqual({url.rsplit("-", 1)[1] for url in asked}, {YEARS[2026], YEARS[2025]})

    def test_stored_years_give_the_same_result_as_fetched_ones(self):
        stored, stored_series, _ = self.run_build(Sources())
        self.history = self.empty
        fetched, fetched_series, output = self.run_build(Sources())
        self.assertIn("Not in the history, so fetched: [2018, 2019, 2020, 2021, 2022, 2023, 2024]", output)
        self.assertEqual(stored, fetched)
        self.assertEqual(stored_series, fetched_series)

    def test_the_unfinished_year_is_never_stored(self):
        self.assertEqual(sorted(history.load(self.history, "register")), list(range(2018, 2026)))
        self.assertEqual(sorted(history.load(self.history, "visits")), [2023, 2024, 2025])

    def test_a_year_that_has_just_ended_is_not_stored_yet(self):
        later = NOW.replace(year=2027, month=1, day=20)
        with contextlib.redirect_stdout(io.StringIO()):
            build.save_history(Sources(until=(2027, 2), years={**YEARS, 2027: "3027"}), later, PLACES, self.empty)
        self.assertEqual(max(history.load(self.empty, "register")), 2025)

    # The turn of the year

    def test_week_53_and_a_new_year_whose_first_week_has_not_come(self):
        # Monday 4 January 2027: the cubes list 2027 without any week in it.
        sources = Sources(register_date="4.1.2027", visits_date="4.1.2027", until=(2026, 53),
                          years={**YEARS, 2027: "3027"})
        latest, _, output = self.run_build(sources, NOW.replace(year=2027, month=1, day=4))
        self.assertNotIn("WARNING", output)
        self.assertEqual(latest["now"]["fi"]["flu"]["week"], "2026-W52")
        # Two days later the figures of week 53 count.
        sources.dates = {"register": "6.1.2027", "visits": "6.1.2027"}
        latest, series, _ = self.run_build(sources, NOW.replace(year=2027, month=1, day=6))
        self.assertEqual(latest["now"]["fi"]["flu"]["week"], "2026-W53")
        self.assertEqual(series["flu"]["fi"]["2026"][-1][0], 53)
        # For the visits week 51 stands until week 2 is in.
        self.assertEqual(latest["now"]["fi"]["colds"]["week"], "2026-W51")
        self.assertIsNotNone(latest["now"]["fi"]["colds"]["level"])
        self.assertEqual(series["colds"]["fi"]["2026"][-1][0], 51)

    def test_the_first_weeks_of_a_new_year(self):
        # The new year's population has not come yet either.
        sources = Sources(register_date="20.1.2027", visits_date="20.1.2027", until=(2027, 2),
                          years={**YEARS, 2027: "3027"})
        latest, series, output = self.run_build(sources, NOW.replace(year=2027, month=1, day=20))
        self.assertNotIn("WARNING", output)
        flu = latest["now"]["fi"]["flu"]
        self.assertEqual((flu["week"], flu["cases"], flu["per100k"]), ("2027-W02", 200, 20.0))
        self.assertEqual([w["week"] for w in flu["weeks"]][-4:], ["2026-W52", "2026-W53", "2027-W01", "2027-W02"])
        self.assertEqual([week for week, _ in series["flu"]["fi"]["2026"]][-4:], [52, 53, 1, 2])
        self.assertEqual([w["week"] for w in latest["now"]["fi"]["colds"]["weeks"]][-2:], ["2026-W51", "2027-W02"])
        self.assertEqual([week for week, _ in series["colds"]["fi"]["2026"]][-3:], [50, 51, 2])
        self.assertEqual({url.rsplit("-", 1)[1] for url in sources.asked if "?" in url}, {"3027", YEARS[2026]})


class History(unittest.TestCase):
    def test_a_year_comes_back_as_it_was(self):
        with tempfile.TemporaryDirectory() as folder:
            figures = {"flu": {"fi": {(2020, w): w for w in range(1, 54)}, "helsinki": {(2020, 1): 0, (2020, 3): 5}}}
            history.save(folder, "register", 2020, figures, population={"fi": 5525292})
            back = history.load(folder, "register")
        self.assertEqual(back[2020]["figures"], figures)
        self.assertEqual(back[2020]["population"], {"fi": 5525292})


class Contract(unittest.TestCase):
    def test_places_file_matches_the_design(self):
        places = build.load_places()
        self.assertEqual(len(places), 24)
        self.assertEqual(places[0]["id"], "fi")
        self.assertEqual(len({p["id"] for p in places}), 24)
        self.assertEqual({p["plant_city"] for p in places if "plant_city" in p},
                         {"Turku", "Tampere", "Kuopio", "Joensuu", "Vaasa", "Oulu", "Rovaniemi", "Helsinki"})


if __name__ == "__main__":
    unittest.main()
