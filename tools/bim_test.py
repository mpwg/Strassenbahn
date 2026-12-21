# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüft die Daten so, wie sie ausgeliefert werden, ohne den Generator zu laden."""

import json
import math
import struct
import unittest
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
VERTEX = struct.Struct("<6fI2f")


class Paket(unittest.TestCase):
    def setUp(self):
        manifest = ASSETS / "bim/flotte.json"
        self.assertTrue(manifest.is_file(), "Einstiegspunkt der Straßenbahnen fehlt")
        fleet = json.loads(manifest.read_text())
        self.cars = [json.loads((ASSETS / file).read_text()) for file in fleet["types"]]
        self.assertEqual(len(self.cars), 4)

    def mesh(self, path):
        data = (ASSETS / path).read_bytes()
        self.assertGreater(len(data), 0, path)
        self.assertEqual(len(data) % (VERTEX.size * 3), 0, path)
        return list(VERTEX.iter_unpack(data))

    def test_fahrdraht_und_schienenkontakt(self):
        """Stromabnehmer an der Leitung, Laufflächen auf beiden Schienen."""
        for car in self.cars:
            shells = [v for part in car["sections"] for v in self.mesh(part["shell"])]
            self.assertAlmostEqual(max(v[1] for v in shells), 5.60, places=4)
            wheels = self.mesh(car["bogie"])
            for x in (-0.7175, 0.7175):
                self.assertTrue(any(abs(v[0] - x) < 0.061 and abs(v[1] - 0.055) < 0.001 for v in wheels))

    def test_ausmasse_und_tuerzuordnung(self):
        """Keine Tür im Gelenk, kein überstehendes Wagenende."""
        for car, length, count in zip(self.cars, (32.1, 24.2, 35.3, 34), (3, 5, 7, 5)):
            self.assertEqual(len(car["sections"]), count)
            self.assertAlmostEqual(car["length"], length)
            for door in car["doors"]:
                self.assertTrue(any(s["start"] + 0.55 < door < s["end"] - 0.55 for s in car["sections"]))
            for part in car["sections"]:
                self.assertTrue(all(-0.025 <= v[2] <= length + 0.025 for v in self.mesh(part["shell"])))

    def test_normale_und_flaechen(self):
        """Ungültige Normalen erzeugen auf dem Tablet NaNs in der Beleuchtung."""
        for path in (ASSETS / "bim").glob("*.mesh"):
            for vertex in self.mesh(path):
                self.assertAlmostEqual(math.hypot(*vertex[3:6]), 1.0, places=4, msg=path)


if __name__ == "__main__":
    unittest.main()
