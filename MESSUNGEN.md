# Testfahrten am 21. Dezember 2026

## Detailausbau am Ring

Der Spielstand `cf219c9` enthält fünf ausgearbeitete Wahrzeichen, die neuen Garnituren, Gleisbau und Fahrleitung, die Schattenkarte sowie Passanten, abgestellte Autos und Gegenkurse. Die volle Stadt umfasst einschließlich Gleisen und Haltestellen 1.475.679 Dreiecke vor der Sichtprüfung.

### Apple M4 Pro

Bei der Vollbildfahrt mit Metal im Profil Ultra lief die Ausgabe mit 3456 × 2168 Pixeln und die interne Auflösung am Ende mit 2868 × 1799. Nach 81 Aufwärmbildern ergaben 400 Intervalle **116,5 FPS**. Das 95. Perzentil lag bei 9,49 ms. Sieben Abstände waren länger als 16,67 ms. Erfasst wurden die Aufrufe einschließlich der Bildübergabe. Zeitstempel der physischen Displayausgabe liegen nicht vor. Der kurze Lauf vor dem Parlament enthält eine Weiche, Wechsel zwischen Außenansicht und Kabine, einen Schwenk und eine Pause.

`--bilder aufnahmen` erzeugte 30 Aufnahmen in 1440 × 810 im Profil Hoch. In jeder der vier Fahrten wurden mit Bremshilfe zehn Halte bedient, sechs Weichen gestellt und Kombo 15 erreicht. Von den Bildern lassen sich 15 in der [Vergleichsseite](tools/vergleich.html) dem Stand vor dem Detailausbau gegenüberstellen. Die Bedienung der Galerie wurde in WebKit geprüft.

### Android

Der Android-Emulator mit ARM64 und 1280 × 800 Pixeln zeigte Fahrzeugwahl, Fahrgastwechsel, Abfahrt an der Oper, Begegnung mit dem E2 und Kameratausch. Schwenk und Pause durch Wechsel in den Hintergrund wurden vor der letzten Änderung an Straßenverkehr und Kontaktschatten geprüft. Die letzten drei Emulatorbilder liegen lokal unter `aufnahmen/Android`.

Die ARM64-APK des Detailausbaus wurde auf dem Redmi Pad SE installiert. Der SHA-256-Wert der installierten Datei stimmt mit dem lokalen Paket überein. Das Gerät war gesperrt. Die folgenden Redmi-Bildraten gehören zur früheren Fassung. Für den Detailausbau liegen weder neue Redmi-Messwerte noch Messwerte vom Fire KFTRWI vor.

## Frühere Fassung

### macOS mit Apple M4 Pro

Der lokal signierte Stand `9e45150` lief mit Metal im Vollbild bei 3456 × 2168. Das Profil Ultra passte die interne Auflösung im Verlauf auf 2868 × 1799 an. Die Fahrt vor dem Parlament mit Weichenstellung, Kamerawechseln, Schwenk und kurzer Pause ergab nach 81 Aufwärmbildern über 400 Intervalle **116,8 FPS**. Das 95. Perzentil lag bei 8,75 ms. Acht Intervalle dauerten länger als 16,67 ms. Die Messung erfasst die Abstände der Fensteraufrufe einschließlich der Übergabe an die Grafikausgabe. Für den Mac liegen keine Zeitstempel des Displays vor.

```sh
target/macos/Straßenbahn.app/Contents/MacOS/strassenbahn --testfahrt
target/macos/Straßenbahn.app/Contents/MacOS/strassenbahn --bilder aufnahmen
```

Der zweite Lauf erzeugte 21 Spielbilder und fuhr mit jeder der vier Garnituren bis zum Ziel. Die Bremshilfe war an. Alle vier Fahrten erreichten zehn Halte, sechs manuell gewertete Weichen und eine Kombo von 15. Der Punktestand im Zielbild beträgt 5.325.

### Redmi Pad SE

Getestet wurde die spielbare ARM64-App mit Android 15 und Adreno 610. Das Display lief während der Messung mit 60 Hz. Die Welt wurde bei 1088 × 680 mit 4× MSAA gezeichnet, die Bedienung bei 1920 × 1200. Das Tablet-Profil verwendet automatische Sichtweite und Detailstufen ohne dynamische Schattenkarte und Spiegelungen. Die aktuellen Sichtweiten und Detailradien wurden im normalen Spiel nicht einzeln protokolliert.

Die Werte stammen aus der zweiten Zeitstempelspalte des SurfaceFlinger-Layers der App. Die Auslesung erfolgte alle 0,75 Sekunden. Doppelte und ausstehende Zeitstempel wurden verworfen. Beide Fenster waren lückenlos und begannen rund 2,4 Sekunden nach dem Betätigen des Fahrpedals. Das Minimum umfasst jeweils 45 aufeinanderfolgende Bildabstände.

| Abschnitt mit Flexity und Bremshilfe | Zeit | Intervalle | FPS | Minimum | p95 | Längster Abstand | Über 22,22 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Oper bis Burgring, außen | 25,0 s | 1.232 | 49,29 | 43,44 | 33,42 ms | 33,50 ms | 264 |
| Burgring bis Parlament, Führerstand | 25,1 s | 1.441 | 57,46 | 51,80 | 16,77 ms | 33,48 ms | 60 |

Die Abschnitte unterscheiden sich auch durch ihre Stadtgeometrie. Außen wurde das Ziel von 45 FPS im Mittel erreicht und im langsamsten Fenster knapp verfehlt. Eine durchgehende Messung über die ganze Strecke steht aus.

Der erste Halt brachte 200 Punkte. Die erste Weiche wurde automatisch gestellt. Nach dem zweiten gewerteten Halt standen 425 Punkte und Kombo 2 auf der Anzeige. Die Taste ↑ vor der nächsten Weiche erhöhte beides auf 625 Punkte und Kombo 3. Seitenblick und Pause wurden per Touch geprüft. AAudio öffnete einen aktiven 48-kHz-Stream. Die Ausgabe des Tablet-Lautsprechers wurde nicht akustisch beurteilt.

Die Redmi-Messungen stammen aus dem Stand vor der abschließenden Kamerakorrektur. Das aktualisierte Paket wurde auf dem Redmi installiert und mit der lokalen APK auf Bytegleichheit geprüft. Die aktualisierte Außenansicht wurde anschließend im Android-Emulator mit einer Fahrt ab Oper und einem Schwenk überprüft. Für das Fire KFTRWI liegt kein Gerätetest vor.
