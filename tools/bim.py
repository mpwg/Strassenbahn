# SPDX-License-Identifier: AGPL-3.0-or-later
"""Erzeugt die eigenständigen Bim-Modelle. Benötigt nur Python und die Paketschrift."""
import json
import math
import struct
from dataclasses import dataclass
from math import cos, sin, pi
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
BIM = ASSETS / "bim"
FONT = json.loads((ASSETS / "haus/schrift.json").read_text())
VERTEX = struct.Struct("<6fI2f")
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
REV_X, REV_Z = (-1, 0, 0), (0, 0, -1)

PAINT, METAL, GLASS, LIT = 9 << 24, 10 << 24, 4 << 24, 1 << 24
BLACK, RUBBER, JOINT, GRAPHITE = 0x141820, 0x242931, 0x373D42, 0x50565C
STEEL, CHROME = 0x7C8488 | METAL, 0xBAC4C4 | METAL
WHITE, IVORY, GREY = 0xF5F5EF | PAINT, 0xEFECE1 | PAINT, 0xB8BDC1 | PAINT
RED, BRIGHT = 0xBD1E27 | PAINT, 0xE43027 | PAINT
LIGHT, TAIL, AMBER = LIT | 0xFFF7D3, LIT | 0xF12615, LIT | 0xFC921C
PANE, TINT = GLASS | 0x273A42, GLASS | 0x152432


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, k):
    return tuple(v * k for v in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y*w-z*v, z*u-x*w, x*v-y*u)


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
            uv = (z if abs(normal[0]) > .7 else x, y if abs(normal[1]) < .7 else z)
            self.data.extend(VERTEX.pack(x, y, z, *normal, color, *uv))

    def quad(self, a, b, c, d, color):
        self.tri(a, b, c, color)
        self.tri(c, d, a, color)

    def fan(self, points, color):
        for a, b in zip(points[1:], points[2:]):
            self.tri(points[0], a, b, color)

    def strip(self, a, b, color):
        for p, q, r, s in zip(a, a[1:], b, b[1:]):
            self.quad(p, q, s, r, color)

    def box(self, p, size, color, axes=(X, Y, Z)):
        a, b, c = [mul(axis, extent / 2) for axis, extent in zip(axes, size)]
        for d in (-1, 1):
            for u, v, w in [(a, b, c), (b, c, a), (c, a, b)]:
                self.rect(add(p, mul(w, d)), u, mul(v, d), 2, 2, color)

    def rect(self, p, u, v, w, h, color, radius=0.):
        xy = plane(p, u, v)
        a, b = w/2, h/2
        if radius == 0:
            self.quad(xy(-a, -b), xy(a, -b), xy(a, b), xy(-a, b), color)
        else:
            points = []
            for j, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
                for i in range(3):
                    t = j*pi/2 + i*pi/4
                    points.append(xy(sx*(a-radius)+radius*cos(t), sy*(b-radius)+radius*sin(t)))
            self.fan(points, color)

    def disc(self, p, u, v, radius, color, n=12):
        xy = plane(p, u, v)
        self.fan([xy(radius*cos(i*2*pi/n), radius*sin(i*2*pi/n)) for i in range(n)], color)

    def tube(self, a, b, radius, color, n=6, caps=False):
        axis = unit(sub(b, a))
        u = unit(cross(X if abs(axis[0]) < .8 else Z, axis))
        v = cross(axis, u)
        circle = [add(mul(u, radius*cos(i*2*pi/n)), mul(v, radius*sin(i*2*pi/n))) for i in range(n)]
        ca, cb = [[add(p, c) for c in circle] for p in (a, b)]
        self.strip(ca+ca[:1], cb+cb[:1], color)
        if caps:
            self.fan(ca[::-1], color)
            self.fan(cb, color)

    def text(self, p, u, v, w, h, label, color):
        # Zusammenhängende Pixel als ein Rechteck.
        du, dv = w/(len(label)*6-1), h/7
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
                    x, y = (k*6+i)*du-w/2, h/2-first*dv
                    low = h/2-j*dv
                    self.quad(xy(x, low), xy(x+du, low), xy(x+du, y), xy(x, y), color)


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
        return .615 if self.old else .65

    @property
    def sill(self):
        return .385 if self.old else .252 if self.ulf else .27

    @property
    def red(self):
        return RED if self.old else BRIGHT

    @property
    def top(self):
        return IVORY if self.old else GREY if self.ulf else WHITE


def fleet():
    yield Type("e2", "4077", 32.1,
               [(0, 9.10, 3.14, 9.55), (10., 18.59, 9.55, 15.92),
                (19.61, 32.1, 22.52, 29.36)],
               [3.14, 9.55, 15.92, 22.52, 29.36],
               [1.71, 7.24, 12.41, 17.12, 21.26, 25.86, 30.41], (-.115, 2.26, 1.30))
    for code, number, length, count in [("ulf-a", "32", 24.2, 4), ("ulf-b", "671", 35.3, 6)]:
        first = round((length - 5.63*(count-1))/2, 3)
        pivots = [round(first + 5.63*i, 3) for i in range(count)]
        limits = [0] + pivots + [length]
        parts = [(round(a+.577, 3) if a else 0, round(b-.577, 3) if b < length else b, a, b)
                 for a, b in zip(limits, limits[1:])]
        doors = [2.28] + [round(a+2.55, 3) for a in pivots[:-1]] + [round(length-2.27, 3)]
        yield Type(code, number, length, parts, pivots, doors,
                   (0., 1.89, 1.45) if count == 4 else (-.045, 1.92, 1.46))
    yield Type("flexity", "325", 34.,
               [(0, 7.78, 3.9, 8.16), (8.54, 13.95, 8.16, 14.33),
                (14.71, 19.29, 14.33, 19.67), (20.05, 25.46, 19.67, 25.84),
                (26.22, 34., 25.84, 30.1)],
               [3.9, 17., 30.1], [2.07, 9.75, 12.72, 21.28, 24.25, 31.93], (0., 1.97, 1.50))


def bogie(t):
    m = Mesh()
    radius = .345 if t.old else .34 if t.ulf else .30
    y = .055 + radius
    for z in ([0] if t.ulf else [-.9, .9]):
        if not t.ulf:
            m.tube((-.83, y, z), (.83, y, z), .093, JOINT)
        for side in (-1, 1):
            # Die voneinander unabhängigen ULF-Räder haben keine durchgehende Achse.
            for x1, x2, r, color in [(.663, .773, radius, STEEL), (.642, .665, radius+.019, GRAPHITE),
                                     (.775, .795, radius-.055, JOINT), (.794, .845, .116, STEEL)]:
                m.tube((side*x1, y, z), (side*x2, y, z), r, color, 12, True)
            m.box((side*.905, y, z), (.117, .2, .38), GRAPHITE)
    if not t.ulf:
        for sign in (-1, 1):
            m.box((sign*.87, y+.1, 0), (.17, .18, 2.26), JOINT)
            m.box((sign*.72, .139, 0), (.13, .089, .93), GRAPHITE)
    return m.save(t.code+"-fahrwerk")


def connection(t, coupler):
    m = Mesh()
    if coupler:
        m.box((0, .56, .5), (.144, .14, 1.), JOINT)
        m.box((0, .56, .5), (.24, .24, .18), GRAPHITE)
        for x in (-.16, .16):
            m.tube((x, .7, .011), (x, .48, .5), .023, RUBBER)
            m.tube((x, .48, .5), (x, .7, .989), .023, RUBBER)
        return m.save("e2-kupplung")
    bottom, top = (.55, 3.) if t.old else (.20, t.roof-.065)
    # Der ULF hat ein breites silbernes Portal zwischen zwei schmalen Bälgen.
    n = 4 if t.ulf else 18
    spans = [(0., .14), (.86, 1.)] if t.ulf else [(0., 1.)]
    for start, end in spans:
        prev = None
        for i in range(n+1):
            z = start+(end-start)*i/n
            x = t.width-(.082 if i % 2 == 0 else .024)
            h = top-(.05 if i % 2 == 0 else 0)
            arc = [(-x, bottom, z), (-x, h-.12, z), (-x+.1, h, z),
                   (x-.1, h, z), (x, h-.12, z), (x, bottom, z)]
            if prev:
                m.strip(prev, arc, RUBBER if i % 2 else GRAPHITE)
            prev = arc
    if t.ulf:
        m.box((0, 1.69, .50), (2.38, 2.99, .72), GREY)
        for s in (-1, 1):
            for y in (.63, .93, 2.38, 2.79):
                m.rect((1.195*s, y, .5), Z, Y, .66, .012, 0x828589)
            for y in (.51, 1.35, 2.22):
                m.rect((1.20*s, y, .5), Z, Y, .065, .14, 0xEF8318)
    return m.save(t.code+"-gelenk")


def entrance(m, t, z):
    w, half, low = t.width, t.door_half, t.sill
    h = 2.76 if t.old else 2.43
    m.rect((w-.65, (h+low)/2, z), Z, Y, half*2, h-low, 0x282E32)
    for sign in (-1, 1):
        m.box((w-.325, (h+low)/2, z+half*sign), (.65, h-low, .055), JOINT)
        m.tube((w-.37, low+.22, z+.51*sign), (w-.37, h-.01, z+.51*sign), .025,
               CHROME if t.old else 0xF1AC25)
        m.box((w+.012, (h+low)/2, z+(half+.02)*sign), (.07, h-low, .049), RUBBER)
    for i in range(3 if t.old else 1):
        depth = .215 if t.old else .65
        y = low+i*.207
        m.box((w-(i+.5)*depth, y-.044, z), (depth, .088, 2*half), GRAPHITE)
        m.box((w-i*depth, y-.013, z), (.042, .025, 2*half), 0xFFD05E)
    m.box((w-.24, h-.033, z), (.04, .026, .69), LIGHT)


def door(t):
    leaves = []
    for side in (-1, 1):
        m = Mesh()
        z = side*t.door_half/2
        width = t.door_half-.014
        a, b = t.sill+.012, 2.74 if t.old else 2.415
        m.box((.008, (a+b)/2, z), (.058, b-a, width), BLACK)
        def panel(x, left, right, w, color, radius=0.):
            m.rect((x, (left+right)/2, z), REV_Z, Y, w, right-left, color, radius)
        panel(.042, a+.016, b-.013, width-.015, t.top if not t.ulf else RUBBER)
        panel(.048, .672 if t.ulf else a+.062, t.belt if t.old else t.belt-.093, width-.053, t.red)
        if t.ulf:
            panel(.052, a+.018, .665, width-.044, JOINT)
        if t.old:
            panel(.053, 1.18, 2.624, .327, RUBBER, .08)
            panel(.059, 1.213, 2.59, .292, PANE, .07)
            panel(.054, a+.16, a+.194, .31, JOINT)
            m.box((.052, 1.56, .032*side), (.017, b-a, .04), RUBBER)
        else:
            panel(.053, t.belt, b-.047, width-.064, BLACK)
            panel(.058, t.belt+.036, b-.096, width-.118, TINT)
            m.rect((.063, 1.105, side*.09), Z, Y, .057, .32, 0xEE7A24)
        if side == 1:
            m.disc((.069, 1.178, .11), REV_Z, Y, .061, BLACK)
            m.disc((.074, 1.178, .11), REV_Z, Y, .043, 0x83C93C)
            m.disc((.078, 1.178, .11), REV_Z, Y, .025, 0xDEE7D8)
        leaves.append(m.save(t.code+("-fluegel-vorne" if side < 0 else "-fluegel-hinten")))
    return dict(leaves=leaves, lift=.06 if t.old else .097, travel=t.door_half, swing=-1.38 if t.old else 0)


def pantograph(m, t, z):
    top = t.roof
    for x in (-.34, .34):
        for dz in (-.41, .47):
            m.tube((x, top, z+dz), (x, top+.22, z+dz), .075, 0x7C4837)
            for i in range(3):
                m.box((x, top+.04+i*.059, z+dz), (.19, .026, .18), 0x684338)
        m.box((x, top+.23, z), (.09, .09, 1.24), STEEL)
    # Isolierter Grundrahmen, Unterarm mit Parallelführung, Gabel und Doppelwippe.
    base = (0, top+.304, z-.29)
    elbow = (0, 4.53, z+.65)
    m.tube((-.44, base[1], base[2]), (.44, base[1], base[2]), .087, GRAPHITE, 8, True)
    m.tube(base, elbow, .065, JOINT, 8)
    m.tube((0, top+.26, z+.038), (0, 4.47, z+.79), .023, STEEL)
    m.tube((-.245, 4.53, z+.65), (.245, 4.53, z+.65), .069, GRAPHITE, 8, True)
    for s in (-1, 1):
        m.tube((s*.19, 4.53, z+.65), (s*.265, 5.44, z-.50), .032, CHROME)
        m.tube((s*.19, 4.53, z+.68), (s*.265, 5.31, z-.56), .014, STEEL)
        m.box((s*.265, 5.488, z-.5), (.076, .105, .29), GRAPHITE)
        m.tube((s*.19, 4.53, z+.65), (-s*.19, 4.95, z+.119), .013, STEEL)
        m.tube((s*.11, top+.28, z-.14), (s*.11, top+.28, z+.5), .053, JOINT)
    for dz in (-.62, -.38):
        m.box((0, 5.565, z+dz), (1.34, .035, .066), STEEL)
        m.box((0, 5.591, z+dz), (1.36, .018, .059), RUBBER)
        for s in (-1, 1):
            m.tube((s*.65, 5.56, z+dz), (s*.91, 5.46, z+dz), .017, STEEL)
            m.tube((s*.91, 5.46, z+dz), (s*.94, 5.35, z+dz), .017, STEEL)


def roof(m, t, start, end, i):
    w, y = t.width, t.roof
    eave = y-(.34 if t.old else .22)
    edge = w-(.26 if t.old else .095)
    for s in (-1, 1):
        curve = [(w, eave), (w-.016, eave+.084), (w-.058, y-.058), (edge, y)]
        a, b = [[(s*x, h, z) for x, h in curve] for z in [start, end]]
        m.strip(a, b, t.top)
        m.box(((edge-.064)*s, y+.034, (start+end)/2), (.045, .078, end-start-.076),
              STEEL if t.old else t.top)
    center = (start+end)/2
    m.rect((0, y, center), X, REV_Z, 2*edge, end-start, 0x969899)
    if i == 0:
        pantograph(m, t, 3.59 if t.old else 1.82 if t.ulf else 4.45)
    if i or not t.ulf:
        a = start+.22 if i else (4.72 if t.old else 1.12)
        b = min(end-.21, a+3.45 if i or t.old else 3.26)
        size = b-a
        z = (a+b)/2
        m.box((0, y+.039, z), (1.59, .08, size+.09), JOINT)
        m.box((0, y+.152, z), (1.48, .18, size), STEEL if t.ulf else 0xC4C4BB)
        for sign in (-1, 1):
            m.rect((.745*sign, y+.154, z), Z, Y, size*.89, .115, JOINT)
            for j in range(7):
                m.rect((.752*sign, y+.156, z+size*(j-3)*.116), Z, Y, .026, .121, STEEL)
            m.tube((sign*.79, y+.104, start+.08), (sign*.79, y+.104, end-.08), .023, GRAPHITE)
        if t.old:
            for j in range(7):
                m.rect((0, y+.25, z+size*(j-3)*.105), X, REV_Z, 1.22, size*.056, GRAPHITE)
        else:
            for sign in (-1, 1):
                center = (sign*.336, y+.249, z)
                m.disc(center, X, REV_Z, .301, JOINT, 18)
                m.disc(add(center, (0, .009, 0)), X, REV_Z, .064, STEEL, 10)
                for j in range(8):
                    ang = j*pi/4
                    axis = (cos(ang), 0, sin(ang))
                    m.rect(add(add(center, mul(axis,.169)), (0,.018,0)), axis, cross(Y, axis),
                           .244, .017, GRAPHITE)
    if t.old and not i:
        m.box((0, 3.27, 1.52), (1.49, .212, 1.021), IVORY)
        for sign in (-1, 1):
            m.rect((sign*.749, 3.27, 1.52), Z, Y, .712, .163, JOINT)
        m.box((.659, 3.393, .546), (.427, .438, .492), IVORY)
        m.rect((.659, 3.393, .294), REV_X, Y, .355, .349, BLACK, .05)
        m.text((.659, 3.393, .288), REV_X, Y, .151, .251, "1", AMBER)
        m.rect((.879, 3.393, .546), REV_Z, Y, .34, .341, BLACK, .047)
        m.text((.885, 3.393, .546), REV_Z, Y, .145, .249, "1", AMBER)


def side(m, t, sign, a, b, number, cab=False, destination=False):
    if b-a < .001:
        return
    x = sign*t.width
    axis = mul(Z, -sign)
    z = (a+b)/2
    low = t.sill-.077
    high = t.roof-(.34 if t.old else .22)
    window = 2.71 if t.old else 2.426
    divisions = [(low, JOINT if t.ulf else t.red)]
    if t.ulf:
        divisions += [(.65, BRIGHT)]
    if not t.old:
        divisions += [(t.belt-.096, t.red if t.ulf else WHITE)]
    divisions += [(t.belt, IVORY if t.old else BLACK),
                  (window+.038, IVORY if t.old else 0x202126), (high, t.top)]
    if t.ulf:
        divisions.insert(-1, (high-.28, GREY))
    for (y, color), (end, _) in zip(divisions, divisions[1:]):
        if end > y:
            m.rect((x, (y+end)/2, z), axis, Y, b-a, end-y, color)
    if b-a < .29:
        return
    count = max(1, round((b-a)/(1.46 if t.old else 1.66)))
    span = (b-a)/count
    for i in range(count):
        c = a+(i+.5)*span
        h = window-t.belt
        cy = t.belt+h*.5
        width = span-(.085 if t.old else .037)
        for depth, delta, color, radius in [
                (.006, .0, RUBBER, .076), (.012, .032, 0x696B69 if t.old else 0x383B3D, .067),
                (.018, .078, PANE if t.old else TINT, .049)]:
            m.rect((x+sign*depth, cy, c), axis, Y, width-delta, h-delta, color, radius)
        if t.old or (t.ulf and i % 2 == 0):
            m.rect((x+sign*.026, window-.243, c), axis, Y, width-.029, .028, 0xA6ACAA)
            m.rect((x+sign*.026, window-.202, c), axis, Y, .15, .026, JOINT)
        if not cab and span > .56:
            m.rect((x+sign*.024, cy, c-span*.34), axis, Y, .016, h-.12, 0x81765A)
            m.rect((x+sign*.026, cy-h*.33, c+.05), axis, Y, span*.75, .026, 0x455058)
        if not t.ulf:
            m.rect((x+sign*.006, (low+t.belt-.11)/2, c-span*.47), axis, Y, .009,
                   t.belt-low-.159, 0x95222B)
        if span > .63:
            y = .561 if t.ulf else .759
            m.rect((x+sign*.006, y, c), axis, Y, span*.78, .019, 0x78242A if not t.ulf else BLACK)
            m.rect((x+sign*.009, y-.037, c-.19), axis, Y, .066, .027, STEEL)
    if destination:
        width = min(1.75, b-a-.062)
        cy = 2.907 if t.old else 2.566
        m.rect((x+.014, cy, z), axis, Y, width, .207, BLACK, .055)
        m.text((x+.021, cy, z), axis, Y, width*.92, .112, "1  PRATER HAUPTALLEE", AMBER)
    if cab:
        cy = 1.37 if t.old else 2.676
        m.text((x+sign*.026, cy, z), axis, Y, .314, .108, number, 0xF5F6F1)
    if t.old and b-a > 2.5:
        for i in range(5):
            m.rect((x+sign*.019, .972+i*.029, z), axis, Y, .919, .017, 0x731414)


def mirrors(m, t):
    for s in ((1,) if t.old else (-1, 1)):
        color = IVORY if t.old else JOINT
        for y in [2.562, 2.65]:
            m.tube((s*1.013, y, .492), (s*1.393, y+.062, .444), .015, color)
            m.tube((s*1.393, y+.062, .444), (s*1.576, y-.1, .53), .015, color)
        m.tube((s*1.576, 2.552, .53), (s*1.576, 2.305, .53), .021, JOINT)
        m.box((s*1.576, 2.219, .54), (.194, .341, .1), BLACK)
        m.rect((s*1.576, 2.219, .597), X, Y, .163, .304, GLASS|0x91ABB2, .034)


def wipers(m, t):
    # Die Wischerblätter bleiben unten am Scheibenrand geparkt.
    if t.old:
        m.tube((.041, 1.654, .092), (-.624, 1.836, .095), .016, BLACK)
        m.tube((-.149, 1.672, .085), (-.787, 1.986, .085), .013, JOINT)
        m.tube((0, 1.674, .112), (0, 2.683, .124), .013, STEEL)
    else:
        for x in [-.028, .028]:
            m.tube((x, t.belt+.123, .12), (x-.664, t.belt+.519, .172), .015, BLACK)
        m.tube((-.371, t.belt+.233, .122), (-.778, t.belt+.921, .228), .019, RUBBER)


def nose(m, t, origin, facing, lead, number, end_lights):
    old, ulf = t.old, t.ulf
    half = .818 if old else .874 if ulf else .779
    direction = mul(REV_X, facing)
    low = t.sill-.077
    # Querprofile vom schwarzen Stoßfänger bis zur gewölbten Dachkante.
    profile = ([(low, .157, RED), (.448, .065, RUBBER), (.681, .065, RED),
                (t.belt, .112, IVORY), (2.79, .16, IVORY), (3.052, .194, IVORY),
                (3.17, .351, IVORY)] if old else
               [(low, .128, JOINT), (.328, .035, JOINT), (.662, .047, BRIGHT),
                (t.belt, .094, GREY), (1.301, .126, GREY), (2.911, .368, GREY),
                (t.roof, .493, GREY)] if ulf else
               [(low, .134, BRIGHT), (.551, .039, BRIGHT), (.685, .041, BRIGHT),
                (t.belt, .107, WHITE), (2.751, .346, WHITE), (3.172, .426, WHITE),
                (t.roof, .553, WHITE)])
    def p(x, y, d):
        return (x, y, origin+facing*d)
    def ring(y, depth):
        f = max(0, (y-(t.roof-(.34 if old else .22)))/(.34 if old else .22))
        edge = t.width-f*(.26 if old else .095)
        points = [(half, depth), (half+(edge-half)*.57, depth+.048),
                  (edge-.042, depth+.173), (edge, .805)]
        return [p(-x, y, z) for x, z in points[::-1]]+[p(x, y, z) for x, z in points]
    for (h, depth, color), (next_h, next_depth, _) in zip(profile, profile[1:]):
        m.strip(ring(h, depth), ring(next_h, next_depth), color)
    m.fan(ring(*profile[-1][:2]), t.top)
    m.fan(ring(*profile[0][:2]), JOINT)
    # Windschutzscheibe und eingelassenes Zielband.
    lower = 1.675 if old else 1.314 if ulf else 1.153
    upper = 2.698 if old else 2.991 if ulf else 3.162
    slope = .038 if old else .149 if ulf else .151
    up = (0, 1, facing*slope)
    base = .095 if old else .115 if ulf else .096
    def face(x, y, delta=0.):
        return p(x, y, base+slope*(y-lower)-delta)
    def wind(y, w, h, color, radius, depth):
        m.rect(face(0, y, depth), direction, up, w, h, color, radius)
    mid = (lower+upper)/2
    wind(mid, 2*half+.024, upper-lower, BLACK, .161 if old else .072, .011)
    wind(mid, 2*half-.057, upper-lower-.086, PANE, .129 if old else .046, .016)
    if lead:
        cy = 2.944 if old else upper-.226
        pos = p(0, cy, .146) if old else face(0, cy, .028)
        m.rect(pos, direction, up, 1.293 if old else 2*half-.099,
               .257 if old else .33, BLACK, .095)
        if old:
            m.text(p(0, cy, .136), direction, up, 1.175, .127, "PRATER HAUPTALLEE", AMBER)
        else:
            m.text(face(.566, cy, .038), direction, up, .135, .215, "1", AMBER)
            m.text(face(-.115, cy, .038), direction, up, 1.091, .128, "PRATER HAUPTALLEE", AMBER)
        mirrors(m, t)
        wipers(m, t)
    else:
        wind(upper-.218, .277, .30, BLACK, .04, .023)
        m.text(face(0, upper-.218, .032), direction, up, .122, .202, "1", AMBER)
    if old:
        if lead:
            for r, depth, color in [(.159,.06,BLACK), (.139,.043,CHROME), (.12,.029,JOINT), (.105,.017,LIGHT)]:
                m.disc(p(0, .956, depth), direction, Y, r, color, 18)
        for s in (-1, 1):
            m.rect(p(.704*s,.827,.056),direction,Y,.072,.149,TAIL if end_lights else 0x9E371C,.03)
        m.box(p(0,.387,.088),(.261,.13,.144),RUBBER)
        m.box(p(0,.212,.333),(1.682,.041,.092),GRAPHITE)
    else:
        for s in (-1, 1):
            if ulf:
                m.rect(p(s*.651,1.121,.064),direction,Y,.428,.236,BLACK,.027)
                for x, color in [(.744, LIGHT if lead else TAIL), (.553, 0xD36B13)]:
                    m.disc(p(s*x,1.12,.055),direction,Y,.083,CHROME)
                    m.disc(p(s*x,1.12,.046),direction,Y,.063,color)
            else:
                def flank(x,y,d):
                    return p(s*x, y, .077+(x-.78)*.42+(y-1.10)*.116-d)
                m.quad(flank(.705,.722,0),flank(.929,.758,0),
                       flank(1.072,1.267,0),flank(.813,1.216,0),BLACK)
                across = (s,0,facing*.42)
                for x, y in [(.828,.879),(.891,1.078)]:
                    m.disc(flank(x,y,.012), across, up, .079, STEEL)
                    m.disc(flank(x,y,.021), across, up, .054, LIGHT if lead else TAIL)
                for j in range(8):
                    m.disc(flank(.915+j*.016,.81+j*.053,.012),across,up,.016, LIGHT if lead else TAIL, 6)
        m.rect(p(0,.46,.017),direction,Y,.46,.157,BLACK,.042)
        for j in range(3):
            m.rect(p(0,.414+j*.044,.008),direction,Y,.387,.013,GRAPHITE)
    cy = 1.308 if old else .845 if ulf else .817
    m.text(p(0,cy,.048), direction, Y, .334 if old else .242, .124, number, 0xFAFAEF)
    # Geometrisches Doppelband als stilisiertes Verkehrszeichen.
    for sign, color in [(1, 0xD72031),(-1,0x263967)]:
        h = cy+.173
        u = h+sign*.079
        m.quad(p(-.167,h,.065),p(.113,h,.065),p(.183,u,.065),p(-.095,u,.065),0xEEEEEB)
        m.quad(p(-.133,h+sign*.009,.059),p(.092,h+sign*.009,.059),
               p(.149,u-sign*.012,.059),p(-.084,u-sign*.012,.059),color)


def shell(t, i, start, end):
    m = Mesh()
    lead = i == 0
    last = i == len(t.sections)-1
    front = lead or (t.old and i == 2)
    back = last or (t.old and i == 1)
    number = "1471" if t.old and last else t.number
    a = start+(.805 if front else 0)
    b = end-(.805 if back else 0)
    if front:
        nose(m, t, start, 1, lead, number, False)
    if back:
        nose(m, t, end, -1, False, number, last)
    roof(m, t, a, b, i)
    low = t.sill-.077
    high = t.roof-(.34 if t.old else .22)
    for z, closed in [(a, not front), (b, not back)]:
        if closed:
            m.rect((0, (low+high)/2, z), X, Y, 2*t.width, high-low, RUBBER)
            m.rect((0, (high+t.roof)/2, z), X, Y, 2*t.width-.192, t.roof-high, JOINT)
    m.box((-.25,low+.023,(a+b)/2), (1.54,.122,b-a), JOINT)
    m.rect((0,low,(a+b)/2),X,Z,2*t.width,b-a,RUBBER)
    doors = [d for d in t.doors if a < d < b]
    h = 2.76 if t.old else 2.43
    first = a
    for j, d in enumerate(doors):
        lo, hi = d-t.door_half, d+t.door_half
        assert first < lo and hi < b, (t.code,i,first,d,hi,b)
        side(m, t, 1, first, lo, number, lead and j == 0)
        entrance(m, t, d)
        m.rect((t.width, (h+high)/2, d), REV_Z, Y, hi-lo, high-h, IVORY if t.old else BLACK)
        if t.ulf:
            m.rect((t.width+.008, high-.14, d), REV_Z, Y, hi-lo, .28, GREY)
        if (i == 1 and not t.old) or (not i and j == 1):
            cy = 2.90 if t.old else 2.558
            m.rect((t.width+.018, cy, d), REV_Z, Y, 1.21,.193,BLACK,.028)
            m.text((t.width+.028, cy, d), REV_Z,Y,1.14,.11,"1  PRATER HAUPTALLEE",AMBER)
        first = hi
    side(m, t, 1, first, b, number)
    if lead:
        side(m,t,-1,a,1.928,number,True)
        side(m,t,-1,1.928,b,number)
    else:
        side(m,t,-1,a,b,number)
    return m.save(f"{t.code}-kasten-{i+1}")


def cab(t):
    m = Mesh()
    x, y, z = t.eye
    panel = (x, y-.429, z-.761)
    up = (0., .8, -.6)
    normal = cross(X,up)
    point = plane(panel, X, up)
    def at(a,b,d=0.):
        return add(point(a,b),mul(normal,d))
    m.box(panel, (1.462,.274,.143), GRAPHITE, (X,up,normal))
    m.rect(at(0,0,.074),X,up,.404,.205,BLACK,.023)
    m.text(at(.082,0,.078), X,up,.10,.032,"KM-H",0xBDD2DF)
    lamp = Mesh()
    lamp.disc(at(.261,0,.078),X,up,.018,0x016DC159)
    digits = []
    for i in range(10):
        digit = Mesh()
        digit.text(at(-.103,0,.078), X,up,.061,.099,str(i),0x01D9EFEC)
        digits.append(digit.save(f"{t.code}-tacho-{i}"))
    return dict(cab=m.save(t.code+"-fahrerplatz"), lamp=lamp.save(t.code+"-kontrolle"),
                digital=dict(digits=digits, step=(.078,0,0)))


def generate(t):
    parts = [dict(start=a, end=b, guides=(u, v), shell=shell(t, i, a, b))
             for i, (a, b, u, v) in enumerate(t.sections)]
    coupling = connection(t, False)
    connections = [coupling]*(len(parts)-1)
    if t.old:
        connections[1] = connection(t, True)
    data = dict(length=t.length, half_width=t.width, eye=t.eye, sections=parts,
                bogie=bogie(t), bogies=t.bogies, axle_spacing=0 if t.ulf else 1.8,
                connections=connections, doors=t.doors, door=door(t), **cab(t))
    return save_json(t.code, data)


if __name__ == "__main__":
    BIM.mkdir(exist_ok=True)
    save_json("flotte", dict(format=1, types=[generate(t) for t in fleet()]))
