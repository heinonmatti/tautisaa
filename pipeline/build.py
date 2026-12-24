"""Fetches the sources and writes site/data/latest.json and site/data/series.json.

    python pipeline/build.py                 the daily build
    python pipeline/build.py --save-history  stores finished years in pipeline/history

DESIGN.md holds the rules and the contract of the two files. When a source
fails, its last good values stay, with their old date, and the build goes on;
values that get too old turn to fog. An answer that is valid but has lost its
latest figures counts as a failure. Only a register that fails before there is
any file stops the build.
"""

import argparse
import datetime as dt
import json
import os
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

import centres
import clock
import history
import maripoc
import rules
import thl
import tiles
import wastewater
import web
from errors import SourceError

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLACES = ROOT / "pipeline" / "places.json"
HISTORY = ROOT / "pipeline" / "history"
DATA = ROOT / "site" / "data"

TILES = {"flu": "lab", "covid": "wastewater", "rsv": "lab", "colds": "visits"}
SEASONAL = ("norovirus", "lyme", "tbe", "puumala", "pertussis")
SERIES = {"register": ("flu", "rsv") + SEASONAL, "visits": ("colds",), "wastewater": ("covid",)}
BASIS = {"register": "lab", "visits": "visits", "wastewater": "wastewater"}
SOURCES = ("register", "visits", "wastewater", "maripoc")
FIRST_YEAR = {"register": 2018, "visits": 2023}     # colds before 2023 lack many providers
SETTLED = dt.timedelta(days=90)                     # a year is stored this long after its end


def load_places():
    with open(PLACES, encoding="utf-8") as file:
        return json.load(file)


def warn(text):
    print(f"WARNING: {text}")
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning::{text}")


# Fetching: one function for each source, all at the same time

def _json(answer):
    return json.loads(answer.body.decode("utf-8"))


def _cube(fetch, cube, dimension):
    """The cube's update date and its years.

    The date is asked first. Were the figures to change in between, an old
    date only delays a week; a new date with old figures would let an
    unfinished week through.
    """
    updated = thl.update_date(fetch(cube).body.decode("utf-8"))
    return updated, thl.year_ids(fetch(cube + ".dimensions.json").body.decode("utf-8"), dimension)


def _missing_years(ids, live, stored, first):
    """Finished years that the history lacks; they are fetched as well."""
    years = [year for year in range(first, min(live)) if year not in stored]
    unknown = [year for year in (*years, *live) if year not in ids]
    if unknown:
        raise SourceError(f"the cube does not hold {unknown}")
    if years:
        print(f"Not in the history, so fetched: {years}")
    return years


def _add(total, part):
    for key, series in part.items():
        mine = total.setdefault(key, {})
        for week, count in series.items():
            mine[week] = mine.get(week, 0) + count


def _register_years(fetch, ids, years, places):
    """{year: {"figures": {disease: {place: {week: cases}}}, "population": {place: people}, "life": ...}}

    For "life" see thl.read_sign_of_life.
    """
    urls = [url for year in years for url in (thl.cases_url(ids[year]), thl.population_url(ids[year]))]
    answers = [_json(answer) for answer in web.fetch_all(fetch, urls)]
    return {
        year: {
            "figures": thl.read_cases(answers[2 * i], year, places),
            "population": thl.read_population(answers[2 * i + 1], year, places),
            "life": thl.read_sign_of_life(answers[2 * i], year, places),
        }
        for i, year in enumerate(years)
    }


def _visit_years(fetch, ids, years, places, diagnoses):
    """{year: {provider: {week: visits}}}, the diagnoses added up."""
    wanted = [(year, name) for year in years for name in diagnoses]
    answers = web.fetch_all(fetch, [thl.visits_url(diagnoses[name], ids[year]) for year, name in wanted])
    result = {year: {} for year in years}
    for (year, name), answer in zip(wanted, answers):
        _add(result[year], thl.read_visits(_json(answer), year, name, places))
    return result


def _newest_names(by_year):
    """The same visits with every provider under its newest name, so that a new name is no new centre."""
    names = {thl.provider_number(name): name for year in sorted(by_year) for name in by_year[year]}
    return {
        year: {names[thl.provider_number(name)]: series for name, series in found.items()}
        for year, found in by_year.items()
    }


def fetch_register(fetch, today, places, folder):
    updated, ids = _cube(fetch, thl.REGISTER, "yearweek")
    stored = history.load(folder, "register")
    live = thl.live_years(ids, today)
    years = (*_missing_years(ids, live, stored, FIRST_YEAR["register"]), *live)
    fresh = _register_years(fetch, ids, years, places)
    cases, heads = {}, {}
    for year, found in {**stored, **fresh}.items():
        for name, by_place in found["figures"].items():
            for place, series in by_place.items():
                cases.setdefault(name, {}).setdefault(place, {}).update(series)
        for place, people in found["population"].items():
            heads.setdefault(place, {})[year] = people
    steady, everything = {}, {}
    for year in live:
        for total, part in zip((steady, everything), fresh[year]["life"]):
            _add(total, part)
    return updated, cases, heads, steady, everything


def fetch_visits(fetch, today, places, folder):
    updated, ids = _cube(fetch, thl.VISITS, "viikko")
    stored = history.load(folder, "visits")
    live = thl.live_years(ids, today)
    years = (*_missing_years(ids, live, stored, FIRST_YEAR["visits"]), *live)
    fresh = _visit_years(fetch, ids, years, places, thl.COLDS)
    others = _visit_years(fetch, ids, live, places, thl.OTHER_RESPIRATORY)
    colds, respiratory = {}, {}
    for year, found in _newest_names({**{y: s["figures"]["colds"] for y, s in stored.items()}, **fresh}).items():
        _add(colds, found)
        if year in live:
            _add(respiratory, found)
            _add(respiratory, others[year])
    return updated, colds, respiratory


def fetch_wastewater(fetch, places):
    report = fetch(wastewater.newest_report(_json(fetch(wastewater.LISTING))))
    return wastewater.read_samples(report.body.decode("utf-8"), places)


def fetch_chart(fetch):
    answer = fetch(maripoc.CHART)
    bars = maripoc.read_chart(answer.body)
    weeks = maripoc.weeks_of(answer.headers.get("Last-Modified"), len(bars))
    return [{"from": first.isoformat(), "to": last.isoformat(), **bar} for (first, last), bar in zip(weeks, bars)]


# Making the parts of the two files

def _silent(source, national, updated, skip=()):
    """The weeks in which a source was silent. The log warns when the newest week that should be in is one of them."""
    silent, due = rules.silent_weeks(national), rules.newest_due(updated, skip)
    if due in silent or due not in national:
        warn(f"{source} is silent: it holds next to nothing for {rules.week_id(due)}, so the last good week stands")
    return silent


def _without(weeks, counts):
    """The same series without these weeks: what a silent source writes is no figure, not even zero."""
    return {
        name: {week: count for week, count in series.items() if week not in weeks} for name, series in counts.items()
    }


def make_register(found, places):
    updated, cases, heads, steady, everything = found
    silent = _silent("register", steady["fi"], updated)
    cases = {name: _without(silent, by_place) for name, by_place in cases.items()}
    areas = tiles.silent_areas(_without(silent, steady), _without(silent, everything))
    return {
        "updated": updated.isoformat(),
        "heads": heads,
        "tiles": {
            name: tiles.lab(cases[name], heads, updated, places, rules.pandemic, rules.edges_of(name), areas)
            for name in ("flu", "rsv")
        },
        "season": tiles.season({name: cases[name] for name in SEASONAL}, heads, updated, places, areas),
        "series": {name: tiles.weekly_series(cases[name], heads, updated) for name in SERIES["register"]},
    }


def _tell_left_out(changed, shares, places):
    """The health centres left out, by area, for the log."""
    print(f"Health centres left out of the visits, because their reporting has changed: {len(changed)}")
    for place in places:
        mine = sorted(provider for provider in changed if thl.area_of(provider, places) == place["id"])
        if mine:
            share = shares.get(place["id"], 0)
            print(f"  {place['fi']}: {share:.0%} of the past year's visits".replace("%", " %")
                  + (", so fog" if share > centres.MOST else ""))
        for provider in mine:
            before, now = (count / centres.WEEKS for count in changed[provider])
            print(f"    {provider}: {before:.0f} -> {now:.0f} a week")


def make_visits(found, places, heads):
    updated, colds, respiratory = found
    silent = _silent("visits", centres.by_area(colds, places)["fi"], updated, rules.HOLIDAYS)
    colds, respiratory = _without(silent, colds), _without(silent, respiratory)
    last = rules.usable_week(centres.by_area(colds, places)["fi"], updated)
    if last is None:
        raise SourceError("no usable week of visits")
    changed = centres.left_out(colds, last)
    shares = centres.share_left_out(colds, places, changed, last)
    _tell_left_out(changed, shares, places)
    counts = {
        place: series for place, series in centres.by_area(colds, places, changed).items()
        if shares.get(place, 0) <= centres.MOST
    }
    made = tiles.visits(counts, heads, updated, places)
    usable = {place: tile["level"] is not None for place, tile in made.items()}
    return {
        "updated": updated.isoformat(),
        "tiles": {"colds": made},
        "ill20": tiles.ill_of_20(centres.by_area(respiratory, places, changed), updated, places, usable),
        "series": {"colds": tiles.weekly_series(counts, heads, updated)},
    }


def make_wastewater(samples, places):
    return {
        "updated": max(samples["fi"]).isoformat(),
        "tiles": {"covid": tiles.wastewater(samples, places)},
        "series": {"covid": tiles.sample_series(samples)},
    }


def make_chart(weeks):
    return {"updated": weeks[-1]["to"], "maripoc": {"weeks": weeks}}


# Putting the files together

def read_earlier(path):
    """The earlier file, or an empty dictionary."""
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return {}


def write(path, content):
    """Writes beside the old file first, so that a stop halfway breaks nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".new")
    text = json.dumps(content, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    with open(draft, "w", encoding="utf-8", newline="\n") as file:
        file.write(text + "\n")
    os.replace(draft, path)


def _by_week(line):
    """{week: figure} from one line of series.json."""
    return {rules.week_in(int(season), number): figure for season, points in line.items() for number, figure in points}


def check_still_there(source, made, earlier, today):
    """Raises an error when the latest national figures of the earlier file have gone, or have lost over half.

    An answer can be valid and yet hold nothing. The diseases of a source are
    added up, because the figures of a rare one alone halve by chance. Weeks
    that are too old by now are left aside, so that a lasting change of the
    source gets through once the earlier figures have turned to fog.
    """
    weeks, before, now = [], 0, 0
    for name in SERIES.get(source, ()):
        old, new = (_by_week(series.get(name, {}).get("fi", {})) for series in (earlier, made))
        week = max(old, default=None)
        if week and not rules.too_old(week, today, BASIS[source]):
            weeks.append(week)
            before += old[week]
            now += new.get(week, 0)
    if 2 * now < before:
        raise SourceError(f"its figures for {rules.week_id(max(weeks))} have fallen from {before:g} to {now:g}")


def build(fetch, now, places, data=DATA, folder=HISTORY):
    today = now.date()
    latest, series = read_earlier(data / "latest.json"), read_earlier(data / "series.json")

    parts = {}

    def attempt(name, work):
        try:
            part = work()
            check_still_there(name, part.get("series", {}), series, today)
            return part
        except Exception as error:      # one source must not take the others down
            warn(f"{name} failed, so its last good values stay: {type(error).__name__}: {error}")
            return None

    with ThreadPoolExecutor(len(SOURCES)) as pool:
        waiting = {
            "register": pool.submit(fetch_register, fetch, today, places, folder),
            "visits": pool.submit(fetch_visits, fetch, today, places, folder),
            "wastewater": pool.submit(fetch_wastewater, fetch, places),
            "maripoc": pool.submit(fetch_chart, fetch),
        }

    parts["register"] = attempt("register", lambda: make_register(waiting["register"].result(), places))
    if parts["register"]:
        heads = parts["register"]["heads"]
    elif latest.get("now"):
        heads = {place["id"]: {today.year: place["pop"]} for place in latest["places"]}
    else:
        sys.exit("ERROR: the register failed and there is no earlier file to fall back on")
    parts["visits"] = attempt("visits", lambda: make_visits(waiting["visits"].result(), places, heads))
    parts["wastewater"] = attempt("wastewater", lambda: make_wastewater(waiting["wastewater"].result(), places))
    parts["maripoc"] = attempt("maripoc", lambda: make_chart(waiting["maripoc"].result()))

    write(data / "latest.json", _latest(parts, latest, now, places, heads))
    write(data / "series.json", _series(parts, series))
    return parts


def _latest(parts, earlier, now, places, heads):
    today = now.date()
    made = {name: by_place for part in parts.values() if part for name, by_place in part.get("tiles", {}).items()}

    def before(place):
        return earlier.get("now", {}).get(place, {})

    def newest(name, place):
        """The tile of this build or, when its source has failed, the last good one."""
        return made[name][place] if name in made else before(place).get(name) or tiles.fog(TILES[name])

    def ill_of_20(place):
        if tiles.too_old(newest("colds", "fi"), today):
            return None
        return parts["visits"]["ill20"][place] if parts["visits"] else before(place).get("ill20")

    entries = {}
    for place in (p["id"] for p in places):
        mine = {name: tiles.as_of(newest(name, place), today) for name in TILES}
        entries[place] = {"overall": rules.overall(mine, today), "ill20": ill_of_20(place), **mine}
    season = parts["register"]["season"] if parts["register"] else earlier["season"]
    return {
        "generated": now.isoformat(),
        "updated": {
            name: parts[name]["updated"] if parts[name] else earlier.get("updated", {}).get(name) for name in SOURCES
        },
        "places": [
            {"id": p["id"], "fi": p["fi"], "en": p["en"], "pop": heads[p["id"]][max(heads[p["id"]])]} for p in places
        ],
        "now": entries,
        "season": tiles.season_today(season, tiles.too_old(newest("flu", "fi"), today), today),
        "maripoc": parts["maripoc"]["maripoc"] if parts["maripoc"] else earlier.get("maripoc") or {"weeks": []},
    }


def _series(parts, earlier):
    result = {}
    for source, names in SERIES.items():
        for name in names:
            result[name] = parts[source]["series"][name] if parts[source] else earlier.get(name, {})
    return {name: result[name] for name in (*TILES, *SEASONAL)}


def save_history(fetch, now, places, folder=HISTORY):
    """Stores every year that ended long enough ago for its figures to have settled."""
    def settled(ids, first):
        return [year for year in sorted(ids) if year >= first
                and rules.last_day((year, history.weeks_in(year))) + SETTLED <= now.date()]

    folder.mkdir(parents=True, exist_ok=True)
    _, ids = _cube(fetch, thl.REGISTER, "yearweek")
    for year, found in _register_years(fetch, ids, settled(ids, FIRST_YEAR["register"]), places).items():
        print("Stored", history.save(folder, "register", year, found["figures"], found["population"]).name)
    _, ids = _cube(fetch, thl.VISITS, "viikko")
    for year, colds in _visit_years(fetch, ids, settled(ids, FIRST_YEAR["visits"]), places, thl.COLDS).items():
        print("Stored", history.save(folder, "visits", year, {"colds": colds}).name)


def summary(latest):
    """A few lines for the log."""
    lines = [f"Updated: {latest['updated']}", f"In season: {latest['season']['show']}"]
    for place in latest["places"]:
        entry = latest["now"][place["id"]]
        cells = [f"{name} {entry[name]['level']} ({entry[name]['dir']})" for name in ("overall", *TILES)]
        lines.append(f"{place['fi']:18s} " + "  ".join(cells))
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Builds the data files of the page.")
    parser.add_argument("--save-history", action="store_true", help="store finished years in pipeline/history")
    if parser.parse_args().save_history:
        save_history(web.fetch, clock.now(), load_places())
        return
    build(web.fetch, clock.now(), load_places())
    print(summary(read_earlier(DATA / "latest.json")))


if __name__ == "__main__":
    main()
