# SPDX-License-Identifier: AGPL-3.0-or-later
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "shapely>=2.1", "pyproj>=3.6"]
# ///
"""Wiener Linie 1 von der Oper bis zum Julius-Raab-Platz. Siehe assets/wien/QUELLEN.md."""

import itertools
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import shapely as sh
from pyproj import Transformer
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "target/wien"
ASSETS = ROOT / "assets"
ORIGIN = np.array([2818.0780505257308, 340433.2457875619])  # GK M34, EPSG:31256
SWITCHES = [4698994089, 4698994092, 4698994109, 8728369417, 4698994120, 4698994126]
BBOX = [
    "16.356,48.199,16.366,48.206",
    "16.366,48.199,16.374,48.206",
    "16.355,48.206,16.366,48.213",
    "16.356,48.213,16.367,48.220",
    "16.366,48.212,16.376,48.220",
    "16.374,48.208,16.381,48.217",
    "16.381,48.208,16.389,48.215",
    "16.350,48.207,16.355,48.218",
    "16.351,48.201,16.356,48.207",
    "16.366,48.205,16.371,48.212",
    "16.374,48.199,16.378,48.205",
]


def fetch(name, url):
    CACHE.mkdir(parents=True, exist_ok=True)
    file = CACHE / name
    if not file.exists():
        temp = file.with_suffix(".part")
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", url, "-o", str(temp)], check=True
        )
        temp.replace(file)
    return file


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    )


def track():
    osm = fetch(
        "osm.json", "https://api.openstreetmap.org/api/0.6/relation/1991686/full.json"
    )
    elements = {
        (e["type"], e["id"]): e for e in json.loads(osm.read_bytes())["elements"]
    }
    projection = Transformer.from_crs(4326, 31256, always_xy=True)

    def xy(ref):
        point = elements["node", ref]
        return (projection.transform(point["lon"], point["lat"]) - ORIGIN) * [1, -1]

    path, halts = [], []
    for member in elements["relation", 1991686]["members"]:
        ref = member["ref"]
        if member["role"] == "stop":
            halts.append(ref)
        elif member["role"] == "":
            nodes = elements["way", ref]["nodes"]
            if path:
                if nodes[0] != path[-1]:
                    nodes = nodes[::-1]
                if path[-1] != nodes[0]:
                    raise ValueError(f"Unterbrechung vor OSM-Weg {ref}")
                nodes = nodes[1:]
            path.extend(nodes)
    halts = halts[halts.index(1625876647) : halts.index(2071872561) + 1]
    if len(halts) != 10 or any(
        elements["node", ref]["tags"].get("railway") != "switch" or ref not in path
        for ref in SWITCHES
    ):
        raise ValueError(
            "Die OSM-Relation hat sich geändert. Halte und Weichen prüfen."
        )
    raw = sh.LineString([xy(ref) for ref in path])
    start = raw.project(sh.Point(xy(halts[0]))) - 60
    end = raw.project(sh.Point(xy(halts[-1]))) + 110
    # Die Richtung an den Knoten kontinuierlich ändern, auch im engen Schottenringbogen.
    samples = raw.interpolate(np.arange(start - 9, end + 11, 1))
    w = np.exp(-0.5 * (np.arange(-9, 10) / 2.5) ** 2)
    smooth = sh.LineString(
        np.column_stack(
            [
                np.convolve(axis, w / w.sum(), mode="valid")
                for axis in sh.get_coordinates(samples).T
            ]
        )
    )
    stops = [smooth.project(sh.Point(xy(ref))) for ref in halts]
    # Haltepunkte als eigene Stützpunkte, keine kurzen Restsegmente.
    d = [0, *stops, stops[-1] + 110]
    chain = np.concatenate(
        [
            np.linspace(a, b, round(b - a), endpoint=False)
            for a, b in itertools.pairwise(d)
        ]
        + [[d[-1]]]
    )
    coords = sh.get_coordinates(smooth.interpolate(chain)).round(4).tolist()
    line = sh.LineString(coords)
    return {
        "route": coords,
        "stops": [coords[np.searchsorted(chain, s)] for s in stops],
        "names": [elements["node", ref]["tags"]["name"] for ref in halts],
        "switches": [round(line.project(sh.Point(xy(ref))), 3) for ref in SWITCHES],
    }


def tile(item):
    name, i = item
    url = (
        "https://data.wien.gv.at/daten/geo?service=WFS&request=GetFeature&version=1.0.0"
        f"&typeName=ogdwien:{name}&outputFormat=application/json&srsName=EPSG:31256&bbox={BBOX[i]},EPSG:4326"
    )
    return fetch(f"{i}-{name}.json", url)


def layer(name, area):
    seen = set()
    for i in range(len(BBOX)):
        data = json.loads(tile((name, i)).read_bytes())
        if data["totalFeatures"] != len(data["features"]):
            raise ValueError(f"{name} unvollständig in {BBOX[i]}")
        for record in data["features"]:
            if record["id"] in seen:
                continue
            seen.add(record["id"])
            g = sh.transform(
                shape(record["geometry"]), lambda xy: (xy - ORIGIN) * [1, -1]
            )
            if g.intersects(area):
                yield g, record["properties"]


def faces(geometry):
    # Die Delaunay-Zerlegung beachtet Innenringe, etwa am Rathausplatz.
    tri = sh.get_parts(
        sh.constrained_delaunay_triangles(sh.set_precision(geometry, 0.01))
    )
    verts = sh.get_coordinates(tri[sh.area(tri) > 0.001])
    return verts.round(2).reshape((-1, 4, 2))[:, :3].tolist()


def edges(geometry):
    lines = sh.get_parts(geometry)
    coords, ix = sh.get_coordinates(lines, return_index=True)
    links = np.stack((coords[:-1], coords[1:]), axis=1).round(2)
    return links[
        (ix[:-1] == ix[1:]) & np.any(links[:, 0] != links[:, 1], axis=1)
    ].tolist()


def surface(tiles, area, epsilon=0.11):
    poly = sh.union_all(tiles, grid_size=0.01).intersection(area)
    return sh.set_precision(poly.simplify(epsilon), 0.01)


def stripes(areas):
    # Weiße halbe Meter, auch an schrägen und gekrümmten Fahrbahnrändern abschneiden.
    for poly in areas:
        corners = np.array(poly.minimum_rotated_rectangle.exterior.coords[:3])
        vectors = np.diff(corners, axis=0)
        length, width = sorted(np.linalg.norm(vectors, axis=1), reverse=True)
        if length < 2.4 or width < 1:
            continue
        along = vectors[np.linalg.norm(vectors, axis=1).argmax()] / length
        side = np.array([-along[1], along[0]]) * width * 0.47
        center = np.array(poly.centroid.coords[0])
        for k in range(-int(length / 2), int(length / 2) + 1):
            p = center + along * k
            a, b = p - 0.25 * along, p + 0.25 * along
            yield sh.Polygon([a - side, b - side, b + side, a + side]).intersection(
                poly
            )


def ground(data, line):
    from collections import defaultdict

    zone = line.buffer(140)
    street = defaultdict(list)
    for g, a in layer("FMZKVERKEHR1OGD", zone):
        street[a["LAYER"]].append(g)
    asphalt = street["Fahrbahn"] + street["Fahrbahnschwelle"] + street["Zebrastreifen"]
    # Das Gegengleis im Spiel liegt 3,25 m links neben der Hauptachse.
    rails = surface(
        street["Schienenbereich"]
        + street["Gleiskörper Wiener Linien"]
        + [
            line.buffer(1.48),
            line.offset_curve(3.25).buffer(1.48),
            line.offset_curve(1.625).buffer(1.8),
        ],
        zone,
    )
    road = surface(asphalt, zone).difference(rails)
    parking = (
        surface(street["Ruhender Verkehr"], zone).difference(road).difference(rails)
    )
    paved = sh.union_all([road, parking, rails])
    grass = surface(
        [
            g
            for g, a in layer("FMZKGRUEN2OGD", zone)
            if "Grünfläche" in a["LAYER"] or a["LAYER"] == "Wiese"
        ],
        zone,
    )
    river = line.buffer(275)
    water = surface(
        [
            g
            for g, a in layer("FMZKGEWOGD", river)
            if a["LAYER"] == "Natürliches Gewässer" and g.area > 100
        ],
        river,
        0.3,
    )
    zebra = [poly for poly in street["Zebrastreifen"] if line.distance(poly) < 55]
    data["road"] = faces(road)
    data["curbs"] = edges(paved.boundary.intersection(line.buffer(60)))
    return {
        "rails": faces(rails),
        "parking": faces(parking),
        "zebra": faces(sh.union_all(list(stripes(zebra)), grid_size=0.01)),
        "grass": faces(grass.difference(paved)),
        "water": faces(water),
        "bank": edges(water.boundary.intersection(line.buffer(160))),
        "paving": faces(
            sh.box(-1550, -2450, 1800, 800)
            .difference(water)
            .difference(paved)
            .difference(grass)
        ),
    }, paved


def rings(polygon):
    from shapely.ops import split

    if not polygon.interiors:
        yield list(polygon.exterior.coords[:-1])
        return
    x = sh.Polygon(polygon.interiors[0]).representative_point().x
    _, low, _, high = polygon.bounds
    for part in sh.get_parts(
        split(polygon, sh.LineString([(x, low - 1), (x, high + 1)]))
    ):
        yield from rings(part)


def houses(line):
    area = line.buffer(350)
    addresses = list(layer("GEBAEUDEINFOOGD", area))
    points = sh.STRtree([p for p, _ in addresses])
    by_code = {a["ACD"]: a for _, a in addresses}
    for geo, a in layer("FMZKBKMOGD", area):
        if a["LAYER"] != "Gebäude" or not a["O_KOTE"] or a["HOEHE_DGM"] is None:
            continue
        d = line.distance(geo)
        h = round(a["O_KOTE"] - a["HOEHE_DGM"], 2)
        if h < 1.5 or d < 5 or geo.area < (8 if d < 85 else 55):
            continue
        if d > 237 and geo.area < 210:
            continue
        code = a["BEZUG"]
        locations = points.query(geo, predicate="covers")
        addr = (
            addresses[locations[0]][1] if len(locations) == 1 else by_code.get(code, {})
        )
        year = 1955 if code == "205845" else addr.get("BAUJAHR")
        floors = 8 if code == "205845" else addr.get("GESCH_ANZ")
        detail = {}
        if year and year > 0:
            detail["year"] = year
        elif addr.get("L_BAUJ") in ["nach 1945", "1946-1976", "Nach 1976"]:
            detail["modern"] = True
        if floors and 2.5 * floors < h < 5.2 * floors:
            detail["floors"] = floors
        simple = sh.set_precision(geo.simplify(0.12 if d < 75 else 0.45), 0.01)
        for part in sh.get_parts(simple):
            for shell in rings(part):
                base = np.array(shell).round(2).tolist()
                if len(base) >= 3 and sh.Polygon(base).area > 1:
                    yield (
                        {"base": base, "height": h, "roof": 0, **detail},
                        code,
                        a["O_KOTE"],
                    )


def avenue(data, line, road):
    sh.prepare(road)
    dimensions = []
    data["trees"] = []
    for g, a in layer("BAUMKATOGD", line.buffer(116)):
        if not a["BAUMHOEHE"] or not a["KRONENDURCHMESSER"]:
            continue
        d = line.project(g)
        p = np.array(line.interpolate(d).coords[0])
        v = np.array(line.interpolate(d + 0.5).coords[0]) - p
        side = (g.x - p[0]) * -v[1] + (g.y - p[1]) * v[0]
        distance = line.distance(g) - (3.25 if side < 0 else 0.0)
        if distance < 2.8 or (side >= 0 and distance < 4.9):
            continue
        height = min(27, max(4.5, a["BAUMHOEHE"] * 5 - 2))
        radius = min(
            height * 0.52, max(1.4, a["KRONENDURCHMESSER"] * 1.5 - 0.5), distance - 1.2
        )
        trunk = max(0.06, min(0.66, (a["STAMMUMFANG"] or 0) / (200 * np.pi)))
        if road.intersects(g.buffer(trunk + 0.07)):
            continue
        data["trees"].append([round(g.x, 2), round(g.y, 2)])
        dimensions.append(
            [height, round(radius, 2), round(trunk, 3), round(distance, 1)]
        )
    return dimensions


def facades(data, line, replaced):
    """Prüfung der Sicht von der Straße vor der Erzeugung von Geschäftslokalen."""
    buildings = [sh.Polygon(h["base"]) for h in data["buildings"]]
    walls = sh.STRtree(buildings)
    result = []
    for i, base in enumerate(buildings):
        if (
            i in replaced
            or base.distance(line) > 72
            or data["buildings"][i]["height"] < 6.5
        ):
            continue
        coords = np.array(base.exterior.coords)
        winding = 1 if base.exterior.is_ccw else -1
        for j, (a, b) in enumerate(itertools.pairwise(coords)):
            mid = (a + b) / 2
            w = np.linalg.norm(a - b)
            if w < 4.2:
                continue
            root = sh.Point(mid)
            offset = line.project(root)
            axis = -winding * (b - a) / w
            outward = np.array([-axis[1], axis[0]])
            if root.distance(line) > 75:
                continue
            if len(walls.query(sh.Point(mid + outward * 0.4), predicate="within")):
                continue
            for shift in [0, -26, 26, -54, 54]:
                center = np.array(line.interpolate(max(0, offset + shift)).coords[0])
                if np.dot(outward, center - mid) < 0.24 * w:
                    continue
                if not len(
                    walls.query(
                        sh.LineString([mid + 0.28 * outward, center]),
                        predicate="intersects",
                    )
                ):
                    result.append([i, j, round(root.distance(line), 1)])
                    break
    return result


def lights(data, line, paved):
    trees = sh.STRtree([sh.Point(p) for p in data["trees"]])
    lamps = []
    benches = []
    walls = sh.STRtree([sh.Polygon(h["base"]) for h in data["buildings"]])
    sh.prepare(paved)
    for i, s in enumerate(np.arange(4, line.length - 2, 17)):
        p = np.array(line.interpolate(s).coords[0])
        v = np.array(line.interpolate(s + 1).coords[0]) - p
        right = np.array([-v[1], v[0]])
        side = 1 if i % 2 else -1
        for d in [7, 8, 10, 12, 16, 19, 21, 24, 27]:
            q = p + side * d * right
            obj = sh.Point(q)
            if (
                paved.intersects(obj.buffer(0.42))
                or len(trees.query(obj, predicate="dwithin", distance=1.5))
                or len(walls.query(obj, predicate="dwithin", distance=2.1))
            ):
                continue
            lamps.append([q.round(2).tolist(), (-side * right).round(3).tolist()])
            if i % 4 == 1:
                seat = obj.buffer(1.15)
                if not paved.intersects(seat) and not len(
                    trees.query(obj, predicate="dwithin", distance=2)
                ):
                    benches.append([q.round(2).tolist(), (-side * v).round(3).tolist()])
                    lamps.pop()
            break
    return lamps, benches


def lanes(line, road):
    """Unterbrochene Linien zwischen den Fahrstreifen am Ring."""
    result = []
    for s in np.arange(0, line.length - 5, 8):
        p, q = sh.get_coordinates(line.interpolate([s, s + 3]))
        f = (q - p) / np.linalg.norm(q - p)
        right = np.array([-f[1], f[0]])
        for direction in [-1, 1]:
            cross = sh.LineString([p, p + direction * right * 30])
            for sec in sh.get_parts(cross.intersection(road)):
                if not 6.05 < sec.length < 14:
                    continue
                count = round(sec.length / 3.3)
                for k in range(1, count):
                    start = np.array(
                        sec.interpolate(k / count, normalized=True).coords[0]
                    )
                    end = start + (q - p)
                    if road.covers(sh.LineString([start, end])):
                        result.append(np.round([start, end], 2).tolist())
    return result


def park_trees(data, line, city):
    # Die Bundesgärten sind im städtischen Baumkataster nicht flächendeckend enthalten.
    land = sh.union_all(sh.polygons(city["grass"]))
    survey = sh.STRtree([sh.Point(p) for p in data["trees"]])
    rng = np.random.default_rng(42)
    for x in range(-925, -121, 11):
        for z in range(-1610, 0, 11):
            p = sh.Point(x + rng.uniform(-2.2, 2.2), z + rng.uniform(-2.2, 2.2))
            if not land.contains(p) or len(
                survey.query(p, predicate="dwithin", distance=13)
            ):
                continue
            distance = line.distance(p)
            if (
                distance < 18
                or 600 < line.project(p) < 850
                and p.x < -610
                and abs((p.x + 690) * 0.659 + (p.y + 245) * 0.752) < 14
            ):
                continue
            data["trees"].append([round(p.x, 2), round(p.y, 2)])
            city["trees"].append(
                [
                    int(rng.integers(10, 18)),
                    round(rng.uniform(3.1, 5.6), 2),
                    0.24,
                    round(distance, 1),
                ]
            )


def traffic_signals(data, line, paved):
    trees = sh.STRtree([sh.Point(p) for p in data["trees"]])
    walls = sh.STRtree([sh.Polygon(h["base"]) for h in data["buildings"]])
    anchors = []
    for site, _ in layer("AKUSTISCHEAMPELOGD", line.buffer(53)):
        s = line.project(site)
        if s < 10:
            continue
        for sign in [-1, 1]:
            for side in [-1, 1]:
                for along in [12, 16, 19, 23]:
                    a = max(0, min(s + sign * along, line.length - 2))
                    p, q = sh.get_coordinates(line.interpolate([a, a + 1]))
                    f = q - p
                    right = np.array([-f[1], f[0]])
                    start = p if side > 0 else p - right * 3.25
                    candidates = [4.9, 5.8, 7.5, 9.5, 12, 14, 16, 18, 21]
                    for d in candidates:
                        root = start + side * d * right
                        obj = sh.Point(root)
                        if (
                            paved.intersects(obj.buffer(0.28))
                            or len(trees.query(obj, predicate="dwithin", distance=1.35))
                            or len(walls.query(obj, predicate="dwithin", distance=1.3))
                        ):
                            continue
                        anchors.append(
                            [
                                root.round(2).tolist(),
                                (f * sign).round(3).tolist(),
                                side * sign,
                            ]
                        )
                        break
                    else:
                        continue
                    break
    return anchors


def main():
    data = track()
    line = sh.LineString(data["route"])
    print(data["names"], data["switches"], flush=True)
    names = [
        "FMZKBKMOGD",
        "FMZKVERKEHR1OGD",
        "BAUMKATOGD",
        "FMZKGRUEN2OGD",
        "GEBAEUDEINFOOGD",
        "MZKBLATT1000OGD",
        "FMZKGEWOGD",
        "AKUSTISCHEAMPELOGD",
    ]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(tile, [(name, i) for name in names for i in range(len(BBOX))]))
    # Durchblick über die erste Haltestelle in den Kärntner Ring.
    p, q = np.array(data["route"][:2])
    boulevard = sh.LineString([p + (p - q) * 158, *data["route"]])
    city, paved = ground(data, boulevard)
    road = sh.union_all(sh.polygons(data["road"]))
    city["trees"] = avenue(data, boulevard, road)
    print("Bäume aus dem Baumkataster", len(city["trees"]))
    park_trees(data, line, city)
    data["buildings"], codes, eaves = zip(*houses(line))
    city["signals"] = traffic_signals(data, line, paved)
    from wien_modelle import import_models

    tiles = [a["MZK1000"] for _, a in layer("MZKBLATT1000OGD", line.buffer(355))]
    city["replaced"] = import_models(
        ASSETS, tiles, ORIGIN, fetch, codes, data["buildings"], eaves, line
    )
    city["fronts"] = facades(data, line, set(city["replaced"]))
    city["lights"], city["benches"] = lights(data, boulevard, paved)
    city["lanes"] = lanes(boulevard, road)
    print({k: len(v) for k, v in data.items()}, {k: len(v) for k, v in city.items()})
    dump(ASSETS / "ring.json", data)
    dump(ASSETS / "wien/stadt.json", city)


if __name__ == "__main__":
    main()
