# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüft die eingecheckte Spielkarte ohne Netzwerkzugriff."""

import json
from itertools import accumulate, pairwise
from math import dist
from pathlib import Path
import unittest

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class Ring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = json.loads((ASSETS / "ring.json").read_bytes())

    def test_haltestellen(self):
        data = self.city
        self.assertEqual(data["names"], [
            "Oper, Karlsplatz", "Burgring", "Parlament, Volkstheater",
            "Rathausplatz, Burgtheater", "Schottentor", "Börse", "Schottenring",
            "Salztorbrücke", "Schwedenplatz", "Julius-Raab-Platz",
        ])
        self.assertEqual(len(data["stops"]), 10)
        self.assertLess(dist(data["stops"][0], [0, 0]), 0.1)
        lengths = list(accumulate((dist(a,b) for a,b in pairwise(data["route"])), initial=0))
        stops = [lengths[data["route"].index(point)] for point in data["stops"]]
        self.assertTrue(all(260 < y - x < 500 for x,y in pairwise(stops)))
        self.assertAlmostEqual(stops[0], 60, delta=0.25)
        self.assertAlmostEqual(lengths[-1] - stops[-1], 110, delta=0.25)
        self.assertEqual(len(data["switches"]), 6)
        self.assertEqual(data["switches"], sorted(set(data["switches"])))
        self.assertTrue(all(stops[0] < s < stops[-1] for s in data["switches"]))

    def test_umgebung(self):
        for key, count in (("trees", 500), ("road", 1000), ("curbs", 1000), ("buildings", 400)):
            self.assertGreater(len(self.city[key]), count, key)


if __name__ == "__main__":
    unittest.main()
