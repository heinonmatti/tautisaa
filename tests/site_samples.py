"""Made-up data files in the shape that DESIGN.md fixes, for testing the page.

None of the figures are real. `latest()` gives a whole latest.json in which every kind of
tile appears; its arguments force a level, so that each sky can be seen.
"""

import datetime
import json
import math
import pathlib
import random

PLACES = json.loads(
    (pathlib.Path(__file__).resolve().parent.parent / "pipeline" / "places.json").read_text(encoding="utf-8")
)
TILES = ("flu", "covid", "rsv", "colds")
SEASONAL = ("norovirus", "lyme", "tbe", "puumala", "pertussis")
WEEKS = ["2026-W%02d" % w for w in range(42, 52)]
TODAY = "2026-12-24T09:00:00+02:00"

PCT = [12, 58, 82, 93, 98]          # a share that belongs to each level
FLU_PCT = [12, 58, 72, 88, 98]      # flu has cut points of its own
BASIS = {"flu": "lab", "covid": "wastewater", "rsv": "lab", "colds": "visits"}
EDGES = {"lab": [3, 9, 17, 29], "visits": [100, 190, 280, 390], "wastewater": [8000, 18000, 30000, 46000]}      # to suit series()


def tile(name, level, direction, borrowed=False, path=None, record=False):
    """One entry of now[place]."""
    if level is None:
        return {"level": None, "pct": None, "dir": None, "from": "own", "basis": BASIS[name], "week": None,
                "cases": None, "per100k": None, "record": False, "edges": None, "weeks": []}
    if path is None:
        path = [max(0, level - round((9 - i) * (0.5 if direction > 0 else 0.1))) for i in range(10)]
    found = {"level": level, "pct": (FLU_PCT if name == "flu" else PCT)[level], "dir": direction, "from": "fi" if borrowed else "own",
             "basis": BASIS[name], "week": WEEKS[-1], "cases": 40 + 350 * level,
             "per100k": round(0.7 + 6.4 * level, 1), "record": record, "edges": EDGES[BASIS[name]],
             "weeks": [{"week": w, "level": v} for w, v in zip(WEEKS, path)]}
    if name == "covid":
        found.update(cases=None, per100k=None, rna=21000 + 30000 * level)
    if name == "colds":
        found.update(cases=9000 + 9500 * level, per100k=160 + 170 * level)
    return found


def overall(tiles):
    """The highest of the area's own tiles, or of the national ones where it has no level of its own."""
    for source in ("own", "fi"):
        from_there = {name: t for name, t in tiles.items() if t["from"] == source}
        if any(t["level"] is not None for t in from_there.values()):
            tiles = from_there
            break
    levels = {name: t["level"] for name, t in tiles.items() if t["level"] is not None}
    top = max(levels.values(), default=None)
    worst = [name for name in levels if levels[name] == top]
    weeks = []
    for i, week in enumerate(WEEKS):
        seen = [t["weeks"][i]["level"] for t in tiles.values() if t["weeks"]]
        weeks.append({"week": week, "level": max(seen, default=None)})
    return {"level": top, "worst": worst, "dir": max((tiles[n]["dir"] for n in worst), default=None), "weeks": weeks}


def place(levels, directions=(2, 1, 0, -1), borrowed=(), ill=(1.0, 2.9), ill_from="own", record=()):
    tiles = {name: tile(name, level, d, name in borrowed, record=name in record)
             for name, level, d in zip(TILES, levels, directions)}
    return {"overall": overall(tiles), "ill20": {"low": ill[0], "high": ill[1], "from": ill_from}, **tiles}


def latest(force=None, season=("puumala", "norovirus"), updated=None):
    """A whole latest.json. `force` is {place id: arguments of place()}."""
    chance = random.Random(20)
    now = {}
    for p in PLACES:
        levels = [chance.choice([0, 1, 1, 2, 2, 3, 4]) for _ in TILES]
        directions = [chance.choice([-2, -1, 0, 1, 2]) for _ in TILES]
        now[p["id"]] = place(levels, directions, () if p.get("plant_city") or p["id"] == "fi" else ("covid",))
    now["fi"] = place((2, 4, 0, 1), (2, 1, 2, 0), record=("covid",))
    now["ahvenanmaa"] = place((1, 4, 0, None), (0, 1, 0, None), ("covid",), ill_from="fi")
    for name, arguments in (force or {}).items():
        now[name] = place(**arguments)
    seasons = {"show": list(season)}
    for p in PLACES:
        seasons[p["id"]] = {d: {"level": chance.choice([0, 1, 2]), "pct": 66, "dir": chance.choice([-1, 0, 1]),
                                "edges": EDGES["lab"]} for d in season}
    if season:
        seasons["ahvenanmaa"] = {}
        seasons["helsinki"][season[0]] = {"level": None, "pct": None, "dir": None, "edges": None}
    return {
        "generated": TODAY,
        "updated": updated or {"register": "2026-12-23", "visits": "2026-12-23",
                               "wastewater": "2026-12-14", "maripoc": "2026-12-20"},
        "places": [{"id": p["id"], "fi": p["fi"], "en": p["en"], "pop": 200000} for p in PLACES],
        "now": now,
        "season": seasons,
        "maripoc": {"weeks": [{"from": "2026-12-14", "to": "2026-12-20", "height": 1.0,
                               "share": {"flu_a": 0.65, "flu_b": 0.01, "covid": 0.16, "rsv": 0.04, "other": 0.14}}]},
    }


def season_weeks(year):
    """From week 27 to week 26. The seasons that start in 2020 and 2026 have a week 53."""
    last = datetime.date(year, 12, 28).isocalendar()[1]
    return [*range(27, last + 1), *range(1, 27)]


def series():
    """A whole series.json: one winter wave a season, a different height each time."""
    result = {}
    for name in TILES + SEASONAL:
        first, scale = {"covid": (2024, 60000), "colds": (2023, 500)}.get(name, (2018, 40))
        chance = random.Random(name)
        by_place = {}
        for p in PLACES:
            seasons = {}
            for year in range(first, 2027):
                height, top = scale * chance.uniform(0.35, 1), chance.uniform(27, 34)
                weeks = season_weeks(year)
                seasons[str(year)] = [
                    [week, round(height * (0.04 + math.exp(-((i - top) / 5) ** 2)), 2)]
                    for i, week in enumerate(weeks[:25] if year == 2026 else weeks)
                ]
            by_place[p["id"]] = seasons
        result[name] = by_place
    return result


def skies():
    """The whole country at every level from sun to storm, and in fog."""
    four = {
        "sun": dict(levels=(0, 0, 0, 0), directions=(0, -1, 0, 0), ill=(0.3, 0.9)),
        "hazy": dict(levels=(1, 0, 1, 0), directions=(1, 0, 0, -1), ill=(0.6, 1.7)),
        "rain": dict(levels=(2, 1, 0, 1), directions=(2, 0, 1, 0), ill=(0.9, 2.5)),
        "heavy": dict(levels=(3, 2, 1, 2), directions=(1, 2, 0, 0), ill=(1.4, 4.0)),
        "storm": dict(levels=(4, 2, 1, 3), directions=(-2, -1, 0, 1), ill=(2.2, 6.0)),
        "fog": dict(levels=(None, None, None, None), directions=(None,) * 4),
    }
    return {name: latest(force={"fi": arguments}) for name, arguments in four.items()}
