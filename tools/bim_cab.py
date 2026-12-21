# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fahrerplätze, Bedientafeln, Leuchtmelder und Instrumente der Wiener Bim."""

import math
from math import cos, sin

from bim_mesh import (
    AMBER,
    BLACK,
    CHROME,
    GRAPHITE,
    JOINT,
    LIT,
    REV_Z,
    RUBBER,
    STEEL,
    TINT,
    Mesh,
    X,
    Y,
    Z,
    add,
    cross,
    mirrors,
    mul,
    plane,
)

CREAM = 0xD4D0BC
INK = 0x1D2329
SNOW = 0xD8DEE0
GOLD = 0xEFAD38
FROST = LIT | 0x9FD5D9
LIME = LIT | 0x6CE588
PILOT = LIT | 0x91E578
CAP = 0x286AC9
CHERRY = 0xB41E24


def cabin(m, t):
    x, y, z = t.eye
    width = t.width - 0.112
    floor, ceiling, rear = y - 1.284, t.roof - 0.207, z + 0.752
    panel = 0x788377 if t.old else 0xD7CEBB if t.ulf else 0x6A7077
    side = 0x738077 if t.old else 0x9F9C91 if t.ulf else 0x4C535D
    shelf = y - 0.578
    visor = y + (0.373 if t.old else 0.448)
    # Fußraum, Deckenhimmel, Trennwand mit Sichtfenster zum Fahrgastraum.
    m.box((0, floor, rear / 2), (2 * width, 0.083, rear), RUBBER)
    m.box((0, ceiling, rear / 2), (2 * width, 0.092, rear), panel)
    m.box((0, (floor + ceiling) / 2, rear), (2 * width, ceiling - floor, 0.09), side)
    m.rect((0.29, y - 0.13, rear - 0.056), X, Y, 1.08, 0.91, RUBBER, 0.061)
    m.rect((0.29, y - 0.13, rear - 0.066), X, Y, 1.026, 0.85, TINT, 0.053)
    m.rect((0.29, y + 0.219, rear - 0.074), X, Y, 0.993, 0.047, 0x829193)
    for dx in (-0.02, 0.58):
        m.rect((dx, y - 0.134, rear - 0.077), X, Y, 0.026, 0.833, 0xB49D62)
    for dx in (-0.286, 0.879):
        m.box((dx, y - 0.24, rear - 0.065), (0.029, 1.92, 0.026), GRAPHITE)
    m.tube((0.922, y - 0.497, rear - 0.112), (0.922, y - 0.212, rear - 0.112), 0.023, CHROME)
    m.box((x, y - 0.578, z + 0.334), (0.49, 0.59, 0.133), 0x293241)
    m.box((x, y - 0.209, z + 0.334), (0.321, 0.184, 0.146), 0x363D45)
    m.box((x, y - 0.814, z), (0.466, 0.13, 0.61), 0x2C3441)
    m.box((x, y - 1.03, z), (0.17, 0.5, 0.228), GRAPHITE)
    for shift in (-0.39, 0.39):
        m.box((x + shift, ceiling - 0.064, z), (0.124, 0.044, 1.083), JOINT)
        m.rect((x + shift, ceiling - 0.091, z), X, Z, 0.086, 1.014, LIT | 0xBDBB9C)
    m.box((0, (shelf + floor) / 2, 0.313), (2 * width, shelf - floor, 0.284), JOINT)
    m.box((0, shelf - 0.145, 0.494), (2 * width, 0.079, 0.812), side)
    m.box((0, shelf, 0.319), (2 * width, 0.032, 0.377), side)
    m.box((0, (ceiling + visor) / 2, 0.354), (2 * width, ceiling - visor, 0.252), panel)
    m.box((0, visor, 0.362), (2 * width, 0.061, 0.142), RUBBER)
    m.box((0, visor - 0.023, 0.405), (1.744, 0.026, 0.026), GRAPHITE)
    for s in (-1, 1):
        m.box((s * width, (shelf + floor) / 2, rear / 2), (0.086, shelf - floor, rear), side)
        m.box((s * width, shelf, rear / 2), (0.211, 0.075, rear), panel)
        m.box((s * width, shelf + 0.043, rear / 2), (0.13, 0.027, rear), RUBBER)
        m.box((s * width, (ceiling + visor) / 2, rear / 2), (0.093, ceiling - visor, rear), side)
        for dz in (z - 0.415, z + 0.395):
            m.box((s * width, (shelf + visor) / 2, dz), (0.052, visor - shelf, 0.084), RUBBER)
            m.box((s * (width - 0.029), (shelf + visor) / 2, dz), (0.018, visor - shelf, 0.052), side)
        # A-Säule im Winkel der Frontscheibe, mit Dichtlippe und Innenverkleidung.
        tilt = 0.045 if t.old else 0.155
        post = (0, cos(tilt), sin(tilt))
        axes = (X, post, cross(X, post))
        p = (s * (0.868 if t.old else 0.913), (visor + shelf) / 2, 0.243)
        m.box(p, (0.155, visor - shelf + 0.112, 0.176), RUBBER, axes)
        m.box(add(p, (0, 0, 0.071)), (0.11, visor - shelf + 0.1, 0.071), panel, axes)
        m.box(add(p, (s * 0.042, 0, 0.105)), (0.011, visor - shelf + 0.1, 0.012), side, axes)
        for height in (0.31, -0.34):
            m.disc(add(p, (0, height, 0.113 + height * tilt)), X, post, 0.009, GRAPHITE, 8)
        m.box((s * 0.631, visor + 0.102, 0.486), (0.319, 0.109, 0.023), JOINT)
        for i in range(5):
            m.rect((s * 0.631, visor + 0.066 + 0.018 * i, 0.50), X, Y, 0.286, 0.008, 0x858583)
    m.rect((x, visor + 0.101, 0.493), X, Y, 0.274, 0.087, INK, 0.012)
    m.text((x, visor + 0.101, 0.499), X, Y, 0.165, 0.052, t.number, SNOW)
    if t.old:
        m.tube((0, shelf, 0.221), (0, visor, 0.256), 0.011, CHROME)
    mirrors(m, t)
    # Ruhestellung seitlich im Blickfeld, oberhalb der Konsole.
    y0 = shelf - 0.037
    for dx in (-0.017, 0.017):
        m.tube((-0.088 + dx, y0, 0.164), (0.627 + dx, y - 0.313, 0.185), 0.009, INK)
    m.tube((0.407, y - 0.491, 0.182), (0.749, y - 0.113, 0.213), 0.014, BLACK)
    m.tube((0.577, y - 0.331, 0.199), (0.661, y - 0.254, 0.206), 0.022, JOINT)
    # Fahr- und Bremshebel an der linken Armlehne.
    sx, sy, sz = x - 0.406, y - 0.488, z - 0.383
    m.box((sx, sy - 0.188, sz + 0.164), (0.182, 0.15, 0.69), INK)
    m.box((sx, sy - 0.101, sz + 0.267), (0.163, 0.07, 0.372), 0x353B41)
    for i in range(4):
        m.tube(
            (sx, sy - 0.114 + i * 0.017, sz),
            (sx, sy - 0.099 + i * 0.017, sz),
            0.069 - i * 0.011,
            JOINT,
            12,
            True,
        )
    m.tube((sx, sy - 0.054, sz), (sx, sy + 0.079, sz - 0.044), 0.015, STEEL)
    m.tube((sx, sy + 0.065, sz - 0.04), (sx, sy + 0.117, sz - 0.049), 0.041, BLACK, 12, True)
    m.disc((sx, sy + 0.119, sz - 0.049), X, REV_Z, 0.03, GRAPHITE)
    for dx in (-0.154, 0.154):
        m.box((x + dx, floor + 0.09, z - 0.39), (0.15, 0.024, 0.218), GRAPHITE)
    # Bedienfeld am rechten Sitzarm.
    m.box((x + 0.369, y - 0.665, z - 0.079), (0.183, 0.168, 0.528), INK)
    m.rect((x + 0.369, y - 0.579, z - 0.227), X, REV_Z, 0.154, 0.203, STEEL, 0.013)
    for i, c in enumerate([GOLD, CHERRY, CAP, PILOT, 0x226495, 0xB64F32]):
        p = (x + 0.336 + 0.065 * (i % 2), y - 0.573, z - 0.289 + 0.06 * (i // 2))
        m.disc(p, X, REV_Z, 0.026, RUBBER)
        m.disc(add(p, (0, 0.004, 0)), X, REV_Z, 0.019, c)


class Panel:
    """Lokale Arbeitsfläche. Die positive Tiefe steht zum Fahrer vor."""

    def __init__(self, m, p, angle, tilt, width, height, finish):
        self.m = m
        self.u = (cos(angle), 0, sin(angle))
        self.v = (-sin(angle) * sin(tilt), cos(tilt), cos(angle) * sin(tilt))
        self.n = cross(self.u, self.v)
        self.axes = (self.u, self.v, self.n)
        self.xy = plane(p, self.u, self.v)
        m.box(self.at(0, 0, -0.074), (width, height, 0.145), finish, self.axes)
        self.plate(0, 0, 0, width - 0.006, height - 0.006, finish, 0.009)
        m.box(self.at(0, height / 2, -0.019), (width + 0.004, 0.021, 0.131), finish, self.axes)
        m.tube(
            self.at(-width / 2, height / 2, 0.046), self.at(width / 2, height / 2, 0.046), 0.013, INK, 8, True
        )
        m.box(self.at(0, -height / 2, -0.059), (width, 0.028, 0.14), INK, self.axes)
        for h in [-1, 1]:
            for s in [-1, 1]:
                a, b = s * (width / 2 - 0.014), h * (height / 2 - 0.014)
                self.disc(a, b, 0.006, 0.006, STEEL)
                self.plate(a, b, 0.008, 0.008, 0.0018, BLACK)

    def at(self, x, y, d):
        return add(self.xy(x, y), mul(self.n, d))

    def plate(self, x, y, d, w, h, color, r=0.0):
        self.m.rect(self.at(x, y, d), self.u, self.v, w, h, color, r)

    def label(self, x, y, d, w, h, label, color):
        self.m.text(self.at(x, y, d), self.u, self.v, w, h, label, color)

    def disc(self, x, y, d, r, c, n=12):
        self.m.disc(self.at(x, y, d), self.u, self.v, r, c, n)

    def key(self, x, y, c, r=0.015, caption=None):
        self.disc(x, y, 0.005, r + 0.006, INK)
        self.m.tube(self.at(x, y, 0.006), self.at(x, y, 0.015), r + 0.002, GRAPHITE, 10)
        self.disc(x, y, 0.015, r + 0.002, BLACK)
        self.disc(x, y, 0.017, r, c)
        if caption:
            self.plate(x, y + 0.031, 0.004, 0.046, 0.014, INK, 0.002)
            self.label(x, y + 0.031, 0.006, 0.037, 0.008, caption, 0xE2DFCF)

    def mushroom(self, x, y):
        self.disc(x, y, 0.008, 0.034, GOLD, 16)
        self.m.tube(self.at(x, y, 0.009), self.at(x, y, 0.032), 0.019, GRAPHITE, 12)
        self.m.tube(self.at(x, y, 0.029), self.at(x, y, 0.046), 0.027, CHERRY, 16, True)
        self.disc(x, y, 0.047, 0.021, 0xE9372F, 16)
        self.label(x, y, 0.049, 0.034, 0.01, "STOP", SNOW)

    def speedometer(self, t, cx, cy, radius, digital):
        ivory = 0xEEE9D4
        if not digital:
            self.plate(cx, cy, 0.006, radius * 2 + 0.023, radius * 2 + 0.023, INK, 0.013)
            self.disc(cx, cy, 0.009, radius + 0.007, STEEL, 36)
            self.disc(cx, cy, 0.011, radius + 0.003, 0x080E13, 36)
        pointer = Mesh()

        def xy(theta, r):
            return cx + r * cos(theta), cy + r * sin(theta)

        for i in range(41):
            theta = math.radians(217 - 6.35 * i)
            a, b = xy(theta, radius * 0.883)
            orientation = add(mul(self.u, cos(theta)), mul(self.v, sin(theta)))
            tick = (LIT | 0xCF3736) if i > 30 else (FROST if digital else ivory)
            self.m.rect(
                self.at(a, b, 0.016),
                orientation,
                cross(orientation, self.n),
                0.012 if i % 5 == 0 else 0.006,
                0.0028 if i % 5 == 0 else 0.0014,
                tick,
            )
            if i % 5 == 0:
                x, y = xy(theta, radius * 0.688)
                self.label(x, y, 0.018, 0.012 if i == 0 else 0.018, 0.011, str(2 * i), tick)
        self.label(cx, cy - 0.049, 0.017, 0.041, 0.013, "KM/H", SNOW)
        pivot = self.at(cx, cy, 0.022)
        angle = math.radians(217)
        tip = self.at(*xy(angle, radius * 0.866), 0.022)
        root = self.at(*xy(angle, radius * 0.496 if digital else 0.0), 0.022)
        right = add(mul(self.u, -sin(angle)), mul(self.v, cos(angle)))
        a, b = [add(root, mul(right, sign * 0.005)) for sign in (-1, 1)]
        pointer.tri(a, b, tip, AMBER if not digital else LIME)
        if not digital:
            self.disc(cx, cy, 0.026, 0.011, STEEL)
            self.disc(cx, cy, 0.028, 0.007, RUBBER)
        return {
            "axis": self.n,
            "pivot": pivot,
            "radians_per_kmh": math.radians(-3.175),
            "pointer": pointer.save(t.code + "-nadel"),
        }

    def digital(self, t, cx, cy, w):
        # Auch eine ausgeschaltete Ziffer behält alle Segmente für die Bewegungsvektoren.
        digits = []
        for digit, bits in enumerate([0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]):
            m = Mesh()
            for i, (dx, dy) in enumerate([(0, 2), (1, 1), (1, -1), (0, -2), (-1, -1), (-1, 1), (0, 0)]):
                p = self.at(cx + w * (dx * 0.5 - 0.69), cy + w * dy * 0.5, 0.034)
                a, b = (self.v, self.u) if dx else (self.u, self.v)
                m.rect(p, a, b, w * 0.858, w * 0.18, LIT | 0xBAE8DF if bits & 1 << i else 0x213437)
            digits.append(m.save(f"{t.code}-tacho-{digit}"))
        return {"digits": digits, "step": mul(self.u, 1.38 * w)}

    def route_display(self, x, y, w, h):
        self.plate(x, y, 0.005, w, h, BLACK, 0.012)
        self.plate(x, y, 0.01, w - 0.024, h - 0.024, 0x18272C)
        self.plate(x, y + h * 0.251, 0.013, w - 0.027, h * 0.223, 0x345361)
        self.label(x, y + h * 0.251, 0.017, w * 0.81, h * 0.099, "1 PRATER HAUPTALLEE", FROST)
        self.label(x - w * 0.179, y + h * 0.034, 0.017, w * 0.37, h * 0.091, "LINIE 1", SNOW)
        for i in range(5):
            self.plate(
                x + w * (i - 2) * 0.173,
                y - h * 0.20,
                0.015,
                w * 0.147,
                h * 0.157,
                [0x963735, 0x3E7551, 0x376493, 0x536060, 0x36445A][i],
            )
            self.label(x + w * (i - 2) * 0.173, y - h * 0.20, 0.017, w * 0.072, h * 0.076, str(i + 1), SNOW)


def cab(t):
    m = Mesh()
    cabin(m, t)
    x, y, z = t.eye
    lamp = Mesh()
    instruments = {}
    flex = not (t.old or t.ulf)
    pale = t.code == "ulf-b"
    finish = 0x667970 if t.old else CREAM if pale else 0x333943 if flex else 0x464E52
    a = 0.213 if flex else 0.16 if t.ulf else 0.083
    tilt = -0.435 if flex else -0.565
    center = (x, y - 0.446, z - 0.761)
    width = 0.351 if flex else 0.578
    height = 0.268 if t.old else 0.295
    mid = Panel(m, center, 0, tilt, width, height, finish)
    wings = []
    for side in (-1, 1):
        w = 0.452 if flex else 0.352
        shift = (side * (width / 2 + w / 2 * cos(a)), 0, w / 2 * sin(a))
        wings.append(Panel(m, add(center, shift), side * a, tilt, w, height, finish))
    left, right = wings
    if t.old:
        instruments["dial"] = mid.speedometer(t, 0, 0.003, 0.099, False)
        for side in (-1, 1):
            cx = side * 0.193
            for i in range(7):
                mid.plate(cx, 0.089 - i * 0.028, 0.005, 0.111, 0.023, INK, 0.002)
                mid.plate(
                    cx - 0.04,
                    0.088 - i * 0.028,
                    0.008,
                    0.021,
                    0.013,
                    [0x71322E, 0x463822, PILOT, 0x77201C, 0x345047, GOLD, 0x3E4F48][(i + side) % 7],
                )
                mid.label(
                    cx + 0.012,
                    0.088 - i * 0.028,
                    0.01,
                    0.063,
                    0.008,
                    (
                        ["NETZ", "BREMSE", "FUNK", "LICHT", "ANTRIEB", "SCHIENE", "SAND"]
                        if side < 0
                        else ["TÜR 1", "TÜR 2", "TÜR 3", "TÜR 4", "WAGEN", "RUF", "HALT"]
                    )[i],
                    SNOW,
                )
        for i, c in enumerate([GOLD, CAP, CHERRY, SNOW, SNOW, 0x328758]):
            left.key(
                -0.108 + (i % 3) * 0.075,
                0.064 - (i // 3) * 0.088,
                c,
                caption=["FUNK", "ANS.", "GONG", "SAND", "WEICHE", "HEIZ."][i],
            )
        left.plate(0.106, 0, 0.006, 0.078, 0.19, INK, 0.009)
        for i in range(9):
            left.plate(0.106, 0.066 - i * 0.016, 0.01, 0.059, 0.006, GRAPHITE)
        left.label(-0.061, -0.092, 0.007, 0.155, 0.018, "E2   " + t.number, SNOW)
    elif t.ulf:
        left.route_display(-0.006, 0.013, 0.284, 0.164)
        for i in range(5):
            left.key(-0.116 + i * 0.054, -0.097, [CAP, JOINT, SNOW, SNOW, CHERRY][i], 0.012)
        if pale:
            mid.plate(0, 0.01, 0.008, 0.227, 0.188, INK, 0.014)
            mid.plate(0, 0.01, 0.011, 0.201, 0.169, 0x16292F)
            instruments["digital"] = mid.digital(t, 0, 0.016, 0.045)
            mid.label(0, -0.057, 0.017, 0.061, 0.016, "KM/H", SNOW)
            for s in (-1, 1):
                for i in range(6):
                    mid.key(
                        s * (0.154 + i % 3 * 0.052),
                        0.061 - i // 3 * 0.071,
                        [CHERRY, AMBER, SNOW, CAP, JOINT, PILOT][i],
                        0.014,
                    )
        else:
            instruments["dial"] = mid.speedometer(t, -0.129, 0.018, 0.093, False)
            mid.plate(0.118, 0.031, 0.006, 0.224, 0.151, INK, 0.012)
            mid.plate(0.096, 0.071, 0.01, 0.157, 0.041, 0x395948)
            mid.label(0.096, 0.071, 0.014, 0.134, 0.016, "1  PRATER", LIME)
            for i in range(20):
                mid.plate(0.024 + i % 10 * 0.021, 0.016 - i // 10 * 0.032, 0.017, 0.016, 0.021, 0xC3C2AD)
            for i in range(4):
                mid.key(0.036 + i * 0.051, -0.091, [GOLD, JOINT, JOINT, GOLD][i], 0.013)
    else:
        left.route_display(0.055, 0.0, 0.278, 0.243)
        for i in range(4):
            left.key(-0.143, 0.085 - i * 0.056, [PILOT, JOINT, CAP, AMBER][i])
        mid.plate(0, 0, 0.009, 0.301, 0.252, INK, 0.014)
        mid.plate(0, 0, 0.012, 0.268, 0.224, 0x162934)
        instruments["dial"] = mid.speedometer(t, 0, 0.005, 0.099, True)
        instruments["digital"] = mid.digital(t, 0, 0.004, 0.028)
        for i in range(7):
            mid.plate(
                (i - 3) * 0.033,
                -0.087,
                0.015,
                0.029,
                0.022,
                [0x55626A, 0x1C7547, 0x555962, 0x285A76, 0x536273, 0x424F5D, 0x934032][i],
            )
        right.plate(-0.113, 0.036, 0.004, 0.191, 0.167, INK, 0.008)
        right.plate(-0.113, 0.077, 0.009, 0.167, 0.051, 0x26373C)
        right.label(-0.113, 0.077, 0.012, 0.124, 0.021, "D   " + t.number, FROST)
        for i in range(12):
            cx, cy = -0.176 + i % 4 * 0.042, 0.024 - i // 4 * 0.029
            right.plate(cx, cy, 0.011, 0.036, 0.024, 0x283E46)
            right.label(cx, cy, 0.013, 0.012, 0.014, "123456789-0."[i], SNOW)
    # Türgruppe, Notbremse und beleuchtete Abfertigungsmeldung.
    right.mushroom(0.107 if t.old or t.ulf else 0.148, 0.078)
    if flex:
        positions = [(0.027, 0.073), (0.085, 0.073), (0.027, -0.004), (0.085, -0.004), (0.149, -0.004)]
    else:
        positions = [
            (-0.118, 0.069),
            (-0.052, 0.069),
            (0.011, 0.069),
            (-0.118, -0.008),
            (-0.052, -0.008),
            (0.011, -0.008),
            (0.077, -0.008),
            (0.129, -0.008),
        ]
    for i, (cx, cy) in enumerate(positions):
        c = [PILOT, AMBER, CHERRY, SNOW, CAP, JOINT, GOLD, JOINT][i]
        right.key(
            cx, cy, c if i else BLACK, caption=["TÜR", "HALT", "AUS", "AUF", "ZU", "AUTO", "RUF", "LÜFT."][i]
        )
        if i == 0:
            lamp.disc(right.at(cx, cy, 0.021), right.u, right.v, 0.014, c)
    for i, c in enumerate([CHERRY, GOLD, CAP, 0x32845D, JOINT, SNOW]):
        right.key((i - 2.5) * (0.062 if flex else 0.053), -0.091, c, 0.014)
    return dict(
        cab=m.save(t.code + "-fahrerplatz"),
        lamp=lamp.save(t.code + "-kontrolle"),
        door_open_color=LIT | 0xFF9A17,
        **instruments,
    )
