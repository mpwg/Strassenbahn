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
                for path in [part["shell"], part["distant"], *part.get("destination", ())]:
                    self.assertTrue(all(-0.001 <= v[2] <= length + 0.001 for v in self.mesh(path)))

    def test_dachanschluss(self):
        """Am Ende des Bugs treffen die Zwischenpunkte der Traufe auf das gleiche Profil."""
        for car in self.cars:
            for field in ("shell", "distant"):
                head = self.mesh(car["sections"][0][field])
                for side in (-1, 1):
                    for inset in (0.016, 0.058):
                        before, after = [], []
                        for i in range(0, len(head), 3):
                            triangle = head[i : i + 3]
                            for x, y, z, *_ in triangle:
                                if (
                                    abs(x * side - car["half_width"] + inset) < 0.001
                                    and abs(z - 0.805) < 0.001
                                    and y > 2.75
                                ):
                                    if any(v[2] < 0.8 for v in triangle):
                                        before.append(y)
                                    if any(v[2] > 0.81 for v in triangle):
                                        after.append(y)
                        self.assertTrue(before and after, car["cab"])
                        self.assertAlmostEqual(max(before), max(after), places=4)

    def test_tueranzeige_auf_dem_pult(self):
        for car in self.cars:
            xs = [v[0] for v in self.mesh(car["lamp"])]
            self.assertGreater(max(xs) - min(xs), 0.1, "Türrückmeldung außerhalb des Tasters fehlt")

    def test_verglasung_im_rahmen(self):
        """Die Schicht im Wageninneren darf nicht vor der Außenwand liegen."""
        for car in self.cars:
            shells = [v for part in car["sections"] for v in self.mesh(part["shell"])]
            side = [v for v in shells if v[6] >> 24 == 22 and abs(v[3]) > 0.99]
            self.assertTrue(side, car["cab"])
            self.assertTrue(any(abs(p[0]) < car["half_width"] - 0.045 for p in side))
            self.assertTrue(any(abs(p[0]) > car["half_width"] - 0.025 for p in side))
            self.assertTrue(all(abs(p[7] - p[2]) < 0.001 and abs(p[8] - p[1]) < 0.001 for p in side))
            self.assertTrue(any(v[6] >> 24 == 22 and v[2] < 0.6 and abs(v[5]) > 0.9 for v in shells))
            for door in car["door"]["leaves"]:
                self.assertTrue(any(v[6] >> 24 == 22 for v in self.mesh(door)))

    def test_normale_und_flaechen(self):
        """Ungültige Normalen erzeugen auf dem Tablet NaNs in der Beleuchtung."""
        for path in (ASSETS / "bim").glob("*.mesh"):
            for vertex in self.mesh(path):
                self.assertAlmostEqual(math.hypot(*vertex[3:6]), 1.0, places=4, msg=path)


if __name__ == "__main__":
    unittest.main()
