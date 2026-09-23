# BIB-Evidenz: Architektur und Verträge

Primärer Ort für das Architekturmodell der BIB-Verarbeitung: welche
fachlichen Fähigkeiten stabile Verträge haben, welche Datenobjekte zwischen
ihnen fließen, wie Modelle austauschbar bleiben und wie Herkunft, Training und
Evaluation getrennt werden. Personenerkennung, Tracking, Zeit und Identität
stehen in [PIPELINE.md](PIPELINE.md).

**Stand (2026-09-23):**
- **implementiert:** die Datenobjekte der Extraktion (`racevision/bib_evidence.py`),
  der `feasibility_v1`-Adapter (`racevision/bib_localizer.py`) und ein docTR-Adapter
  als Experiment (`review/doctr_extractor.py`).
- **nur beschrieben:** Zuordnung und Track-Evidenz. Sie folgen mit ihrer ersten
  echten Implementierung.
- **nicht implementiert:** ein Laufzeit-Aufrufer in der Pipeline.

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
| **Zuordnung** | Zu welcher Person gehört ein Beweisstück – oder zu keiner? | `BibAssignment` *(geplant)* | Torsozone (implizit in Auswertungen), Filter für festen Bildtext (Track-Entscheidung v1) |
| **Track-Evidenz** | Welche Nummern sprechen über die Zeit für einen Track? | `TrackBibState` *(geplant)* | Zusammenführung der Track-Entscheidung v1 |
| **Abgleich** (optional, außerhalb des Kerns) | Welche Kandidaten passen zur Startliste? | Anmerkung an Kandidaten, ändert keine Evidenz | noch keiner |

### Wo die Grenzen liegen – und wo nicht

- **Keine Pflichtgrenze zwischen Lokalisieren und Lesen.** docTR löst beides
  in einem Schritt, `feasibility_v1` nur das Lokalisieren, eine Kombination
  aus Localizer und Leser beides nacheinander. Eine feste Stufe dazwischen
  würde Spotter in künstliche Teile zwingen. Deshalb gibt es **eine**
  Extraktionsstufe mit **einem** Ergebnistyp: Regionen tragen optional
  Lesungen (`hypotheses`), und `kind` sagt, was das Verfahren behauptet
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
| `BibAttempt` | Kopf der Anfrage, `Producer`, Liste `BibEvidence` (darf leer sein), `status` `ok`/`error` |
| `BibEvidence` | `region` im **Gesamtbild** (oder `None`), `region_score` des Verfahrens (oder `None`), `kind` `bib`/`text`, `hypotheses` = Liste `(text, score)` mit Alternativen |
| `Producer` | `name`, `version` des Adapters, `model`, `weights_sha256`, `settings` (Schwellen, Eingangsgröße …) |
| `BibExtractor` | Protokoll: `producer` und `extract(queries) -> list[BibAttempt]` |

Scores bleiben die Scores des jeweiligen Verfahrens, unkalibriert und nicht
zwischen Verfahren vergleichbar. Deshalb steht bei jedem Ergebnis sein
`Producer`.

Geplant, mit der ersten echten Implementierung:

| Objekt | Inhalt |
|---|---|
| `BibAssignment` | Verweis auf Versuch und Beweisstück, `track_id` oder keiner, Grund (`query_person`, `other_person`, `static_screen_text`, `unassigned`), Score, `Producer` der Zuordnung |
| `TrackBibState` | je Track und **Wissensstand**: Nummernkandidaten mit Unterstützung (Zahl der Bilder, summierte Scores) und ihrer **Medienzeit-Stütze** (erste/letzte/beste Evidenz), Zahl der Versuche mit und ohne Ergebnis, `known_at` (wann dieser Stand entstand) und der bis dahin verarbeitete Medienzeitpunkt. Anwesenheit (erste/letzte Sichtung, Ende) steht nicht darin, sondern bleibt in Record und Zusammenfassung des Tracks |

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
vorhanden ([PIPELINE.md](PIPELINE.md#zeit-und-identität)). Es fehlen die
Wissenszeit, fortlaufende Planung und Rolleneinschätzung sowie eine
Aufbewahrungsgrenze für einen Dauerbetrieb. Ob das Trackende ein Verlassen
des Bildes oder ein Verlust ist, wird noch nicht unterschieden.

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

| Verfahren | `kind` | `region` | `hypotheses` |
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

- `BibAssignment` und `TrackBibState` als Code: Ihre Form hängt an der
  ersten echten Zuordnungs- und Aggregationslogik und entsteht mit ihr.
- Auswahltabelle für Adapter und Konfigurationsdatei: entsteht mit dem
  ersten Laufzeit-Aufrufer.
- Laufzeit-Aufrufer in `TrackingPipeline`, Umbau von `BibConfig`,
  Batch-Inferenz im Adapter.
- Wissenszeit (`known_at`) als Feld: Sie entsteht erst an einer echten
  Laufzeit- oder Ausgabegrenze; in Offline-Auswertungen hätte sie keine
  Bedeutung.
- Ein Leser-Adapter in `racevision/`: Die Wahl des Lesers ist noch offen
  ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)).
