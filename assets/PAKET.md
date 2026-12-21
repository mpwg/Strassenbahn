# Spieldaten austauschen

Das Spiel lädt alle Dateien aus demselben Paket. Für eigene Varianten den vollständigen Ordner `assets` kopieren. Der Mac sucht zuerst am Pfad in `BIM_ASSETS`, dann neben dem Programm, danach unter `Contents/Resources/assets` einer App und sonst im Projekt. Beim nächsten Start lädt das Spiel die geänderten Daten. Änderungen innerhalb einer signierten App würden die Signatur ungültig machen. Android liest dieselben Dateien über den AssetManager aus der APK.

## Einstieg

[paket.json](paket.json) enthält `format` 2, `spiel` mit dem Wert `strassenbahn` und `strecke` als Pfad relativ zum Paket. Absolute Pfade und übergeordnete Verzeichnisse sind unzulässig.

- [Wien](wien/QUELLEN.md) umfasst die Achse, Haltestellen, Straßendreiecke, Gebäude und Bäume. Die zehn Namen, ihre Reihenfolge, die Wagenanzeigen und die Sprachdateien gehören zusammen. Die sechs Weichenpositionen sind Meter entlang der Strecke ab Beginn der Achse, einschließlich des Vorlaufs an der Oper. Die gewerteten Richtungen sind für diese Linie in `Game::required` hinterlegt.
- [Gleisprofil, Fahrleitung, Gegenkurse und Federung](bahn/README.md) beschreiben den Gleisbau und die bewegliche Stadt. Jedes Schienenband hat zwei Querpositionen ab der Fahrkante, zwei Höhen und eine Farbe. [Abzweige](bahn/abzweige.json) und [Fahrspuren](bahn/spuren.json) entstehen mit `tools/gleis.py`.
- Die [Garnituren](bim/README.md) bestehen aus getrennten starren und beweglichen Baugruppen. Jeder Wagenkasten folgt dem Gleis an zwei Führungspunkten. Die Fahrerposition gehört zum vordersten Wagenkasten.
- [Fahrgeräusche und Ansagen](ton/README.md) sind lokale PCM-Dateien. Der Mixer verwendet die im Fahrzeug hinterlegten Radabstände.
- [Fahrgäste und Autos](leben/LIZENZEN.md) verwenden hierarchische Baugruppen mit Animationsachsen, Nah- und Fernstufen.

## Beleuchtung

Die Sonne in [licht.json](material/licht.json) legt auch die Schatten am Boden fest. Nach Änderungen an Sonne, Gebäuden, Bäumen oder Gleisbauten berechnet `cargo run --release --example sonne` die Datei `material/ringlicht.png` aus den Stadtdreiecken. Die vier Farbkanäle speichern die vier Quadranten mit überlappenden Rändern. Ursprung und Breite stehen unter `bodenschatten` in Metern. Die Mobilgrafik nutzt das Feld für Straßen und Gehsteige, die Mac-Grafik ergänzt damit die Schatten im Fernbereich. Quellen wie bei der [Stadtgeometrie](wien/QUELLEN.md).

## Geometrie

Die Welt verwendet Meter, X nach Osten, Y nach oben und Z nach Süden. Zweidimensionale Kartenpunkte entsprechen X und Z. Im Fahrzeug weist X nach rechts, Y nach oben und −Z in Fahrtrichtung. Drehwinkel sind in Radiant angegeben.

Eine `.mesh`-Datei besteht aus Dreiecken ohne Index und ohne Kopfzeile. Drei aufeinanderfolgende Eckpunkte bilden ein Dreieck. Ein Eckpunkt hat 36 Byte in Little Endian.

| Offset | Format | Inhalt |
| --- | --- | --- |
| 0 | 3 × f32 | Position |
| 12 | 3 × f32 | Normale |
| 24 | u32 | Material im höchsten Byte, danach RGB |
| 28 | 2 × f32 | Texturkoordinaten |

Der Lader prüft Dreiecksgrenzen und endliche Zahlen. `cargo test --release` prüft zusätzlich die Anschlüsse der mitgelieferten Fahrzeuge, die Sicht aus den Kabinen und die Gleisgeometrie. Mit `cargo run --release -- --bilder aufnahmen` entstehen Vergleichsbilder beider Kameras.
