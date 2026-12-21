# Straßenbahn

Fahre mit dem 1er vom Ring zum Donaukanal. Die Etappe beginnt bei **Oper, Karlsplatz** und endet nach 3.752 Metern und zehn Haltestellen am **Julius-Raab-Platz** bei der Urania. Die Zielanzeige der Bim zeigt wie auf der durchgehenden Linie „Prater Hauptallee“. Du kannst mit E2 und Beiwagen c5, ULF A, ULF B oder Flexity fahren.

## Deine erste Fahrt

1. Wähle eine Garnitur und drücke **Fahrt starten**. Für eine gemütliche Runde kannst du die Bremshilfe einschalten.
2. An der Oper steigen die ersten Fahrgäste ein. Sobald die Türen zu sind, halte **W** oder das rechte Fahrpedal gedrückt.
3. Bremse mit **S** oder dem Bremspedal. Die Spitze der Bim soll in der markierten Zone zum Stehen kommen. Wenn du zu weit gefahren bist, halte die Bremse im Stand zum Zurücksetzen. Mehr als 30 Meter hinter einem Zwischenhalt gilt er als verpasst und die Kombo endet.
4. Ein gelber Pfeil zeigt eine falsch gestellte Weiche an. Drücke die passende Richtung, während du fährst oder bremst. Bei einem falschen Versuch bleibt Zeit zum Korrigieren. Drei Meter vor der Weiche übernimmt die Automatik. Die Strecke und deine Kombo bleiben dabei erhalten.

Die Türen öffnen und schließen von selbst. Bei manuellen Türen löst du beides einzeln aus. Warte vor dem Schließen, bis alle eingestiegen sind. Die Pause hält die Fahrt an. Mit **Fortsetzen** kehrst du zur bisherigen Garnitur zurück, mit **Neue Fahrt** startest du mit der aktuellen Auswahl an der Oper.

| Aktion | Mac | Controller am Mac | Tablet |
| --- | --- | --- | --- |
| Auswählen und starten | 1 bis 4 oder ← →, dann Enter | Steuerkreuz und A | Modell und Start antippen |
| Beschleunigen und bremsen | W und S | RT und LT | Rechte Pedale |
| Weiche | ← ↑ → | Steuerkreuz | Linke Richtungstasten |
| Ansicht wechseln | C | Y | Kamera |
| Umsehen | Mit gedrückter linker Maustaste ziehen | Rechter Stick | Über das Fahrbild wischen |
| Glocke | H | B | Glocke |
| Bremshilfe | B | X | Im Menü |
| Türmodus und Türen | T und Leertaste | RB und A | Im Menü und über den Pedalen |
| Pause | P oder Esc | Start | Pausensymbol |
| Ton | M | Im Menü mit Maus | Im Menü |

Mit **F2** blendest du am Mac in der Fahrt die Anzeigen und die Haltezone aus oder wieder ein. Das Spiel läuft weiter und die Automatik übernimmt versäumte Weichen. Mit **R** startest du die Fahrt neu. **F3** wechselt am Mac das Grafikprofil. Loslassen nach dem Umsehen richtet die Kamera wieder nach vorne aus. Die Auswahl und der Spielstand gelten für die laufende Sitzung.

## Punkte

Ab dem Burgring bringt jeder Halt je nach Genauigkeit 75 bis 200 Punkte. Für eine rechtzeitig gestellte Weiche gibt es 150 Punkte. Pro vorherigem Erfolg in der laufenden Kombo kommen 25 Punkte dazu. Bei zwei erfolgreichen Halten gibt die nächste Weiche also 200 Punkte. Wer alle neun gewerteten Halte perfekt trifft und alle sechs Weichen selbst stellt, erreicht **5.325 Punkte**. Es gibt kein Zeitlimit.

## Wien und die Fahrzeuge

An der Oper kommt dir auf dem zweiten Gleis der erste E2 entgegen. Über die linke Seite hörst du den Gegenkurs vorbeifahren. Beim Anfahren und Bremsen reagiert die Blickposition im Führerstand je nach Fahrzeug etwas anders. Die Fußgänger nutzen Wege auf den Wiener Gehsteigen. Ihr Tagesablauf, die parkenden Autos und der Takt der Gegenkurse sind für das Spiel gestaltet.

Das sommerliche Stadtbild orientiert sich am Juni 2026. Die zehn Halte entsprechen dem Betrieb nach der [Änderung beim Parlament im Sommer 2026](https://presse.wien.gv.at/presse/2026/09/04/schulbeginn-bringt-fuer-oeffi-fahrgaeste-dichtere-intervalle-und-mehr-angebot). Dreizehn Wahrzeichen verwenden Wiener Vermessungsdaten. Auslagen, Innenräume, Fahrgäste und Verkehr sind für das Spiel gestaltet. Ampeln zeigen feste Signale. Die Ansagen sind eigens erzeugte österreichisch-deutsche Sprachaufnahmen. Die Geräusche verbinden Aufnahmen aus Wien mit fahrdynamisch erzeugten Klängen. Das Spiel funktioniert offline.

- [Kartendaten, Wahrzeichen und Vereinfachungen](assets/wien/QUELLEN.md)
- [Gleisbau, Fahrleitung, Gegenverkehr und Federung](assets/bahn/README.md)
- [Fahrzeuge, Abmessungen und Führerstände](assets/bim/README.md)
- [Ansagen und Geräuschquellen](assets/ton/README.md)
- [Eigene Modellpakete](assets/PAKET.md)

## macOS

Die lokal signierte App liegt nach dem Paketbau unter `target/macos/Straßenbahn.app`. Zum Entwickeln werden die Xcode Command Line Tools, Rust über rustup, SDL3 über pkg-config und für die Paketierung Python ab 3.11 benötigt. Das Projekt verwendet den in `rust-toolchain.toml` gewählten stabilen Rust-Kanal.

```sh
cargo run --release --locked -- --fenster
python3 tools/paket_macos.py
```

Ohne `--fenster` startet die Mac-App im Vollbild. `--touch` zeigt auch am Mac die Tablet-Bedienung. `--bilder aufnahmen` rendert die vier Fahrten ohne Spielfenster. `--testfahrt` öffnet das Spielfenster, misst nach 81 Aufwärmbildern 400 Bildintervalle und beendet sich. Die Messung erfasst die Übergabe der Bilder, die tatsächliche Displayausgabe kann abweichen.

### Vorher und nachher vergleichen

Mit der früheren App zuerst `--bilder aufnahmen/vorher` ausführen und mit der neuen App `--bilder aufnahmen`. Die frühere App braucht jeweils die zugehörigen Ressourcen. Kopiere anschließend [die Vergleichsseite](tools/vergleich.html) nach `aufnahmen/Vergleich.html` und öffne sie im Browser. Die Galerie verwendet nur die lokalen Bilder. Zum Vergleichen die Trennlinie ziehen. Mit ← und → wechselst du zwischen 15 Szenen, solange der Regler keinen Tastaturfokus hat. Im selben Ordner findest du zusätzliche Aufnahmen ohne Anzeigen, darunter `Gegenkurs.png` und `Foto-Staatsoper.png`.

## Android

Das ARM64-Paket liegt unter `target/android/strassenbahn-arm64.apk`. Es braucht Android ab Version 9, Vulkan und Multitouch. Die App hat die eigene Kennung `xyz.gehri.strassenbahn`. Der Paketbau verwendet ein JDK mit Java-17-Unterstützung, das Android SDK unter `ANDROID_HOME`, Build Tools 37.0.0, Plattform android-37.2 und das NDK 30.0.16248370 oder `ANDROID_NDK_HOME`. Auf Linux ist zusätzlich rsvg-convert nötig.

```sh
python3 tools/paket_android.py
```

Der lokale Testschlüssel bleibt unter `target/android/debug.keystore`. Für spätere Updates denselben Schlüssel behalten. Das Werkzeug prüft Signatur, Seitenausrichtung und den Inhalt jeder Spieldatei. Für das Redmi Pad SE und das Fire KFTRWI gibt es eigene Grafikprofile mit automatischer Sichtweite und Detailstufen.

## Tests und Lizenzen

```sh
cargo fmt --all -- --check
cargo test --release --locked
cargo clippy --release --workspace --locked --all-targets -- -D warnings
cargo clippy --release --workspace --locked --target aarch64-linux-android --all-targets -- -D warnings
python3 -B -m unittest discover -s tools -p '*_test.py'
```

Grafik, Werkzeuge, Modellformat und ausgewählte Spieldaten basieren auf dem Projekt Öffi Arcade, Stand `5e73951ebab1c048cbafa8c88322217388da7850`. Straßenbahn lässt sich unabhängig bauen und starten.

[AGPL-3.0-or-later](LICENSE) · [Daten und Lizenzen](assets/LIZENZEN.md)
