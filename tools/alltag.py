# SPDX-License-Identifier: AGPL-3.0-or-later
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "shapely>=2.1"]
# ///
"""Leite freie Wege und Stellplätze aus den Wiener Flächen ab."""
import json
from pathlib import Path

import numpy as np
import shapely as sh

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def freie_wege(city, ring):
    line = sh.LineString(ring["route"])
    p = sh.get_coordinates(line.interpolate(np.arange(0, line.length, 1.)))
    v = np.gradient(p, axis=0)
    n = np.column_stack([-v[:, 1], v[:, 0]]) / np.linalg.norm(v, axis=1)[:, None]
    # Kleine Rundungsfugen in der Triangulierung schließen, Hindernisse aussparen.
    ground = sh.union_all(sh.polygons(city["paving"])).buffer(.04)
    objects = ring["trees"] + [item[0] for k in ("signals", "benches", "lights")
                               for item in city[k]]
    obstacles = sh.union_all(sh.buffer(sh.points(objects), .59, quad_segs=3))
    houses = sh.union_all([sh.Polygon(h["base"]).buffer(0) for h in ring["buildings"]])
    clear = ground.difference(obstacles).difference(houses).buffer(-.42, quad_segs=2)
    sh.prepare(clear)
    paths = []
    rng = np.random.default_rng(692)
    for offset in (5.8, 8.9, 12.8, 16.9, 20.7, 24.9, -6.2, -13.1, -17.7, -21.2, -25.6, -29.8):
        pts = p + n * offset
        ok = sh.contains_xy(clear, *pts.T)
        i = 0
        while i < len(pts) - 12:
            if not ok[i]:
                i += 1
                continue
            end = min(i + int(rng.integers(30, 63)), len(pts) - 1)
            for j in range(end, i + 10, -2):
                segment = sh.LineString([pts[i], pts[j]])
                if ok[j] and 10.1 < segment.length < 67.9 and clear.contains(segment):
                    paths.append(np.round([pts[i], pts[j]], 3).tolist())
                    i = j + 2
                    break
            else:
                i += 2
    return paths


def parkraum(city, ring):
    parking = sh.union_all(sh.polygons(city["parking"])).buffer(.22)
    sh.prepare(parking)
    line = sh.LineString(ring["route"])
    cars = []
    for lot in sh.get_parts(parking):
        if lot.area < 10 or line.distance(lot) > 46:
            continue
        corners = np.array(lot.minimum_rotated_rectangle.exterior.coords)
        edges = np.diff(corners, axis=0)
        sizes = np.linalg.norm(edges, axis=1)
        f = edges[sizes.argmax()] / sizes.max()
        mid = corners[:4].mean(axis=0)
        if f @ (np.array(line.interpolate(line.project(sh.Point(mid)) + 1).coords[0]) -
                np.array(line.interpolate(line.project(sh.Point(mid))).coords[0])) < 0:
            f = -f
        n = np.array([-f[1], f[0]])
        hull = np.array([a*f + b*n for a,b in ((-2.52,-.96),(-2.52,.96),(2.52,.96),(2.52,-.96))])
        for x in np.arange(2.6, sizes.max() - 2.45, 5.85):
            for y in np.arange(.99, sizes.min() - .94, .42):
                c = mid + (x - sizes.max()/2) * f + (y - sizes.min()/2) * n
                if parking.contains(sh.Polygon(c + hull)) and all((c-q)@(c-q)>26.1 for q,_ in cars):
                    cars.append((c, f))
                    break
    return [[c.round(3).tolist(), f.round(5).tolist()] for i, (c, f) in enumerate(cars)
            if (i * 73 + 19) % 103 < 58]


if __name__ == "__main__":
    city = json.loads((ASSETS / "wien/stadt.json").read_bytes())
    ring = json.loads((ASSETS / "ring.json").read_bytes())
    data = {"wege": freie_wege(city, ring), "parkend": parkraum(city, ring)}
    print({k:len(v) for k,v in data.items()})
    (ASSETS / "bahn/alltag.json").write_text(json.dumps(data, separators=(",",":")) + "\n")
