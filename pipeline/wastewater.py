"""THL's weekly report on respiratory viruses in wastewater, through a mirror.

The report holds three viruses in one table. Only the coronavirus rows are
read, and only those of the present laboratory method.
"""

import csv
import datetime as dt
import io
import re
from urllib.parse import quote

from errors import SourceError
from jsonstat import number

LISTING = "https://api.github.com/repos/turvanen/jatevedet/contents/data"
REPORT = re.compile(r"Hengitystievirusten.*(\d{4}-\d{2}-\d{2})\.csv")

VIRUS = "SARS-CoV-2"
METHOD, METHOD_SINCE = "dPCR A", dt.date(2024, 12, 30)
NATIONAL = "Aggregoitu"
TOO_LITTLE_TO_COUNT = {"Havaittiin (alhainen määrä)", "Ei havaittu"}

DATE, CITY, METHOD_USED, NAME, RESULT, RNA = (
    "Näytteen päivämäärä", "Puhdistamon sijainti", "Menetelmä", "Virus",
    "Jätevesitulos näytteestä", "Normalisoitu RNA-lukumäärä",
)


def newest_report(listing):
    """The address of the newest report, by the date in its name."""
    reports = {}
    for item in listing:
        found = REPORT.fullmatch(item["name"])
        if found:
            reports[found.group(1)] = item["download_url"]
    if not reports:
        raise SourceError("no wastewater report in the listing")
    return quote(reports[max(reports)], safe=":/?=&%")


def read_samples(text, places):
    """{place: {date: RNA figure}}: the national figure and the measured plants."""
    rows = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    missing = {DATE, CITY, METHOD_USED, NAME, RESULT, RNA} - set(rows.fieldnames or [])
    if missing:
        raise SourceError(f"columns missing from the wastewater report: {sorted(missing)}")
    cities = {place["plant_city"]: place["id"] for place in places if "plant_city" in place}
    cities[NATIONAL] = "fi"

    found = {}
    for row in rows:
        day = dt.date.fromisoformat(row[DATE])
        if row[NAME] != VIRUS or day < METHOD_SINCE or row[CITY] not in cities:
            continue
        if row[METHOD_USED] != METHOD:
            raise SourceError(f"the laboratory method is now {row[METHOD_USED]!r}; its figures cannot be compared")
        rna = number(row[RNA])
        if rna is None:
            if row[RESULT] not in TOO_LITTLE_TO_COUNT:
                continue
            rna = 0
        found.setdefault(cities[row[CITY]], {}).setdefault(day, []).append(rna)
    if "fi" not in found:
        raise SourceError("no national coronavirus figure in the wastewater report")
    # Tampere changed plants in 2025 and measured both for three weeks.
    return {place: {day: sum(v) / len(v) for day, v in sorted(days.items())} for place, days in found.items()}
