# Track-Entscheidung v1 (Offline-Versuch auf dev)

Primärer Ort für den ersten Versuch, aus einzelnen Lesungen eine
Startnummer **je Track** zu bestimmen – die vierte Stufe im Zielbild aus
[OCR_PROBE_V1.md](OCR_PROBE_V1.md#folgerung-für-die-stufen).

**Stand:** Regeln und Kennzahlen festgelegt am 2026-09-23, **bevor**
gemessen wurde. Nur dev (`holdout-v1-bibs` dev + `holdout-v1-bibs-dev2`),
kein Training, keine neue Abhängigkeit in Race Vision.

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

## Ergebnisse

Folgen nach der Messung.
