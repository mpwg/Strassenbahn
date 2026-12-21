# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import math
import unittest
from pathlib import Path


class Alltag(unittest.TestCase):
    def test_wege_und_parkende_autos(self):
        path = Path(__file__).resolve().parents[1] / "assets/bahn/alltag.json"
        data = json.loads(path.read_text())
        self.assertGreater(len(data["wege"]), 70)
        self.assertGreater(len(data["parkend"]), 25)
        for a, b in data["wege"]:
            self.assertTrue(10 <= math.dist(a, b) <= 68)
        for i, (p, f) in enumerate(data["parkend"]):
            self.assertAlmostEqual(math.hypot(*f), 1, places=3)
            for q, _ in data["parkend"][:i]:
                self.assertGreater(math.dist(p, q), 4.9)


if __name__ == "__main__":
    unittest.main()
