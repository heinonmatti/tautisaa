"""Reading the Infectious Diseases Register and Avohilmo."""

import datetime as dt
import unittest

from helpers import PLACES, jsonstat

import thl
from errors import SourceError

AREAS = [("a1", "Pohjanmaan hyvinvointialue"), ("a2", "Etelä-Pohjanmaan hyvinvointialue"),
         ("a3", "Helsingin kaupunki"), ("a4", "Ahvenanmaa"), ("a0", "Kaikki hyvinvointialueet")]
WEEKS = [("w1", "Vuosi 2026 Viikko 01"), ("w2", "Vuosi 2026 Viikko 02"), ("y", "Vuosi 2026")]
GROUPS = [(code, label) for code, label in thl.DISEASES.values()]


def register(cells, weeks=WEEKS, measure="Tapaukset", groups=GROUPS):
    return jsonstat([("hva", AREAS), ("nidrreportgroup", groups), ("measure", [("m", measure)]), ("yearweek", weeks)], cells)


class RegisterCases(unittest.TestCase):
    def test_cases_by_disease_place_and_week(self):
        flu = thl.DISEASES["flu"][0]
        answer = register({("a0", flu, "m", "w1"): "1129", ("a0", flu, "m", "w2"): "942", ("a3", flu, "m", "w1"): "0"})
        cases = thl.read_cases(answer, 2026, PLACES)
        self.assertEqual(cases["flu"]["fi"], {(2026, 1): 1129, (2026, 2): 942})
        self.assertEqual(cases["flu"]["helsinki"], {(2026, 1): 0})

    def test_the_total_of_the_year_is_not_a_week(self):
        flu = thl.DISEASES["flu"][0]
        cases = thl.read_cases(register({("a0", flu, "m", "y"): "16681"}), 2026, PLACES)
        self.assertNotIn("fi", cases["flu"])

    def test_a_place_without_any_figure_is_left_out(self):
        # The register publishes tick-borne encephalitis only for the whole country.
        tbe = thl.DISEASES["tbe"][0]
        cases = thl.read_cases(register({("a0", tbe, "m", "w1"): "3"}), 2026, PLACES)
        self.assertEqual(list(cases["tbe"]), ["fi"])

    def test_the_wrong_year_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.read_cases(register({}), 2025, PLACES)

    def test_the_wrong_measure_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.read_cases(register({}, measure="Ilmaantuvuus"), 2026, PLACES)

    def test_a_disease_code_with_another_name_is_an_error(self):
        groups = [(code, "Tippuri" if label == "RSV" else label) for code, label in GROUPS]
        with self.assertRaises(SourceError):
            thl.read_cases(register({}, groups=groups), 2026, PLACES)


class RegisterSignOfLife(unittest.TestCase):
    FLU, CHLAMYDIA, GONORRHOEA = ("877719", "Influenssa"), ("877768", "Klamydia"), ("877812", "Tippuri")

    def test_the_steady_groups_and_all_groups_by_place_and_week(self):
        # Two of the steady groups are in this answer; they are judged without the others.
        cells = {("a0", "877719", "m", "w1"): "1129", ("a0", "877768", "m", "w1"): "240", ("a0", "877812", "m", "w1"): "40",
                 ("a0", "877768", "m", "y"): "11452", ("a3", "877719", "m", "w2"): "70", ("a3", "877768", "m", "w2"): "9"}
        answer = register(cells, groups=[self.FLU, self.CHLAMYDIA, self.GONORRHOEA])
        steady, everything = thl.read_sign_of_life(answer, 2026, PLACES)
        self.assertEqual(steady["fi"], {(2026, 1): 280, (2026, 2): 0})
        self.assertEqual(everything["fi"], {(2026, 1): 1409, (2026, 2): 0})
        self.assertEqual(steady["helsinki"], {(2026, 1): 0, (2026, 2): 9})
        self.assertEqual(everything["helsinki"], {(2026, 1): 0, (2026, 2): 79})
        self.assertEqual(set(steady), {place["id"] for place in PLACES})

    def test_an_answer_without_any_steady_group_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.read_sign_of_life(register({}, groups=[self.FLU]), 2026, PLACES)


class Population(unittest.TestCase):
    def test_population_by_place(self):
        flu = thl.DISEASES["flu"][0]
        cells = {("a0", flu, "m", "w1"): "5652881", ("a0", flu, "m", "y"): "5652881", ("a4", flu, "m", "w2"): "30836"}
        heads = thl.read_population(register(cells, measure="Väestö", groups=GROUPS[:1]), 2026, PLACES)
        self.assertEqual(heads, {"fi": 5652881, "ahvenanmaa": 30836})


class Visits(unittest.TestCase):
    PROVIDERS = [
        ("p1", "Pohjanmaan hyvinvointialue/terveydenhuolto (90763)"),
        ("p2", "Etelä-Pohjanmaan hyvinvointialue/Kurikka (90283)"),
        ("p3", "Etelä-Pohjanmaan hyvinvointialueen Pegasos-järjestelmän käyttäjät (90764)"),
        ("p4", "Helsingin sosiaali-, terveys- ja pelastustoimi/terveydenhuolto (90152)"),
        ("p5", "Helsingin ja Uudenmaan sairaanhoitopiiri HUS (40426)"),
        ("p6", "Yksityinen Oy (1)"),
        ("p0", "Kaikki palveluntuottajat"),
    ]
    WEEKS = [("w1", "01"), ("w2", "02"), ("y", "2026")]

    def answer(self, cells, weeks=None, diagnosis="ICD10: J00-J06 Ylähengitysteiden akuutit infektiot", providers=None):
        return jsonstat(
            [("palveluntuottaja", providers or self.PROVIDERS), ("sairaus", [("d", diagnosis)]),
             ("viikko", weeks or self.WEEKS)],
            {(p, "d", w): cell for (p, w), cell in cells.items()},
        )

    def test_only_providers_that_carry_the_name_of_an_area(self):
        # The private chain, the hospital district and the national total are left out.
        cells = {(p, w): n for w in ("w1", "w2") for p, n in
                 {"p1": "7", "p2": "10", "p3": "20", "p4": "900", "p5": "50", "p6": "500", "p0": "1487"}.items()}
        visits = thl.read_visits(self.answer(cells), 2026, "J00-J06", PLACES)
        self.assertEqual(visits, {
            label: {(2026, 1): n, (2026, 2): n}
            for (_, label), n in zip(self.PROVIDERS, (7, 10, 20, 900))
        })

    def test_the_area_of_a_provider(self):
        found = [thl.area_of(label, PLACES) for _, label in self.PROVIDERS]
        self.assertEqual(found, ["pohjanmaa", "etelapohjanmaa", "etelapohjanmaa", "helsinki", None, None, None])

    def test_a_provider_is_known_by_its_number(self):
        self.assertEqual(thl.provider_number("Etelä-Pohjanmaan hyvinvointialue/Kurikka (90283)"), "90283")
        self.assertEqual(thl.provider_number("Lapin hyvinvointialue/Kemi (Meri-Lappi) (90232)"), "90232")
        self.assertEqual(thl.provider_number("Kainuun hyvinvointialue"), "Kainuun hyvinvointialue")

    def test_a_hidden_cell_is_not_a_figure(self):
        # Counts under five are left empty by THL.
        visits = thl.read_visits(self.answer({("p2", "w2"): "10"}), 2026, "J00-J06", PLACES)
        self.assertEqual(visits, {"Etelä-Pohjanmaan hyvinvointialue/Kurikka (90283)": {(2026, 2): 10}})

    def test_an_answer_without_any_area_is_an_error(self):
        # If THL renames its rows, the country must not turn into zero.
        nameless = [("p1", "Terveydenhuolto (90763)"), ("p6", "Yksityinen Oy (1)"), ("p0", "Kaikki palveluntuottajat")]
        cells = {(p, "w1"): "500" for p, _ in nameless}
        with self.assertRaises(SourceError):
            thl.read_visits(self.answer(cells, providers=nameless), 2026, "J00-J06", PLACES)

    def test_areas_without_any_figure_are_no_error(self):
        # In the first weeks of a year no health centre has five visits for a rare diagnosis yet.
        self.assertEqual(thl.read_visits(self.answer({}), 2026, "J00-J06", PLACES), {})
        only_others = self.answer({("p6", "w1"): "500", ("p0", "w1"): "500"})
        self.assertEqual(thl.read_visits(only_others, 2026, "J00-J06", PLACES), {})

    def test_the_wrong_diagnosis_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.read_visits(self.answer({}, diagnosis="ICD10: J09 Influenssa"), 2026, "J00-J06", PLACES)

    def test_the_wrong_year_or_no_weeks_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.read_visits(self.answer({}), 2025, "J00-J06", PLACES)
        with self.assertRaises(SourceError):
            thl.read_visits(self.answer({}, weeks=[("m1", "Tammikuu 2026"), ("y", "2026")]), 2026, "J00-J06", PLACES)


class YearIds(unittest.TestCase):
    TEXT = """thl.pivot.loadDimensions(
    [
    {"id": "hva", "label": "Alue", "children": [{"sid": 841988, "label": "Kaikki hyvinvointialueet", "children": []}]},
    {"id": "yearweek", "label": "Aika", "children": [{"sid": 1195579, "label": "Kaikki viikot", "children": [
      {"sid": 1154810, "label": "Vuosi 2026", "children": [{"sid": 1209207, "label": "Vuosi 2026 Viikko 01", "children": []}]},
      {"sid": 1300000, "label": "Vuosi 2027", "children": [{"sid": 1300001, "label": "Vuosi 2027 Viikko 01", "children": []}]}
    ]}]}
    ]
    );
    """

    def test_ids_of_the_years(self):
        self.assertEqual(thl.year_ids(self.TEXT, "yearweek"), {2026: "1154810", 2027: "1300000"})

    def test_years_without_a_word_before_them(self):
        self.assertEqual(thl.year_ids(self.TEXT.replace("Vuosi ", ""), "yearweek"), {2026: "1154810", 2027: "1300000"})

    def test_a_year_without_any_week_yet_is_left_out(self):
        text = self.TEXT.replace('[{"sid": 1300001, "label": "Vuosi 2027 Viikko 01", "children": []}]', "[]")
        self.assertEqual(thl.year_ids(text, "yearweek"), {2026: "1154810"})

    def test_a_missing_dimension_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.year_ids(self.TEXT, "viikko")

    def test_the_years_to_fetch(self):
        ids = {year: str(year) for year in range(2018, 2027)}
        self.assertEqual(thl.live_years(ids, dt.date(2026, 12, 24)), (2026, 2025))
        # 1 January 2027 still belongs to week 53 of 2026.
        ids[2027] = "2027"
        self.assertEqual(thl.live_years(ids, dt.date(2027, 1, 1)), (2026, 2025))
        self.assertEqual(thl.live_years(ids, dt.date(2027, 1, 5)), (2027, 2026))

    def test_a_new_year_that_the_cube_does_not_know_yet(self):
        ids = {year: str(year) for year in range(2018, 2027)}
        self.assertEqual(thl.live_years(ids, dt.date(2027, 1, 5)), (2026, 2025))


class UpdateDate(unittest.TestCase):
    def test_the_date_on_the_page(self):
        page = '<a href="x">CC BY 4.0</a>. Tiedot päivitetty 23.12.2026\n </div>'
        self.assertEqual(thl.update_date(page), dt.date(2026, 12, 23))

    def test_a_date_inside_a_tag(self):
        self.assertEqual(thl.update_date("Tiedot päivitetty&nbsp;<b>5.1.2027</b>"), dt.date(2027, 1, 5))

    def test_a_page_without_the_date_is_an_error(self):
        with self.assertRaises(SourceError):
            thl.update_date("<html>Huoltokatko</html>")


class Addresses(unittest.TestCase):
    def test_every_dimension_is_pinned_to_a_member(self):
        url = thl.facts_url(thl.REGISTER, ("hva", 841988), [("nidrreportgroup", 878152), ("measure", 877837), ("yearweek", "1154810")])
        self.assertEqual(
            url,
            "https://sampo.thl.fi/pivot/prod/fi/ttr/casesweek/fact_ttr_casesweek.json"
            "?row=hva-841988&column=nidrreportgroup-878152&column=measure-877837&column=yearweek-1154810",
        )
        self.assertNotIn("filter=", url)


if __name__ == "__main__":
    unittest.main()
