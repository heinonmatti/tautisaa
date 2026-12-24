"""The page in a real browser, fed with made-up data that follows DESIGN.md.

Needs Playwright and its Chromium; without them the whole file is skipped.
Serves the site folder on a free port for as long as the tests run.
"""

import contextlib
import functools
import http.server
import pathlib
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

    def test_area_names_its_own_disease_before_a_national_figure(self):
        """A national figure counts one step less for an area, so its tile shows more than the big icon."""
        for levels, directions, text in (
                ((3, 4, 0, 1), (2, 1, 0, 0), "Kainuu, Influenssa: paljon, nousee nopeasti"),
                ((3, 4, 0, 1), (-1, 1, 0, 0), "Kainuu, Influenssa, Korona: paljon, nousee"),        # the arrow is covid's
                ((1, 4, 0, 1), (0, 1, 0, 0), "Kainuu, Korona: paljon, nousee, koko maan tieto")):
            latest = site_samples.latest(force={"kainuu": dict(levels=levels, directions=directions, borrowed=("covid",))})
            with self.subTest(text), self.open("?alue=kainuu", latest=latest) as view:
                self.assertEqual(view.inner_text("#now-word .vh"), text)
                self.assertEqual(view.get_attribute("[data-disease=covid]", "aria-label"),
                                 "Korona: erittäin paljon, nousee, koko maan tieto")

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
            self.assertEqual(self.sentence(view), "Nyt enemmän kuin 99 viikolla sadasta (vuodesta 2023)")

    def test_national_chart_where_an_area_has_only_single_cases(self):
        few = {"fi": self.series["puumala"]["fi"], "kymenlaakso": {"2025": [[40, 0.5], [41, 0]], "2026": [[40, 0], [41, 1.5]]}}
        for places, notes in ((few, 1), (self.series["puumala"], 0)):
            with self.subTest(notes), self.open("?alue=kymenlaakso", series={**self.series, "puumala": places}) as view:
                view.click("[data-disease=puumala]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".chart-place .borrowed-note").count(), notes)

    def test_labels_of_the_chart_do_not_touch(self):
        one = {"2025": [[w, 10 * (w - 26)] for w in range(27, 53)], "2026": [[w, 10.4 * (w - 26)] for w in range(27, 52)]}
        with self.open(series={**self.series, "flu": {"fi": one}}) as view:
            view.click("[data-disease=flu]")
            self.assertEqual(view.locator(".plot .last").text_content(), "260")
            self.assertEqual(view.locator(".plot .name").count(), 0)
            view.click(".sheet-close")
            view.wait_for_selector(".sheet", state="hidden")
            view.click("[data-disease=rsv]")
            self.assertEqual(view.locator(".plot .name").count(), 1)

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
