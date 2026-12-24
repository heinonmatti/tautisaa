"""Turn Statistics Finland's boundaries into the small map file that the page reads.

    python pipeline/make_map.py                 fetch the boundaries and write site/data/map.json
    python pipeline/make_map.py --input a.json  use a saved copy of the same GeoJSON

The boundaries change at most once a year, so this is run by hand, not with the
weekly data. Needs nothing outside the standard library.

What it writes (coordinates are whole numbers in one drawing, 1000 wide):

    size     width and height of the drawing
    areas    one entry per area on the main map: id, outline (d), point of the icon (x, y)
             or no point when the icon sits in the inset
    inset    the five Uusimaa areas drawn larger in a box under the south coast: "frame" is
             the box and "region" the same piece of the country on the main map (both x, y,
             width, height), "areas" as above, "around" the neighbouring land in the box
    credit   the credit line that the licence asks for
"""
import argparse
import json
import math
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLACES = ROOT / "pipeline" / "places.json"
OUT = ROOT / "site" / "data" / "map.json"

URL = ("https://geo.stat.fi/geoserver/tilastointialueet/wfs?service=WFS&version=2.0.0"
       "&request=GetFeature&typeName=tilastointialueet:hyvinvointialue4500k_2026"
       "&outputFormat=json")

WIDTH = 1000            # width of the drawing, in drawing units
MARGIN = 14             # free edge around the land, in drawing units
MARGIN_WEST = 22        # a little more beside Aland, so that its icon fits
SMALLEST_ISLET = 45     # islets smaller than this (square kilometres) are left out

# Points of the icons, in kilometres of the national grid (ETRS-TM35FIN: east, north).
# They are set by hand so that neighbouring icons keep their distance on a narrow phone and
# the frame round Uusimaa shows its corners. The run stops if a point leaves its area or two
# icons come too close.
POINTS = {
    "ahvenanmaa": (114, 6702),
    "varsinaissuomi": (237, 6735),
    "satakunta": (232, 6831),
    "pirkanmaa": (325, 6856),
    "kantahame": (349, 6771),
    "paijathame": (436, 6799),
    "kymenlaakso": (512, 6741),
    "etelakarjala": (586, 6790),
    "etelasavo": (535, 6869),
    "keskisuomi": (420, 6941),
    "etelapohjanmaa": (306, 6945),
    "pohjanmaa": (240, 7006),
    "keskipohjanmaa": (350, 7058),
    "pohjoissavo": (524, 7000),
    "pohjoiskarjala": (655, 6972),
    "kainuu": (581, 7150),
    "pohjoispohjanmaa": (450, 7178),
    "lappi": (482, 7485),
}

UUSIMAA = ["lansiuusimaa", "keskiuusimaa", "vantaakerava", "helsinki", "itauusimaa"]

# The box under the south coast: as wide as the map, with Uusimaa about four times as large.
# Its edges cut off the ends of West and East Uusimaa. Under each icon stands the name of the
# area, so the points leave room for it, on the narrowest phone too.
INSET_REGION = (303, 6640, 467, 6753)   # west, south, east, north in kilometres of the grid
INSET_TOP = 110                         # drawing units between the map and the box
INSET_EDGE = 2                          # half of the frame's line, so that it is not cut
INSET_POINTS = {
    "lansiuusimaa": (334, 6692),
    "keskiuusimaa": (403, 6736),
    "vantaakerava": (396, 6699),
    "helsinki": (392, 6669),
    "itauusimaa": (441, 6715),
}

ICON_PX = 34            # size of an icon on the narrowest common phone ...
MAP_PX = 316            # ... where the map is this wide


def fetch(path):
    if path:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; tautisaa)"})
    with urllib.request.urlopen(request, timeout=90) as answer:
        return json.loads(answer.read().decode("utf-8"))


def polygons(geometry):
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    raise SystemExit("unexpected geometry: " + geometry["type"])


def ring_area(ring):
    total = 0.0
    for (x1, y1, *_), (x2, y2, *_) in zip(ring, ring[1:]):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def inside(point, rings):
    """Even-odd rule over all rings of one area, so holes count as outside."""
    x, y = point
    hit = False
    for ring in rings:
        for (x1, y1, *_), (x2, y2, *_) in zip(ring, ring[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
    return hit


def path(rings, to_drawing):
    """An SVG path with whole, relative coordinates. Shared borders round the same way, so no gaps."""
    parts = []
    for ring in rings:
        points = []
        for x, y, *_ in ring:
            p = to_drawing(x, y)
            if not points or p != points[-1]:
                points.append(p)
        if points and points[0] == points[-1]:
            points.pop()
        if len(points) < 3:
            continue
        x0, y0 = points[0]
        text = [f"M{x0} {y0}l"]
        steps = []
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            steps.append(f"{xb - xa} {yb - ya}")
        text.append(" ".join(steps).replace(" -", "-"))
        text.append("z")
        parts.append("".join(text))
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="a saved copy of the GeoJSON")
    parser.add_argument("--output", default=str(OUT))
    args = parser.parse_args()

    places = {p["thl"]: p["id"] for p in json.loads(PLACES.read_text(encoding="utf-8"))}
    wanted = set(places.values()) - {"fi"}

    shapes = {}
    for feature in fetch(args.input)["features"]:
        name = feature["properties"]["nimi"].strip()
        if name not in places:
            raise SystemExit("area without a place id: " + name)
        shapes[places[name]] = polygons(feature["geometry"])
    missing = wanted - set(shapes)
    if missing:
        raise SystemExit("areas missing from the boundaries: " + ", ".join(sorted(missing)))

    # Leave out the smallest islets, but never the largest part of an area.
    for place, polys in shapes.items():
        largest = max(ring_area(p[0]) for p in polys)
        shapes[place] = [p for p in polys
                         if ring_area(p[0]) >= SMALLEST_ISLET * 1e6 or ring_area(p[0]) == largest]

    xs = [x for polys in shapes.values() for p in polys for x, *_ in p[0]]
    ys = [y for polys in shapes.values() for p in polys for _, y, *_ in p[0]]
    west, east, south, north = min(xs), max(xs), min(ys), max(ys)
    scale = (WIDTH - MARGIN - MARGIN_WEST) / (east - west)  # drawing units per metre
    height = round((north - south) * scale + 2 * MARGIN)

    def on_map(x, y):
        return round((x - west) * scale + MARGIN_WEST), round((north - y) * scale + MARGIN)

    left, bottom, right, top = INSET_REGION
    larger = (WIDTH - 2 * INSET_EDGE) / (right - left)      # drawing units per kilometre in the box
    fx, fy = INSET_EDGE, height + INSET_TOP
    fw, fh = WIDTH - 2 * INSET_EDGE, round((top - bottom) * larger)
    corner, opposite = on_map(left * 1000, top * 1000), on_map(right * 1000, bottom * 1000)
    region = [*corner, opposite[0] - corner[0], opposite[1] - corner[1]]

    def in_inset(x, y):
        return round((x / 1000 - left) * larger + fx), round((top - y / 1000) * larger + fy)

    areas, inset_areas, icons = [], [], {}
    for place in sorted(shapes):
        rings = [ring for poly in shapes[place] for ring in poly]
        entry = {"id": place, "d": path(rings, on_map)}
        if place in POINTS:
            east_km, north_km = POINTS[place]
            if not inside((east_km * 1000, north_km * 1000), rings) and place != "ahvenanmaa":
                raise SystemExit(f"the icon of {place} is outside its area")
            entry["x"], entry["y"] = on_map(east_km * 1000, north_km * 1000)
            icons[place] = (entry["x"], entry["y"])
        areas.append(entry)
        if place in UUSIMAA:
            east_km, north_km = INSET_POINTS[place]
            if not inside((east_km * 1000, north_km * 1000), rings):
                raise SystemExit(f"the icon of {place} is outside its area")
            x, y = in_inset(east_km * 1000, north_km * 1000)
            inset_areas.append({"id": place, "d": path(rings, in_inset), "x": x, "y": y})
            icons[place] = (x, y)

    # Neighbouring land that shows inside the frame, so that it is not taken for sea.
    around = []
    for place, polys in shapes.items():
        if place in UUSIMAA:
            continue
        for poly in polys:
            points = [in_inset(x, y) for x, y, *_ in poly[0]]
            if any(fx <= x <= fx + fw and fy <= y <= fy + fh for x, y in points):
                around.append(poly[0])

    if set(icons) != wanted:
        raise SystemExit("areas without an icon: " + ", ".join(sorted(wanted - set(icons))))

    # The closest pair, in pixels on a narrow phone.
    names = sorted(icons)
    pairs = sorted((math.dist(icons[a], icons[b]) * MAP_PX / WIDTH, a, b)
                   for i, a in enumerate(names) for b in names[i + 1:])
    print("closest icons at a map width of", MAP_PX, "px:")
    for gap, a, b in pairs[:6]:
        print(f"  {gap:5.1f} px  {a} - {b}")
    if pairs[0][0] < ICON_PX + 2:
        raise SystemExit("two icons would touch")

    result = {
        "size": [WIDTH, fy + fh + INSET_EDGE],
        "areas": areas,
        "inset": {"frame": [fx, fy, fw, fh], "region": region, "around": path(around, in_inset), "areas": inset_areas},
        "credit": "Tilastokeskus, hyvinvointialueet 2026, CC BY 4.0",
    }
    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"{len(areas)} areas, {len(inset_areas)} of them in the inset, drawing {WIDTH} x {result['size'][1]},"
          f" {out.stat().st_size} bytes")
    print("Helsinki:", "helsinki" in shapes, " Aland:", "ahvenanmaa" in shapes)


if __name__ == "__main__":
    sys.exit(main())
