# Temporale BIB-Studie v1

Primärer Ort für Design, Durchführung und Ergebnisse der ersten temporalen
BIB-Studie (Issue [#5](https://github.com/richtertoralf/race-vision/issues/5)).

**Stand:** Design und Kennzahlen vor der Messung festgelegt (dieser Abschnitt).
Ergebnisse folgen unten, sobald der Lauf ausgewertet ist.

## Fragen

1. **Zeitliche Dichte:** Wie viel Information verliert die heutige Auswahl von
   vier M3-Bildern je Track gegenüber allen verfügbaren Beobachtungen, und wie
   viele Versuche braucht ein relevanter Track bis zum ersten Treffer?
2. **Rollen-Gate:** Findet der Localizer auf Tracks, die nur an der Rolle
   scheitern, BIBs bei Athleten – und wie viele Fehltreffer erzeugt er bei
   Nicht-Athleten, wenn das Gate fehlt?
3. **Sichtfenster:** Wie lang sind zusammenhängende Treffer-Folgen, und
   unterscheiden sich Crosslauf und Rollski?
4. **Größe (Nebenfrage):** Wie verändert sich die Trefferquote unterhalb der
   heutigen 18-%-Grenze, gemessen am besten Bild eines Größenbereichs statt an
   einem einzelnen Bild?

Die Studie misst das heutige System. Ein Fehlschlag vermischt Verdeckung und
Modellfehler von `feasibility_v1`; sie ergibt keine optimale Abtastrate.

## Population und Wahrheit

Die 124 Tracks des eingefrorenen `holdout_v1_review` (je Quelle 25
`reference`, 25 `role_blocked`, 12 `lifecycle_blocked`), mit den
committeten Urteilen als Wahrheit auf Track-Ebene: **relevant** = Athlet mit
mindestens sichtbarer BIB ([HOLDOUT_V1.md](HOLDOUT_V1.md)). Die Wahrheit
stammt aus höchstens fünf gezeigten Bildern; ein als nicht relevant
beurteilter Track kann in anderen Bildern eine BIB zeigen.

## Bilder

Aus den unveränderten 10-Hz-Beobachtungen von `holdout_v1`, ohne neue
Detektion und **ohne Rückgriff auf die Urteile**:

| Schicht | Auswahl |
|---|---|
| A | alle Beobachtungen, die die unveränderte M3-Bildregel des Laufs erfüllen (≥ 18 %, ≥ 120 px, kein Seitenrand, Seitenverhältnis, Detection ≥ 0.35) |
| B | Beobachtungen mit 10–18 % Bildhöhe, sonst gleiche Regel (ohne Pixel-Untergrenze), je Track höchstens 30, zeitlich gleichmäßig verteilt |

Crops wie in M3 (`racevision.bib.crop_box`, Rand aus der Laufkonfiguration),
unskaliert als JPEG gespeichert, dazu die M3-Schärfe. Localizer
`feasibility_v1`, Eingang 640, Score-Schwelle 0.10 wie im Holdout – nicht
abgestimmt.

## Vorab festgelegte Auswertung

**Treffer** eines Bildes: mindestens eine Box mit Score ≥ 0.10, deren
Mittelpunkt in der Torsozone des Crops liegt (x 20–80 %, y 15–70 % der
Crop-Maße). Das ist eine Näherung; sie wird durch eine Handprüfung des
besten Treffers je Track kontrolliert.

Auf Schicht A, je Quelle getrennt:

| Kennzahl | Einheit |
|---|---|
| Trefferquote relevanter Tracks je Strategie | Tracks, Wilson-Intervall |
| Fehltreffer-Tracks bei nicht relevanten Tracks je Strategie | Tracks, Wilson-Intervall |
| Versuche je Track je Strategie | Mittelwert |
| Zeit bis zum ersten Treffer (ab erster Beobachtung der Schicht A) | Median über relevante Tracks mit Treffer |
| Anteil Bilder mit Treffer und Länge zusammenhängender Treffer-Folgen | Bilder bei 10 Hz, relevante Tracks |

Strategien, jeweils offline aus denselben Bildern simuliert:

- `m3_actual`: die tatsächlichen vier M3-Crops aus `holdout_v1` samt deren
  gespeicherten Predictions (nur `reference`-Tracks haben welche),
- `spread4`: vier zeitlich gleichmäßig verteilte Bilder (Näherung an M3 für
  alle Schichten),
- `rate_1hz`, `rate_2hz`, `rate_5hz`, `all_10hz`: Mindestabstand 1 / 0,5 /
  0,2 / 0 s,
- `quality4`, `quality8`: die 4 bzw. 8 Bilder mit dem größten Produkt aus
  Schärfe und Pixelhöhe.

Rollen-Gate: dieselben Kennzahlen getrennt nach `reference` und
`role_blocked`. Größe: Trefferquote relevanter Tracks in Schicht B nach
Pixelhöhe (bestes Bild je Band und Track).

Nicht ausgewertet wird `lifecycle_blocked` als eigene Frage (0 von 24 relevant);
diese Tracks zählen nur zur Negativkontrolle.

## Durchführung

```bash
.venv/bin/python review/temporal_bib_run.py      # Crops und Predictions (einmalig)
python3 review/temporal_bib_report.py            # Auswertung, Handprüfungsseite
```

Ablage unter `review/temporal_runs/temporal_v1/`: `manifest.json`
(Herkunft, Prüfsummen, Code-Stand, Konfiguration), `frames.jsonl` (ein
Datensatz je Bild mit Predictions), `crops/`, `report.md`, `report.json`,
`check.html` (bester Treffer je Track zur Handprüfung).
