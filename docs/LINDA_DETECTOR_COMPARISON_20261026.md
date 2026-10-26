# Linda: isolierter Vergleich von drei BIB-Detektoren

Bewerteter Offline-Versuch für [#42](https://github.com/richtertoralf/race-vision/issues/42),
[PR #52](https://github.com/richtertoralf/race-vision/pull/52), Stand 26.10.2026.
[Versuchsplan](LINDA_MODEL_COMPARISON_PROTOCOL.md),
[vor Inferenz eingefrorene Annotation](../review/linda_model_comparison/reference-20261026.json),
[Worklist](../review/linda_model_comparison/frozen-20261026/worklist.json),
[Auswertung](../review/linda_model_comparison/results-20261026/evaluation.json).
Die ursprüngliche Untersuchung [PR #51](https://github.com/richtertoralf/race-vision/pull/51)
ist nach zehn bestandenen Tests als `d2da804e4d75204556a348dac5d72de7563e5007`
gemergt. Ihre damaligen Messwerte und Eingaben bleiben unverändert erhalten.

## Ergebnis und Empfehlung

**RunnerBibTaggers ONNX-BIB-Detektor ist für die weitere isolierte Entwicklung
am aussichtsreichsten.** Auf den identischen größeren Ausschnitten trifft er
bei seinem vorab festgelegten Arbeitspunkt mehr annotierte Flächen und erzeugt
weniger Negativvorschläge als der bisherige Localizer. Sein gemessener
CPU-/RAM-Bedarf ist deutlich geringer. Das belegt einen Vorteil in dieser
kleinen Entwicklungsdiagnostik, keine produktive Erkennungsgenauigkeit.

Die Empfehlung betrifft das Gewichtsartefakt und einen kleinen austauschbaren
Offline-Adapter, nicht die komplette Fotoanwendung. **Keine produktive
Integration, kein Modell-/Schwellwertwechsel.** RGB/BGR, Personenzugehörigkeit,
OCR-Nutzen und Verhalten im kausalen Live-Scheduler müssen vor einem solchen
Schritt gemeinsam beurteilt werden. #43 wird mit den erhaltenen Gegenbelegen
weiterbearbeitet. Nano wird in dieser getesteten Fassung nicht bevorzugt:
Es ist schneller, verliert aber zahlreiche Ziel-Flächen. Das ist kein Urteil
über andere MarathonBibDetector-Gewichte oder ungeprüfte Backends.

## Referenz und Aussagegrenzen

50 visuell geprüfte Fälle, je zwei Croparten = **100 identische PNG-Eingaben**:

- 21 unveränderte alte Fälle: 12 Ziel-BIBs und 9 Nicht-BIB-Bilder.
- 29 neue Fälle: 20 Ziel-BIB-Ansichten und 9 Negativfenster. Auswahl aus dem
  vorher dokumentierten 39er-Zeitraster und zwölf offiziellen Zielzeit-Suchen,
  ohne neue Detektor- oder OCR-Ausgaben. Drei kleinere Ansichten wiederholen
  Personen; gleiches Ereignis und wiederholte Fahrzeuge bleiben Gruppen.
- Die 9 neuen Negativfenster enthalten 5 Personenfenster sowie 3 Fahrzeug-
  und 1 Straßenfenster. Letztere sind reine Objektstressfälle, keine
  behaupteten Personendetektionen. Zusammen 14 negative Personenfenster
  und 4 Kontextfenster pro Cropart. Nicht proportional zur Veranstaltung.
- BIB-Bereiche wurden durch einen Agenten vor Inferenz annotiert, mit
  ungefährer sichtbarer Papiergrenze. Keine unabhängige Doppelannotation,
  keine repräsentative Gesamtquote, kein Trainingslauf. Alte Positivbilder
  sind nur für die Ziel-BIB vollständig annotiert; sonstige Vorschläge dort
  werden nicht automatisch zu Falschflächen.
- Alle 100 Vergleichsbilder wurden nach Inferenz in den gespeicherten
  Dreimodell-Galerien visuell gesichtet. Die Geometrieauswertung ist keine
  zusätzliche Ground Truth. Die BGR-Kontrolle ist separat quantitativ;
  nicht jeder ihrer Vorschläge wurde zusätzlich visuell geprüft.
- In E07 wurde beim Beschriften irrtümlich die Suchnummer 538 auf eine
  andere sichtbare Papier-BIB übertragen. Die separat erhaltene
  [Korrektur](../review/linda_model_comparison/results-20261026/reference-corrections.json)
  setzt deren numerische Identität auf unbekannt. Alte Annotation/Worklist
  bleiben unverändert; Box, Eingabepixel und Flächentreffer ändern sich nicht.
  Eine passende Zielzeit ist ausdrücklich kein Identitätsbeweis.

Gezählt werden **Flächen pro Bildansicht**, keine OCR-Lesungen, bestätigten
Nummern, eindeutigen Athleten oder Durchlaufereignisse. 32 Zielansichten pro
Cropart sind keine 32 unabhängigen Personen. Teilweise im Crop sichtbare
Flächen und Nachbar-BIBs werden separat geführt. Es wird keine globale
Precision oder Recall für Linda behauptet.

## Verfahren und geprüfte Artefakte

Alle Läufe verwenden denselben Worklist-/PNG-/Pixelhash. Alte Personencrops
werden aus dem ursprünglichen JPEG verlustfrei dekodiert; alte OCR-Crops aus
dem alten Frame-JPEG erzeugt. Neue Personenboxen wurden manuell vorgegeben,
mit 25 Pixel Review-Rand bzw. vorhandenen OCR-Proportionen 5–95 % x und
15–85 % y. Kein Personen- oder OCR-Modell neu ausgeführt.

| Verfahren | Festgehaltene Version / Input | Vorab-Arbeitspunkt |
|---|---|---:|
| Bestehender `RtDetrBibLocalizer` | `feasibility_v1`, unveränderte Vor-/Nachverarbeitung, 80.498.888-Byte-Gewicht `a79f2e89…`; CPU | 0,10 |
| Runner ONNX | Projekt `aa8a40af9ba5dfa05dfc09187c7502a9f69df7be`, YOLO11s ONNX, SHA-256 `6d72f043…`; bestehendes OpenCV-DNN, RGB | 0,25 |
| MarathonBibDetector Nano | HF `c2147e843aef25af1174c55a7a3caf02abad14c2`, SHA-256 `9550dcdc…`; Ultralytics 8.3.121 CPU | 0,25 |
| Runner BGR-Kontrolle | Dasselbe ONNX, gleiche Pixel vor Farbwechsel, BGR wie gepinnte Fotoanwendung | 0,25 |

Vollständige Identitäten und Quellen: [Modellliste](../review/linda_model_comparison/started-20261025/downloaded-models.json),
[Artefakt-/Lizenzmetadaten](../review/linda_model_comparison/started-20261025/status.json)
und jeweilige Resultatmanifeste. Keine Scores verschiedener Modelle als gleich
kalibriert behandelt. Rohvorschläge bis 0,01 erhalten; YOLO NMS 0,5/max. 300.
RT-DETR verwendet seinen bestehenden Postprozessor ohne nachträgliche NMS.

Die eigene Runner-Projektlizenz ist MIT, die Faraphel-Modellkarte nennt
Apache-2.0; **beide konkreten Gewichtsartefakte nennen selbst AGPL-3.0**.
Die Testnutzung bleibt der genehmigte private isolierte Offline-Eigenbetrieb.
Keine Weitergabe der neuen Gewichte, kein fremder Komplett-App-Import und
keine Produktions-/Veröffentlichungsfreigabe aus dem Kartenlabel abgeleitet.
Quellen-/Trainingsdatenherkunft bleibt wie in #39 dokumentiert teilweise offen.
Die nötige Ultralytics-Bibliothek liegt in einem separaten Analyse-venv;
die produktive Umgebung wurde nicht verändert.

## Ziel-Flächen und Nicht-BIB-Vorschläge

Treffer bei IoU ≥0,5, in Klammern IoU ≥0,3. Negativvorschläge zählen alle
BIB-Vorschläge auf vollständig visuell negativen Fenstern, einschließlich
Hintergrund, nicht nur Überdeckung der alten OCR-Region.

| Modell / Crop | Alte Zielansichten /12 | Neue Zielansichten /20 | Gesamt /32 | Vorschläge auf 18 Negativfenstern (betroffene Bilder) |
|---|---:|---:|---:|---:|
| RT-DETR / größer | 11 (11) | 9 (9) | 20 (20) | 9 (5) |
| Runner RGB / größer | 11 (11) | 17 (17) | **28 (28)** | **1 (1)** |
| Nano / größer | 3 (7) | 2 (7) | 5 (14) | 2 (2) |
| Runner BGR / größer | 11 (11) | 15 (15) | 26 (26) | 0 (0) |
| RT-DETR / OCR | 6 (11) | 11 (12) | 17 (23) | 10 (7) |
| Runner RGB / OCR | 11 (11) | 12 (12) | 23 (23) | 4 (3) |
| Nano / OCR | 1 (5) | 0 (5) | 1 (10) | 2 (2) |
| Runner BGR / OCR | 11 (11) | 12 (12) | 23 (23) | 1 (1) |

Gegen RT-DETR gewinnt Runner RGB im größeren Crop **neun** Zielansichten
(V033, E03/04/08/10/12/14/18/20), verliert aber **V050**: BIB 312. Netto
acht zusätzliche Treffer. V033 (BIB 13) wird damit gewonnen; die alte Summe
11/12 verdeckt diesen Wechsel. Im OCR-Crop zehn Gewinne und vier Verluste,
netto sechs; alle Falllisten stehen in den maschinenlesbaren Ergebnissen.
Ein höherer Gesamttrefferstand bedeutet keine regressionsfreie Ersetzung.

Auf den 14 negativen **Personenfenstern** schlägt Runner RGB im größeren
Crop keine BIB vor; der eine Fehler liegt am reinen Van-Kontextfenster.
Das ist kein Nachweis, dass ein Personendetektor plus Runner Kennzeichen
allgemein ausschließt: V049/OCR bleibt ein ausdrücklicher Gegenbeleg.

Deskriptive Scorekontrolle auf allen größeren Crops (Treffer IoU50 /32;
Negativvorschläge):

| Score | RT-DETR | Runner RGB | Runner BGR | Nano |
|---:|---:|---:|---:|---:|
| 0,10 | 20 / 9 | 28 / 1 | 27 / 2 | 5 / 4 |
| 0,25 | 0 / 0 | 28 / 1 | 26 / 0 | 5 / 2 |
| 0,50 | 0 / 0 | 26 / 0 | 26 / 0 | 5 / 1 |
| 0,75 | 0 / 0 | 16 / 0 | 16 / 0 | 2 / 0 |

Kein neuer Arbeitspunkt aus dieser Stichprobe freigegeben. Insbesondere darf
0,50 nicht nachträglich als allgemeiner Nullfehlerfilter beworben werden.
Bei RT-DETR 0,01 werden zwar 30 Zielansichten getroffen, aber 4308 Vorschläge
auf Negativfenstern erzeugt. Mehr Vorschläge sind allein keine Verbesserung.

Größere Ausschnitte helfen Runner hier insgesamt und reduzieren seine
Negativvorschläge. **Kein dauerhafter Vorteil jedes größeren Crops belegt:**
Bei RT-DETR finden die neuen engen Crops 11 statt 9 Zielansichten; für E03,
E04, E13 oder E15 unterscheiden sich Gewinne/Verluste je Modell. Dieselbe
BIB 325 ist gefaltet im näheren E01 für alle verpasst, im kleineren früheren
E13 für Runner und RT-DETR getroffen. Nicht allein die Pixelgröße entscheidet.
Die fünf zusätzlich als klein markierten Ansichten trifft Runner RGB im
größeren Crop 5/5, RT-DETR 3/5 und Nano 0/5. Von sieben als gefaltet markierten
Ansichten sind es 4/7, 0/7 und 0/7; beide verdeckten Ansichten bleiben bei
allen primären Modellen verpasst. Kategorien überlappen, sehr kleine Umfänge.

## Nachvollziehbare Gegenbelege

[Visuelle Prüfliste](../review/linda_model_comparison/results-20261026/visual-review.json)
und archivierte Galerien markieren BIBs grün, bekannte Nicht-BIB-Objekte orange,
Modellvorschläge rot. Zeitangaben sind Linda-Medienzeit, keine Verarbeitungszeit.

| Fall | Befund |
|---|---|
| V049, 5450,083 s, T3696 | Alle drei primären Modelle schlagen im engen OCR-Crop das Autokennzeichen hinter dem roten Zuschauer vor. Runner zusätzlich den Front-/Grillbereich. Im größeren Crop lehnen Runner/Nano diesen Fall ab; RT-DETR hat drei falsche Vorschläge. |
| V041, 175,094 s, T241 | Nano schlägt im größeren Crop ein anderes Hintergrundkennzeichen vor; nicht dieselbe Region wie die alte OCR. Kein Eigentumsbeweis durch Personenbox. |
| E24, 300 s | Runner RGB schlägt eine Reflexion im Seitenfenster des blauen Vans vor (0,253), nicht dessen Heckkennzeichen. BGR-Kontrolle verwirft sie. |
| E29, Zielzeit-Suche 114−3 s | Nano findet im größeren Crop den BIER-KÖNIG-Kleidungsaufdruck; im engen Crop schlagen alle drei den Aufdruck vor. |
| E20, Zielzeit-Suche 506−3 s | Runner findet die gefaltete Papier-BIB und verwirft die aufgedruckte 69 auf der Hose; RT-DETR findet im engen Crop die 69 und eine Hemdstruktur, verpasst dort die Papierfläche. |
| E01/E06/E11 | Gefaltete bzw. verdeckte schmale Papier-BIBs von allen drei primären Modellen bei nativen Arbeitspunkten verpasst. |
| V050, 1392,306 s, T1031 | Runner verliert gegenüber RT-DETR die Ziel-BIB 312 im größeren Crop; Nano schlägt stattdessen eine tatsächliche BIB einer anderen Person vor. Nicht als Nicht-BIB-Fehler zählen. |

Exakte Zeiten, Video-PTS, Crops, Objekthashes und Gruppen stehen in der Worklist.
Für neue Fälle existieren keine historischen Race-Vision-Track-IDs;
Gruppenbezeichnungen werden nicht als solche ausgegeben. Die Flächenanalyse
beweist keine richtige OCR oder richtige Personenzuordnung.

## CPU, Speicher und Betriebsgrenzen

Testrechner AMD Ryzen 5 8500GE, 6 Kerne/12 logische CPUs, CPU-Inferenz.
Je Modell eigener Prozess, zwei Torch-/OpenCV-/OMP-/BLAS-Threads, drei
Warmups und drei Wiederholungen je Crop, **300 gemessene Aufrufe pro Modell**.
Modelle sequenziell ausgeführt. I/O und PNG-Decoding außerhalb der Messung,
Vor-/Nachverarbeitung und Inferenz enthalten. Kein GPU-Aufruf und kein
Live-Durchsatz-/OCR-/Trackingvergleich.

| Verfahren | Median Wandzeit | p95 Wandzeit | Median Prozess-CPU | CPU-Auslastung | Spitzen-RSS |
|---|---:|---:|---:|---:|---:|
| RT-DETR / Torch | 345 ms | 357 ms | 689 ms | 199,6 % | 719 MiB |
| Runner RGB / OpenCV-DNN | 119 ms | 122 ms | 237 ms | 199,4 % | 255 MiB |
| Runner BGR / OpenCV-DNN | 120 ms | 123 ms | 239 ms | 199,4 % | 254 MiB |
| Nano / Ultralytics-Torch | 53 ms | 55 ms | 106 ms | 199,8 % | 497 MiB |

100 % bedeutet einen logischen CPU-Kern, nicht den gesamten Rechner. Die
Modelle belegen während des Aufrufs ungefähr zwei Kerne. Spitzen-RSS ist der
ganze Prozess einschließlich Bibliotheken; keine aus Modellgröße abgeleitete
Schätzung. Baseline, Bibliotheksimport, geladenes Modell und Warmup-RSS stehen
in den Manifesten. Nano spart Rechenzeit, bringt hier aber weniger Lokalisierung
und mehr Python-/Torch-Speicher als Runner. Backends sind Teil des gemessenen
Systems; es ist kein reiner Architekturvergleich mit identischem Backend.

## Reproduktion und dauerhafte Sicherung

Eingabe-/Inferenzstand vor Bildvorhersagen: `cf41b43` (voller Commit in Git).
Die Resultatmanifeste speichern zusätzlich Gewichts-, Eingabe- und Skripthashes,
Paketversionen, Threadzahlen, Warmup/Ladezeiten und tatsächliche Messwerte.
Auswertung und Visualisierung laufen nur auf gespeicherten Vorhersagen.

Die wiederherstellbaren 100 PNG-Crops, Rohvorschläge aller vier Läufe,
Galerien und Umgebungs-/Lizenzmetadaten werden im
[Vergleichsarchiv](../artifacts/linda-detector-comparison-20261026.manifest.json)
mit Mitgliedshashes gesichert. Das 12,3-MB-Paket wurde frisch von GitHub
geladen; Archivhash und **171/171 Dateihashes** im getrennten Restore stimmen
([Receipt](../review/linda_model_comparison/results-20261026/remote-restore-checks.json)).
Die neuen Gewichte werden nicht mitverteilt;
Downloadquellen, gepinnte Revisionen und vollständige Hashes sind dokumentiert.
Originalvideos und übrige Suchframes bleiben lokal; für den Vergleich der
100 eingefrorenen Crops sind sie nicht erforderlich. Die größeren Lücken
in #53 bestehen unabhängig davon fort.

```bash
# Gewichte gezielt aus den dokumentierten gepinnten Quellen bereitstellen.
# Keine produktive Installation; Analyse-venv und dokumentierte Pakete verwenden.
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  YOLO_AUTOINSTALL=false YOLO_CONFIG_DIR="$PWD/debug/yolo-config" \
  MPLCONFIGDIR="$PWD/debug/mpl" debug/model-venv/bin/python \
  review/linda_detector_compare.py --model runner_rgb \
  --weights debug/linda-models/runner-bib.onnx \
  --worklist review/linda_model_comparison/frozen-20261026/worklist.json \
  --images experiments/linda-detector-comparison-20261026/inputs/images \
  --out debug/new-runner-result --threads 2 --repeats 3
```

Für RT-DETR/Nano/BGR entsprechende `--model`/`--weights` aus den Manifesten.
`review/linda_detector_evaluate.py` erzeugt aus allen gespeicherten Worker-
Ordnern die Auswertung; `linda_detector_gallery.py` die Prüfbilder. Acht
synthetische Geometrie-/Auswertungstests plus bestehende Probe-/Vertragstests
prüfen unter anderem Mehrfachzuordnung und den Schutz unvollständiger Referenzen.
Kein vollständiger kalter Neuaufbau aller Abhängigkeiten behauptet.
