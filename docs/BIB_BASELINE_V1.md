# BIB-Baseline `feasibility_v1` auf `holdout-v1-bibs` (dev)

Primärer Ort für die Ausgangsmessung des BIB-Localizers `feasibility_v1`
gegen die menschliche Ground Truth `holdout-v1-bibs` und die daraus
abgeleiteten Schlüsse. Regeln und Kennzahlen stehen in
[BIB_EVALUATION.md](BIB_EVALUATION.md), der Annotationssatz in
[BIB_DATASET.md](BIB_DATASET.md).

**Stand:** gemessen am 2026-09-23, **nur dev** (144 Bilder, 76 Tracks). Der
Testteil wurde nicht ausgewertet; das Testbuch bleibt leer.

Reproduktion:

```bash
.venv/bin/python review/holdout_bib_eval.py \
    --checkpoint review/bib_runs/feasibility_v1/best --name feasibility_v1
```

Ergebnisse: `review/holdout_bib_eval/feasibility_v1/dev/metrics.json` und
`examples.html` (jedes Bild mit BIB oder Vorhersage, Boxen eingezeichnet). Die
Vorhersagen (`predictions.json`, alle Boxen ab Score 0,01) werden in etwa 70 s
neu erzeugt und nicht eingecheckt.

Kennzeichnung: **gemessen** = direkt aus Daten; **gedeutet** = Schluss aus
Messung und Sichtung; **Hypothese** = noch zu prüfen.

## Zahlen

Die Stichprobe ist klein: 45 Ziel-BIBs, davon 18 lesbar. Die Intervalle sind
entsprechend breit (95 %, Wilson bzw. Bootstrap über Tracks).

| Kennzahl (dev, Schwelle 0,10) | Wert |
|---|---|
| AP50 Ziel-BIB (IoU ≥ 0,5) | 0,22 – zum Vergleich `bib-dataset-v1` test: 0,79 |
| Precision aller Vorhersagen | ≈ 0,26 – `bib-dataset-v1` test: 0,78 |
| Recall Ziel-BIB | 19/45 = 42 % (IoU ≥ 0,5), 21/45 = 47 % (IoU ≥ 0,3) |
| Recall lesbare Ziel-BIB | 12/18 = 67 % |
| Recall nicht lesbare Ziel-BIB | 7/27 = 26 % (IoU ≥ 0,5) |
| Recall Schicht A / B | 13/18 = 72 % / 6/27 = 22 % |
| Fehltreffer je Bild | 0,42; auf Bildern ohne BIB 0,46; 23 von 98 Bildern ohne BIB haben mindestens einen |
| Primärkennzahl (Recall bei ≤ 0,10 Fehltreffern je Bild) | 22 % (Schwelle 0,143; Bootstrap 9–36 %) |
| BIBs anderer Personen gefunden | 2/8 |

Recall nach Höhe der Ziel-BIB (IoU ≥ 0,5): 12–16 px 1/11, 16–22 px 5/16,
≥ 22 px 12/17.

Nach Pipeline-Schicht und Quelle (IoU ≥ 0,3, Schwelle 0,10):

| Schicht | Quelle | Bilder | Ziel-BIB gefunden | davon lesbar | Fehltreffer je Bild |
|---|---|---:|---:|---:|---:|
| `reference` | Crosslauf | 23 | 6/10 | 3/3 | 0,13 |
| `reference` | Rollski | 24 | 5/10 | 3/6 | 0,25 |
| `role_blocked` | Crosslauf | 22 | 2/2 | 1/1 | **1,18** |
| `role_blocked` | Rollski | 24 | 4/9 | 4/7 | 0,29 |
| `small_only` | Crosslauf | 17 | 0/0 | – | 0,06 |
| `small_only` | Rollski | 20 | 3/12 | 0/0 | 0,50 |

**Operative Trefferregel** (Score ≥ 0,10, Mittelpunkt in der Torsozone,
verwendet im Holdout-Review und in der temporalen Studie): 37 Bilder mit
Treffer, davon ist die beste Box in 19 Fällen die Ziel-BIB und in 18 Fällen
**keine BIB**. Bei Crosslauf sind es 6 echte gegenüber 11 falschen.

## Erweitertes dev (holdout-v1-bibs dev + dev2)

Nach der Erweiterung ([BIB_DATASET.md](BIB_DATASET.md#holdout-v1-bibs-dev2))
enthält dev 460 Bilder aus 233 Tracks mit 179 Ziel-BIBs, davon 65 lesbar. Die
Zahlen oben (144 Bilder) bleiben als erste Messung stehen. Beide Teile liefern
dasselbe Bild (Recall bei 0,10: 47 % bzw. 46 %).

| Kennzahl (IoU ≥ 0,3, Schwelle 0,10, 95 %-Intervall) | gesamt | Crosslauf | Rollski |
|---|---|---|---|
| Recall Ziel-BIB | 82/179 = 46 % (39–53) | 37/74 = 50 % | 45/105 = 43 % |
| Recall lesbare Ziel-BIB | 48/65 = **74 %** (62–83) | 20/21 = **95 %** | 28/44 = **64 %** |
| Recall nicht lesbare Ziel-BIB | 34/114 = 30 % | 17/53 | 17/61 |
| Recall Schicht A / B | 59 % / 32 % | 65 % / 23 % | 53 % / 35 % |
| Fehltreffer je Bild (ohne BIB) | 0,37 (0,46) | 0,48 (0,60) | 0,27 (0,28) |
| Primärkennzahl (IoU ≥ 0,5, ≤ 0,10 Fehltreffer je Bild) | 23 % (Bootstrap 16–30) | 24 % | 31 % |
| operative Treffer, davon keine BIB | 122, davon 45 | 59, davon 27 | 63, davon 18 |

*Gedeutet:* Auf Crosslauf-Startnummern (Papier, weiß) findet `feasibility_v1`
lesbare BIBs fast immer; die Schwäche liegt bei den Rollski-Westen und bei
Fehltreffern auf Crosslauf-Einblendungen. Das bestätigt Befund 4 mit
belastbarer Zahl.

**Lesbarkeit nach BIB-Höhe** (modellfrei, alle 718 annotierten Bilder, 257
Ziel-BIBs): unter 17 px 10/103 lesbar, 17–20 px 9/33, 20–26 px 32/52, ab 26 px
49/69. Rollski-Westen sind schon ab 14–17 px teilweise lesbar (10/30), weil die
Ziffern die Fläche stärker ausfüllen.

## Befunde

### 1. Die Generalisierung ist das Hauptproblem, nicht Feinheiten der Pipeline

*Gemessen:* Auf neuen Quellen fällt AP50 von 0,79 auf 0,22, die Precision von
0,78 auf etwa 0,26.

*Gedeutet:* Der Test in `bib-dataset-v1` hat die Leistung deutlich
überschätzt, weil er dieselben Quellen verwendet. `feasibility_v1` ist auf
neuem Material ein schwacher Detektor.

### 2. Die Scores sind zusammengedrückt, jede feste Schwelle ist fragil

*Gemessen:* Getroffene Ziel-BIBs haben einen Median-Score von 0,089, also
**unter** der Betriebsschwelle 0,10; der höchste Score im ganzen Satz liegt
bei 0,25. Fehltreffer je Bild: Schwelle 0,07 ergibt 1,6, 0,10 ergibt
0,41, 0,143 ergibt 0,10. Bei 0,05 erreicht der Recall 71 %, dann aber mit 4,6 Fehltreffern je
Bild. In 25 von 45 Bildern ist die Ziel-BIB die bestbewertete Box.

*Gedeutet:* Die Schwelle 0,10 liegt mitten im Rauschen. Kleine Änderungen an
Material oder Modell verschieben das Verhältnis von Recall und Fehltreffern
stark. Modelle lassen sich deshalb nur über Arbeitspunkte vergleichen, nicht
über eine gemeinsame feste Schwelle – so ist die Primärkennzahl bereits
angelegt.

### 3. Fehltreffer: Einblendungen und Nicht-Athleten

*Gemessen:* 33 der 59 Fehltreffer liegen in `role_blocked` (Crosslauf
1,18 je Bild); in `reference` sind es 0,13–0,25 je Bild.

*Gesichtet:* Die bestbewerteten Fehltreffer liegen auf TV-Einblendungen
(Ergebnislisten mit **Startnummern**, Zeiten), auf Werbe- und Aufdruckflächen
sowie auf Zuschauern und Helfern mit Warnweste.

*Gedeutet:* Einblendungen sind ein Artefakt von YouTube-Mitschnitten. Bei
eigenen Kameras fallen sie weg; für diese Quellen verfälschen sie aber das
Maß und würden später falsche Nummern liefern. Das Rollen-Gate ist bei
Crosslauf **nützlich**: Es hält Material mit hoher Fehltrefferrate und kaum
Ziel-BIBs (2 in 22 Bildern) fern. Bei Rollski verliert es dagegen lesbare
BIBs (7 lesbare in 24 Bildern `role_blocked`). Die frühere Aussage „das
Rollen-Gate verliert relevante Tracks“ gilt also für Rollski, nicht allgemein.

### 4. Fehlschläge: meist kleine, unlesbare BIBs – aber auch klare Modellfehler

*Gemessen* (IoU ≥ 0,3): 24 Ziel-BIBs verpasst, davon 18 nicht lesbar und überwiegend
kleiner als 18 px. Sechs lesbare BIBs verpasst, fünf davon 21–34 px hoch.

*Gesichtet:* Die großen Fehlschläge sind gut lesbare Rollski-Westen mit großen
Ziffern (Sponsorenaufdruck darüber, gestreifter Hintergrund). Das Modell gibt
ihnen 0,02–0,07 und einer anderen Fläche im selben Bild mehr.

*Gedeutet:* Unter etwa 16 px ist ein Fehlschlag für das Produkt fast
belanglos, weil die Nummer dort ohnehin nicht lesbar ist. Die großen
Fehlschläge sind ein echtes Generalisierungsproblem: Eine neue
Startnummerngestaltung wird nicht erkannt. *Hypothese:* 168 Trainingsbilder
aus drei Quellen mit wenigen Startnummerngestaltungen und eingefrorenem
Backbone reichen nicht, um „Startnummer“ allgemein zu lernen.

### 5. Lesbarkeit hängt an etwa 20 px BIB-Höhe, nicht an der Bildhöhe

*Gemessen* (modellfrei, alle 402 Bilder, 123 Ziel-BIBs): Der Anteil lesbarer
BIBs nach BIB-Höhe ist unter 16 px 1/39, bei 16–20 px 7/27, bei 20–25 px 13/18,
ab 25 px 32/39 – bei beiden Quellen ähnlich. Die BIB ist im Median 11 % so hoch
wie die Person.

*Gedeutet:* Lesbar wird es ab etwa 180 px Personenhöhe. Die 18-%-Grenze ist
bildhöhenabhängig: Bei 720p entspricht sie 130 px (BIB ≈ 14 px, unlesbar), bei
1080p 194 px. Für das Lesen gehört die Grenze in **Pixel der Person**, nicht in
Anteil der Bildhöhe. Für das Lokalisieren (BIB vorhanden, Zeitpunkt) sind auch
kleinere Personen nützlich. Die frühere Erkenntnis „Schicht B rettet
Rollski-Tracks“ betrifft deshalb nur das Lokalisieren: Bei Crosslauf war in
Schicht B keine BIB lesbar (0/70), bei Rollski 11/105.

### 6. BIBs anderer Personen: selten, aber strukturell

*Gemessen* (modellfrei, alle 402 Bilder): 21 von 144 BIB-Boxen (15 %) gehören
zu einer anderen Person, in 19 Bildern; in 11 davon ist auch die Ziel-BIB zu
sehen. 8 der 21 liegen mit dem Mittelpunkt in der Torsozone, die heute
zuordnet. Median-Höhe 21 px, also oft lesbar groß.

*Gedeutet:* Das ist kein Randfehler des Localizers. Der Localizer macht hier
nichts falsch: Er findet eine echte BIB. Falsch wäre erst die Zuordnung zur
Person. Die Torsozone kann eine fremde BIB, die vor oder neben dem Körper der
Zielperson liegt, nicht erkennen. Die Zuordnung BIB → Person ist deshalb eine
**eigene Stufe** (BIB-Box gegen alle Personenboxen im Bild, Verdeckung,
Konsistenz über den Track) und wird vor allem bei Gruppen wichtig. In der
Evaluation zählen Treffer auf fremde BIBs nicht als Fehltreffer, werden aber
getrennt berichtet (so bereits in [BIB_EVALUATION.md](BIB_EVALUATION.md)).

## Was heißt das für frühere Annahmen?

| Annahme | Stand nach dieser Messung |
|---|---|
| `feasibility_v1` lokalisiert BIBs zuverlässig (Test 0,79 AP) | **korrigiert:** auf neuen Quellen AP 0,22; der alte Test misst nur innerhalb der Quellen |
| Der „Localizer-Treffer“ zeigt eine sichtbare BIB an | **eingeschränkt:** etwa die Hälfte der operativen Treffer ist keine BIB (Crosslauf 11 von 17) |
| Das Rollen-Gate verliert relevante Tracks | **differenziert:** bei Rollski ja (lesbare BIBs), bei Crosslauf schützt es vor Fehltreffern |
| Schicht B (10–18 %) lohnt sich | **differenziert:** für Lokalisieren teilweise, für Lesen kaum; die Grenze gehört in Pixel |
| Mehr Bilder je Track helfen | unverändert: Engpass ist das Modell, nicht die Abtastung ([TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md)) |
| Die Zuordnung zur Person ergibt sich aus der Torsozone | **korrigiert:** 15 % der BIB-Boxen gehören zu anderen Personen, ein Teil davon in der Torsozone |

## Grenzen dieser Messung

- **dev ist klein.** Mit 45 Ziel-BIBs (18 lesbar) unterschied dev nur
  Modelle mit etwa 20 Prozentpunkten Abstand; nach der Erweiterung (179 bzw.
  65) liegt die Grenze bei etwa 10–15 Prozentpunkten.
- Der Arbeitspunkt der Primärkennzahl wird auf denselben Daten gewählt, auf
  denen er gemessen wird. Das ist optimistisch, für Vergleiche aber fair.
- YouTube-Material (720p AV1 mit 0,9 Mbit/s bzw. 1080p mit 1,9 Mbit/s) mit
  Einblendungen. Im geplanten Betrieb ist das Material nach Angabe des
  Projekts besser (1080p, 25 oder 50 fps, höhere Bitrate, bessere
  Kamerapositionen); auch früheres Material war schwach (Bräunsdorf etwa
  0,6 Mbit/s wegen schlechten Mobilfunks, ein Rollski-Wettkampf in Oberhof
  720p mit einfacher Kamera). Die Zahlen hier sind eher eine Untergrenze.
- Eine annotierende Person, keine Doppelannotation.
