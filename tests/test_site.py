"""The page in a real browser, fed with made-up data that follows DESIGN.md.

Needs Playwright and its Chromium; without them the whole file is skipped.
Serves the site folder on a free port for as long as the tests run.
"""

import contextlib
import functools
import http.server
import io
import pathlib
import re
import threading
import unittest
from unittest import mock

from PIL import Image

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

import helpers  # noqa: F401  (puts the folders on the path)
import site_samples

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
PHONE = {"width": 360, "height": 740}
MORNING = "2026-12-24T09:00:00+02:00"


def contrast(*colours):
    """Of two colours written as rgb(…)."""
    def light(colour):
        parts = [int(n) / 255 for n in re.findall(r"\d+", colour)[:3]]
        return sum(share * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                   for share, v in zip((0.2126, 0.7152, 0.0722), parts))
    low, high = sorted(map(light, colours))
    return (high + 0.05) / (low + 0.05)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *arguments):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, address):
        pass    # a page that closes in the middle of a download is no fault


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        try:
            cls.browser = cls.playwright.chromium.launch()
        except Error as error:
            raise unittest.SkipTest("Playwright has no browser here") from error
        cls.addClassCleanup(cls.browser.close)
        cls.server = Server(
            ("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE)))
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.address = "http://127.0.0.1:%d/" % cls.server.server_address[1]
        cls.latest = site_samples.latest()
        cls.series = site_samples.series()

    @contextlib.contextmanager
    def open(self, query="", latest=None, series=None, size=PHONE, now=MORNING, status=200, page="index.html",
             held=None, holds="helps.json", ready=".pin", **device):
        """The page, ready to use. Fails the test if the browser reports a script error.

        With a list in `held` the request for the file `holds` waits there until the test lets it go.
        `ready` is what the front page is waited to show. The rest are settings of the browser.
        """
        context = self.browser.new_context(viewport=size, locale="fi-FI", timezone_id="Europe/Helsinki",
                                           reduced_motion="reduce", **device)
        context.set_default_timeout(20000)
        view = context.new_page()
        problems, outside = [], []
        view.on("pageerror", lambda error: problems.append(str(error)))
        view.on("console", lambda message: problems.append(message.text) if message.type == "error" and status == 200 else None)
        view.on("request", lambda request: None if request.url.startswith(self.address) else outside.append(request.url))
        view.clock.set_fixed_time(now)
        view.route("**/data/latest.json", lambda route: route.fulfill(status=status, json=latest or self.latest))
        view.route("**/data/series.json", lambda route: route.fulfill(json=series or self.series))
        if held is not None:
            view.route("**/data/" + holds, lambda route: held.append(route))
        view.goto(self.address + page + query)
        if page == "index.html" and status == 200:
            view.wait_for_selector(ready)
        try:
            yield view
            self.assertEqual(problems, [], "script errors")
            self.assertEqual(outside, [], "requests to other hosts")
        finally:
            for route in held or ():
                with contextlib.suppress(Error):            # the test may have let it go already
                    route.abort()
            context.close()

    def assert_fits(self, view):
        wide = view.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        self.assertLessEqual(wide[0], wide[1], "the page is wider than the screen")

    # ---- the front page ----

    def test_top_shows_level_direction_and_people(self):
        with self.open() as view:
            self.assertEqual(view.inner_text("#place-name"), "Koko Suomi")
            self.assertIn("Erittäin paljon", view.inner_text("#now-word"))
            self.assertEqual(view.inner_text("#now-word .worst"), "Korona")
            self.assertEqual(view.inner_text("#now-word .vh"), "Koko Suomi, Korona: erittäin paljon, nousee")
            self.assertEqual(view.get_attribute("body", "data-sky"), "4")
            self.assertTrue(view.get_attribute("#now-icon img", "src").endswith("11.svg"))
            self.assertEqual(view.locator("#now-arrow svg").count(), 1)
            self.assertEqual(view.locator("#people svg").count(), 20)
            self.assertEqual(view.locator("#people .ill").count(), 1)
            self.assertEqual(view.locator("#people .maybe").count(), 2)
            self.assertEqual(view.inner_text("#when"), "Viikko 51, 14.–20.12.")
            self.assertEqual(view.locator("#now .scale").count(), 0, "the word tells the level")
            disc = "one => [getComputedStyle(one).backgroundColor, getComputedStyle(one).backgroundImage]"
            self.assertEqual(view.locator("#now-arrow").evaluate(disc), ["rgba(0, 0, 0, 0)", "none"], "the arrow is no button")

    def test_two_lines_under_the_people_tell_what_they_have_and_whose_estimate_it_is(self):
        """Under the name of a disease the figures could be taken for people with that disease."""
        for query, first, second, marks in (
                ("", "1–3 / 20 sairaana nyt", "jokin hengitystieinfektio, arvio", 0),
                ("?alue=ahvenanmaa", "1–3 / 20 sairaana nyt", "jokin hengitystieinfektio, koko Suomen arvio", 1),
                ("?lang=en", "1–3 in 20 ill now", "any respiratory infection, estimate", 0),
                ("?lang=en&alue=ahvenanmaa", "1–3 in 20 ill now", "any respiratory infection, estimate for all of Finland", 1)):
            with self.subTest(query), self.open(query) as view:
                self.assertEqual(view.inner_text("#people-text").split("\n"), [first, second])
                self.assertEqual(view.locator("#people-text .borrowed-mark").count(), marks)

    def test_four_tiles_in_order_with_text_for_a_screen_reader(self):
        with self.open() as view:
            tiles = view.locator(".tile")
            self.assertEqual([tiles.nth(i).get_attribute("data-disease") for i in range(tiles.count())],
                             ["flu", "covid", "rsv", "colds"])
            self.assertEqual([tiles.nth(i).get_attribute("aria-label") for i in range(4)],
                             ["Influenssa: kohtalaisesti, nousee nopeasti", "Korona: erittäin paljon, nousee",
                              "RSV: rauhallista, nousee nopeasti", "Flunssa: vähän, ennallaan"])
            steps = "all => all.map(one => [one.querySelectorAll('.scale i').length, one.querySelectorAll('.scale .on').length])"
            self.assertEqual(tiles.evaluate_all(steps), [[5, 3], [5, 5], [5, 1], [5, 2]])
            self.assertEqual({row[0] for row in view.locator(".season-item").evaluate_all(steps)}, {5})

    def test_fog_and_national_figure(self):
        with self.open("?alue=ahvenanmaa") as view:
            colds, covid = view.locator("[data-disease=colds]").first, view.locator("[data-disease=covid]").first
            self.assertEqual(colds.get_attribute("aria-label"), "Flunssa: ei mittaustietoa")
            self.assertEqual(covid.get_attribute("aria-label"), "Korona: erittäin paljon, nousee, koko maan tieto")
            self.assertEqual(covid.inner_text(), "Korona")
            self.assertEqual(covid.locator(".borrowed-mark").count(), 1)

    def test_fog_is_told_in_words_in_place_of_the_bars_and_the_arrow(self):
        """On a tile and in the row of a seasonal disease. A dash could be read as "none around"."""
        for query, tile, row in (("", "Flunssa\nEi tietoa", "Myyräkuume\nEi tietoa"), ("&lang=en", "Colds\nNo data", "Mole fever\nNo data")):
            for place, name, text in (("ahvenanmaa", "colds", tile), ("helsinki", "puumala", row)):
                with self.subTest(text), self.open("?alue=" + place + query) as view:
                    fog = view.locator("[data-disease=%s]" % name)
                    self.assertEqual(fog.inner_text().replace("\u00ad", ""), text)
                    self.assertEqual(fog.locator(".scale, .no-way").count(), 0)
                    words = fog.locator(".no-data").evaluate("one => [getComputedStyle(one).color, getComputedStyle(one).opacity]")
                    self.assertEqual(words, [fog.evaluate("one => getComputedStyle(one).color"), "1"])

    def test_tile_in_fog_is_as_high_as_the_others_and_its_name_is_level_with_theirs(self):
        for width in (320, 390, 768, 1280):
            with self.subTest(width), self.open("?alue=ahvenanmaa", size={"width": width, "height": 800}) as view:
                for part in (".tile", ".tile-name"):
                    boxes = view.locator(part).evaluate_all("all => all.map(one => one.getBoundingClientRect()).map(b => [b.top, b.bottom])")
                    self.assertEqual(len(boxes), 4)
                    for edge in zip(*boxes):
                        self.assertLess(max(edge) - min(edge), 0.6, part)

    def test_big_icon_of_an_area_is_the_worst_tile_and_marks_a_national_figure(self):
        """On the "all" map the icon is hollow only when national figures alone explain the level."""
        for flu, text, hollow in ((3, "Kainuu, Korona koko Suomessa: erittäin paljon, nousee", 1),
                                  (4, "Kainuu, Influenssa, Korona koko Suomessa: erittäin paljon, nousee", 0)):
            latest = site_samples.latest(force={
                "kainuu": dict(levels=(flu, 4, 0, 1), directions=(-1, 1, 0, 0), borrowed=("covid",))})
            with self.subTest(text), self.open("?alue=kainuu", latest=latest) as view:
                self.assertEqual(view.inner_text("#now-word .vh"), text)
                self.assertEqual(view.get_attribute("body", "data-sky"), "4")
                self.assertEqual(view.locator("#now-word .worst .borrowed-mark").count(), 1)
                self.assertEqual(view.locator("#now-word .worst span:has(> .borrowed-mark)").inner_text(), "Korona koko Suomessa")
                view.check("input[name=layer][value=all]", force=True)
                self.assertEqual(view.locator(".pin.borrowed[data-place=kainuu]").count(), hollow)

    def test_national_figure_is_named_in_words_and_after_the_figures_of_the_area(self):
        """Last, so that the words do not seem to cover a neighbour. "All" would hide that one of the four is not the area's own."""
        def names(**of_kainuu):
            return site_samples.latest(force={"kainuu": dict(directions=(0, 1, 0, 0), **of_kainuu)})
        three, four = names(levels=(4, 4, 0, 4), borrowed=("covid",)), names(levels=(4, 4, 4, 4), borrowed=("covid",))
        for latest, query, listed, ending in (
                (three, "", ["Influenssa", "Flunssa", "Korona koko Suomessa"], ": erittäin paljon, nousee"),
                (three, "&lang=en", ["Flu", "Colds", "Covid across Finland"], ": very high, rising"),
                (four, "", ["Influenssa", "RSV", "Flunssa", "Korona koko Suomessa"], ": erittäin paljon, nousee"),
                (names(levels=(4, 4, 4, 4)), "", ["Kaikki"], ": erittäin paljon, nousee")):
            with self.subTest(listed), self.open("?alue=kainuu" + query, latest=latest) as view:
                text = ", ".join(["Kainuu"] + listed) + ending
                self.assertEqual(view.locator("#now-word .worst > span").all_inner_texts(), listed)
                self.assertEqual(view.inner_text("#now-word .vh"), text)
                view.check("input[name=layer][value=all]", force=True)
                self.assertEqual(view.inner_text(".reading .names"), ", ".join(listed))
                self.assertEqual(view.get_attribute(".pin[data-place=kainuu]", "aria-label"), text)
                view.select_option("#place", "fi")
                view.select_option("#place", "kainuu")
                self.assertEqual(view.text_content("#say"), text)

    def test_calm_that_rests_on_a_national_figure_alone_is_told_as_one(self):
        """In calm no disease is named, so the text for screen readers tells at its end whose figure it is."""
        latest = site_samples.latest(force={"kainuu": dict(levels=(None, 0, None, None), borrowed=("covid",))})
        text = "Kainuu: rauhallista, nousee, koko maan tieto"
        with self.open("?alue=kainuu", latest=latest) as view:
            self.assertEqual(view.inner_text("#now-word .vh"), text)
            view.check("input[name=layer][value=all]", force=True)
            self.assertEqual(view.get_attribute(".pin[data-place=kainuu]", "aria-label"), text)
            view.select_option("#place", "fi")
            view.select_option("#place", "kainuu")
            self.assertEqual(view.text_content("#say"), text)

    def test_no_dot_is_left_at_the_end_of_a_row_of_diseases(self):
        latest = site_samples.latest(force={"kainuu": dict(levels=(4, 4, 0, 4), borrowed=("covid",))})
        for width, dots in ((390, [True, False]), (768, [True, True])):
            with self.subTest(width), self.open("?alue=kainuu", latest=latest, size={"width": width, "height": 800}) as view:
                wide = view.locator("#now-word .worst i").evaluate_all("all => all.map(one => one.getBoundingClientRect().width)")
                self.assertEqual([one > 8 for one in wide], dots)
                self.assertEqual([one == 0 for one in wide], [not dot for dot in dots])

    def test_no_people_without_an_estimate(self):
        latest = site_samples.latest()
        latest["now"]["fi"]["ill20"] = None
        with self.open(latest=latest) as view:
            self.assertFalse(view.is_visible("#people"))
            self.assertFalse(view.is_visible("#people-text"))

    def test_date_covers_the_weeks_of_all_tiles(self):
        latest = site_samples.latest()
        latest["now"]["fi"]["flu"]["week"] = "2027-W01"
        with self.open("?lang=en", latest=latest) as view:
            self.assertEqual(view.inner_text("#when").replace("\u00a0", " "), "Weeks 51–1, 14 Dec – 10 Jan")

    def test_date_leaves_out_a_tile_in_fog(self):
        """It holds the week of its last measurement, but nothing on the page rests on that week."""
        latest = site_samples.latest()
        latest["now"]["fi"]["colds"] = {**site_samples.tile("colds", None, None), "week": "2026-W45"}
        with self.open(latest=latest) as view:
            self.assertEqual(view.inner_text("#when"), "Viikko 51, 14.–20.12.")

    def test_past_weeks(self):
        with self.open() as view:
            self.assertEqual(view.locator("#strip img").count(), 10)
            self.assertEqual(view.get_attribute("#strip li:last-child img", "alt"), "Viikko 51: erittäin paljon")
            self.assertEqual(view.inner_text("#weeks-title"), "Viime viikot, kaikki taudit")

    def test_diseases_in_season_and_quick_tests(self):
        with self.open() as view:
            self.assertEqual(view.locator(".season-item").count(), 2)
            self.assertEqual(view.locator(".parts .part").count(), 4)
            self.assertEqual(view.inner_text("#quick-title"), "Positiiviset pikatestit nyt", "the shares are of the positive tests")
        with self.open("?lang=en", latest=site_samples.latest(season=())) as view:
            self.assertFalse(view.is_visible("#season"))
            self.assertEqual(view.inner_text("#quick-title"), "Positive quick tests now")

    def test_every_sky(self):
        levels = ("0", "1", "2", "3", "4", "f")
        for (name, latest), level in zip(site_samples.skies().items(), levels):
            with self.subTest(name), self.open(latest=latest) as view:
                self.assertEqual(view.get_attribute("body", "data-sky"), level)
                self.assert_fits(view)
                (text, opacity), *skies = view.evaluate("""() => {
                    const line = getComputedStyle(document.querySelector('#people-text').lastElementChild), body = getComputedStyle(document.body);
                    return [[line.color, line.opacity], body.getPropertyValue('--a'), body.getPropertyValue('--b')]; }""")
                self.assertEqual(opacity, "1")
                self.assertGreaterEqual(min(contrast(text, one) for one in skies), 4.5, "the small line under the people")

    # ---- the map ----

    def test_map_has_every_area_and_no_overlap(self):
        for width in (360, 320, 1440):
            with self.subTest(width), self.open(size={"width": width, "height": 800}) as view:
                pins = view.evaluate("""[...document.querySelectorAll('.pin')].map(p => {
                    const b = p.getBoundingClientRect(); return [p.dataset.place, b.x + b.width / 2, b.y + b.height / 2, b.width]; })""")
                self.assertEqual({p[0] for p in pins}, {p["id"] for p in site_samples.PLACES} - {"fi"})
                self.assertGreaterEqual(min(p[3] for p in pins), 26)
                for i, one in enumerate(pins):
                    for other in pins[i + 1:]:
                        apart = ((one[1] - other[1]) ** 2 + (one[2] - other[2]) ** 2) ** 0.5
                        self.assertGreater(apart, one[3], "%s and %s overlap" % (one[0], other[0]))

    def test_map_opens_on_the_highest_of_flu_rsv_and_colds(self):
        chosen = "input[name=layer]:checked"
        with self.open() as view:
            self.assertEqual(view.locator("input[name=layer]").evaluate_all("all => all.map(one => one.value)"),
                             ["flu", "covid", "rsv", "colds", "all"])
            self.assertEqual(view.get_attribute(chosen, "value"), "flu")
        for levels, first in (((1, 4, 2, 2), "rsv"), ((1, 4, 1, 3), "colds"), ((2, 4, 2, 2), "flu"), ((None, 4, 0, None), "rsv")):
            latest = site_samples.latest(force={"fi": {"levels": levels}})
            with self.subTest(levels), self.open(latest=latest) as view:
                self.assertEqual(view.get_attribute(chosen, "value"), first)

    def test_covid_map_has_icons_only_where_it_is_measured(self):
        now = self.latest["now"]
        measured = {name for name in now if name != "fi" and now[name]["covid"]["from"] == "own"}
        self.assertTrue(0 < len(measured) < 23)
        with self.open("?alue=kymenlaakso") as view:
            shown = "all => all.filter(one => one.offsetParent).map(one => one.dataset.place)"
            view.check("input[name=layer][value=covid]", force=True)
            self.assertEqual(set(view.locator(".pin").evaluate_all(shown)), measured)
            faint = view.locator(".land .faint").evaluate_all("all => all.map(one => one.dataset.place)")
            self.assertEqual(set(faint), set(now) - measured - {"fi"})
            self.assertIn("Koko maan tieto", view.inner_text(".reading"))
            view.check("input[name=layer][value=all]", force=True)
            self.assertEqual(len(view.locator(".pin").evaluate_all(shown)), 23)

    def test_map_layer_and_choice(self):
        with self.open() as view:
            pin = view.locator(".pin[data-place=kymenlaakso]")
            level = self.latest["now"]["kymenlaakso"]["colds"]["level"]
            view.check("input[name=layer][value=colds]", force=True)
            self.assertIn("s%d" % level, pin.get_attribute("class").split())
            pin.click()
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")
            self.assertEqual(pin.get_attribute("aria-pressed"), "true")
            self.assertEqual(view.inner_text(".reading b"), "Kymenlaakso")
            view.keyboard.press("ArrowUp")
            self.assertNotEqual(view.evaluate("document.activeElement.dataset.place"), "kymenlaakso")

    def test_reading_in_the_corner_of_the_map_stands_clear_of_the_land(self):
        """Also with the longest line of names: all four diseases, one of them with a national figure."""
        latest = site_samples.latest(force={"kainuu": dict(levels=(4, 4, 4, 4), directions=(2, 2, 2, 2), borrowed=("covid",))})
        for width in (320, 390, 1280):
            with self.subTest(width), self.open("?alue=kainuu", latest=latest, size={"width": width, "height": 800}) as view:
                view.check("input[name=layer][value=all]", force=True)
                covered = view.evaluate("""() => {
                    const svg = document.querySelector('.map > svg'), land = [...svg.querySelectorAll('.land path')], back = svg.getScreenCTM().inverse();
                    return [...document.querySelectorAll('.reading b, .reading .level, .reading .names > *')].filter(one => {
                        const box = one.getBoundingClientRect();
                        for (let x = box.left; x <= box.right; x += 3) for (let y = box.top + 2; y <= box.bottom - 2; y += 3) {
                            const point = new DOMPoint(x, y).matrixTransform(back);
                            if (land.some(path => path.isPointInFill(point))) return true;
                        }
                        return false; }).map(one => one.textContent); }""")
                self.assertEqual(covered, [])

    # ---- the sheet ----

    def test_sheet(self):
        with self.open() as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            sheet = view.locator(".sheet")
            self.assertEqual(view.inner_text(".sheet-title"), "Influenssa")
            self.assertEqual(view.inner_text(".sheet-level"), "Kohtalaisesti")
            self.assertEqual(view.get_attribute(".sheet-level svg", "aria-label"), "nousee nopeasti")
            self.assertEqual(self.sentence(view), "72 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2018)")
            self.assertEqual(sheet.locator(".this-season").count(), 1)
            self.assertGreaterEqual(sheet.locator(".old-season").count(), 5)
            view.wait_for_selector(".sheet .help-list li")
            self.assertGreaterEqual(sheet.locator(".help-list li").count(), 3)
            self.assertTrue(sheet.locator(".source a").first.get_attribute("href").startswith("https://sampo.thl.fi/"))
            self.assertEqual(sheet.locator(".figures dd").all_inner_texts(), ["740", "13,5"])
            self.assertEqual(sheet.locator(".figures dt").first.inner_text(), "todettua tapausta viikossa")

            view.focus(".plot")
            view.keyboard.press("ArrowLeft")
            self.assertIn("Viikko 51", view.inner_text(".tip"))
            view.click(".numbers summary")
            view.wait_for_selector(".numbers tbody tr")         # the table is built a moment after the click
            self.assertEqual(sheet.locator(".numbers tbody th").all_inner_texts(), [str(w) for w in (*range(27, 54), *range(1, 27))])

            view.keyboard.press("Escape")
            view.keyboard.press("Escape")
            view.wait_for_selector(".sheet", state="hidden")
            self.assertEqual(view.evaluate("document.activeElement.dataset.disease"), "flu")

    def test_help_list_reaches_a_sheet_that_opened_before_it(self):
        held = []
        with self.open(held=held) as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            self.assertEqual(view.locator(".help-list").count(), 0)
            held[0].continue_()
            view.wait_for_selector(".sheet .help-list li")
            self.assertEqual(view.locator(".help-list").count(), 1)
            self.assertTrue(view.evaluate("document.querySelector('.sheet-body').lastElementChild.matches('.source')"))

    def test_advice_links_follow_the_language(self):
        for query, names in (("", ["Mikä auttaa: Työterveyslaitos", "ECDC (englanniksi)"]), ("?lang=en", ["What helps: ECDC", "ECDC on masks"])):
            with self.subTest(query), self.open(query) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .help-list li")
                self.assertEqual(view.locator(".source a").all_inner_texts()[1:], names)

    def test_back_button_closes_the_sheet(self):
        with self.open("?alue=lappi") as view:
            view.click("[data-disease=colds]")
            view.wait_for_selector(".sheet[open]")
            view.go_back()
            view.wait_for_selector(".sheet", state="hidden")
            self.assertEqual(view.inner_text("#place-name"), "Lappi")

    def sentence(self, view):
        return view.inner_text(".sentence").replace("\u00a0", " ")

    def test_sentence_for_a_record_for_a_few_cases_and_for_none(self):
        latest = site_samples.latest()
        latest["now"]["fi"]["rsv"].update(level=1, pct=56, cases=0)         # none this week, some in the week before
        latest["now"]["fi"]["flu"].update(level=2, pct=82, cases=7)         # held down: 82 would be level 3 for flu
        latest["now"]["kainuu"]["rsv"].update(level=0, pct=0, cases=0)
        self.assert_sentences(latest, ("rsv", "flu", "covid"), {
            "": ("Vain muutamia tapauksia",) * 2 + ("Kahden viikon keskiarvo on nyt korkeampi kuin kertaakaan aiemmin (vuodesta 2025)",),
            "?lang=en": ("Only a few cases",) * 2 + ("The two-week average is now the highest on record (since 2025)",),
            "?alue=kainuu": ("Ei tapauksia kahteen viikkoon",),
            "?lang=en&alue=kainuu": ("No cases in two weeks",),
        })

    def test_sentence_in_fog_gives_no_reason_that_may_be_false(self):
        """The measurements may be fresh and still too few, or left out."""
        self.assert_sentences(self.latest, ("colds",), {
            "?alue=ahvenanmaa": ("Mittaukset eivät riitä tason arvioimiseen",),
            "?lang=en&alue=ahvenanmaa": ("Not enough measurements to give a level",),
        })

    def test_one_case_and_one_visit_in_the_singular(self):
        latest = site_samples.latest()
        for place, number in (("fi", 1), ("kainuu", 2)):
            latest["now"][place]["flu"]["cases"] = latest["now"][place]["colds"]["cases"] = number
        for query, labels in (("", ("todettu tapaus viikossa", "käynti viikossa")),
                              ("?alue=kainuu", ("todettua tapausta viikossa", "käyntiä viikossa")),
                              ("?lang=en", ("confirmed case a week", "visit a week")),
                              ("?lang=en&alue=kainuu", ("confirmed cases a week", "visits a week"))):
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name, label in zip(("flu", "colds"), labels):
                    view.click("[data-disease=%s]" % name)
                    self.assertEqual(view.locator(".figures dt").first.inner_text(), label)
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")

    def test_no_record_is_claimed_for_an_area(self):
        """An area is compared with the weeks of the whole country, not with its own."""
        latest = site_samples.latest(force={"lappi": dict(levels=(2, 1, 0, 4), record=("colds",))})
        latest["now"]["lappi"]["colds"]["pct"] = 100
        with self.open("?alue=lappi", latest=latest) as view:
            view.click("[data-disease=colds]")
            self.assertEqual(self.sentence(view), "Koko maassa 99 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2023)")

    def test_sentence_tells_when_the_weeks_are_those_of_the_whole_country(self):
        """For the own figures of an area. A national figure, also where it stands in for an area, is compared with its own past."""
        latest = site_samples.latest(force={"fi": dict(levels=(2, 1, 1, 0)), "kainuu": dict(levels=(2, 1, 1, 0), borrowed=("covid",))})
        for place in ("fi", "kainuu"):
            latest["now"][place]["colds"]["pct"] = 0
            latest["season"][place]["puumala"].update(level=1, pct=66)
        covid = "58 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2025)"
        english = "58 of 100 weeks have been calmer than this (since 2025)"
        self.assert_sentences(latest, ("flu", "covid", "colds", "puumala"), {
            "": ("72 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2018)", covid,
                 "Nyt yhtä vähän kuin hiljaisimpina viikkoina (vuodesta 2023)",
                 "66 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2018)"),
            "?alue=kainuu": ("Koko maassa 72 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2018)", covid,
                             "Nyt yhtä vähän kuin koko maan hiljaisimpina viikkoina (vuodesta 2023)",
                             "Koko maassa 66 viikkoa sadasta on ollut tätä rauhallisempia (vuodesta 2018)"),
            "?lang=en": ("72 of 100 weeks have been calmer than this (since 2018)", english,
                         "As little now as in the quietest weeks (since 2023)",
                         "66 of 100 weeks have been calmer than this (since 2018)"),
            "?lang=en&alue=kainuu": ("72 of 100 weeks in the whole country have been calmer than this (since 2018)", english,
                                     "As little now as in the whole country's quietest weeks (since 2023)",
                                     "66 of 100 weeks in the whole country have been calmer than this (since 2018)"),
        })

    def test_sentence_for_one_week_and_for_less_than_one(self):
        latest = site_samples.latest()
        for place in ("fi", "kainuu"):
            latest["now"][place]["flu"].update(level=0, pct=1.9, cases=40)
            latest["now"][place]["rsv"].update(level=0, pct=0.9, cases=40)
        self.assert_sentences(latest, ("flu", "rsv"), {
            "": ("1 viikko sadasta on ollut tätä rauhallisempi (vuodesta 2018)",
                 "Nyt yhtä vähän kuin hiljaisimpina viikkoina (vuodesta 2018)"),
            "?alue=kainuu": ("Koko maassa 1 viikko sadasta on ollut tätä rauhallisempi (vuodesta 2018)",
                             "Nyt yhtä vähän kuin koko maan hiljaisimpina viikkoina (vuodesta 2018)"),
            "?lang=en": ("1 of 100 weeks has been calmer than this (since 2018)",
                         "As little now as in the quietest weeks (since 2018)"),
            "?lang=en&alue=kainuu": ("1 of 100 weeks in the whole country has been calmer than this (since 2018)",
                                     "As little now as in the whole country's quietest weeks (since 2018)"),
        })

    def assert_sentences(self, latest, names, said):
        """`said` is {query: the sentence of each of `names`}."""
        for query, texts in said.items():
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name, text in zip(names, texts):
                    view.click("[data-disease=%s]" % name)
                    self.assertEqual(self.sentence(view), text)
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")

    def test_national_chart_where_an_area_has_only_single_cases(self):
        """It shows the steps of the country as well, not those of the area."""
        few = {"fi": self.series["puumala"]["fi"], "kymenlaakso": {"2025": [[40, 0.5], [41, 0]], "2026": [[40, 0], [41, 1.5]]}}
        latest = site_samples.latest()
        latest["season"]["fi"]["puumala"]["edges"] = [1, 2, 3, 9000]                 # the last one is far above the chart
        latest["season"]["kymenlaakso"]["puumala"]["edges"] = [6000, 7000, 8000, 9000]
        for places, notes, bands in ((few, 1, 4), (self.series["puumala"], 0, 1)):
            with self.subTest(notes), self.open("?alue=kymenlaakso", latest, {**self.series, "puumala": places}) as view:
                view.click("[data-disease=puumala]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".chart-place .borrowed-note").count(), notes)
                self.assertEqual(view.locator(".plot .band").count(), bands)

    def test_figure_of_a_seasonal_disease_is_the_one_of_the_area(self):
        """Also under the chart of the whole country, which an area with only single cases gets. In fog there is no figure."""
        seasons = {"fi": {"2026": [[50, 2], [51, 3.7]]}, "kymenlaakso": {"2026": [[50, 0], [51, 1.5]]}, "helsinki": {"2026": [[50, 0], [51, 0.4]]}}
        for place, figures in (("fi", ["3,70"]), ("kymenlaakso", ["1,50"]), ("ahvenanmaa", ["3,70"]), ("helsinki", [])):
            with self.subTest(place), self.open("?alue=" + place, series={**self.series, "puumala": seasons}) as view:
                view.click("[data-disease=puumala]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".figures dd").all_inner_texts(), figures)
                self.assertEqual(view.locator(".figures-week").count(), len(figures))

    def test_weeks_of_the_chart_are_matched_by_their_number(self):
        """After a week 53 every week stands one place later in its season than in the other years."""
        def season(last, until):
            """Every mean is 10, but 20 in weeks 1 and 2."""
            return [[w, 30 if w == 1 else 10] for w in (*range(27, last + 1), *range(1, until + 1))]
        usual = {"52": ["10,0", "10,0"], "1": ["20,0", "20,0"], "2": ["20,0", "20,0"], "3": ["10,0", "10,0"]}
        for name, seasons, extra, before_new_year in (
                ("now", {"2025": season(52, 26), "2026": season(53, 3)}, ["10,0", "–"], ["Viikko 53", "10,0"]),
                ("once before", {"2020": season(53, 26), "2025": season(52, 3)}, ["–", "10,0"], ["Viikko 52", "10,0", "10,0"])):
            with self.subTest(name), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.click(".numbers summary")
                view.wait_for_selector(".numbers tbody tr")
                rows = view.locator(".numbers tbody tr").evaluate_all("all => all.map(row => [...row.cells].map(cell => cell.textContent))")
                self.assertEqual([row[0] for row in rows], [str(w) for w in (*range(27, 54), *range(1, 27))])
                self.assertEqual({week: numbers for week, *numbers in rows if week in ("52", "53", "1", "2", "3")}, {**usual, "53": extra})

                def reading():
                    return view.locator(".tip b, .tip strong").all_inner_texts()
                view.focus(".plot")
                view.keyboard.press("End")
                read = [reading()]
                for _ in range(3):
                    view.keyboard.press("ArrowLeft")
                    read.append(reading())
                self.assertEqual(read, [["Viikko 3", "10,0", "10,0"], ["Viikko 2", "20,0", "20,0"], ["Viikko 1", "20,0", "20,0"], before_new_year])
                plot = view.locator(".plot").bounding_box()
                view.mouse.move(plot["x"] + plot["width"] - 1, plot["y"] + 60)
                self.assertEqual(reading(), ["Viikko 26", "10,0"])

    def numbers(self, view, name):
        """Opens the sheet of a disease and its table: {week: this season's number}."""
        view.click("[data-disease=%s]" % name)
        view.click(".numbers summary")
        view.wait_for_selector(".numbers tbody tr")
        rows = view.locator(".numbers tbody tr").evaluate_all(
            "all => all.map(row => [row.cells[0].textContent, row.cells[1].textContent.replace(/\\u00a0/g, ' ')])")
        view.click(".sheet-close")
        view.wait_for_selector(".sheet", state="hidden")
        return {week: number for week, number in rows if number != "–"}

    def test_chart_draws_the_two_week_mean_that_the_level_rests_on(self):
        year = [[w, 10] for w in (*range(27, 53), *range(1, 26))]
        flu = {"2025": year + [[26, 30]], "2026": [[27, 50], [28, 50], [49, 10], [50, 20], [51, 40]]}
        for query, title, now, spoken in (
                ("", "Tapauksia viikossa / 100 000 asukasta, 2 viikon keskiarvo", "nyt", "Tämä kausi, vk 51: 30,0."),
                ("?lang=en", "Cases a week per 100 000 people, two-week average", "now", "This season, week 51: 30.0.")):
            with self.subTest(query), self.open(query, series={**self.series, "flu": {"fi": flu}, "puumala": {"fi": flu}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.inner_text(".chart-title").replace("\u00a0", " "), title)
                self.assertEqual(view.text_content(".plot .last"), now, "a figure here would differ from those below the chart")
                self.assertIn(spoken, view.get_attribute(".plot", "aria-label").replace("\u00a0", " "))
                view.focus(".plot")
                view.keyboard.press("Home")
                self.assertEqual(view.inner_text(".tip .is-now strong").replace(",", "."), "40.0")     # of weeks 26 and 27
                self.assertEqual(view.locator(".figures dd").last.inner_text().replace(",", "."), "13.5")
                view.keyboard.press("Escape")
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual(self.numbers(view, "flu")["28"].replace(",", "."), "50.0")
                view.click("[data-disease=puumala]")
                view.wait_for_selector(".sheet .figures dd")
                self.assertEqual(view.inner_text(".figures dd").replace(",", "."), "40.0", "the figure is of the latest week alone")

    def test_mean_passes_over_the_holidays_and_takes_the_later_of_two_samples(self):
        colds = {"2026": [[50, 100], [51, 200], [2, 400]]}
        covid = {"2026": [[48, 1000], [49, 3000], [49, 5000], [51, 6000]]}
        with self.open(series={**self.series, "colds": {"fi": colds}, "covid": {"fi": covid}}) as view:
            self.assertEqual(self.numbers(view, "colds"), {"51": "150", "2": "300"})
            self.assertEqual(self.numbers(view, "covid"), {"49": "4 000", "51": "5 500"})

    def test_chart_shows_the_five_steps_as_bands_behind_the_lines(self):
        seasons = {"2025": [[w, 120] for w in range(27, 53)], "2026": [[w, 5] for w in range(27, 50)] + [[50, 45], [51, 55]]}
        latest = site_samples.latest()
        latest["now"]["fi"]["flu"]["edges"] = [10, 20, 40, 80]
        with self.open(latest=latest, series={**self.series, "flu": {"fi": seasons}}) as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            zero, dot, behind, bands = view.evaluate("""() => {
                const svg = document.querySelector('.plot svg'), all = [...svg.children], bands = [...svg.querySelectorAll('.band')];
                return [+svg.querySelector('.base').getAttribute('y1'), +svg.querySelector('.dot').getAttribute('cy'),
                        all.indexOf(bands[bands.length - 1]) < all.findIndex(one => one.matches('path')),
                        bands.map(one => { const b = one.getBBox(); return [one.classList[1], b.y, b.y + b.height]; })]; }""")
            self.assertTrue(behind)
            self.assertEqual([band[0] for band in bands], ["s0", "s1", "s2", "s3", "s4"])
            unit = (zero - dot) / 50                                    # the last mean is 50
            for (name, top, bottom), start, end in zip(bands, (0, 10, 20, 40, 80), (10, 20, 40, 80, None)):
                with self.subTest(name):
                    self.assertAlmostEqual(bottom, zero - start * unit, delta=1)
                    self.assertAlmostEqual(top, zero - end * unit if end else 0, delta=1)

    def test_a_band_that_is_high_enough_carries_the_symbol_of_its_step(self):
        """At the edge of the chart, clear of the lines. The bands of steps 0 and 1 are too low for one here."""
        seasons = {"2025": [[w, 120] for w in (*range(27, 53), *range(1, 27))], "2026": [[w, 5] for w in range(27, 52)]}
        latest = site_samples.latest()
        latest["now"]["fi"]["flu"]["edges"] = [10, 20, 40, 80]
        for width in (390, 320):
            with self.subTest(width), self.open(latest=latest, series={**self.series, "flu": {"fi": seasons}},
                                                size={"width": width, "height": 800}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                symbols, bands, end = view.evaluate("""() => {
                    const box = one => { const b = one.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; };
                    const all = name => [...document.querySelectorAll('.plot ' + name)];
                    return [all('image').map(one => [one.getAttribute('href'), box(one)]), all('.band').map(box),
                            Math.max(...all('.old-season').map(one => box(one)[2]))]; }""")
                self.assertEqual([name for name, _ in symbols], ["icons/46.svg", "icons/10.svg", "icons/11.svg"])
                for (name, (left, top, right, bottom)), band in zip(symbols, bands[2:]):
                    self.assertGreater(left, end, name)
                    self.assertTrue(band[1] <= top and bottom <= band[3] and right <= band[2], name)

    def test_lines_and_names_of_the_chart_are_clear_on_every_band(self):
        """Text at least 4.5:1, this season's line at least 3:1, the earlier ones 2:1, without the white edge around them."""
        with self.open() as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            bands, marks = view.evaluate("""() => {
                const style = (name, key) => getComputedStyle(document.querySelector('.plot ' + name))[key];
                return [[...document.querySelectorAll('.plot .band')].map(one => getComputedStyle(one).fill),
                        {name: style('.name', 'fill'), last: style('.last', 'fill'), hair: style('.hair', 'stroke'),
                         now: style('.this-season', 'stroke'), old: style('.old-season', 'stroke')}]; }""")
            self.assertEqual(len(set(bands)), 5)
            for mark, least in (("name", 4.5), ("last", 4.5), ("hair", 3), ("now", 3), ("old", 2)):
                for band in bands:
                    with self.subTest(mark=mark, band=band):
                        self.assertGreaterEqual(contrast(marks[mark], band), least)

    def test_chart_without_steps_has_no_bands(self):
        """In fog there is no step to show, and an older file does not hold the edges. In fog the last point may be
        weeks old, so it carries its week and not the word "now"."""
        latest = site_samples.latest()
        latest["now"]["fi"]["colds"].update(level=None, pct=None, dir=None, edges=None)
        del latest["now"]["fi"]["flu"]["edges"]
        with self.open(latest=latest) as view:
            for name, word in (("colds", r"^vk\s\d+$"), ("flu", "^nyt$")):
                view.click("[data-disease=%s]" % name)
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual((view.locator(".plot .band").count(), view.locator(".plot .this-season").count()), (0, 1))
                self.assertRegex(view.text_content(".plot .last"), word)
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")

    def test_labels_of_the_chart_do_not_touch(self):
        one = {"2025": [[w, 10 * (w - 26)] for w in range(27, 53)], "2026": [[w, 10.4 * (w - 26)] for w in range(27, 52)]}
        with self.open(series={**self.series, "flu": {"fi": one}}) as view:
            view.click("[data-disease=flu]")
            self.assertEqual(view.locator(".plot .last").text_content(), "nyt")
            self.assertEqual(view.locator(".plot .name").count(), 0)
            view.click(".sheet-close")
            view.wait_for_selector(".sheet", state="hidden")
            view.click("[data-disease=rsv]")
            self.assertEqual(view.locator(".plot .name").count(), 1)

    def test_old_peak_under_the_line_of_this_season_has_no_name(self):
        """The name would seem to belong to the red line that covers the peak."""
        def hill(top, weeks):
            return [[w, top - 5 * abs(w - 40)] for w in weeks]
        for top, names in ((100, 0), (103, 0), (80, 1)):
            seasons = {"2025": hill(100, range(27, 53)), "2026": hill(top, range(27, 52))}
            with self.subTest(top), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".plot .name").count(), names)

    def test_old_name_does_not_stand_beside_the_dot_of_this_season(self):
        """There it would seem to name the dot. On a wider screen there is room for both."""
        year = (*range(27, 53), *range(1, 27))
        seasons = {"2025": [[w, 100 - 4 * abs(at - 32)] for at, w in enumerate(year)], "2026": [[w, 4.2 * (w - 26)] for w in range(27, 52)]}
        for width, names in ((320, 0), (390, 1)):
            with self.subTest(width), self.open(series={**self.series, "flu": {"fi": seasons}}, size={"width": width, "height": 800}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".plot .name").count(), names)

    def test_word_at_the_last_point_stands_clear_of_its_own_line(self):
        autumn, year = range(27, 52), (*range(27, 54), *range(1, 26))
        for name, points, place in (("rising", [[w, 10 * (w - 26)] for w in autumn], "left"),
                                    ("level", [[w, 0] for w in autumn], "right"),
                                    ("level to the edge", [[w, 0] for w in year], "above")):
            seasons = {"2025": [[w, 90] for w in range(27, 53)], "2026": points}
            with self.subTest(name), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                word, dot = view.evaluate("""['.plot .last', '.plot .dot'].map(name => {
                    const b = document.querySelector(name).getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; })""")
                found = "left" if word[1] < dot[0] else "right" if word[0] > dot[1] else "above" if word[3] <= dot[2] + 3 else "over"
                self.assertEqual(found, place)
                self.assertLessEqual(word[1], view.evaluate("document.querySelector('.plot svg').getBoundingClientRect().right"))

    # ---- language and place ----

    def test_language_switch(self):
        with self.open() as view:
            view.click("#language")
            self.assertEqual(view.get_attribute("html", "lang"), "en")
            self.assertEqual(view.title(), "Disease Weather")
            self.assertIn("Very high", view.inner_text("#now-word"))
            self.assertEqual(view.locator(".tile").first.get_attribute("aria-label"), "Flu: moderate, rising fast")
            self.assertIn("lang=en", view.url)
            view.goto(self.address)
            view.wait_for_selector(".pin")
            self.assertEqual(view.inner_text("#place-name"), "Finland", "the language is kept on the device")

    def test_place_choice_is_kept(self):
        with self.open() as view:
            self.assertEqual(view.locator("#place option").count(), 24)
            view.select_option("#place", "kymenlaakso")
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")
            self.assertIn("alue=kymenlaakso", view.url)
            view.goto(self.address)
            view.wait_for_selector(".pin")
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")

    def test_address_sets_language_and_place(self):
        with self.open("?lang=en&alue=lappi") as view:
            self.assertEqual(view.inner_text("#place-name"), "Lapland")
        for unknown in ("nowhere", "__proto__", "constructor"):
            with self.subTest(unknown), self.open("?alue=" + unknown) as view:
                self.assertEqual(view.inner_text("#place-name"), "Koko Suomi")

    def test_area_goes_along_to_the_about_page_and_back(self):
        """In the address: a shared link is not kept on the device, and a device may refuse to keep anything."""
        with self.open("?alue=lappi") as view:
            def there_and_back(link, after=lambda: None):
                view.evaluate("localStorage.clear()")
                view.click("#about")
                view.wait_for_selector("article")
                after()
                view.evaluate("localStorage.clear()")
                view.click(link)
                view.wait_for_selector(".pin")
                return view.inner_text("#place-name")
            self.assertEqual(there_and_back("#back"), "Lappi")
            view.select_option("#place", "pohjoissavo")
            self.assertEqual(there_and_back("#home"), "Pohjois-Savo")
            self.assertEqual(there_and_back("#back", after=lambda: view.click("#language")), "North Savo")
            view.click("#language")
            self.assertEqual(there_and_back("#back"), "Pohjois-Savo")
            view.select_option("#place", "fi")
            self.assertEqual(there_and_back("#back"), "Koko Suomi")

    def test_way_to_the_about_page_follows_the_language_before_the_data_are_here(self):
        with self.open("?lang=en&alue=lappi", held=[], holds="latest.json", ready="#place-name") as view:
            view.click("#language")
            self.assertEqual(view.get_attribute("#about", "href"), "tietoa.html?alue=lappi")

    # ---- what goes wrong ----

    def test_message_when_the_data_cannot_be_read(self):
        with self.open(status=404) as view:
            view.wait_for_selector("#failed:not([hidden])")
            self.assertIn("Tietoja ei saatu ladattua.", view.inner_text("#failed"))
            self.assertFalse(view.is_visible("#main"))

    def test_data_older_than_two_weeks_give_their_date_in_place_of_the_weather(self):
        """The builder has stopped by then, and the page would show an old sky as that of today."""
        for query, lines in (("?alue=lappi", ["Tiedot on päivitetty viimeksi 24.12.2026.", "Yritä uudelleen"]),
                             ("?lang=en", ["The data were last updated on 24\u00a0December\u00a02026.", "Try again"])):
            with self.subTest(query), self.open(query, now="2027-01-07T09:00:01+02:00", ready="#failed b") as view:
                self.assertEqual([line for line in view.inner_text("#failed").split("\n") if line], lines)
                self.assertFalse(view.is_visible("#main"))
        with self.open(now="2027-01-07T08:59:59+02:00") as view:
            self.assertFalse(view.is_visible("#failed"))

    def test_page_tells_that_the_data_are_on_their_way(self):
        for query, text, place in (("?alue=lappi", "Haetaan tietoja…", "Lappi"), ("?lang=en", "Loading…", "Finland")):
            held = []
            with self.subTest(query), self.open(query, held=held, holds="latest.json", ready="#place-name") as view:
                self.assertEqual(view.inner_text("#place-name"), text)
                self.assertEqual(view.locator("#place option").all_text_contents(), [text], "a screen reader finds it here")
                held[0].fulfill(json=self.latest)
                view.wait_for_selector(".pin")
                self.assertEqual(view.inner_text("#place-name"), place)

    def test_a_file_is_waited_for_20_seconds(self):
        def failure(view):
            return view.inner_text("#failed b") if view.is_visible("#failed") else ""

        def chart(view):
            return view.inner_text(".chart-place")

        for holds, ready, opens, seen, text in (
                ("latest.json", "#place-name", None, failure, "Tietoja ei saatu ladattua."),
                ("series.json", ".pin", "[data-disease=flu]", chart, "Kaaviota ei saatu ladattua."),
                ("map.json", ".tile", None, lambda view: str(view.is_visible("#map-card")), "False")):
            with self.subTest(holds), self.open(held=[], holds=holds, ready=ready) as view:
                if opens:
                    view.click(opens)
                before = seen(view)
                self.assertNotEqual(before, text)
                view.clock.fast_forward(19000)
                view.wait_for_timeout(200)
                self.assertEqual(seen(view), before)
                view.clock.fast_forward(1500)
                view.wait_for_timeout(200)
                self.assertEqual(seen(view), text)

    def test_without_javascript_the_message_stands_under_the_header(self):
        with self.open(java_script_enabled=False, ready=".noscript") as view:
            self.assertLess(view.locator(".noscript").bounding_box()["y"], 100)
            self.assertFalse(view.is_visible("#place-name"), "nothing is on its way")

    def test_note_on_old_sources(self):
        with self.open() as view:
            self.assertFalse(view.is_visible("#old"), "10 days is not yet old")
        with self.open(now="2026-12-25T09:00:00+02:00") as view:
            self.assertEqual(view.inner_text("#old"), "Yli 10 päivää vanhaa tietoa: jätevesi (14.12.)")

    # ---- the promises of the page ----

    def test_no_search_engines_and_nothing_wider_than_the_screen(self):
        for page in ("index.html", "tietoa.html"):
            for width in (320, 360, 768, 1440):
                for query in ("", "?lang=en&alue=keskipohjanmaa"):
                    with self.subTest(page=page, width=width, query=query):
                        with self.open(query, page=page, size={"width": width, "height": 800}) as view:
                            self.assertEqual(view.get_attribute("meta[name=robots]", "content"), "noindex, nofollow")
                            self.assert_fits(view)

    def test_double_text_size(self):
        with self.open() as view:
            view.evaluate("document.documentElement.style.fontSize = '200%'")
            self.assert_fits(view)

    def test_browser_does_not_darken_the_page(self):
        """Chrome on Android offers to darken light pages. The skies would lose their meaning, and some of the text would vanish."""
        darkening = self.playwright.chromium.launch(args=["--blink-settings=forceDarkModeEnabled=true"])
        self.addCleanup(darkening.close)

        def corner(view, spot):
            return min(Image.open(io.BytesIO(view.locator(spot).first.screenshot())).convert("RGB").getpixel((0, 0)))
        with mock.patch.object(self, "browser", darkening):
            for page, title in (("index.html", "#weeks-title"), ("tietoa.html", "article:visible h2")):
                with self.subTest(page), self.open(page=page, color_scheme="dark") as view:
                    self.assertGreater(corner(view, title), 230)
                    other = view.context.new_page()
                    other.set_content("<h2>A page that says nothing on the matter</h2>")
                    self.assertLess(corner(other, "h2"), 50, "this browser does darken")

    def test_high_contrast_keeps_what_only_a_colour_tells(self):
        """Windows replaces the colours of the page: those of the key to the quick tests, of the chosen layer and of the drawn dot."""
        latest = site_samples.latest(force={"fi": dict(levels=(4, 4, 0, 1))})
        with self.open(latest=latest, forced_colors="active") as view:
            def colours(name, key="backgroundColor"):
                return view.locator(name).evaluate_all("(all, key) => all.map(one => getComputedStyle(one)[key])", key)
            self.assertEqual(len(set(colours(".parts .part"))), 4)
            self.assertEqual(colours(".parts-key i"), colours(".parts .part"))
            self.assertNotEqual(colours(".worst i", "backgroundImage"), ["none"])
            self.assertEqual(colours(".worst i", "color"), colours(".worst > span", "color")[1:])
            for chosen in (0, 1):
                view.check(".layers input >> nth=%d" % chosen, force=True)
                found = colours(".layers label")
                self.assertEqual([found.count(one) == 1 for one in found], [i == chosen for i in range(5)])

    def test_large_enough_to_tap(self):
        with self.open() as view:
            small = view.evaluate("""[...document.querySelectorAll('button:not(.pin), a.top-link, .place, .layers label')]
                .filter(e => e.offsetParent).map(e => [e.id || e.className, e.getBoundingClientRect()])
                .filter(e => e[1].width < 43.9 || e[1].height < 43.9).map(e => e[0])""")
            self.assertEqual(small, [])

    def test_about_page_in_both_languages(self):
        with self.open(page="tietoa.html") as view:
            self.assertTrue(view.is_visible("article[lang=fi]"))
            self.assertFalse(view.is_visible("article[lang=en]"))
            self.assertIn("Yr/NRK", view.inner_text("article[lang=fi]"))
            for text in ("Kaavion vaaleat raidat ovat samat viisi tasoa", "kun tilanne ei ole rauhallinen",
                         "Palvelin (GitHub) voi kirjata laitteesi IP-osoitteen ja sivun osoitteen, siis myös alueen"):
                self.assertIn(text, view.inner_text("article[lang=fi]"))
            self.assertEqual(view.locator("article[lang=fi] a[href*='ili_hvakartta']").count(), 1, "THL's own levels of flu")
            view.click("#language")
            self.assertTrue(view.is_visible("article[lang=en]"))
            self.assertFalse(view.is_visible("article[lang=fi]"))
            for text in ("The pale bands in the chart are the same five levels", "unless all is calm",
                         "The server (GitHub) may record the IP address of your device and the address of the page, and so the area"):
                self.assertIn(text, view.inner_text("article[lang=en]"))
            self.assertEqual(view.locator("article[lang=en] .arrow-list svg").count(), 5)


if __name__ == "__main__":
    unittest.main()
