# BIB-Evidenz: Architektur und Verträge

Primärer Ort für das Architekturmodell der BIB-Verarbeitung: welche
fachlichen Fähigkeiten stabile Verträge haben, welche Datenobjekte zwischen
ihnen fließen, wie Modelle austauschbar bleiben und wie Herkunft, Training und
Evaluation getrennt werden. Personenerkennung, Tracking, Zeit und Identität
stehen in [PIPELINE.md](PIPELINE.md).

**Stand (2026-09-24):**
- **implementiert:** Datenobjekte der Extraktion (`racevision/bib_evidence.py`),
  der `feasibility_v1`-Adapter (`racevision/bib_localizer.py`), Zuordnung
  (`racevision/bib_attribution.py`) und Track-Evidenz mit Time-Machine-Abfrage
  (`racevision/bib_track.py`); ein docTR-Adapter als Experiment
  (`review/doctr_extractor.py`). Zuordnung und Track-Evidenz sind aus dem
  End-to-End-Lauf [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md) entstanden.
- **nicht implementiert:** ein Laufzeit-Aufrufer in der Pipeline; der
  End-to-End-Lauf ist ein Offline-Aufrufer in `review/`.

## Fachliches Ziel und Grundsatz

Race Vision erzeugt aus Video **zeitgestempelte BIB-Evidenz, die einer
Person bzw. einem Track zugeordnet werden kann**. Welche Modelle und Werkzeuge
das leisten, ist ein Implementierungsdetail.

**„Kein Treffer“ ist ein technisches Ergebnis einer Stufe**, keine fachliche
Aussage. Liefert ein Extraktor für einen Bildausschnitt nichts, heißt das
nur: Dieses Verfahren hat auf diesem Ausschnitt nichts geliefert. Es heißt
nicht „keine Startnummer“, „kein Athlet“ oder „nicht lesbar“. Ebenso ist ein
nicht angefragter Track (Rolle, Größe, Lifecycle) eine Entscheidung der
Abfrageplanung, keine Aussage über die Person.

## Architekturmodell

```text
Video ─► Personen & Tracks ─► Abfrageplanung ─► Extraktion ─► Zuordnung ─► Track-Evidenz ─► Consumer
         (vorhanden)          BibQuery          BibAttempt    BibAssignment  TrackBibState    (Startliste,
                              (welche Bilder,   (Regionen,    (zu welchem    (Nummern-         Annahme,
                               welcher Aus-      Lesungen,     Track, oder    kandidaten        Grafik)
                               schnitt)          Herkunft)     zu keinem)     über die Zeit)
```

Fünf Fähigkeiten mit je einem stabilen Ausgabevertrag:

| Fähigkeit | Frage | Vertrag (Ausgabe) | heutige Beispiele |
|---|---|---|---|
| **Abfrageplanung** | Welche Bilder welcher Tracks werden wo angesehen? | `BibQuery` | M3-Auswahl (`racevision/bib.py`), Strategien der temporalen Studie (`spread4`, alle Bilder), Stichproben der Holdout-GT |
| **Extraktion** | Was steht in diesem Ausschnitt, und wo? | `BibAttempt` mit `BibEvidence` | `feasibility_v1` (nur Regionen), docTR (Region + Text), später Localizer + Leser oder ein Spotter |
| **Zuordnung** | Zu welcher Person gehört ein Beweisstück – oder zu keiner? | `BibAssignment` | Torsozone (implizit in Auswertungen), Filter für festen Bildtext (Track-Entscheidung v1) |
| **Track-Evidenz** | Welche Nummern sprechen über die Zeit für einen Track? | `TrackBibState` | Zusammenführung der Track-Entscheidung v1 |
| **Abgleich** (optional, außerhalb des Kerns) | Welche Kandidaten passen zur Startliste? | Anmerkung an Kandidaten, ändert keine Evidenz | noch keiner |

### Wo die Grenzen liegen – und wo nicht

- **Keine Pflichtgrenze zwischen Lokalisieren und Lesen.** docTR löst beides
  in einem Schritt, `feasibility_v1` nur das Lokalisieren, eine Kombination
  aus Localizer und Leser beides nacheinander. Eine feste Stufe dazwischen
  würde Spotter in künstliche Teile zwingen. Deshalb gibt es **eine**
  Extraktionsstufe mit **einem** Ergebnistyp: Regionen tragen optional
  Lesungen (`hypotheses`), und `claim` sagt, was das Verfahren behauptet
  (`bib` = Startnummernfläche, `text` = irgendein Text). Eine Kombination aus
  Localizer und Leser ist ein Extraktor, der intern zwei Modelle nutzt.
- **Zuordnung ist eine eigene Grenze.** Sie braucht Wissen, das ein Extraktor
  nicht hat: alle Personen im Bild, andere Tracks, die Zeit. Sie hat eine
  eigene Wahrheit (Zielperson / andere Person in `holdout-v1-bibs`) und eigene
  Fehler (Nachbar-BIB, Einblendung). Der Track, für den ein Ausschnitt
  geschnitten wurde, ist nur eine Vorannahme.
- **Der Filter für festen Bildtext gehört zur Zuordnung**, nicht zur
  Extraktion und nicht zum Modell: Er entscheidet „gehört zu keiner Person“
  und braucht dafür Evidenz mehrerer Tracks derselben Szene in
  Bildkoordinaten.
- **Zeitliche Aggregation gehört zur Track-Evidenz** und arbeitet nur auf
  zugeordneter Evidenz. Sie ordnet Nummernkandidaten und hält Unterstützung,
  erste/letzte/beste Evidenz fest; sie erklärt keine Nummer für bestätigt
  ([PIPELINE.md](PIPELINE.md#verantwortung-der-ausgabe)).
- **Der Startlistenabgleich** liegt außerhalb des Kerns: Er ist Wissen des
  Rennens, nicht des Videos. Er darf Kandidaten markieren oder umordnen,
  entfernt aber keine Evidenz.

## Datenobjekte

Implementiert in `racevision/bib_evidence.py`:

| Objekt | Inhalt |
|---|---|
| `BibQuery` | `FrameContext` (Quelle, Lauf, Medienzeit, Bild), `track_id` als Vorannahme, Personenbox und Ausschnitt `crop_bbox` in Bildpixeln, Pixel (nicht serialisiert) |
| `BibAttempt` | Kopf der Anfrage, `Producer`, Liste `BibEvidence` (darf leer sein), `status` `ok`/`error`, `known_at` (Wissenszeit, siehe [Zeitachsen](#zeitachsen)) |
| `BibEvidence` | `region` im **Gesamtbild** (oder `None`), `region_score` des Verfahrens (oder `None`), `claim` `bib`/`text` (Behauptung des Verfahrens, keine geprüfte Eigenschaft), `hypotheses` = Liste `(text, score)` mit Alternativen |
| `Producer` | `name`, `version` des Adapters, `model`, `weights_sha256`, `settings` (Schwellen, Eingangsgröße …) |
| `BibExtractor` | Protokoll: `producer` und `extract(queries) -> list[BibAttempt]` |

Scores bleiben die Scores des jeweiligen Verfahrens, unkalibriert und nicht
zwischen Verfahren vergleichbar. Deshalb steht bei jedem Ergebnis sein
`Producer`.

Implementiert in `racevision/bib_attribution.py` und `racevision/bib_track.py`:

| Objekt | Inhalt |
|---|---|
| `BibAssignment` | Verweis auf das Beweisstück (Anfrage-Track, Medienzeit, Index), `track_id` oder keiner, Grund (`query_person`, `other_person`, `static_text`, `no_person`, `ambiguous`), alle Tracks, deren Torso es enthält, `Producer` der Zuordnung |
| `TorsoAttributor` | Zuordnung v2: Körperbereich (unterhalb des Kopfes bis zur Boxunterkante) gegen **alle** Personen des Bildes, vorderste Person gewinnt, zu dicht beieinander → `ambiguous`; fester Bildtext = gleicher Text an gleicher Stelle bei mehreren anderen Tracks, kausal aus früherer Evidenz |
| `NumberReading` | eine einem Track zugeordnete Zahlenlesung: Nummer, Score, Medienzeit, `known_at`, Anfrage-Track, Grund, Verfahren, Region |
| `TrackBibState` | Stand eines Tracks **zu einer Wissenszeit** `as_of`: Versuche mit und ohne Evidenz, Nummernkandidaten mit Stütze (Bilder, Scoresumme, erste/letzte/beste Medienzeit, erste Wissenszeit, Teilnummer-Beziehung), führende Nummer, Status `no_attempt` / `no_reading` / `unresolved` / `plausible` |
| `Aggregation` | Regel v3, die den Stand aus den bis `as_of` bekannten Lesungen berechnet (reine Funktion); Teilnummern stützen eine längere Nummer nur, wenn diese mindestens so oft gelesen wurde, und zählen dann als weiteres Bild dieser Nummer; `timeline` liefert jeden Wechsel von Führung oder Status |
| `Scene`, `zone_events` (`racevision/scene.py`) | Szenenwissen eines Kamerastandorts: Zonen (Polygon) und Linien in Bildkoordinaten; je Track Ereignisse „Zone betreten/verlassen“ und „Linie gequert“ (mit Richtung) aus dem Fußpunkt der Personenbox. Werden wie Evidenz an den Track gehängt; kein Track wird dadurch gefiltert |
| `Presence`, `lookup` | Anwesenheit eines Tracks (erste/letzte Sichtung, aus dem Tracking) und die Time-Machine-Abfrage „welche Tracks zu Medienzeit *m*, Wissensstand *k*“ |

Anwesenheit steht **nicht** im `TrackBibState`: Sie gehört dem Tracking und
wird nur bei der Abfrage verbunden.

## Wissen über einen Track wächst mit der Zeit

Anwendungsfall aus dem Crosslauf-Ziel (`crosslauf/finish-live/…09-31-03…`):
Ein Athlet ist etwa 25 s lang sichtbar und wird verfolgt, seine BIB ist aber
erst in den letzten etwa 3 s gut erkennbar. Eine verzögerte Ausgabe
(LPE-Time-Machine) soll dieses spät gewonnene Wissen schon für frühere
Zeitpunkte des Tracks nutzen können. Daraus folgen sechs Regeln; keine davon braucht eine
Sonderlösung.

1. **Der Track ist der Anker, nicht die Nummer.** Schlüssel ist
   `(source_id, run_id, track_id)`. Ein Track ist als Anwesenheit vollständig,
   auch ohne jede BIB-Evidenz. Er braucht nie früh eine Nummer, und ein
   fehlender Treffer verwirft ihn nicht.
2. **Wissen wird angehängt, nicht in den Track geschrieben.**
   Personenbeobachtungen, Rolleneinschätzung und BIB-Evidenz sind getrennte
   Folgen, die über Track-Schlüssel und Medienzeit auf den Track verweisen.
   Das Tracking kennt keine Erkennung, die Erkennung keine Consumer. Jeder
   `BibAttempt` trägt dafür bereits Quelle, Lauf, Medienzeit und Track.
3. **Zwei Zeitachsen.** Die *Medienzeit* sagt, wann etwas im Video zu sehen
   ist: die Spanne des Tracks, der Zeitpunkt einer BIB. Die *Wissenszeit*
   (`known_at`) sagt, wann Race Vision es wusste. Eine Nummer, die bei
   Medienzeit 60 s erkannt wird, gilt für den ganzen Track, bekannt ist sie
   aber erst ab ihrer Verarbeitung. Ein Consumer mit Verzögerung fragt zu
   seiner Wiedergabezeit *m*: Welcher Track ist bei *m* im Bild, und was ist
   über ihn **jetzt** bekannt? Damit wirkt spätes Wissen rückwirkend, ohne
   frühere Ausgaben zu ändern. Neue `TrackBibState`-Stände ersetzen alte
   nicht, sie kommen hinzu.
4. **Die Abfrageplanung umfasst das ganze Trackleben.** Sie darf Versuche für
   spätere, bessere Momente aufheben (die Person wird größer, dreht sich zur
   Kamera). Ein früher Fehlschlag senkt weder Relevanz noch Rolle. Heute laufen
   Rolleneinschätzung und M3-Auswahl erst am Trackende und offline; ein
   Live-Betrieb braucht beides fortlaufend.
5. **Aufbewahrung bis Trackende plus größte Consumer-Verzögerung.**
   Track-Schlüssel, Anwesenheit und Track-Zustand bleiben so lange verfügbar,
   dass späte Evidenz (auch nach dem Trackende fertig gewordene Extraktion)
   noch gebunden werden kann. Die Grenze ist Konfiguration, kein Trackende.
6. **Rückwirkung reicht nur so weit wie die Track-Identität.** Wechselt der
   Tracker die Person (im Holdout-dev gesehen: 112/113) oder zerfällt ein
   Track in Stücke, gilt eine spät erkannte Nummer nicht für die ganze
   Spanne. Deshalb trägt jeder Nummernkandidat seine Medienzeit-Stütze, und
   widersprüchliche Kandidaten bleiben sichtbar, statt überschrieben zu
   werden. Stücke eines Tracks zu verbinden (Re-Identifikation) wäre eine
   eigene, optionale Fähigkeit mit Verweisen zwischen Track-Schlüsseln; die
   BIB kann dabei eine Evidenz sein. Sie ist heute nicht nötig.

Heutiger Stand: Tracking und Anwesenheit sind bereits BIB-unabhängig, und
`tracking_first_seen`, `first_seen`/`last_seen` und Frame-Kontexte sind
vorhanden ([PIPELINE.md](PIPELINE.md#zeit-und-identität)). Die Wissenszeit
steht seit dem End-to-End-Lauf an jedem Versuch. Es fehlen fortlaufende
Planung und Rolleneinschätzung sowie eine Aufbewahrungsgrenze für einen
Dauerbetrieb. Ob das Trackende ein Verlassen
des Bildes oder ein Verlust ist, wird noch nicht unterschieden.

## Zeitachsen

- **Medienzeit** (`frame.timestamp`, `media_time`): wann etwas im Video zu
  sehen ist, in Sekunden der Quelle ([PIPELINE.md](PIPELINE.md#zeit-und-identität)).
- **Wissenszeit** (`known_at`): die Position der Live-Kante, in Medienzeit
  derselben Quelle, zu der ein Ergebnis vorlag. Live ist das die Medienzeit
  des Bildes plus die tatsächliche Verarbeitungsverzögerung. In einer
  **Offline-Wiedergabe** wird sie modelliert (Medienzeit + angenommene
  Latenz) und das Modell im Ergebnis genannt; die tatsächliche Rechenzeit
  offline ist dafür bedeutungslos.
- Weil beide in Medienzeit derselben Quelle stehen, beantwortet ein
  verzögerter Consumer seine Frage mit einer Bedingung: Wissen ist nutzbar,
  wenn `known_at ≤ m + D` (Wiedergabezeit *m*, Verzögerung *D*).
- **Zeitliche Stütze:** Eine einzelne Lesung stützt nur ihren eigenen
  Zeitpunkt. Dass eine Nummer für den ganzen Track gilt, ist ein Schluss über
  die **Track-Identität**, keine Beobachtung. `lookup` kennzeichnet ihn mit
  `projected`, sobald die abgefragte Medienzeit außerhalb der eigenen
  Lesungen der Nummer liegt. Ob ein Consumer diesen Schluss zieht, entscheidet
  er.
- **Widersprüche** bleiben erhalten: Jede Nummer eines Tracks bleibt Kandidat
  mit eigener Medienzeit-Stütze; eine spätere Führung überschreibt nichts.
  Frühere Stände entstehen neu aus den Rohdaten, gefiltert nach `known_at`.

## Wo der Core endet

Race Vision liefert Anwesenheit, Evidenz, Zuordnung mit Grund, Kandidaten
mit Stütze, eine führende Nummer und einen benannten Plausibilitätsstatus
samt Regel. **Beim Consumer** liegen: ob eine Nummer für einen Zweck genügt,
ob sie auf frühere Zeitpunkte übertragen wird, Startlistenabgleich, Deutung
von Platzierung und Anzeige ([PIPELINE.md](PIPELINE.md#verantwortung-der-ausgabe)).
Ein Startlisten-Resolver ist ein weiterer Leser derselben Ausgabe; er
ändert keine Evidenz.

## Ausgabe eines Laufs

Zwei Dateien, erzeugt vom Offline-Aufrufer `review/e2e_bib_run.py`:

- **Ereignisse** (`events.<extractor>.jsonl`): je Versuch eine Zeile mit dem
  vollständigen `BibAttempt` (einschließlich `known_at`, `Producer` und aller
  Rohlesungen) und seinen `BibAssignment`s. Nur anhängen, nie ändern. Aus
  diesen Zeilen lässt sich jeder frühere Wissensstand neu berechnen.
- **Track-Ansicht** (`bib_tracks.<extractor>.json`, Schema
  `racevision.bib_tracks/1`): eine abgeleitete Momentaufnahme zum Ende des
  Laufs. Kopf mit Quelle, Uhren-Definition, allen `Producer`n (Extraktion,
  Zuordnung, Aggregation) und der Planung; je Track – **auch ohne jede
  Evidenz** – Anwesenheit (`first_seen`, `last_seen`, `duration`,
  Lifecycle, Rolle), Versuche (Anzahl, mit Evidenz, erste/letzte
  Medienzeit, an andere Tracks abgegebene Evidenz), Status, führende Nummer
  mit Medienzeit-Stütze, erste Lesung und erstes `plausible` (je mit
  Medienzeit bzw. Wissenszeit), alle Kandidaten, Konflikte und alle
  zugeordneten Lesungen mit Medien- und Wissenszeit. Dazu der **Verlauf der
  Versuche** (`attempts.history`: Medienzeit, Wissenszeit, Zahl der
  Beweisstücke) und die **Zeitleiste** mit einer vollständigen Momentaufnahme
  (Führung, Status, Kandidaten mit Stütze, Zahl der Lesungen) bei jeder
  Änderung.

Der Wissensstand eines Tracks zu einer beliebigen Wissenszeit *k* folgt
damit **aus der Track-Ansicht allein**: letzte Momentaufnahme mit
`known_at ≤ k`, Versuche mit `known_at ≤ k`. Ein Consumer braucht dafür
keinen Code von Race Vision. Die Ansicht `/e2e` des Review-Servers liest den
Zustand genau so ([review/README.md](../review/README.md)); sie hat die
beiden Lücken aufgedeckt, die damit geschlossen sind.

Das Schema kennt kein bestimmtes Verfahren: Jeder `BibExtractor`, dessen
Beweisstücke Lesungen tragen, erzeugt dieselbe Ausgabe.

## Teilziffern und Zeichenlage

Eine Startnummer kann über mehrere Bilder nur teilweise sichtbar sein
(„5??“, „?4?“, „??8“). Der Vertrag trägt das schon heute teilweise: Jede
Lesung hat ihre Region im Gesamtbild und ihre Alternativen; eine
zusammenhängende Teillesung („13“ von 513) stützt die vollständige Nummer
(Aggregation v3). **Nicht** enthalten ist die Lage einzelner Zeichen. Liefert
ein künftiger Leser sie, gehört sie optional an die Lesung
(`TextHypothesis` mit Zeichenboxen oder Zeichenposition), und eine andere
`Aggregation` kann Zeichen über die Zeit ausrichten – eine neue
Implementierung, keine Architekturänderung. Im Crosslauf-Lauf erklärte dieses
Muster nur wenige Fehlschläge ([E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md)),
daher ist es nicht gebaut.

## Herkunft

Jedes Beweisstück trägt über seinen `BibAttempt` den `Producer`: Adapter
und Version, Modell, Prüfsumme der Gewichte, Einstellungen. Der
`FrameContext` verbindet es mit Quelle, Lauf und Medienzeit. Damit ist jede
Zahl in einer Auswertung auf Code, Modell und Bild zurückzuführen. Ändert ein
Adapter sein Verhalten, steigt seine `version`. Der docTR-Adapter trägt die
docTR-Version statt einer Prüfsumme; dessen vortrainierte Gewichte sind je
docTR-Version festgelegt.

## Implementierungen austauschen

Ein Verfahren wird ausgetauscht, indem man einen anderen `BibExtractor`
übergibt. Nachgelagerte Stufen lesen nur `BibEvidence` und entscheiden
anhand der Felder, nicht anhand des Verfahrens:

| Verfahren | `claim` | `region` | `hypotheses` |
|---|---|---|---|
| `feasibility_v1` (`RtDetrBibLocalizer`) | `bib` | ja | leer |
| docTR (`review/doctr_extractor.py`) | `text` | ja | eine Lesung je Wort |
| Localizer + Leser (künftig) | `bib` | ja | Lesungen der Region |
| Spotter mit BIB-Training (künftig) | `bib` | ja | Lesungen |

Eine Konfiguration wählt später per Name und Parametern einen Adapter (etwa
`{"extractor": "rtdetr_bib_localizer", "checkpoint": "…", "min_score": 0.1}`).
Eine solche Auswahltabelle entsteht mit dem ersten Laufzeit-Aufrufer, nicht
vorher. Ein Plugin-System ist nicht vorgesehen: Adapter sind gewöhnliche
Klassen in `racevision/` (Laufzeit) oder `review/` (Experiment).

Alternative Pfade entstehen durch Komposition innerhalb eines Extraktors
oder durch eine andere Abfrageplanung, nie durch Sonderfälle in
nachgelagerten Stufen.

## Training, Evaluation, Laufzeit

- **Laufzeit** besteht aus den Adaptern in `racevision/`. Sie laden ein Modell
  und beantworten Anfragen, mehr nicht.
- **Evaluation** ruft **denselben Adapter** auf wie die Laufzeit und misst
  dessen Ausgabe gegen menschliche Wahrheit. `review/holdout_bib_eval.py` tut
  das seit dieser Umstellung; die Kennzahlen sind identisch mit dem früheren
  eigenen Inferenzcode.
- **Training** erzeugt Gewichte und liegt außerhalb der Laufzeit
  (`review/bib_train.py`). Ein neues Modell wird über seinen Adapter und seine
  Gewichte eingebunden.

Jede Fähigkeit hat eigene Daten und eine eigene Messung. Neue Trainingsdaten
verbessern damit gezielt eine Fähigkeit:

| Fähigkeit | Wahrheit | Messung | Trainingsdaten würden verbessern |
|---|---|---|---|
| Extraktion: Regionen | BIB-Boxen (`holdout-v1-bibs`, `-dev2`, `bib-dataset-v1`) | Recall Ziel-BIB bei festem Fehltreffer-Budget ([BIB_EVALUATION.md](BIB_EVALUATION.md)) | Localizer (z. B. Rollski-Westen) |
| Extraktion: Lesen | Nummern lesbarer Ziel-BIBs | richtig gelesen, auf menschlicher Box und im Ganzen ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)) | Leser (Ziffern auf Startnummern) |
| Zuordnung | Zielperson / andere Person, Personenboxen | richtige Zuordnung, fremde Nummern je Track | Zuordnungsregeln oder -modell |
| Track-Evidenz | Nummer je Track | richtig / falsch / offen ([TRACK_DECISION_V1.md](TRACK_DECISION_V1.md)) | Aggregationsregeln |
| Abfrageplanung | Sichtbarkeit je Bild und Track | Treffer je Track bei festem Budget ([TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md)) | Auswahlregeln |

## Abweichungen des heutigen Codes

1. **Inferenzcode fünfmal kopiert.** `bib_eval.py`, `bib_holdout_run.py`,
   `temporal_bib_run.py`, `benchmark_stages.py` und bis zu dieser Umstellung
   `holdout_bib_eval.py` laden das Modell und verarbeiten die Ausgabe jeweils
   selbst. Evaluation und spätere Laufzeit wären damit verschiedene Wege.
   Behoben für `holdout_bib_eval.py`. Die übrigen sind Aufzeichnungen
   abgeschlossener Versuche und bleiben unverändert, damit sie
   reproduzierbar bleiben; neue Arbeit nutzt den Adapter.
2. **Evidenz in Crop-Koordinaten, per Dateiname.** Vorhersagen liegen relativ
   zum Crop und hängen am Dateipfad; eine Zuordnung über Personen hinweg ist
   so nicht möglich. Der Vertrag verlangt Bildkoordinaten.
3. **Zuordnung implizit und verstreut.** Die „Torsozone“ existiert in zwei
   Definitionen an vier Stellen (crop-relativ 20–80 % × 15–70 % in
   `temporal_bib_report.py`, `holdout_bib_eval.py`, `ocr_probe_doctr.py`;
   personenrelativ 15–85 % × 15–70 % in `track_decision_probe.py`). Sie ist
   eine Zuordnungsregel, steht aber in Auswertungen.
4. **Technischer Treffer als fachliche Aussage.** Die Regel „Score ≥ 0,10 in
   der Torsozone“ wurde in temporaler Studie und Holdout-Review als
   „BIB gefunden/sichtbar“ gelesen; gemessen ist etwa ein Drittel davon
   keine BIB ([BIB_BASELINE_V1.md](BIB_BASELINE_V1.md)).
5. **`BibConfig` bündelt drei Verantwortungen:** Bildgeometrie und -qualität
   (Planung), Track-Policy nach Rolle und Lifecycle (Planung) und den Rand
   des Ausschnitts (Anfrage). Der Name `bib_eligible` klingt nach einer
   Aussage über die BIB, ist aber eine Planungsentscheidung. Kein Umbau jetzt;
   bei der nächsten Änderung der Planung trennen.
6. **Anfragen nur über Dateien.** M3 schreibt JPEG-Crops, spätere Skripte
   lesen sie. `collect_candidate_crops()` liefert bereits Pixel im Speicher;
   daraus wird mit dem ersten Laufzeit-Aufrufer eine `BibQuery`, ohne
   Umweg über Dateien.
7. **Herkunft uneinheitlich.** Manche Ausgaben tragen eine Prüfsumme des
   Checkpoints, andere nicht. `Producer` vereinheitlicht das.

## Bewusst noch nicht umgesetzt

- Auswahltabelle für Adapter und Konfigurationsdatei: entsteht mit dem
  ersten Laufzeit-Aufrufer.
- Laufzeit-Aufrufer in `TrackingPipeline`, Umbau von `BibConfig`,
  Batch-Inferenz im Adapter.
- Verknüpfung von Track-Fragmenten (Re-Identifikation) als eigene
  Fähigkeit; im End-to-End-Lauf war sie selten nötig (ein Fragment mit
  derselben Nummer an beiden Stücken).
- Regionen ohne Lesung (etwa von `feasibility_v1`) gehen in den
  Track-Zustand nur als „Versuch mit Evidenz“ ein. Ein Signal „BIB sichtbar,
  aber noch nicht gelesen“ für die Planung ist naheliegend, aber noch nicht
  gebaut.
- Ein Leser-Adapter in `racevision/`: Die Wahl des Lesers ist noch offen
  ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)).
