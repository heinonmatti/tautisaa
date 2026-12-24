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
STEADY = (60, 167)      # per cent of the median ratio; outside these the reporting has changed
MOST = 0.5              # with more of its visits left out, an area is in fog


def _total(series, weeks):
    return sum(series.get(week, 0) for week in weeks)


def left_out(visits, last):
    """{provider: (visits a year earlier, visits now)} of those that have clearly changed."""
    now = rules.weeks_back(last, WEEKS, rules.HOLIDAYS)
    earlier = [(year - 1, week) for year, week in now]
    pairs = {provider: (_total(series, earlier), _total(series, now)) for provider, series in visits.items()}
    ratios = {
        provider: Fraction(after, before) if before else math.inf
        for provider, (before, after) in pairs.items() if max(before, after) >= JUDGED_FROM * WEEKS
    }
    median = statistics.median(ratios.values()) if ratios else None
    lowest, highest = STEADY
    return {
        provider: pairs[provider] for provider, ratio in ratios.items()
        if ratio == math.inf or 100 * ratio < lowest * median or 100 * ratio > highest * median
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
