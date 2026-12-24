"""Which public health centres count in the visits, and what they add up to.

A provider here is a row of Avohilmo that carries the name of an area; private
chains never get this far (see thl.read_visits). A health centre that changes
its system or its scope looks just like a wave of illness, or like the end of
one, so it is left out while its visits cannot be compared with last year's.

`visits` is {provider: {week: visits}} throughout.
"""

import math
import statistics
from fractions import Fraction

import rules
import thl

WEEKS = 8               # the latest usable ones, against the same weeks a year earlier
JUDGED_FROM = 20        # visits a week in either period; smaller ones vary by chance
MOST = 0.5              # with more of its visits left out, an area is in fog

# A centre's ratio of the visits now to those a year earlier, in per cent of the median centre's ratio.
CHANGED = (60, 167)     # outside these the reporting has clearly changed
STEADY = (64, 156)      # inside these it clearly has not; between the two the week before decides
AT_ONCE = (57, 175)     # the newest week is not settled yet, so alone it counts only outside these
MEMORY = 52             # usable weeks; a clear verdict lasts so long


def _total(series, weeks):
    return sum(series.get(week, 0) for week in weeks)


def _inside(share, limits):
    return limits[0] <= share <= limits[1]


def _compare(visits, last):
    """{provider: (visits a year earlier, visits now)}, over the usable weeks up to `last`."""
    now = rules.weeks_back(last, WEEKS, rules.HOLIDAYS)
    earlier = [(year - 1, week) for year, week in now]
    return {provider: (_total(series, earlier), _total(series, now)) for provider, series in visits.items()}


def _shares(pairs):
    """{provider: its ratio in per cent of the median one}, for the centres that can be judged.

    Small ones cannot. One without a visit in either period closed over a year
    ago and stands at 100, no change: the centre that took over its patients
    counts by now, so the past needs the visits of the closed one.
    """
    shares = {provider: 100 for provider, pair in pairs.items() if not any(pair)}
    ratios = {
        provider: Fraction(after, before) if before else math.inf
        for provider, (before, after) in pairs.items() if max(before, after) >= JUDGED_FROM * WEEKS
    }
    median = statistics.median(ratios.values()) if ratios else 0
    if median:
        shares |= {provider: 100 * ratio / median if ratio < math.inf else ratio for provider, ratio in ratios.items()}
    return shares


def _verdict(shares):
    """True when the reporting of a centre has changed, by the last clear one of its weeks, the newest first."""
    for share in shares:
        if not _inside(share, CHANGED):
            return True
        if _inside(share, STEADY):
            return False
    return False


def left_out(visits, last):
    """{provider: (visits a year earlier, visits now)} of those that have clearly changed.

    The last clear verdict stands. Otherwise a centre near a limit would go in
    and out with every correction of the figures, and its area with it.
    """
    newest, *settled = reversed(rules.weeks_back(last, 1 + MEMORY, rules.HOLIDAYS))
    pairs = _compare(visits, newest)
    now, before = _shares(pairs), [_shares(_compare(visits, week)) for week in settled]
    return {
        provider: pair for provider, pair in pairs.items()
        if provider in now and not _inside(now[provider], AT_ONCE)
        or _verdict(shares[provider] for shares in before if provider in shares)
    }


def by_area(visits, places, without=()):
    """{place: {week: visits}} from the centres kept; the country is the sum of them all.

    The holiday weeks are not in it, nor is an area that has no centre left.
    """
    weeks = sorted({week for series in visits.values() for week in series if week[1] not in rules.HOLIDAYS})
    areas = {}
    for provider, series in visits.items():
        if provider not in without:
            areas.setdefault(thl.area_of(provider, places), []).append(series)
    everyone = [series for found in areas.values() for series in found]
    return {
        place: {week: sum(series.get(week, 0) for series in found) for week in weeks}
        for place, found in {"fi": everyone, **areas}.items()
    }


def share_left_out(visits, places, without, last):
    """{place: share of its visits in the past 52 weeks}, for the areas that lose any."""
    year = [week for week in rules.weeks_back(last, 52) if week[1] not in rules.HOLIDAYS]
    lost, whole = {}, {}
    for provider, series in visits.items():
        place, count = thl.area_of(provider, places), _total(series, year)
        whole[place] = whole.get(place, 0) + count
        if provider in without:
            lost[place] = lost.get(place, 0) + count
    return {place: count / whole[place] for place, count in lost.items() if count}
