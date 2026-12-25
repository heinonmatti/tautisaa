"""The page in a real browser, fed with made-up data that follows DESIGN.md.

Needs Playwright and its Chromium; without them the whole file is skipped.
Serves the site folder on a free port for as long as the tests run.
"""

import contextlib
import functools
import http.server
import io
import json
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
import build
import history
import rules
import site_samples
import tiles
import wastewater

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


def plain(text):
    """Without the marks that only steer the breaking of lines."""
    return text.replace("\u00a0", " ").replace("\u00ad", "")


def lines_of(text):
    return [line for line in plain(text).split("\n") if line]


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
             held=None, holds="helps.json", helps=None, style=None, ready=".pin", stopped=False, **device):
        """The page, ready to use. Fails the test if the browser reports a script error.

        With a list in `held` the request for the file `holds` waits there until the test lets it go.
        `helps` takes the place of the advice file, and `style` that of the style sheet.
        `ready` is what the front page is waited to show. With `stopped` no time passes on the page, however long the
        computer takes, until the test moves its clock. The rest are settings of the browser.
        """
        context = self.browser.new_context(viewport=size, locale="fi-FI", timezone_id="Europe/Helsinki",
                                           reduced_motion="reduce", **device)
        context.set_default_timeout(20000)
        view = context.new_page()
        problems, outside = [], []
        view.on("pageerror", lambda error: problems.append(str(error)))
        view.on("console", lambda message: problems.append(message.text) if message.type == "error" and status == 200 else None)
        view.on("request", lambda request: None if request.url.startswith(self.address) else outside.append(request.url))
        if stopped:
            view.clock.install(time="2026-01-01T00:00:00+02:00")
            view.clock.pause_at(now)
        else:
            view.clock.set_fixed_time(now)
        view.route("**/data/latest.json", lambda route: route.fulfill(status=status, json=latest or self.latest))
        view.route("**/data/series.json", lambda route: route.fulfill(json=series or self.series))
        if helps is not None:
            view.route("**/data/helps.json", lambda route: route.fulfill(json=helps))
        if style is not None:
            view.route("**/css/style.css", lambda route: route.fulfill(content_type="text/css; charset=utf-8", body=style))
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

    def test_top_shows_level_and_direction(self):
        with self.open() as view:
            self.assertEqual(view.inner_text("#place-name"), "Koko Suomi")
            self.assertEqual(view.inner_text("#now-word .seen").split("\n"), ["Korona", "Harvinaisen paljon"])
            self.assertEqual(view.inner_text("#now-word .vh"), "Koko Suomi, Korona: harvinaisen paljon, nousee")
            self.assertEqual(view.get_attribute("body", "data-sky"), "4")
            self.assertTrue(view.get_attribute("#now-icon img", "src").endswith("11.svg"))
            disc ="one => [getComputedStyle(one).backgroundColor, getComputedStyle(one).backgroundImage]"
            self.assertEqual(view.locator("#now-arrow").evaluate(disc), ["rgba(0, 0, 0, 0)", "none"], "the arrow is no button")

    def test_arrow_beside_the_big_icon_carries_its_word(self):
        """The same ones as every other arrow of the page."""
        for direction, finnish, english in ((2, "nousee nopeasti", "rising fast"), (1, "nousee", "rising"),
                                            (-1, "laskee", "falling"), (-2, "laskee nopeasti", "falling fast")):
            latest = site_samples.latest(force={"fi": dict(levels=(3, 1, 0, 1), directions=(direction, 0, 0, 0))})
            with self.subTest(direction), self.open(latest=latest) as view:
                self.assertEqual(view.locator("#now-arrow svg").count(), 1)
                self.assertEqual(" ".join(view.inner_text("#now-arrow").split()), finnish)
                view.click("#language")
                self.assertEqual(" ".join(view.inner_text("#now-arrow").split()), english)

    def test_no_change_is_told_in_words_and_never_by_an_arrow(self):
        """An arrow to the side was taken for "open this"."""
        latest = site_samples.latest(force={"fi": dict(levels=(1, 2, 0, 1), directions=(0, 0, 0, 0))})
        latest["season"]["fi"]["puumala"].update(level=2, dir=0)
        latest["season"]["fi"]["norovirus"].update(level=1, dir=1)
        for query, word, rising in (("", "ennallaan", "nousee"), ("?lang=en", "steady", "rising")):
            with self.subTest(query), self.open(query, latest=latest) as view:
                self.assertEqual(view.inner_text("#now-arrow"), word)
                self.assertEqual(view.locator(".tile .way").all_inner_texts(), [word] * 4)
                self.assertEqual(view.locator(".season-item .way").all_inner_texts(), [word, rising])
                self.assertEqual(view.locator("#now-arrow svg, .way svg").count(), 1, "the arrow of the norovirus alone")

    def test_parts_of_the_page_stand_in_this_order(self):
        """What else is around stands right after the line under the tiles: below the long map it was found after two long
        scrolls. In a wide window the map stands beside the other parts."""
        order = ["now", "tiles-part", "season", "people-card", "weeks", "map-card"]
        for width in (390, 1280):
            with self.subTest(width), self.open(size={"width": width, "height": 800}) as view:
                parts = view.locator("main > section").evaluate_all("""(all, order) => all.map(one => [order.find(name => one.classList.contains(name)),
                    one.getBoundingClientRect()]).map(([name, box]) => [name, box.left, box.top, box.bottom])""", order)
                self.assertEqual([part[0] for part in parts], order, "for a screen reader")
                column = [part for part in parts if part[0] != "map-card" or width == 390]
                for above, below in zip(column, column[1:]):
                    self.assertGreaterEqual(below[2], above[3] - (60 if above[0] == "now" else 0), (above[0], below[0]))      # the tiles reach over the hills
                self.assertEqual(parts[-1][1] > 640, width == 1280, "the map on the right")

    def test_one_card_tells_how_many_are_ill_and_with_what(self):
        """A card of its own: under the name of a disease the row was taken for people with that disease. The line names the
        place, and the usual number, or nobody knows whether this is much."""
        usual = "%d–%d" % tuple(map(round, rules.ill_of_20(1)))         # 20 people, 14 to 40 days of the 365
        self.assertEqual(usual, "1–2")
        finnish, english = "1–3 / 20 ihmisellä on hengitystieinfektio", "1–3 in 20 people have a respiratory infection"
        for query, title, line, quick, note in (
                ("", finnish, "Influenssa, korona, flunssa tai muu. Tavallisesti %s. Arvio, koko Suomi.",
                 "Yleisimmät pikatesteissä", "Osuus positiivisista testeistä"),      # the line above has told the place
                ("?alue=kymenlaakso", finnish, "Influenssa, korona, flunssa tai muu. Tavallisesti %s. Arvio, Kymenlaakso.",
                 "Yleisimmät pikatesteissä", "Osuus positiivisista testeistä, arvio, koko Suomi"),
                ("?alue=ahvenanmaa", finnish, "Influenssa, korona, flunssa tai muu. Tavallisesti %s. Arvio, koko Suomi.",        # it has none of its own
                 "Yleisimmät pikatesteissä", "Osuus positiivisista testeistä"),
                ("?lang=en", english, "Flu, covid, a cold or something else. Usually %s. An estimate for all of Finland.",
                 "Most common in quick tests", "Share of positive tests"),
                ("?lang=en&alue=lappi", english, "Flu, covid, a cold or something else. Usually %s. An estimate for Lapland.",
                 "Most common in quick tests", "Share of positive tests, an estimate, all of Finland")):
            with self.subTest(query), self.open(query) as view:
                self.assertEqual(plain(view.inner_text("#people-title")), title)
                self.assertEqual(plain(view.inner_text("#people-text")), line % usual)
                self.assertEqual([view.locator("#people " + one).count() for one in ("svg", ".ill", ".maybe")], [20, 1, 2])
                self.assertEqual(plain(view.inner_text("#quick-title")), quick)
                self.assertEqual(plain(view.inner_text("#quick-note")), note)
                self.assertEqual(view.locator("#quick .part").count(), 4)
                heights = view.evaluate("""['#people-title', '#people', '#people-text', '#quick-title', '#quick-bar', '#quick-note'].map(name =>
                    document.querySelector('.people-card ' + name).getBoundingClientRect()).flatMap(box => [box.top, box.bottom])""")
                self.assertEqual(heights, sorted(heights), "one below the other, on the one card")
                sizes = view.locator(".parts-key span, .parts-key b").evaluate_all("all => all.map(one => getComputedStyle(one).fontSize)")
                self.assertEqual(len(set(sizes)), 1, "a share is no headline")

    def test_card_holds_the_piece_that_has_data(self):
        """Its name for a screen reader is the heading of that piece. With neither there is no card."""
        no_people, no_tests, neither = site_samples.latest(), site_samples.latest(), site_samples.latest()
        for latest in (no_people, neither):
            latest["now"]["fi"]["ill20"] = None
        no_tests["maripoc"], neither["maripoc"] = {"weeks": []}, {"weeks": [{**neither["maripoc"]["weeks"][0], "share": None}]}
        for latest, seen, name in ((self.latest, (True, True), "1–3 / 20 ihmisellä on hengitystieinfektio"), (no_people, (False, True), "Yleisimmät pikatesteissä"),
                                   (no_tests, (True, False), "1–3 / 20 ihmisellä on hengitystieinfektio"), (neither, (False, False), None)):
            with self.subTest(seen), self.open(latest=latest) as view:
                self.assertEqual((view.is_visible("#people"), view.is_visible("#quick")), seen)
                self.assertEqual(view.is_visible("#people-card"), any(seen))
                if name:
                    label = view.evaluate("document.getElementById(document.querySelector('#people-card').getAttribute('aria-labelledby')).textContent")
                    self.assertEqual(plain(label), name)
                    room = view.evaluate("""(() => { const card = document.querySelector('#people-card').getBoundingClientRect();
                        const first = [...document.querySelectorAll('#people-card .card-title')].find(one => one.offsetParent).getBoundingClientRect(); return first.top - card.top; })()""")
                    self.assertLess(room, 24, "the first piece stands at the top of the card")

    def test_four_tiles_in_order_with_text_for_a_screen_reader(self):
        with self.open() as view:
            tiles = view.locator(".tile")
            self.assertEqual([tiles.nth(i).get_attribute("data-disease") for i in range(tiles.count())],
                             ["flu", "covid", "rsv", "colds"])
            self.assertEqual([tiles.nth(i).get_attribute("aria-label") for i in range(4)],
                             ["Influenssa: kohtalaisesti, nousee nopeasti", "Korona: harvinaisen paljon, nousee",
                              "RSV: rauhallista, nousee nopeasti", "Flunssa: vähän, ennallaan"])

    def test_level_stands_in_words_on_a_tile_and_in_a_row(self):
        """On a tile "Harvinaisen paljon" takes two lines, the other words one."""
        latest = site_samples.latest(force={"fi": dict(levels=(3, 4, 0, 2), directions=(0, 1, 0, -1))})
        latest["season"]["fi"]["puumala"].update(level=2, dir=0)
        latest["season"]["fi"]["norovirus"].update(level=4, dir=1)
        for query, tiles, rows in (
                ("", ["Paljon", "Harvinaisen paljon", "Rauhallista", "Kohtalaisesti"], ["Kohtalaisesti, ennallaan", "Harvinaisen paljon nousee"]),
                ("?lang=en", ["High", "Unusually high", "Calm", "Moderate"], ["Moderate, steady", "Unusually high rising"])):
            for width in (360, 1280):
                with self.subTest(query, width=width), self.open(query, latest=latest, size={"width": width, "height": 800}) as view:
                    self.assertEqual([" ".join(one.split()) for one in view.locator(".tile .tile-level").all_inner_texts()], tiles)
                    self.assertEqual([" ".join(one.split()) for one in view.locator(".season-item .season-level").all_inner_texts()], rows)
                    lines = view.locator(".tile .tile-level").evaluate_all("""all => all.map(one => {
                        const range = document.createRange(); range.selectNodeContents(one);
                        return new Set([...range.getClientRects()].map(box => Math.round(box.top))).size; })""")
                    self.assertEqual(lines, [1, 2, 1, 1])

    def test_every_arrow_has_its_whole_word(self):
        """Visitors missed a word at the single arrow, and "fast" alone looked odd under "Calm". On a tile the words stand
        under the arrow, where those of a fast change take two lines, and in a row beside it."""
        latest = site_samples.latest(force={"fi": dict(levels=(3, 4, 0, 2), directions=(2, 1, 0, -2))})
        latest["season"]["fi"]["puumala"].update(level=2, dir=-2)
        latest["season"]["fi"]["norovirus"].update(level=1, dir=-1)
        for query, tiles, rows, alone in (
                ("", ["nousee nopeasti", "nousee", "ennallaan", "laskee nopeasti"], ["laskee nopeasti", "laskee"], "nopeasti"),
                ("?lang=en", ["rising fast", "rising", "steady", "falling fast"], ["falling fast", "falling"], "fast")):
            for width in (320, 1280):
                with self.subTest(query, width=width), self.open(query, latest=latest, size={"width": width, "height": 800}) as view:
                    ways = view.locator(".tile .way, .season-item .way")
                    self.assertEqual([" ".join(one.split()) for one in ways.all_inner_texts()], tiles + rows)
                    self.assertEqual([one.locator("svg").count() for one in ways.all()], [1, 1, 0, 1, 1, 1])
                    places, lines = zip(*view.locator(".way .way-words").evaluate_all("""all => all.map(one => {
                        const text = document.createRange(), arrow = one.parentNode.querySelector('svg').getBoundingClientRect();
                        text.selectNodeContents(one);
                        const words = text.getBoundingClientRect(), lines = new Set([...text.getClientRects()].map(box => Math.round(box.top))).size;
                        return [words.top >= arrow.bottom - 1 ? 'under' : words.left >= arrow.right ? 'beside' : 'over', lines]; })"""))
                    self.assertEqual(places, ("under",) * 3 + ("beside",) * 2)
                    self.assertEqual(lines[:3], (2, 1, 2), "on a tile")
                    bare = view.evaluate("""word => {
                        const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), found = [];
                        while (walk.nextNode()) if (walk.currentNode.textContent.trim() === word) found.push(walk.currentNode.parentNode.className);
                        return found; }""", alone)
                    self.assertEqual(bare, [], "it stands nowhere without its verb")

    def test_longest_words_of_a_row_stand_clear_of_its_chevron(self):
        """Where they do not fit on one line, on a narrow phone, the words of the arrow take two."""
        latest = site_samples.latest()
        latest["season"]["fi"]["puumala"].update(level=4, dir=2)
        latest["season"]["fi"]["norovirus"].update(level=2, dir=-2)
        for query in ("", "?lang=en"):
            for width in (320, 360, 390, 1280):
                with self.subTest(query, width=width), self.open(query, latest=latest, size={"width": width, "height": 800}) as view:
                    room = view.locator(".season-item").evaluate_all("""all => all.map(one => {
                        const text = document.createRange();
                        text.selectNodeContents(one.querySelector('.season-text'));
                        return one.querySelector('.opens').getBoundingClientRect().left - Math.max(...[...text.getClientRects()].map(box => box.right)); })""")
                    self.assertEqual(len(room), 2)
                    self.assertGreaterEqual(min(room), 0)

    def test_parts_of_a_tile_stand_one_below_the_other(self):
        """Icon, name, "koko Suomi", level, direction, the words of the arrow: none of them over another or over the edge of
        its tile, and each level with the same part of the other tiles. All four are equally high."""
        parts = """all => all.map(one => {
            const box = part => {
                const text = document.createRange(), b = part.getBoundingClientRect();
                text.selectNodeContents(part);
                const wide = part.matches('img, .tile') ? b : text.getBoundingClientRect();
                return [b.top, b.bottom, wide.left, wide.right]; };
            return [box(one)].concat(['img', '.tile-name', '.whole', '.tile-level', '.way', '.way-words'].map(part => one.querySelector(part)).map(part => part && box(part))); })"""
        for query in ("?alue=kainuu", "?alue=kainuu&lang=en"):
            for levels in ((2, 4, 0, 3), (2, 1, 0, 3)):
                latest = site_samples.latest(force={"kainuu": dict(levels=levels, directions=(2, 1, 0, -2), borrowed=("covid",))})
                with self.open(query, latest=latest) as view:
                    for width, text in ((320, 100), (390, 100), (320, 200), (390, 200), (1280, 100)):
                        view.set_viewport_size({"width": width, "height": 800})
                        view.evaluate("size => { document.documentElement.style.fontSize = size + '%'; }", text)
                        tiles = view.locator(".tile").evaluate_all(parts)
                        with self.subTest(query, levels=levels, width=width, text=text):
                            self.assertEqual([[part is not None for part in tile[1:]] for tile in tiles], [
                                [True, True, borrowed, True, True, arrow] for borrowed, arrow in ((False, True), (True, True), (False, False), (False, True))])
                            for (top, bottom, left, right), *inside in tiles:
                                column = [part for part in inside[:-1] if part]
                                for one, below in zip(column, column[1:]):
                                    self.assertGreaterEqual(below[0], one[1] - 0.6, inside)
                                for part in filter(None, inside):
                                    self.assertTrue(top <= part[0] and part[1] <= bottom and left <= part[2] and part[3] <= right, (part, "leaves its tile", left, right))
                            for one, other in zip(tiles, tiles[1:] if text == 100 else []):
                                self.assertLess(max(abs(one[0][side] - other[0][side]) for side in (0, 1)), 0.6, "equally high")
                                for part in (2, 4, 5):
                                    self.assertLess(abs(one[part][0] - other[part][0]), 0.6, "names, levels and directions are level")
                            words = [tile[6][0] for tile in tiles if tile[6]]
                            self.assertLess(max(words) - min(words) if text == 100 else 0, 0.6, "so are the words under the arrows")

    def test_fog_and_national_figure(self):
        with self.open("?alue=ahvenanmaa") as view:
            colds, covid = view.locator("[data-disease=colds]").first, view.locator("[data-disease=covid]").first
            self.assertEqual(colds.get_attribute("aria-label"), "Flunssa: ei mittaustietoa")
            self.assertEqual(covid.get_attribute("aria-label"), "Korona, koko Suomi: harvinaisen paljon, nousee")
            self.assertEqual(" ".join(covid.inner_text().split()), "Korona koko Suomi Harvinaisen paljon nousee")
            season = view.locator(".season-item[data-disease=puumala]")         # Åland has no figure of its own
            self.assertRegex(plain(season.get_attribute("aria-label")), "^Myyräkuume, koko Suomi: ")
            self.assertEqual(plain(season.inner_text()).split("\n")[:2], ["Myyräkuume", "koko Suomi"])
            view.click("#language")
            self.assertEqual(" ".join(covid.inner_text().split()), "Covid all Finland Unusually high rising")

    def test_one_sign_on_everything_that_opens(self):
        """In the upper right corner of a tile and at the end of a row."""
        for width in (320, 390, 1280):
            with self.subTest(width), self.open(size={"width": width, "height": 800}) as view:
                tiles, rows = (view.locator(name).evaluate_all("""all => all.map(one => {
                    const sign = [...one.querySelectorAll('.opens')].map(s => s.getBoundingClientRect()), box = one.getBoundingClientRect();
                    return [sign.length, box.right - sign[0].right, sign[0].top - box.top, box.bottom - sign[0].bottom, sign[0].width]; })""")
                    for name in (".tile", ".season-item"))
                self.assertEqual((len(tiles), len(rows)), (4, 2))
                for signs, right, above, below, wide in tiles + rows:
                    self.assertEqual(signs, 1)
                    self.assertTrue(0 < right < 18 and 8 < wide < 30, (right, wide))
                self.assertTrue(all(above < 16 < below for _, _, above, below, _ in tiles), tiles)
                self.assertTrue(all(abs(above - below) < 2 for _, _, above, below, _ in rows), rows)

    def test_fog_is_told_in_words_in_place_of_the_level_and_the_arrow(self):
        """On a tile and in the row of a seasonal disease. A dash could be read as "none around"."""
        for query, tile, row in (("", "Flunssa\nEi tietoa", "Myyräkuume\nEi tietoa"), ("&lang=en", "Colds\nNo data", "Vole fever\nNo data")):
            for place, name, text in (("ahvenanmaa", "colds", tile), ("helsinki", "puumala", row)):
                with self.subTest(text), self.open("?alue=" + place + query) as view:
                    fog = view.locator("[data-disease=%s]" % name)
                    self.assertEqual(fog.inner_text().replace("\u00ad", ""), text)
                    self.assertEqual(fog.locator(".tile-level, .season-level, .way").count(), 0)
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

    def test_big_picture_of_an_area_is_about_what_is_measured_there(self):
        """The storm of the whole country's covid was read as the area's own. A small line under the level names it, so that
        the area does not look calmer without a word."""
        for query, flu, sky, text, more in (
                ("", 3, "3", "Kainuu, Influenssa: paljon, laskee", "Korona koko Suomessa: harvinaisen paljon"),
                ("&lang=en", 3, "3", "Kainuu, Flu: high, falling", "Covid across Finland: unusually high"),
                ("", 0, "0", "Kainuu: rauhallista, ennallaan", "Korona koko Suomessa: harvinaisen paljon"),
                ("", 4, "4", "Kainuu, Influenssa: harvinaisen paljon, laskee", "")):
            latest = site_samples.latest(force={
                "kainuu": dict(levels=(flu, 4, 0, 0), directions=(-1 if flu else 0, 1, 0, 0), borrowed=("covid",))})
            with self.subTest(text), self.open("?alue=kainuu" + query, latest=latest) as view:
                self.assertEqual(plain(view.inner_text("#now-word .vh")), text + (". " + more if more else ""))
                self.assertEqual([plain(one) for one in view.locator("#now-word .more").all_inner_texts()], [more] if more else [])
                self.assertEqual(view.locator("#now-word .more img").count(), 1 if more else 0, "with the symbol of its level")
                self.assertEqual(view.get_attribute("body", "data-sky"), sky)
                self.assert_fits(view)

    def test_whole_country_has_no_line_on_itself(self):
        with self.open(latest=site_samples.latest(force={"fi": dict(levels=(3, 4, 0, 1))})) as view:
            self.assertEqual(view.locator("#now-word .more").count(), 0)

    def test_only_the_figures_of_the_area_are_named_at_its_top(self):
        """The national one is named there when the area has no level of its own at all."""
        def names(**of_kainuu):
            return site_samples.latest(force={"kainuu": dict(directions=(0, 1, 0, 0), **of_kainuu)})
        for latest, query, listed, ending in (
                (names(levels=(4, 4, 0, 4), borrowed=("covid",)), "", ["Influenssa", "Flunssa"], ": harvinaisen paljon, ennallaan"),
                (names(levels=(4, 4, 4, 4), borrowed=("covid",)), "&lang=en", ["Flu", "RSV", "Colds"], ": unusually high, steady"),
                (names(levels=(None, 4, None, None), borrowed=("covid",)), "", ["Korona koko Suomessa"], ": harvinaisen paljon, nousee"),
                (names(levels=(4, 4, 4, 4)), "", ["Kaikki"], ": harvinaisen paljon, nousee")):
            with self.subTest(listed), self.open("?alue=kainuu" + query, latest=latest) as view:
                text = ", ".join(["Kainuu"] + listed) + ending
                self.assertEqual(view.locator("#now-word .worst > span").all_inner_texts(), listed)
                self.assertEqual(view.inner_text("#now-word .vh"), text)
                view.select_option("#place", "fi")
                view.select_option("#place", "kainuu")
                self.assertEqual(view.text_content("#say"), text)

    def test_weeks_of_an_area_name_only_its_own_diseases(self):
        for covid, own, line in ((4, (3, 0, 1), "14.–20.12. Influenssa: paljon"),
                                 (3, (3, 0, 1), "14.–20.12. Influenssa: paljon"),
                                 (4, (None, None, None), "14.–20.12. Korona koko Suomessa: harvinaisen paljon")):
            latest = site_samples.latest(force={"kainuu": dict(levels=(own[0], covid, *own[1:]), borrowed=("covid",))})
            with self.subTest(line, covid=covid), self.open("?alue=kainuu", latest=latest) as view:
                self.assertEqual(plain(view.inner_text("#strip-week")), line)

    def test_calm_that_rests_on_a_national_figure_alone_is_told_as_one(self):
        """In calm no disease is named, so the text for screen readers tells at its end whose figure it is."""
        latest = site_samples.latest(force={"kainuu": dict(levels=(None, 0, None, None), borrowed=("covid",))})
        text = "Kainuu: rauhallista, nousee, koko Suomi"
        with self.open("?alue=kainuu", latest=latest) as view:
            self.assertEqual(view.inner_text("#now-word .vh"), text)
            view.select_option("#place", "fi")
            view.select_option("#place", "kainuu")
            self.assertEqual(view.text_content("#say"), text)

    def test_no_dot_is_left_at_the_end_of_a_row_of_diseases(self):
        latest = site_samples.latest(force={"kainuu": dict(levels=(4, 4, 0, 4))})
        for width, text, dots in ((320, "150%", [True, False]), (768, "100%", [True, True])):          # large text on a narrow phone needs two rows
            with self.subTest(width), self.open("?alue=kainuu", latest=latest, size={"width": width, "height": 800}) as view:
                view.evaluate("size => { document.documentElement.style.fontSize = size; }", text)
                wide = view.locator("#now-word .worst i").evaluate_all("all => all.map(one => one.getBoundingClientRect().width)")
                self.assertEqual([one > 8 for one in wide], dots)
                self.assertEqual([one == 0 for one in wide], [not dot for dot in dots])

    def test_line_under_the_tiles_dates_the_figures_and_says_what_they_are_measured_against(self):
        for flu, query, text in (
                ("2026-W51", "", "Viikko 51 (14.–20.12.). Kutakin tautia verrataan sen omiin aiempiin viikkoihin koko maassa."),
                ("2026-W51", "?lang=en", "Week 51 (14–20 Dec). Each disease is compared with its own earlier weeks in all of Finland."),
                ("2026-W50", "", "Viikot 50–51 (7.–20.12.). Kutakin tautia verrataan sen omiin aiempiin viikkoihin koko maassa."),
                ("2027-W01", "?lang=en", "Weeks 51–1 (14 Dec – 10 Jan). Each disease is compared with its own earlier weeks in all of Finland.")):
            latest = site_samples.latest()
            latest["now"]["fi"]["flu"]["week"] = flu
            with self.subTest(text), self.open(query, latest=latest) as view:
                self.assertEqual(plain(view.inner_text("#when")), text)

    def test_date_leaves_out_a_tile_in_fog(self):
        """It holds the week of its last measurement, but nothing on the page rests on that week."""
        latest = site_samples.latest()
        latest["now"]["fi"]["colds"] = {**site_samples.tile("colds", None, None), "week": "2026-W45"}
        with self.open(latest=latest) as view:
            self.assertIn("Viikko 51 (14.–20.12.)", plain(view.inner_text("#when")))

    def test_bar_that_follows_the_page_holds_the_place_alone(self):
        """A small icon and arrow there named no disease, and clashed with the map."""
        with self.open("?alue=kymenlaakso") as view:
            view.evaluate("window.scrollTo(0, 900)")
            view.wait_for_selector(".placebar.stuck")
            self.assertEqual(view.locator(".placebar").evaluate("one => one.getBoundingClientRect().top"), 0)
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")
            self.assertEqual([view.locator(".placebar " + one).count() for one in ("img", "svg")], [0, 1])

    def test_past_weeks(self):
        with self.open() as view:
            weeks = view.locator("#strip button")
            self.assertEqual(weeks.count(), 10)
            self.assertEqual(plain(weeks.last.get_attribute("aria-label")), "Viikko 51, 14.–20.12. Korona: harvinaisen paljon")

    def test_strip_has_its_name_and_says_that_a_week_can_be_tapped(self):
        """The hint looks like the one on the map and stands between the heading and the strip. It stays after a tap, or the
        strip would move under the finger."""
        look = "one => [getComputedStyle(one)].flatMap(style => [style.color, style.fontWeight, ...[style.fontSize, style.lineHeight].map(size => Math.round(parseFloat(size)))])"
        with self.open(size={"width": 390, "height": 844}) as view:
            for title, hint in (("Kunkin viikon poikkeuksellisin tauti", "Napauta viikkoa"), ("The most unusual disease of each week", "Tap a week")):
                with self.subTest(hint):
                    for after in ("at once", "after a tap"):
                        self.assertEqual((view.inner_text("#weeks-title"), view.inner_text(".weeks .tap-week")), (title, hint), after)
                        view.locator("#strip button").nth(3).click()
                    self.assertEqual(view.locator(".tap-week").evaluate(look), view.locator("#map .hint").evaluate(look))
                    edges = view.evaluate("""['#weeks-title', '.tap-week', '#strip'].map(name => document.querySelector(name).getBoundingClientRect())
                        .flatMap(box => [box.top, box.bottom])""")
                    self.assertEqual(edges, sorted(edges), "heading, hint and strip one below the other")
                view.click("#language")

    def test_present_week_is_chosen_from_the_start(self):
        """The strip itself names no disease. The line under it does, and shows what a tap gives."""
        for query, line in (("", "14.–20.12. Korona: harvinaisen paljon"), ("?lang=en", "14–20 Dec Covid: unusually high")):
            with self.subTest(query), self.open(query) as view:
                chosen = "all => all.map(one => one.getAttribute('aria-pressed'))"
                for after in ("at once", "after a tap on it"):
                    self.assertEqual(plain(view.inner_text("#strip-week")), line, after)
                    self.assertEqual(view.locator("#strip button").evaluate_all(chosen), ["false"] * 9 + ["true"], after)
                    view.locator("#strip button").last.click()

    def test_line_under_the_strip_names_a_disease_whose_level_still_stands(self):
        """A source may be a week behind, and the health centres have no week 52, 53 or 1. The icon of the week counts
        the last level then, so the line names the disease too. After more than three weeks it no longer does."""
        for behind, line in ((1, "14.–20.12. Korona: harvinaisen paljon"), (3, "14.–20.12. Korona: harvinaisen paljon"), (4, "14.–20.12. Harvinaisen paljon")):
            latest = site_samples.latest()
            weeks = latest["now"]["fi"]["covid"]["weeks"]
            del weeks[-behind:]
            weeks[-1]["level"] = 4
            with self.subTest(behind), self.open(latest=latest) as view:
                self.assertEqual(plain(view.inner_text("#strip-week")), line)

    def test_tap_on_a_past_week_tells_its_dates_its_worst_diseases_and_their_level(self):
        latest = site_samples.latest(force={"kainuu": dict(levels=(2, 4, 1, 2), borrowed=("covid",))})
        for i, levels in ((2, (0, 0, 0, 0)), (3, (1, 0, 1, 0)), (4, (2, 2, 0, 2)), (5, (None,) * 4), (6, (1, 1, 1, 1))):
            for place in ("fi", "kainuu"):
                for name, level in zip(site_samples.TILES, levels):
                    latest["now"][place][name]["weeks"][i]["level"] = level
                latest["now"][place]["overall"]["weeks"][i]["level"] = None if None in levels else max(levels)
        for query, lines in (
                ("", {2: "26.10.–1.11. Influenssa, korona, RSV, flunssa: rauhallista", 3: "2.–8.11. Influenssa, RSV: vähän",
                      5: "16.–22.11. Ei mittaustietoa", 6: "23.–29.11. Influenssa, korona, RSV, flunssa: vähän",
                      9: "14.–20.12. Korona: harvinaisen paljon"}),
                ("?alue=kainuu", {2: "26.10.–1.11. Influenssa, RSV, flunssa: rauhallista",
                                  4: "9.–15.11. Influenssa, flunssa: kohtalaisesti",
                                  6: "23.–29.11. Influenssa, RSV, flunssa: vähän"}),
                ("?lang=en&alue=kainuu", {2: "26 Oct – 1 Nov Flu, RSV, colds: calm",
                                          4: "9–15 Nov Flu, colds: moderate"})):
            with self.subTest(query), self.open(query, latest=latest) as view:
                weeks = view.locator("#strip button")
                for i, line in lines.items():
                    weeks.nth(i).click()
                    self.assertEqual(plain(view.inner_text("#strip-week")), line)
                    self.assertTrue(plain(weeks.nth(i).get_attribute("aria-label")).endswith(line))
                    self.assertEqual(weeks.evaluate_all("all => all.map(one => one.getAttribute('aria-pressed'))").index("true"), i)
                    self.assertEqual(view.locator("#strip [aria-pressed=true]").count(), 1)
                weeks.nth(i).click()
                self.assertEqual(plain(view.inner_text("#strip-week")), line, "a second tap does not empty the line")

    def test_chosen_week_stays_when_the_place_or_the_language_changes(self):
        with self.open() as view:
            view.locator("#strip button").nth(3).click()
            view.click("#language")
            self.assertEqual(plain(view.inner_text("#strip-week")), "2–8 Nov Covid: low")
            view.select_option("#place", "lappi")
            self.assertTrue(plain(view.inner_text("#strip-week")).startswith("2–8 Nov "))

    def test_strip_is_one_stop_for_the_keyboard(self):
        with self.open() as view:
            self.assertEqual(view.locator("#strip button[tabindex='0']").count(), 1)
            view.locator("#strip button").last.focus()
            view.keyboard.press("ArrowLeft")
            view.keyboard.press("Enter")
            self.assertTrue(plain(view.inner_text("#strip-week")).startswith("7.–13.12. "))
            self.assertEqual(view.locator("#strip button[tabindex='0']").get_attribute("aria-pressed"), "true")

    def test_keyboard_going_up_the_page_never_stops_under_the_bar_with_the_place(self):
        with self.open(size={"width": 360, "height": 520}) as view:
            view.locator("a, button").last.focus()
            seen = []
            while len(seen) < 30:
                view.keyboard.press("Shift+Tab")
                name, top, bar = view.evaluate("""[document.activeElement].map(one => [one.id || String(one.className) || one.dataset.week,
                    one.getBoundingClientRect().top, document.querySelector('#placebar').getBoundingClientRect().bottom])[0]""")
                if name == "place":
                    break
                seen.append(name)
                self.assertGreaterEqual(top, bar - 1, seen)
            self.assertTrue(5 < len(seen) < 30, seen)

    def test_tick_stands_where_a_month_begins(self):
        with self.open() as view:
            ticks, weeks = (view.locator(name).evaluate_all("all => all.map(one => one.getBoundingClientRect().left)")
                            for name in ("#strip-months .tick", "#strip button"))
            self.assertEqual(len(ticks), 2, "October has begun before the first week")
            for tick, week in zip(ticks, (weeks[3], weeks[7])):
                self.assertAlmostEqual(tick, week, delta=2)

    def test_diseases_in_season(self):
        with self.open() as view:
            self.assertEqual(view.locator(".season-item").count(), 2)
            self.assertEqual(view.inner_text("#season-title"), "Myös liikkeellä")
            view.click("#language")
            self.assertEqual(view.inner_text("#season-title"), "Also around now")
        with self.open("?lang=en", latest=site_samples.latest(season=())) as view:
            self.assertFalse(view.is_visible("#season"))

    def test_area_has_no_row_for_a_seasonal_disease_that_is_calm_there(self):
        """The whole country decides what is in season, so in a calm area the card said that vole fever is around, and then
        "Calm". In fog nobody knows, and the row stays, as it does for a national figure that stands in. Without a row there
        is no card. The page of the whole country shows them all."""
        latest = site_samples.latest()
        for place, puumala, norovirus in (("fi", 0, 2), ("kainuu", 0, 1), ("lappi", 0, 0), ("helsinki", None, 0)):
            latest["season"][place]["puumala"]["level"], latest["season"][place]["norovirus"]["level"] = puumala, norovirus
        self.assertEqual(latest["season"]["ahvenanmaa"], {}, "no figures of its own")
        both = ["puumala", "norovirus"]
        with self.open(latest=latest) as view:
            for place, rows in (("fi", both), ("kainuu", ["norovirus"]), ("lappi", []), ("helsinki", ["puumala"]), ("ahvenanmaa", both), ("fi", both)):
                with self.subTest(place):
                    view.select_option("#place", place)
                    self.assertEqual(view.locator(".season-item").evaluate_all("all => all.map(one => one.dataset.disease)"), rows)
                    self.assertEqual(view.is_visible("#season"), bool(rows))

    def test_shares_of_the_quick_tests_add_up_to_100(self):
        for share, shown in (({"flu_a": 0.652, "flu_b": 0.012, "covid": 0.162, "rsv": 0.044, "other": 0.13}, [67, 16, 4, 13]),
                             ({"flu_a": 0.3334, "flu_b": 0, "covid": 0.3333, "rsv": 0.3333, "other": 0}, [34, 33, 33]),
                             ({"flu_a": 0.125, "flu_b": 0, "covid": 0.495, "rsv": 0.255, "other": 0.123}, [12, 50, 26, 12])):
            latest = site_samples.latest()
            latest["maripoc"]["weeks"][-1]["share"] = share
            with self.subTest(shown), self.open(latest=latest) as view:
                self.assertEqual([int(one.split()[0]) for one in view.locator(".parts-key b").all_inner_texts()], shown)
                self.assertEqual(sum(shown), 100)

    def test_foot_names_the_sources_first_and_has_one_date(self):
        for query, lines in (
                ("", ["Lähteet: THL, ArcDia", "Sääsymbolit: Yr/NRK", "Päivitetty 24.12."]),
                ("?lang=en", ["Sources: THL, ArcDia", "Weather symbols: Yr/NRK", "Updated 24 Dec"])):
            with self.subTest(query), self.open(query) as view:
                self.assertEqual([plain(one) for one in view.locator("#foot li").all_inner_texts()], lines)
        latest = site_samples.latest()
        latest["updated"]["maripoc"] = None
        with self.open(latest=latest) as view:
            self.assertEqual(plain(view.inner_text("#foot li >> nth=0")), "Lähteet: THL", "only the ones with data")

    def test_list_of_places_has_the_main_towns(self):
        """Not everybody knows the wellbeing services county they live in. The chosen name stays short."""
        with self.open("?alue=kymenlaakso") as view:
            options = view.locator("#place option")
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")
            finnish = options.all_text_contents()
            for name in ("Koko Suomi", "Helsinki", "Vantaa ja Kerava", "Kymenlaakso (Kouvola, Kotka)", "Länsi-Uusimaa (Espoo, Lohja)",
                         "Ahvenanmaa (Maarianhamina)"):
                self.assertIn(name, finnish)
            self.assertEqual(sum("(" in name for name in finnish), 21, "all but the country, Helsinki and Vantaa with Kerava")
            view.click("#language")
            self.assertIn("North Karelia (Joensuu)", options.all_text_contents())
            self.assertIn("Åland (Mariehamn)", options.all_text_contents())

    def test_every_sky(self):
        levels = ("0", "1", "2", "3", "4", "f")
        for (name, latest), level in zip(site_samples.skies().items(), levels):
            with self.subTest(name), self.open(latest=latest) as view:
                self.assertEqual(view.get_attribute("body", "data-sky"), level)
                self.assert_fits(view)
                text, *skies = view.evaluate("""() => {
                    const body = getComputedStyle(document.body);
                    return [getComputedStyle(document.querySelector('#now-arrow')).color, body.getPropertyValue('--a'), body.getPropertyValue('--b')]; }""")
                self.assertGreaterEqual(min(contrast(text, one) for one in skies), 4.5, "the word under the arrow")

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
            self.assertEqual(view.locator("input[name=layer]").evaluate_all("all => all.map(one => one.value)"), ["flu", "covid", "rsv", "colds"])
            self.assertEqual(view.get_attribute(chosen, "value"), "flu")
        for levels, first in (((1, 4, 2, 2), "rsv"), ((1, 4, 1, 3), "colds"), ((2, 4, 2, 2), "flu"), ((None, 4, 0, None), "rsv")):
            latest = site_samples.latest(force={"fi": {"levels": levels}})
            with self.subTest(levels), self.open(latest=latest) as view:
                self.assertEqual(view.get_attribute(chosen, "value"), first)

    def test_title_of_the_map_names_the_chosen_disease(self):
        """It was taken for a map of the disease at the top of the page."""
        with self.open() as view:
            for layer, finnish, english in (("flu", "Influenssa alueittain", "Flu by area"), ("covid", "Korona alueittain", "Covid by area"),
                                            ("rsv", "RSV alueittain", "RSV by area"), ("colds", "Flunssa alueittain", "Colds by area")):
                view.check("input[name=layer][value=%s]" % layer, force=True)
                self.assertEqual(view.inner_text("#map-title"), finnish)
                view.click("#language")
                self.assertEqual(view.inner_text("#map-title"), english)
                view.click("#language")

    def test_covid_map_has_icons_only_where_it_is_measured(self):
        now = self.latest["now"]
        measured = {name for name in now if name != "fi" and now[name]["covid"]["from"] == "own"}
        self.assertTrue(0 < len(measured) < 23)
        with self.open() as view:
            shown = "all => all.filter(one => one.offsetParent).map(one => one.dataset.place)"
            self.assertEqual(len(view.locator(".pin").evaluate_all(shown)), 23)
            self.assertFalse(view.is_visible(".map-key .not-own"), "every area has its own figure of flu")
            view.check("input[name=layer][value=covid]", force=True)
            self.assertEqual(set(view.locator(".pin").evaluate_all(shown)), measured)
            faint = view.locator(".land .faint").evaluate_all("all => all.map(one => one.dataset.place)")
            self.assertEqual(set(faint), set(now) - measured - {"fi"})
            self.assertTrue(view.is_visible(".map-key .not-own"))
            names = view.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.area-name')].map(one => {
                const box = one.getBoundingClientRect(), map = document.querySelector('#map').getBoundingClientRect();
                const at = document.querySelector(`.pin[data-place=${one.dataset.place}]`).style;
                return [one.dataset.place, (box.top + box.bottom) / 2 - map.top - map.height * parseFloat(at.top) / 100]; }))""")
            self.assertEqual(len(names), 5, "in the enlarged south the names stay without the icons")
            for name, below in names.items():
                if name in measured:
                    self.assertGreater(below, 25, name)
                else:
                    self.assertTrue(0 <= below < 18, name + ": in the place of the icon, so that it is not read with the icon below it")
            self.assertEqual(view.evaluate("""() => {
                const all = [...document.querySelectorAll('.area-name, .south-title, .pin')].filter(one => one.offsetParent && one.closest('.map')).map(one => [one.textContent || one.dataset.place, one.getBoundingClientRect()]);
                return all.flatMap(([a, p], i) => all.slice(i + 1).filter(([b, q]) => p.left < q.right && q.left < p.right && p.top < q.bottom - 1 && q.top < p.bottom - 1).map(([b]) => a + ' / ' + b)); }"""), [])

    def test_map_layer_and_choice(self):
        with self.open() as view:
            pin = view.locator(".pin[data-place=kymenlaakso]")
            level = self.latest["now"]["kymenlaakso"]["colds"]["level"]
            view.check("input[name=layer][value=colds]", force=True)
            self.assertIn("s%d" % level, pin.get_attribute("class").split())
            pin.click()
            self.assertEqual(view.inner_text("#place-name"), "Kymenlaakso")
            self.assertEqual(pin.get_attribute("aria-pressed"), "true")
            self.assertEqual(view.inner_text(".bubble b"), "Kymenlaakso")
            view.keyboard.press("ArrowUp")
            self.assertNotEqual(view.evaluate("document.activeElement.dataset.place"), "kymenlaakso")

    def test_answer_to_a_tap_stands_in_a_bubble(self):
        """The area, the disease with its level, and the arrow with its words. The disease is named because the title of the
        map has scrolled away by then."""
        latest =site_samples.latest(force={"kainuu": dict(levels=(2, 4, 0, None), directions=(2, 1, 0, None), borrowed=("covid",))})
        with self.open(latest=latest) as view:
            def layer(name):
                view.evaluate("document.querySelector('.layers').scrollIntoView({block: 'center'})")
                view.check("input[name=layer][value=%s]" % name, force=True)

            def bubble():
                return plain(view.inner_text(".bubble")).split("\n")
            self.assertFalse(view.is_visible(".bubble"), "the whole country is chosen")
            self.assertEqual(view.inner_text(".hint"), "Napauta aluetta")
            view.click(".pin[data-place=kainuu]")
            self.assertFalse(view.is_visible(".hint"))
            for name, lines, arrows in (("flu", ["Kainuu", "Influenssa: kohtalaisesti", "nousee nopeasti"], 1),
                                        ("rsv", ["Kainuu", "RSV: rauhallista", "ennallaan"], 0),
                                        ("colds", ["Kainuu", "Flunssa: ei mittaustietoa"], 0),
                                        ("covid", ["Kainuu", "Ei omaa mittausta", "Korona koko Suomessa: harvinaisen paljon", "nousee"], 1)):
                with self.subTest(name):
                    layer(name)
                    self.assertEqual([line.strip() for line in bubble()], lines)
                    self.assertEqual(view.locator(".bubble svg").count(), arrows)
            view.click("#language")
            self.assertEqual([line.strip() for line in bubble()], ["Kainuu", "No measurement of its own", "Covid across Finland: unusually high", "rising"])
            layer("rsv")
            self.assertEqual([line.strip() for line in bubble()], ["Kainuu", "RSV: calm", "steady"])
            view.click(".pin[data-place=kainuu]")
            self.assertFalse(view.is_visible(".bubble"), "a second tap goes back to the whole country")
            self.assertEqual(view.inner_text(".hint"), "Tap an area")

    def test_bubble_stands_beside_its_icon_and_on_the_card(self):
        """For every area on every map, also where the area has no icon: there it stands beside the place of the icon.
        It never cuts through the title of the enlarged south: where it must lie there, the title goes."""
        for width in (320, 390, 768, 1280):
            for query in ("", "?lang=en"):
                with self.subTest(width=width, query=query), self.open(query, size={"width": width, "height": 800}) as view:
                    wrong = view.evaluate("""() => {
                        const wrong = [], $ = name => document.querySelector(name), box = one => one.getBoundingClientRect();
                        const half = Math.max(...[...document.querySelectorAll('.pin')].map(one => one.offsetWidth)) / 2;
                        const title = $('.south-title'), seen = () => getComputedStyle(title).visibility === 'visible';
                        let shown = 0;
                        for (const layer of document.querySelectorAll('input[name=layer]')) {
                            layer.click();
                            for (const {value} of [...$('#place').options].filter(one => one.value !== 'fi')) {
                                $('#place').value = value;
                                $('#place').dispatchEvent(new Event('change'));
                                const card = box($('#map-card')), map = box($('#map')), b = box($('.bubble')), at = $(`.pin[data-place=${value}]`).style;
                                const x = map.left + map.width * parseFloat(at.left) / 100, y = map.top + map.height * parseFloat(at.top) / 100;
                                const gap = Math.max(b.left - x - half, x - half - b.right, b.top - y - half, y - half - b.bottom);
                                if (b.left < card.left || b.right > card.right || b.top < card.top || b.bottom > card.bottom) wrong.push([layer.value, value, 'off the card']);
                                if (gap < 0 || gap > 16) wrong.push([layer.value, value, gap]);
                                const t = box(title);
                                if (seen() && t.left < b.right && b.left < t.right && t.top + 3 < b.bottom && b.top < t.bottom - 2) wrong.push([layer.value, value, 'cuts the title']);
                                shown += seen();
                            }
                        }
                        if (shown < (innerWidth < 360 ? 60 : 75)) wrong.push(['the title is seen for only', shown, 'of 92']);
                        $('#place').value = 'fi';
                        $('#place').dispatchEvent(new Event('change'));
                        if (!seen()) wrong.push('the title does not come back');
                        return wrong; }""")
                    self.assertEqual(wrong, [])

    def test_shadow_of_the_bubble_is_made_without_a_filter(self):
        """In WebKit, the engine of Safari, `filter: drop-shadow` on it painted a black square over the site's name whenever an
        area was chosen and the map was out of sight. No rule may bring a filter back, neither for the bubble nor for its tail."""
        style = re.sub(r"/\*.*?\*/", "", (SITE / "css" / "style.css").read_text(encoding="utf-8"), flags=re.S)
        rules_of_it = re.findall(r"([^{}]*\.bubble\b[^{}]*)\{([^{}]*)\}", style)
        self.assertGreater(len(rules_of_it), 1)
        self.assertEqual([names.strip() for names, rule in rules_of_it if "filter" in rule], [])
        with self.open("?alue=ahvenanmaa") as view:                  # the tail lies on the white sea there, and needs its edge
            self.assertEqual(view.locator(".bubble, .bubble .tail").evaluate_all(
                "all => all.map(one => getComputedStyle(one)).map(style => [style.filter, style.boxShadow !== 'none'])"), [["none", True]] * 2)

    def test_bubble_leaves_the_name_of_the_chosen_area_free(self):
        """In the enlarged south the area and its main town stand under the icon, and visitors found theirs covered."""
        for width in (320, 360, 390, 768, 1280):
            for query in ("", "?lang=en"):
                with self.subTest(width=width, query=query), self.open(query, size={"width": width, "height": 800}) as view:
                    self.assertEqual(view.locator(".area-name").count(), 5)
                    covered = view.evaluate("""() => {
                        const covered = [], place = document.querySelector('#place'), box = one => one.getBoundingClientRect();
                        for (const layer of document.querySelectorAll('input[name=layer]')) {
                            layer.click();
                            for (const name of document.querySelectorAll('.area-name')) {
                                place.value = name.dataset.place;
                                place.dispatchEvent(new Event('change'));
                                const b = box(document.querySelector('.bubble')), n = box(name);
                                if (n.left < b.right - 1 && b.left < n.right - 1 && n.top < b.bottom - 1 && b.top < n.bottom - 1) covered.push([layer.value, place.value]);
                            }
                        }
                        return covered; }""")
                    self.assertEqual(covered, [])

    def test_key_beside_lapland_names_all_five_steps(self):
        """The words stand clear of the land and the icons, and so does the hint in the same corner."""
        for width in (320, 390, 768, 1280):
            for query, steps in (("", ["Rauhallista", "Vähän", "Kohtalaisesti", "Paljon", "Harvinaisen paljon", "Ei omaa mittausta"]),
                                 ("?lang=en", ["Calm", "Low", "Moderate", "High", "Unusually high", "No measurement of its own"])):
                with self.subTest(width=width, query=query), self.open(query, size={"width": width, "height": 800}) as view:
                    view.check("input[name=layer][value=covid]", force=True)
                    self.assertEqual([" ".join(one.split()) for one in view.locator(".map-key > *").all_inner_texts()], steps)
                    self.assertTrue(view.is_visible(".hint"))
                    covered = view.evaluate("""() => {
                        const svg = document.querySelector('.map > svg'), land = [...svg.querySelectorAll('.land path')], back = svg.getScreenCTM().inverse();
                        const box = one => { const r = document.createRange(); r.selectNodeContents(one); return r.getBoundingClientRect(); };
                        const parts = [...document.querySelectorAll('.map-key > * > *, .hint')], left = document.querySelector('.map').getBoundingClientRect().left;
                        const pins = [...document.querySelectorAll('.pin')].filter(one => one.offsetParent).map(one => one.getBoundingClientRect());
                        return parts.filter(one => {
                            const b = one.textContent ? box(one) : one.getBoundingClientRect();
                            if (b.left < left - 1 || pins.some(p => p.left < b.right && b.left < p.right && p.top < b.bottom && b.top < p.bottom)) return true;
                            for (let x = b.left; x <= b.right; x += 3) for (let y = b.top + 2; y <= b.bottom - 2; y += 3) {
                                const point = new DOMPoint(x, y).matrixTransform(back);
                                if (land.some(path => path.isPointInFill(point))) return true;
                            }
                            return false; }).map(one => one.textContent || one.className); }""")
                    self.assertEqual(covered, [])

    def test_enlarged_south_lies_under_the_coast_and_names_its_areas(self):
        finnish = {"lansiuusimaa": ["Länsi-Uusimaa", "Espoo"], "keskiuusimaa": ["Keski-Uusimaa", "Hyvinkää"], "vantaakerava": ["Vantaa ja Kerava"],
                   "helsinki": ["Helsinki"], "itauusimaa": ["Itä-Uusimaa", "Porvoo"]}
        english = {**finnish, "lansiuusimaa": ["West Uusimaa", "Espoo"], "keskiuusimaa": ["Central Uusimaa", "Hyvinkää"],
                   "vantaakerava": ["Vantaa and Kerava"], "itauusimaa": ["East Uusimaa", "Porvoo"]}
        for width in (320, 390, 768, 1280):
            for query, title, names in (("", "Uusimaa suurennettuna", finnish), ("?lang=en", "Uusimaa enlarged", english)):
                with self.subTest(width=width, query=query), self.open(query, size={"width": width, "height": 800}) as view:
                    self.assertEqual(view.inner_text(".south-title"), title)
                    self.assertEqual({one: view.inner_text(".area-name[data-place=%s]" % one).split("\n") for one in names}, names)
                    self.assertEqual((view.locator(".map .region").count(), view.locator(".map .region-line").count()), (1, 2))
                    frame, region, heading, labels, pins, others = view.evaluate("""() => {
                        const box = one => { const b = one.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
                        const named = [...document.querySelectorAll('.area-name')], $ = name => document.querySelector(name);
                        const own = named.map(one => one.dataset.place), pins = [...document.querySelectorAll('.pin')];
                        return [box($('.inset-frame')), box($('.region')), box($('.south-title')), Object.fromEntries(named.map(one => [one.dataset.place, box(one)])),
                                Object.fromEntries(pins.filter(one => own.includes(one.dataset.place)).map(one => [one.dataset.place, box(one)])),
                                pins.filter(one => !own.includes(one.dataset.place)).map(box)]; }""")
                    self.assertGreater(frame[1], max(one[3] for one in others), "under the whole of the map")
                    self.assertGreater(frame[1], region[3], "the frame round Uusimaa stands above its box")
                    self.assertTrue(frame[0] <= heading[0] and heading[1] >= frame[1] and heading[2] <= frame[2])
                    for one, name in labels.items():
                        self.assertTrue(pins[one][3] <= name[1] + 1 and name[1] < pins[one][3] + 8, one + ": under its own icon")
                        self.assertAlmostEqual(sum(name[::2]), sum(pins[one][::2]), delta=2, msg=one)
                        self.assertTrue(frame[0] < name[0] and name[2] < frame[2] and name[3] < frame[3], one + ": inside the box")
                        for other, taken in [*((n + " (name)", b) for n, b in labels.items() if n != one), *pins.items(), ("title", heading)]:
                            touches = name[0] < taken[2] and taken[0] < name[2] and name[1] < taken[3] - 1 and taken[1] < name[3] - 1
                            self.assertFalse(touches and other != one, "%s touches %s" % (one, other))

    def test_map_is_the_same_where_the_browser_does_not_know_container_units(self):
        """Telephones that stay on iOS 15: there the key grew over the land and the icons."""
        without = (SITE / "css" / "style.css").read_text(encoding="utf-8").replace("cqi", "none")
        for width in (320, 390, 768, 1280):
            found = []
            for style in (None, without):
                with self.open(size={"width": width, "height": 800}, style=style) as view:
                    found.append(view.evaluate("""() => {
                        const map = document.querySelector('.map').getBoundingClientRect();
                        return [...document.querySelectorAll('.pin, .map-key > * > *, .area-name, .hint, .south-title')].filter(one => one.offsetParent).flatMap(one => {
                            const b = one.getBoundingClientRect(); return [b.left - map.left, b.top - map.top, b.width, b.height]; }); }"""))
            with self.subTest(width):
                self.assertEqual(*map(len, found))
                self.assertLess(max(abs(one - other) for one, other in zip(*found)), 4)

    def test_name_in_the_enlarged_south_can_be_tapped(self):
        """With an icon and without one, and also the small Uusimaa on the map itself."""
        with self.open() as view:
            view.click(".area-name[data-place=vantaakerava]")
            self.assertEqual(view.inner_text("#place-name"), "Vantaa ja Kerava")
            view.check("input[name=layer][value=covid]", force=True)
            view.click(".area-name[data-place=itauusimaa]")
            self.assertEqual(view.inner_text(".bubble b"), "Itä-Uusimaa")
            view.check("input[name=layer][value=flu]", force=True)
            view.locator(".map path[data-place=lansiuusimaa]").first.click()
            self.assertEqual(view.inner_text(".bubble b"), "Länsi-Uusimaa")

    # ---- the sheet ----

    def test_sheet(self):
        with self.open() as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            sheet = view.locator(".sheet")
            self.assertEqual(lines_of(view.inner_text(".sheet-names")),
                             ["Influenssa", "koko Suomi", "Kohtalaisesti", "vähintään kaksinkertaistunut kahdessa viikossa"])
            self.assertEqual(self.sentence(view), ("72 viikkoa sadasta on ollut tätä rauhallisempia",
                                                   "Vertailussa viikot tammikuusta 2018. Kesät ovat mukana, korona-aika ei."))
            self.assertEqual(sheet.locator(".this-season").count(), 1)
            self.assertGreaterEqual(sheet.locator(".old-season").count(), 5)
            view.wait_for_selector(".sheet .help-list li")
            self.assertGreaterEqual(sheet.locator(".help-list li").count(), 3)
            self.assertTrue(sheet.locator(".source a").first.get_attribute("href").startswith("https://sampo.thl.fi/"))
            self.assertEqual(plain(view.inner_text(".count")), "740 todettua tapausta viikolla 51 (14.–20.12.)")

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

    def test_head_of_the_sheet_names_the_place_and_tells_the_change_in_the_past_tense(self):
        """Or a map of the area is left behind, and "rising" is read as a forecast. No change has no arrow."""
        said = {2: ("vähintään kaksinkertaistunut kahdessa viikossa", "at least doubled in two weeks"),
                1: ("noussut kahdessa viikossa", "up in two weeks"),
                0: ("ei selvää muutosta kahdessa viikossa", "no clear change in two weeks"),
                -1: ("laskenut kahdessa viikossa", "down in two weeks"),
                -2: ("vähintään puolittunut kahdessa viikossa", "at least halved in two weeks")}
        for direction, both in said.items():
            latest = site_samples.latest(force={"kymenlaakso": dict(levels=(3, 4, 0, None), directions=(direction, 1, 0, None), borrowed=("covid",))})
            for query, change, level, steady, borrowed, fog in (
                    ("?alue=kymenlaakso", both[0], "Paljon", ", ennallaan", ["Korona", "koko Suomi", "Harvinaisen paljon", said[1][0]],
                     ["Flunssa", "Kymenlaakso", "Ei mittaustietoa"]),
                    ("?alue=kymenlaakso&lang=en", both[1], "High", ", steady", ["Covid", "all Finland", "Unusually high", said[1][1]],
                     ["Colds", "Kymenlaakso", "Not measured"])):
                with self.subTest(direction=direction, query=query), self.open(query, latest=latest) as view:
                    for name, lines, arrows in (
                            ("flu", ["Influenssa" if "lang" not in query else "Flu", "Kymenlaakso", level + ("" if direction else steady), change], 1 if direction else 0),
                            ("covid", borrowed, 1), ("colds", fog, 0)):
                        view.click("[data-disease=%s]" % name)
                        self.assertEqual(lines_of(view.inner_text(".sheet-names")), lines)
                        self.assertEqual(view.locator(".sheet-names svg").count(), arrows)
                        self.assertEqual(plain(view.evaluate("""() => document.querySelector('.sheet').getAttribute('aria-labelledby').split(' ')
                            .map(id => document.getElementById(id).textContent).join(', ')""")), ", ".join(lines[:2]))
                        view.click(".sheet-close")
                        view.wait_for_selector(".sheet", state="hidden")

    def test_sheet_with_the_national_figure_tells_why(self):
        for query, text in (("?alue=kymenlaakso", "Kymenlaakso: ei omaa mittausta"),
                            ("?alue=kymenlaakso&lang=en", "Kymenlaakso: no measurement of its own")):
            with self.subTest(query), self.open(query) as view:
                view.click("[data-disease=covid]")
                self.assertEqual(view.inner_text(".sheet .not-own"), text)
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")
                view.click("[data-disease=flu]")
                self.assertEqual(view.locator(".sheet .not-own").count(), 0)

    def test_sheet_tells_in_one_line_what_the_disease_is(self):
        """From the advice file; without the line there, the sheet does without."""
        help_ = {"items": [{"icon": "home", "fi": "Kotona sairaana", "en": "Home when ill"}]}
        helps = {"flu": {**help_, "what": {"fi": "Vain todetut tapaukset.", "en": "Confirmed cases only."}}, "rsv": help_}
        for query, text in (("", "Vain todetut tapaukset."), ("?lang=en", "Confirmed cases only.")):
            with self.subTest(query), self.open(query, helps=helps) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .help-list li")
                self.assertEqual(view.locator(".sheet .what").all_inner_texts(), [text])
                self.assertTrue(view.evaluate("document.querySelector('.what').compareDocumentPosition(document.querySelector('.sentence')) & 4"), "before the sentence")
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")
                view.click("[data-disease=rsv]")
                view.wait_for_selector(".sheet .help-list li")
                self.assertEqual(view.locator(".sheet .what").count(), 0)

    def test_pictures_of_the_advice_do_not_look_like_buttons(self):
        with self.open() as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .help-list li")
            self.assertEqual(set(view.locator(".help-list li, .help-list li > *").evaluate_all(
                "all => all.map(one => getComputedStyle(one)).map(style => style.backgroundColor + ' ' + style.boxShadow + ' ' + style.borderTopWidth)")),
                {"rgba(0, 0, 0, 0) none 0px"})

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
        for query, names in (("", ["Mikä auttaa: Työterveyslaitos", "EU:n tautivirasto ECDC (englanniksi)", "THL: hengitystieinfektiot"]),
                             ("?lang=en", ["What helps: ECDC, the EU's disease agency", "ECDC on masks", "THL on respiratory infections"])):
            with self.subTest(query), self.open(query) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .help-list li")
                self.assertEqual(view.locator(".source a").all_inner_texts()[1:], names)

    def test_source_line_says_what_its_date_is(self):
        """A bare date could be the day of the sample, of publication or of the page, and "latest data 24 Dec" beside week 51
        that of the figures or of the update. For the register and the visits it is the day on which THL last updated its
        figures, for the wastewater that of the newest sample."""
        for query, lines in (
                ("", {"flu": "THL, tartuntatautirekisteri, päivitetty 23.12.", "covid": "THL, jätevesiseuranta, uusin näyte 14.12.",
                      "colds": "THL, terveysasemakäynnit, päivitetty 23.12.", "puumala": "THL, tartuntatautirekisteri, päivitetty 23.12."}),
                ("?lang=en", {"flu": "THL, Infectious Diseases Register, updated 23 Dec", "covid": "THL, wastewater surveillance, latest sample 14 Dec",
                              "colds": "THL, visits to health centres, updated 23 Dec", "puumala": "THL, Infectious Diseases Register, updated 23 Dec"})):
            told = {}
            with self.subTest(query), self.open(query) as view:
                for name in lines:
                    view.click("[data-disease=%s]" % name)
                    told[name] = plain(view.locator(".source a").first.inner_text())
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual(told, lines)

    def test_back_button_closes_the_sheet(self):
        with self.open("?alue=lappi") as view:
            view.click("[data-disease=colds]")
            view.wait_for_selector(".sheet[open]")
            view.go_back()
            view.wait_for_selector(".sheet", state="hidden")
            self.assertEqual(view.inner_text("#place-name"), "Lappi")

    def sentence(self, view):
        """The sentence, and the small line below it that tells what the weeks are compared with."""
        return plain(view.inner_text(".sentence")), " ".join(map(plain, view.locator(".compared").all_inner_texts()))

    def test_sentence_for_a_record_for_a_few_cases_and_for_none(self):
        latest = site_samples.latest()
        latest["now"]["fi"]["rsv"].update(level=1, pct=56, cases=0)         # none this week, some in the week before
        latest["now"]["fi"]["flu"].update(level=2, pct=82, cases=7)         # held down: 82 would be level 3 for flu
        latest["now"]["kainuu"]["rsv"].update(level=0, pct=0, cases=0)
        self.assert_sentences(latest, ("rsv", "flu", "covid"), {
            "": (("Vain muutamia tapauksia", ""),) * 2 + (
                ("Enemmän kuin kertaakaan vuoden 2025 alun jälkeen", "Aiemmat koronavuodet eivät ole mukana."),),
            "?lang=en": (("Only a few cases", ""),) * 2 + (
                ("More than at any time since the start of 2025", "The earlier covid years are not included."),),
            "?alue=kainuu": (("Ei tapauksia kahteen viikkoon", ""),),
            "?lang=en&alue=kainuu": (("No cases in two weeks", ""),),
        })

    def test_sentence_in_fog_gives_no_reason_that_may_be_false(self):
        """The measurements may be fresh and still too few, or left out."""
        self.assert_sentences(self.latest, ("colds",), {
            "?alue=ahvenanmaa": (("Mittaukset eivät riitä tason arvioimiseen", ""),),
            "?lang=en&alue=ahvenanmaa": (("Not enough measurements to give a level", ""),),
        })

    def test_one_case_and_one_visit_in_the_singular(self):
        latest = site_samples.latest()
        for place, number in (("fi", 1), ("kainuu", 2)):
            latest["now"][place]["flu"]["cases"] = latest["now"][place]["colds"]["cases"] = number
        for query, lines in (
                ("", ("1 todettu tapaus viikolla 51 (14.–20.12.)", "1 flunssakäynti terveysasemilla viikolla 51 (14.–20.12.)")),
                ("?alue=kainuu", ("2 todettua tapausta viikolla 51 (14.–20.12.)", "2 flunssakäyntiä terveysasemilla viikolla 51 (14.–20.12.)")),
                ("?lang=en", ("1 confirmed case in week 51 (14–20 Dec)", "1 visit to a health centre for a cold in week 51 (14–20 Dec)")),
                ("?lang=en&alue=kainuu", ("2 confirmed cases in week 51 (14–20 Dec)", "2 visits to health centres for colds in week 51 (14–20 Dec)"))):
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name, line in zip(("flu", "colds"), lines):
                    view.click("[data-disease=%s]" % name)
                    self.assertEqual(plain(view.inner_text(".count")), line)
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")

    def test_only_the_count_stands_below_the_chart(self):
        """A second figure of the latest week was held against the dot of the chart, which is a mean of two weeks.
        Wastewater has no count. Of a seasonal disease, and in fog, none is told."""
        with self.open("?alue=ahvenanmaa") as view:
            for name, counts in (("flu", 1), ("covid", 0), ("colds", 0), ("puumala", 0)):
                with self.subTest(name):
                    view.click("[data-disease=%s]" % name)
                    view.wait_for_selector(".sheet .plot svg")
                    self.assertEqual((view.locator(".sheet .count").count(), view.locator(".sheet dl").count()), (counts, 0))
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")

    def test_no_record_is_claimed_for_an_area(self):
        """An area is compared with the weeks of the whole country, not with its own."""
        latest = site_samples.latest(force={"lappi": dict(levels=(2, 1, 0, 4), record=("colds",))})
        latest["now"]["lappi"]["colds"]["pct"] = 100
        with self.open("?alue=lappi", latest=latest) as view:
            view.click("[data-disease=colds]")
            view.wait_for_selector(".sheet .plot svg")
            self.assertEqual(self.sentence(view), ("99 viikkoa sadasta on ollut tätä rauhallisempia",
                                                   "Vertailussa koko maan viikot tammikuusta 2023. Kesät ovat mukana. Alueen koko on otettu huomioon."))

    @staticmethod
    def beginnings():
        """{disease: the last day of the first week it is compared with}, from the years that the pipeline has stored."""
        weeks = {"covid": [rules.week_of(wastewater.METHOD_SINCE)]}
        for year in history.load(build.HISTORY, "register").values():
            for name, places in year["figures"].items():
                weeks.setdefault(name, []).extend(places["fi"])
        for year in history.load(build.HISTORY, "visits").values():
            weeks.setdefault("colds", []).extend(week for centre in year["figures"]["colds"].values() for week in centre)
        return {name: rules.last_day(min(found)) for name, found in weeks.items()}

    def test_line_under_the_sentence_tells_the_reference_that_the_code_uses(self):
        """Since when, and what is left out: the pandemic for the diseases that its measures held down, and the covid years
        before the present laboratory method. Summers are in it for all of them. "Since 2018" looked like a mistake beside
        "highest 2017-18" in the chart: the weeks begin in the middle of that winter. So a beginning in January is named."""
        begins = self.beginnings()
        self.assertEqual([name for name, day in begins.items() if day.month != 1], ["tbe"], "its first figure is from May 2018")
        latest = site_samples.latest(season=site_samples.SEASONAL)
        for name in site_samples.TILES:
            latest["now"]["fi"][name].update(level=1, pct=66, record=False)
        for name in site_samples.SEASONAL:
            latest["season"]["fi"][name].update(level=1, pct=66)
        for query, line, since, without_the_pandemic, without_the_covid_years in (
                ("", "Vertailussa viikot %s%d. Kesät ovat mukana%s.", ("vuodesta ", "tammikuusta "), ", korona-aika ei", ", aiemmat koronavuodet eivät"),
                ("?lang=en", "Compared with the weeks since %s%d. Summers are included%s.", ("", "January "), ", the pandemic weeks are not", ", the earlier covid years are not")):
            told, expected = {}, {}
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name in (*site_samples.TILES, *site_samples.SEASONAL):
                    left_out = without_the_covid_years if name == "covid" else without_the_pandemic if name in tiles.HELD_DOWN else ""
                    expected[name] = line % (since[begins[name].month == 1], begins[name].year, left_out)
                    view.click("[data-disease=%s]" % name)
                    told[name] = self.sentence(view)[1]
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual(told, expected)

    def test_sentence_tells_when_the_weeks_are_those_of_the_whole_country(self):
        """For the own figures of an area. A national figure, also where it stands in for an area, is compared with its own past."""
        latest = site_samples.latest(force={"fi": dict(levels=(2, 1, 1, 0)), "kainuu": dict(levels=(2, 1, 1, 0), borrowed=("covid",))})
        for place in ("fi", "kainuu"):
            latest["now"][place]["colds"]["pct"] = 0
            latest["season"][place]["puumala"].update(level=1, pct=66)
        calmer, least = "%d viikkoa sadasta on ollut tätä rauhallisempia", "Nyt yhtä vähän kuin hiljaisimpina viikkoina"
        covid = (calmer % 58, "Vertailussa viikot tammikuusta 2025. Kesät ovat mukana, aiemmat koronavuodet eivät.")
        self.assert_sentences(latest, ("flu", "covid", "colds", "puumala"), {
            "": ((calmer % 72, "Vertailussa viikot tammikuusta 2018. Kesät ovat mukana, korona-aika ei."), covid,
                 (least, "Vertailussa viikot tammikuusta 2023. Kesät ovat mukana."), (calmer % 66, "Vertailussa viikot tammikuusta 2018. Kesät ovat mukana.")),
            "?alue=kainuu": ((calmer % 72, "Vertailussa koko maan viikot tammikuusta 2018. Kesät ovat mukana, korona-aika ei. Alueen koko on otettu huomioon."), covid,
                             (least, "Vertailussa koko maan viikot tammikuusta 2023. Kesät ovat mukana. Alueen koko on otettu huomioon."),
                             (calmer % 66, "Vertailussa koko maan viikot tammikuusta 2018. Kesät ovat mukana. Alueen koko on otettu huomioon.")),
        })
        calmer, least = "%d of 100 weeks have been calmer than this", "As little now as in the quietest weeks"
        covid = (calmer % 58, "Compared with the weeks since January 2025. Summers are included, the earlier covid years are not.")
        self.assert_sentences(latest, ("flu", "covid", "colds", "puumala"), {
            "?lang=en": ((calmer % 72, "Compared with the weeks since January 2018. Summers are included, the pandemic weeks are not."), covid,
                         (least, "Compared with the weeks since January 2023. Summers are included."),
                         (calmer % 66, "Compared with the weeks since January 2018. Summers are included.")),
            "?lang=en&alue=kainuu": ((calmer % 72, "Compared with the weeks of all Finland since January 2018. Summers are included, the pandemic weeks are not. "
                                                   "The size of the area is taken into account."), covid,
                                     (least, "Compared with the weeks of all Finland since January 2023. Summers are included. The size of the area is taken into account."),
                                     (calmer % 66, "Compared with the weeks of all Finland since January 2018. Summers are included. The size of the area is taken into account.")),
        })

    def test_sentence_for_one_week_and_for_less_than_one(self):
        latest = site_samples.latest()
        for place in ("fi", "kainuu"):
            latest["now"][place]["flu"].update(level=0, pct=1.9, cases=40)
            latest["now"][place]["rsv"].update(level=0, pct=0.9, cases=40)
        for query, whose, size in (("", "", ""), ("?alue=kainuu", "koko maan ", " Alueen koko on otettu huomioon.")):
            compared = "Vertailussa %sviikot tammikuusta 2018. Kesät ovat mukana, korona-aika ei.%s" % (whose, size)
            self.assert_sentences(latest, ("flu", "rsv"), {query: (
                ("1 viikko sadasta on ollut tätä rauhallisempi", compared), ("Nyt yhtä vähän kuin hiljaisimpina viikkoina", compared))})
        compared = "Compared with the weeks since January 2018. Summers are included, the pandemic weeks are not."
        self.assert_sentences(latest, ("flu", "rsv"), {"?lang=en": (
            ("1 of 100 weeks has been calmer than this", compared), ("As little now as in the quietest weeks", compared))})

    def assert_sentences(self, latest, names, said):
        """`said` is {query: the sentence of each of `names` with the lines below it}. The last of them comes with the chart."""
        for query, texts in said.items():
            with self.subTest(query), self.open(query, latest=latest) as view:
                for name, text in zip(names, texts):
                    view.click("[data-disease=%s]" % name)
                    view.wait_for_selector(".sheet .plot svg")
                    self.assertEqual(self.sentence(view), text)
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")

    def test_size_of_an_area_is_told_where_its_own_figure_is_compared(self):
        """Visitors asked how a small area can be held against the whole country. The line stands right under the one on the
        comparison, for cases, visits and wastewater alike, and nowhere else: not for the whole country, not where its figure
        or its chart stands in for that of the area, and not where nothing is compared."""
        latest = site_samples.latest(force={"helsinki": dict(levels=(2, 1, 2, 2)), "kainuu": dict(levels=(2, 1, 1, None), borrowed=("covid",))})
        latest["now"]["helsinki"]["rsv"].update(level=0, cases=1)
        series = {**self.series, "rsv": {**self.series["rsv"], "kainuu": {"2025": [[40, 0.5], [41, 0]], "2026": [[40, 0], [41, 1.5]]}}}
        for language, line in (("fi", "Alueen koko on otettu huomioon."), ("en", "The size of the area is taken into account.")):
            for place, expected in (
                    ("fi", dict.fromkeys(site_samples.TILES, 1)),
                    ("helsinki", {"flu": 2, "covid": 2, "rsv": 0, "colds": 2}),             # of RSV only a case
                    ("kainuu", {"flu": 2, "covid": 1, "rsv": 1, "colds": 0})):              # national figure, national chart, fog
                with self.subTest(language, place=place), self.open("?lang=%s&alue=%s" % (language, place), latest, series) as view:
                    told = {}
                    for name in expected:
                        view.click("[data-disease=%s]" % name)
                        view.wait_for_selector(".sheet .plot svg")
                        order = view.evaluate("[...document.querySelector('.sheet-body').children].map(one => one.classList[one.classList.length - 1])")
                        told[name] = order[order.index("sentence") + 1:order.index("chart-place")].count("compared")
                        last = " ".join(view.locator(".sheet-body > .compared, .sentence").last.inner_text().split())
                        self.assertEqual(last == line, told[name] == 2, (name, last))
                        view.click(".sheet-close")
                        view.wait_for_selector(".sheet", state="hidden")
                    self.assertEqual(told, expected)

    def test_national_chart_where_an_area_has_only_single_cases(self):
        """It shows the steps of the country as well, not those of the area. The heading says whose chart it is, so the title
        does not say it again."""
        few ={"fi": self.series["puumala"]["fi"], "kymenlaakso": {"2025": [[40, 0.5], [41, 0]], "2026": [[40, 0], [41, 1.5]]}}
        latest = site_samples.latest()
        latest["season"]["fi"]["puumala"]["edges"] = [1, 2, 3, 9000]                 # the last one is far above the chart
        latest["season"]["kymenlaakso"]["puumala"]["edges"] = [6000, 7000, 8000, 9000]
        for places, headings, title, bands in ((few, ["Koko Suomi"], "Todetut tapaukset, 2 viikon keskiarvo", 4),
                                               (self.series["puumala"], [], "Kymenlaakso: todetut tapaukset, 2 viikon keskiarvo", 1)):
            with self.subTest(title), self.open("?alue=kymenlaakso", latest, {**self.series, "puumala": places}) as view:
                view.click("[data-disease=puumala]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".chart-place .chart-whole").all_inner_texts(), headings)
                self.assertEqual(plain(view.inner_text(".chart-title")), title)
                self.assertEqual(view.locator(".plot .band").count(), bands)

    def test_weeks_of_the_chart_are_matched_by_their_number(self):
        """After a week 53 every week stands one place later in its season than in the other years."""
        def season(last, until):
            """Every mean is 10, but 20 in weeks 1 and 2."""
            return [[w, 30 if w == 1 else 10] for w in (*range(27, last + 1), *range(1, until + 1))]
        usual = {"52": ["10,0", "10,0"], "1": ["20,0", "20,0"], "2": ["20,0", "20,0"], "3": ["10,0", "10,0"]}
        for name, seasons, extra, before_new_year in (
                ("now", {"2025": season(52, 26), "2026": season(53, 3)}, ["28.12.", "10,0", "–"], ["Viikko 53", "10,0"]),
                ("once before", {"2020": season(53, 26), "2025": season(52, 3)}, ["–", "–", "10,0"], ["Viikko 52", "10,0", "10,0"])):
            with self.subTest(name), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.click(".numbers summary")
                view.wait_for_selector(".numbers tbody tr")
                rows = view.locator(".numbers tbody tr").evaluate_all("all => all.map(row => [...row.cells].map(cell => cell.textContent))")
                self.assertEqual([row[0] for row in rows], [str(w) for w in (*range(27, 54), *range(1, 27))])
                self.assertEqual({week: numbers for week, _, *numbers in rows if week in usual}, usual)
                self.assertEqual({week: rest for week, *rest in rows}["53"], extra, "its Monday, and a dash where a season has no such week")
                view.evaluate("document.querySelector('.numbers summary').click()")       # the table goes again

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
            "all => all.map(row => [row.cells[0].textContent, row.cells[2].textContent.replace(/\\u00a0/g, ' ')])")
        view.click(".sheet-close")
        view.wait_for_selector(".sheet", state="hidden")
        return {week: number for week, number in rows if number != "–"}

    def test_page_behind_does_not_shine_through_the_sheet(self):
        """Between the head and the body, where heights are not whole pixels; and at the round corners, which Chrome
        filled with a pale colour once the table was open, as long as the sheet itself had a background."""
        with self.open(size={"width": 390, "height": 844}) as view:
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            self.assertGreaterEqual(view.evaluate("""document.querySelector('.sheet-head').getBoundingClientRect().bottom -
                document.querySelector('.sheet-body').getBoundingClientRect().top"""), 1)
            box = view.locator(".sheet").bounding_box()

            def corner():
                return Image.open(io.BytesIO(view.screenshot())).convert("RGB").getpixel((round(box["x"]) + 2, round(box["y"]) + 2))
            before = corner()
            view.click(".numbers summary")
            view.wait_for_selector(".numbers-scroll")
            view.wait_for_timeout(300)
            self.assertEqual(view.locator(".sheet").bounding_box(), box)
            self.assertLess(max(abs(one - other) for one, other in zip(corner(), before)), 5)

    def test_table_opens_at_the_present_week(self):
        """It used to open at week 27. The weeks before the present one stand above it, and the box shows that it scrolls."""
        for query, size, monday in (("", PHONE, "14.12."), ("?lang=en", {"width": 1280, "height": 800}, "14 Dec")):
            with self.subTest(query), self.open(query, size=size) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                view.click(".numbers summary")
                view.wait_for_selector(".numbers tbody tr")
                self.assertEqual(view.get_attribute(".numbers-scroll", "aria-labelledby"), view.get_attribute(".numbers-title", "id"))
                now = view.locator(".numbers tr[aria-current]")
                self.assertEqual([plain(one) for one in now.locator("th, td").all_inner_texts()[:2]], ["51", monday])
                view.wait_for_timeout(400)
                box, sheet, head, rows, at = view.evaluate("""() => {
                    const box = one => { const b = one.getBoundingClientRect(); return [b.top, b.bottom]; }, $ = name => document.querySelector(name);
                    const rows = [...document.querySelectorAll('.numbers tbody tr')];
                    return [box($('.numbers-scroll')), box($('.sheet')), box($('.sheet-head')), rows.map(box), rows.findIndex(row => row.hasAttribute('aria-current'))]; }""")
                self.assertTrue(head[1] <= box[0] and box[1] <= sheet[1], "the whole box is in sight")
                self.assertTrue(rows[at][1] <= box[1] and rows[at - 5][0] >= box[0], "the present week with at least five weeks before it")
                self.assertTrue(rows[at + 1][1] <= box[1], "and the next one")
                self.assertEqual(sum(1 for top, bottom in rows if top < box[1] - 4 and bottom > box[1] + 4), 1, "a row is cut by the lower edge")

                def more():
                    return set(view.get_attribute(".numbers-box", "class").split()) - {"numbers-box"}
                self.assertEqual(more(), {"more-above", "more-below", "more-right"})
                view.evaluate("document.querySelector('.numbers-scroll').scrollTo(0, 0)")
                view.wait_for_selector(".numbers-box:not(.more-above)")
                self.assertEqual(more(), {"more-below", "more-right"})
                view.evaluate("document.querySelector('.numbers-scroll').scrollTo(9999, 9999)")
                view.wait_for_selector(".numbers-box:not(.more-below)")
                self.assertEqual(more(), {"more-above"})

    def test_title_of_the_chart_is_short_and_names_the_area_first(self):
        """The unit stands where the figures are: in the caption of the table and in the description for screen readers."""
        finnish = (("todetut tapaukset, 2 viikon keskiarvo", "Todettuja tapauksia viikossa / 100 000 asukasta, 2 viikon keskiarvo"),
                   ("koronavirus jätevedessä, 2 näytteen keskiarvo",
                    "Koronavirusta jätevedessä, miljoonaa RNA-kopiota / 1 000 henkilöä / vrk, 2 näytteen keskiarvo"),
                   ("flunssakäynnit terveysasemilla, 2 viikon keskiarvo",
                    "Flunssakäyntejä terveysasemilla viikossa / 100 000 asukasta, 2 viikon keskiarvo"))
        english = (("confirmed cases, two-week average", "Confirmed cases a week per 100 000 people, two-week average"),
                   ("covid virus in wastewater, average of two samples",
                    "Covid virus in wastewater, millions of RNA copies per 1 000 people a day, average of two samples"),
                   ("visits to health centres for colds, two-week average",
                    "Visits to health centres for colds a week per 100 000 people, two-week average"))
        latest = site_samples.latest(force={"kainuu": dict(levels=(2, 4, 1, 0), borrowed=("covid",))})
        for query, areas, texts in (("", ("Koko Suomi",) * 3, finnish), ("?alue=kainuu", ("Kainuu", "Koko Suomi", "Kainuu"), finnish),
                                    ("?lang=en", ("All Finland",) * 3, english), ("?lang=en&alue=kainuu", ("Kainuu", "All Finland", "Kainuu"), english)):
            with self.subTest(query), self.open(query, latest=latest) as view:
                told = []
                for name in ("flu", "covid", "colds"):
                    view.click("[data-disease=%s]" % name)
                    view.wait_for_selector(".sheet .plot svg")
                    view.evaluate("document.querySelector('.numbers summary').click()")
                    view.wait_for_selector(".numbers-title")
                    told.append((plain(view.inner_text(".chart-title")), plain(view.inner_text(".numbers-title")),
                                 plain(view.get_attribute(".plot", "aria-label")).split(". ")[0]))
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual(told, [("%s: %s" % (area, short), unit, unit) for area, (short, unit) in zip(areas, texts)])

    def test_scale_of_the_chart_is_in_its_bands_and_not_in_figures(self):
        """The figures stand in the reading, in the table and in the description for screen readers."""
        latest = site_samples.latest()
        latest["now"]["fi"]["colds"].update(level=None, pct=None, dir=None, edges=None)           # fog, so there are no bands either
        found = {}
        with self.open(latest=latest) as view:
            for name in ("flu", "covid", "colds"):
                view.click("[data-disease=%s]" % name)
                view.wait_for_selector(".sheet .plot svg")
                found[name] = view.evaluate("""() => {
                    const all = name => [...document.querySelectorAll('.plot ' + name)], left = list => Math.min(...list.map(one => one.getBBox().x));
                    return [all('svg text').map(one => one.textContent), all('.base').length, left(all('.band, .base')), left(all('svg text'))]; }""")
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")
        for name, (words, base, chart, text) in found.items():
            with self.subTest(name):
                self.assertEqual([one for one in words if any(sign.isdigit() for sign in one) and not one.startswith("vk") and "–" not in one], [],
                                 "only a week and the seasons have figures")
                self.assertEqual(base, 1)
                self.assertLessEqual(chart, 1, "the chart takes the whole width")
                self.assertGreaterEqual(text, 0, "the name of the first month is whole")

    def test_word_now_has_the_symbol_of_the_level_beside_it(self):
        """So the dot says the same as the head of the sheet, also in a band that is too low for a symbol of its own. It lies
        on its sky, as on the map: a pale cloud is lost among the lines."""
        latest = site_samples.latest(force={"fi": dict(levels=(3, 4, 0, None), directions=(2, 1, 0, None))})
        for width in (320, 390, 1280):
            found = {}
            with self.subTest(width), self.open(latest=latest, size={"width": width, "height": 800}) as view:
                for name in site_samples.TILES:
                    view.click("[data-disease=%s]" % name)
                    view.wait_for_selector(".sheet .plot svg")
                    found[name] = view.evaluate("""() => {
                        const all = name => [...document.querySelectorAll('.plot ' + name)];
                        return [all('.now-symbol').map(one => one.classList[1] + ' ' + one.querySelector('image').getAttribute('href')),
                            ...['.last', '.now-symbol', '.dot'].map(name =>
                            all(name).map(one => { const b = one.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; })[0])]; }""")
                    view.click(".sheet-close")
                    view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual({name: symbols for name, (symbols, *_) in found.items()},
                                 {"flu": ["s3 icons/dark/10.svg"], "covid": ["s4 icons/dark/11.svg"], "rsv": ["s0 icons/01d.svg"], "colds": []})
                for name, (_, word, sign, dot) in found.items():
                    if sign:
                        self.assertTrue(0 <= sign[0] - word[2] <= 5, "right after the word: " + name)
                        self.assertAlmostEqual((sign[1] + sign[3]) / 2, (word[1] + word[3]) / 2, delta=2, msg=name)
                        self.assertTrue(sign[2] <= dot[0] or sign[0] >= dot[2] or sign[3] <= dot[1] + 3, "clear of the dot: " + name)

    def test_chart_draws_the_two_week_mean_that_the_level_rests_on(self):
        year = [[w, 10] for w in (*range(27, 53), *range(1, 26))]
        flu = {"2025": year + [[26, 30]], "2026": [[27, 50], [28, 50], [49, 10], [50, 20], [51, 40]]}
        for query, now, spoken in (("", "nyt", "Tämä kausi, vk 51: 30,0. Aiemmat kaudet, korkein 2025–26: 20,0."),
                                   ("?lang=en", "now", "This season, week 51: 30.0. Earlier seasons, highest 2025–26: 20.0.")):
            with self.subTest(query), self.open(query, series={**self.series, "flu": {"fi": flu}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.text_content(".plot .last"), now, "a figure here would differ from the one below the chart")
                self.assertIn(spoken, view.get_attribute(".plot", "aria-label").replace("\u00a0", " "))
                view.focus(".plot")
                view.keyboard.press("Home")
                self.assertEqual(view.inner_text(".tip .is-now strong").replace(",", "."), "40.0")     # of weeks 26 and 27
                view.keyboard.press("Escape")
                view.click(".sheet-close")
                view.wait_for_selector(".sheet", state="hidden")
                self.assertEqual(self.numbers(view, "flu")["28"].replace(",", "."), "50.0")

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
                    return [all('.band-symbol').map(one => [one.getAttribute('href'), box(one)]), all('.band').map(box),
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

    # two low lines: with three or more earlier seasons only the highest has a name, and only where there is room for it
    LOW = {"2023": [[w, 1] for w in range(27, 53)], "2024": [[w, 1] for w in range(27, 53)]}

    def test_every_line_has_its_name_with_one_or_two_earlier_seasons(self):
        """Of its own line only, clear of this season's line, of the dot and of the other words."""
        year = (*range(27, 53), *range(1, 27))
        wave = [[w, max(0, 100 - 4 * abs(at - 32))] for at, w in enumerate(year)]
        winter = [[w, 30 + 3 * w] for w in range(1, 27)]
        rising = [[w, 4.2 * (w - 26)] for w in range(27, 52)]
        for name, seasons in (("like covid", {"2024": winter, "2025": wave, "2026": rising}),
                              ("one", {"2025": wave, "2026": rising}),
                              ("under this season", {"2025": rising, "2026": [[w, 1.04 * v] for w, v in rising]}),
                              ("all close, a whole year", {"2024": wave, "2025": [[w, 0.97 * v] for w, v in wave], "2026": [[w, 1.05 * v] for w, v in wave]})):
            for width in (320, 390, 1280):
                with self.subTest(name, width=width), self.open(series={**self.series, "flu": {"fi": seasons}}, size={"width": width, "height": 800}) as view:
                    view.click("[data-disease=flu]")
                    view.wait_for_selector(".sheet .plot svg")
                    names, crossed, touching, nearest, outside = view.evaluate("""() => {
                        const all = name => [...document.querySelectorAll('.plot ' + name)], svg = document.querySelector('.plot svg');
                        const box = one => { const b = one.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; };
                        const along = path => { const long = path.getTotalLength(); return Array.from({length: Math.ceil(long)}, (_, i) => path.getPointAtLength(i)); };
                        const names = all('.name'), now = along(all('.this-season')[0]), old = all('.old-season').map(one => [one.dataset.season, along(one)]);
                        const inside = (p, b) => p.x > b[0] && p.x < b[2] && p.y > b[1] && p.y < b[3];
                        const others = one => [...names, ...all('.last'), ...all('.dot')].filter(other => other !== one).map(box);
                        const far = (b, line) => Math.min(...line.map(p => Math.hypot(p.x - (b[0] + b[2]) / 2, p.y - (b[1] + b[3]) / 2)));
                        return [names.map(one => one.textContent).sort(),
                                names.filter(one => now.some(p => inside(p, box(one)))).length,
                                names.filter(one => others(one).some(b => { const a = box(one); return a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]; })).length,
                                names.filter(one => old.sort((a, b) => far(box(one), a[1]) - far(box(one), b[1]))[0][0] !== one.dataset.season).length,
                                names.filter(one => { const b = box(one); return b[0] < 0 || b[1] < 0 || b[2] > svg.clientWidth; }).length]; }""")
                    self.assertEqual(names, ["%s–%02d" % (year, int(year[2:]) + 1) for year in sorted(seasons)[:-1]])
                    self.assertEqual((touching, outside), (0, 0), "names that touch something, names over the edge")
                    if not name.startswith("all close"):
                        self.assertEqual((crossed, nearest), (0, 0), "names on this season's line, names nearer to another line")

    def test_labels_of_the_chart_do_not_touch(self):
        one = {**self.LOW, "2025": [[w, 10 * (w - 26)] for w in range(27, 53)], "2026": [[w, 10.4 * (w - 26)] for w in range(27, 52)]}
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
        for top, query, names in ((100, "", []), (103, "", []), (80, "", ["korkein 2025–26"]), (80, "?lang=en", ["highest 2025–26"])):
            seasons = {**self.LOW, "2025": hill(100, range(27, 53)), "2026": hill(top, range(27, 52))}
            with self.subTest(query, top=top), self.open(query, series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".plot .name").all_text_contents(), names)

    def test_old_name_does_not_stand_beside_the_dot_of_this_season(self):
        """There it would seem to name the dot. On a wider screen there is room for both."""
        year = (*range(27, 53), *range(1, 27))
        seasons = {**self.LOW, "2025": [[w, 100 - 4 * abs(at - 34)] for at, w in enumerate(year)], "2026": [[w, 4.2 * (w - 26)] for w in range(27, 52)]}
        for width, names in ((320, 0), (390, 1)):
            with self.subTest(width), self.open(series={**self.series, "flu": {"fi": seasons}}, size={"width": width, "height": 800}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                self.assertEqual(view.locator(".plot .name").count(), names)

    def test_word_at_the_last_point_stands_clear_of_its_own_line(self):
        """With the symbol beside it."""
        autumn, year = range(27, 52), (*range(27, 54), *range(1, 26))
        for name, points, place in (("rising", [[w, 10 * (w - 26)] for w in autumn], "left"),
                                    ("level", [[w, 0] for w in autumn], "right"),
                                    ("level to the edge", [[w, 0] for w in year], "above")):
            seasons = {"2025": [[w, 90] for w in range(27, 53)], "2026": points}
            with self.subTest(name), self.open(series={**self.series, "flu": {"fi": seasons}}) as view:
                view.click("[data-disease=flu]")
                view.wait_for_selector(".sheet .plot svg")
                word, sign, dot, crossed = view.evaluate("""() => {
                    const box = name => { const b = document.querySelector('.plot ' + name).getBBox(); return [b.x, b.x + b.width, b.y, b.y + b.height]; };
                    const line = document.querySelector('.plot .this-season'), long = line.getTotalLength();
                    const along = Array.from({length: Math.ceil(long)}, (_, i) => line.getPointAtLength(i));
                    const word = box('.last'), sign = box('.now-symbol');
                    return [word, sign, box('.dot'), along.filter(p => p.x > word[0] && p.x < sign[1] && p.y > sign[2] + 1 && p.y < sign[3] - 1).length]; }""")
                both = (word[0], sign[1], min(word[2], sign[2]), max(word[3], sign[3]))
                found = "left" if both[1] < dot[0] else "right" if both[0] > dot[1] else "above" if both[3] <= dot[2] + 3 else "over"
                self.assertEqual(found, place)
                self.assertEqual(crossed, 0, "the line runs through neither of them")
                self.assertLessEqual(sign[1], view.evaluate("document.querySelector('.plot svg').clientWidth"))

    # ---- language and place ----

    def test_language_switch(self):
        with self.open() as view:
            view.click("#language")
            self.assertEqual(view.get_attribute("html", "lang"), "en")
            self.assertEqual(view.title(), "Disease Weather")
            self.assertIn("Unusually high", view.inner_text("#now-word"))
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
                view.wait_for_selector("html.js article")           # by then its script has set the ways back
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
            with self.subTest(holds), self.open(held=[], holds=holds, ready=ready, stopped=True) as view:
                if opens:
                    view.click(opens)
                before = seen(view)
                self.assertNotEqual(before, text)
                view.clock.fast_forward(19900)
                view.wait_for_timeout(200)
                self.assertEqual(seen(view), before)
                view.clock.fast_forward(200)
                for _ in range(100):
                    if seen(view) == text:
                        break
                    view.wait_for_timeout(100)
                self.assertEqual(seen(view), text)

    def test_without_javascript_the_message_stands_under_the_header(self):
        with self.open(java_script_enabled=False, ready=".noscript") as view:
            self.assertLess(view.locator(".noscript").bounding_box()["y"], 100)
            self.assertFalse(view.is_visible("#place-name"), "nothing is on its way")

    def test_note_on_old_sources(self):
        """Wastewater is old after 14 days, for its newest sample is often that old when the next report comes; the others after 10."""
        def note(query="", **days):
            """What the page says on 24 December when a source is so many days old and the others two."""
            updated = {name: "2026-12-%02d" % (24 - days.get(name, 2)) for name in ("register", "visits", "wastewater", "maripoc")}
            with self.open(query, latest=site_samples.latest(updated=updated)) as view:
                return plain(view.inner_text("#old")) if view.is_visible("#old") else None
        for source, limit, name in (("wastewater", 14, "jätevesi"), ("register", 10, "tartuntatautirekisteri"),
                                    ("visits", 10, "terveysasemakäynnit"), ("maripoc", 10, "pikatestit")):
            with self.subTest(source):
                self.assertIsNone(note(**{source: limit}))
                self.assertEqual(note(**{source: limit + 1}), "Vanhaa tietoa: %s (%d.12.)" % (name, 23 - limit))
        self.assertEqual(note("?lang=en", wastewater=15, maripoc=11), "Old data: wastewater (9 Dec), quick tests (13 Dec)")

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
        latest = site_samples.latest(force={"kymenlaakso": dict(levels=(1, 4, 1, 1), borrowed=("covid",))})
        latest["season"]["kymenlaakso"]["puumala"].update(level=4, dir=2)
        for query in ("", "?alue=kymenlaakso", "?alue=kymenlaakso&lang=en"):
            with self.subTest(query), self.open(query, latest=latest) as view:
                view.evaluate("""() => {
                    document.documentElement.style.fontSize = '200%';
                    return new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))); }""")     # the bubble moves before the next picture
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
                self.assertEqual([found.count(one) == 1 for one in found], [i == chosen for i in range(4)])
            view.locator("#strip button").nth(2).click()
            self.assertEqual([one != "0px" for one in colours("#strip button", "borderTopWidth")], [i == 2 for i in range(10)], "the chosen week")
            view.click("[data-disease=flu]")
            view.wait_for_selector(".sheet .plot svg")
            self.assertNotEqual(colours(".sheet"), ["rgba(0, 0, 0, 0)"], "the page behind does not shine through")
            self.assertEqual(len(set(colours(".chart-key i"))), 2)

    def test_large_enough_to_tap(self):
        with self.open() as view:
            small = view.evaluate("""[...document.querySelectorAll('button:not(.pin, .strip *), a.top-link, .place, .layers label')]
                .filter(e => e.offsetParent).map(e => [e.id || e.className, e.getBoundingClientRect()])
                .filter(e => e[1].width < 43.9 || e[1].height < 43.9).map(e => e[0])""")
            self.assertEqual(small, [])
            weeks = view.locator(".strip button").evaluate_all("all => all.map(one => one.getBoundingClientRect()).map(b => [b.width, b.height])")
            self.assertTrue(all(wide > 24 and high > 44 for wide, high in weeks), "ten of them share the width of a phone")

    # ---- the About page ----

    def about(self, view, language):
        """The whole text of one language on one line, seen or not."""
        return " ".join(plain(view.locator("article[lang=%s]" % language).text_content()).split())

    def first_years(self):
        """Of the comparisons, by where the figures come from. The pipeline itself is needed here only."""
        import build
        return {**build.FIRST_YEAR, "wastewater": build.wastewater.METHOD_SINCE.isocalendar()[0]}

    def test_about_page_in_both_languages(self):
        with self.open(page="tietoa.html") as view:
            self.assertTrue(view.is_visible("article[lang=fi]"))
            self.assertFalse(view.is_visible("article[lang=en]"))
            view.click("#language")
            self.assertTrue(view.is_visible("article[lang=en]"))
            self.assertFalse(view.is_visible("article[lang=fi]"))
            for language, kept in (
                    ("fi", ("Yr/NRK", "sen neljästä taudista, jonka taso on korkein",
                            "Se tallentaa laitteesi IP-osoitteen ja ehkä myös valitsemasi alueen")),
                    ("en", ("Yr/NRK", "whichever of four diseases is on the highest level",
                            "It stores the IP address of your device and perhaps also the area you have chosen"))):
                for text in kept:
                    with self.subTest(language, text=text):
                        self.assertIn(text, self.about(view, language))
                self.assertEqual(view.locator("article[lang=%s] a[href*='ili_hvakartta']" % language).count(), 1, "THL's own levels of flu")
            built = "one => [...one.querySelectorAll('h1, h2, p, li, tr, th, td, a')].map(part => part.tagName).join(' ')"
            self.assertEqual(*(view.locator("article[lang=%s]" % one).evaluate(built) for one in ("fi", "en")), "the two say the same")

    def test_about_page_is_short(self):
        """It is read on a phone. A word is whatever stands between two spaces once every tag is one."""
        page = (SITE / "tietoa.html").read_text(encoding="utf-8")
        for language, most in (("fi", 720), ("en", 1090)):
            with self.subTest(language):
                article = re.search(r'<article[^>]* lang="%s">(.*?)</article>' % language, page, re.S).group(1)
                self.assertLessEqual(len(re.sub(r"<[^>]+>", " ", article).split()), most)

    def test_about_page_tells_the_levels_as_the_code_has_them(self):
        """The words of text.js, and the limits of rules.py: those of the other diseases and those of flu.
        The rule that only covid has stands right under the storm."""
        both = rules.LEVEL_EDGES, rules.OWN_EDGES["flu"]
        with self.open(page="tietoa.html") as view:
            for language, under, storm, own in (
                    ("fi", "alle %d", "Korona saa ukkosen vain, kun sen luku on korkein vuoden %d alun jälkeen.", "Influenssalla on omat rajat, jotta"),
                    ("en", "under %d", "Covid gets a thunderstorm only when its figure is the highest since the start of %d.", "Flu has limits of its own, so that")):
                words = view.evaluate("one => [...Tautisaa.words[one].levels, Tautisaa.words[one].fog]", language)
                rows = view.locator("article[lang=%s] .levels tbody tr" % language).evaluate_all(
                    "all => all.map(row => [...row.cells].map(cell => cell.textContent.trim()))")
                limits = [[under % edges[0], *("%d\u2013%d" % (low, high - 1) for low, high in zip(edges, edges[1:])),
                           "%d\u2013100" % edges[-1]] for edges in both]
                with self.subTest(language):
                    self.assertEqual([row[0] for row in rows], [*words[:5], storm % self.first_years()["wastewater"], words[5]])
                    self.assertEqual(view.locator("article[lang=%s] .levels td[colspan='3']" % language).evaluate("cell => getComputedStyle(cell).textAlign"),
                                     "left", "a sentence, and no figure")
                    self.assertEqual([tuple(row[1:]) for row in rows[:5]], list(zip(*limits)))
                    self.assertIn(own, view.locator("article[lang=%s] .levels + p" % language).text_content(), "why there are two columns")

    def test_about_page_says_since_when_a_disease_is_compared(self):
        years = self.first_years()
        self.assertEqual(sorted(years.values()), [2018, 2023, 2025])
        with self.open(page="tietoa.html") as view:
            for language, since in (("fi", "vertailu alkaa tammikuusta %d"), ("en", "comparison starts in january %d")):
                for source, year in years.items():
                    with self.subTest(language, source=source):
                        self.assertIn(since % year, self.about(view, language).lower())

    def test_about_page_calls_the_parts_as_the_front_page_does(self):
        picked = """one => [...['season', 'weeks', 'quick', 'whole', 'other'].map(name => Tautisaa.words[one][name]),
                           Tautisaa.words[one].quickNote(true), Tautisaa.words[one].against('')]"""
        with self.open(page="tietoa.html") as view:
            for language, quoted in (("fi", "\u201d%s\u201d"), ("en", "\u201c%s\u201d")):
                *parts, whole, other, note, compared = map(plain, view.evaluate(picked, language))
                bold = [name.rstrip(":") for name in view.locator("article[lang=%s] b" % language).all_text_contents()]
                for part in parts:
                    with self.subTest(language, part=part):
                        self.assertIn(part, bold)
                for words in (quoted % whole, quoted % other, note, compared.lstrip(". ")):
                    with self.subTest(language, words=words):
                        self.assertIn(words.lower(), self.about(view, language).lower())

    def test_about_page_has_an_arrow_for_a_change_and_a_word_for_none(self):
        """Each arrow with the words that it has on the front page. They stand beside it, so a screen reader passes over it."""
        changes = ["2", "1", "-1", "-2"]
        with self.open(page="tietoa.html") as view:
            for language, quoted in (("fi", "\u201d%s\u201d"), ("en", "\u201c%s\u201d")):
                names = view.evaluate("one => Tautisaa.words[one].dirs", language)
                with self.subTest(language):
                    told = view.locator("article[lang=%s] .arrow-list li" % language).all_text_contents()
                    self.assertEqual([line.strip().split(": ")[0] for line in told], [names[one] for one in changes])
                    self.assertEqual(view.locator("article[lang=%s] .arrow-list li > svg:first-child" % language).evaluate_all(
                        """(all, changes) => all.map(one => [changes.find(change => Tautisaa.icon('dir' + change).innerHTML === one.innerHTML),
                            one.getAttribute('aria-hidden')])""", changes), [[one, "true"] for one in changes])
                    self.assertIn(quoted % names["0"], self.about(view, language))

    def test_about_page_says_what_counts_in_the_main_picture_of_an_area(self):
        """Right after the sentence on the four diseases, which is all that the whole country needs."""
        with self.open(page="tietoa.html") as view:
            for language, begins, line in (("fi", "Iso kuva", "Alueen sivulla mukana ovat vain siellä mitatut taudit."),
                                           ("en", "The main picture", "On the page of an area, only the diseases measured there count.")):
                with self.subTest(language):
                    item = view.locator("article[lang=%s] li" % language, has=view.locator("b", has_text=re.compile("^%s$" % begins)))
                    self.assertEqual(item.count(), 1)
                    self.assertRegex(" ".join(item.text_content().split()), r"^%s [^.]*\. %s$" % (begins, re.escape(line)))

    def test_about_page_tells_when_a_seasonal_disease_has_a_row(self):
        """More of it than usual in the whole country, and not the lowest step in the area."""
        with self.open(page="tietoa.html") as view:
            for language, line in (
                    ("fi", "kun sitä on koko maassa tavallista enemmän eikä alueen taso ole \u201d%s\u201d."),
                    ("en", "when there is more of it than usual in the whole country and the area\u2019s level is not \u201c%s\u201d.")):
                with self.subTest(language):
                    self.assertIn(line % view.evaluate("one => Tautisaa.words[one].levels[0]", language), self.about(view, language))

    def test_about_page_answers_what_its_first_readers_asked(self):
        """What a draft is, what the strip adds up, which towns, which germs, what the correction of an area is for."""
        places = json.loads((SITE.parent / "pipeline" / "places.json").read_text(encoding="utf-8"))
        towns = [place["plant_city"] for place in places if "plant_city" in place]
        self.assertEqual(len(towns), 8)
        with self.open(page="tietoa.html") as view:
            for language, told, gone in (
                    ("fi", ("ulkoasu ja sanat voivat vielä muuttua", "Tauteja ei lasketa yhteen", "adenovirus", "metapneumovirus", "parainfluenssa",
                            "jottei alue näyttäisi muita pahemmalta vain siksi, että siellä testataan paljon", "Alueen iso kuva ja viikkojen kuvat perustuvat alueen omiin lukuihin. Jos koronaa on koko maassa enemmän, sen kertoo pieni rivi tason alla."),
                     ("rittäin paljon", "auden taudit", "Suomen kartta", "puolitetaan", "viitenä viivana")),
                    ("en", ("the look and the words may still change", "The diseases are not added up", "adenovirus", "metapneumovirus", "parainfluenza",
                            "so that an area does not look worse than others just because many people are tested there", "An area’s main picture and past weeks are based on its own figures. If there is more covid in the whole country, a small line under the level says so."),
                     ("ery high", "in season", "outline of Finland", "figure is halved", "five dashes"))):
                text = self.about(view, language)
                for one in (*told, *towns):
                    with self.subTest(language, told=one):
                        self.assertIn(one, text)
                for one in gone:
                    with self.subTest(language, gone=one):
                        self.assertNotIn(one, text)

    def test_about_page_tells_how_the_number_of_people_ill_comes_about(self):
        """With the figures of rules.py and their source, which has them for adults and more colds for children."""
        infections, days, usual = ("%d\u2013%d" % tuple(map(round, pair)) for pair in (rules.INFECTIONS_A_YEAR, rules.DAYS_ILL, rules.ill_of_20(1)))
        with self.open(page="tietoa.html") as view:
            for language, told in (
                    ("fi", ("Aikuisella on vuodessa keskimäärin %s hengitystieinfektiota, ja yksi kestää %s päivää" % (infections, days),
                            "Lapsilla niitä on enemmän", "Tavallisesti sairaana on siis noin %s ihmistä 20:stä" % usual)),
                    ("en", ("An adult has %s respiratory infections a year on average, and one lasts %s days" % (infections, days),
                            "Children have more", "So usually about %s people out of 20 are ill" % usual))):
                steps = view.locator("article[lang=%s] ol" % language)
                for one in told:
                    with self.subTest(language, told=one):
                        self.assertIn(one, plain(steps.text_content()))
                with self.subTest(language, source="Heikkinen and Järvinen, Lancet 2003"):
                    self.assertEqual(steps.locator("a[href='https://pmc.ncbi.nlm.nih.gov/articles/PMC7112468/']").count(), 1)

    def test_about_page_says_what_an_unknown_name_is_where_it_first_stands(self):
        with self.open(page="tietoa.html") as view:
            for language, said in (("fi", ("EU:n tautivirasto ECDC", "suomalaisen ArcDia-yrityksen", "yhdysvaltalainen GitHub-yritys")),
                                   ("en", ("EU\u2019s disease agency ECDC", "ArcDia, a Finnish company", "GitHub, an American company"))):
                text = self.about(view, language)
                for name, words in zip(("ECDC", "ArcDia", "GitHub"), said):
                    with self.subTest(language, name=name):
                        self.assertIn(words, text)
                        self.assertEqual(text.index(name), text.index(words) + words.index(name))


if __name__ == "__main__":
    unittest.main()
