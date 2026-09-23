# Temporale BIB-Studie v1

Primärer Ort für Design, Durchführung und Ergebnisse der ersten temporalen
BIB-Studie (Issue [#5](https://github.com/richtertoralf/race-vision/issues/5)).

**Stand:** Design und Kennzahlen vor der Messung festgelegt (Commit
`aae187c`); Lauf am 2026-09-23 durchgeführt und ausgewertet (Abschnitt
[Ergebnisse](#ergebnisse)).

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

## Ergebnisse

Lauf: 124 Tracks, 7025 Crops (Schicht A 5789, Schicht B 1236), keiner
fehlend, 57 Minuten auf der Entwicklungs-VM; gestartet aus committetem Code
(`aae187c`). Vollständige Tabellen: `review/temporal_runs/temporal_v1/report.md`.

### Gemessen

**Strategien (Schicht A, Tracks mit Treffer):**

| | Crosslauf relevant (19) | Crosslauf nicht relevant (43) | Rollski relevant (20) | Rollski nicht relevant (42) |
|---|---|---|---|---|
| `m3_actual` (nur `reference`) | 17/17 | 3/8 | 10/12 | 1/13 |
| `spread4` | 18 | 12 | 15 | 11 |
| `rate_1hz` | 19 | 10 | 13 | 10 |
| `rate_5hz` | 19 | 16 | 15 | 15 |
| `all_10hz` (Ø 70 bzw. 23 Versuche) | 19 | 18 | 15 | 19 |
| `quality4` | 17 | 13 | 12 | 7 |
| Schicht A + B | 19 | 19 | **19** | 25 |

- **Mehr Versuche in Schicht A bringen relevanten Tracks kaum etwas**
  (Rollski: 4 verteilte Bilder und alle Bilder finden dieselben 15 von 20),
  erhöhen aber die Fehltreffer-Tracks bei Nicht-Relevanten deutlich (26 → 45 %).
- **Gleichmäßig über das Fenster verteilt schlägt feste Frequenz:** Bei Rollski
  findet `rate_1hz` weniger Tracks (13) als `spread4` (15), weil die
  tauglichen Fenster kurz sind (Median 1,3 s).
- **Die Auswahl nach Schärfe × Größe ist schlechter als Verteilen**
  (`quality4` 12 statt 15 bei Rollski): Die größten, schärfsten Bilder
  liegen zeitlich beieinander.
- **Schicht B rettet 4 der 5 Rollski-Tracks ohne Treffer in Schicht A.** Diese
  Tracks haben ein taugliches Fenster von 0,2–3 s oder nur 3–7 taugliche
  Bilder. Kosten: +6 Fehltreffer-Tracks bei Nicht-Relevanten. Bei Crosslauf
  bringt Schicht B nichts.
- **Das taugliche Fenster ist bei Rollski zerstückelt:** Innerhalb des
  Fensters scheitern 57 % der Beobachtungen an „zu klein“ (Crosslauf 4 %).
  Die Boxhöhe schwankt bei beiden Quellen um etwa 5 %; Personen nahe der
  18-%-Grenze kippen dadurch ständig darüber und darunter. Zusammenhängende
  Stücke der Schicht A sind im Median 4 Bilder (0,4 s) lang.
- **Treffer-Folgen** (relevante Tracks, 10 Hz): Median 2 Bilder, 37–42 % sind
  Einzelbilder, die längsten 32 (Rollski) bzw. 60 Bilder (Crosslauf); Lücken
  zwischen Folgen meist 1 Bild. Anteil Bilder mit Treffer je Track im Median
  47 % (Rollski) bzw. 77 % (Crosslauf).
- **Rollen-Gate:** Auf allen Bildern haben nicht relevante Tracks in 6–16 % der
  Bilder einen Treffer, relevante in 50–85 %. Auf Track-Ebene treffen aber
  41–48 % der an der Rolle blockierten Nicht-Relevanten mindestens einmal.

### Kontrollstichprobe

Statt nur des besten Treffers je Track (vorab geplant) wurde nach Sichtung der
Ergebnisse eine geschichtete Zufallsstichprobe auf Bildebene angesehen (Seed
`20260923`; je Quelle 16 Treffer relevanter Tracks, 16 Nicht-Treffer
relevanter Tracks, 16 Treffer nicht relevanter Tracks). Grund: Nur Bilder
**ohne** Treffer zeigen, ob Verdeckung oder Modell die Ursache ist. Die
Sichtung erfolgte durch den Agenten, ist also eine Plausibilitätsprüfung, keine
menschliche Wahrheit.

- Treffer bei relevanten Tracks sind fast immer die BIB der Person (Rollski
  16/16, Crosslauf etwa 14/16).
- Nicht-Treffer bei relevanten **Rollski**-Tracks zeigen überwiegend eine gut
  lesbare Weste – der Localizer verfehlt sie. Bei **Crosslauf** ist es
  gemischt: echte Verdeckung und Bewegungsunschärfe, aber auch Hüftnummern
  unterhalb der Torsozone (y > 70 %), die die Trefferdefinition nicht zählt.
- Fehltreffer bei Nicht-Relevanten: Einblendungen mit Zeiten und Nummern
  (Crosslauf), bedruckte Jacken von Offiziellen, oft dieselbe Person über
  viele Bilder (Rollski), echte BIBs benachbarter Personen.

### Interpretation

- Die gemessene „Sichtbarkeit“ ist bei Rollski vor allem der Recall von
  `feasibility_v1`, nicht die Verdeckung. Aussagen über echte
  BIB-Sichtfenster (Dauer, Periodizität) tragen diese Daten nicht.
- Solange der Localizer so arbeitet, ist nicht die Zahl der Versuche der
  Engpass, sondern (1) sein Recall auf Westen, (2) seine Fehltreffer auf
  Einblendungen und Aufdrucken und (3) die Größengrenze, die bei Rollski die
  Gelegenheiten zerstückelt.
- Weil mehr Versuche vor allem Fehltreffer vermehren, braucht jede Strategie
  mit vielen Versuchen eine Aggregation, die wiederholte Treffer an derselben
  Stelle und auf Nicht-Athleten erkennt. Einzelne Treffer pro Track sind keine
  belastbare Evidenz.

### Domänenhypothesen, die diese Daten nicht prüfen können

- **Etwa 0,3-s-Sichtfenster in einem ungefähr 1-s-Zyklus (Doppelstockschub):**
  Das Rollski-Material ist Skating (freie Technik), kein Doppelstockschub.
  Die Autokorrelation der Boxhöhe zeigt keine klare Periode; Schicht A ist zu
  zerstückelt, und die Treffer spiegeln das Modell. Weder bestätigt noch
  widerlegt.
- **Phasenverschobene Sichtfenster mehrerer Athleten:** Die Stichprobe enthält
  keine zeitgleichen relevanten Rollski-Tracks (Zufallsstichprobe über
  Segmente). Nicht prüfbar.

Dafür wäre nötig: ein szenenvollständiger Ausschnitt (alle Tracks eines kurzen
Zeitfensters mit mehreren Athleten, möglichst mit Doppelstockschub), alle
30-fps-Bilder mit interpolierten Boxen, und eine **menschliche** Beurteilung
der BIB-Sichtbarkeit je Bild – damit Verdeckung und Modellfehler getrennt
sind.

### Architekturhypothesen (nicht beschlossen)

- Versuche über das verfügbare Gelegenheitsfenster verteilen statt fester
  Frequenz; zeitliche Vielfalt vor Bildqualität.
- Für Rollski eher Gelegenheiten unterhalb der heutigen 18-%-Grenze nutzen
  als dichter abtasten – abhängig von einem Localizer mit weniger
  Fehltreffern.
- Rolle nicht als hartes Gate: Die an der Rolle blockierten relevanten
  Rollski-Tracks werden zu 5/8 (A) bzw. 7/8 (A+B) gefunden. Ohne Gate steigen
  aber die Fehltreffer; Voraussetzung ist ein präziserer Localizer oder eine
  Aggregation über den Track.

### Ablage

`review/temporal_runs/temporal_v1/` enthält `manifest.json`, `report.md`,
`report.json` (versioniert). `frames.jsonl` ist mit Manifest und Auswertung in
`artifacts/temporal-bib-v1-run.tar.zst` archiviert. Die 7025 Crops (144 MB)
sind nicht archiviert: Sie sind aus dem Holdout-Laufarchiv und den
Quellvideos reproduzierbar, jeder Crop-Hash steht in `frames.jsonl`.
