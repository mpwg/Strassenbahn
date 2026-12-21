# Herkunft der Spieldaten

Straßenbahn verwendet eigene Inhalte unter AGPL-3.0-or-later und ausgewählte Bausteine aus dem lokalen Projekt Öffi Arcade von Matthias Wallner-Géhri und Mitwirkenden, Stand 5e73951ebab1c048cbafa8c88322217388da7850.

Die aus dem Bestand übernommenen Modelle, Texturen, Schriften und Geodaten behalten ihre jeweiligen Lizenzen. [Ursprüngliches Verzeichnis](QUELLEN-ARCADE.md), [Häuser und Schrift](haus/LIZENZEN.md), [Straßenmaterial](strasse/LIZENZEN.md) und die Texte in `lizenzen/` dokumentieren die Herkunft. Das ursprüngliche Verzeichnis nennt auch Bestandteile des Busspiels, die hier nicht ausgeliefert werden. Die Textur `bus/luft.png` liegt hier unter `material/luft.png`.

## Daten dieser Ausgabe

- [Garnituren und Führerstände](bim/README.md)
- [Ansagen, Glocke und Fahrgeräusche](ton/README.md)
- [Stadtgeometrie, Kartengrundlagen und Datenstand](wien/QUELLEN.md)
- [Paketformat und Modelltausch](PAKET.md)

## Schienen, Haltestellen und Straßenverkehr

Die Gleise in `ring.json` und `bahn/abzweige.json` basieren auf [OpenStreetMap](https://www.openstreetmap.org/relation/1991686), © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), ODbL 1.0. Auszüge, geglättete Fahrkurve und Koordinaten der sechs Abzweige wurden in lokale Meter überführt. Die bearbeiteten Daten und die Werkzeuge `tools/wien.py` und `tools/gleis.py` liegen bei. Das Gegengleis verläuft vereinfacht parallel.

`bahn/spuren.json` enthält für die Szene gewählte Fahrspuren, abgeleitet aus den Fahrbahnflächen der Stadt Wien – data.wien.gv.at, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Die Fahrzeuge und Menschen stammen aus [Öffi Arcade](leben/LIZENZEN.md), ebenso die Bank, der Papierkorb, der Wartebereich und die Bodenplatten. Die Haltestellenausstattung ist spielerisch platziert.

Die Garnituren in `bim/` sind eigene Modelle, mit den Werkzeugen im Projekt erzeugt. Die Wiener Stadtgeometrie in `wien/` basiert auf offenen Geodaten der Stadt Wien – data.wien.gv.at, CC BY 4.0, und eigenen Bearbeitungen. Aus dem Busprojekt stammen die Baum- und Laternenmodelle. Die Modellzuordnung und Koordinaten sind an die Straßenbahnlinie angepasst.
