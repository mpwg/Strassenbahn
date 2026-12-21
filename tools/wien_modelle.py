# SPDX-License-Identifier: AGPL-3.0-or-later
"""Wiener LOD2-DXF. Die Layernummer identifiziert das Gebäude, die Farbe die Fläche."""

import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

import numpy as np
import shapely as sh
from wien_schmuck import DETAILS, park, ship

VERTEX = np.dtype(
    [("position", "<3f4"), ("normal", "<3f4"), ("color", "<u4"), ("uv", "<2f4")]
)
HEADER = re.compile(rb"\n  8\n([^\n]+)\n 62\n *(\d+)\n")
POINT = re.compile(rb"\n 10\n([^\n]+)\n 20\n([^\n]+)\n 30\n([^\n]+)\n 70\n *192\n")
PANEL = re.compile(
    rb"\n 71\n *(-?\d+)\n 72\n *(-?\d+)\n 73\n *(-?\d+)(?:\n 74\n *(-?\d+))?"
)


def polyfaces(path, origin, selected):
    with ZipFile(path) as archive:
        dxf = archive.read(archive.namelist()[0]).replace(b"\r", b"")
    for mesh in dxf.split(b"\nPOLYLINE\n")[1:]:
        header = HEADER.search(mesh[:180])
        if not header:
            continue
        key = header[1].decode("cp1252")
        if key not in selected:
            continue
        points = np.array(POINT.findall(mesh), dtype=float)
        if not len(points):
            continue
        points[:, :2] = (points[:, :2] - origin) * [1, -1]
        # DXF Polyface zählt ab eins. Negative Indizes bezeichnen unsichtbare Kanten.
        tris = []
        for record in PANEL.findall(mesh):
            corners = [abs(int(x)) - 1 for x in record if x and int(x)]
            if len(corners) >= 3:
                tris.append(corners[:3])
            if len(corners) == 4:
                tris.append([corners[0], corners[2], corners[3]])
        if tris:
            yield key, header[2] == b"24", points[:, [0, 2, 1]][tris]


def export(data, building, roof):
    # Die COLOR 253 umfasst auch den Boden. Nur senkrechte Wände behalten.
    a, b, c = data.transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    lengths = np.linalg.norm(normals, axis=1)
    keep = lengths > 0.0001
    if not roof:
        keep &= np.abs(normals[:, 1]) < 0.01 * lengths
    xyz = data[keep].copy()
    if not len(xyz):
        return None
    xyz[:, :, 1] -= building["ground"]
    # Auf der ebenen Spielkarte den unteren Rand durch den Boden führen.
    xyz[:, :, 1][xyz[:, :, 1] < 2] = -0.15
    a, b, c = xyz.transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    lengths = np.linalg.norm(normals, axis=1)
    keep = lengths > 0.0001
    xyz = xyz[keep]
    normals = normals[keep] / lengths[keep, None]
    result = np.zeros(xyz.shape[:2], dtype=VERTEX)
    result["position"] = xyz
    result["normal"] = normals[:, None, :]
    if roof:
        result["color"] = int(building["roof"], 16)
    else:
        color = int(building["wall"], 16)
        result["color"] = color
        # Eine gemeinsame Fensterachse je Wand, auch bei Dreiecksfächern.
        along = np.column_stack([normals[:, 2], -normals[:, 0]])
        center = xyz[:, :, [0, 2]].reshape(-1, 2).mean(axis=0)
        uv = result["uv"]
        uv[:, :, 0] = (
            np.einsum("ijk,ik->ij", xyz[:, :, [0, 2]] - center, along) / building["bay"]
        )
        uv[:, :, 1] = xyz[:, :, 1] / building["floor"]
        material = 13 if building["id"] == "001008" else 5
        windows = (np.ptp(xyz[:, :, 1], axis=1) > 2.8) & (
            np.ptp(uv[:, :, 0], axis=1) > 0.4
        )
        if building["id"] not in {"100107", "001106", "094287", "000983", "103428"}:
            result["color"][windows] = (material << 24) | color
    return result


def roof_survey(base, eaves, candidates):
    """Einen zusammenhängenden Dachteil zum zugehörigen Baukörper finden."""
    from collections import Counter

    if not candidates or not base.is_valid:
        return None
    xyz = np.concatenate(candidates)
    centers = xyz.mean(axis=1)
    tris = xyz[sh.contains_xy(base, centers[:, 0], centers[:, 2])].copy()
    if not len(tris):
        return None
    tris[:, :, 1] -= eaves
    if tris[:, :, 1].min() < -0.75 or not 0.42 < tris[:, :, 1].max() < 14:
        return None
    tris[:, :, 1] = np.maximum(tris[:, :, 1], 0.0)
    tris = tris.round(2)
    polygons = sh.polygons(tris[:, :, [0, 2]])
    valid = sh.area(polygons) > 0.001
    cover = sh.union_all(polygons[valid])
    if (
        not cover.is_valid
        or cover.symmetric_difference(base).area > base.length * 0.048
    ):
        return None
    points = {}
    edges = Counter()
    panels = []
    for tri in tris[valid]:
        corners = [points.setdefault(tuple(v), len(points)) for v in tri]
        panels.append(corners)
        for i, j in zip(corners, corners[1:] + corners[:1]):
            edges[tuple(sorted((i, j)))] += 1
    vertices = list(points)
    sides = []
    for (i, j), n in edges.items():
        if n == 2:
            continue
        a, b = vertices[i], vertices[j]
        if (
            n != 1
            or base.boundary.distance(sh.Point((a[0] + b[0]) / 2, (a[2] + b[2]) / 2))
            > 0.22
        ):
            return None
        if a[1] or b[1]:
            sides.append([i, j])
    return {"vertices": vertices, "panels": panels, "sides": sides}


def import_models(assets, tiles, origin, fetch, codes, buildings, eaves, line):
    monuments = json.loads((assets / "wien/denkmaeler.json").read_bytes())
    wanted = {b["id"]: b for b in monuments}

    def download(tile):
        file = f"{tile}_lod2_dxf.zip"
        return fetch(
            file,
            "https://www.wien.gv.at/ma41datenviewer/downloads/geodaten/lod2_dxf/"
            + file,
        )

    parts = defaultdict(list)
    roofs = defaultdict(list)
    near = {
        i: sh.Polygon(h["base"])
        for i, h in enumerate(buildings)
        if codes[i] not in wanted and sh.Polygon(h["base"]).distance(line) < 115
    }
    selected = set(wanted) | {codes[i] for i in near}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for path in pool.map(download, tiles):
            for key, roof, tris in polyfaces(path, origin, selected):
                if key not in wanted:
                    if roof:
                        roofs[key].append(tris)
                    continue
                block = export(tris, wanted[key], roof)
                if block is not None:
                    parts[key].append(block)
    for i, base in near.items():
        survey = roof_survey(base, eaves[i], roofs.get(codes[i]))
        if survey:
            buildings[i]["survey"] = survey
            buildings[i]["roof"] = max(v[1] for v in survey["vertices"])
    print("Zugeordnete Dachnetze", sum("survey" in b for b in buildings))
    for code, monument in wanted.items():
        if not parts[code]:
            raise ValueError(f"Wiener Stadtmodell für {code} fehlt")
        if code in DETAILS:
            parts[code].append(DETAILS[code]().mesh(VERTEX))
        vertices = np.concatenate(parts[code])
        vertices.tofile(assets / monument["file"])
        print(
            monument["name"],
            len(vertices),
            "Dreiecke",
            round(vertices["position"][:, :, 1].max(), 1),
            "m",
        )
    np.concatenate([park().mesh(VERTEX), ship().mesh(VERTEX)]).tofile(
        assets / "wien/platz-und-kai.mesh"
    )
    # Gleiche Blattausschnitte wie bei der Nahkrone, bei geringerem Geometrieaufwand.
    for k in range(1, 5):
        original = np.fromfile(assets / f"wien/krone-{k}.mesh", dtype=VERTEX)
        leaves = original[(original["color"] >> 24) == 8].reshape((-1, 6))[::2].copy()
        p = leaves["position"]
        p += (p - p.mean(axis=1, keepdims=True)) * 0.24
        leaves.tofile(assets / f"wien/krone-{k}-kompakt.mesh")
    return [i for i, code in enumerate(codes) if code in wanted]
