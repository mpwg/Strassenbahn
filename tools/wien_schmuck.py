# SPDX-License-Identifier: AGPL-3.0-or-later
"""Zusätzliche Bauteile im lokalen Koordinatensystem der vermessenen Hauptfronten."""

import json
from math import cos, sin, tau
from pathlib import Path

import numpy as np

FONT = json.loads(
    (Path(__file__).resolve().parents[1] / "assets/haus/schrift.json").read_text()
)
LIMESTONE = 0xEBDECA
WHITE = 0xF5EFE1
BRONZE = 0x42625B
GOLD = 0xD6A94B
IRON = 0x382F2A
WATER = 0x0466908C
WINDOW = 0x3B4448


class Facade:
    """Lokales x nach rechts, z aus der Fassade heraus."""

    def __init__(self, center, right):
        self.center = center
        self.axis = right / np.linalg.norm(right)
        self.faces = []
        self.colors = []

    def mesh(self, dtype):
        p = np.array(self.faces)
        x, y, z = p.transpose(2, 0, 1)
        u, v = self.axis
        pt = np.stack(
            [self.center[0] + x * u - z * v, y, self.center[1] + x * v + z * u], axis=-1
        )
        a, b, c = pt.transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        lengths = np.linalg.norm(n, axis=1)
        keep = lengths > 1e-5
        result = np.zeros(pt.shape[:2], dtype=dtype)
        result["position"] = pt
        result["normal"][keep] = (n[keep] / lengths[keep, None])[:, None]
        result["color"] = np.array(self.colors)[:, None]
        return result[keep]

    def tri(self, a, b, c, color):
        self.faces.append((a, b, c))
        self.colors.append(color)

    def quad(self, a, b, c, d, color):
        self.tri(a, b, c, color)
        self.tri(c, d, a, color)

    def block(self, x, y, z, w, h, d, color):
        l, r = x - w / 2, x + w / 2
        a, b = z - d / 2, z + d / 2
        self.quad((l, y, b), (r, y, b), (r, y + h, b), (l, y + h, b), color)
        self.quad((r, y, a), (l, y, a), (l, y + h, a), (r, y + h, a), color)
        self.quad((l, y, b), (l, y, a), (l, y + h, a), (l, y + h, b), color)
        self.quad((r, y, a), (r, y, b), (r, y + h, b), (r, y + h, a), color)
        for k in [y, y + h]:
            self.quad((l, k, a), (r, k, a), (r, k, b), (l, k, b), color)

    def lathe(self, x, z, profile, color, n=8):
        for i in range(n):
            a, b = tau * i / n, tau * (i + 1) / n
            prev = None
            for y, r in profile:
                left = (x + cos(a) * r, y, z + sin(a) * r)
                right = (x + cos(b) * r, y, z + sin(b) * r)
                if prev:
                    self.quad(*prev, right, left, color)
                prev = (left, right)

    def arch(self, x, z, y, w, h, pointed=False):
        radius = w / 2
        crown = y + h - (w * 0.8 if pointed else radius)
        self.quad(
            (x - radius, y, z),
            (x + radius, y, z),
            (x + radius, crown, z),
            (x - radius, crown, z),
            WINDOW,
        )
        inner = outer = None
        for i in range(9):
            u, v = cos(i * tau / 16), sin(i * tau / 16)
            if pointed:
                v = 1.6 * (1 - abs(u)) ** 0.72
            a = (x + radius * u, crown + radius * v, z)
            b = (x + (radius + 0.2) * u, crown + (radius + 0.25) * v, z + 0.16)
            if inner:
                self.tri((x, crown, z), inner, a, WINDOW)
                self.quad(inner, outer, b, a, LIMESTONE)
            inner, outer = a, b
        for y1 in [y + (crown - y) * k / 3 for k in (1, 2)]:
            self.block(x, y1, z + 0.07, w, 0.075, 0.09, 0x645648)
        self.block(x, crown - 0.09, z + 0.09, w, 0.12, 0.12, IRON)
        self.block(x, y, z + 0.1, 0.13, h, 0.15, IRON)

    def arcade(self, x, z, y, width, height, count, pointed=False):
        step = width / count
        for i in range(count):
            self.arch(
                x + step * (i - (count - 1) / 2), z, y, step * 0.69, height, pointed
            )
        for i in range(count + 1):
            u = x + step * (i - count / 2)
            self.lathe(
                u,
                z + 0.35,
                [
                    (y, step * 0.105),
                    (y + 0.48, step * 0.105),
                    (y + 0.57, step * 0.068),
                    (y + height - 1.05, step * 0.054),
                    (y + height - 0.68, step * 0.11),
                    (y + height, step * 0.11),
                ],
                LIMESTONE,
                6,
            )
        self.block(x, y + height + 0.16, z - 0.19, width + 1, 0.38, 2.2, WHITE)

    def statue(self, x, y, z, h, color, sides=8):
        self.lathe(
            x,
            z,
            [
                (y + h * a, h * r)
                for a, r in [
                    (0, 0.13),
                    (0.36, 0.085),
                    (0.49, 0.057),
                    (0.72, 0.1),
                    (0.78, 0.069),
                    (0.83, 0.04),
                    (0.89, 0.064),
                    (0.96, 0.055),
                    (1, 0),
                ]
            ],
            color,
            sides,
        )

    def flag(self, x, y, z, width, height, europe=False):
        self.lathe(x, z, [(y, 0.05), (y + height + 0.18, 0.05)], 0x856652)
        for i, col in enumerate([0xAF2525, 0xFFF9E5, 0xAF2525]):
            top = y + height - i * width * 0.19
            for k in range(5):

                def edge(j, top=top):
                    return (x + width * j * 0.2, top - 0.12 * j, z + sin(j) * 0.25)

                a, b = edge(k), edge(k + 1)
                self.quad(
                    a,
                    b,
                    (b[0], b[1] - width * 0.19, b[2]),
                    (a[0], a[1] - width * 0.19, a[2]),
                    0x233D8E if europe else col,
                )
        if europe:
            for i in range(12):
                u = cos(tau * i / 12)
                v = sin(tau * i / 12)
                self.block(
                    x + width * (0.5 + 0.17 * u),
                    y + height - width * (0.38 + 0.17 * v),
                    z + 0.34,
                    0.084,
                    0.085,
                    0.02,
                    GOLD,
                )

    def pool(self, x, z, r):
        self.lathe(
            x, z, [(0, r), (0.6, r), (0.7, r - 0.2), (0.55, r - 0.5)], LIMESTONE, 20
        )
        self.lathe(x, z, [(0.52, r - 0.45), (0.52, 0)], WATER, 20)

    def stairs(self, x, z, w, h, n):
        for i in range(n):
            self.block(x, 0, z + i * 0.43, w, h * (1 - i / n), 0.43, LIMESTONE)


# Sandstein im Licht, unter dem Gesims und in den Laibungen.
STONE = 0xD6C8B2
RIM = 0xF1E8D6
JOINT = 0x95816B
SHADE = 0x69594C
DARK = 0x231F20
PATINA = 0x344A44


class Ringfront(Facade):
    """Gesimse, Fenster und Bildhauerschmuck für die Ringfassaden."""

    def section(self, x, z, angle, part):
        """Die jeweiligen Fassadenachsen folgen auch der Rundung am Burgtheater."""
        a, b = cos(angle), sin(angle)
        for tri in part.faces:
            self.faces.append(
                [(x + a * u + b * w, v, z - b * u + a * w) for u, v, w in tri]
            )
        self.colors.extend(part.colors)

    def panel(self, x, y, z, w, h, color):
        l, r = x - w / 2, x + w / 2
        self.quad((l, y, z), (r, y, z), (r, y + h, z), (l, y + h, z), color)

    def lettering(self, x, y, z, w, h, text, color):
        du, dv = w / (len(text) * 6 - 1), h / 7
        for i, letter in enumerate(text):
            for j, bits in enumerate(FONT.get(letter, [])):
                for k in range(7):
                    if bits & 1 << k:
                        self.panel(
                            x - w / 2 + (i * 6 + j + 0.5) * du,
                            y + (6 - k) * dv,
                            z,
                            du,
                            dv,
                            color,
                        )

    def roundel(self, x, y, z, r, stone, inner, n=12):
        def p(i, rad, d):
            return x + rad * cos(tau * i / n), y + rad * sin(tau * i / n), z + d

        for i in range(n):
            a, b = p(i, r * 0.76, 0.09), p(i + 1, r * 0.76, 0.09)
            self.tri((x, y, z + 0.03), a, b, inner)
            self.quad(a, p(i, r, 0), p(i + 1, r, 0), b, stone)

    def ledge(self, x, y, z, w, h, d=0.54):
        self.panel(x, y - h * 0.39, z + 0.05, w, h * 0.64, JOINT)
        self.block(x, y, z, w, h * 0.7, d, STONE)
        self.block(x, y + h * 0.7, z, w + 0.14, h * 0.3, d + 0.24, RIM)

    def column(self, x, y, z, h, r, stone=RIM):
        capital = y + h - r * 1.35
        self.lathe(
            x,
            z,
            [
                (y, r * 1.42),
                (y + r * 0.4, r * 1.42),
                (y + r * 0.7, r),
                (capital, r * 0.85),
                (capital + r * 0.14, r * 1.13),
                (capital + r * 0.3, r * 0.94),
                (y + h, r * 1.47),
            ],
            stone,
            7,
        )
        self.block(x, y + h - r * 0.18, z, r * 3.1, r * 0.34, r * 3.1, stone)

    def balcony(self, x, y, z, w, n):
        self.panel(x, y, z - 0.12, w, 0.76, SHADE)
        for i in range(n):
            u = x + w * ((i + 0.5) / n - 0.5)
            self.quad(
                (u - 0.17, y, z),
                (u + 0.17, y, z),
                (u + 0.08, y + 0.52, z),
                (u - 0.08, y + 0.52, z),
                STONE,
            )
            self.quad(
                (u - 0.08, y + 0.52, z),
                (u + 0.08, y + 0.52, z),
                (u + 0.17, y + 0.83, z),
                (u - 0.17, y + 0.83, z),
                RIM,
            )
        self.block(x, y + 0.78, z, w, 0.16, 0.45, RIM)

    def archway(self, x, y, z, w, h, recess=False):
        """Rundbogen mit zurückgesetztem Scheitel und abgesetzten Keilsteinen."""
        r = w * 0.5
        cy = y + h - r
        col = 0x1B191B if recess else 0x283037
        self.panel(x, y, z, w, cy - y, col)

        def p(i, rad, d):
            a = tau * i / 28
            return x + cos(a) * rad, cy + sin(a) * rad, z + d

        for i in range(14):
            a, b = p(i, r, 0), p(i + 1, r, 0)
            self.tri((x, cy, z), a, b, col)
            c, d = p(i, r, 0.42), p(i + 1, r, 0.42)
            self.quad(a, c, d, b, SHADE)
            self.quad(
                c,
                p(i, r + 0.19, 0.53),
                p(i + 1, r + 0.19, 0.53),
                d,
                STONE if i % 2 else RIM,
            )
            self.quad(
                p(i, r + 0.19, 0.53),
                p(i, r + 0.36, 0.18),
                p(i + 1, r + 0.36, 0.18),
                p(i + 1, r + 0.19, 0.53),
                JOINT,
            )
        for s in (-1, 1):
            u = x + s * r
            self.quad((u, y, z), (u, cy, z), (u, cy, z + 0.46), (u, y, z + 0.46), SHADE)
            self.panel(u + s * 0.09, y, z + 0.45, 0.18, cy - y, STONE)
        if recess:
            self.panel(x, y, z + 0.04, w * 0.71, cy - y - 0.32, 0x382F2C)
            for s in (-1, 1):
                self.panel(
                    x + s * w * 0.16,
                    y + 0.14,
                    z + 0.08,
                    w * 0.28,
                    cy - y - 0.83,
                    0x221D1C,
                )
                self.roundel(
                    x + s * 0.18, cy - 0.21, z + 0.1, 0.071, 0xCF9863, 0x01F8D28B, 6
                )
        else:
            self.panel(x, y, z + 0.04, w, 0.14, IRON)
            self.panel(x, y, z + 0.07, 0.11, h, 0x52362A)
            self.panel(x, cy - 0.08, z + 0.07, w, 0.16, 0x513A30)
            self.panel(x, cy - (cy - y) * 0.34, z + 0.07, w, 0.11, 0x594338)
            for s in (-1, 1):
                self.panel(x + s * r * 0.69, y, z + 0.05, 0.06, cy - y, 0x7B6250)

    def portal(self, x, y, z, w, h):
        self.panel(x, y, z, w + 0.34, h + 0.3, SHADE)
        self.panel(x, y + 0.08, z + 0.05, w, h, 0x483126)
        for i in (-1, 1):
            self.panel(
                x + i * w * 0.236, y + 0.19, z + 0.08, w * 0.418, h - 0.27, 0x04333B41
            )
            self.panel(
                x + i * w * 0.236, y + h * 0.65, z + 0.15, w * 0.45, 0.09, 0x996E49
            )
        self.block(x, y + h + 0.21, z, w + 0.64, 0.18, 0.62, RIM)

    def gable(self, x, y, z, w, h):
        for d, shade, scale in ((0, RIM, 1), (0.1, JOINT, 0.82), (0.18, STONE, 0.66)):
            r = w * scale / 2
            self.tri(
                (x - r, y, z + d), (x + r, y, z + d), (x, y + h * scale, z + d), shade
            )
        self.block(x, y - 0.16, z, w + 0.25, 0.22, 0.68, RIM)

    def arm(self, a, b, r, color):
        # Plakative Silhouetten der Figuren aus schrägen, verjüngten Gliedmaßen.
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = max(0.01, (dx * dx + dy * dy) ** 0.5)

        def pt(p, i, size):
            q = cos(tau * i / 5) * size / l
            return p[0] - dy * q, p[1] + dx * q, p[2] + sin(tau * i / 5) * size

        for i in range(5):
            self.quad(
                pt(a, i, r),
                pt(b, i, r * 0.67),
                pt(b, i + 1, r * 0.67),
                pt(a, i + 1, r),
                color,
            )

    def figure(self, x, y, z, h, color, pose=1):
        self.statue(x, y, z, h, color, 5 if h < 3 else 8)
        for s in (-1, 1):
            a = (x + s * h * 0.081, y + h * 0.71, z)
            b = (x + s * h * 0.166, y + h * (0.76 if pose == s else 0.55), z + h * 0.03)
            c = (
                b[0] + s * h * 0.04,
                b[1] + h * (0.23 if pose == s else -0.14),
                z + h * 0.12,
            )
            self.arm(a, b, h * 0.049, color)
            self.arm(b, c, h * 0.041, color)

    def horse(self, x, y, z, s, winged=False):
        def p(u, v, d=0):
            return (x + s * u, y + v, z + d)

        self.arm(p(-1.06, 1.42), p(0.83, 1.74), 0.61, PATINA)
        self.arm(p(0.72, 1.7), p(1, 2.59), 0.43, PATINA)
        self.arm(p(0.94, 2.62), p(1.69, 2.34), 0.28, PATINA)
        self.arm(p(-1.08, 1.62), p(-1.66, 0.47), 0.18, PATINA)
        for t in (-1, 1):
            for i in (-1, 1):
                knee = p(0.99 * i + 0.23 * t, 0.82 + 0.31 * i, t * 0.24)
                self.arm(p(0.87 * i, 1.46, t * 0.23), knee, 0.2, PATINA)
                self.arm(knee, p(i + 0.64 * t, 0.05, t * 0.26), 0.125, PATINA)
            if winged:
                for i in range(4):
                    self.tri(
                        p(0, 1.71, t * 0.36),
                        p(-2 + i * 0.33, 2.04 + i * 0.33, t * 0.85),
                        p(-1 + i * 0.36, 2.09 + i * 0.28, t * 0.74),
                        BRONZE,
                    )
        self.figure(x, y + 1.88, z, 1.96, PATINA, s)

    def lantern(self, x, z):
        self.lathe(
            x,
            z,
            [(0, 0.31), (0.48, 0.31), (0.74, 0.16), (3.33, 0.095), (3.56, 0.18)],
            0x293535,
        )
        self.block(x, 3.33, z, 1.36, 0.09, 0.13, 0x293535)
        for k in (-1, 0, 1):
            y = 3.38 if k else 3.8
            self.lathe(
                x + k * 0.58,
                z,
                [(y, 0), (y + 0.14, 0.22), (y + 0.33, 0.2), (y + 0.42, 0)],
                0xFFF9E4,
            )

    def panels(self, x, z, w, h):
        self.block(x, 0, z, w, h, 0.5, STONE)
        for i in range(1, int(h / 0.58)):
            self.panel(x, i * 0.58, z + 0.27, w, 0.032, JOINT)


def opera():
    f = Ringfront([-69.65, -105.28], [0.949, 0.316])
    f.block(0, 0, 59.94, 40.5, 18.75, 1.14, 0xC5B297)
    for k in range(-2, 3):
        x = k * 6.36
        f.archway(x, 0.14, 60.57, 4.78, 5.92, True)
        f.roundel(x, 6.99, 60.58, 0.49, RIM, SHADE)
        f.roundel(x, 6.99, 60.67, 0.24, STONE, JOINT)
        f.archway(x, 8.07, 60.57, 5.13, 8.17, True)
        f.balcony(x, 8.12, 61.35, 5.51, 12)
        f.block(x, 8.13, 61.51, 1.19, 1.16, 1.19, JOINT)
        f.figure(x, 9.29, 61.5, 3.21, PATINA, 1 if k % 2 else 0)
        f.panel(x, 16.84, 60.57, 5.71, 1.02, JOINT)
        for j in range(-4, 5):
            f.roundel(x + j * 0.6, 17.35, 60.6, 0.295, STONE, SHADE, 8)
    for k in range(6):
        x = (k - 2.5) * 6.36
        for y, h, w in [
            (0, 3.9, 1.59),
            (4, 2.5, 0.76),
            (6.43, 1.7, 0.58),
            (8.11, 5.68, 1.19),
            (13.8, 2.7, 0.48),
            (16.52, 1.48, 0.78),
        ]:
            f.block(x, y, 60.91, w, h, 0.97, STONE)
        for y in (0.22, 0.73, 3.61, 6.04, 8.88, 11.67, 13.43, 17.78):
            f.block(x, y, 60.96, 1.76, 0.18, 1.18, RIM)
        for y in (1, 9.36):
            f.panel(x, y, 61.42, 0.77, 2.08, 0xB9AA98)
    for y, h in ((0, 0.17), (6.29, 0.17), (7.63, 0.58), (16.44, 0.22), (18, 0.87)):
        f.ledge(0, y, 61, 41.01, h, 1.55)
    f.balcony(0, 18.84, 60.85, 34, 81)
    for k in range(-26, 27):
        f.block(k * 0.77, 17.83, 61.37, 0.27, 0.39, 0.78, STONE)
    f.panel(0, 19, 60.31, 13.52, 3.89, 0xC3B398)
    for k in range(-2, 3):
        f.archway(k * 2.35, 19.65, 60.39, 1.6, 2.76)
    f.ledge(0, 22.69, 60.41, 13.8, 0.46)
    for s in (-1, 1):
        x = s * 18.14
        f.panels(x, 60.61, 3.98, 18.06)
        for u in (-1, 1):
            f.column(x + u * 1.74, 0, 61.15, 7.63, 0.31)
            f.column(x + u * 1.74, 8.14, 61.15, 8.39, 0.27)
        f.panel(x, 1.08, 60.92, 2.71, 4.83, 0xBEAB90)
        f.panel(x, 1.33, 60.96, 2.36, 4.32, 0xD9CBB5)
        f.flag(x, 3.4, 61.47, 1.29, 2.45)
        f.roundel(x, 14.58, 60.93, 1.12, RIM, SHADE)
        f.roundel(x, 14.58, 61.05, 0.64, STONE, JOINT)
        f.panel(x, 9.32, 60.97, 1.17, 3.11, RIM)
        f.panel(x, 10.32, 60.99, 2.27, 1.07, RIM)
        f.figure(x, 9.67, 61.18, 2.35, JOINT, 0)
        f.block(x, 18.86, 60, 3.84, 1.29, 2.45, STONE)
        f.ledge(x, 20.06, 60, 4, 0.29, 2.44)
        f.horse(x, 20.31, 60, s, True)
        # Über Eck geführte Loggia und seitliche Trakte an den Brunnen.
        for side in (True, False):
            length = 45.4 if side else 10
            count = 9 if side else 2
            g = Ringfront((0, 0), [1, 0])
            g.block(0, 0, -0.55, length, 16.49, 1, 0xC9B89F)
            for k in range(count):
                u = (k + 0.5 - count / 2) * length / count
                g.archway(u, 0.18, 0, 3.37, 5.46, True)
                g.portal(u, 8.86, 0, 2.38, 4)
                g.roundel(u, 13.89, 0.01, 0.76, RIM, JOINT)
            for i in range(count + 1):
                g.column((i - count / 2) * length / count, 0, 0.06, 15.77, 0.25)
            for y in (6.11, 7.91, 14.97, 15.99):
                g.ledge(0, y, 0.09, length, 0.38)
            f.section(
                29.43 * s if side else 24.44 * s,
                30.06 if side else 52.76,
                s * tau / 4 if side else 0,
                g,
            )
        g = Ringfront((0, 0), [1, 0])
        g.archway(0, 0.18, 0, 4.34, 5.87, True)
        g.archway(0, 8.8, 0, 3.87, 6.96)
        for y in (6.2, 7.74, 16.41, 18.12):
            g.ledge(0, y, 0.05, 8.6, 0.42)
        f.section(s * 20.33, 56.35, s * tau / 4, g)
        f.lantern(s * 21.59, 61.92)
        f.lantern(s * 29.84, 53.35)
        f.pool(s * 38.3, 28.2, 3.9)
        f.lathe(s * 38.3, 28.2, [(0.5, 1.8), (1.2, 1.58), (2, 0.57)], LIMESTONE)
        f.figure(s * 38.3, 2, 28.2, 2.62, WHITE)
    return f


def museum(art):
    f = Facade([-614.68, -160.22] if art else [-766.02, -330.03], [-0.663, -0.748])
    d = 85.05 if art else 85.4
    f.arcade(0, d + 1.79, 1, 23, 9.2, 5)
    f.arcade(0, d + 1.79, 12.7, 23, 10, 5)
    for s in [-1, 1]:
        f.arcade(23 * s, d, 12.7, 19, 10, 4)
        f.block(23 * s, 10.7, d, 21, 0.55, 1.24, WHITE)
        for i in range(5):
            f.statue(s * (14.2 + 4.4 * i), 28.9, d - 1, 2.7, LIMESTONE)
    f.block(0, 27.75, d - 0.47, 65, 0.66, 2.1, WHITE)
    f.block(0, 27.65, d + 1.6, 24, 0.88, 2.14, LIMESTONE)
    return f


def parliament():
    f = Ringfront([-860.94, -643.26], [0.192, -0.981])
    f.block(0, 0.01, 57, 29.3, 7.19, 4.2, 0xCDBFAE)
    f.block(0, 7.2, 55.86, 26.99, 12.7, 0.45, 0x9E8C7A)
    for k in range(-3, 4):
        x = k * 3.54
        f.panel(x, 7.24, 56.15, 3.04, 10.31, 0x605147)
        f.portal(x, 7.34, 56.21, 1.93, 6.51)
        f.panel(x, 15.2, 56.23, 2.61, 1.93, 0xAD845B)
        f.roundel(x, 16.15, 56.29, 0.82, 0xC7AC7F, 0x734732)
    for k in range(8):
        x = (k - 3.5) * 3.54
        f.column(x, 7.2, 57.56, 13, 0.75, WHITE)
        # Kanneluren auf der dem Ring zugewandten Hälfte.
        for j in range(-3, 4):
            a = j * 0.391
            f.quad(
                (x + 0.73 * sin(a - 0.05), 7.82, 57.56 + 0.73 * cos(a - 0.05)),
                (x + 0.73 * sin(a + 0.05), 7.82, 57.56 + 0.73 * cos(a + 0.05)),
                (x + 0.65 * sin(a + 0.05), 19.16, 57.56 + 0.65 * cos(a + 0.05)),
                (x + 0.65 * sin(a - 0.05), 19.16, 57.56 + 0.65 * cos(a - 0.05)),
                0xC2B199,
            )
        for s in (-1, 1):
            f.roundel(x + s * 0.56, 19.87, 58.52, 0.32, RIM, JOINT, 8)
    f.block(0, 20.18, 57, 28.5, 1.89, 4.5, WHITE)
    f.ledge(0, 20.32, 59.29, 28.64, 0.33)
    f.ledge(0, 21.76, 59.29, 28.74, 0.44)
    f.gable(0, 22.26, 59.62, 29.4, 4.32)
    for k in range(-8, 9):
        f.figure(k * 1.35, 22.29, 59.93, 3.1 - abs(k) * 0.31, WHITE, k % 3 - 1)
    f.flag(0, 26.34, 58.23, 1.67, 5.37)
    for side in (-1, 1):
        # Sitzungssäle, Attika und vorgelagerte Flügel der Ringfront.
        x = 54.1 * side
        f.ledge(x, 22.44, 21.32, 45, 0.8, 1.59)
        f.balcony(x, 23.22, 21.72, 44, 74)
        for i in range(9):
            u = (34.38 + i * 4.86) * side
            f.block(u, 23.22, 20.97, 1.38, 1.01, 2.14, STONE)
            if i in (0, 8):
                f.horse(u, 24.23, 20.89, side)
            else:
                f.figure(u, 24.23, 20.96, 2.21, RIM, i % 3 - 1)
        w = 43.2
        x = side * 35.2
        z = 47.09
        f.block(x, 0.06, z - 0.6, w, 15.76, 1.05, 0xDBD1C0)
        for i in range(11):
            u = side * (15.6 + w * i / 11)
            f.portal(u, 7.45, z + 0.05, 1.82, 3.98)
            f.gable(u, 12.03, z + 0.31, 2.72, 0.72)
            f.column(u - side * w / 22, 6.85, z + 0.26, 7.49, 0.33)
            f.panel(u, 2.08, z, 1.29, 1.62, 0x534D44)
        for y, h in ((6.59, 0.66), (14.31, 0.37), (15.32, 0.74)):
            f.ledge(x, y, z + 0.13, w, h, 1.42)
        for k in range(37):
            f.block(side * (14.01 + k * 1.16), 15.08, z + 0.72, 0.33, 0.31, 0.51, RIM)
        # Eckpavillons mit schmalem Giebeldreieck und sechs Säulen.
        x = side * 64.37
        f.panels(x, 51.25, 14.68, 13.55)
        f.panel(x, 7.13, 51.62, 14.38, 6.22, SHADE)
        for k in range(5):
            f.portal(x + (k - 2) * 2.57, 7.38, 51.77, 1.86, 4.83)
            f.portal(x + (k - 2) * 2.57, 1.72, 51.63, 1.21, 2.68)
        for k in range(6):
            f.column(x + (k - 2.5) * 2.62, 6.9, 52.74, 6.98, 0.43, WHITE)
        f.ledge(x, 6.58, 52.41, 15.12, 0.54, 3.44)
        f.ledge(x, 13.77, 52.41, 15.12, 1.07, 3.45)
        f.gable(x, 14.96, 54.32, 15.47, 2.52)
        f.flag(x, 17.29, 52, 2.77, 5.74, europe=side == 1)

        # Fugen verlaufen waagrecht bis zur geschnittenen Rampenkante.
        def front(u):
            return 60.7 - (u - 14) * 2.7 / 41

        def p(u, y, d, side=side):
            return side * u, y, front(u) + d

        f.quad(
            p(14, 7.2, -6.6), p(14, 7.2, 0), p(55, 0.06, 0), p(55, 0.06, -7), LIMESTONE
        )
        f.tri(p(14, 7.2, 0), p(55, 0.06, 0), p(14, 0, 0), 0xCFBFA9)
        f.quad(p(14, 0, 0), p(14, 7.2, 0), p(14, 7.2, -6.6), p(14, 0, -6.6), STONE)
        f.quad(
            p(14, 7.2, 0.09),
            p(14, 7.45, 0.09),
            p(55, 0.31, 0.09),
            p(55, 0.06, 0.09),
            RIM,
        )
        for i in range(1, 12):
            y = i * 0.59
            end = 55 - y * 41 / 7.2
            f.quad(
                p(14, y, 0.03),
                p(end, y, 0.03),
                p(end, y + 0.034, 0.03),
                p(14, y + 0.034, 0.03),
                JOINT,
            )
            for k in range(20):
                u = 14 + k * 2.08 + (1 if i % 2 else 0.2)
                if u < end:
                    f.quad(
                        p(u, y - 0.57, 0.03),
                        p(u + 0.038, y - 0.57, 0.03),
                        p(u + 0.038, y, 0.03),
                        p(u, y, 0.03),
                        JOINT,
                    )
        for i in range(4):
            u = 18 + 10 * i
            y = (55 - u) * 7.2 / 41
            f.block(side * u, y - 0.52, front(u), 1.81, 1.63, 1.88, LIMESTONE)
            f.figure(side * u, y + 1.11, front(u), 2.57, WHITE, i % 3 - 1)
        for i in range(8):
            f.panel(side * 10.79, i * 0.61 + 1.87, 59.13, 6.91, 0.039, JOINT)
        f.block(side * 40.21, 0.06, 66.33, 4.14, 3.62, 3.98, STONE)
        f.ledge(side * 40.21, 3.67, 66.33, 4.47, 0.37, 4.16)
        f.horse(side * 40.21, 4.04, 66.33, -side)
        f.lantern(side * 19.89, 70.22)
        f.lantern(side * 10.53, 64.64)
        x = side * 23.66
        f.lathe(
            x,
            72.23,
            [
                (0, 1.16),
                (0.54, 1.16),
                (0.88, 0.77),
                (1.85, 0.54),
                (2.28, 0.19),
                (18.7, 0.109),
            ],
            0x44292B,
        )
        f.flag(x, 0.12, 72.23, 4.38, 18.42)
        f.lathe(x, 72.23, [(18.53, 0), (18.71, 0.31), (19.17, 0.23), (19.31, 0)], GOLD)
    f.stairs(0, 59.1, 24, 1.5, 9)
    f.ledge(0, 6.92, 59.14, 29.2, 0.37, 1.56)
    f.block(0, 1.5, 59.1, 13.87, 4.46, 0.36, 0x8C7A6A)
    for k in range(5):
        f.portal((k - 2) * 2.65, 1.51, 59.37, 2.28, 3.91)
    # Pallas-Athene-Brunnen bei der kartierten Wasserfläche.
    f.pool(0, 73.41, 5.55)
    f.lathe(
        0,
        73.41,
        [
            (0.5, 3.5),
            (1.28, 3.35),
            (1.83, 2.27),
            (2.7, 1.86),
            (3.3, 1.15),
            (8.99, 0.84),
            (9.43, 1.24),
            (9.74, 1.24),
        ],
        WHITE,
        12,
    )
    f.figure(0, 9.74, 73.41, 5.3, LIMESTONE, -1)
    f.arm((0.43, 13.47, 73.43), (1.25, 12.55, 73.56), 0.27, GOLD)
    f.lathe(0, 73.41, [(13.21, 0.55), (13.94, 0.53), (14.1, 0.4)], GOLD)
    for y, r in ((3.28, 1.27), (8.98, 1.12), (9.53, 1.38)):
        f.lathe(0, 73.41, [(y, r), (y + 0.21, r), (y + 0.29, r - 0.14)], STONE, 16)
    for s in (-1, 1):
        f.figure(s * 1.75, 2.4, 74.62, 3.11, RIM, s)
    f.lathe(0, 73.41, [(14.71, 0.42), (15.1, 0.36), (15.75, 0)], GOLD)
    f.lathe(-1, 73.41, [(9.75, 0.066), (16, 0.066), (16.4, 0)], GOLD)
    f.statue(1, 12.56, 73.41, 1.48, GOLD)
    for i in range(6):
        f.statue(
            2.42 * cos(i * tau / 6), 1, 73.41 + 2.42 * sin(i * tau / 6), 2.52, WHITE
        )
    return f


def hall():
    f = Facade([-942.04, -948.47], [0.192, -0.981])
    for s in [-1, 1]:
        f.arcade(s * 22.75, 62.34, 0.9, 28.64, 9.89, 7, True)
        f.arcade(s * 22.75, 62.35, 12.99, 28.64, 14.68, 7, True)
        f.arcade(s * 56, 57.78, 1, 26, 8.36, 8, True)
        f.block(s * 22.75, 11.76, 62.78, 31, 0.74, 2.36, WHITE)
        for x in [9.4, 37.4, 42, 71]:
            d = 62.92 if x < 42 else 58
            f.lathe(
                x * s,
                d,
                [(0.12, 0.92), (28, 0.87), (32, 1), (39, 0.4), (43.6, 0)],
                LIMESTONE,
            )
    f.arcade(0, 72.34, 0, 10.5, 13, 2, True)
    f.flag(-6, 28, 72.5, 4.5, 8.2)
    f.flag(6, 28, 72.5, 4.5, 8.2, europe=True)
    f.statue(0, 91, 65.8, 3.6, BRONZE)
    f.lathe(0.9, 65.8, [(91, 0.13), (97.72, 0.1), (98.2, 0)], BRONZE)
    return f


def theatre_bay(poster=None):
    """Fensterachse der Rotunde oder eines der drei Eingangsportale."""
    f = Ringfront((0, 0), [1, 0])
    f.block(0, 0.01, -0.58, 6.64, 22.72, 1.05, 0xE0D5C2)
    if poster is None:
        f.archway(0, 0.35, 0, 3.54, 6.71, True)
    else:
        f.panel(0, 0.08, 0, 4.41, 7.36, DARK)
        label, back, mid, ink = poster
        f.panel(0, 0.08, 0.19, 2.77, 4.84, back)
        # Eigene Theaterplakate mit sich überschneidenden Farbflächen und Profilen.
        f.tri((-1.37, 0.1, 0.23), (1.37, 0.1, 0.23), (-1.37, 4.91, 0.23), mid)
        f.roundel(0.19, 3.06, 0.27, 1.11, ink, mid, 20)
        f.tri((0.13, 3.78, 0.41), (-0.56, 2.72, 0.41), (0.56, 2.6, 0.41), ink)
        f.tri((-0.76, 2.53, 0.39), (0.55, 1.86, 0.39), (0.76, 2.53, 0.39), ink)
        f.panel(0, 5.08, 0.21, 2.79, 1.23, WHITE)
        f.lettering(0, 5.31, 0.27, 2.56, 0.77, label, 0x1B1A1B)
    f.archway(0, 8.36, 0.02, 2.86, 6.84)
    f.balcony(0, 8.36, 0.61, 3.62, 9)
    f.ledge(0, 16.33, 0.18, 4.92, 0.49, 0.93)
    f.gable(0, 17, 0.51, 5, 1.37)
    f.panel(0, 18.16, 0.11, 3.45, 1.65, DARK)
    f.panel(0, 18.3, 0.14, 3.17, 1.37, 0x3B4549)
    f.panel(0, 18.27, 0.17, 0.13, 1.49, IRON)
    f.roundel(0, 18.24, 0.58, 0.55, RIM, JOINT)
    f.figure(0, 17.92, 0.72, 1.66, RIM, 0)
    for d in (-1, 1):
        u = d * 2.03
        f.column(u, 0.45, 0.43, 6.97, 0.45, STONE)
        f.column(u, 8.39, 0.46, 7.99, 0.29)
        f.block(d * 3.13, 0.14, 0.02, 0.65, 20.07, 0.6, STONE)
        f.block(d * 3.13, 8.41, 0.4, 0.55, 10.36, 0.5, RIM)
        f.block(d * 3.13, 18.75, 0.4, 0.81, 1.27, 0.71, STONE)
        f.roundel(d * 3.09, 19.37, 0.81, 0.36, RIM, JOINT, 8)
    for y, h in ((0.33, 0.33), (7.22, 1.15), (19.89, 0.44), (21.64, 1.09)):
        f.ledge(0, y, 0.31, 6.66, h, 1.33)
    for k in range(-4, 5):
        f.block(k * 0.73, 21.39, 0.57, 0.27, 0.39, 0.69, STONE)
    return f


def theatre():
    f = Ringfront([-637.59, -888.67], [-0.192, 0.981])
    for k, poster in enumerate(
        [
            ("BURG", 0xCE8727, 0x743559, 0xFFEAC3),
            ("THE", 0x9F3458, 0x277C81, 0xF5C6B3),
            ("ATER", 0x227999, 0x182F45, 0xC4DBDC),
        ]
    ):
        f.section((k - 1) * 6.54, 43.04, 0, theatre_bay(poster))
    for k in range(4):
        x = (k - 1.5) * 6.54
        f.panels(x, 43.42, 1.76, 7.24)
        f.block(x, 0.08, 43.37, 2.16, 0.77, 1.29, STONE)
        f.block(x, 2.08, 43.84, 1.32, 2.17, 0.23, 0x344343)
        f.panel(x, 2.31, 44, 0.89, 1.61, RIM)
        f.lettering(x, 3.1, 44.08, 0.66, 0.48, "B", DARK)
        f.block(x, 8.33, 43.26, 1.34, 11.76, 0.94, RIM)
        for j in range(3):
            f.roundel(x + (j - 1) * 0.43, 19.48, 43.78, 0.26, STONE, SHADE, 8)
    f.block(0, 20.35, 43.02, 21.71, 1.16, 0.57, SHADE)
    f.lettering(
        0, 20.65, 43.43, 14.61, 0.62, "K K H O F B U R G T H E A T E R", 0xDFBD7D
    )
    f.ledge(0, 22.27, 43.15, 24.9, 0.65, 2.42)
    f.block(0, 22.92, 42.84, 23.44, 4.8, 1.11, RIM)
    f.panel(0, 23.76, 43.46, 21.66, 2.46, 0xB9AA98)
    for i in range(-10, 11):
        u = i * 1.01
        f.roundel(u, 24.87, 43.49, 0.87, STONE, JOINT, 8)
        f.figure(u, 23.87, 43.62, 1.85 + 0.48 * sin(i * 1.7), WHITE, i % 3 - 1)
    f.ledge(0, 26.83, 43.12, 23.46, 0.7, 1.65)
    f.balcony(0, 27.54, 43.29, 22, 44)
    f.block(0, 27.57, 42.62, 4.39, 1.16, 2.35, STONE)
    f.figure(0, 28.76, 42.74, 4.71, RIM, -1)
    for s in (-1, 1):
        x = 11.15 * s
        f.panels(x, 42.89, 1.57, 22.45)
        f.block(x, 27.59, 42.61, 1.55, 1.16, 1.52, STONE)
        f.figure(x, 28.74, 42.61, 3.74, RIM, 0)
        f.lantern(s * 11.87, 44.93)
        # Vier Achsen auf jedem Abschnitt der Rundung.
        for k in range(4):
            a = s * (0.298 + (k + 0.5) * 0.164)
            g = theatre_bay()
            g.block(0, 22.6, -0.46, 6.69, 1.79, 1.42, STONE)
            g.balcony(0, 24.38, 0.13, 6.68, 14)
            g.block(2.84, 24.36, -0.09, 0.93, 1.12, 1, RIM)
            g.figure(2.84, 25.46, -0.09, 2.28, STONE, 0)
            f.section(41.4 * sin(a), 41.4 * cos(a), a, g)
        # Seitliche Treppenhäuser mit zwei Geschossen.
        f.panels(50.76 * s, 18.91, 36.57, 17.39)
        for k in range(7):
            x = (35.68 + k * 5.05) * s
            f.archway(x, 0.44, 19.23, 2.68, 5.16, True)
            f.archway(x, 7.33, 19.23, 2.92, 6.74)
            f.column(x + s * 2.26, 6.88, 19.57, 8.53, 0.31)
            f.balcony(x, 7.29, 19.84, 3.42, 8)
        for y in (0.16, 6.18, 15.48, 16.8):
            f.ledge(50.76 * s, y, 19.23, 36.57, 0.54, 0.91)
        f.flag(33.81 * s, 4.44, 22.2, 1.73, 3)
    return f


def university():
    f = Facade([-736.68, -1202.29], [0.192, -0.981])
    f.stairs(0, 62.7, 29, 4.5, 26)
    f.arcade(0, 62.65, 4.45, 19.6, 12.9, 3)
    f.arcade(0, 57.6, 23.2, 25, 7.68, 5)
    for s in [-1, 1]:
        f.arcade(24.6 * s, 54.65, 6, 25.9, 11.9, 6)
        f.arcade(55 * s, 68.65, 5, 28, 13.2, 7)
    return f


def exchange():
    f = Ringfront([-249.45, -1417.65], [-0.824, 0.566])
    brick = 0xBC7253
    f.stairs(0, 51.21, 27, 2.7, 14)
    f.block(0, 0.01, 49.92, 27.35, 25.89, 0.59, 0xCCBCA4)
    for k in range(-2, 3):
        x = k * 5.36
        f.archway(x, 2.72, 50.31, 4.24, 7.44, True)
        f.archway(x, 12.41, 50.31, 4.13, 9.52)
        f.balcony(x, 12.29, 51.21, 4.42, 11)
        f.roundel(x, 22.72, 50.34, 0.4, STONE, JOINT)
        f.panel(x, 24.23, 50.38, 4.42, 1.14, 0xBFB29F)
        for i in range(-3, 4):
            f.roundel(x + i * 0.61, 24.82, 50.46, 0.29, RIM, JOINT, 8)
    for k in range(6):
        x = (k - 2.5) * 5.36
        for y, h in ((2.67, 7.81), (12.21, 10.81)):
            f.column(x, y, 51.15, h, 0.55)
            for i in range(-2, 3):
                f.panel(x + i * 0.139, y + 0.44, 51.69, 0.035, h - 1.32, 0xAD9E87)
        f.block(x, 23.04, 50.82, 1.96, 2.72, 1.74, STONE)
        f.ledge(x, 23.86, 51.15, 2.28, 0.39, 1.84)
        if k not in (2, 3):
            f.block(x, 26, 50.28, 1.56, 1.23, 1.82, RIM)
            f.figure(x, 27.16, 50.44, 2.42, STONE, k % 3 - 1)
    f.block(0, 10.49, 50.79, 28.96, 1.79, 2.46, RIM)
    for i in range(-15, 16):
        f.roundel(i * 0.89, 11.38, 52.07, 0.42, STONE, JOINT, 8)
    f.ledge(0, 11.96, 51.25, 29.52, 0.38, 2.16)
    f.ledge(0, 23, 50.77, 29.39, 0.91, 2.01)
    f.ledge(0, 25.49, 50.73, 29.63, 0.69, 2.11)
    f.balcony(0, 26.12, 50.39, 29, 60)
    for i in range(-6, 7):
        f.block(i * 2.15, 25.22, 51.46, 0.48, 0.42, 0.71, RIM)
    for s in (-1, 1):
        for x in (1.84, 4.91):
            f.arm((s * x, 3.54, 51.43), (s * x, 1.22, 56.72), 0.061, IRON)
            for u in range(4):
                f.block(
                    s * x, 2.7 - u * 0.75, 51.56 + u * 1.72, 0.085, 0.89, 0.085, IRON
                )
        x = 17.88 * s
        f.block(x, 0.02, 48.32, 7.32, 25.87, 0.94, brick)
        f.ledge(x, 1.21, 48.81, 7.46, 0.6)
        for y, h in ((1.85, 4.41), (8.28, 2.42), (19.64, 1.71)):
            f.panel(x, y - 0.22, 48.91, 2.83, h + 0.87, RIM)
            f.portal(x, y, 49, 1.87, h)
        f.ledge(x, 11.96, 48.81, 7.42, 0.51)
        f.archway(x, 12.67, 48.98, 2.27, 5.64)
        f.gable(x, 18.86, 49.43, 4.39, 1.21)
        f.balcony(x, 12.48, 49.47, 3.43, 7)
        for dy in (-1, 1):
            f.column(x + dy * 1.61, 12.51, 49.21, 6, 0.22)
        for k in range(33):
            f.panel(
                s * 21.05, 0.21 + k * 0.7, 48.93, 0.89 if k % 2 else 1.24, 0.655, RIM
            )
        f.ledge(x, 22.97, 48.83, 7.64, 0.92, 1.4)
        f.ledge(x, 25.49, 48.83, 7.64, 0.61, 1.45)
        for i in range(5):
            u = (23.69 + 4.19 * i) * s
            f.portal(u, 1.83, 43.32, 1.94, 3.26)
            f.archway(u, 7.28, 43.32, 2.84, 7.61)
            f.balcony(u, 7.28, 43.87, 3.31, 7)
            f.column(u - 2.03 * s, 7.15, 43.51, 8.48, 0.26)
            if i >= 3:
                f.portal(u, 17.92, 43.32, 1.68, 2.15)
        for y in (1.13, 6.53, 15.92):
            f.ledge(s * 31.92, y, 43.26, 21.18, 0.66)
        f.ledge(s * 37.64, 21.56, 43.31, 9.36, 0.74)
    return f


def tower():
    f = Facade([7.8, -1625.01], [0.824, -0.566])
    f.lathe(16.82, -8.7, [(72.1, 0.33), (93, 0.18), (94, 0)], 0xACB4B8)
    for i in range(11):
        f.lathe(
            16.82,
            -8.7,
            [(75 + i * 1.59, 0.48), (75.6 + i * 1.59, 0.46)],
            0x01A01F1F if i > 5 else 0x889088,
        )
    for k in range(8):
        f.block(5.2, 3.5 * k + 2.3, 23.52, 41, 0.52, 0.45, 0xE2DFD1)
    return f


def urania():
    f = Ringfront([1023.35, -1025.92], [0.993, 0.121])
    white = 0xF5F1E9
    metal = 0xB8BDBD
    graphite = 0x263936

    def casement(g, x, y, z, w, h):
        g.panel(x, y, z, w, h, graphite)
        for k in (-1, 1):
            g.panel(
                x + k * w * 0.232, y + 0.1, z + 0.037, w * 0.411, h - 0.21, 0x04405763
            )
        g.panel(x, y + h * 0.68, z + 0.076, w, 0.087, graphite)
        g.block(x, y - 0.17, z, w + 0.32, 0.16, 0.44, white)

    # Der niedrige, nach Westen abgerundete Vorbau.
    f.block(-23.51, 0.01, 9.22, 28.12, 5.23, 0.54, 0x04354A4B)
    for k in range(17):
        f.block(-37.45 + 1.74 * k, 0.03, 9.56, 0.087, 5.17, 0.23, metal)
    for k in range(9):
        f.panel(-23.51, 4.04 + k * 0.126, 9.74, 27.84, 0.069, graphite)
    f.block(-23.51, 5.19, 9.25, 28.12, 1.99, 0.63, metal)
    f.block(-23.51, 7.16, 9.25, 28.12, 0.15, 0.68, 0x64716F)
    for k in range(18):
        a = -tau * (k + 0.5) / 36
        g = Ringfront((0, 0), [1, 0])
        g.panel(0, 0.04, 0, 1.03, 5.23, 0x04324245 if k in range(5, 13) else STONE)
        g.block(0, 5.15, 0, 1.06, 2.02, 0.37, metal)
        g.block(0, 7.15, 0, 1.04, 0.16, 0.42, 0x697778)
        if 5 <= k < 13:
            g.panel(0.47, 0.02, 0.08, 0.103, 5.11, white)
            g.panel(0, 2.73, 0.09, 1, 0.1, white)
        if 6 <= k < 12:
            g.lettering(0, 5.74, 0.22, 0.71, 0.87, "URANIA"[11 - k], white)
        f.section(-37.43 + 5.73 * sin(a), 3.96 + 5.73 * cos(a), a, g)
    # Wiener Fahne am Vorbau mit weißem Kreuz im roten Schild.
    f.lathe(-39.54, 10.38, [(0, 0.073), (6.74, 0.073)], 0x8B8A7B)
    f.panel(-38.91, 2.52, 10.45, 1.21, 4.14, 0xF5F1E8)
    f.panel(-39.21, 2.52, 10.49, 0.6, 4.14, 0xB62A30)
    f.panel(-38.91, 4.95, 10.53, 0.81, 0.92, 0x9E282E)
    f.tri(
        (-39.315, 4.96, 10.53), (-38.91, 4.68, 10.53), (-38.505, 4.96, 10.53), 0x9E282E
    )
    f.panel(-38.91, 4.83, 10.56, 0.127, 1.04, white)
    f.panel(-38.91, 5.32, 10.56, 0.81, 0.13, white)
    # Geschwungener Kopf des Altbaus mit Kugel und Pfeilern.
    for i in range(8):
        a = -(i + 0.5) * tau / 16
        g = Ringfront((0, 0), [1, 0])
        g.block(0, 7.19, -0.75, 3.21, 13.21, 1.42, white)
        for y, h in ((8.44, 3.37), (13.06, 2.62)):
            casement(g, 0, y, 0.02, 1.6, h)
        g.column(-1.48, 7.3, 0.16, 8.79, 0.31, white)
        g.ledge(0, 16.33, 0.16, 3.18, 0.73, 1.06)
        g.ledge(0, 20.13, 0.09, 3.21, 0.38, 0.82)
        if i not in (3, 4):
            casement(g, 0, 17.46, 0.02, 0.97, 2.23)
        f.section(-10.89 + 7.92 * sin(a), 7.92 * cos(a), a, g)
    g = Ringfront((0, 0), [1, 0])
    g.block(0, 15.82, 0.61, 7.04, 1.17, 1.46, RIM)
    g.lettering(0, 16.06, 1.39, 5.96, 0.68, "URANIA", 0x784D3C)
    g.block(0, 17.18, 0, 6.15, 2.89, 0.47, STONE)
    g.lettering(0, 18.21, 0.27, 2.36, 0.58, "1910", SHADE)
    f.section(-18.98, 0, -tau / 4, g)
    f.block(-16.64, 20.45, 0, 3.83, 2.88, 4.61, white)
    for i in range(3):
        f.block(-17.23, 23.33 + 0.27 * i, 0, 3.44, 0.24, 3.44, white)
    f.lathe(
        -17.23,
        0,
        [(24.13, 0), (24.53, 0.83), (25.21, 1.08), (25.96, 0.79), (26.33, 0)],
        white,
        14,
    )
    for s in (-1, 1):
        f.lathe(-15, s * 6.46, [(20.43, 0.28), (23.39, 0.03)], white, 6)
    # Fassadenband an der Uraniastraße.
    for i in range(10):
        x = -8.36 + 3.06 * i
        for y, h in ((1.24, 3.1), (6.11, 4.07), (12.02, 3.54), (17.65, 1.91)):
            casement(f, x, y, 9.61, 1.61, h)
        f.block(x - 1.53, 0.1, 9.45, 0.49, 15.86, 0.51, white)
        f.roundel(x, 10.92, 9.53, 0.39, STONE, JOINT)
    for y, h in ((0.42, 0.47), (5.09, 0.56), (16.01, 0.87), (19.85, 0.54)):
        f.ledge(5.07, y, 9.52, 30.81, h, 0.84)
    f.balcony(5.07, 20.39, 9.58, 30.59, 68)
    f.block(25.71, 0.03, 8.52, 10.86, 20.19, 1.61, 0xE2DAD0)
    for y, h in ((0.51, 0.32), (5.16, 0.52), (16.21, 0.56), (20.07, 0.42)):
        f.ledge(25.71, y, 9.34, 10.87, h)
    for i in range(3):
        x = 22.89 + 3.35 * i
        for y in (1.76, 6.96, 12.41, 17.14):
            casement(f, x, y, 9.44, 1.47, 2.76)
    # Kupferkranz und helle Sternwartenkuppel.
    f.lathe(24, -8, [(27.23, 5.23), (29.15, 5.23), (29.42, 5.44)], 0x516E69, 24)
    f.lathe(
        24,
        -8,
        [
            (29.39, 5.37),
            (30.64, 5.17),
            (33, 4.47),
            (34.77, 3),
            (35.68, 0.64),
            (35.7, 0),
        ],
        0xDCE2E0,
        24,
    )
    f.block(24, 35.56, -8, 0.92, 0.41, 3, metal)
    return f


DETAILS = {
    "100107": opera,
    "001065": lambda: museum(True),
    "093881": lambda: museum(False),
    "001106": parliament,
    "100825": hall,
    "094287": theatre,
    "001159": university,
    "000983": exchange,
    "001008": tower,
    "103428": urania,
}


def park():
    f = Facade([-690, -245], [0.752, -0.659])
    # Maria-Theresien-Platz. Stufen, Sockel und stilisierte Figurengruppe.
    f.lathe(
        0,
        0,
        [
            (0, 8),
            (0.55, 8),
            (0.75, 7.2),
            (1, 7.2),
            (1.4, 6),
            (2, 5.25),
            (3.3, 4.3),
            (3.9, 4.3),
            (4.1, 3.6),
            (10, 3.1),
            (10.9, 3.85),
            (11.6, 3.85),
            (11.8, 2.6),
            (13.1, 2.6),
        ],
        LIMESTONE,
        16,
    )
    f.lathe(
        0,
        0,
        [
            (13, 2.5),
            (15, 2),
            (16.4, 0.7),
            (17.2, 0.9),
            (18, 0.45),
            (18.46, 0.5),
            (18.85, 0),
        ],
        BRONZE,
        12,
    )
    for i in range(8):
        x, z = cos(i * tau / 8), sin(i * tau / 8)
        f.statue(x * 3.86, 3.7, z * 3.86, 4.13, BRONZE)
        f.statue(x * 2.7, 11.8, z * 2.7, 2.4, BRONZE)
        if i % 2:
            f.block(x * 6, 1, z * 6, 3, 1.8, 3, LIMESTONE)
            f.statue(x * 6, 2.8, z * 6, 4.84, BRONZE)
    for side in [-1, 1]:
        for d in [33, 69, 105]:
            x = side * 16
            f.lathe(
                x,
                d,
                [(0, 0.4), (0.7, 0.4), (0.85, 0.18), (4.8, 0.12), (5.2, 0.27)],
                0x273B35,
            )
            f.lathe(
                x, d, [(5.2, 0.22), (5.46, 0.47), (5.85, 0.29), (5.95, 0)], 0xFFF3DC
            )
            f.lathe(x, d, [(5.94, 0.37), (6.38, 0)], BRONZE)
    return f


def ship():
    # Statischer Ausflugsdampfer am Franz-Josefs-Kai.
    f = Facade([583, -1111], [0.93, 0.36])
    f.block(0, -1.62, 0, 39.6, 1.21, 7.46, 0x3E555A)
    f.block(0, -0.46, 0, 40.44, 0.45, 7.87, 0x982D21)
    f.block(-1.6, -0.04, 0, 33.02, 2.44, 6.42, WHITE)
    f.block(-1.55, 2.36, 0, 34, 0.43, 7.15, 0xD6DBD8)
    f.block(10.47, 2.63, 0, 6.5, 2.2, 5.4, WHITE)
    for side in [-1, 1]:
        for k in range(15):
            f.block(k * 2.12 - 16.2, 0.28, side * 3.24, 1.96, 1.66, 0.08, 0x0434505C)
        f.block(10.55, 3.03, side * 2.71, 5.8, 1.38, 0.05, 0x0434505C)
        f.block(-5, 3.44, side * 2.91, 23, 0.081, 0.081, 0x828684)
        for k in range(12):
            f.block(-16 + k * 2, 2.73, side * 2.91, 0.068, 0.72, 0.07, 0x828684)
    f.block(10.47, 4.77, 0, 7.2, 0.33, 5.8, 0xA3342E)
    f.lathe(10, 0, [(5, 0.068), (7.7, 0.048)], 0x989893)
    return f
