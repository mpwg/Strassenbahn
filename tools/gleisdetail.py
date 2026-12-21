# SPDX-License-Identifier: AGPL-3.0-or-later
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "shapely>=2.1"]
# ///
"""Wiener Querabspannungen über der Achse, mit Masten abseits der Fahrbahn."""
import json
from pathlib import Path

import numpy as np
import shapely as sh

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def load(path):
    return json.loads((ASSETS / path).read_text())


def anchors(path, profile, fixed):
    # Kurze Sehnen in Bögen, damit die seitliche Auslenkung über beiden
    # Gleisen auch mit dem Zickzack innerhalb des Schleifstücks bleibt.
    points = np.array(path)
    tangent = np.gradient(points, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    other = profile["between"] if fixed else 0
    axes = np.stack((points, points - other * normal))
    i = 0
    while True:
        yield points[i], normal[i], i
        if i == len(points) - 1:
            break
        # Über den Weichenzungen treffen sich zwei Drähte im selben Halter.
        limit = min((j for j in fixed if j > i), default=len(points) - 1)
        end = min(i + profile["spacing"], limit)
        if 0 < limit - end < 10:
            end -= 7
        while end > i + 2:
            chord = np.linspace(axes[:, i], axes[:, end], end - i + 1, axis=1)
            if np.linalg.norm(chord - axes[:, i:end + 1], axis=2).max() < 0.175:
                break
            end -= 1
        i = end


def sites(route, city, branches, between):
    # Die Querdrähte dürfen schräg verlaufen, etwa über einer Kreuzung.
    def surface(items):
        return sh.union_all(sh.polygons(np.array(items)))
    ground = sh.union_all([surface(city[k]) for k in ("paving", "grass")])
    line = sh.LineString(route["route"])
    unsafe = sh.union_all([
        sh.LineString(path).buffer(1.95) for path in branches
    ] + [
        line.buffer(2.05), line.offset_curve(-between).buffer(2.05),
        sh.MultiPoint(route["trees"]).buffer(0.65),
        sh.MultiPoint([p for p, _ in city["lights"] + city["benches"]]).buffer(0.85),
        sh.MultiPoint([p for p, _, _ in city["signals"]]).buffer(0.85),
        surface(city["zebra"]).buffer(0.35),
    ])
    safe = ground.buffer(-0.15).difference(unsafe)
    sh.prepare(safe)
    return safe


def support_layout(paths, safe, profile, junctions):
    # Suchraster mit einer Vorliebe für kurze, wenig geneigte Abspannungen.
    x, z = np.mgrid[0:25:0.65, -16:16.5:0.8]
    order = np.argsort((x + 1.65 * abs(z)).ravel(), kind="stable")
    offsets = np.column_stack((x.ravel()[order], z.ravel()[order]))
    used = []
    spans = []
    for index, path in enumerate(paths):
        row = []
        main = index == 0
        fixed = [200, *junctions] if main else []
        for p, n, i in anchors(path, profile, fixed):
            if i == 0 and not main:
                root = next(r for r in spans[0] if r[0] == junctions[index - 1])
                row.append([0, *root[1:]])
                continue
            poles = []
            for side in (-1, 1):
                minimum = 4.65 if main and side > 0 else 2.8
                if main and side < 0:
                    minimum += profile["between"]
                across, along = offsets.T
                trial = (p + ((across + minimum) * side)[:, None] * n
                         + along[:, None] * [n[1], -n[0]])
                valid = trial[sh.contains_xy(safe, *trial.T)]
                if len(valid) == 0:
                    raise ValueError(f"Kein freier Mast bei {p}, Seite {side}")
                pos = valid[0]
                near = next((j for j, q in enumerate(used)
                             if np.linalg.norm(pos - q) < 3.2), len(used))
                if near == len(used):
                    used.append(pos)
                poles.append(near)
            stagger = profile["stagger"] * (1 if len(row) % 2 else -1)
            if i == 0 or i in fixed:
                stagger = 0
            row.append([i, stagger, *poles])
        spans.append(row)
    return spans, np.round(used, 3).tolist()


def main():
    route, city = load("ring.json"), load("wien/stadt.json")
    branches = load("bahn/abzweige.json")
    profile = load("bahn/profil.json")
    line = np.array(route["route"])
    f = line[1] - line[0]
    lead = line[0] + np.arange(-140, 0)[:, None] * f / np.linalg.norm(f)
    paths = [np.vstack((lead, line)), *branches]
    safe = sites(route, city, branches, profile["between"])
    junctions = [int(np.linalg.norm(paths[0] - b[0], axis=1).argmin()) for b in branches]
    spans, poles = support_layout(paths, safe, profile, junctions)
    data = {"poles": poles, "spans": spans, "junctions": junctions}
    print(len(poles), "Masten,", sum(map(len, spans)) - len(branches), "Querabspannungen")
    (ASSETS / "bahn/aufhaengung.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
