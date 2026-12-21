# SPDX-License-Identifier: AGPL-3.0-or-later
"""Zusätzliche Bauteile im lokalen Koordinatensystem der vermessenen Hauptfronten."""

from math import cos, sin, tau

import numpy as np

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

    def statue(self, x, y, z, h, color):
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


def opera():
    f = Facade([-69.65, -105.28], [0.949, 0.316])
    f.block(0, 0, 59.94, 40.5, 18.75, 1.14, 0xCEBA9E)
    f.arcade(0, 60.57, 0, 31.8, 7.2, 5)
    for k in range(-19, 20):
        f.block(k, 7.94, 61.83, 0.21, 0.53, 0.27, 0xD4BEA0)
        f.block(k, 17.92, 61.16, 0.27, 0.39, 0.51, 0xD4BEA0)
    f.arcade(0, 60.57, 8.35, 31.8, 9.3, 5)
    f.block(0, 7.8, 60.92, 42.4, 0.51, 1.8, LIMESTONE)
    f.block(0, 18.56, 60, 41.5, 0.4, 2.57, LIMESTONE)
    for k in range(-2, 3):
        x = k * 6.36
        f.block(x, 8.12, 61.03, 1.12, 1.36, 1.14, 0xAC9D8F)
        f.statue(x, 9.48, 61.02, 3.54, BRONZE)
        f.block(x, 0, 60.8, 4.0, 3.8, 0.22, 0x49332C)
        for u in [-1, 1]:
            f.block(x + u, 0, 60.95, 1.64, 3.35, 0.2, WINDOW)
    for side in [-1, 1]:
        x = side * 18
        f.block(x, 0, 60.65, 3.83, 18.65, 0.43, 0xD3BD9E)
        f.block(x, 18.9, 59.96, 3.69, 1.04, 2.45, LIMESTONE)
        f.statue(x, 19.94, 60, 3.2, BRONZE)
        for v in [-1, 1]:
            f.tri(
                (x, 21.5, 60),
                (x + v * 1.65, 23.7, 59.27),
                (x + v * 0.74, 21.1, 59),
                BRONZE,
            )
        f.flag(x, 12.12, 60.94, 2.1, 6.4)
        f.block(x, 2.34, 60.96, 2.57, 3.54, 0.12, 0x4F3B32)
        f.block(x, 2.55, 61.04, 2.22, 3.12, 0.08, 0x95313A)
        for row in range(4):
            f.block(
                x, 4.31 + row * 0.23, 61.1, 1.66 - row * 0.16, 0.085, 0.02, 0xF2E5CF
            )
        f.arcade(side * 24.4, 52.64, 0.42, 8, 6.6, 2)
        f.arcade(side * 24.4, 52.64, 8.2, 8, 6.9, 2)
        f.pool(side * 38.3, 28.2, 3.9)
        f.lathe(side * 38.3, 28.2, [(0.5, 1.8), (1.2, 1.58), (2, 0.57)], LIMESTONE)
        f.statue(side * 38.3, 2, 28.2, 2.62, WHITE)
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
    f = Facade([-860.94, -643.26], [0.192, -0.981])
    f.block(0, 0, 56.9, 29.3, 7.2, 4.2, 0xCDBFAE)
    f.block(0, 7.2, 55.86, 26.3, 12.7, 0.45, 0x937F70)
    for k in range(8):
        f.lathe(
            (k - 3.5) * 3.54,
            57.56,
            [
                (7.2, 0.98),
                (8, 0.98),
                (8.2, 0.8),
                (18.93, 0.64),
                (19.8, 1.08),
                (20.2, 1.08),
            ],
            WHITE,
            10,
        )
    f.block(0, 20.18, 57, 28.5, 1.89, 4.5, WHITE)
    for z, col, w, h in [(59.2, LIMESTONE, 14.4, 4.32), (59.32, 0xB09B82, 12.6, 3.65)]:
        f.tri((-w, 22, z), (w, 22, z), (0, 22 + h, z), col)
    for k in range(-6, 7):
        f.statue(k * 1.67, 22.15, 59.46, 3.27 - abs(k) * 0.45, WHITE)
    for side in [-1, 1]:
        f.arcade(34.85 * side, 46.6, 5.6, 29.2, 7.7, 7)
        f.block(63 * side, 14, 50, 21, 0.8, 4.5, WHITE)
        # Steinrampen vom Vorplatz zum Säulenvorbau.
        f.quad(
            (14 * side, 7.2, 54.1),
            (14 * side, 7.2, 60.7),
            (55 * side, 0.06, 58),
            (55 * side, 0.06, 51),
            LIMESTONE,
        )
        f.tri(
            (14 * side, 7.2, 60.7),
            (55 * side, 0.06, 58),
            (14 * side, 0, 60.7),
            0xCFBFA9,
        )
        for i in range(4):
            x = 18 + 10 * i
            y = (55 - x) * 7.2 / 41
            f.block(side * x, y, 60 - i * 0.68, 1.7, 1.1, 1.7, LIMESTONE)
            f.statue(side * x, y + 1.1, 60 - i * 0.68, 2.67, WHITE)
    f.stairs(0, 59.1, 24, 1.5, 9)
    f.block(0, 1.5, 59.1, 13.87, 4.46, 0.36, 0x8C7A6A)
    for k in range(5):
        f.block((k - 2) * 2.65, 1.5, 59.31, 2.28, 3.91, 0.17, 0x373E41)
        f.block((k - 2) * 2.65, 1.5, 59.47, 0.07, 3.91, 0.04, 0xBCA489)
    f.flag(-17.72, 7.1, 60.44, 3.82, 10.4, europe=True)
    f.flag(17.72, 7.1, 60.44, 3.82, 10.4)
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
    f.statue(0, 9.74, 73.41, 5.3, LIMESTONE)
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


def theatre():
    f = Facade([-637.59, -888.67], [-0.192, 0.981])
    f.arcade(0, 42.94, 0, 23, 7.11, 5)
    f.arcade(0, 42.94, 8.63, 23, 12.22, 5)
    f.block(0, 7.8, 43.2, 26, 0.76, 2.14, LIMESTONE)
    f.block(0, 23.12, 43.11, 24, 0.52, 1.62, WHITE)
    f.statue(0, 27.7, 41.74, 4.92, BRONZE)
    for s in [-1, 1]:
        f.arcade(s * 51.75, 18.96, 1.23, 31, 11.89, 7)
        f.flag(s * 11.52, 8.32, 43.25, 2.3, 6.1)
        for k in range(6):
            a = 0.35 + k * 0.128
            x, d = s * 42 * cos(tau / 4 - a), 42 * cos(a)
            f.lathe(
                x,
                d,
                [
                    (0.32, 0.56),
                    (7.7, 0.67),
                    (8.03, 0.86),
                    (9, 0.6),
                    (20, 0.52),
                    (21, 0.88),
                ],
                LIMESTONE,
            )
            f.statue(x, 21, d, 2.75, WHITE)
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
    f = Facade([-249.45, -1417.65], [-0.824, 0.566])
    f.stairs(0, 50.84, 27, 2.7, 14)
    f.arcade(0, 50.4, 2.7, 25, 8.5, 5)
    f.arcade(0, 50.4, 12.27, 25, 10, 5)
    for s in [-1, 1]:
        f.arcade(s * 31.7, 43.4, 5.4, 20.6, 11.8, 5)
    f.block(0, 25.3, 50.22, 40.4, 0.64, 2.48, WHITE)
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
    f = Facade([1023.35, -1025.92], [0.993, 0.121])
    f.arcade(4.3, 9.45, 6.03, 31.72, 7.17, 7)
    f.block(4.3, 19.52, 9.1, 34, 0.5, 1.3, WHITE)
    f.block(-19, 4.44, 9.2, 34, 0.52, 1.04, WHITE)
    f.lathe(
        24,
        -8,
        [(28.2, 5.14), (30.64, 5.12), (33, 4.47), (34.77, 3), (35.68, 0.64), (35.7, 0)],
        0x92A49D,
        20,
    )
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
