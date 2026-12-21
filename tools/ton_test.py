# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüft die ausgelieferten PCM-Schleifen ohne zusätzliche Python-Pakete."""

import array
import math
from pathlib import Path
import sys
import unittest

SOUNDS = Path(__file__).resolve().parents[1] / "assets" / "ton"
HZ = 24_000


def load(name):
    samples = array.array("h", (SOUNDS / f"{name}.pcm").read_bytes())
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


class Schleifen(unittest.TestCase):
    def test_rollen_ohne_gong(self):
        """Die Fahrtaufnahme enthält direkt nach dem gewählten Ausschnitt einen 440-Hz-Gong."""
        rail = load("rollen")
        n = HZ // 10
        basis = [complex(math.cos(i * math.tau * 440 / HZ), math.sin(i * math.tau * 440 / HZ)) for i in range(n)]
        for start in range(0, len(rail) - n, n):
            block = rail[start:start + n]
            tone = abs(sum(x * y for x, y in zip(block, basis)))
            power = sum(x**2 for x in block)
            self.assertLess(2 * tone**2 / n, 0.1 * power, f"Gong bei {start / HZ:.1f} s")


if __name__ == "__main__":
    unittest.main()
