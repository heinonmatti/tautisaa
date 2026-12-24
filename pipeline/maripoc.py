"""ArcDia's chart of positive MariPOC quick tests, read from its pixels.

The chart has six weekly bars, stacked from ten fixed colours. It has no
numbers on its axis, so only the shares of the viruses and the heights of the
weeks against each other are read. The reader checks the legend, the tick
marks and the foot of the bars first: a redrawn chart is an error, not a wrong
figure.
"""

import datetime as dt
import io
from email.utils import parsedate_to_datetime

from PIL import Image

from clock import finnish
from errors import SourceError

CHART = "https://maricloud.com/resources/img/epi_img_en.png"
BARS = 6

# In the order of the legend, from the top. The bars are stacked the same way.
COLOURS = {
    "adeno": "#3a5aff",
    "oc43": "#55e4a0",
    "para3": "#ff9e40",
    "para2": "#8b48ff",
    "para1": "#30ced3",
    "meta": "#ffdd40",
    "rsv": "#ff46b3",
    "flu_b": "#4b9bff",
    "flu_a": "#b2f24d",
    "covid": "#ff5c42",
}
SHOWN = ("flu_a", "flu_b", "covid", "rsv")      # the others are shown as one
PALETTE = {name: tuple(int(code[i:i + 2], 16) for i in (1, 3, 5)) for name, code in COLOURS.items()}
NEAR = 10               # largest difference in one channel
BLUR = 3                # pixels a soft edge may take


class _Picture:
    def __init__(self, data):
        try:
            image = Image.open(io.BytesIO(data)).convert("RGBA")
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            raise SourceError(f"the chart is not an image: {error}") from None
        paper = Image.new("RGBA", image.size, "white")
        self.width, self.height = image.size
        self._image = Image.alpha_composite(paper, image).convert("RGB")
        self._pixels = self._image.load()
        self._names = {}

    def name(self, colour):
        """A virus, "white", "dark", or None for any other colour."""
        if colour not in self._names:
            if min(colour) >= 250:
                name = "white"
            elif max(colour) < 140 and max(colour) - min(colour) < 20:
                name = "dark"
            else:
                name = next((virus for virus, known in PALETTE.items()
                             if max(abs(a - b) for a, b in zip(colour, known)) <= NEAR), None)
            self._names[colour] = name
        return self._names[colour]

    def count(self, names, box):
        """How many pixels inside the box carry one of the names."""
        left, top, right, bottom = box
        colours = self._image.crop(box).getcolors((right - left) * (bottom - top))
        return sum(n for n, colour in colours if self.name(colour) in names)

    def runs(self, cells):
        """[[name, first, length], ...] along a line of (x, y) cells."""
        found = []
        for i, (x, y) in enumerate(cells):
            name = self.name(self._pixels[x, y])
            if found and found[-1][0] == name:
                found[-1][2] += 1
            else:
                found.append([name, i, 1])
        return found


def _axis(picture):
    """(left, right, top, bottom) of the line under the bars: the longest dark line."""
    enough = 0.4 * picture.width
    lines = {}
    for y in range(picture.height):
        if picture.count({"dark"}, (0, y, picture.width, y + 1)) >= enough:
            runs = picture.runs((x, y) for x in range(picture.width))
            lines[y] = max((length, x) for name, x, length in runs if name == "dark")
    longest = max((length for length, _ in lines.values()), default=0)
    if longest < enough:
        raise SourceError("the chart has no axis")
    rows = [y for y, (length, _) in lines.items() if length == longest]
    left = lines[rows[0]][1]
    return left, left + longest - 1, rows[0], rows[-1]


def _check_legend(picture, right):
    """The colours beside the chart must be the ten known ones, in order."""
    beside = range(right + 1, picture.width)
    column = max(beside, key=lambda x: picture.count(PALETTE, (x, 0, x + 1, picture.height)), default=None)
    blocks = [] if column is None else [
        name for name, _, length in picture.runs((column, y) for y in range(picture.height))
        if name not in ("white", "dark") and length > BLUR
    ]
    if blocks != list(COLOURS):
        raise SourceError(f"the legend of the chart has changed: {blocks}")


def _bar(picture, x, top):
    """{virus: pixels} and the foot of the bar that stands above x."""
    heights, foot, gap = {}, None, 0
    for name, start, length in picture.runs((x, y) for y in range(top - 1, -1, -1)):
        if name in PALETTE:
            if gap > BLUR:
                raise SourceError("a bar of the chart has a hole or an unknown colour")
            foot = top - 1 - start if foot is None else foot
            heights[name] = heights.get(name, 0) + length
            gap = 0
        elif name == "white" and foot is None:
            continue
        elif name == "white":
            gap += length
        elif length > BLUR:
            raise SourceError("a bar of the chart has an unknown colour")
    return heights, foot


def _shares(parts, total):
    """Shares to three decimals that add up to one."""
    if not total:
        return dict.fromkeys(parts, 0)
    exact = {name: 1000 * value / total for name, value in parts.items()}
    whole = {name: int(value) for name, value in exact.items()}
    left_over = 1000 - sum(whole.values())
    for name in sorted(exact, key=lambda n: whole[n] - exact[n])[:left_over]:
        whole[name] += 1
    return {name: value / 1000 for name, value in whole.items()}


def read_chart(data):
    """[{"height": ..., "share": {...}}, ...], oldest week first."""
    picture = _Picture(data)
    left, right, top, bottom = _axis(picture)
    _check_legend(picture, right)
    below = min(bottom + 1, picture.height - 1)
    ticks = [
        left + start + length // 2
        for name, start, length in picture.runs((x, below) for x in range(left, right + 1))
        if name == "dark" and length < 0.03 * (right - left)
    ]
    if len(ticks) != BARS:
        raise SourceError(f"the chart has {len(ticks)} weeks, not {BARS}")
    bars = [_bar(picture, x, top) for x in ticks]
    feet = [foot for _, foot in bars if foot is not None]
    if not feet or max(feet) - min(feet) > BLUR:
        raise SourceError("the bars of the chart do not stand on one line")

    totals = [sum(heights.values()) for heights, _ in bars]
    weeks = []
    for (heights, _), total in zip(bars, totals):
        parts = {virus: heights.get(virus, 0) for virus in SHOWN}
        parts["other"] = total - sum(parts.values())
        weeks.append({"height": round(total / max(totals), 3), "share": _shares(parts, total)})
    return weeks


def weeks_of(last_modified, n):
    """[(Monday, Sunday), ...] of the n weeks in a chart published at this time.

    The chart comes out on Monday for the week that ended the day before.
    """
    try:
        day = finnish(parsedate_to_datetime(last_modified)).date()
    except (TypeError, ValueError, AttributeError):
        raise SourceError(f"the chart has no date of publication: {last_modified!r}") from None
    sunday = day - dt.timedelta(days=day.isoweekday() % 7 or 7)
    return [
        (sunday - dt.timedelta(weeks=i, days=6), sunday - dt.timedelta(weeks=i))
        for i in range(n - 1, -1, -1)
    ]
