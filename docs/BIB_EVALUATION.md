# BIB-Evaluation

Primärer Ort dafür, wie Localizer-Modelle bewertet und verglichen werden:
Rolle der Datensätze, Trennung von Entwicklung und Test, Kennzahlen und das
Testbuch. Annotationsregeln und Datensätze selbst stehen in
[BIB_DATASET.md](BIB_DATASET.md).

**Stand:** Design festgelegt am 2026-09-23, **bevor** Urteile für
`holdout-v1-bibs` entstanden sind. Die Auswertungssoftware für diese Regeln
folgt, sobald die Annotation vorliegt; sie darf die Regeln nicht ändern, ohne
dass das hier als neue Fassung vermerkt wird.

## Datensätze und ihre Rolle

| Satz | Herkunft | Rolle |
|---|---|---|
| `bib-dataset-v1` train | Entwicklungsquellen (720p) | Training |
| `bib-dataset-v1` val | dieselben Quellen | Checkpoint-Wahl innerhalb eines Trainingslaufs |
| `bib-dataset-v1` test | dieselben Quellen | Kontrolle innerhalb der Quellen; kein Maß für neue Quellen |
| `holdout-v1-bibs` dev | Holdout-Quellen, eigene Segmentgruppen | Modellwahl und Entwicklung auf neuen Quellen, beliebig oft |
| `holdout-v1-bibs` test | Holdout-Quellen, andere Segmentgruppen | unabhängige Bewertung, nur nach Testbuch |
| Holdout v2 (Issue [#4](https://github.com/richtertoralf/race-vision/issues/4)) | neue Quelle, noch nicht annotiert | spätere externe Prüfung, nicht für Entwicklung vorgesehen |

`holdout-v1-bibs` wird **nie** zum Training verwendet, weder dev noch test.
Braucht ein Training Material aus diesen Quellen, entsteht dafür ein eigener
Annotationssatz aus anderen Segmenten.

## Trennung von Entwicklung und Test

Ein kleiner Datensatz wird schnell zum Validierungssatz, wenn man auf ihm
wiederholt auswählt. Deshalb:

1. **Getrennt nach Zeit und Person.** dev und test bestehen aus
   verschiedenen, zeitlich getrennten Segmentgruppen (Rollski: Männer dev,
   Frauen test; Erdmannsdorf: `active2`/`active3` dev, übrige test), damit
   dieselben Athleten nicht auf beiden Seiten stehen.
2. **Alle Entscheidungen auf dev.** Modellwahl, Schwelle bzw. Arbeitspunkt,
   Augmentierung, Eingangsgröße und Trainingsrezept werden ausschließlich auf
   dev (und `bib-dataset-v1` val) getroffen.
3. **Test nur für bereits gewählte Modelle.** Je Versuchsreihe wird höchstens
   ein Modell auf test ausgewertet, nachdem es auf dev festgelegt wurde.
4. **Testbuch.** Jede Auswertung auf test wird unten eingetragen – Datum,
   Modell, Checkpoint-Hash, Commit, Ergebnis – auch wenn sie enttäuscht. Eine
   Änderung nach einem Testergebnis beginnt eine neue Versuchsreihe und wird
   als solche eingetragen.
5. **Ablaufdatum.** Nach etwa fünf Einträgen oder wenn Entscheidungen
   erkennbar vom Testergebnis getrieben wurden, gilt test als verbraucht;
   unabhängige Aussagen braucht dann einen neuen Satz (Holdout v2).

Die Urteile liegen für alle Bearbeiter offen; die Trennung beruht auf dieser
Disziplin und dem Testbuch, nicht auf Geheimhaltung.

## Zuordnung einer Vorhersage

Jede Box der Ground Truth trägt, ob sie zur **Zielperson** gehört (die Person
in der Tracker-Box, um die der Crop geschnitten ist) oder zu einer **anderen
Person**. Eine Vorhersage wird der Ground Truth mit IoU ≥ 0,5 zugeordnet,
eindeutig und gierig nach Score (wie in `review/bib_eval.py`):

| Ergebnis | Bedeutung |
|---|---|
| Treffer Zielperson | richtige BIB am richtigen Ort |
| Treffer andere Person | richtig lokalisiert, aber für diesen Track die falsche Nummer – zählt nicht als Fehltreffer der Lokalisierung, wird aber getrennt als Zuordnungsrisiko berichtet |
| Fehltreffer | keine BIB an dieser Stelle (Aufdruck, Einblendung, Körper, Ausrüstung …) |
| verpasste Ziel-BIB | Ziel-BIB ohne zugeordnete Vorhersage |

Bilder mit `unclear` gehen nicht ein. Bilder mit markierter fehlerhafter
Personenbox werden getrennt berichtet und nicht zur Zielperson gezählt.

## Kennzahlen

Jeweils getrennt nach Quelle (Crosslauf, Rollski), nach Größenschicht
(A ≥ 18 %, B 10–18 % Personenhöhe) und nach dev bzw. test; Unsicherheit als
95-%-Intervall aus einem Bootstrap über **Tracks**, weil Bilder desselben
Tracks nicht unabhängig sind.

**Primär (für Modellwahl auf dev):** Recall der Ziel-BIB bei höchstens
0,10 Fehltreffern je Bild. Der Arbeitspunkt wird je Modell über den Score
gewählt; das macht Modelle mit unterschiedlich kalibrierten Scores
vergleichbar. Am selben Arbeitspunkt wird der Recall der **lesbaren**
Ziel-BIBs gleichrangig berichtet: Er misst, was für das spätere Lesen der
Nummer zählt; der Recall aller Ziel-BIBs misst das Lokalisieren.

**Sekundär:**

- AP50 über alle BIBs (Zielperson und andere)
- Recall der Ziel-BIB getrennt nach lesbar und nicht lesbar
- Fehltreffer je Bild auf Bildern ohne BIB und auf Bildern mit BIB
- Anteil der Vorhersagen auf BIBs anderer Personen
- Recall der Ziel-BIB nach Höhe der Ziel-BIB-Box in Pixeln
- alles zusätzlich bei IoU ≥ 0,3: Ziel-BIBs sind oft nur 12–20 px hoch, dort
  senkt ein Versatz von ein bis zwei Pixeln die IoU unter 0,5
- Recall und Fehltreffer je Pipeline-Schicht und Quelle
- die operative Trefferregel (Score ≥ 0,10, Mittelpunkt in der Torsozone)
  gegen die Wahrheit, damit frühere Auswertungen mit dieser Regel einordenbar
  bleiben

**Ohne Modell, aus der Annotation allein:**

- Anteil der Bilder mit sichtbarer Ziel-BIB je Quelle, Schicht und
  Pipeline-Schicht (`reference`, `role_blocked`, `lifecycle_blocked`,
  `small_only`)
- Anteil lesbarer Ziel-BIBs je Größe
- Anteil der Bilder mit BIBs anderer Personen

## Umsetzung und Fassungen

`review/holdout_bib_eval.py` setzt diese Regeln um; ohne Schalter nur auf
dev, test nur mit `--split test --testbook`. Ergebnisse unter
`review/holdout_bib_eval/<modell>/<split>/`.

- **Fassung 1** (2026-09-23, vor den Urteilen): wie oben ohne die folgenden
  Ergänzungen.
- **Fassung 2** (2026-09-23, nach der Annotation, vor jeder Modellwahl; nur
  dev gesehen): Recall lesbarer Ziel-BIBs gleichrangig zur Primärkennzahl;
  IoU ≥ 0,3 als zusätzliche Auswertung; Aufschlüsselung nach Pipeline-Schicht;
  Prüfung der operativen Trefferregel. Begründung und Baseline:
  [BIB_BASELINE_V1.md](BIB_BASELINE_V1.md).

## Grenzen

- Zwei Quellen, zwei Sportarten; klassische Technik fehlt.
- Die Wahrheit ist ein menschliches Urteil einer Person; keine Doppelannotation.
- Je Track höchstens zwei Bilder: Die Bewertung gilt Einzelbildern, nicht der
  Frage, wie oft ein Track versucht werden muss (dazu
  [TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md)).
- dev enthält 45 Ziel-BIBs, davon 18 lesbar. Unterschiede zwischen Modellen
  unter etwa 20 Prozentpunkten sind damit nicht sicher zu erkennen.
- Die Schichten sind nicht proportional gezogen. Anteile über Schichten hinweg
  nur gewichtet mit den Populationsgrößen im Manifest zusammenfassen.

## Testbuch

| Datum | Versuchsreihe | Modell / Checkpoint | Commit | Ergebnis test |
|---|---|---|---|---|
| – | – | – | – | noch keine Auswertung |
