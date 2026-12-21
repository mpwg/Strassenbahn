# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüft die eingecheckte Spielkarte ohne Netzwerkzugriff."""

import json
import struct
import unittest
from itertools import accumulate, pairwise
from math import dist
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class Ring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = json.loads((ASSETS / "ring.json").read_bytes())

    def test_haltestellen(self):
        data = self.city
        self.assertEqual(
            data["names"],
            [
                "Oper, Karlsplatz",
                "Burgring",
                "Parlament, Volkstheater",
                "Rathausplatz, Burgtheater",
                "Schottentor",
                "Börse",
                "Schottenring",
                "Salztorbrücke",
                "Schwedenplatz",
                "Julius-Raab-Platz",
            ],
        )
        self.assertEqual(len(data["stops"]), 10)
        self.assertLess(dist(data["stops"][0], [0, 0]), 0.1)
        lengths = list(
            accumulate((dist(a, b) for a, b in pairwise(data["route"])), initial=0)
        )
        stops = [lengths[data["route"].index(point)] for point in data["stops"]]
        self.assertTrue(all(260 < y - x < 500 for x, y in pairwise(stops)))
        self.assertAlmostEqual(stops[0], 60, delta=0.25)
        self.assertAlmostEqual(lengths[-1] - stops[-1], 110, delta=0.25)
        self.assertEqual(len(data["switches"]), 6)
        self.assertEqual(data["switches"], sorted(set(data["switches"])))
        self.assertTrue(all(stops[0] < s < stops[-1] for s in data["switches"]))

    def test_streckenmeter(self):
        for actual, expected in zip(
            self.city["switches"],
            [924.79, 1176.18, 2195.35, 2617.23, 3334.04, 3720.18],
            strict=True,
        ):
            self.assertAlmostEqual(actual, expected, delta=1)
        for a, b in pairwise(self.city["route"]):
            self.assertAlmostEqual(dist(a, b), 1, delta=0.03)

    def test_baukoerper_und_modelle(self):
        data = json.loads((ASSETS / "wien/stadt.json").read_bytes())
        self.assertEqual(len(data["trees"]), len(self.city["trees"]))
        self.assertEqual(sorted(set(data["replaced"])), data["replaced"])
        self.assertEqual(sorted(data["fronts"]), data["fronts"])
        for i, j, d in data["fronts"]:
            self.assertNotIn(i, data["replaced"])
            self.assertLess(j, len(self.city["buildings"][i]["base"]))
            self.assertGreater(d, 4)
        self.assertGreater(sum("survey" in b for b in self.city["buildings"]), 100)
        monuments = json.loads((ASSETS / "wien/denkmaeler.json").read_bytes())
        self.assertGreaterEqual(len(monuments), 13)
        for b in monuments:
            size = (ASSETS / b["file"]).stat().st_size
            self.assertGreater(size, 0, b["name"])
            self.assertEqual(size % 108, 0, b["name"])

    def test_ringfassaden(self):
        for name in ("oper", "parlament", "burgtheater", "boerse", "urania"):
            with self.subTest(name=name):
                data = (ASSETS / "wien" / f"{name}.mesh").read_bytes()
                # Keine aufgedruckten Wohnhausfenster an den Prunkfassaden.
                colors = {c for (c,) in struct.iter_unpack("<24xI8x", data)}
                self.assertNotIn(5, {c >> 24 for c in colors})
                self.assertGreater(len(colors), 18)
                self.assertLess(len(data) // 108, 31000)

    def test_umgebung(self):
        for key, count in (
            ("trees", 500),
            ("road", 1000),
            ("curbs", 1000),
            ("buildings", 400),
        ):
            self.assertGreater(len(self.city[key]), count, key)


if __name__ == "__main__":
    unittest.main()
