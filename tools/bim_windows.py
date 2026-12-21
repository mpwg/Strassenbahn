# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fenster mit tiefen Laibungen und angedeuteten Innenräumen unter der Glastönung."""

from bim_mesh import BLACK, CHROME, RUBBER, STEEL, WINDOW, Y, Z, mul


def silhouette(m, p, horizontal, up, size, variant, driver=False):
    """Sitzender Fahrgast im Schatten. Die Reflexion folgt derselben Scheibenebene."""

    def shape(points, color, depth):
        m.fan([p(u * size, v * size, depth) for u, v in points], WINDOW | color)

    def oval(u, v, w, h, color, depth):
        m.rect(
            p(u * size, v * size, depth),
            horizontal,
            up,
            w * size,
            h * size,
            WINDOW | color,
            min(w, h) * size * 0.38,
        )

    coat = (0x385361, 0x42343B, 0x18272A, 0x554340, 0x2F4456)[variant % 5]
    skin = (0x936E58, 0x705D50, 0x886E58, 0xA38266)[(variant // 2) % 4]
    hair = (0x292625, 0x4F4639, 0x16242B, 0x655A4A)[(variant // 5) % 4]
    if driver:
        coat = 0x465F75
    # Vom unteren Fensterrand aus gesehen, Kopf je nach Sitzreihe unterschiedlich hoch.
    shape(
        [
            (-0.226, 0),
            (0.214, 0),
            (0.194, 0.201),
            (0.154, 0.252),
            (0.057, 0.282),
            (-0.11, 0.27),
            (-0.184, 0.225),
        ],
        coat,
        0,
    )
    oval(0, 0.301, 0.109, 0.12, skin, 0.002)
    oval(0.002, 0.412, 0.194, 0.233, skin, 0.004)
    if driver:
        shape(
            [
                (-0.102, 0.428),
                (-0.107, 0.488),
                (-0.055, 0.543),
                (0.026, 0.556),
                (0.099, 0.515),
                (0.091, 0.452),
                (0.045, 0.488),
                (-0.057, 0.469),
            ],
            hair,
            0.006,
        )
        for side in (-1, 1):
            oval(0.041 * side, 0.426, 0.053, 0.013, 0x4E4743, 0.008)
            shape([(side * 0.01, 0.20), (side * 0.106, 0.258), (side * 0.073, 0.293)], 0x80919A, 0.005)
        oval(0, 0.35, 0.053, 0.012, 0x775849, 0.008)
    else:
        d = 1 if variant % 2 else -1
        length = 0.364 if variant % 3 else 0.244
        shape(
            [(-d * 0.061, 0.44), (-d * 0.095, 0.388), (-d * 0.121, 0.386), (-d * 0.085, 0.448)], skin, 0.005
        )
        oval(-d * 0.043, 0.424, 0.032, 0.011, 0x41383A, 0.006)
        oval(-d * 0.071, 0.349, 0.037, 0.008, 0x6E5549, 0.006)
        if variant % 5 == 0:
            oval(d * 0.117, 0.418, 0.113, 0.119, hair, 0.004)
        shape(
            [
                (d * 0.015, length),
                (d * 0.101, length),
                (d * 0.113, 0.452),
                (d * 0.067, 0.537),
                (-d * 0.052, 0.54),
                (-d * 0.097, 0.499),
                (d * 0.017, 0.439),
            ],
            hair,
            0.007,
        )


def inset(m, t, s, c, h, cy, span, idx, cab):
    """Die Wagenwand endet am Fensterrahmen. Die Rückwand liegt 18 Zentimeter dahinter."""
    x = s * t.width
    axis = mul(Z, -s)

    def pos(dx, dy, depth):
        return (x + s * depth, cy + dy, c - s * dx)

    def rect(dx, dy, d, w, height, color, r=0.0):
        m.rect(pos(dx, dy, d), axis, Y, w, height, color, r)

    width = span - (0.082 if t.old else 0.043)
    hw, hh = width / 2, h / 2
    border = t.top if t.old else BLACK
    # Leibung aus vier umlaufenden Profilen. Die äußere Dichtung sitzt auf dem Blech.
    for sign in (-1, 1):
        m.rect(pos(sign * (span + width) / 4, 0, 0), axis, Y, (span - width) / 2, h, border)
        m.rect(pos(sign * hw, 0, -0.077), (s, 0, 0), Y, 0.214, h, RUBBER)
        m.rect(pos(0, sign * hh, -0.077), axis, (s, 0, 0), width, 0.214, RUBBER)
        rect(sign * (hw - 0.019), 0, 0.017, 0.041, h, 0x11151A)
        rect(0, sign * (hh - 0.017), 0.017, width, 0.034, 0x151A21)
        rect(sign * (hw - 0.037), 0, 0.003, 0.012, h - 0.064, STEEL if t.old else 0x475159)
        for sy in (-1, 1):
            m.tri(
                pos(sign * (hw - 0.037), sy * (hh - 0.036), 0.016),
                pos(sign * (hw - 0.089), sy * (hh - 0.036), 0.016),
                pos(sign * (hw - 0.037), sy * (hh - 0.093), 0.016),
                RUBBER,
            )
    # Der dunkle Streifen der Gepäckverkleidung oberhalb der gegenüberliegenden Fenster.
    rect(0, 0, -0.18, width, h, WINDOW | (0x2B3F47 if t.old else 0x172933))
    rect(0, 0.021, -0.171, width - 0.087, h * 0.57, WINDOW | (0x55727A if t.old else 0x3C545A), 0.049)
    rect(0.06 * width, 0.021, -0.168, 0.069, h * 0.575, WINDOW | 0x202C34)
    rect(0, hh - 0.11, -0.16, width * 0.78, 0.023, WINDOW | 0x8B9894)
    rect(0, hh - 0.14, -0.132, width, 0.022, WINDOW | 0x536064)
    # Das Wageninnere liegt hinter der äußeren Dichtung, damit beim Schwenken Parallaxe entsteht.
    if not cab and span > 0.58:
        seed = (idx * 43 + round(c * 61) + s * 7) % 89
        y = -hh + 0.038
        rail = WINDOW | (0x778783 if t.old else 0xB5904C)
        rect(-0.354 * width, 0, -0.08, 0.022, h - 0.063, rail)
        rect(0, hh - 0.136, -0.087, width, 0.017, rail)
        rect(width * 0.018, y + 0.035, -0.095, width * 0.89, 0.066, WINDOW | 0x26373C)
        for col in range(2 if span > 1.17 else 1):
            dx = width * ((0.226 if col else -0.147) if span > 1.17 else 0.022)
            occupancy = seed + col * 13
            if occupancy % 7 in (0, 2, 3, 5):

                def seat(a, b, d, pos=pos, dx=dx, y=y):
                    return pos(dx + a, y + b, -0.113 + d)

                silhouette(m, seat, axis, Y, (0.695 if t.old else 1.01) + 0.047 * (occupancy % 3), occupancy)
            rect(dx, y + 0.096, -0.066, min(0.393, width * 0.36), 0.194, WINDOW | 0x1C3442, 0.042)
            rect(dx, y + 0.181, -0.061, min(0.312, width * 0.32), 0.025, WINDOW | 0x55666B)
        rect(0.004, y + 0.1, -0.027, width - 0.08, 0.018, WINDOW | 0x63747C)
        # Teilgeöffnete Klappfenster am E2 und ULF.
        if t.old or (t.ulf and idx % 2 == 0):
            rect(0, hh - 0.132, -0.016, width - 0.078, 0.19, WINDOW | 0x273940)
            rect(0, hh - 0.225, 0.011, width - 0.029, 0.027, CHROME if t.old else RUBBER)
            rect(0, hh - 0.194, 0.017, min(0.147, width * 0.52), 0.023, RUBBER)
            if t.old and seed % 3 == 0:
                m.quad(
                    pos(-hw + 0.04, hh - 0.036, -0.02),
                    pos(hw - 0.04, hh - 0.036, -0.02),
                    pos(hw - 0.04, hh - 0.205, 0.034),
                    pos(-hw + 0.04, hh - 0.205, 0.034),
                    WINDOW | 0x1B2529,
                )
                rect(0, hh - 0.211, 0.037, width - 0.067, 0.011, STEEL)
    # Kleine Warnaufkleber und die schwarze Scheibenkante unten.
    rect(0, -hh + 0.038, 0.013, width - 0.031, 0.016, WINDOW | 0x213036)
    if not t.old and idx % 3 == 0 and span > 0.75:
        rect(hw - 0.13, -hh + 0.106, 0.016, 0.112, 0.069, 0xCAD1CA)
        rect(hw - 0.13, -hh + 0.091, 0.019, 0.106, 0.017, 0xB53228)


def driver_window(m, t, face, direction, up, lower, upper, half, lead):
    """Drei gestaffelte Ebenen für den Führerstand hinter der Frontscheibe."""
    mid = (lower + upper) / 2

    def panel(x, y, d, w, h, color, r=0.0):
        m.rect(face(x, y, d), direction, up, w, h, WINDOW | color, r)

    panel(0, mid, 0.014, 2 * half - 0.067, upper - lower - 0.087, 0x162732, 0.106 if t.old else 0.042)
    for sign in (-1, 1):
        panel(sign * 0.435, mid - 0.022, 0.017, 0.413, upper - lower - 0.273, 0x405866, 0.025)
        panel(sign * 0.435, mid + 0.103, 0.019, 0.417, 0.027, 0x213743)
        panel(sign * 0.235, mid - 0.011, 0.021, 0.047, upper - lower - 0.273, 0x293337)
        panel(sign * (half - 0.121), mid, 0.02, 0.025, upper - lower - 0.159, 0x152531)
    if lead:
        panel(-0.121, mid - 0.146, 0.022, 0.408, 0.583, 0x1B2A31, 0.075)
        panel(0, upper - (0.136 if t.old else 0.485), 0.019, 1.161, 0.094, 0x2F3B44, 0.013)

        def seat(a, b, d):
            return face(-0.101 - a, t.eye[1] - 0.421 + b, 0.025 + d)

        silhouette(m, seat, direction, up, 1.0, 2, True)
        panel(0, lower + 0.118, 0.038, 2 * half - 0.152, 0.139, 0x14222C, 0.031)
        panel(0, lower + 0.194, 0.039, 1.263, 0.024, 0x47555A)
        panel(0.427, lower + 0.233, 0.04, 0.247, 0.086, 0x1D2831, 0.009)
        # Abgeschattete Scheibenränder oberhalb des Fahrpults.
        panel(0, lower + 0.069, 0.041, 1.209, 0.027, 0x36464B)
    else:
        panel(0, mid - 0.164, 0.024, 1.122, 0.034, 0x957C44)
        panel(-0.316, mid, 0.025, 0.025, upper - lower - 0.14, 0x957C44)
