<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Klang der Wiener Bim

Alle 19 Dateien sind Mono-PCM mit 24 000 Samples pro Sekunde, vorzeichenbehafteten
16-Bit-Werten in Little Endian und ohne Dateikopf. Die Wiedergabe auf macOS und
Android funktioniert vollständig offline. Beim Öffnen lädt das Spiel die
Aufnahmen über den Paketleser. Der Stereomixer passt die Abtastrate an das
Ausgabegerät an und senkt während der Ansagen die übrigen Geräusche ab.

## Ansagen und Fahrgäste

Die Ansagen beginnen mit einem kurzen, selbst komponierten Hinweisakkord.
Zum Fahrtbeginn nennt die Stimme die Startstation. Die Ansagen ab Burgring
leitet sie mit „Nächste Station“ ein.

| Datei | Haltestelle |
| --- | --- |
| 00 | Oper, Karlsplatz |
| 01 | Burgring |
| 02 | Parlament, Volkstheater |
| 03 | Rathausplatz, Burgtheater |
| 04 | Schottentor |
| 05 | Börse |
| 06 | Schottenring |
| 07 | Salztorbrücke |
| 08 | Schwedenplatz |
| 09 | Julius-Raab-Platz |

Die Ansagen verwenden die synthetische Stimme F2 mit österreichischem Akzent
auf Stufe 1,0 und eigener Lautschrift für die Namen. `fahrgaeste.pcm` mischt
kurze, selbst geschriebene Gesprächsfetzen der beiden synthetischen Stimmen F2
und M2 mit variabler Tonhöhe, Sprechgeschwindigkeit und Raumhall. Die
Originalansagen der Wiener Linien und ihre Sprecherinnen und Sprecher wurden
weder übernommen noch nachgeahmt.

Der Generator nutzt [apptor-tiny-tts-at v0.2 von apptor](https://huggingface.co/apptor/apptor-tiny-tts-at/tree/3571b07da6ca045b3ab79222fedadfc5c7c03845).
Das Sprachmodell steht unter [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0),
der Vocos-Filter laut [Modellbeschreibung](https://huggingface.co/apptor/apptor-tiny-tts-at/blob/3571b07da6ca045b3ab79222fedadfc5c7c03845/README.md)
unter [MIT](https://opensource.org/license/mit). Die Modelle dienen nur zur
Erzeugung der Aufnahmen und sind im Spiel nicht enthalten.

## Aufnahmen aus Wien

* [Tram in Vienna](https://freesound.org/people/Urkki69/sounds/624313/) von
  Urkki69, 15. März 2022, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
  Aus einer Straßenbahnfahrt stammen das Rollen (`rollen.pcm`),
  die Kurvengeräusche (`kurve.pcm`), der Stoß für die Weichen (`weiche.pcm`),
  die Lüftung im Stand (`lueftung.pcm`) und die mechanischen Geräusche beim
  Ein- und Aussteigen (`auf.pcm`, `zu.pcm`). Die beiden Warnimpulse beim
  Schließen sind synthetisch.
* [140812_Vienna_SummerMorningWA_F.wav](https://freesound.org/people/blaukreuz/sounds/252711/)
  von blaukreuz, 23. Oktober 2014, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
  `stadt.pcm` enthält den Straßenverkehr an einem Sommermorgen in Hietzing bei
  Schönbrunn.

Die Ausschnitte wurden auf Mono heruntergemischt, gefiltert, in der Lautstärke
angepasst und für die Schleifen überblendet. Die Ausgangsaufnahmen bleiben
unter CC0. Für die eigenen Beiträge gilt die [AGPL-3.0-or-later](../../LICENSE).

## Fahrdynamik

Die Klangprofile für E2 mit c5, ULF A, ULF B und Flexity sind akustische
Annäherungen. Das Ausgangsmaterial belegt keine bestimmte Wagentype. Das Spiel
synthetisiert die Modellunterschiede im Antrieb, die Lastwechsel sowie die
elektrische und die mechanische Bremse. Die Weichenschläge folgen den
Abständen der Radachsen im jeweiligen Fahrzeugmodell. Die Glocke
(`glocke.pcm`) besteht aus dem kurzen Geräusch des Hammers und frei
abklingenden, gegeneinander verstimmten Teiltönen. Bei gedrückter Taste
wiederholt der Mixer den Anschlag, während die vorigen Schläge ausklingen.

## Neu erzeugen

Die folgenden Eingabedateien müssen gemeinsam in einem Arbeitsordner liegen.
Die Zeitmarken der Schnitte beziehen sich auf die verlinkten MP3-Fassungen.
Der Ordner wird nur für die Tonproduktion gebraucht.

| Eingabedatei | Quelle | SHA-256 |
| --- | --- | --- |
| `apptor-tiny-tts-at.onnx` | [Modell](https://huggingface.co/apptor/apptor-tiny-tts-at/resolve/3571b07da6ca045b3ab79222fedadfc5c7c03845/apptor-tiny-tts-at.onnx) | `a478c9827965aceadd03d812a74ecdaed856296fc2a577e1e1625e339299d568` |
| `apptor-tiny-tts-at.json` | [Lautinventar](https://huggingface.co/apptor/apptor-tiny-tts-at/resolve/3571b07da6ca045b3ab79222fedadfc5c7c03845/apptor-tiny-tts-at.json) | `d5f41153ab87dfc8ecf151294b168cda82e7179739cb7c95d2e5d4bf39c02f12` |
| `apptor-vocos-de.int8.onnx` | [Klangfilter](https://huggingface.co/apptor/apptor-tiny-tts-at/resolve/3571b07da6ca045b3ab79222fedadfc5c7c03845/apptor-vocos-de.int8.onnx) | `417f2413163d666b23a89dd73b1829a34ac316fb524a02cc6a4120660a40e6eb` |
| `bim.mp3` | [Freesound 624313](https://cdn.freesound.org/previews/624/624313_12244617-hq.mp3) | `2e3173356eb0cc4de71d7126d368ff2c33b765b7d62e18008dc8c94fad4f6af8` |
| `stadt.mp3` | [Freesound 252711](https://cdn.freesound.org/previews/252/252711_623488-hq.mp3) | `1411e3259d6843e55ed5dea63dc4031e1f057054df1a5d64159d0c39943ffa6e` |

Mit FFmpeg und uv im Suchpfad lassen sich die Aufnahmen aus dem Projektordner
neu erzeugen. Der erste Befehl überschreibt die PCM-Dateien.

```sh
uv run --python 3.13 tools/ton.py /Pfad/zum/Arbeitsordner
python3 tools/ton_test.py
cargo test --lib ton::
```

Der Gegenkurs verwendet eine zweite, unabhängig laufende Stimme der vorhandenen Rollaufnahme. Abstand und Relativgeschwindigkeit bestimmen Lautstärke und Dopplerverschiebung. Der Klang ist zur linken Seite des Wagens hin gemischt und wird während der Ansagen mit abgesenkt.
