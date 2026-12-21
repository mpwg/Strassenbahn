# SPDX-License-Identifier: AGPL-3.0-or-later
"""Erzeugt die eigenständigen Bim-Modelle. Benötigt nur Python und die Paketschrift."""

import itertools
from dataclasses import dataclass
from math import cos, pi, sin

from bim_cab import cab
from bim_mesh import (
    AMBER,
    BIM,
    BLACK,
    BRIGHT,
    CHROME,
    GRAPHITE,
    GREY,
    IVORY,
    JOINT,
    LIGHT,
    PANE,
    RED,
    REV_X,
    REV_Z,
    RUBBER,
    STEEL,
    TAIL,
    TINT,
    WHITE,
    WINDOW,
    Mesh,
    X,
    Y,
    Z,
    add,
    cross,
    mirrors,
    mul,
    save_json,
)
from bim_windows import driver_window, inset


@dataclass
class Type:
    code: str
    number: str
    length: float
    sections: list
    bogies: list
    doors: list
    eye: tuple

    @property
    def old(self):
        return self.code == "e2"

    @property
    def ulf(self):
        return self.code.startswith("ulf")

    @property
    def width(self):
        return 1.15 if self.old else 1.20

    @property
    def roof(self):
        return 3.17 if self.old else 3.11 if self.ulf else 3.29

    @property
    def belt(self):
        return 1.59 if self.old else 1.05 if self.ulf else 1.18

    @property
    def door_half(self):
        return 0.615 if self.old else 0.65

    @property
    def sill(self):
        return 0.385 if self.old else 0.252 if self.ulf else 0.27

    @property
    def red(self):
        return RED if self.old else BRIGHT

    @property
    def top(self):
        return IVORY if self.old else GREY if self.ulf else WHITE


def fleet():
    yield Type(
        "e2",
        "4077",
        32.1,
        [(0, 9.10, 3.14, 9.55), (10.0, 18.59, 9.55, 15.92), (19.61, 32.1, 22.52, 29.36)],
        [3.14, 9.55, 15.92, 22.52, 29.36],
        [1.71, 7.24, 12.41, 17.12, 21.26, 25.86, 30.41],
        (-0.115, 2.26, 1.30),
    )
    for code, number, length, count in [("ulf-a", "32", 24.2, 4), ("ulf-b", "671", 35.3, 6)]:
        first = round((length - 5.63 * (count - 1)) / 2, 3)
        pivots = [round(first + 5.63 * i, 3) for i in range(count)]
        limits = [0] + pivots + [length]
        parts = [
            (round(a + 0.577, 3) if a else 0, round(b - 0.577, 3) if b < length else b, a, b)
            for a, b in itertools.pairwise(limits)
        ]
        doors = [2.28] + [round(a + 2.55, 3) for a in pivots[:-1]] + [round(length - 2.27, 3)]
        yield Type(
            code,
            number,
            length,
            parts,
            pivots,
            doors,
            (0.0, 1.89, 1.45) if count == 4 else (-0.045, 1.92, 1.46),
        )
    yield Type(
        "flexity",
        "325",
        34.0,
        [
            (0, 7.78, 3.9, 8.16),
            (8.54, 13.95, 8.16, 14.33),
            (14.71, 19.29, 14.33, 19.67),
            (20.05, 25.46, 19.67, 25.84),
            (26.22, 34.0, 25.84, 30.1),
        ],
        [3.9, 17.0, 30.1],
        [2.07, 9.75, 12.72, 21.28, 24.25, 31.93],
        (0.0, 1.97, 1.50),
    )


def bogie(t):
    m = Mesh()
    radius = 0.345 if t.old else 0.34 if t.ulf else 0.30
    y = 0.055 + radius
    for z in [0] if t.ulf else [-0.9, 0.9]:
        if not t.ulf:
            m.tube((-0.83, y, z), (0.83, y, z), 0.093, JOINT)
        for side in (-1, 1):
            # Die voneinander unabhängigen ULF-Räder haben keine durchgehende Achse.
            for x1, x2, r, color in [
                (0.663, 0.773, radius, STEEL),
                (0.642, 0.665, radius + 0.019, GRAPHITE),
                (0.775, 0.795, radius - 0.055, JOINT),
                (0.794, 0.845, 0.116, STEEL),
            ]:
                # Geschlossene Stirnflächen nur an der außen sichtbaren Scheibe und Nabe.
                m.tube((side * x1, y, z), (side * x2, y, z), r, color, 8, False)
                if x2 != 0.665:
                    m.disc((side * x2, y, z), Y, Z, r, color, 8)
            m.box((side * 0.905, y, z), (0.117, 0.2, 0.38), GRAPHITE)
    if not t.ulf:
        for sign in (-1, 1):
            m.box((sign * 0.87, y + 0.1, 0), (0.17, 0.18, 2.26), JOINT)
            m.box((sign * 0.72, 0.139, 0), (0.13, 0.089, 0.93), GRAPHITE)
    return m.save(t.code + "-fahrwerk")


def connection(t, coupler):
    m = Mesh()
    if coupler:
        m.box((0, 0.56, 0.5), (0.144, 0.14, 1.0), JOINT)
        m.box((0, 0.56, 0.5), (0.24, 0.24, 0.18), GRAPHITE)
        for x in (-0.16, 0.16):
            m.tube((x, 0.7, 0.011), (x, 0.48, 0.5), 0.023, RUBBER)
            m.tube((x, 0.48, 0.5), (x, 0.7, 0.989), 0.023, RUBBER)
        return m.save("e2-kupplung")
    bottom, top = (0.55, 3.0) if t.old else (0.20, t.roof - 0.065)
    # Der ULF hat ein breites silbernes Portal zwischen zwei schmalen Bälgen.
    n = 4 if t.ulf else 18
    spans = [(0.0, 0.14), (0.86, 1.0)] if t.ulf else [(0.0, 1.0)]
    for start, end in spans:
        prev = None
        for i in range(n + 1):
            z = start + (end - start) * i / n
            x = t.width - (0.082 if i % 2 == 0 else 0.024)
            h = top - (0.05 if i % 2 == 0 else 0)
            arc = [
                (-x, bottom, z),
                (-x, h - 0.12, z),
                (-x + 0.1, h, z),
                (x - 0.1, h, z),
                (x, h - 0.12, z),
                (x, bottom, z),
            ]
            if prev:
                m.strip(prev, arc, RUBBER if i % 2 else GRAPHITE)
            prev = arc
    if t.ulf:
        m.box((0, 1.69, 0.50), (2.38, 2.99, 0.72), GREY)
        for s in (-1, 1):
            for y in (0.63, 0.93, 2.38, 2.79):
                m.rect((1.195 * s, y, 0.5), Z, Y, 0.66, 0.012, 0x828589)
            for y in (0.51, 1.35, 2.22):
                m.rect((1.20 * s, y, 0.5), Z, Y, 0.065, 0.14, 0xEF8318)
    return m.save(t.code + "-gelenk")


def entrance(m, t, z):
    w, half, low = t.width, t.door_half, t.sill
    h = 2.76 if t.old else 2.43
    m.rect((w - 0.65, (h + low) / 2, z), Z, Y, half * 2, h - low, 0x282E32)
    for sign in (-1, 1):
        m.box((w - 0.325, (h + low) / 2, z + half * sign), (0.65, h - low, 0.055), JOINT)
        m.tube(
            (w - 0.37, low + 0.22, z + 0.51 * sign),
            (w - 0.37, h - 0.01, z + 0.51 * sign),
            0.025,
            CHROME if t.old else 0xF1AC25,
        )
        m.box((w + 0.012, (h + low) / 2, z + (half + 0.02) * sign), (0.07, h - low, 0.049), RUBBER)
    for i in range(3 if t.old else 1):
        depth = 0.215 if t.old else 0.65
        y = low + i * 0.207
        m.box((w - (i + 0.5) * depth, y - 0.044, z), (depth, 0.088, 2 * half), GRAPHITE)
        m.box((w - i * depth, y - 0.013, z), (0.042, 0.025, 2 * half), 0xFFD05E)
    m.box((w - 0.24, h - 0.033, z), (0.04, 0.026, 0.69), LIGHT)


def door(t):
    leaves = []
    for side in (-1, 1):
        m = Mesh()
        z = side * t.door_half / 2
        width = t.door_half - 0.014
        a, b = t.sill + 0.012, 2.74 if t.old else 2.415
        m.box((0.008, (a + b) / 2, z), (0.058, b - a, width), BLACK)

        def panel(x, left, right, w, color, radius=0.0, m=m, z=z):
            m.rect((x, (left + right) / 2, z), REV_Z, Y, w, right - left, color, radius)

        panel(0.042, a + 0.016, b - 0.013, width - 0.015, t.top if not t.ulf else RUBBER)
        panel(
            0.048,
            0.672 if t.ulf else a + 0.062,
            t.belt if t.old or t.ulf else t.belt - 0.093,
            width - 0.053,
            t.red,
        )
        if t.ulf:
            panel(0.052, a + 0.018, 0.665, width - 0.044, JOINT)
        if t.old:
            panel(0.053, 1.18, 2.624, 0.327, RUBBER, 0.08)
            panel(0.059, 1.213, 2.59, 0.292, PANE, 0.07)
            panel(0.054, a + 0.16, a + 0.194, 0.31, JOINT)
            m.box((0.052, 1.56, 0.032 * side), (0.017, b - a, 0.04), RUBBER)
        else:
            panel(0.053, t.belt, b - 0.047, width - 0.064, BLACK)
            panel(0.058, t.belt + 0.036, b - 0.096, width - 0.118, TINT)
            m.rect((0.063, 1.105, side * 0.09), Z, Y, 0.057, 0.32, 0xEE7A24)
        if side == 1:
            m.disc((0.069, 1.178, 0.11), REV_Z, Y, 0.061, BLACK)
            m.disc((0.074, 1.178, 0.11), REV_Z, Y, 0.043, 0x83C93C)
            m.disc((0.078, 1.178, 0.11), REV_Z, Y, 0.025, 0xDEE7D8)
        leaves.append(m.save(t.code + ("-fluegel-vorne" if side < 0 else "-fluegel-hinten")))
    return {
        "leaves": leaves,
        "lift": 0.06 if t.old else 0.097,
        "travel": t.door_half,
        "swing": -1.38 if t.old else 0,
    }


def pantograph(m, t, z):
    top = t.roof
    for x in (-0.34, 0.34):
        for dz in (-0.41, 0.47):
            m.tube((x, top, z + dz), (x, top + 0.22, z + dz), 0.075, 0x7C4837)
            for i in range(3):
                m.box((x, top + 0.04 + i * 0.059, z + dz), (0.19, 0.026, 0.18), 0x684338)
        m.box((x, top + 0.23, z), (0.09, 0.09, 1.24), STEEL)
    # Isolierter Grundrahmen, Unterarm mit Parallelführung, Gabel und Doppelwippe.
    base = (0, top + 0.304, z - 0.29)
    elbow = (0, 4.53, z + 0.65)
    m.tube((-0.44, base[1], base[2]), (0.44, base[1], base[2]), 0.087, GRAPHITE, 8, True)
    m.tube(base, elbow, 0.065, JOINT, 8)
    m.tube((0, top + 0.26, z + 0.038), (0, 4.47, z + 0.79), 0.023, STEEL)
    m.tube((-0.245, 4.53, z + 0.65), (0.245, 4.53, z + 0.65), 0.069, GRAPHITE, 8, True)
    for s in (-1, 1):
        m.tube((s * 0.19, 4.53, z + 0.65), (s * 0.265, 5.44, z - 0.50), 0.032, CHROME)
        m.tube((s * 0.19, 4.53, z + 0.68), (s * 0.265, 5.31, z - 0.56), 0.014, STEEL)
        m.box((s * 0.265, 5.488, z - 0.5), (0.076, 0.105, 0.29), GRAPHITE)
        m.tube((s * 0.19, 4.53, z + 0.65), (-s * 0.19, 4.95, z + 0.119), 0.013, STEEL)
        m.tube((s * 0.11, top + 0.28, z - 0.14), (s * 0.11, top + 0.28, z + 0.5), 0.053, JOINT)
    for dz in (-0.62, -0.38):
        m.box((0, 5.565, z + dz), (1.34, 0.035, 0.066), STEEL)
        m.box((0, 5.591, z + dz), (1.36, 0.018, 0.059), RUBBER)
        for s in (-1, 1):
            m.tube((s * 0.65, 5.56, z + dz), (s * 0.91, 5.46, z + dz), 0.017, STEEL)
            m.tube((s * 0.91, 5.46, z + dz), (s * 0.94, 5.35, z + dz), 0.017, STEEL)


def roof_edge(t):
    w, y = t.width, t.roof
    return [
        (w, y - (0.34 if t.old else 0.22)),
        (w - 0.016, y - (0.34 if t.old else 0.22) + 0.084),
        (w - 0.058, y - 0.058),
        (w - (0.26 if t.old else 0.095), y),
    ]


def roof(m, t, start, end, i, far):
    w, y = t.width, t.roof
    curve = roof_edge(t)
    edge = curve[-1][0]
    for s in (-1, 1):
        a, b = [[(s * x, h, z) for x, h in curve] for z in [start, end]]
        m.moulding(a, b, t.top)
        if far:
            continue
        m.rect(
            (s * (w + 0.006), curve[0][1] - 0.015, (start + end) / 2),
            Z,
            Y,
            end - start,
            0.024,
            STEEL if t.old else GRAPHITE,
        )
        m.box(
            ((edge - 0.064) * s, y + 0.034, (start + end) / 2),
            (0.045, 0.078, end - start - 0.076),
            STEEL if t.old else t.top,
        )
    center = (start + end) / 2
    m.rect((0, y, center), X, REV_Z, 2 * edge, end - start, 0x969899)
    if i == 0:
        mount = 3.59 if t.old else 1.82 if t.ulf else 4.45
        if far:
            m.box((0, y + 0.101, mount), (0.755, 0.19, 0.945), JOINT)
            m.tube((0, y + 0.16, mount - 0.29), (0, 4.53, mount + 0.65), 0.073, GRAPHITE, 4)
            for s in (-1, 1):
                m.tube((s * 0.19, 4.53, mount + 0.65), (s * 0.265, 5.55, mount - 0.5), 0.041, STEEL, 4)
            m.box((0, 5.565, mount - 0.50), (1.45, 0.07, 0.159), JOINT)
        else:
            pantograph(m, t, mount)
    if not far:
        # Längsführung und Querhalter der Hochspannungsleitung.
        x = 0.689 if t.old else 0.904
        m.tube((x, y + 0.089, start + 0.036), (x, y + 0.089, end - 0.036), 0.023, 0x793A2B)
        for j in range(int(end - start)):
            m.box((x, y + 0.066, start + j + 0.18), (0.096, 0.128, 0.059), STEEL)
    if i or not t.ulf:
        a = start + 0.22 if i else (4.72 if t.old else 1.12)
        b = min(end - 0.21, a + 3.45 if i or t.old else 3.26)
        size = b - a
        z = (a + b) / 2
        if far:
            m.box((0, y + 0.12, z), (1.5, 0.24, size), STEEL)
            if t.old and not i:
                m.box((0.659, 3.393, 0.546), (0.427, 0.438, 0.492), IVORY)
                m.rect((0.659, 3.393, 0.294), REV_X, Y, 0.355, 0.349, BLACK)
                m.text((0.659, 3.393, 0.288), REV_X, Y, 0.151, 0.251, "1", AMBER)
            return
        if b + 0.72 < end:
            # Abgesetzte Wartungsklappen und Randprofile auf den freien Dachflächen.
            n = max(1, round((end - b - 0.32) / 1.31))
            span = (end - b - 0.32) / n
            for j in range(n):
                q = b + 0.16 + span * (j + 0.5)
                m.box((0, y + 0.031, q), (1.126, 0.065, span - 0.056), 0x6B7377)
                m.rect((0, y + 0.071, q), X, Z, 1.046, span - 0.138, 0x9D9F9F)
                for x in (-0.43, 0.43):
                    m.rect((x, y + 0.079, q), X, Z, 0.032, 0.176, GRAPHITE)
        m.box((0, y + 0.039, z), (1.59, 0.08, size + 0.09), JOINT)
        m.box((0, y + 0.152, z), (1.48, 0.18, size), STEEL if t.ulf else 0xC4C4BB)
        for sign in (-1, 1):
            m.rect((0.745 * sign, y + 0.154, z), Z, Y, size * 0.89, 0.115, JOINT)
            for j in range(7):
                m.rect((0.752 * sign, y + 0.156, z + size * (j - 3) * 0.116), Z, Y, 0.026, 0.121, STEEL)
            m.tube(
                (sign * 0.79, y + 0.104, start + 0.08), (sign * 0.79, y + 0.104, end - 0.08), 0.023, GRAPHITE
            )
        if t.old:
            for j in range(7):
                m.rect((0, y + 0.25, z + size * (j - 3) * 0.105), X, REV_Z, 1.22, size * 0.056, GRAPHITE)
        else:
            for sign in (-1, 1):
                m.rect((0, y + 0.249, z + size * 0.324 * sign), X, Z, 1.281, size * 0.182, GRAPHITE)
                for j in range(8):
                    m.rect((0, y + 0.256, z + size * (0.247 + j * 0.022) * sign), X, Z, 1.226, 0.016, CHROME)
                center = (sign * 0.336, y + 0.249, z)
                m.disc(center, X, REV_Z, 0.301, JOINT, 18)
                m.disc(add(center, (0, 0.009, 0)), X, REV_Z, 0.064, STEEL, 10)
                for j in range(8):
                    ang = j * pi / 4
                    axis = (cos(ang), 0, sin(ang))
                    m.rect(
                        add(add(center, mul(axis, 0.169)), (0, 0.018, 0)),
                        axis,
                        cross(Y, axis),
                        0.244,
                        0.017,
                        GRAPHITE,
                    )
    if t.old and not i:
        m.box((0, 3.27, 1.52), (1.49, 0.212, 1.021), IVORY)
        for sign in (-1, 1):
            m.rect((sign * 0.749, 3.27, 1.52), Z, Y, 0.712, 0.163, JOINT)
        m.box((0.659, 3.393, 0.546), (0.427, 0.438, 0.492), IVORY)
        m.rect((0.659, 3.393, 0.294), REV_X, Y, 0.355, 0.349, BLACK, 0.05)
        m.text((0.659, 3.393, 0.288), REV_X, Y, 0.151, 0.251, "1", AMBER)
        m.rect((0.879, 3.393, 0.546), REV_Z, Y, 0.34, 0.341, BLACK, 0.047)
        m.text((0.885, 3.393, 0.546), REV_Z, Y, 0.145, 0.249, "1", AMBER)


def side(m, t, sign, a, b, number, cab=False, far=False):
    if b - a < 0.001:
        return
    x = sign * t.width
    axis = mul(Z, -sign)
    z = (a + b) / 2
    low = t.sill - 0.077
    high = t.roof - (0.34 if t.old else 0.22)
    window = 2.71 if t.old else 2.426
    divisions = [(low, JOINT if t.ulf else t.red)]
    if t.ulf:
        divisions += [(0.65, BRIGHT)]
    if not t.old:
        divisions += [(t.belt - 0.096, t.red if t.ulf else WHITE)]
    divisions += [
        (t.belt, IVORY if t.old else BLACK),
        (window + 0.038, IVORY if t.old else 0x202126),
        (high, t.top),
    ]
    if t.ulf:
        divisions.insert(-1, (high - 0.28, GREY))
    for (y, color), (end, _) in itertools.pairwise(divisions):
        if y == t.belt and b - a >= 0.29:
            m.rect((x, window + 0.019, z), axis, Y, b - a, 0.038, color)
        elif end > y:
            m.rect((x, (y + end) / 2, z), axis, Y, b - a, end - y, color)
    if b - a < 0.29:
        return
    count = max(1, round((b - a) / (1.46 if t.old else 1.66)))
    span = (b - a) / count
    for i in range(count):
        c = a + (i + 0.5) * span
        h = window - t.belt
        cy = t.belt + h * 0.5
        if far:
            m.rect((x, cy, c), axis, Y, span, h, t.top if t.old else BLACK)
            m.rect((x + 0.007 * sign, cy, c), axis, Y, span - 0.094, h - 0.074, TINT)
            if t.old:
                m.rect((x + 0.013 * sign, window - 0.225, c), axis, Y, span - 0.084, 0.027, STEEL)
            continue
        inset(m, t, sign, c, h, cy, span, i, cab)
        if not t.ulf:
            m.rect(
                (x + sign * 0.006, (low + t.belt - 0.11) / 2, c - span * 0.47),
                axis,
                Y,
                0.009,
                t.belt - low - 0.159,
                0x95222B,
            )
        if span > 0.63:
            y = 0.561 if t.ulf else 0.805
            if not t.ulf and not cab and any(abs(c - d) < 1.53 for d in t.bogies):
                m.rect((x + sign * 0.006, y - 0.212, c), axis, Y, span * 0.72, 0.441, 0x841E25, 0.102)
                m.rect((x + sign * 0.009, y - 0.212, c), axis, Y, span * 0.72 - 0.018, 0.422, t.red, 0.096)
                for dx in (-0.18, 0.18):
                    m.rect((x + sign * 0.014, y - 0.034, c + dx), axis, Y, 0.051, 0.018, STEEL)
            if (not t.old) and i == 0:
                m.rect((x + sign * 0.022, y - 0.139, c - 0.19), axis, Y, 0.091, 0.045, 0xF5A32A)
    if cab:
        cy = 1.37 if t.old else 2.676
        m.text((x + sign * 0.026, cy, z), axis, Y, 0.314, 0.108, number, 0x27373E if t.ulf else 0xF5F6F1)
    if t.old and b - a > 2.5:
        for i in range(5):
            m.rect((x + sign * 0.019, 0.972 + i * 0.029, z), axis, Y, 0.919, 0.017, 0x731414)


def wipers(m, t):
    # Die Wischerblätter bleiben unten am Scheibenrand geparkt.
    if t.old:
        m.tube((0.041, 1.654, 0.092), (-0.624, 1.836, 0.095), 0.016, BLACK)
        m.tube((-0.149, 1.672, 0.085), (-0.787, 1.986, 0.085), 0.013, JOINT)
        m.tube((0, 1.674, 0.048), (0, 2.683, 0.087), 0.013, STEEL)
    else:
        for x in [-0.028, 0.028]:
            m.tube((x, t.belt + 0.123, 0.035), (x - 0.664, t.belt + 0.519, 0.097), 0.015, BLACK)
        m.tube((-0.371, t.belt + 0.233, 0.043), (-0.778, t.belt + 0.921, 0.157), 0.019, RUBBER)


def nose(m, t, origin, facing, lead, number, end_lights, signs, far):
    old, ulf = t.old, t.ulf
    half = 0.818 if old else 0.874 if ulf else 0.779
    direction = mul(REV_X, facing)
    low = t.sill - 0.077
    # Querprofile vom schwarzen Stoßfänger bis zur gewölbten Dachkante.
    profile = (
        [
            (low, 0.157, RED),
            (0.448, 0.065, RUBBER),
            (0.681, 0.065, RED),
            (t.belt, 0.112, IVORY),
            (2.79, 0.16, IVORY),
            (3.052, 0.194, IVORY),
            (3.17, 0.351, IVORY),
        ]
        if old
        else [
            (low, 0.128, JOINT),
            (0.328, 0.035, JOINT),
            (0.662, 0.047, BRIGHT),
            (t.belt, 0.094, GREY),
            (1.301, 0.126, GREY),
            (2.911, 0.368, GREY),
            (t.roof, 0.493, GREY),
        ]
        if ulf
        else [
            (low, 0.134, BRIGHT),
            (0.551, 0.039, BRIGHT),
            (0.685, 0.041, BRIGHT),
            (t.belt, 0.107, WHITE),
            (2.751, 0.346, WHITE),
            (3.172, 0.426, WHITE),
            (t.roof, 0.553, WHITE),
        ]
    )

    def p(x, y, d):
        return (x, y, origin + facing * d)

    # Stirn- und Dachhaut treffen an identischen Stützpunkten aufeinander.
    curve = roof_edge(t)
    keep = [row for row in profile if row[0] < curve[0][1]]

    def depth_at(y):
        for (h, d, _), (next_h, next_d, _) in itertools.pairwise(profile):
            if h <= y <= next_h:
                return d + (next_d - d) * (y - h) / (next_h - h)
        raise ValueError(y)

    layers = keep + [(h, depth_at(h), t.top) for _, h in curve]

    def ring(y, depth):
        edge = next((x for x, h in curve if y == h), t.width)
        points = [
            (half, depth),
            (half + (edge - half) * 0.57, depth + 0.048),
            (edge - 0.042, depth + 0.173),
            (edge, 0.805),
        ]
        return [p(-x, y, z) for x, z in points[::-1]] + [p(x, y, z) for x, z in points]

    for (h, depth, color), (next_h, next_depth, _) in itertools.pairwise(layers):
        m.moulding(ring(h, depth), ring(next_h, next_depth), color)
    m.fan(ring(*profile[-1][:2]), t.top)
    m.fan(ring(*profile[0][:2]), JOINT)
    # Windschutzscheibe und eingelassenes Zielband.
    lower = 1.675 if old else 1.314 if ulf else 1.153
    upper = 2.698 if old else 2.991 if ulf else 3.162
    slope = 0.038 if old else 0.149 if ulf else 0.151
    up = (0, 1, facing * slope)
    base = 0.095 if old else 0.115 if ulf else 0.096

    def face(x, y, delta=0.0):
        return p(x, y, base + slope * (y - lower) - delta)

    def wind(y, w, h, color, radius, depth):
        m.rect(face(0, y, depth), direction, up, w, h, color, radius)

    mid = (lower + upper) / 2
    wind(mid, 2 * half + 0.024, upper - lower, BLACK, 0.161 if old else 0.072, 0.011)
    if far:
        wind(mid, 2 * half - 0.057, upper - lower - 0.086, PANE, 0.111 if old else 0.041, 0.016)
    else:
        driver_window(m, t, face, direction, up, lower, upper, half, lead)
    # Eckfenster folgen dem gebogenen Bug und lassen die A-Säule stehen.
    for sign in (-1, 1):

        def corner(y, margin, offset, sign=sign):
            depth = depth_at(y)
            x = t.width
            shoulder = half + (x - half) * 0.57
            return [
                p(sign * (shoulder + offset + margin), y, depth + 0.048 + margin - offset),
                p(sign * (x - 0.042 + offset), y, depth + 0.173),
                p(sign * (x + offset), y, 0.804 - margin),
            ]

        bottom = lower + 0.023
        top = 2.675 if old else 2.46
        m.strip(corner(bottom, 0, 0.009), corner(top, 0, 0.009), RUBBER)
        m.strip(corner(bottom + 0.042, 0.028, 0.016), corner(top - 0.042, 0.028, 0.016), WINDOW | 0x283D47)
        if not far:
            m.strip(
                corner(top - 0.22, 0.028, 0.021), corner(top - 0.196, 0.028, 0.021), STEEL if old else BLACK
            )
    if lead:
        cy = 2.944 if old else upper - 0.226
        pos = p(0, cy, 0.146) if old else face(0, cy, 0.037)
        m.rect(pos, direction, up, 1.293 if old else 2 * half - 0.099, 0.257 if old else 0.33, BLACK, 0.095)
        for destination, label in zip(signs, DESTINATIONS):
            if old:
                destination.text(p(0, cy, 0.136), direction, up, 1.175, 0.127, label, AMBER)
            else:
                destination.text(face(0.566, cy, 0.047), direction, up, 0.135, 0.215, "1", AMBER)
                destination.text(face(-0.115, cy, 0.047), direction, up, 1.091, 0.128, label, AMBER)
        if not far:
            mirrors(m, t)
            wipers(m, t)
    else:
        wind(upper - 0.218, 0.277, 0.30, BLACK, 0.04, 0.023)
        m.text(face(0, upper - 0.218, 0.032), direction, up, 0.122, 0.202, "1", AMBER)
    if old:
        if lead:
            for r, depth, color in [
                (0.159, 0.06, BLACK),
                (0.139, 0.043, CHROME),
                (0.12, 0.029, JOINT),
                (0.105, 0.017, LIGHT),
            ]:
                m.disc(p(0, 0.956, depth), direction, Y, r, color, 18)
        for s in (-1, 1):
            m.rect(
                p(0.704 * s, 0.827, 0.056), direction, Y, 0.072, 0.149, TAIL if end_lights else 0x9E371C, 0.03
            )
        m.box(p(0, 0.387, 0.088), (0.261, 0.13, 0.144), RUBBER)
        m.box(p(0, 0.212, 0.333), (1.682, 0.041, 0.092), GRAPHITE)
    else:
        for s in (-1, 1):
            if ulf:
                m.rect(p(s * 0.651, 1.121, 0.064), direction, Y, 0.428, 0.236, BLACK, 0.027)
                for x, color in [(0.744, LIGHT if lead else TAIL), (0.553, 0xD36B13)]:
                    m.disc(p(s * x, 1.12, 0.055), direction, Y, 0.083, CHROME)
                    m.disc(p(s * x, 1.12, 0.046), direction, Y, 0.063, color)
            else:

                def flank(x, y, d, s=s):
                    return p(s * x, y, max(0.004, 0.048 + (x - 0.78) * 0.234 + (y - 1.08) * 0.129 - d))

                m.quad(
                    flank(0.705, 0.722, 0),
                    flank(0.964, 0.758, 0),
                    flank(1.081, 1.267, 0),
                    flank(0.802, 1.216, 0),
                    BLACK,
                )
                across = (s, 0, facing * 0.234)
                for x, y in [(0.828, 0.894), (0.877, 1.078)]:
                    m.disc(flank(x, y, 0.012), across, up, 0.079, STEEL)
                    m.disc(flank(x, y, 0.021), across, up, 0.054, LIGHT if lead else TAIL)
                for j in range(8):
                    m.disc(
                        flank(0.94 + j * 0.014, 0.81 + j * 0.053, 0.012),
                        across,
                        up,
                        0.016,
                        LIGHT if lead else TAIL,
                        6,
                    )
        m.rect(p(0, 0.46, 0.017), direction, Y, 0.46, 0.157, BLACK, 0.042)
        for j in range(3):
            m.rect(p(0, 0.414 + j * 0.044, 0.008), direction, Y, 0.387, 0.013, GRAPHITE)
    cy = 1.308 if old else 0.845 if ulf else 0.817
    m.text(p(0, cy, 0.048), direction, Y, 0.334 if old else 0.242, 0.124, number, 0xFAFAEF)
    # Geometrisches Doppelband als stilisiertes Verkehrszeichen.
    for sign, color in [(1, 0xD72031), (-1, 0x263967)]:
        h = cy + 0.173
        u = h + sign * 0.079
        m.quad(p(-0.167, h, 0.065), p(0.113, h, 0.065), p(0.183, u, 0.065), p(-0.095, u, 0.065), 0xEEEEEB)
        m.quad(
            p(-0.133, h + sign * 0.009, 0.059),
            p(0.092, h + sign * 0.009, 0.059),
            p(0.149, u - sign * 0.012, 0.059),
            p(-0.084, u - sign * 0.012, 0.059),
            color,
        )


DESTINATIONS = ["PRATER HAUPTALLEE", "STEFAN-FADINGER-PLATZ"]


def shell(t, i, start, end, far):
    m = Mesh()
    signs = [Mesh(), Mesh()] if not far else []
    lead = i == 0
    last = i == len(t.sections) - 1
    front = lead or (t.old and i == 2)
    back = last or (t.old and i == 1)
    number = "1471" if t.old and last else t.number
    a = start + (0.805 if front else 0)
    b = end - (0.805 if back else 0)
    if front:
        nose(m, t, start, 1, lead, number, False, signs, far)
    if back:
        nose(m, t, end, -1, False, number, last, signs, far)
    roof(m, t, a, b, i, far)
    low = t.sill - 0.077
    high = t.roof - (0.34 if t.old else 0.22)
    for z, closed in [(a, not front), (b, not back)]:
        if closed:
            m.rect((0, (low + high) / 2, z), X, Y, 2 * t.width, high - low, RUBBER)
            m.rect((0, (high + t.roof) / 2, z), X, Y, 2 * t.width - 0.192, t.roof - high, JOINT)
    m.box((-0.25, low + 0.023, (a + b) / 2), (1.54, 0.122, b - a), JOINT)
    m.rect((0, low, (a + b) / 2), X, Z, 2 * t.width, b - a, RUBBER)
    doors = [d for d in t.doors if a < d < b]
    h = 2.76 if t.old else 2.43
    first = a
    for j, d in enumerate(doors):
        lo, hi = d - t.door_half, d + t.door_half
        assert first < lo and hi < b, (t.code, i, first, d, hi, b)
        side(m, t, 1, first, lo, number, lead and j == 0, far)
        if far:
            m.rect((t.width, (h + low) / 2, d), REV_Z, Y, hi - lo, h - low, RUBBER)
            for s in (-1, 1):
                y = 0.65 if t.ulf else low
                m.rect(
                    (t.width + 0.008, (y + t.belt) / 2, d + s * t.door_half / 2),
                    REV_Z,
                    Y,
                    t.door_half - 0.05,
                    t.belt - y,
                    t.red,
                )
                m.rect(
                    (t.width + 0.008, (h + t.belt) / 2, d + s * t.door_half / 2),
                    REV_Z,
                    Y,
                    t.door_half - 0.05,
                    h - t.belt - 0.08,
                    TINT,
                )
        else:
            entrance(m, t, d)
        m.rect((t.width, (h + high) / 2, d), REV_Z, Y, hi - lo, high - h, IVORY if t.old else BLACK)
        if t.ulf:
            m.rect((t.width + 0.008, high - 0.14, d), REV_Z, Y, hi - lo, 0.28, GREY)
        if (i == 1 and j == 0 and not t.old) or (not i and j == 1):
            cy = 2.90 if t.old else 2.558
            m.rect((t.width + 0.018, cy, d), REV_Z, Y, 1.21, 0.193, BLACK, 0.028)
            for destination, label in zip(signs, DESTINATIONS):
                destination.text((t.width + 0.028, cy, d), REV_Z, Y, 1.14, 0.11, "1  " + label, AMBER)
        first = hi
    side(m, t, 1, first, b, number, far=far)
    if lead:
        side(m, t, -1, a, 1.928, number, True, far)
        side(m, t, -1, 1.928, b, number, far=far)
    else:
        side(m, t, -1, a, b, number, far=far)
    if far:
        return m.save(f"{t.code}-fern-{i + 1}")
    part = {"start": start, "end": end, "shell": m.save(f"{t.code}-kasten-{i + 1}")}
    if signs[0].data:
        part["destination"] = [sign.save(f"{t.code}-ziel-{i + 1}-{j}") for j, sign in enumerate(signs)]
    return part


def generate(t):
    parts = []
    for i, (a, b, u, v) in enumerate(t.sections):
        part = shell(t, i, a, b, False)
        part["guides"] = (u, v)
        part["distant"] = shell(t, i, a, b, True)
        parts.append(part)
    coupling = connection(t, False)
    connections = [coupling] * (len(parts) - 1)
    if t.old:
        connections[1] = connection(t, True)
    data = dict(
        length=t.length,
        half_width=t.width,
        eye=t.eye,
        sections=parts,
        bogie=bogie(t),
        bogies=t.bogies,
        axle_spacing=0 if t.ulf else 1.8,
        connections=connections,
        doors=t.doors,
        door=door(t),
        **cab(t),
    )
    return save_json(t.code, data)


if __name__ == "__main__":
    BIM.mkdir(exist_ok=True)
    save_json("flotte", {"format": 1, "types": [generate(t) for t in fleet()]})
