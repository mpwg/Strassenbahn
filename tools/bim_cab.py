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
    METAL,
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
        m.box(p, (0.14, visor - shelf + 0.112, 0.159), RUBBER, axes)
        # Gummiprofil, Schattennut und geschliffene Einfassung der Frontscheibe.
        for shift, depth, tone in [
            (-0.081, 0.032, 0x15191C),
            (-0.071, 0.058, 0x52575B),
            (-0.061, 0.079, 0x262F34),
        ]:
            center = add(p, (s * shift, 0, depth))
            m.tube(add(center, mul(post, -0.518)), add(center, mul(post, 0.526)), 0.012, tone, 6)

        m.box(add(p, (0, 0, 0.071)), (0.11, visor - shelf + 0.1, 0.071), panel, axes)
        m.box(add(p, (s * 0.042, 0, 0.105)), (0.011, visor - shelf + 0.1, 0.012), side, axes)
        for height in (0.31, -0.34):
            pos = add(p, (0, height, 0.113 + height * tilt))
            m.disc(pos, X, post, 0.009, STEEL, 10)
            m.rect(add(pos, (0, 0, 0.002)), X, post, 0.012, 0.002, BLACK)
        if s == 1:
            # Kleine Prüfplakette mit Wagennummer am rechten Holm.
            pos = add(p, (0, -0.179, 0.116 - 0.179 * tilt))
            m.rect(pos, X, post, 0.079, 0.102, 0x343B40, 0.006)
            m.rect(add(pos, (0, 0, 0.002)), X, post, 0.068, 0.091, 0xD5D1BA, 0.004)
            m.rect(add(pos, (0, 0.026, 0.008)), X, post, 0.061, 0.021, 0x932B26)
            m.text(add(pos, (0, 0.025, 0.01)), X, post, 0.045, 0.013, t.code.upper(), 0xEEEEEA)
            m.text(add(pos, (0, -0.006, 0.005)), X, post, 0.054, 0.021, t.number, 0x282E33)
            for i in range(9):
                m.rect(
                    add(pos, (i * 0.006 - 0.025, -0.03, 0.004)),
                    X,
                    post,
                    0.002 + 0.001 * (i % 3),
                    0.011,
                    0x22262A,
                )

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
    # Das Wischblatt sitzt an zwei kurzen, gelenkigen Federbügeln.
    m.tube((0.363, y - 0.543, 0.179), (0.754, y - 0.108, 0.215), 0.009, BLACK)
    m.tube((0.576, y - 0.33, 0.199), (0.656, y - 0.251, 0.206), 0.018, JOINT)
    m.disc((0.622, y - 0.301, 0.229), X, Y, 0.009, STEEL)
    for dx in (-0.101, 0.091):
        m.tube((0.615, y - 0.303, 0.21), (0.615 + dx, y - 0.301 + dx, 0.223), 0.006, GRAPHITE)
        m.tube(
            (0.615 + dx, y - 0.301 + dx, 0.223),
            (0.615 + dx * 1.38, y - 0.301 + dx * 1.52, 0.191 + dx * 0.06),
            0.005,
            BLACK,
        )
    m.tube((0.016, y - 0.572, 0.162), (0.626, y - 0.319, 0.206), 0.004, 0x606468)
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
                self.disc(a, b, 0.004, 0.008, JOINT, 10)
                self.disc(a, b, 0.006, 0.006, STEEL, 8)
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
        # Abgesetzte Druckknöpfe mit dunkler Vertiefung und verchromtem Ring.
        self.disc(x + 0.001, y - 0.003, 0.002, r + 0.009, 0x20262B, 10)
        self.m.tube(self.at(x, y, 0.003), self.at(x, y, 0.01), r + 0.005, 0x696F73 | METAL, 10)
        self.disc(x, y, 0.01, r + 0.005, 0x080B0E, 12)
        self.m.tube(self.at(x, y, 0.011), self.at(x, y, 0.017), r, 0x293237, 8)
        self.disc(x, y, 0.017, r, c, 12)
        if c != BLACK:
            self.plate(x - 0.002, y + r * 0.694, 0.018, r * 0.732, 0.0017, 0xC5C6B9)
            self.disc(x - r * 0.553, y + r * 0.439, 0.019, r * 0.12, 0xEEEEE8, 6)
        if caption:
            self.plate(x, y + 0.031, 0.004, 0.046, 0.014, INK, 0.002)
            self.label(x, y + 0.031, 0.006, 0.037, 0.008, caption, 0xE2DFCF)

    def rotary(self, x, y, angle):
        self.disc(x, y, 0.004, 0.025, 0x1B2124)
        self.disc(x, y, 0.006, 0.023, STEEL)
        self.m.tube(self.at(x, y, 0.006), self.at(x, y, 0.022), 0.019, INK, 12)
        self.disc(x, y, 0.022, 0.019, BLACK)
        up = add(mul(self.v, cos(angle)), mul(self.u, sin(angle)))
        side = cross(up, self.n)
        self.m.box(self.at(x, y, 0.029), (0.013, 0.039, 0.014), 0x32383C, (side, up, self.n))
        self.m.rect(add(self.at(x, y, 0.037), mul(up, 0.012)), side, up, 0.003, 0.011, SNOW)
        for a in [-0.69, 0, 0.69]:
            self.plate(x + 0.029 * sin(a), y + 0.029 * cos(a), 0.004, 0.003, 0.005, 0xF5D391)

    def mushroom(self, x, y):
        self.disc(x, y, 0.004, 0.038, BLACK, 16)
        self.disc(x, y, 0.008, 0.034, GOLD, 16)
        self.m.tube(self.at(x, y, 0.009), self.at(x, y, 0.032), 0.019, GRAPHITE, 12)
        self.m.tube(self.at(x, y, 0.029), self.at(x, y, 0.046), 0.027, CHERRY, 16, True)
        self.disc(x, y, 0.0465, 0.025, 0x8B1715, 16)
        self.disc(x, y, 0.047, 0.021, 0xE9372F, 16)
        self.plate(x, y + 0.014, 0.049, 0.015, 0.0021, 0xF49176)
        self.label(x, y, 0.049, 0.034, 0.01, "STOP", SNOW)

    def speedometer(self, t, cx, cy, radius, digital):
        ivory = 0xEEE9D4
        if not digital:
            self.plate(cx, cy, 0.006, radius * 2 + 0.023, radius * 2 + 0.023, INK, 0.013)
            self.m.tube(self.at(cx, cy, 0.006), self.at(cx, cy, 0.011), radius + 0.006, GRAPHITE, 36)
            self.disc(cx, cy, 0.009, radius + 0.007, STEEL, 36)
            self.disc(cx - 0.001, cy + 0.001, 0.01, radius + 0.005, 0x6E787D, 36)
            self.disc(cx, cy, 0.011, radius + 0.003, 0x080E13, 36)
            for dx in (-1, 1):
                for dy in (-1, 1):
                    x, y = cx + dx * radius * 0.953, cy + dy * radius * 0.946
                    self.disc(x, y, 0.008, 0.004, STEEL, 6)
                    self.plate(x, y, 0.009, 0.006, 0.0015, BLACK)
            self.plate(cx, cy - 0.025, 0.014, 0.056, 0.017, 0x27343A, 0.003)
            self.label(cx, cy - 0.025, 0.015, 0.04, 0.011, "KM/H", 0xDFE5CC)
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
        if digital:
            self.label(cx, cy - 0.049, 0.017, 0.041, 0.013, "KM/H", SNOW)
        pivot = self.at(cx, cy, 0.022)
        angle = math.radians(217)
        tip = self.at(*xy(angle, radius * 0.866), 0.022)
        root = self.at(*xy(angle, radius * 0.496 if digital else 0.0), 0.022)
        right = add(mul(self.u, -sin(angle)), mul(self.v, cos(angle)))
        a, b = [add(root, mul(right, sign * 0.005)) for sign in (-1, 1)]
        pointer.tri(a, b, tip, AMBER if not digital else LIME)
        if not digital:
            pointer.tri(a, b, self.at(*xy(angle, -0.026), 0.022), 0xC13420)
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
        self.plate(x, y, 0.002, w + 0.009, h + 0.009, 0x586165, 0.015)
        self.plate(x, y, 0.005, w, h, BLACK, 0.012)
        for dx in [-1, 1]:
            for dy in [-1, 1]:
                self.disc(x + dx * (w * 0.5 - 0.007), y + dy * (h * 0.5 - 0.007), 0.009, 0.003, STEEL, 6)
        self.plate(x, y, 0.01, w - 0.024, h - 0.024, 0x18272C)
        self.plate(x, y + h * 0.251, 0.013, w - 0.027, h * 0.223, 0x345361)
        self.label(x, y + h * 0.251, 0.017, w * 0.81, h * 0.099, "1 PRATER HAUPTALLEE", FROST)
        self.label(x - w * 0.204, y + h * 0.055, 0.017, w * 0.302, h * 0.076, "LINIE 1", SNOW)
        self.label(x + w * 0.201, y + h * 0.055, 0.017, w * 0.238, h * 0.076, "FUNK", FROST)
        self.plate(x, y - h * 0.031, 0.016, w * 0.812, 0.002, 0x688D93)
        self.plate(x, y - h * 0.323, 0.016, w * 0.818, 0.006, 0x2F4852)
        for i in range(3):
            self.plate(
                x + w * (0.322 + i * 0.023),
                y + h * (0.029 + i * 0.013),
                0.018,
                w * 0.013,
                h * (0.035 + i * 0.025),
                0x81CB8C,
            )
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
        for i in range(4):
            lamp.rect(mid.at(0.153, 0.088 - i * 0.028, 0.012), mid.u, mid.v, 0.022, 0.014, 0x255032)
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
        # Türfestmelder in der unteren Reihe des Leitstellenmonitors.
        for i in range(len(t.doors)):
            lamp.rect(left.at(-0.105 + 0.030 * i, -0.041, 0.018), left.u, left.v, 0.021, 0.005, PILOT)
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
                x, y = 0.024 + i % 10 * 0.021, 0.016 - i // 10 * 0.032
                mid.plate(x, y, 0.017, 0.016, 0.021, 0xC3C2AD if i < 10 else 0x556874)
                mid.label(x, y, 0.019, 0.009, 0.012, "1234567890ABCDEFGHIJ"[i], INK if i < 10 else SNOW)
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
        for i in range(6):
            lamp.rect(mid.at((i - 2.5) * 0.032, -0.087, 0.018), mid.u, mid.v, 0.022, 0.014, PILOT)
        for i in range(6):
            mid.plate(
                (i - 2.5) * 0.032,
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
        cx = (i - 2.5) * (0.062 if flex else 0.053)
        if i in (3, 4):
            right.rotary(cx, -0.086, -0.66 if i == 3 else 0.07)
        else:
            right.key(cx, -0.086, c, 0.014)
    return dict(
        cab=m.save(t.code + "-fahrerplatz"),
        lamp=lamp.save(t.code + "-kontrolle"),
        door_open_color=LIT | 0xFF9A17,
        **instruments,
    )
