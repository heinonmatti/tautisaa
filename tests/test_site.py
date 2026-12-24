"""The page in a real browser, fed with made-up data that follows DESIGN.md.

Needs Playwright and its Chromium; without them the whole file is skipped.
Serves the site folder on a free port for as long as the tests run.
"""

import contextlib
import functools
import http.server
import pathlib
import re
import threading
import unittest

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

import helpers  # noqa: F401  (puts the folders on the path)
import site_samples

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
PHONE = {"width": 360, "height": 740}
MORNING = "2026-12-24T09:00:00+02:00"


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
    def open(self, query="", latest=None, series=None, size=PHONE, now=MORNING, status=200, page="index.html", held=None):
        """The page, ready to use. Fails the test if the browser reports a script error.

        With a list in `held` the request for helps.json waits there until the test lets it go.
        """
        context = self.browser.new_context(viewport=size, locale="fi-FI", timezone_id="Europe/Helsinki",
                                           reduced_motion="reduce")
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
            view.route("**/data/helps.json", lambda route: held.append(route))
        view.goto(self.address + page + query)
        if page == "index.html" and status == 200:
            view.wait_for_selector(".pin")
        try:
            yield view
            self.assertEqual(problems, [], "script errors")
            self.assertEqual(outside, [], "requests to other hosts")
        finally:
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
            self.assertEqual(view.inner_text("#people-text"), "1–3 / 20 sairastaa nyt (arvio)")
            self.assertEqual(view.inner_text("#when"), "Viikko 51, 14.–20.12.")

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
            self.assertEqual(colds.locator(".tile-arrow .no-way").count(), 1)
            self.assertEqual(covid.get_attribute("aria-label"), "Korona: erittäin paljon, nousee, koko maan tieto")
            self.assertEqual(covid.locator(".borrowed-mark").count(), 1)

    def test_big_icon_of_an_area_is_the_worst_tile_and_marks_a_national_figure(self):
        """On the "all" map the icon is hollow only when national figures alone explain the level."""
        for flu, text, hollow in ((3, "Kainuu, Korona: erittäin paljon, nousee, koko maan tieto", 1),
                                  (4, "Kainuu, Influenssa, Korona: erittäin paljon, nousee", 0)):
            latest = site_samples.latest(force={
                "kainuu": dict(levels=(flu, 4, 0, 1), directions=(-1, 1, 0, 0), borrowed=("covid",))})
            with self.subTest(text), self.open("?alue=kainuu", latest=latest) as view:
                self.assertEqual(view.inner_text("#now-word .vh"), text)
                self.assertEqual(view.get_attribute("body", "data-sky"), "4")
                self.assertEqual(view.locator("#now-word .worst .borrowed-mark").count(), 1)
                self.assertEqual(view.locator("#now-word .worst span:has(> .borrowed-mark)").inner_text(), "Korona")
                view.check("input[name=layer][value=all]", force=True)
                self.assertEqual(view.locator(".pin.borrowed[data-place=kainuu]").count(), hollow)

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

    def test_past_weeks(self):
        with self.open() as view:
            self.assertEqual(view.locator("#strip img").count(), 10)
            self.assertEqual(view.get_attribute("#strip li:last-child img", "alt"), "Viikko 51: erittäin paljon")

    def test_diseases_in_season_and_quick_tests(self):
        with self.open() as view:
            self.assertEqual(view.locator(".season-item").count(), 2)
            self.assertEqual(view.locator(".parts .part").count(), 4)
        with self.open(latest=site_samples.latest(season=())) as view:
            self.assertFalse(view.is_visible("#season"))

    def test_every_sky(self):
        levels = ("0", "1", "2", "3", "4", "f")
        for (name, latest), level in zip(site_samples.skies().items(), levels):
            with self.subTest(name), self.open(latest=latest) as view:
                self.assertEqual(view.get_attribute("body", "data-sky"), level)
                self.assert_fits(view)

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

    # ---- the sheet ----

    def test_sheet(self):
        with self.open() as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            sheet = view.locator(".sheet")
            self.assertEqual(view.inner_text(".sheet-title"), "Influenssa")
            self.assertEqual(self.sentence(view), "Nyt enemmän kuin 72 viikolla sadasta (vuodesta 2018)")
            self.assertEqual(sheet.locator(".this-season").count(), 1)
            self.assertGreaterEqual(sheet.locator(".old-season").count(), 5)
            view.wait_for_selector(".sheet .help-list li")
            self.assertGreaterEqual(sheet.locator(".help-list li").count(), 3)
            self.assertTrue(sheet.locator(".source a").first.get_attribute("href").startswith("https://sampo.thl.fi/"))
            self.assertEqual(sheet.locator(".figures dd").all_inner_texts(), ["740", "13,5"])

            view.focus(".plot")
            view.keyboard.press("ArrowLeft")
            self.assertIn("Viikko 51", view.inner_text(".tip"))
            view.click(".numbers summary")
            view.wait_for_selector(".numbers tbody tr")         # the table is built a moment after the click
            self.assertGreater(sheet.locator(".numbers tbody tr").count(), 40)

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
        for query, names in (("", ["Mikä auttaa: Työterveyslaitos", "ECDC (englanniksi)"]), ("?lang=en", ["What helps: ECDC"])):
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

    def test_sentence_for_a_record_and_for_a_few_cases(self):
        latest = site_samples.latest()
        latest["now"]["fi"]["rsv"].update(level=1, pct=56, cases=0)
        latest["now"]["fi"]["flu"].update(level=2, pct=82, cases=7)         # held down: 82 would be level 3 for flu
        with self.open(latest=latest) as view:
            for name, text in (("covid", "Kahden viikon keskiarvo on nyt korkein vuodesta 2025"),
                               ("rsv", "Vain muutamia tapauksia"), ("flu", "Vain muutamia tapauksia")):
                view.click("[data-disease=%s]" % name)
                self.assertEqual(self.sentence(view), text)
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")

    def test_no_record_is_claimed_for_an_area(self):
        """An area is compared with the weeks of the whole country, not with its own."""
        latest = site_samples.latest(force={"lappi": dict(levels=(2, 1, 0, 4), record=("colds",))})
        latest["now"]["lappi"]["colds"]["pct"] = 100
        with self.open("?alue=lappi", latest=latest) as view:
            view.click("[data-disease=colds]")
            self.assertEqual(self.sentence(view), "Nyt enemmän kuin 99 viikolla sadasta koko maassa (vuodesta 2023)")

    def test_sentence_tells_when_the_weeks_are_those_of_the_whole_country(self):
        """For the own figures of an area. A national figure, also where it stands in for an area, is compared with its own past.

        "Enemmän kuin koko maassa" must not stand together: at a glance it says that the area has more than the country.
        """
        latest = site_samples.latest(force={"fi": dict(levels=(2, 1, 1, 0)), "kainuu": dict(levels=(2, 1, 1, 0), borrowed=("covid",))})
        for place in ("fi", "kainuu"):
            latest["now"][place]["colds"]["pct"] = 0
            latest["season"][place]["puumala"].update(level=1, pct=66)
        covid, english = "Nyt enemmän kuin 58 viikolla sadasta (vuodesta 2025)", "More now than in 58 of 100 weeks (since 2025)"
        said = {
            "": ("Nyt enemmän kuin 72 viikolla sadasta (vuodesta 2018)", covid,
                 "Nyt yhtä vähän kuin hiljaisimpina viikkoina (vuodesta 2023)",
                 "Nyt enemmän kuin 66 viikolla sadasta (vuodesta 2018)"),
            "?alue=kainuu": ("Nyt enemmän kuin 72 viikolla sadasta koko maassa (vuodesta 2018)", covid,
                             "Nyt yhtä vähän kuin koko maan hiljaisimpina viikkoina (vuodesta 2023)",
                             "Nyt enemmän kuin 66 viikolla sadasta koko maassa (vuodesta 2018)"),
            "?lang=en": ("More now than in 72 of 100 weeks (since 2018)", english,
                         "As little now as in the quietest weeks (since 2023)",
                         "More now than in 66 of 100 weeks (since 2018)"),
            "?lang=en&alue=kainuu": ("More now than in 72 of 100 weeks in the whole country (since 2018)", english,
                                     "As little now as in the whole country's quietest weeks (since 2023)",
                                     "More now than in 66 of 100 weeks in the whole country (since 2018)"),
        }
        for query, texts in said.items():
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name, text in zip(("flu", "covid", "colds", "puumala"), texts):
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
        for query, title in (("", "Tapauksia viikossa / 100 000 asukasta, 2 viikon keskiarvo"),
                             ("?lang=en", "Cases a week per 100 000 people, two-week average")):
            with self.subTest(query), self.open(query, series={**self.series, "flu": {"fi": flu}, "puumala": {"fi": flu}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.inner_text(".chart-title").replace("\u00a0", " "), title)
                self.assertEqual(view.text_content(".plot .last").replace(",", "."), "30.0")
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
        def contrast(*colours):
            def light(colour):
                parts = [int(n) / 255 for n in re.findall(r"\d+", colour)[:3]]
                return sum(share * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                           for share, v in zip((0.2126, 0.7152, 0.0722), parts))
            low, high = sorted(map(light, colours))
            return (high + 0.05) / (low + 0.05)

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
        """In fog there is no step to show, and an older file does not hold the edges."""
        latest = site_samples.latest()
        latest["now"]["fi"]["colds"].update(level=None, pct=None, dir=None, edges=None)
        del latest["now"]["fi"]["flu"]["edges"]
        with self.open(latest=latest) as view:
            for name in ("colds", "flu"):
                view.click("[data-disease=%s]" % name)
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual((view.locator(".plot .band").count(), view.locator(".plot .this-season").count()), (0, 1))
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")

    def test_labels_of_the_chart_do_not_touch(self):
        one = {"2025": [[w, 10 * (w - 26)] for w in range(27, 53)], "2026": [[w, 10.4 * (w - 26)] for w in range(27, 52)]}
        with self.open(series={**self.series, "flu": {"fi": one}}) as view:
            view.click("[data-disease=flu]")
            self.assertEqual(view.locator(".plot .last").text_content(), "255")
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

    def test_figure_of_the_chart_stands_clear_of_its_own_line(self):
        autumn, year = range(27, 52), (*range(27, 54), *range(1, 26))
        for name, points, place in (("rising", [[w, 10 * (w - 26)] for w in autumn], "left"),
                                    ("level", [[w, 0] for w in autumn], "right"),
                                    ("level to the edge", [[w, 0] for w in year], "above")):
            seasons = {"2025": [[w, 90] for w in range(27, 53)], "2026": points}
            with self.subTest(name), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                figure, dot = view.evaluate("""['.plot .last', '.plot .dot'].map(name => {
                    const b = document.querySelector(name).getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; })""")
                found = "left" if figure[1] < dot[0] else "right" if figure[0] > dot[1] else "above" if figure[3] <= dot[2] + 3 else "over"
                self.assertEqual(found, place)
                self.assertLessEqual(figure[1], view.evaluate("document.querySelector('.plot svg').getBoundingClientRect().right"))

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

    # ---- what goes wrong ----

    def test_message_when_the_data_cannot_be_read(self):
        with self.open(status=404) as view:
            view.wait_for_selector("#failed:not([hidden])")
            self.assertIn("Tietoja ei saatu ladattua.", view.inner_text("#failed"))
            self.assertFalse(view.is_visible("#main"))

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
            self.assertEqual(view.locator("article[lang=fi] a[href*='ili_hvakartta']").count(), 1, "THL's own levels of flu")
            view.click("#language")
            self.assertTrue(view.is_visible("article[lang=en]"))
            self.assertFalse(view.is_visible("article[lang=fi]"))
            self.assertEqual(view.locator("article[lang=en] .arrow-list svg").count(), 5)


if __name__ == "__main__":
    unittest.main()
