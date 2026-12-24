"""From figures to tiles: the level, arrow and past weeks of every place.

`counts` is {place: {week: count}}, with "fi" for the whole country, and
`heads` is {place: {year: people}}. A tile is one entry of latest.json.
"""

import datetime as dt

import rules
from errors import SourceError

FEW_CASES = ((3, 1), (10, 2))       # under so many in two weeks the level is at most this
FEW_VISITS = 5                      # in a week; under this there is fog
FEW_REPORTS = 5                     # in a usual week; an area with fewer cannot be called silent, for they vary by chance
HALF_A_YEAR = 26                    # weeks, for the usual week of an area
PLANT_SILENT = dt.timedelta(days=14)

# Infections that the measures against covid held down in 2020-2022.
HELD_DOWN = {"flu", "rsv", "norovirus", "pertussis"}
TICK_BORNE = {"lyme", "tbe"}


def tidy(value):
    """As many decimals as a chart can show."""
    if value >= 100:
        return round(value)
    return round(value, 1 if value >= 10 else 2)


def per_100k(series, heads):
    """The series per 100 000 people, by each year's own population."""
    def people(year):
        return heads[year] if year in heads else heads[min(heads, key=lambda known: abs(known - year))]
    return {week: 100000 * count / people(week[0]) for week, count in series.items()}


def fog(basis):
    """The tile of a place that has no figures at all."""
    tile = {"level": None, "pct": None, "dir": None, "from": "own", "basis": basis, "week": None,
            "cases": None, "per100k": None, "record": False, "edges": None, "weeks": []}
    return {**tile, "rna": None} if basis == "wastewater" else tile


def too_old(tile, today):
    return bool(tile["week"]) and rules.too_old(rules.week_from_id(tile["week"]), today, tile["basis"])


def as_of(tile, today):
    """The tile as it holds today: fog once its latest week is too old."""
    return {**tile, "level": None, "pct": None, "dir": None, "record": False} if too_old(tile, today) else tile


def _until(series, last):
    return {week: value for week, value in series.items() if week <= last}


def _total(series, weeks):
    return sum(series.get(week) or 0 for week in weeks)


def _usable(counts, updated):
    last = rules.usable_week(counts.get("fi", {}), updated)
    if last is None:
        raise SourceError("no usable week")
    return last


def _too_short(days):
    return rules.full_winters(days) < rules.FULL_WINTERS


def _edges(starts, totals, per_case=1):
    """The starts of the levels in the unit of the area's chart: the correction undone."""
    national, area = totals
    return [tidy(start * area / national * per_case) for start in starts] if starts and national else None


def _weekly_tiles(counts, heads, last, places, basis, window, guard, leave_out=None, skip=(), edges=rules.LEVEL_EDGES):
    """Levels compare plain counts; `guard` has the last word on them.

    An area's rate, corrected by national rate / area rate, equals its count
    corrected by national count / area count, because its population cancels
    out. So the levels need no population, and a growing one moves nothing.

    A level depends on the one before it (see rules.level), so they are worked
    out forward from the first week on. A week in fog has none to pass on.
    """
    national = _until(counts["fi"], last)
    known = rules.running_means(national, leave_out=leave_out, skip=skip)
    every = rules.running_means(national, skip=skip)            # with the weeks that the reference leaves out
    reference, short = sorted(known.values()), _too_short(map(rules.last_day, known))
    span = [week for week in rules.weeks_back(last, window) if week[1] not in skip]
    result = {}
    for place in (p["id"] for p in places):
        if place not in counts:
            result[place] = fog(basis)
            continue
        means = rules.running_means(_until(counts[place], last), skip=skip)
        totals = _total(national, span), _total(counts[place], span)
        own = place == "fi"

        levels, before = {}, None
        for week in rules.weeks_between(min(means, default=last), last, skip):
            x = means.get(week)
            if x is not None and not own:
                x = rules.corrected(x, *totals)
            found = None if x is None else rules.compare(x, reference, own, short, edges, before)
            levels[week] = before = found and guard(place, week, found.level)

        level = levels[last]        # `x` and `found` are of the last week as well
        clear = level is not None
        earlier = rules.weeks_back(last, 3, skip)[0]
        pair = [_total(counts[place], rules.weeks_back(week, 2, skip)) for week in (last, earlier)]
        rates = per_100k(counts[place], heads[place])
        per_case = per_100k({last: 1}, heads[place])[last]
        result[place] = {
            "level": level,
            "pct": found.pct if clear else None,
            "dir": rules.direction(means.get(last), means.get(earlier), pair) if clear else None,
            "from": "own",
            "basis": basis,
            "week": rules.week_id(last),
            "cases": counts[place].get(last),
            "per100k": tidy(rates[last]) if last in rates else None,
            "record": clear and all(x > value for week, value in every.items() if not (own and week == last)),
            "edges": _edges(rules.starts(reference, x if own else None, short, edges), totals, per_case) if clear else None,
            "weeks": [
                {"week": rules.week_id(week), "level": levels.get(week)}
                for week in rules.weeks_back(last, rules.STRIP, skip)
            ],
        }
    return result


def silent_areas(steady, everything):
    """{place: the weeks in which its laboratories had stopped}, from the two parts of thl.read_sign_of_life.

    All that came in over two weeks is weighed against the usual week of the steady groups.
    """
    return {
        place: rules.silent_weeks(series, rules.running_means(everything[place]), HALF_A_YEAR, FEW_REPORTS)
        for place, series in steady.items()
    }


def lab(counts, heads, updated, places, leave_out=None, edges=rules.LEVEL_EDGES, silent=None):
    """Tiles of a disease that laboratories report. `silent` is {place: weeks} as from silent_areas."""
    last = _usable(counts, updated)
    rates = {place: per_100k(series, heads[place]) for place, series in counts.items()}
    year = rules.weeks_back(last, 52)
    incidence = {place: _total(series, year) for place, series in rates.items()}

    def guard(place, week, level):
        if week in (silent or {}).get(place, ()) or rules.too_little_testing(incidence[place], incidence["fi"]):
            return None
        cases = _total(counts[place], rules.weeks_back(week, 2))
        return min([level] + [most for few, most in FEW_CASES if cases < few])

    return _weekly_tiles(counts, heads, last, places, "lab", 104, guard, leave_out=leave_out, edges=edges)


def visits(counts, heads, updated, places):
    """Tiles of the colds, from visits to health centres (see centres.by_area)."""
    last = _usable(counts, updated)

    def guard(place, week, level):
        pair = rules.weeks_back(week, 2, rules.HOLIDAYS)
        return None if any((counts[place].get(w) or 0) < FEW_VISITS for w in pair) else level

    return _weekly_tiles(counts, heads, last, places, "visits", 52, guard, skip=rules.HOLIDAYS)


def wastewater(samples, places):
    """Tiles of covid, from the wastewater samples {place: {date: figure}}."""
    def means(series):
        days = sorted(series)
        return {day: (series[before] + series[day]) / 2 for before, day in zip(days, days[1:])}

    national = samples["fi"]
    known = means(national)
    reference, short = sorted(known.values()), _too_short(known)
    if not reference:
        raise SourceError("under two national wastewater samples")

    def tile(place):
        series = samples[place]
        own = place == "fi"
        shared = [day for day in series if day in national]
        totals = _total(national, shared), _total(series, shared)
        pairs = means(series)
        if not pairs or not totals[1]:
            return None

        levels, before = {}, None
        for day in sorted(pairs):
            x = pairs[day] if own else rules.corrected(pairs[day], *totals)
            now = rules.compare(x, reference, own, short, before=before)
            levels[day] = before = now.level

        last = max(series)          # `x` and `now` are of this day
        earlier = [day for day in pairs if day <= last - dt.timedelta(days=14)]
        return {
            "level": now.level,
            "pct": now.pct,
            "dir": rules.direction(pairs[last], pairs[max(earlier)] if earlier else None),
            "from": "own",
            "basis": "wastewater",
            "week": rules.week_id(rules.week_of(last)),
            "cases": None,
            "per100k": None,
            "rna": round(series[last]),
            "record": now.record,
            "edges": _edges(rules.starts(reference, x if own else None, short), totals),
            "weeks": [
                {"week": rules.week_id(rules.week_of(day)), "level": levels[day]}
                for day in sorted(pairs)[-rules.STRIP:]
            ],
        }

    whole_country = tile("fi")
    result = {}
    for place in (p["id"] for p in places):
        measured = place in samples and max(national) - max(samples[place]) <= PLANT_SILENT
        result[place] = (tile(place) if measured else None) or {**whole_country, "from": "fi"}
    return result


def season(diseases, heads, updated, places, silent=None):
    """The seasonal diseases that are in season now, for every place."""
    result = {"show": [], **{place["id"]: {} for place in places}}
    for name, counts in diseases.items():
        leave_out = rules.pandemic if name in HELD_DOWN else None
        found = lab(counts, heads, updated, places, leave_out, silent=silent)
        last = _usable(counts, updated)
        national = _until(counts["fi"], last)
        four = rules.running_means(national, size=4)
        reference = rules.running_means(national, size=4, leave_out=leave_out).values()
        lower = sum(value < four[last] for value in reference) if last in four else 0
        if not rules.in_season(lower, max(len(reference), 1), found["fi"]["level"]):
            continue
        result["show"].append(name)
        for place in counts:
            result[place][name] = {key: found[place][key] for key in ("level", "pct", "dir", "edges")}
    return result


def season_today(season_, too_old_, today):
    """The seasonal part as it holds today, whether it is new or kept from an earlier day."""
    def shown(name):
        return not too_old_ and (name not in TICK_BORNE or rules.ticks_active(today))

    show = [name for name in season_["show"] if shown(name)]
    places = {place: entry for place, entry in season_.items() if place != "show"}
    return {"show": show, **{
        place: {name: tile for name, tile in entry.items() if name in show} for place, entry in places.items()
    }}


def ill_of_20(visits_, updated, places, usable):
    """How many of 20 people are ill now, from all respiratory visits.

    `usable` says of each place whether its own visits can be trusted.
    """
    last = _usable(visits_, updated)

    def factor(place):
        def mean(weeks):
            known = [visits_[place][week] for week in weeks if week in visits_[place]]
            return sum(known) / len(known) if known else 0
        usual = mean(rules.weeks_back(last, 52))
        return mean(rules.weeks_back(last, 2, rules.HOLIDAYS)) / usual if usual else None

    result = {}
    for place in (p["id"] for p in places):
        own = factor(place) if usable.get(place) and place in visits_ else None
        low, high = rules.ill_of_20(factor("fi") if own is None else own)
        result[place] = {"low": low, "high": high, "from": "fi" if own is None else "own"}
    return result


def weekly_series(counts, heads, updated):
    """{place: {season: [[week, per 100 000], ...]}}, usable weeks only."""
    last = _usable(counts, updated)
    result = {}
    for place, series in counts.items():
        seasons = {}
        for week, rate in sorted(_until(per_100k(series, heads[place]), last).items()):
            seasons.setdefault(str(rules.season_of(week)), []).append([week[1], tidy(rate)])
        result[place] = seasons
    return result


def sample_series(samples):
    """{place: {season: [[week, RNA figure], ...]}}."""
    result = {}
    for place, series in samples.items():
        seasons = {}
        for day, rna in sorted(series.items()):
            week = rules.week_of(day)
            seasons.setdefault(str(rules.season_of(week)), []).append([week[1], round(rna)])
        result[place] = seasons
    return result
