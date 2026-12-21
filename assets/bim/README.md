<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Wiener Straßenbahnen

[flotte.json](flotte.json) lädt im Format 1 vier austauschbare Modelle. Die Reihenfolge in `types` entspricht der Fahrzeugauswahl im Spiel.

| Modell | Länge | Wagenkästen | Radpaare | Einstiege rechts | Instrument |
| --- | ---: | ---: | ---: | ---: | --- |
| [E2 „Emil“ mit Beiwagen c5](e2.json) | 32,10 m | 2 + 1 | 6 + 4 | 4 + 3 | Rundtacho |
| [ULF A](ulf-a.json) | 24,20 m | 5 | 4 | 5 | Rundtacho |
| [ULF B](ulf-b.json) | 35,30 m | 7 | 6 | 7 | Siebensegmentanzeige |
| [Flexity Wien](flexity.json) | 34,00 m | 5 | 6 | 6 | Digitale Skala und Ziffern |

Alle Datenpfade beginnen am Stamm des Asset-Pakets. Ein alternatives Paket lässt sich am Desktop vor dem Start mit `BIM_ASSETS` auswählen. Zum Austausch eines Typs genügen sein Eintrag in `types`, seine JSON-Datei und die dazugehörigen Geometriedateien. Beim nächsten Start prüft der Lader die Baugruppen. Android übernimmt die Daten beim Paketbau.

Die editierbaren Entwürfe sind [bim.py](../../tools/bim.py) für Wagenkästen, Laufwerke und Verbindungen, [bim_cab.py](../../tools/bim_cab.py) für die Fahrerplätze und [bim_mesh.py](../../tools/bim_mesh.py) für die Geometrie. `python3 -B tools/bim.py` erzeugt die mitgelieferten Modelle erneut und überschreibt die entsprechenden Dateien. Python ab 3.10 mit Standardbibliothek genügt. Die ausgegebenen Modelle prüft `python3 -B tools/bim_test.py`. `cargo test --release --lib tram::tests` prüft die beweglichen Baugruppen im Spiel.

## Koordinaten und Anschlüsse

Einheiten sind Meter und Radiant. X weist nach rechts, Y nach oben, −Z in Fahrtrichtung. Z ist der Abstand hinter der vorderen Fahrzeugspitze. Die Schienenoberkante liegt bei Y = 0,055 m und der Fahrdraht bei Y = 5,60 m. Jeder Punkt in einer `.mesh`-Datei besteht aus Position und Normale mit je drei 32-Bit-Gleitkommazahlen, einer 32-Bit-Farbe mit Material im obersten Byte und zwei 32-Bit-Texturkoordinaten. Drei Punkte bilden ein Dreieck. Die Bytefolge ist Little Endian. Details stehen in [model.rs](../../src/model.rs).

- `length` und `half_width` geben die Gesamtlänge und die halbe Wagenbreite ohne Spiegel an. Jeder Eintrag in `sections` beschreibt einen starren Wagenkasten `shell` von `start` bis `end`. Seine Längsachse verbindet die beiden auf dem Gleis geführten Punkte `guides`. Alle Wagenkästen verwenden die Z-Koordinate der gesamten Garnitur.
- `bogies` ordnet das Modell `bogie` auf der Strecke an. Hier ist Z = 0 die lokale Mitte des Fahrwerks. `axle_spacing` gibt den Abstand zwischen zwei Radsätzen eines Drehgestells an. Null bezeichnet ein einzelnes Radpaar. Dieselben Daten steuern die zeitversetzten Weichengeräusche.
- Je ein Eintrag in `connections` verbindet zwei benachbarte Wagenkästen. Nur in diesen Modellen bezeichnet Z ein Gewicht zwischen der hinteren Stirnfläche des ersten Wagens bei 0 und der vorderen Stirnfläche des folgenden Wagens bei 1. Die Gelenkfalten, die ULF-Portale sowie die Kupplung und Leitungen des c5 folgen dadurch der Kurve.
- `doors` enthält aufsteigend die Mitten der Türöffnungen. Die beiden `door.leaves` sind relativ zur Türmitte an der rechten Außenwand modelliert. Beim Öffnen bewegen sie sich um `lift` nach außen, um `travel` in entgegengesetzte Längsrichtungen und drehen sich dabei um `swing` um die Hochachse. Die Anlenkpunkte der Fahrgäste folgen demselben Wagenkasten.
- `cab` und `eye` gehören zum ersten Wagenkasten. Aus der Kabine sind die Fensteröffnungen frei. `lamp` wechselt bei geöffneten Türen auf `door_open_color`. Optional drehen sich die Zeiger `dial.pointer` um `pivot` mit der normierten `axis` um `radians_per_kmh` pro km/h. Eine Digitalanzeige `digital` enthält zehn `digits` von 0 bis 9. Der Vektor `step` verschiebt die zweite Stelle. Mindestens eine Geschwindigkeitsanzeige muss vorhanden sein.

## Herkunft und Gestaltung

Die Mitwirkenden an Straßenbahn haben die Geometrie, Materialien, Schilder und Anschlussdaten für dieses Spiel gestaltet. Sie stehen zusammen mit den Generatoren unter [AGPL-3.0-or-later](../../LICENSE). Die Rasterzeichen basieren auf [schrift.json](../haus/schrift.json) aus Öffi Arcade unter derselben Lizenz. Ein Schrägstrich und ein Ü ergänzen die Instrumentenbeschriftung.

Die folgenden Quellen dienten dem Vergleich von Abmessungen, Farben und Proportionen. Die Fahrzeuge sind stilisierte Annäherungen. Fenster, Dachausrüstung, Schürzen, Türen, Bedienelemente und insbesondere die Unterschiede der beiden ULF-Fahrerplätze sind gestalterische Interpretationen. Die Scheiben der Außenmodelle verwenden eine reflektierende Tönung mit angedeuteter Inneneinrichtung. Die Türmechanik ist vereinfacht. Fotos, fremde 3D-Modelle und Texturen sind in diesen Fahrzeugdaten nicht enthalten. Die Linien- und Wagennummern dienen der Darstellung einer Fahrt im Spiel.

- Fahrzeuglängen der Wiener Linien im [Unterrichtsmaterial des Verkehrsmuseums Remise, Seite 45](https://www.lehrer.at/remise/wp-content/uploads/sites/8/2021/06/Mit_Bim_u_Bus_Volksschule_Gesamt.pdf#page=45). Die gerundeten Längen für die ULF weichen geringfügig von anderen technischen Angaben ab.
- Portalabstände und Losräder des ULF sowie die Drehgestelle des E2 nach Thomas Hammer, [Das Verschleißverhalten von Rillenschienen in engen Bögen](https://repositum.tuwien.at/handle/20.500.12708/4177), TU Wien 2013, Abschnitte 1.2.1 und 1.2.2. Abmessungen von Triebwagen und Beiwagen nach [Gerhard Obermayr](https://www.eisenbahn.gerhard-obermayr.com/stadtverkehr/wiener-linien/einmannzug-e2/).
- Flexity-Länge nach [Stadt Wien](https://presse.wien.gv.at/2014/12/01/wiener-linien-erneuern-flotte-mit-bis-zu-156-flexity-strassenbahnen). Die [Wiener Linien](https://shop.wienerlinien.at/Strassenbahn-Modell-Flexity/FLEX) beschreiben sechs Doppeltüren.
- Sichtvergleich auf Bahnbilder.de mit [E2 4077](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/1149416/wien-wiener-linien-e2-4077-.html), [E2 4005](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/1401117/die-aus-dem-jahr-1978-stammende.html), [ULF 32](https://www.bahnbilder.de/1200/wien-wiener-linien-sl-46-1147368.jpg), [ULF 119](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/1033663/ulf-a1-119-linzer-strasse-haltestelle.html) und [Flexity 325](https://www.bahnbilder.de/bild/oesterreich~stadtverkehr~strasenbahn-wien/1310655/flexity-wien-325-auf-der-linie.html). Seitenansicht des [Flexity 301 von Alstom](https://kcdn.at/company-profile/167/3558521/flexity-wien2.jpg).
- Orientierung für die Instrumente gaben der [ULF-Versuchsträger des Wiener Tramwaymuseums](https://tram.at/images/Aktuell/2014.04%20Fahrzeugzugang%2005%20%28ULF-197-Veruchstraeger-Fahrerstand-HW-Sim-18_452_31%29.jpg), eine [Aufnahme aus dem Kurier](https://image.kurier.at/images/cfs_616w/3382474/46-145007238.jpg) und der [Flexity-Fahrerplatz in der Presse](https://img.diepresse.com/public/incoming/37hsyo-FabryCockpit_1516286793955384.jpg/alternates/FREE_1200/FabryCockpit_1516286793955384.jpg).
