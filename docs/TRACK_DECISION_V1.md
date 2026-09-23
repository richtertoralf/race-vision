# Track-Entscheidung v1 (Offline-Versuch auf dev)

Primärer Ort für den ersten Versuch, aus einzelnen Lesungen eine
Startnummer **je Track** zu bestimmen – die vierte Stufe im Zielbild aus
[OCR_PROBE_V1.md](OCR_PROBE_V1.md#folgerung-für-die-stufen).

**Stand:** Regeln und Kennzahlen festgelegt am 2026-09-23, **bevor**
gemessen wurde (Commit `81c2b09`); gemessen am selben Tag. Nur dev
(`holdout-v1-bibs` dev + `holdout-v1-bibs-dev2`), kein Training, keine neue
Abhängigkeit in Race Vision.

## Frage

Wie oft ergibt eine einfache Zusammenführung der docTR-Lesungen eines Tracks
die richtige Nummer, wie oft eine falsche – und welche Filter senken die
falschen Nummern, ohne zu viele richtige zu verlieren?

## Eingaben

- docTR-Lesungen (`db_resnet50` + `parseq`) aller dev-Bilder aus
  `review/holdout_bib_eval/doctr_probe/dev_all/raw.json`,
- `feasibility_v1`-Boxen aus `review/holdout_bib_eval/feasibility_v1/dev/predictions.json`,
- je Bild die Personenbox im Crop und die Lage des Crops im Videobild.

233 Tracks mit 1, 2 oder 4 Bildern – **nicht** alle Bilder eines Tracks. Der
Versuch misst die Entscheidungslogik, nicht die spätere Pipeline mit
dutzenden Bildern je Track.

## Regeln

**Kandidat:** ein von docTR gelesenes Wort, das nur aus 1–4 Ziffern besteht,
mit Konfidenz ≥ 0,5.

**Filter** (aufeinander aufbauend):

| Variante | Kandidat zählt nur, wenn … |
|---|---|
| F0 | – (jede Zahl im Crop) |
| F1 | sein Mittelpunkt im Torsobereich der **Personenbox** liegt (x 15–85 %, y 15–70 % der Box) |
| F2 | F1, und er kein **fester Bildtext** ist: Seine Box im Videobild überlappt (IoU ≥ 0,5) nicht mit Wörtern aus mindestens 3 anderen Tracks derselben Szene |
| F3 | F2, und sein Mittelpunkt in einer `feasibility_v1`-Box mit Score ≥ 0,05 liegt |

**Zusammenführung je Track:** Konfidenzen je Nummer summieren; die Nummer mit
der höchsten Summe gewinnt; Gleichstand → offen. Zwei Stufen der Evidenz:
**S1** eine Lesung genügt, **S2** die Nummer muss in mindestens zwei Bildern
gelesen sein, sonst offen.

## Wahrheit und Kennzahlen

- **Prüfbare Tracks:** mindestens ein Bild mit lesbarer Ziel-BIB und
  Nummer. Wahr ist jede dort annotierte Nummer (bei widersprüchlichen Nummern
  eines Tracks zählt jede davon; diese Tracks werden getrennt ausgewiesen).
  Ergebnis: richtig, falsch oder offen.
- **Nicht prüfbare Tracks:** keine lesbare Ziel-BIB. Jede ausgegebene Nummer
  ist unbelegt; getrennt nach „Ziel-BIB sichtbar, aber unlesbar“ (die Nummer
  könnte stimmen) und „keine Ziel-BIB sichtbar“ (die Nummer ist sicher
  falsch).

Berichtet wird je Variante: richtig, falsch und offen auf prüfbaren Tracks;
ausgegebene Nummern auf nicht prüfbaren Tracks; alles je Quelle.

Reproduktion: `.venv/bin/python review/track_decision_probe.py`, Ergebnisse
in `review/holdout_bib_eval/track_decision_v1/dev/metrics.json`.

## Ergebnisse (gemessen am 2026-09-23)

233 Tracks: 42 prüfbar (1 davon mit widersprüchlichen menschlichen Nummern),
50 mit sichtbarer, aber unlesbarer Ziel-BIB, 141 ohne sichtbare Ziel-BIB.

| Variante | prüfbar: richtig | falsch | offen | unlesbare Ziel-BIB: Nummer ausgegeben | ohne Ziel-BIB: Nummer ausgegeben (sicher falsch) |
|---|---:|---:|---:|---:|---:|
| F0/S1 | 29 | 3 | 10 | 0 | 21 |
| F1/S1 | 29 | 2 | 11 | 2 | 14 |
| **F2/S1** | **30** | **2** | 10 | 1 | **4** |
| F3/S1 | 29 | 2 | 11 | 1 | 5 |
| F0/S2 bis F3/S2 | 5–7 | 0 | 35–37 | 0 | 0–4 |

Nach Quelle (F2/S1): Crosslauf 13 richtig, 1 falsch, 3 offen, 4 falsche
Nummern ohne Ziel-BIB; Rollski 17 richtig, 1 falsch, 7 offen, keine falsche
Nummer ohne Ziel-BIB.

- **Ohne Filter** gibt jeder siebte Track ohne sichtbare Ziel-BIB eine Nummer
  aus (21 von 141), fast nur bei Crosslauf. Darunter sind echte Startnummern
  **anderer** Athleten aus Einblendungen (562, 507, 547, 423) – der
  gefährlichste Fehler, weil die Nummer plausibel ist.
- **Der Filter für festen Bildtext (F2)** entfernt alle diese
  Einblendungsnummern, ohne eine richtige Nummer zu kosten (30 statt 29
  richtig). Er braucht weder Training noch Wissen über die Quelle, nur
  mehrere Tracks derselben Szene.
- **Die Stützung durch `feasibility_v1` (F3)** bringt nichts zusätzlich.
- **Alle verbleibenden falschen Nummern außer einer sind ein- oder
  zweistellige Teillesungen** (413 → 13, 79 → 9, dazu „0“ und „1“); die
  Ausnahme ist 163 auf einem Track ohne sichtbare Ziel-BIB.
- **S2** (Nummer in mindestens zwei Bildern) vermeidet falsche Nummern
  fast vollständig, ist bei 1–2 Bildern je Track aber zu streng: 5–7 statt
  30 richtige.
- **Offen** bleiben 10 prüfbare Tracks; das sind im Wesentlichen die von
  docTR nicht gefundenen BIBs (vgl. [OCR_PROBE_V1.md](OCR_PROBE_V1.md)).

## Deutung

- Mit F2/S1 entsteht bei 30 von 42 Tracks (71 %) mit lesbarer Nummer die
  richtige Nummer. Von 37 ausgegebenen Nummern sind 30 richtig, 6 sicher
  falsch, 1 nicht prüfbar. Das ist ohne jedes Training und auf schwachem
  Material erreicht.
- Die restlichen Fehler haben ein gemeinsames Muster (zu kurze Nummern). Eine
  Plausibilitätsprüfung gegen die **Startliste** – im Rennbetrieb vorhanden –
  würde sie voraussichtlich abfangen (*Hypothese*, auf diesen Daten nicht
  prüfbar, weil keine Startlisten vorliegen).
- In der echten Pipeline liegen je Track viele Bilder vor statt 1–4. Dann wird
  eine Mehrfachbestätigung wie S2 tragfähig; der Versuch zeigt, dass sie
  falsche Nummern fast vollständig verhindert. Wie viele Bilder nötig sind,
  beantwortet dieser Versuch nicht ([TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md)).

## Grenzen

- 42 prüfbare Tracks; Unterschiede von ein bis zwei Tracks zwischen Varianten
  sind nicht belastbar.
- Nur 1–4 zufällig gewählte Bilder je Track.
- Die Regeln wurden vor der Messung festgelegt, aber auf demselben dev
  gemessen, das auch für ihre Entwicklung dient; ein Test auf unabhängigen
  Daten steht aus.
