# Rillenschienen und Wiener Fahrleitung

[profil.json](profil.json) gehört zum [Spieldatenpaket](../PAKET.md). Längen sind in Metern angegeben. Die beiden Fahrkanten liegen 1,435 m auseinander. Das Gegengleis verläuft in 3,25 m Abstand links neben der Fahrtrichtung zur Urania. Die Fahrdrahtachse liegt bei Y = 5,60 m. Schienenköpfe und Drahtachsen verwenden dieselben Höhen wie die bestehenden Fahrzeugmodelle.

## Aufbau des Profils

| Feld | Inhalt |
| --- | --- |
| `bands` | Beginn und Ende des Querstreifens, Höhe an beiden Kanten, Farbe. Null ist die Fahrkante, positive Werte weisen von der Gleismitte weg. Beide Schienen verwenden denselben gespiegelten Querschnitt. |
| `surfaces` | Erster Meter ab Kartenbeginn und je ein Material für Fahr- und Gegengleis. Der Vorlauf beginnt bei −140. Material 16 trägt eine Einfassung und Querfugen, Material 2 folgt dem Asphalt. Die UV-Koordinaten geben den laufenden Meter und den Abstand zur jeweiligen Gleismitte an. |
| `bed` | Halbe Breite der Gleisdecke, Plattenlänge in ganzen Metern, Fugenbreite, Breite der Einfassung und Farben der Abdeckungen. |
| `check_rail` | Breite, Versatz zur Fahrkante nach innen, Höhe und Farbe der Streifen am Radlenker. |
| `turnout`, `platform` | Blöcke für die Weichenantriebe und die Haltestellen. Jeder Eintrag enthält X, Y, Z, Breite, Höhe, Tiefe und Farbe. X zeigt nach rechts und Z nach hinten. |
| `mast` | Fußhöhe und Radius unten sowie Endhöhe und Radius oben für jeden Abschnitt des Masts, danach die Farbe. |
| `line` | Hängerlänge, Höhe der Querseilbefestigung und für jeden Kabel- oder Beschlagtyp die Stärke und Farbe. |
| `furniture` | Modelldatei, X, Z und Drehwinkel um die Hochachse in Radiant. |

Die Farben sind RGB-Hexwerte. Bei acht Stellen steht das Materialbyte vor RGB. Die polierte Lauffläche verwendet das Metallmaterial des Spiels.

## Lage der Masten

[gleisdetail.py](../../tools/gleisdetail.py) erzeugt [aufhaengung.json](aufhaengung.json) aus den vorhandenen Karten, dem Profil und den [Abzweigen](abzweige.json). Nach Änderungen an der Achse, am Gleisabstand, am maximalen Abstand `spacing` oder am seitlichen Versatz `stagger` die Datei mit `uv run tools/gleisdetail.py` erneut erzeugen. Das Spiel benötigt dafür keine Netzverbindung.

- `poles` enthält X/Z-Kartenpunkte. Die Suche bevorzugt Gehsteige und Grünflächen außerhalb der Gleise, Bäume, Ampeln, Schutzwege, Laternen und Bänke.
- `spans` enthält zuerst die Stützpunkte beider Streckengleise, dann die sechs abzweigenden Stränge. Ein Eintrag umfasst den Achspunktindex, den seitlichen Drahtversatz und die beiden Mastindizes. Die erste Achse enthält 140 vorangestellte Meter für den Rückblick an der Oper. Die abzweigenden Stränge verwenden die Indizes des jeweiligen Abzweigs.
- `junctions` gibt für jeden Abzweig den gemeinsamen Halter auf der Hauptachse an. In Bögen folgen die Halter in kleineren Abständen. Zwischen den Stützpunkten läuft der Fahrdraht gerade. `cargo test --release --test gleis` prüft die Lage über beiden Gleisen und die sechs Anschlüsse.

## Herkunft und Annäherungen

Der Abgleich erfolgte anhand der Aufnahmen von Kurt Rasmussen am [Universitätsring vor dem Burgtheater](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/811117/wien-wiener-linien-sl-71-e2.html), am [Schottentor](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/805824/wien-wiener-linien-sl-43-e1.html) und am [Franz-Josefs-Kai beim Schwedenplatz](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/887489/wien-wl-sl-1-e2-4033.html). Die Fotos aus den Jahren 2014 und 2015 dienten der Anschauung. Das Spiel enthält keine Bilddaten daraus.

Die Abschnitte mit Platten oder Asphalt, Ausführung der Weichen, Maststandorte, Befestigungen, Abstände und Farben sind für das Spiel angenähert. Für die Lesbarkeit sind die Drähte und Rillen leicht verbreitert. An den Kreuzungen überlagern die Abzweige die Hauptschienen um fünf Millimeter. Die fahrbare Achse und die Bedienung der Weichen bleiben davon unabhängig.

Die [Kartengrundlagen](../wien/QUELLEN.md) liefern Achsen, Abzweige und Flächen. © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Datenquelle Stadt Wien – [data.wien.gv.at](https://data.wien.gv.at/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de). Die berechneten Aufhängungen sind eine Bearbeitung dieser Daten. Für eigene Modelle und Werkzeuge gilt [AGPL-3.0-or-later](../../LICENSE).

## Alltag am Ring

`uv run tools/alltag.py` leitet aus den oben genannten Geodaten der Stadt Wien und der Streckenachse in `ring.json` die Wege und Stellplätze in `alltag.json` ab. Pro Fußweg sind Anfang und Ende in Weltkoordinaten gespeichert, pro Stellplatz Mittelpunkt und Richtung. Die Auswahl der belegten Parkflächen, Passanten, Gepäck und Laufgeschwindigkeiten sind inszeniert. Fußgänger kehren am Ende ihres Gehwegs um.

`gegenkurse.json` legt für das Spiel Geschwindigkeit in m/s, Beschleunigung in m/s², Halt, Kursfolge und zeitlichen Vorlauf in Sekunden, den Versatz der Gegenhalte in Metern sowie die Modellreihenfolge fest. Die Bims holen beim Bremsen keine Zeit auf. Die Gegenhalte folgen den eigenen Halten mit festem Versatz. Reale Fahrpläne, Gegenbahnsteige und Fahrgastwechsel der entgegenkommenden Wagen werden nicht nachgebildet.

## Bewegungen im Führerstand

Die vier Einträge in `federung.json` entsprechen E2, ULF A, ULF B und Flexity. `omega` steuert das Abklingen in 1/s, `quer` und `laengs` die Kopfbewegung je Beschleunigung, `hub` die Anregung durch das Gleis in Metern. Die Werte sind für eine ruhige Kamera abgestimmt und keine Messdaten. Die Längsbewegung ist auf 23 mm, die Querbewegung auf 27 mm begrenzt. Fahrverhalten und Weichenwertung bleiben unabhängig davon.
