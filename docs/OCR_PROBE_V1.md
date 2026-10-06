# OCR-Architekturversuch v1 (docTR auf `holdout-v1-bibs` dev)

Primärer Ort für den Versuch, ob ein vortrainiertes Text-/OCR-Modell auf
unseren Personen-Crops Startnummern ohne eigens trainierten BIB-Localizer
finden und lesen kann, und für die daraus abgeleitete Stufentrennung.
Ausgangsmessung des Localizers: [BIB_BASELINE_V1.md](BIB_BASELINE_V1.md).

**Historischer Versuchsstand:** Versuch am 2026-09-23, **nur dev**. docTR war
in diesem Versuch **keine**
Abhängigkeit von Race Vision: Es lief in einer getrennten Umgebung, die torch
aus `.venv` mitbenutzt; `requirements.txt` und `.venv` sind unverändert. Die
Modellgewichte liegen im Cache des Benutzers (`~/.cache/doctr`).

**Einordnung 2026-10-06:** Später wurde docTR als optionaler Leser im
Livepfad eingebunden (`requirements-ocr.txt`). Das verändert weder diesen
dev-Versuch noch seine Transkriptionsherkunft. Aktueller Echtzeitnachweis:
[LIVE_TEST_V2.md](LIVE_TEST_V2.md); Verlauf aller Untersuchungen:
[ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md).

## Frage

Braucht Race Vision eine spezialisierte BIB-Localization vor dem Lesen, oder
findet und liest ein vortrainiertes OCR-Modell auf Personen-Crops bereits
genug Startnummern?

## Aufbau

`review/ocr_probe_doctr.py` (`infer` in der docTR-Umgebung, `report` in
`.venv`), docTR 1.1.0, Erkenner `parseq` (allgemeines Alphabet, nicht auf
Ziffern beschränkt), Standardeinstellungen, keine Anpassung an unsere Daten.

| Bedingung | Was sie misst |
|---|---|
| `oracle` | Lesen allein: Erkenner auf der menschlichen BIB-Box (+15 % Rand) – Obergrenze bei perfekter Lokalisierung |
| `e2e_fast_base`, `e2e_db_resnet50` | docTR vollständig: Textdetektion und Erkenner auf dem ganzen Personen-Crop |
| `v1top` | spezialisierter Localizer + allgemeiner Erkenner: Erkenner auf der bestbewerteten `feasibility_v1`-Box in der Torsozone |

**Wahrheit für das Lesen:** Die 18 lesbaren Ziel-BIBs auf dev wurden
**vor** jeder OCR-Ausgabe von Claude aus vergrößerten Ausschnitten abgelesen
(eingecheckt vor dem Lauf, Commit `c3dc005`) und danach von der annotierenden
Person bestätigt bzw. korrigiert
(`review/annotation_sets/holdout_v1_bibs/transcriptions_dev.json`, Feld
`claude_reading` = ursprüngliche Lesung). Korrigiert wurden Bild 325 (88 → 80)
und Bild 92 (31 → „81 oder 87“); Bild 92 gilt als unsicher, eine der beiden
Lesungen zählt als richtig.

Ein Wort gilt als auf einer BIB, wenn sein Mittelpunkt in der menschlichen
BIB-Box liegt (10 % Toleranz). Richtig gelesen heißt: Die Ziffern des Gelesenen
sind genau die Nummer.

## Ergebnisse (gemessen)

**Lesen der 18 lesbaren Ziel-BIBs:**

| Bedingung | richtig | davon sicher transkribiert |
|---|---:|---:|
| `oracle` (perfekte Box) | 12/18 | 12/17 |
| `e2e_db_resnet50` | 11/18 | 11/17 |
| `e2e_fast_base` | 7/18 | 7/17 |
| `v1top` | 7/18 | 7/17 |

**docTR-Detektion als Localizer** (irgendein Wort auf der BIB):

| | `db_resnet50` | `fast_base` | zum Vergleich `feasibility_v1` bei 0,10 |
|---|---:|---:|---:|
| lesbare Ziel-BIBs | 14/18 | 11/18 | 12/18 |
| nicht lesbare Ziel-BIBs | 3/27 | 2/27 | 7/27 |
| BIBs anderer Personen | 1/8 | 2/8 | 2/8 |

**Was docTR sonst liest** (`db_resnet50`, 144 Bilder): 286 Wörter außerhalb
jeder BIB, davon 71 reine Zahlen. 27 Zahlen liegen in der Torsozone, aber
nicht auf der Ziel-BIB, verteilt auf 13 Bilder. Sie stammen fast alle aus
**Erdmannsdorf-TV-Einblendungen** (Ergebnislisten und Namenseinblendungen mit
echten Startnummern wie 577, 424, 501, 507, Jahreszahlen 1990/2000), gelesen
mit Konfidenz 1,00. Aufdrucke auf Kleidung erzeugen überwiegend Wörter, kaum
Zahlen. Bei Rollski kommt fast keine fremde Zahl vor.

**Fehler beim Lesen** (`oracle`): Buchstaben statt Ziffern bei unscharfen
Nummern (`BUS`, `Baur`, `Ra`, `Bet`), Ziffernverwechslungen (81/87 → 37,
507 → 501).

**`v1top`:** Die beste `feasibility_v1`-Box in der Torsozone liegt bei 13 von
18 lesbaren Ziel-BIBs auf der BIB, gelesen werden davon nur 7. Die Boxen sind
für das Lesen zu ungenau oder schneiden Ziffern ab.

**Rechenzeit** (CPU, Entwicklungs-VM): `db_resnet50` vollständig ≈ 1,9 s je
Crop, `fast_base` ≈ 1,2 s, Erkenner allein auf einer Box ≈ 0,07 s; zum
Vergleich `feasibility_v1` ≈ 0,43 s. docTR skaliert jeden Crop auf 1024 px;
kleinere Eingangsgrößen wurden nicht versucht.

## Deutung

1. **Für lesbare BIBs ist die Lokalisierung nicht der Engpass.** Ein
   allgemeiner Textdetektor ohne jedes BIB-Training findet 14 der 18 lesbaren
   Ziel-BIBs und liest 11 davon richtig – fast so viel wie mit perfekter Box
   (12). Der Engpass beim Lesen ist der Erkenner selbst (Buchstaben statt
   Ziffern, Verwechslungen).
2. **Ein allgemeiner Textdetektor findet nur Lesbares.** Nicht lesbare BIBs
   findet er kaum (3/27). Für die Frage „ist jetzt eine BIB sichtbar?“ – etwa
   um den richtigen Zeitpunkt für einen weiteren Leseversuch zu wählen –
   liefert ein BIB-Localizer mehr.
3. **Die eigentliche Schwäche eines allgemeinen OCR ist die Unterscheidung
   von Text.** Es liest alles, auch Einblendungen mit echten Startnummern, und
   mit höchster Konfidenz. Ohne Filter würde das falsche Nummern erzeugen.
   Einblendungen sind eine Eigenschaft der Quelle (feste Bildbereiche bei
   Mitschnitten), keine Eigenschaft der Person.
4. **Die Geometrie eines Localizers muss zum Lesen passen.** `feasibility_v1`
   trifft die BIB oft, aber seine Box taugt schlechter zum Lesen als die
   menschliche Box.

**Hypothese**, noch nicht geprüft: Kleinere Eingangsgrößen würden docTR
deutlich schneller machen, ohne lesbare BIBs zu verlieren. Die zweite
Hypothese (Ziffernmaske) ist im folgenden Abschnitt geprüft und widerlegt.

## Nachmessung: erweitertes dev und Ziffernmaske

Auf dem erweiterten dev (460 Bilder, 65 lesbare Ziel-BIBs mit Nummer; Nummern
aus `holdout-v1-bibs-dev2` bzw. `transcriptions_dev.json`), nur noch mit
`db_resnet50`. Jede Lesung zusätzlich mit **Ziffernmaske**: Die Ausgabeschicht
des Erkenners lässt beim Dekodieren nur Ziffern und Wortende zu (echtes
eingeschränktes Dekodieren, kein nachträgliches Umdeuten). Ergebnisse unter
`review/holdout_bib_eval/doctr_probe/dev_all/`; die erste Messung oben bleibt
in `doctr_probe/dev/`.

| Bedingung | richtig gelesen | mit Ziffernmaske | Crosslauf | Rollski |
|---|---:|---:|---:|---:|
| docTR komplett | 41/65 = 63 % | 41/65 | 17/21 | 24/44 |
| perfekte Box + Erkenner | 39/65 = 60 % | 40/65 | 11/21 | 28/44 |
| `feasibility_v1`-Box + Erkenner | 28/65 = 43 % | 27/65 | 8/21 | 20/44 |

- **Ziffernmaske: kein Gewinn** (±1). Die Lesefehler sind echte
  Ziffernverwechslungen und Teillesungen, keine Buchstaben-statt-Ziffer-Fehler.
- **Fehlerzerlegung docTR komplett:** 41 richtig, 14 BIBs nicht gefunden,
  10 gefunden, aber falsch – meist Teillesungen (79 → 9, 413 → 13) oder
  zusätzliche Ziffern (585 → 1585).
- **Detektion:** 51/65 lesbare Ziel-BIBs gefunden (78 %; `feasibility_v1`
  bei 0,10: 74 %), nicht lesbare 7/114 (`feasibility_v1`: 30 %), BIBs anderer
  Personen 2/23.
- **Fremde Zahlen:** 59 Zahlen in der Torsozone, die nicht auf der Ziel-BIB
  stehen, in 35 von 460 Bildern (8 %), weiterhin überwiegend Einblendungen.
- **Track-Ebene:** Von 42 Tracks mit mindestens einer lesbaren Ziel-BIB wird
  bei 32 (76 %) die Nummer in mindestens einem der höchstens vier Bilder
  richtig gelesen – ohne jede Zusammenführung über die Zeit.
- **Die perfekte Box ist nicht die beste Lesebox:** Bei Crosslauf liest der
  Erkenner auf der eigenen, engen Wortbox von docTR 17/21, auf der
  menschlichen BIB-Box mit Rand nur 11/21. Die Box für das Lesen sollte die
  Ziffern umfassen, nicht die ganze Startnummer.

**Nebenbefund – Nummernkonflikte innerhalb eines Tracks:** In 5 Tracks
tragen verschiedene Bilder verschiedene menschliche Nummern. Gesichtet: 1 Fall
ist ein Identitätswechsel des Trackers (112/113, zwei verschiedene Personen
im stehenden Rollski-Start, 35 s auseinander), 3 Fälle sind vermutlich
Fehllesungen der annotierenden Person auf kleinen oder unscharfen Bildern
(542/562, 85/86, 88/80), 1 Fall ist offen (114/116). Folgen: Auch die
menschliche Nummer ist auf diesem Material nicht fehlerfrei, und die
Track-Entscheidung muss widersprüchliche Lesungen und Identitätswechsel
aushalten, statt einfach die häufigste Nummer zu nehmen. Umgekehrt hilft die
Zusammenführung: Bild 92 („81 oder 87“) ist durch drei weitere Bilder
desselben Tracks eindeutig 81.

## Folgerung für die Stufen

Die Trennung in Lokalisieren, Zuordnen und Lesen bleibt richtig, braucht aber
zwei Ergänzungen: eine vierte Stufe für die Entscheidung über den Track und
Beobachtungen in Bildkoordinaten statt Crop-Koordinaten.

```text
Personen-Tracks ─┐
                 ├─► 1 Lokalisieren ─► 2 Zuordnen ─► 3 Lesen ─► 4 Track-Entscheidung
Videobild ───────┘    (BIB-Kandidaten)  (Kandidat→Track) (Text-Hypothesen) (Nummer je Track)
```

1. **Lokalisieren** liefert BIB-Kandidaten je Bild in **Bildkoordinaten**:
   Box, Score „das ist eine Startnummer“ (nicht „das ist Text“), optional
   Hinweis zur Lesbarkeit. Aufgabe: Startnummern von anderem Text
   unterscheiden und sichtbare, auch unlesbare BIBs melden.
2. **Zuordnen** verbindet Kandidaten mit Personen-Tracks: Box gegen **alle**
   Personenboxen des Bildes, Verdeckungsreihenfolge, „keiner“ ist eine gültige
   Antwort. Weil heute pro Personen-Crop lokalisiert wird, erscheint die BIB
   einer Nachbarperson in mehreren Crops; in Bildkoordinaten wird sie einmal
   gefunden und genau einer Person zugeordnet.
3. **Lesen** bekommt einen Bildausschnitt und liefert mehrere
   Text-Hypothesen mit Konfidenz, auch Teilnummern; keine Entscheidung.
4. **Track-Entscheidung** fasst die Hypothesen eines Tracks über die Zeit
   zusammen (Abstimmung, Zusammensetzen von Teilnummern, später Abgleich mit
   der Startliste) und entscheidet, wann eine Nummer feststeht.

Filter für Einblendungen gehören zur Quelle: Bildbereiche mit Einblendungen
werden je Quelle maskiert, nicht im Modell gelernt.

**Schnittstellen** (Zielbild, nicht implementiert):

| Übergabe | Inhalt |
|---|---|
| Lokalisieren → Zuordnen | `BibCandidate`: Quelle, Zeitstempel, Box in Bildkoordinaten, `bib_score`, optional `readable_hint`, Modellkennung |
| Zuordnen → Lesen | `AssignedBib`: Kandidat, `track_id` oder keiner, `assignment_score`, Begründung (etwa „einzige Personenbox“, „vorderste Person“) |
| Lesen → Track-Entscheidung | `BibReading`: Verweis auf den Kandidaten, Liste `(text, confidence)`, Modellkennung |
| Track-Entscheidung → Ausgabe | `TrackNumber`: `track_id`, Nummer oder offen, Evidenz (Anzahl und Zeitpunkte der Lesungen) |

Die Stufen tauschen nur diese Datensätze aus. Damit lässt sich jedes Modell
getrennt austauschen und bewerten. Eine Text-Spotting-Kombination wie docTR
kann Lokalisieren und Lesen gemeinsam liefern, solange sie beide Datensätze
erzeugt.

## Grenzen

- 18 lesbare Ziel-BIBs. Unterschiede von ein
  bis drei BIBs zwischen den Bedingungen sind nicht belastbar; belastbar sind
  nur die groben Verhältnisse.
- docTR mit Standardeinstellungen und allgemeinem Alphabet, nicht angepasst.
- Einblendungen gibt es nur bei einer der beiden Quellen.
