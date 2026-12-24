"""Reading the MariPOC chart, on a small drawn copy of it."""

import datetime as dt
import io
import unittest

import helpers  # noqa: F401  (puts pipeline/ on the path)

from PIL import Image, ImageDraw

import maripoc
from errors import SourceError

# From the top of a bar to its foot, as in the chart.
ORDER = ["adeno", "oc43", "para3", "para2", "para1", "meta", "rsv", "flu_b", "flu_a", "covid"]


def chart(bars, legend=None, unknown=None, scale=1, foot=None, ticks=True):
    """A drawing with an axis, tick marks, one bar for each dictionary of
    heights, and the legend on the right."""
    image = Image.new("RGBA", (360, 220), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 10, 21, 190], fill="#1b1b1b")
    draw.rectangle([20, 190, 239, 191], fill="#000000")
    draw.rectangle([4, 80, 8, 130], fill="#000000")               # the text beside the axis
    for i, heights in enumerate(bars):
        left = 28 + 35 * i
        if ticks:
            draw.rectangle([left + 14, 192, left + 15, 195], fill="#333333")
        draw.rectangle([left + 6, 200, left + 24, 206], fill="#4d4d4d")   # the dates under the bar
        y = (foot or {}).get(i, 180)
        for virus in reversed(ORDER):
            if heights.get(virus):
                draw.rectangle([left, y - heights[virus], left + 29, y - 1], fill=maripoc.COLOURS[virus])
                y -= heights[virus]
        if unknown and i == 0:
            draw.rectangle([left, y - 6, left + 29, y - 1], fill=unknown)
    for i, colour in enumerate(legend or [maripoc.COLOURS[v] for v in ORDER]):
        draw.rectangle([260, 20 + 14 * i, 270, 30 + 14 * i], fill=colour)
        draw.rectangle([276, 23 + 14 * i, 330, 26 + 14 * i], fill="#000000")
    if scale != 1:
        image = image.resize((360 * scale, 220 * scale), Image.NEAREST)
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


SIX = [
    {"covid": 10, "flu_a": 10},
    {"covid": 5, "flu_a": 10, "adeno": 5},
    {"covid": 10, "flu_a": 20, "rsv": 10},
    {"covid": 10, "flu_a": 40, "flu_b": 10},
    {"covid": 20, "flu_a": 60, "flu_b": 5, "rsv": 5, "oc43": 10},
    {"covid": 32, "flu_a": 96, "flu_b": 8, "rsv": 8, "meta": 4, "para1": 4, "para2": 2, "para3": 2, "oc43": 2, "adeno": 2},
]


class ReadingTheChart(unittest.TestCase):
    def test_shares_and_relative_heights(self):
        bars = maripoc.read_chart(chart(SIX))
        self.assertEqual(len(bars), 6)
        self.assertEqual([bar["height"] for bar in bars], [0.125, 0.125, 0.25, 0.375, 0.625, 1.0])
        self.assertEqual(bars[0]["share"], {"flu_a": 0.5, "flu_b": 0, "covid": 0.5, "rsv": 0, "other": 0})
        self.assertEqual(bars[5]["share"], {"flu_a": 0.6, "flu_b": 0.05, "covid": 0.2, "rsv": 0.05, "other": 0.1})

    def test_shares_add_up_to_one(self):
        thirds = [{"covid": 10, "flu_a": 10, "rsv": 10}] * 6
        for bar in maripoc.read_chart(chart(thirds)):
            self.assertAlmostEqual(sum(bar["share"].values()), 1.0, places=9)

    def test_the_size_of_the_image_does_not_matter(self):
        self.assertEqual(maripoc.read_chart(chart(SIX, scale=3)), maripoc.read_chart(chart(SIX)))

    def test_a_week_without_findings_has_height_zero(self):
        bars = maripoc.read_chart(chart(SIX[:2] + [{}] + SIX[3:]))
        self.assertEqual(len(bars), 6)
        self.assertEqual(bars[2], {"height": 0.0, "share": {"flu_a": 0, "flu_b": 0, "covid": 0, "rsv": 0, "other": 0}})

    def test_a_changed_legend_is_an_error(self):
        colours = [maripoc.COLOURS[v] for v in ORDER]
        swapped = colours[:-2] + [colours[-1], colours[-2]]
        for legend in (swapped, colours[:-1], colours[:-1] + ["#777700"], colours + ["#777700"]):
            with self.assertRaises(SourceError):
                maripoc.read_chart(chart(SIX, legend=legend))

    def test_an_unknown_colour_in_a_bar_is_an_error(self):
        with self.assertRaises(SourceError):
            maripoc.read_chart(chart(SIX, unknown="#777700"))

    def test_bars_that_do_not_stand_on_one_line_are_an_error(self):
        with self.assertRaises(SourceError):
            maripoc.read_chart(chart(SIX, foot={3: 160}))

    def test_another_number_of_bars_is_an_error(self):
        with self.assertRaises(SourceError):
            maripoc.read_chart(chart(SIX[:4]))

    def test_no_chart_is_an_error(self):
        with self.assertRaises(SourceError):
            maripoc.read_chart(chart(SIX, ticks=False))
        with self.assertRaises(SourceError):
            maripoc.read_chart(b"<html>404</html>")
        stream = io.BytesIO()
        Image.new("RGB", (300, 200), "white").save(stream, "PNG")
        with self.assertRaises(SourceError):
            maripoc.read_chart(stream.getvalue())


class Dates(unittest.TestCase):
    def test_published_on_monday_for_the_week_that_ended_the_day_before(self):
        weeks = maripoc.weeks_of("Mon, 21 Dec 2026 00:00:04 GMT", 6)
        self.assertEqual(weeks[-1], (dt.date(2026, 12, 14), dt.date(2026, 12, 20)))
        self.assertEqual(weeks[0], (dt.date(2026, 11, 9), dt.date(2026, 11, 15)))
        self.assertEqual(len(weeks), 6)

    def test_published_later_in_the_week(self):
        self.assertEqual(maripoc.weeks_of("Thu, 24 Dec 2026 12:00:00 GMT", 1), [(dt.date(2026, 12, 14), dt.date(2026, 12, 20))])

    def test_the_day_is_counted_in_finnish_time(self):
        # 22.30 on Sunday in Greenwich is already Monday in Finland.
        self.assertEqual(maripoc.weeks_of("Sun, 20 Dec 2026 22:30:00 GMT", 1), [(dt.date(2026, 12, 14), dt.date(2026, 12, 20))])

    def test_no_date_is_an_error(self):
        for header in (None, "", "yesterday"):
            with self.assertRaises(SourceError):
                maripoc.weeks_of(header, 6)


if __name__ == "__main__":
    unittest.main()
