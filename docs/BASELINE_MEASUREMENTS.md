# Baseline-Messungen

Primärer Ort für Messwerte: gemessene Verarbeitungsgeschwindigkeit, Kosten der
Stufen und historische Messungen. Der erste Abschnitt gilt für die
Entwicklungs-VM am 2026-09-23; die späteren Abschnitte bleiben als
historischer Kontext der Baseline M1–M3 erhalten. Holdout-spezifische
Auswertungen stehen in [HOLDOUT_V1.md](HOLDOUT_V1.md).

Die damalige Aussage „Zielhardware offen“ bleibt historischer Befund;
inzwischen wurde gemeinsame CPU-Inferenz auf dem Lenovo M75q Gen 5
gemessen. Aktuelle Hardware-/Versuchseinordnung und Messmodi:
[ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md),
[LIVE_TEST_V2.md](LIVE_TEST_V2.md). Die VM-Zahlen unten werden nicht ersetzt.

## Raten und Stufenkosten, Entwicklungs-VM, 2026-09-23

**Race Vision nicht als „läuft mit 10 fps“ beschreiben.** 10 Hz ist die
*konfigurierte Abtastrate der Detektion*. Die Verarbeitungsgeschwindigkeit
auf dieser Maschine liegt weit darunter, und ein Live-Ziel ist noch nicht
festgelegt. Diese drei Größen bleiben getrennt:

| | Wert | Art |
|---|---|---|
| Quellvideo | 30 fps (beide Quellen von `holdout_v1`), 25 fps (Clip für Holdout v2); Live-Aufnahme Crosslauf ~23 fps, Live-Aufnahme Rollski ~30 fps (Mittelwerte) | gemessen (ffprobe) |
| Dekodierung | jedes Quellbild (`-fps_mode passthrough`) | Code (`racevision/video.py`) |
| Personendetektion und Tracking | standardmäßig 10 Hz (`--detection-fps`); Bilder dazwischen werden dekodiert und verworfen, der Tracker aktualisiert nur auf Detektionsbildern | konfiguriert |
| M3-BIB-Kandidaten | 4 Crops je Track (`BibConfig.candidates_per_track`) | konfiguriert |
| Localizer-Aufrufe in `holdout_v1` | einer je M3-Crop | konfiguriert (`review/bib_holdout_run.py`) |
| End-to-End-Durchsatz, `holdout_v1` | ~2,3 ausgewertete Bilder/s bei 720p, ~1,9 bei 1080p (0,2-fache Echtzeit bei 10 Hz Detektion), aus `review/holdout_runs/holdout_v1/summary.json` | gemessen |
| Localizer in `holdout_v1` | 0,89 s je Crop einschließlich Laden und Vorverarbeitung (1366 Crops, 1222 s) | gemessen |
| Live-Ziel | nicht festgelegt; Zielhardware offen | – |

Kosten der einzelnen Stufen, gemessen mit `review/benchmark_stages.py` auf
einer VM mit AMD Ryzen 7 2700 (16 logische CPUs, 7 GB RAM, keine GPU), torch
2.8.0 CPU mit 16 Threads. Median (Spannweite) über drei Durchgänge nach einem
Aufwärmlauf:

| Stufe | Material | Kosten |
|---|---|---|
| Dekodieren aller Bilder nach RGB | Erdmannsdorf 1280×720 AV1 | 326 Bilder/s |
| Dekodieren aller Bilder nach RGB | Rollski 1920×1080 H.264 | 167 Bilder/s |
| Personendetektion, Eingang 640 | Bilder aus 720p | 425 ms (398–445) je Bild bei Batch 1; 408 ms bei Batch 8 |
| Personendetektion, Eingang 640 | Bilder aus 1080p | 410 ms (391–412) je Bild bei Batch 1; 408 ms bei Batch 8 |
| ByteTrack-Aktualisierung | 3600 gespeicherte Zeitpunkte | 1,6 ms je Aktualisierung |
| BIB-Localizer `feasibility_v1`, 640 | 12 Holdout-Crops | 429 ms (425–438) je Crop bei Batch 1; 450 ms bei Batch 12 |
| BIB-Localizer, 416 (nur Zeit) | 12 Holdout-Crops | 228 ms (225–245) bei Batch 1; 198 ms bei Batch 12 |
| BIB-Localizer, 320 (nur Zeit) | 12 Holdout-Crops | 191 ms (179–202) bei Batch 1; 123 ms bei Batch 12 |

Folgerungen für die Planung:

* Die Modellinferenz dominiert. Das Dekodieren aller Bilder ist 5- bis 10-mal
  schneller als Echtzeit; Tracking ist vernachlässigbar.
* Ein Localizer-Aufruf bei 640 kostet so viel wie eine Personendetektion.
  Diese Maschine schafft insgesamt etwa 2–3 solcher Modellaufrufe pro Sekunde,
  geteilt zwischen Detektion und BIB-Versuchen. Schon 10 Hz Detektion allein
  ist hier 4- bis 5-mal langsamer als Echtzeit.
* Batching hilft bei 640 auf dieser CPU nicht, bei kleineren Eingängen schon.
  416 und 320 sind **nur Zeitmessungen**: Das Modell wurde bei 640 trainiert,
  ob es bei kleinerem Eingang ebenso gut lokalisiert, ist ungemessen.
* Ein früher Einzeldurchgang zeigte stark streuende Batch-1-Werte bei 416/320
  (bis 470 ms); deshalb berichtet das Skript den Median aus drei Durchgängen.

Diese Zahlen beschreiben diese Maschine und Konfiguration. Sie sind keine
Live-Zusage und kein Benchmark der Zielhardware.

## Historische Messungen M1–M3

Diese Zahlen bleiben als Entwicklungskontext der Baseline M1–M3 erhalten. Sie
sind keine aktuelle Leistungszusage, keine OCR-Genauigkeitsmessung und kein
Grund, bestehende Schwellen zu ändern. Das Refactoring hat die Algorithmen
weder gemessen noch abgestimmt.

### Bedingungen

Gemessen wurde auf 720p-Material mit der damaligen RT-DETRv2-Konfiguration.
M1 nutzte einen Ryzen 7 2700 mit vier aktiven Kernen, M2 acht Kerne. Die Läufe
waren CPU-orientiert; Datum und Konfiguration stehen in der
Repository-Historie und der Quellkonfiguration. Modellstart, Datenträger und
Decoder beeinflussen die Zahlen.

### Detektion und Tracking

Bei 640 Pixel Modelleingang lag die aufgezeichnete M1-Inferenzrate bei etwa
1,85 fps (546 ms je Inferenz). Der Größenvergleich ergab ungefähr 2,9 fps bei
480, 1,85 fps bei 640 und 1,23 fps bei 800 Pixeln. Ein getrenntes
Abtastexperiment maß ungefähr 23,15, 10, 5 und 2,5 abgetastete Bilder pro
Sekunde; es nutzte den früheren Bildpuffer-Pfad und ist historischer Kontext,
keine Empfehlung für einen Live-Worker.

Die M2-Szenenläufe enthielten folgende Track-Zahlen und Rollenverteilungen.
Das sind Ausgaben des damaligen Klassifikators, keine Genauigkeit gegen
Ground Truth:

| Szene | Tracks | athlete | spectator | official | unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| A Crosslauf Sport | 63 | 0 | 0 | 0 | 63 |
| B Rollski Sport | 175 | 21 | 2 | 0 | 152 |
| C Rollski Publikum | 209 | 20 | 169 | 0 | 20 |
| D Crosslauf dicht | 99 | 3 | 17 | 0 | 79 |
| E Zielbereich | 119 | 2 | 5 | 0 | 112 |
| F Sayda dicht | 210 | 68 | 2 | 1 | 139 |

Die Bildevidenz änderte im aufgezeichneten Vergleich 24 Rollenentscheidungen,
17 davon von `athlete` zu `unknown`. Der Rollenscore ist nicht kalibriert.
Prompt- und Modellexperimente werden hier bewusst nicht wiederholt;
maßgeblich sind Implementierung und Tests.

### M3-Kandidaten-Baseline

Die folgende Momentaufnahme hält den ursprünglichen M3-Auswertungsbericht
fest. „Referenz“ und „Exploration“ waren Evaluationskohorten, keine
Genauigkeitsklassen der Produktion. Eignung heißt, dass die M3-Regeln einen
Kandidaten gewählt haben – nicht, dass eine BIB sichtbar oder erkannt war.

| Lauf | bestätigte Tracks | Referenz | Referenz geeignet | Exploration | Exploration geeignet |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 63 | 22 | 18 | 5 | 0 |
| B | 175 | 17 | 15 | 16 | 1 |
| C | 209 | 17 | 15 | 2 | 1 |
| D | 99 | 22 | 21 | 11 | 0 |
| E | 119 | 2 | 2 | 0 | 0 |
| F | 210 | 12 | 12 | 1 | 0 |
| Crosslauf voll | 761 | 119 | 116 | 95 | 2 |

Der aufgezeichnete Zieleinlauf-Anker für den vollen Lauf Bräunsdorf hatte 119
bewertete Tracks, 119 mit Track, 118 bestätigt, 102 automatisch als Athlet
eingeschätzt und 16 `unknown`. Der historische Bericht maß 86,4 %
Referenzabdeckung; das war kein globaler Athleten-Recall. Der volle
Rollski-Bericht hatte 211 gewählte Kandidaten aus 368 explorativen Tracks,
bevor die Sichtung vollständig war, und ist deshalb keine vollständig
gelabelte Auswertung.

Die M3-Quellqualität erfasste 12 580 Beobachtungen: etwa 67,8 % wurden als zu
klein verworfen, 30,6 % waren brauchbar, 1,3 % seitlich angeschnitten. Das
sind harte Filter dieser Baseline, keine OCR-Ergebnisse. Ein Beispiel der
Deduplizierung reduzierte in einem Fall 129 Bilder über 7,1 Sekunden auf drei;
das veranschaulicht die konfigurierte Regel, es ist keine allgemeine Zusage.

Auf der damaligen Maschine dauerte das Profiling für die Szenen A–F etwa
0,1–0,8 Sekunden und das Pixel-Harvesting 2–27 Sekunden. Der volle
Crosslauf brauchte etwa 2,6 Sekunden Profiling und 266 Sekunden Harvesting,
der volle Rollski-Lauf etwa 5,8 und 429 Sekunden. Decoder, Datenträger und
Videolänge bestimmen diese Zahlen.

### Wie diese Zahlen zu verwenden sind

Die Tabellen erklären, warum das Projekt Regressionsfixtures für
Kandidatenreihenfolge, Zeitstempel und Pixel hält. Sie belegen keine
Detektor-, Rollen- oder künftige OCR-Qualität. Neue Messungen nennen
Quellmaterial, Hardware, Konfiguration und ob die Labels das ganze Video
abdecken, bevor sie mit dieser Momentaufnahme verglichen werden.
