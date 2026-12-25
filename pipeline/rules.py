"""The rules that turn figures into weather. DESIGN.md holds them in words.

A week is a pair (ISO year, ISO week). A series is a dictionary from week to
figure. Everything here works on plain numbers and knows nothing of the
sources.
"""

import datetime as dt
import math
import statistics
from bisect import bisect_left
from collections import namedtuple
from functools import lru_cache

LEVEL_EDGES = (50, 75, 90, 97)      # per cent of the reference that was lower
OWN_EDGES = {"flu": (50, 65, 80, 97)}       # set by THL's own maps of flu activity
HOLD = 2                            # points under its edge before a level goes down
SEASON_EDGE = 60                    # per cent, for the four-week mean
NOISE = 1.64                        # times the root of the two counts together
DAYS_TO_ARRIVE = 3                  # a week counts this long after it ends
MOST_STEPS_BACK = 2                 # weeks, when results are still arriving
SILENT = 4                          # a week with under one in so many of the usual reports is no week at all
USUAL_WEEKS = 8                     # the latest ones, for the usual number of reports
STRIP = 10                          # icons in the strip of past weeks
PANDEMIC = ((2020, 12), (2022, 35))
HOLIDAYS = frozenset({52, 53, 1})   # health centres are closed, so visits say little
FULL_WINTERS = 3                    # with fewer, a reference is too short for level 4
TOO_OLD = {"lab": 28, "visits": 28, "wastewater": 35}      # days after the week ended
TICK_WEEKS = range(17, 46)

INFECTIONS_A_YEAR = (2, 4)
DAYS_ILL = (7, 10)

Standing = namedtuple("Standing", "level pct record lower total")


# Weeks

@lru_cache(maxsize=None)
def add_weeks(week, n):
    monday = dt.date.fromisocalendar(week[0], week[1], 1) + dt.timedelta(weeks=n)
    return tuple(monday.isocalendar()[:2])


@lru_cache(maxsize=None)
def last_day(week):
    return dt.date.fromisocalendar(week[0], week[1], 7)


def week_of(day):
    return tuple(day.isocalendar()[:2])


def week_id(week):
    return "%d-W%02d" % week


def week_from_id(text):
    year, week = text.split("-W")
    return int(year), int(week)


def season_of(week):
    """The year in which the season of this week started; it starts in week 27."""
    return week[0] if week[1] >= 27 else week[0] - 1


def week_in(season, number):
    """The week with this number in the season that started in that year."""
    return (season if number >= 27 else season + 1), number


def weeks_back(last, n, skip=()):
    """The n weeks that end with `last`, oldest first.

    `skip` holds week numbers to pass over, as if they were not in the calendar.
    """
    found, week = [], last
    while len(found) < n:
        if week[1] not in skip:
            found.append(week)
        week = add_weeks(week, -1)
    return found[::-1]


def weeks_between(first, last, skip=()):
    """Every week from the first to the last, oldest first, without the numbers in `skip`."""
    found, week = [], first
    while week <= last:
        if week[1] not in skip:
            found.append(week)
        week = add_weeks(week, 1)
    return found


def pandemic(week):
    """Weeks when measures against covid held the other infections down."""
    return PANDEMIC[0] <= week <= PANDEMIC[1]


# Levels

def edges_of(disease):
    return OWN_EDGES.get(disease, LEVEL_EDGES)


def level(lower, total, edges=LEVEL_EDGES, before=None):
    """0 to 4, from how many of the reference weeks were lower.

    Whole numbers are compared, so that a share exactly on an edge counts in.
    `before` is the level of the week before. The level goes up at an edge, but
    down only past the edges that the share is at least HOLD points under.
    """
    reached = sum(100 * lower >= edge * total for edge in edges)
    held = sum(100 * lower > (edge - HOLD) * total for edge in edges[:before or 0])
    return max(reached, held)


def percent(lower, total):
    """The share in whole per cent, cut and not rounded, so that it never
    shows a figure that belongs to the next level."""
    return 100 * lower // total


def compare(x, reference, own=False, short=False, edges=LEVEL_EDGES, before=None):
    """Where x stands among the reference values, which come lowest first.

    `own` says that x itself is one of them, as it is for the whole country.
    `short` says that the reference is too short to show what the worst weeks
    look like; then only a record gets level 4. `edges` and `before` are as in
    `level`.
    """
    lower, total = bisect_left(reference, x), len(reference)
    record = lower >= total - bool(own)
    found = level(lower, total, edges, before)
    return Standing(min(found, 3) if short and not record else found, percent(lower, total), record, lower, total)


def starts(reference, own=None, short=False, edges=LEVEL_EDGES):
    """The figures above which levels 1 to 4 begin, by the share alone: without HOLD.

    `own` is the country's own figure. It is one of the reference, so it is
    compared with the others and never stands on an edge itself. With a short
    reference level 4 begins at the highest of them. None when there is nothing
    to compare with.
    """
    others = list(reference)
    if own in others:
        others.remove(own)
    if not others:
        return None
    lower = [-(-edge * len(reference) // 100) for edge in edges]        # so many must be lower, rounded up
    if short:
        lower[-1] = len(others)
    return [others[min(count, len(others)) - 1] for count in lower]


def full_winters(days):
    """How many winters have a figure in every month from October to April."""
    months = {}
    for day in days:
        if day.month >= 10 or day.month <= 4:
            months.setdefault(day.year - (day.month <= 4), set()).add(day.month)
    return sum(len(found) == 7 for found in months.values())


# Which weeks count

def silent_weeks(steady, reported=None, weeks=USUAL_WEEKS, least=1):
    """The weeks in which a source had stopped, although its table went on: under a quarter of the usual week.

    `steady` is what the source finds at an even rate, and its median over the
    latest `weeks` weeks that were not silent themselves is the usual week.
    With a usual week under `least` nothing is said, because small counts vary
    by chance. `reported` is what is weighed against it, `steady` itself if
    not given. Until a usual week is known, a single case is a sign of life.
    """
    reported = steady if reported is None else reported
    silent, heard = set(), []
    for week in sorted(reported):
        usual = statistics.median(heard[-weeks:] or [1])
        if usual >= least and SILENT * reported[week] < usual:
            silent.add(week)
        else:
            heard.append(steady[week])
    return silent


def newest_due(updated, skip=()):
    """The newest week whose figures should be in: it ended at least three days ago. `skip` is as in weeks_back."""
    return weeks_back(week_of(updated - dt.timedelta(days=DAYS_TO_ARRIVE + 6)), 1, skip)[0]


def usable_week(national, updated):
    """The newest week whose figures can be trusted, or None.

    A week counts from three days after it ends. If it is under half of the
    week before, results are still arriving and the week is passed over, at
    most twice.
    """
    due = newest_due(updated)
    weeks = [week for week in sorted(national) if national[week] is not None and week <= due]
    if not weeks:
        return None
    newest = len(weeks) - 1
    for _ in range(MOST_STEPS_BACK):
        if newest > 0 and 2 * national[weeks[newest]] < national[weeks[newest - 1]]:
            newest -= 1
        else:
            break
    return weeks[newest]


def too_old(week, day, basis):
    """True when the week had ended so long before the day that it says nothing of it.

    Between visits the holiday weeks do not count: week 51 stands until week 2 is in.
    """
    age = (day - last_day(week)).days
    if basis == "visits":
        since = (add_weeks(week, i + 1) for i in range(age // 7 + 1))
        age -= 7 * sum(number in HOLIDAYS for _, number in since)
    return age > TOO_OLD[basis]


def running_means(series, size=2, leave_out=None, skip=()):
    """{week: mean of that week and the size - 1 weeks before it}.

    A mean is left out when any of its weeks is missing or left out itself.
    `skip` is as in weeks_back.
    """
    means = {}
    for week in series:
        if week[1] in skip:
            continue
        window = weeks_back(week, size, skip)
        values = [series.get(w) for w in window]
        if None in values or (leave_out and any(leave_out(w) for w in window)):
            continue
        means[week] = sum(values) / size
    return means


# Direction

def direction(now, before, counts=None):
    """-2 to 2: how the figure compares with the same figure two weeks earlier.

    `counts` are the two plain counts behind the figures. Between counts a
    change must also be larger than chance would make it.
    """
    if now is None or before is None:
        return None
    if counts is not None and abs(counts[0] - counts[1]) <= NOISE * math.sqrt(counts[0] + counts[1]):
        return 0
    if before == 0:
        return 2 if now > 0 else 0
    ratio = now / before
    if ratio >= 2:
        return 2
    if ratio >= 1.25:
        return 1
    if ratio <= 0.5:
        return -2
    if ratio <= 0.8:
        return -1
    return 0


# Areas

def corrected(x, national_total, area_total):
    """An area's figure after correcting for how much the area normally finds."""
    if not area_total:
        return None
    return x * national_total / area_total


def too_little_testing(area_incidence, national_incidence):
    """True when an area finds under a quarter of what the country does."""
    return 4 * area_incidence < national_incidence


# The rest of the page

def in_season(lower, total, level):
    """`lower` and `total` are for the national four-week mean."""
    return 100 * lower > SEASON_EDGE * total or (level or 0) >= 2


def ticks_active(day):
    """Findings from old tick bites trickle in all winter; new ones do not."""
    return week_of(day)[1] in TICK_WEEKS


def ill_of_20(season_factor):
    """How many of 20 people have a respiratory infection now: (low, high)."""
    return tuple(
        round(20 * infections * days / 365 * season_factor, 1)
        for infections, days in zip(INFECTIONS_A_YEAR, DAYS_ILL)
    )


def overall(tiles, today):
    """The highest of the tiles, as with weather warnings.

    For an area only its own tiles count. A national value that stands in for
    one counts where the area has no level of its own at all. The choice is
    made from the present and holds for the past weeks too, so that a change
    in what is measured does not look like a change in the weather.

    In the strip of past weeks a tile's level stands until its next one, so
    that a source that is a week behind does not drop out and the last icon
    equals the big one. It never stands longer than its figures last: a week
    is seen as on the day when the figures of the next one are due.
    """
    for source in ("own", "fi"):
        from_there = {name: tile for name, tile in tiles.items() if tile["from"] == source}
        if any(tile["level"] is not None for tile in from_there.values()):
            tiles = from_there
            break
    levels = {name: tile["level"] for name, tile in tiles.items() if tile["level"] is not None}
    top = max(levels.values(), default=None)
    worst = [name for name, level in levels.items() if level == top]
    arrows = [tiles[name]["dir"] for name in worst if tiles[name]["dir"] is not None]

    strips = [
        (tile["basis"], {week_from_id(p["week"]): p["level"] for p in tile["weeks"]}) for tile in tiles.values()
    ]
    strip = []
    for week in sorted(set().union(*(by_week for _, by_week in strips)))[-STRIP:]:
        seen = min(today, last_day(week) + dt.timedelta(days=7 + DAYS_TO_ARRIVE))
        standing = []
        for basis, by_week in strips:
            newest = max((w for w in by_week if w <= week), default=None)
            if newest and by_week[newest] is not None and not too_old(newest, seen, basis):
                standing.append(by_week[newest])
        strip.append({"week": week_id(week), "level": max(standing, default=None)})
    return {"level": top, "worst": worst, "dir": max(arrows, default=None), "weeks": strip}
