# SPDX-License-Identifier: AGPL-3.0-or-later
"""Geometrie und Paketschrift für die Bim-Modelle."""

import json
import math
import struct
from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
BIM = ASSETS / "bim"
FONT = json.loads((ASSETS / "haus/schrift.json").read_text())
FONT["/"] = [64, 48, 8, 6, 1]
FONT["Ü"] = [61, 64, 64, 64, 61]
VERTEX = struct.Struct("<6fI2f")
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
REV_X, REV_Z = (-1, 0, 0), (0, 0, -1)

PAINT, METAL, GLASS, LIT = 9 << 24, 10 << 24, 4 << 24, 1 << 24
BLACK, RUBBER, JOINT, GRAPHITE = 0x141820, 0x242931, 0x373D42, 0x50565C
STEEL, CHROME = 0x7C8488 | METAL, 0xBAC4C4 | METAL
WHITE, IVORY, GREY = 0xF5F5EF | PAINT, 0xEFECE1 | PAINT, 0xB8BDC1 | PAINT
RED, BRIGHT = 0xBD1E27 | PAINT, 0xE43027 | PAINT
LIGHT, TAIL, AMBER = LIT | 0xFFF7D3, LIT | 0xF12615, LIT | 0xFC921C
WINDOW = 22 << 24
PANE, TINT = WINDOW | 0x284350, WINDOW | 0x142C35


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, k):
    return tuple(v * k for v in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y * w - z * v, z * u - x * w, x * v - y * u)


def unit(a):
    return mul(a, 1 / math.hypot(*a))


def plane(p, u, v):
    return lambda x, y: add(add(p, mul(u, x)), mul(v, y))


def save_json(name, data):
    path = BIM / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return "bim/" + path.name


class Mesh:
    def __init__(self):
        self.data = bytearray()

    def save(self, name):
        path = BIM / f"{name}.mesh"
        path.write_bytes(self.data)
        return "bim/" + path.name

    def tri(self, a, b, c, color):
        normal = unit(cross(sub(b, a), sub(c, a)))
        # Der Lackshader verwendet lokale, metrische UVs für Spritzwasser.
        for x, y, z in (a, b, c):
            uv = (z if abs(normal[0]) > 0.7 else x, y if abs(normal[1]) < 0.7 else z)
            self.data.extend(VERTEX.pack(x, y, z, *normal, color, *uv))

    def quad(self, a, b, c, d, color):
        self.tri(a, b, c, color)
        self.tri(c, d, a, color)

    def fan(self, points, color):
        for a, b in pairwise(points[1:]):
            self.tri(points[0], a, b, color)

    def strip(self, a, b, color):
        for p, q, r, s in zip(a, a[1:], b, b[1:]):
            self.quad(p, q, s, r, color)

    def moulding(self, a, b, color):
        """Weiche Normalen quer über Rundungen, scharfe Enden an den Profilstößen."""
        normals = []
        for i in range(len(a)):
            u = sub(a[min(len(a) - 1, i + 1)], a[max(0, i - 1)])
            v = sub(b[min(len(b) - 1, i + 1)], b[max(0, i - 1)])
            normals.append(unit(cross(add(u, v), sub(b[i], a[i]))))
        for i in range(len(a) - 1):
            for line, k in [(a, i), (a, i + 1), (b, i + 1), (b, i + 1), (b, i), (a, i)]:
                x, y, z = line[k]
                n = normals[k]
                self.data.extend(VERTEX.pack(x, y, z, *n, color, z if abs(n[0]) > 0.7 else x, y))

    def box(self, p, size, color, axes=(X, Y, Z)):
        a, b, c = [mul(axis, extent / 2) for axis, extent in zip(axes, size)]
        for d in (-1, 1):
            for u, v, w in [(a, b, c), (b, c, a), (c, a, b)]:
                self.rect(add(p, mul(w, d)), u, mul(v, d), 2, 2, color)

    def rect(self, p, u, v, w, h, color, radius=0.0):
        xy = plane(p, u, v)
        a, b = w / 2, h / 2
        if radius == 0:
            self.quad(xy(-a, -b), xy(a, -b), xy(a, b), xy(-a, b), color)
        else:
            points = []
            for j, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
                for i in range(3):
                    t = j * pi / 2 + i * pi / 4
                    points.append(
                        xy(sx * (a - radius) + radius * cos(t), sy * (b - radius) + radius * sin(t))
                    )
            self.fan(points, color)

    def disc(self, p, u, v, radius, color, n=12):
        xy = plane(p, u, v)
        self.fan([xy(radius * cos(i * 2 * pi / n), radius * sin(i * 2 * pi / n)) for i in range(n)], color)

    def tube(self, a, b, radius, color, n=6, caps=False):
        axis = unit(sub(b, a))
        u = unit(cross(X if abs(axis[0]) < 0.8 else Z, axis))
        v = cross(axis, u)
        circle = [
            add(mul(u, radius * cos(i * 2 * pi / n)), mul(v, radius * sin(i * 2 * pi / n))) for i in range(n)
        ]
        ca, cb = [[add(p, c) for c in circle] for p in (a, b)]
        self.strip(ca + ca[:1], cb + cb[:1], color)
        if caps:
            self.fan(ca[::-1], color)
            self.fan(cb, color)

    def text(self, p, u, v, w, h, label, color):
        # Zusammenhängende Pixel als ein Rechteck.
        du, dv = w / (len(label) * 6 - 1), h / 7
        xy = plane(p, u, v)
        for k, char in enumerate(label):
            for i, mask in enumerate(FONT.get(char, [])):
                j = 0
                while j < 7:
                    if not (mask >> j) & 1:
                        j += 1
                        continue
                    first = j
                    while (mask >> j) & 1:
                        j += 1
                    x, y = (k * 6 + i) * du - w / 2, h / 2 - first * dv
                    low = h / 2 - j * dv
                    self.quad(xy(x, low), xy(x + du, low), xy(x + du, y), xy(x, y), color)


def mirrors(m, t):
    for s in (1,) if t.old else (-1, 1):
        color = IVORY if t.old else JOINT
        for y in [2.562, 2.65]:
            m.tube((s * 1.013, y, 0.492), (s * 1.393, y + 0.062, 0.444), 0.015, color)
            m.tube((s * 1.393, y + 0.062, 0.444), (s * 1.576, y - 0.1, 0.53), 0.015, color)
        m.tube((s * 1.576, 2.552, 0.53), (s * 1.576, 2.305, 0.53), 0.021, JOINT)
        m.box((s * 1.576, 2.219, 0.54), (0.194, 0.341, 0.1), BLACK)
        m.rect((s * 1.576, 2.219, 0.597), X, Y, 0.163, 0.304, GLASS | 0x91ABB2, 0.034)
