# BIB Localization

Primärer Ort für die Lokalisierung von Startnummern-Flächen in Person-Crops:
Localization-Smoke-Test, Training und Evaluation des ersten Localizers.

**Stand des Checkouts 2026-10-06:** Training und historische Evaluation
unten bleiben unverändert. Der inzwischen vorhandene Extraktionsadapter
und die OCR-Kette sind in [BIB_EVIDENCE.md](BIB_EVIDENCE.md) beschrieben;
aktuelle Bewertung und Versuchsfolge in
[ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md).

| | |
|---|---|
| implementiert, offline | Smoke-Test mit allgemeinem Textdetektor; Training und Evaluation des Machbarkeitsmodells `feasibility_v1`; Inferenz im Holdout-Harness |
| inzwischen implementiert | Ergebnistypen und Localizer-Adapter der BIB-Extraktion sowie optionaler docTR-OCR-Leser im Livepfad; diese waren beim ursprünglichen Localization-Versuch noch nicht vorhanden |
| nicht durch diesen Versuch nachgewiesen | Localizer als sinnvoller Live-Vorfilter; im späteren V7-Versuch verworfen, siehe [RELEVANCE_V1.md](RELEVANCE_V1.md) |

Der Localizer liest keine Nummer. Er liefert Boxen mit einem Modellscore für
die Fläche einer Startnummer innerhalb eines Person-Crops.

## Localization-Smoke-Test (historisch)

`review/localize_smoke.py` ließ einen vortrainierten allgemeinen
Scene-Text-Detektor (docTR `db_mobilenet_v3_large`, nur Detection, kein OCR)
über **alle** M3-tauglichen Bilder effektiver Athlete-Tracks laufen, nicht nur
über die vier M3-Kandidaten – weil Rollski-Westen oft nur wenige Bilder lang
frei sind. Sponsorentext und Aufdrucke werden bewusst nicht gefiltert.

Die Ergebnisse (`localization_smoke.jsonl` neben dem M3a-Lauf) zeigte die
Review-Anwendung im Video an (Ansicht mit [#86](https://github.com/richtertoralf/race-vision/issues/86) entfernt, zuletzt in `6d12ef9`); menschliche Urteile dazu (`found`,
`not_found`, `not_visible`, `unclear`) lagen getrennt in
`review/localization_ground_truth.json`. Die Datei ist im Repository nicht
vorhanden; lokal vorhandene Urteile bleiben unverändert.
Wer als *effektiver Athlet* zählt (menschliches Urteil vor automatischer
Rolle), steht im Docstring von `localization_review.py`.

Der Smoke-Test war ein Machbarkeitsblick. Einige seiner Zusatzbilder sind als
Pool `localization_smoke` in den BIB-Datensatz eingegangen
([BIB_DATASET.md](BIB_DATASET.md)).

## `feasibility_v1`

Erster trainierter Localizer, Feinjustierung von `PekingU/rtdetr_v2_r18vd`
auf dem Datensatz `bib-dataset-v1` (eine Klasse `bib`).

| | |
|---|---|
| Training | `review/bib_train.py --run-name feasibility_v1`; liest nur `train.json` und `val.json` |
| Rezept | Backbone eingefroren, AdamW, Lernrate 1e-4 konstant, Batch 4, bis 40 Epochen, Patience 8, CPU; Augmentierung: horizontales Spiegeln, leichter Helligkeits-/Kontrast-Jitter |
| Eingang | jeder Crop wird ohne Padding auf 640×640 skaliert |
| Checkpoint-Wahl | niedrigster Validation-Loss (Epoche 33) |
| Ablage | `review/bib_runs/feasibility_v1/`: `config.json`, `history.json`, `best/` (Gewichte in Git LFS) |
| Evaluation | `review/bib_eval.py --checkpoint … --coco-json review/bib_coco/<split>.json` |
| Laufzeit-Adapter | `racevision.bib_localizer.RtDetrBibLocalizer`: liefert `BibEvidence` im Gesamtbild mit Herkunft ([BIB_EVIDENCE.md](BIB_EVIDENCE.md)); Holdout-Evaluation (`review/holdout_bib_eval.py`) nutzt ihn |

Evaluation bei Score-Schwelle 0.10, IoU ≥ 0.5, eindeutiges Greedy-Matching:

| Split | Bilder | Boxen | Recall | Precision | AP50 | Fehltreffer auf Bildern ohne BIB |
|---|---:|---:|---:|---:|---:|---:|
| val | 36 | 35 | 0.86 | 0.88 | 0.80 | 0 |
| test | 36 | 36 | 0.81 | 0.78 | 0.79 | 1 |

Quelle: `review/bib_runs/feasibility_v1/eval_{val,test}/metrics.json`.

### Einordnung

`feasibility_v1` ist ein Machbarkeitsnachweis, kein produktiver Localizer:

- **Die Splits sind klein.** Bei 35/36 Boxen ist ein Recall von 0.8 auf etwa
  ±0.13 genau; Modellvarianten mit kleineren Unterschieden lassen sich damit
  nicht vergleichen.
- **Die absoluten Scores sagen nichts über eine spätere Schwelle.** Kein Score
  erreicht 0.5; die mitgeloggte Kennzahl „Recall bei 0.5“ ist deshalb in jeder
  Epoche 0. Die Schwelle 0.10 ist eine Arbeitsgröße, keine Kalibrierung.
- **Die Checkpoint-Wahl** nach Validation-Loss statt nach AP ist nicht
  belastbar, die Lernrate ist konstant.
- **Das Skalieren ohne Padding** verzerrt das Seitenverhältnis je nach
  Personenbreite. Ob Padding besser ist, ist ungemessen.
- **Spiegeln** ist für Lokalisierung unkritisch, für eine spätere Recognition
  nicht übertragbar.
- **Die Trainingsdaten** stammen nur aus Tracks, die Rollen-Gate und
  Größenschwelle passiert haben, alle in 720p.

Verhalten auf neuen Quellen, Fehlerklassen und Laufzeiten stehen in
[HOLDOUT_V1.md](HOLDOUT_V1.md) und
[BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md).

## Nächste Schritte

Die Rolle des Localizers hat sich durch die späteren Versuche verschoben:
Ein allgemeiner Texterkenner findet lesbare Startnummern ohne BIB-Training
ähnlich gut; ein eigener Localizer bleibt sinnvoll, um Startnummern von
anderem Text zu unterscheiden und auch unlesbare BIBs zu melden
([OCR_PROBE_V1.md](OCR_PROBE_V1.md)). `feasibility_v1` ist ein austauschbarer
Extraktor unter mehreren ([BIB_EVIDENCE.md](BIB_EVIDENCE.md)). Messungen auf
neuen Quellen: [BIB_BASELINE_V1.md](BIB_BASELINE_V1.md); Einbindung in die
Pipeline: [PIPELINE.md](PIPELINE.md#konkrete-lücken-und-kleinste-nächste-schritte).
