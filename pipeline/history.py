"""Finished years, stored so that the daily build fetches only two of them.

One file holds one year of one source: register-2018.json, visits-2023.json.
Each series is a list whose first number belongs to week 1; an empty week is
null.
"""

import datetime as dt
import json
import pathlib
import re


def weeks_in(year):
    return dt.date(year, 12, 28).isocalendar()[1]


def save(folder, source, year, figures, population=None):
    """`figures` is {name: {place: {week: count}}}."""
    content = {"year": year, "population": population, "figures": {
        name: {
            place: [series.get((year, week)) for week in range(1, weeks_in(year) + 1)]
            for place, series in places.items()
        }
        for name, places in figures.items()
    }}
    path = pathlib.Path(folder) / f"{source}-{year}.json"
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n")
    return path


def load(folder, source):
    """{year: {"figures": ..., "population": ...}} for every stored year."""
    found = {}
    for path in sorted(pathlib.Path(folder).glob(f"{source}-*.json")):
        year = int(re.search(r"-(\d{4})\.json$", path.name).group(1))
        with open(path, encoding="utf-8") as file:
            content = json.load(file)
        found[year] = {"population": content["population"], "figures": {
            name: {
                place: {(year, i + 1): count for i, count in enumerate(counts) if count is not None}
                for place, counts in places.items()
            }
            for name, places in content["figures"].items()
        }}
    return found
