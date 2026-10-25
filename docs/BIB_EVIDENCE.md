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
  (`racevision/bib_track.py`), Szenenereignisse (`racevision/scene.py`),
  gesicherte Momente und Scheduler (`racevision/moments.py`,
  `racevision/scheduler.py`), ihr Zusammenspiel `racevision/bib_flow.py`
  (von Offline-Replay und Livedienst gemeinsam genutzt), docTR als
  experimenteller Leser (`racevision/doctr_reader.py`, optionale
  Abhängigkeit). Zuordnung und Track-Evidenz sind aus dem End-to-End-Lauf
  [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md) entstanden.
- **Aufrufer:** offline `review/e2e_bib_run.py` und `review/sched_run.py`;
  live der Livedienst `racevision/live.py` für eine RTSP-Quelle mit einem
  Worker ([LIVE.md](LIVE.md)). Nicht implementiert: mehrere Quellen oder
  Worker, eine verteilte Queue.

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
| `ExactAggregation` | Experimentelle Offline-Regel `4-experimental`: nur exakte vollständige Lesungen stützen sich; konkurrierende enthaltene Zahlen bleiben Widerspruch. Noch kein Live-Standard; Verluste korrekter Bestätigungen sind im [Linda-Regelvergleich](LINDA_AGGREGATION_EXPERIMENT.md) dokumentiert. |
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

## Momente sichern, Inferenz einteilen

**Stand:** Architekturentscheidung vom 2026-09-24, gestützt auf den
Dichte-Versuch ([DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md)). **Implementiert
als Offline-Code-Pfad** (siehe [Umsetzung](#umsetzung-offline-code-pfad)):
`racevision/moments.py`, `racevision/scheduler.py`, Lauf über die
aufgezeichnete Szene mit `review/sched_run.py`. Nicht implementiert: eine
Live-Queue, verteilte Worker, eine Ressourcenverwaltung. Kennzeichnung
unten: *gemessen* (durch Versuch gestützt), *Hypothese*, *Richtung*
(spätere Skalierung, bewusst nicht jetzt).

### Grundsatz

Einen aussichtsreichen Moment zu **sichern** ist eine andere Aufgabe als ihn
mit einem Modell **auszuwerten**:

- Das Sichern läuft in Echtzeit mit dem Tracking, ist billig (ein kleiner
  Bildausschnitt, keine Inferenz) und wird **nie** von der Geschwindigkeit
  eines Extraktors blockiert.
- Das Auswerten läuft so schnell, wie die Hardware es erlaubt, und wählt aus
  einem **begrenzten Vorrat**.

Die Hardware bestimmt, **wann** ein Moment ausgewertet wird, möglichst nicht,
**ob** ein kurzer wertvoller Moment überhaupt erhalten bleibt.

```text
Tracking ─► Momente sichern ─► begrenzter Vorrat ─► Scheduler ─► Extraktor-Worker ─► BibEvidence
             (Echtzeit)          (je Track)         (Priorität,     (austauschbar)       │
                                                     Frist, Abbruch)                       ▼
                                  ◄──────── Track-Zustand (plausibel?) ◄──── Zuordnung, Track-Evidenz
```

### Bestandsaufnahme (vor der Umsetzung)

Stand vor `moments.py`/`scheduler.py`; was davon inzwischen gebaut ist,
steht unter [Umsetzung](#umsetzung-offline-code-pfad).

| Frage | Stand |
|---|---|
| Auftragstyp | `BibQuery` hat Bild- und Trackbezug, Personenbox und Ausschnitt, aber die Pixel liegen nur im Speicher. Sie ist ein Auftrag zum **Ausführen**, nicht zum **Aufbewahren**. |
| Trennung Erzeugung / Ausführung | Nur im Offline-Aufrufer (`review/e2e_bib_run.py`: `plan` → `extract`); `plan` sieht die ganze Beobachtungsdatei, ist also nicht kausal. In der Pipeline gibt es keinen BIB-Aufrufer. |
| Persistente Aufträge | Offline als Metadaten (`queries.json`); die Pixel holt `extract` durch erneutes Dekodieren der Videodatei. Live wäre das Bild dann weg. |
| Zeit | Medienzeit und Bildidentität (`FrameContext`), Wissenszeit `known_at` (offline modelliert). **Es fehlt** die Sicherungszeit. |
| Überlast | Offline dauert es länger; live gibt es keine Grenze, keine Rückmeldung, kein protokolliertes Verwerfen. Versuchsstatus nur `ok` / `error`. |
| Priorität, Deduplizierung, Abbruch | Verstreut: Planungsregel „nur bei veränderter Ansicht“ (gegen nahezu gleiche Bilder), M3-Qualitätswerte (Größe, Schärfe), Abbruch nach „plausibel“ nur in der Simulation. |
| Worker-Pool | Von den Verträgen her möglich: `BibExtractor` ist zustandslos, jeder Versuch trägt seinen `Producer`. Die Zuordnung braucht aber die Personenboxen des ganzen Bildes, heute aus dem aufbewahrten Beobachtungsstrom. |
| Vorhandene Vorläufer | Die visuelle Rollenschätzung sammelt **schon live** je Track begrenzt die besten Ausschnitte (`racevision/visual.py`); M3 wählt je Track nach Qualität und Abstand (`racevision/bib.py`, `bib_pixels.py`). |

### Entscheidung: Der gesicherte Moment ist eine Track-Fähigkeit

Ein gesicherter Moment ist ein Bildausschnitt **eines Tracks** zu einer
Medienzeit mit Bildkontext – fachlich nicht BIB-spezifisch: Rollenschätzung
und BIB-Extraktion brauchen dasselbe, und die Rollenschätzung hält einen
solchen Vorrat bereits. Deshalb:

- **ein** neutraler Datensatz (etwa `TrackMoment`) und **ein** Vorrat je Track
  in `racevision/`, nicht unter `bib_*`;
- **kein** allgemeines Framework: Wie wertvoll ein Moment ist und wann er
  ausgewertet wird, entscheidet der jeweilige Nutzer (für BIBs der
  BIB-Scheduler). Gebaut wird nur, was die BIB-Kette braucht; die
  Rollenschätzung wird nicht umgebaut, solange es keinen Anlass gibt.

Inhalt eines gesicherten Moments: Ereignis/Lauf, Quelle/Kamera, Track,
Medienzeit, **Sicherungszeit**, Bildausschnitt als Datei mit Prüfsumme und
seine Lage im Bild, Personenbox, **alle Personenboxen des Bildes** (für die
Zuordnung, ohne den Beobachtungsstrom aufbewahren zu müssen),
Qualitätswerte (Größe, Schärfe, Ansichtsänderung, Lage in einer Szenenzone)
und Herkunft der Sicherungsregel. Eine `BibQuery` entsteht daraus erst beim
Ausführen.

### Vier Zeitpunkte, fünf Ausgänge

| Zeit | Bedeutung |
|---|---|
| `media_time` | was im Bild war – die Evidenz gehört immer hierher |
| `captured_at` | wann der Moment gesichert wurde |
| `processed_at` | wann der Extraktor fertig war |
| `known_at` | ab wann das Ergebnis für Consumer nutzbar war (Live-Kante in Medienzeit) |

Ausgänge eines gesicherten Moments, nie miteinander zu verwechseln:
**ausgeführt mit Evidenz**, **ausgeführt ohne Treffer**, **übersprungen**
(`skipped`, etwa weil der Track schon plausibel war), **storniert**
(`cancelled`, wartende Arbeit durch neues Wissen entwertet), **verworfen**
(`dropped`, bei Überlast verdrängt). Jeder Ausgang trägt einen Grund; kein
Moment verschwindet still.

### Was der Dichte-Versuch stützt – und was nicht

| Annahme | Befund |
|---|---|
| Wertvolle Momente sind kurz und entscheiden über die Nummer | *gemessen:* 7 lesbare BIBs mit nur einer Lesung; lesbar oft nur 1–1,5 s |
| Wert eines Moments hängt vom Track-Zustand ab | *gemessen:* nach „plausibel“ bringen weitere Versuche nichts; Abbruch spart 26 % |
| Gesicherte Momente ermöglichen rückwirkendes Nachfassen | *gemessen:* NR löst 7/7 Einzel-Lesungs-Fälle bei 72 / 3 richtig/falsch; live mit 2 s Latenz (N) nur 1/7 |
| Feste höhere Frequenz ist die falsche Antwort | *gemessen:* 10 Hz kostet das 4,6-Fache im Nahbereich plus Tausende Aufrufe für stehende Personen und liefert mehr falsche Nummern |
| Priorität statt FIFO schützt die wichtige Arbeit | *simuliert:* mit Priorität verpasst die Basis bei D = 60 s nichts, das Nachfassen füllt Lastpausen |
| Ein Puffer fängt Spitzen auf | *simuliert, mit Einschränkung:* nur wenn die mittlere Last unter der Kapazität liegt. Auf dieser CPU ist schon die Basis 2,7-fach überlastet – kein Puffer hilft |
| Rückstand wird bis zum nächsten Pulk abgebaut | *Hypothese:* im Zieleinlauf-Lauf gibt es keinen Pulk-Zyklus; Skilanglauf-Material fehlt |
| Begrenzter Vorrat je Track reicht | *Hypothese mit Anhalt:* im Median 10 Versuche bis „plausibel“ (90 %: 36) bei 10 Hz – ein Vorrat von einigen Dutzend Momenten je Track im Nahbereich wäre ausreichend |
| Doppelte Evidenz aus überlappenden Ausschnitten | *gemessen:* dieselbe BIB im selben Bild aus zwei Track-Ausschnitten doppelt gezählt – Sicherung und Deduplizierung gehören **ins Bild**, nicht in den Track-Ausschnitt |

### Telemetrie

Schon bei der nächsten Implementierung, weil sie die Ausgänge oben ohnehin
zählt: gesicherte Momente je Sekunde, ausgeführte je Sekunde, wartende
Momente, ältester wartender Moment (in Medienzeit), Rückstand in Sekunden,
**Fristreserve** (Consumer-Verzögerung minus Rückstand), übersprungen /
storniert / verworfen mit Grund, Anzahl ungeklärter aktiver Tracks.

Später, aus diesen Größen abgeleitet: Zeit im grünen/gelben/roten Bereich
nach Fristreserve (nicht nach CPU-Last), größter Rückstand, Erholungszeit
nach Spitzen, geschätzte Abbauzeit.

### Richtung – bewusst nicht jetzt

- **Ereignisweiter Scheduler über mehrere Kameras** mit gemeinsamem
  Worker-Pool, weil die Last mit dem Feld von Kamera zu Kamera wandert.
- **Ressourcenverwaltung über Veranstaltungen.**
- Trennung **Planer** (was ist wertvoll, ohne Hardware-Wissen) –
  **Scheduler** (was wird als Nächstes gerechnet) – **Ressourcenverwaltung**
  (wie viel Rechenleistung steht bereit).

Die Verträge verhindern das nicht: Momente und Versuche tragen Quelle und
Lauf; Extraktoren sind zustandslos; der Track-Zustand ist eine reine
Funktion der Evidenz.

### Umsetzung (Offline-Code-Pfad)

Umgesetzt am 2026-09-24 (`review/sched_run.py`, Ergebnisse unter
`review/e2e_runs/sched_*/summary.json`; die fachliche Logik liegt seit Live
Pipeline v1 in `racevision/bib_flow.py`, byte-identische Ergebnisse, und der
Livedienst nutzt sie genauso – [LIVE.md](LIVE.md#derselbe-fachliche-code-wie-offline)): Die Bilder der aufgezeichneten
Szene kommen in Medienzeit an, gesichert und eingeteilt wird mit den echten
Komponenten; ein simulierter Worker mit einstellbarer Bearbeitungszeit ruft
einen `ReplayExtractor` auf, der die gespeicherten docTR-Ergebnisse des
Dichte-Versuchs liefert – keine neue Inferenz. `known_at` ist dabei die
simulierte Fertigstellung, nicht mehr die angenommene Latenz.

**Datenstrukturen und Regeln** (aus dem Dichte-Versuch abgeleitet):

| Teil | Regel |
|---|---|
| `TrackMoment` | Bildausschnitt eines Tracks mit Medienzeit, Sicherungszeit, Personenbox, allen Personenboxen des Bildes, Qualitätswerten; Zweck `base` oder `reserve` |
| `CapturePolicy` | `base` = bisherige Planung (höchstens alle 0,5 s, unveränderte Ansicht erst nach 10 s); `reserve` = jedes weitere Analysebild im Nahbereich (≥ 150 px, Zone `zielkanal`) – **keine feste höhere OCR-Frequenz**: Reserve wird gesichert, nicht ausgewertet |
| `MomentStore` | Reserve je Track als Ringpuffer (40, aus dem Median von 39 Nahbereichsbildern je Zieleinlauf), Freigabe nach 120 s Medienzeit; verdrängte und freigegebene Momente werden gezählt |
| `Scheduler` | zwei Klassen, **Basis immer vor Nachfassen** (die Basis verhungert nicht), innerhalb der Klasse älteste Medienzeit zuerst; `skipped` nach 300 s, `dropped` über 2 000 wartenden Aufträgen (Nachfassen zuerst). **Im Livedienst seit 2026-09-27 anders:** aussichtsreichster Moment zuerst (Personenhöhe, abgeschnitten ×0,75), höchstens 2 wartende Basis-Aufträge je Track (`superseded`), Verfall nach der längsten Consumer-Verzögerung ([OVERLOAD_V1.md](OVERLOAD_V1.md)); die Offline-Wiedergabe nutzt die Voreinstellung oben |
| Nachfassen | eine Zahlenlesung holt die Reserve des Tracks im Abstand ±1 s in Nachfass-Aufträge und öffnet ein Fenster bis +1 s: später gesicherte Reserve-Momente werden sofort Aufträge |
| genug Evidenz | „plausibel“ **storniert die wartende Nachfass-Arbeit** des Tracks; die Basisplanung läuft weiter |

**Befund, den erst der reale Code-Pfad zeigte:** Storniert „plausibel“ auch
die Basisarbeit, friert eine frühe Fehllesung ein – dichte, aufeinander
folgende Nachfass-Bilder machen eine wiederholte Fehl- oder Teillesung
schnell „plausibel“ (661 → „5251“, 645 → „13“), und die späteren richtigen
Basis-Lesungen kommen nie. Deshalb entwertet genug Evidenz nur Zusatzarbeit.

| Lauf (111 Zieleinläufe) | Auswertungen | plausibel richtig / falsch | 7 Einzel-Lesungen |
|---|---:|---:|---:|
| Basis allein (Dichte-Versuch, B) | 4 708 | 65 / 0 | 0 |
| Code-Pfad, unbegrenzt, „plausibel“ storniert alles | 4 744 | 68 / 9 | 7 |
| **Code-Pfad, unbegrenzt, storniert nur Nachfassen** | 5 228 | **71 / 4** | **7** |
| dasselbe mit `min_separation` 0,5 s | 5 519 | 69 / 1 | 3 |
| *Simulation NR (Dichte-Versuch)* | – | *72 / 3* | *7* |
| **Code-Pfad, Worker 4×** (0,485 s je Auftrag, angenommen) | 4 835 | **73 / 2** | **7** |
| Code-Pfad, Worker 1× (1,94 s, gemessen auf der Entwicklungs-VM) | 1 914 | 26 / 0 | 0 |

Telemetrie der Läufe (je Mediensekunde in `telemetry.jsonl`):

| | 4× | 1× |
|---|---|---|
| größter Rückstand der Basis | 39 s | 302 s (Grenze `stale_after`) |
| Sekunden mit negativer Fristreserve, D = 15 s / 60 s | 455 / **0** von 3 446 | 3 404 / 3 324 |
| Ausgänge Basis | 796 Evidenz, 3 912 kein Treffer, 2 übersprungen | 271 Evidenz, 1 643 kein Treffer, **2 796 übersprungen (stale)** |
| Ausgänge Nachfassen | 59 Evidenz, 68 kein Treffer, 60 übersprungen, **1 072 storniert** | 25 storniert, 23 übersprungen |

Damit reproduziert der Code-Pfad die gemessenen Eigenschaften: keine feste
höhere Frequenz, gezieltes rückwirkendes Nachfassen löst die
Einzel-Lesungs-Fälle, die Basis verhungert nicht, genug Evidenz spart
Arbeit (bei 4× wurden 1 072 Nachfass-Aufträge storniert, weil die Basis
schneller war), und Überlast ist sichtbar statt still (1×: `skipped: stale`,
negative Fristreserve). Grenzen: Reserve-Momente von Nicht-Zieleinläufen
haben keinen gespeicherten Lauf (104 Aufträge `skipped: not_in_replay`); ein
Worker; die 4-fache Leistung ist angenommen. *Hypothese:* Bei Dauerüberlast
wäre „neueste zuerst“ für Live-Consumer besser als „älteste zuerst“; nicht
geprüft.

### Wo Overengineering droht

- Eine verteilte Queue, ein Message-Broker oder ein Plugin-System, bevor
  ein einzelner Prozess mit Vorrat und Scheduler gemessen ist.
- Ein allgemeines Moment-Framework für hypothetische Nutzer; die
  Rollenschätzung jetzt umzubauen.
- Vorhersage des nächsten Pulks, bevor Skilanglauf-Material zeigt, dass
  eine einfache Fristreserve nicht reicht.
- Feinsteuerung der Priorität, bevor ein zweiter, schnellerer Extraktor
  oder echte Hardware zeigt, wo die Grenze liegt.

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

Linda hat nachgewiesen, dass dieses v3-Teilnummernverfahren auch falsche
zusätzliche Ziffern bestätigen kann. `ExactAggregation` verhindert die
untersuchten Konflikte, verwirft aber zugleich richtige Freigaben; deshalb
bleibt sie zunächst offline. Der bestehende Live-Standard wird durch ihre
Verfügbarkeit nicht geändert. Sie beweist weder die BIB-Objektklasse noch
die Zugehörigkeit zur Person.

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
| docTR (`racevision/doctr_reader.py`) | `text` | ja | eine Lesung je Wort |
| Localizer + Leser (künftig) | `bib` | ja | Lesungen der Region |
| Spotter mit BIB-Training (künftig) | `bib` | ja | Lesungen |

Im Livedienst wählt `bib.extractor` in `race-vision.yml` den Adapter per
Name (`doctr` oder `none`, [INSTALLATION.md](INSTALLATION.md#race-visionyml));
weitere Namen kommen mit weiteren Laufzeit-Adaptern hinzu. Ein Plugin-System ist nicht vorgesehen: Adapter sind gewöhnliche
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

- `feasibility_v1` als Extraktor im Livedienst, Umbau von `BibConfig`,
  Batch-Inferenz im Adapter.
- Verknüpfung von Track-Fragmenten (Re-Identifikation) als eigene
  Fähigkeit; im End-to-End-Lauf war sie selten nötig (ein Fragment mit
  derselben Nummer an beiden Stücken).
- Regionen ohne Lesung (etwa von `feasibility_v1`) gehen in den
  Track-Zustand nur als „Versuch mit Evidenz“ ein. Ein Signal „BIB sichtbar,
  aber noch nicht gelesen“ für die Planung ist naheliegend, aber noch nicht
  gebaut.
- Die Wahl des Lesers ist weiterhin offen ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)).
  docTR liegt seit Live Pipeline v1 als experimenteller, austauschbarer
  Laufzeit-Adapter in `racevision/doctr_reader.py`; das ist keine
  Entscheidung für docTR, sondern der kleinste Leser, der den Livepfad
  Ende-zu-Ende möglich macht.
