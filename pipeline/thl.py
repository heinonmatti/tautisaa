"""THL's two statistics cubes: the Infectious Diseases Register and Avohilmo.

THL answers 403 to any query that leaves a dimension bare or uses `filter=`,
so every dimension is pinned to a member; the root member opens the whole
dimension. Each answer names its own year, disease and measure, and these are
checked before a figure is used.
"""

import datetime as dt
import json
import re

from errors import SourceError
from jsonstat import Cube

REGISTER = "https://sampo.thl.fi/pivot/prod/fi/ttr/casesweek/fact_ttr_casesweek"
VISITS = "https://sampo.thl.fi/pivot/prod/fi/avopika/pikarap04/fact_ahil_pikarap04"

# Our name: the register's code and its name for the disease.
DISEASES = {
    "flu": ("877719", "Influenssa"),
    "rsv": ("877997", "RSV"),
    "norovirus": ("877752", "Norovirus"),
    "lyme": ("878234", "Lymen borrelioosi"),
    "tbe": ("877823", "TBE (puutiaisenkefaliitti)"),
    "puumala": ("877795", "Puumalavirus"),
    "pertussis": ("878285", "Hinkuyskä"),
}
ALL_AREAS, ALL_DISEASES, CASES, POPULATION = 841988, 878152, 877837, 433796

# Groups that winter epidemics do not move. Their sum is much the same from week to week, so it shows that the
# register is alive.
STEADY = {
    "877768": "chlamydia", "877812": "gonorrhoea", "878135": "campylobacter", "1201804": "salmonella",
    "877725": "yersinia", "878114": "EHEC", "878249": "cryptosporidium", "878191": "pneumococcus",
    "877821": "enterovirus", "877752": "norovirus", "878234": "Lyme disease", "877795": "Puumala virus",
    "877823": "tick-borne encephalitis",
}

# Diagnosis: its code in Avohilmo. The first two are colds.
COLDS = {"J00-J06": 418825, "R74": 418837}
OTHER_RESPIRATORY = {"R80": 418831, "J10": 418839, "J11": 418830}
ALL_PROVIDERS = 26624

# Helsinki goes by another name among the providers than in the register.
PROVIDERS = {"helsinki": "Helsingin sosiaali-, terveys- ja pelastustoimi"}


def facts_url(cube, row, columns):
    pins = ["row=%s-%s" % row] + ["column=%s-%s" % column for column in columns]
    return cube + ".json?" + "&".join(pins)


def cases_url(year_id):
    return facts_url(REGISTER, ("hva", ALL_AREAS),
                     [("nidrreportgroup", ALL_DISEASES), ("measure", CASES), ("yearweek", year_id)])


def population_url(year_id):
    # The population is the same on every disease, so one of them is enough.
    return facts_url(REGISTER, ("hva", ALL_AREAS),
                     [("nidrreportgroup", DISEASES["flu"][0]), ("measure", POPULATION), ("yearweek", year_id)])


def visits_url(diagnosis_id, year_id):
    return facts_url(VISITS, ("palveluntuottaja", ALL_PROVIDERS), [("sairaus", diagnosis_id), ("viikko", year_id)])


def update_date(page):
    """The date that the cube's own page gives for its figures."""
    found = re.search(r"Tiedot päivitetty(?:\s|&nbsp;|<[^>]*>)*(\d{1,2})\.(\d{1,2})\.(\d{4})", page)
    if not found:
        raise SourceError("the page does not say when the figures were updated")
    day, month, year = map(int, found.groups())
    return dt.date(year, month, day)


def year_ids(text, dimension):
    """{year: code} from the cube's list of dimensions.

    The cubes gain their weeks one by one, so a new year may be listed before
    its first week; it is left out until then.
    """
    try:
        listed = json.loads(text[text.index("(") + 1:text.rindex(")")])
        years = next(d for d in listed if d["id"] == dimension)["children"][0]["children"]
        ids = {int(year["label"][-4:]): str(year["sid"]) for year in years if year.get("children")}
    except (ValueError, KeyError, IndexError, StopIteration, TypeError) as error:
        raise SourceError(f"cannot read the years of {dimension}: {error!r}") from None
    if not ids:
        raise SourceError(f"no years in {dimension}")
    return ids


def live_years(ids, today):
    """The current and the previous year, as far as the cube knows them."""
    known = [year for year in ids if year <= today.isocalendar()[0]]
    if not known:
        raise SourceError("the cube holds no year up to now")
    return max(known), max(known) - 1


def _weeks(cube, dimension, year, week_label, year_label):
    """{code: (year, week)}, once the labels have shown that the year is right."""
    weeks, year_seen = {}, False
    for code, label in cube.members(dimension):
        found = re.fullmatch(week_label, label)
        if found:
            weeks[code] = (year, int(found.group(1)))
        elif label == year_label:
            year_seen = True
        else:
            raise SourceError(f"{label!r} is not a week of {year}")
    if not weeks or not year_seen:
        raise SourceError(f"the answer does not hold the weeks of {year}")
    return weeks


def _register(answer, year, places, measure):
    cube = Cube(answer)
    names = [label for _, label in cube.members("measure")]
    if names != [measure]:
        raise SourceError(f"the measure is {names}, not {measure}")
    weeks = _weeks(cube, "yearweek", year, r"Vuosi %d Viikko (\d{2})" % year, "Vuosi %d" % year)
    codes = {label: code for code, label in cube.members("hva")}
    missing = [place["thl"] for place in places if place["thl"] not in codes]
    if missing:
        raise SourceError(f"areas missing from the register: {missing}")
    areas = {place["id"]: codes[place["thl"]] for place in places}
    return cube, cube.members("measure")[0][0], weeks, areas


def read_cases(answer, year, places):
    """{disease: {place: {week: cases}}}. A place without any figure is left out."""
    cube, measure, weeks, areas = _register(answer, year, places, "Tapaukset")
    labels = dict(cube.members("nidrreportgroup"))
    result = {}
    for name, (code, label) in DISEASES.items():
        if labels.get(code) != label:
            raise SourceError(f"disease {code} is {labels.get(code)!r}, not {label!r}")
        result[name] = {}
        for place, area in areas.items():
            cells = {
                week: cube.cell(hva=area, nidrreportgroup=code, measure=measure, yearweek=column)
                for column, week in weeks.items()
            }
            cells = {week: cell for week, cell in cells.items() if cell is not None}
            if cells:
                result[name][place] = cells
    return result


def read_sign_of_life(answer, year, places):
    """({place: {week: cases}} of the steady groups together, the same of all groups together).

    An empty cell counts as none here: a register that says nothing is what is looked for.
    """
    cube, measure, weeks, areas = _register(answer, year, places, "Tapaukset")
    groups = [code for code, _ in cube.members("nidrreportgroup")]
    steady = [code for code in groups if code in STEADY]
    if not steady:
        raise SourceError("the register holds none of the groups that show it to be alive")

    def together(codes, area, column):
        return sum(cube.cell(hva=area, nidrreportgroup=code, measure=measure, yearweek=column) or 0 for code in codes)

    return tuple(
        {place: {week: together(codes, area, column) for column, week in weeks.items()} for place, area in areas.items()}
        for codes in (steady, groups)
    )


def read_population(answer, year, places):
    """{place: people}. A place without a figure is left out."""
    cube, measure, _, areas = _register(answer, year, places, "Väestö")
    disease = cube.members("nidrreportgroup")[0][0]
    result = {}
    for place, area in areas.items():
        for column, _ in cube.members("yearweek"):
            people = cube.cell(hva=area, nidrreportgroup=disease, measure=measure, yearweek=column)
            if people:
                result[place] = people
                break
    return result


def area_of(provider, places):
    """The area whose name the provider carries, or None for a private one."""
    for place in places:
        if place["id"] != "fi" and provider.startswith(PROVIDERS.get(place["id"], place["thl"])):
            return place["id"]
    return None


def provider_number(provider):
    """What stays when a provider gets a new name; the name itself if it has no number."""
    found = re.search(r"\((\d+)\)$", provider)
    return found.group(1) if found else provider


def read_visits(answer, year, diagnosis, places):
    """{provider: {week: visits}} for one diagnosis, public providers only.

    THL lists every provider but leaves counts under five empty; those are not
    in the result. So a rare diagnosis may have no figure at all early in a year.
    """
    cube = Cube(answer)
    pinned = [label for _, label in cube.members("sairaus")]
    if len(pinned) != 1 or not re.match(r"(ICD10|ICPC2): %s\b" % re.escape(diagnosis), pinned[0]):
        raise SourceError(f"the diagnosis is {pinned}, not {diagnosis}")
    code = cube.members("sairaus")[0][0]
    weeks = _weeks(cube, "viikko", year, r"(\d{2})", str(year))
    public = [(provider, label) for provider, label in cube.members("palveluntuottaja") if area_of(label, places)]
    if not public:
        raise SourceError(f"no provider carries the name of an area in {year}")
    result = {}
    for provider, label in public:
        cells = {
            week: cube.cell(palveluntuottaja=provider, sairaus=code, viikko=column)
            for column, week in weeks.items()
        }
        cells = {week: cell for week, cell in cells.items() if cell}
        if cells:
            result[label] = cells
    return result
