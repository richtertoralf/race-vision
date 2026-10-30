# Live Pipeline v1

**Field Baseline 0.1.3 (2026-10-07):** `build_extractor("doctr")` erzeugt
`FastDoctrSpotter` (V7 MobileNet@384/PARSeq, Rumpfcrop x 0,05–0,95 und
y 0,15–0,85). Normale Detection/Tracking/Capture/Scheduler/v3 unverändert;
keine P2- oder FinishWindow-Logik. Freigegeben für Beobachtung und API-Konsum,
keine ungeprüfte Identitäts-/Ergebnisentscheidung. `plausible` kann falsch
sein und korrigiert werden. [Messwerte und akzeptierter Fall 107 → 507](FIELD_BASELINE_0_1_3.md).
Die historischen Tabellen unten beschreiben ihren jeweils datierten Stand.

Die Monitoring-Kopfzeile zeigt zusätzlich die Warteschlange: unterschiedliche
Tracks mit wartenden Leseaufträgen, Anzahl der Aufträge und Alter des ältesten
wartenden Bildes in Mediensekunden. Das Alter ist keine geschätzte Dauer bis
zur Abarbeitung. Ein bereits laufender Auftrag ist nicht mehr wartend.
In der API-Telemetrie steht die Trackanzahl unter `jobs.pending_tracks`.

Primärer Ort für den Livebetrieb: wie Race Vision einen laufenden RTSP-Stream
dauerhaft analysiert, welche Stufen dabei zusammenwirken, wo Bilder und
Arbeit verworfen oder gepuffert werden, welches Zeitmodell gilt, wie
Überlast, Fehler und Wiederanlauf aussehen und was die Telemetrie bedeutet.
Messungen und der reproduzierbare Livetest stehen in
[LIVE_TEST_V1.md](LIVE_TEST_V1.md) (historisch, Entwicklungs-VM) und
[LIVE_TEST_V2.md](LIVE_TEST_V2.md) (gemeinsame CPU-Inferenz auf der
Zielhardware), die REST-API in [API.md](API.md),
Installation und `race-vision.yml` in [INSTALLATION.md](INSTALLATION.md),
die fachlichen Regeln der BIB-Kette in [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

Kennzeichnung: **gemessen** (durch einen Lauf belegt), **gesichtet** (von
Hand am Bild oder an Dateien geprüft), **abgeleitet** (aus Messungen
geschlossen), **Hypothese**, **ungetestet**.

**Aktuelle Einordnung 2026-10-06:** [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md)
trennt den allgemeinen Livepfad von den lokalen V7-/Finish-Auswahlvarianten
und ordnet die Messungen ein. Der v2-Lauf belegt technischen Durchsatz,
aber keine ausreichend fehlerarme automatische Ausgabe. Die unten datierte
Erstimplementierung bleibt als historischer Kontext erhalten. Aktuell im
Checkout: Ticker mit Ausnahmeabsicherung, Bereinigung vergessener Tracks,
begrenzte Live-Attributionshistorie und erweitertes Beobachtungsmonitoring.
Diese Änderungen und die Testvarianten wurden nicht als neuer Dienststand
installiert. Eine feste Zielzone ist kamerabezogene Testkonfiguration;
sie ist kein allgemeiner Nachweis für bewegte Kameras.

**Stand (2026-09-24):**

- **implementiert und gegen einen laufenden RTSP-Stream geprüft:** eine
  Quelle, ein Rechner, ein Prozess; Detektion, Tracking, gesicherte Momente,
  Scheduler, docTR, Zuordnung, Track-Evidenz, Ereignisse, REST-API,
  Telemetrie, Monitoring-Stream, Neuverbindung, sauberes Beenden. Die Quelle
  war eine über MediaMTX eingespielte Aufzeichnung, keine Kamera.
- **implementiert, nur ohne root geprüft:** `install.sh`, `upgrade.sh`,
  `uninstall.sh` ([INSTALLATION.md](INSTALLATION.md#verhalten-der-skripte-und-was-davon-geprüft-ist)).
- **nicht implementiert:** mehrere Quellen oder Worker, GPU-Verteilung,
  Push (SSE/WebSocket), Health-Ampel, Uhrzuordnung zu LPE, Startlistenabgleich.

## Datenfluss

```text
MediaMTX (lokal oder entfernt)
  │ RTSP (TCP)
  ▼
① Dekodieren          Leser-Thread: ffmpeg dekodiert jedes Bild, PTS → media_time      stream.py, video.py
  ▼
② Bildauswahl         Ein-Platz-Übergabe: nur das neueste Bild bleibt liegen          stream.LatestFrame, frames_from
  ▼                   (ersetzte Bilder und Ratenbegrenzung werden gezählt)
③ Detektion           RT-DETRv2, Personen                                             detection.py
④ Tracking            Duplikate, ByteTrack, Lifecycle; Rolle am Trackende              dedup.py, tracking/, pipeline.py
  ▼
⑤ Track-Ereignisse    track_started, line_crossed, track_ended                         live_state.py, scene.py
⑥ Momente sichern     Sicherungsregel → Ausschnitt als JPEG → Basis-Auftrag           bib_flow.capture, moments.py
  ▼                   bzw. Reserve-Vorrat / Nachfass-Auftrag
⑦ Scheduler           Basis vor Nachfassen, aussichtsreichste zuerst, stale/drop/cancel scheduler.py
  ▼
⑧ Extraktor           Worker-Thread: docTR auf dem Ausschnitt                          doctr_reader.py
⑨ Zuordnung           Torso-Regel über alle Personen des Bildes                        bib_attribution.py (in bib_flow.apply)
⑩ Track-Evidenz       Lesungen je Track, Kandidaten, plausibel; Nachfassen/Stornieren  bib_track.py, bib_flow.apply
  ▼
⑪ Zustand/Ereignisse  LiveState, EventLog (epoch:sequence), Laufdaten                  live_state.py, live.py
⑫ API                 REST /api/v1/…                                                   live_api.py
⑬ Telemetrie          eine Zeile je Sekunde                                            live.py (Ticker)
⑭ Monitoring          zeichnet ①–⑪ auf das analysierte Bild, RTSP-Publish              monitor.py
```

Threads: Leser (①), Analyse (②–⑥), Worker (⑦–⑩), Ticker (⑬), API-Server (⑫),
Monitoring-Render und -Publish (⑭). Eine Sperre (`LiveState.lock`) schützt
jede Änderung an Scheduler, `BibFlow` und Live-Zustand; Detektion und docTR
laufen außerhalb der Sperre. Einstieg: `python -m racevision.live run`
(installiert `race-vision.service`), Klasse `LiveService`.

## Stufen im Einzelnen

| Stufe | Eingabe → Ausgabe | Zustand | Zeit | Fehlerverhalten |
|---|---|---|---|---|
| ① Dekodieren (`StreamSource`, `FrameReader` mit `-rtsp_transport tcp -timeout 10000000`) | RTSP → `Frame` (RGB, `timestamp` = PTS, `source_index`, `SourceContext(source_id, run_id)`) plus Empfangszeit | ein ffmpeg-Prozess, ein Thread je Lauf | `media_time` aus ffmpeg `showinfo` (`-copyts`); ffmpeg setzt den RTSP-Beginn auf etwa 0 | Quelle nicht lesbar → `probe` scheitert, neuer Versuch nach 1, 2, 4 … 30 s; Ende, Abbruch oder 10 s ohne Daten → Lauf endet |
| ② Bildauswahl (`LatestFrame`, `frames_from`) | jedes dekodierte Bild → das neueste, wenn die Analyse frei ist, höchstens `analysis.max_rate_hz` | genau ein Bild | Live-Kante = `timestamp` des neuesten empfangenen Bildes | überschriebene Bilder: `frames_replaced`; zu früh genommene: `rate_skipped` |
| ③ Detektion (`PersonDetector`, `PekingU/rtdetr_v2_r18vd`, Eingang 640², Schwelle 0,25) | Bild → Personenboxen mit Score | keiner | – | Ausnahme beendet den Lauf („analysis error“), danach Neuverbindung |
| ④ Tracking (`suppress_duplicates`, `ByteTracker` mit `low_thresh` 0,25, `track_thresh` 0,5, `new_track_thresh` 0,6, `match_thresh` 0,8, 1,5 s Puffer; `TrackingPipeline(retain_history=False)`) | Boxen → `Observation` je Track (`provisional`/`confirmed`); `TrackSummary` mit Bewegungsrolle, wenn der Tracker den Track aufgibt | aktive Tracks, `TrackRecord` bis Trackende | Tracker rechnet in Medienzeit; ein Track ohne Zuordnung länger als 1,5 s endet | wie ③ |
| ⑤ Track-Ereignisse (`LiveState.observe/track_ended`, `scene.line_crossing`) | Beobachtungen → `track_started`, `line_crossed` (Fußpunkt zwischen zwei aufeinanderfolgenden **analysierten** Beobachtungen desselben Tracks), `track_ended` | `TrackView` je `(run_id, track_id)` bis 15 min nach Ende | `known_at` = Live-Kante beim Verarbeiten | – |
| ⑥ Momente sichern (`BibFlow.capture`, `CapturePolicy`, `crop_box` mit 8 % Rand, `encode_pixels` JPEG q95) | Beobachtungen + Bild → `TrackMoment` mit Ausschnitt, allen Personenboxen des Bildes und Qualitätswert; `base` → Auftrag, `reserve` → Vorrat oder Nachfass-Auftrag | Reserve-Vorrat je Track (`MomentStore`) | `captured_at` = Live-Kante beim Sichern | Box am Bildrand zu klein → kein Moment |
| ⑦ Scheduler (`Scheduler`) | Aufträge → nächster Auftrag für den Worker | Heap, höchstens 2 000 wartend | `started_at` = Live-Kante bei der Vergabe; älter als 300 s Medienzeit → `skipped: stale` | Überlauf → `dropped` (Nachfassen zuerst) |
| ⑧ Extraktor (`DoctrSpotter`, `db_resnet50` + `parseq`) | JPEG → `BibQuery` → `BibAttempt` mit Wörtern als `BibEvidence(claim="text")`, Regionen im Gesamtbild | Modell | Bearbeitungszeit wird je Auftrag protokolliert (`service_s`) | Ausnahme → `skipped: extractor_error: <Typ>`, Worker macht weiter |
| ⑨ Zuordnung (`TorsoAttributor` v2) | Evidenz + Personenboxen des gesicherten Bildes → Track je Wort oder Grund (`query_person`, `other_person`, `static_text`, `no_person`, `ambiguous`) | Index statischer Texte des Laufs | – | – |
| ⑩ Track-Evidenz (`number_of`, `Aggregation` v3: Score ≥ 0,5, ≥ 2 Bilder, 2-fache Stütze) | Zahlenlesungen → Kandidaten, Leader, Status; `BibFlow`: Nachfassen, Stornieren | Lesungen und Versuche je Track | `processed_at` = `known_at` = Live-Kante nach dem Leser | – |
| ⑪ Zustand, Ereignisse (`LiveState`, `EventLog`, `RunFiles`) | alles oben → Ereignisse mit `sequence`, Track-Zustand, Zeitleiste; `runs/<run_id>/*.jsonl` | 100 000 Ereignisse, Tracks bis 15 min nach Ende, 3 600 Telemetriezeilen | `recorded_at` UTC | Überlauf der Ereignisse → `gap` im Cursor |
| ⑫ API (`LiveApi`, `ThreadingHTTPServer`) | GET → JSON, unter derselben Sperre serialisiert | keiner | – | 400/404 mit `error` |
| ⑬ Telemetrie (Ticker) | Zähler → eine Zeile je Wandsekunde, alle 30 s ins Journal | Fenster der letzten ~10 s | – | Ausnahme protokollieren, Thread läuft weiter (Checkout-Korrektur vor Livetest v2) |
| ⑭ Monitoring (`MonitorPublisher`) | analysiertes Bild + Labels → Bild → ffmpeg (libx264 ultrafast) → RTSP | ein Bild | feste Ausgaberate | Ziel weg → Neustart mit 1…30 s Pause; die Analyse ist nicht betroffen |

## Derselbe fachliche Code wie offline

Die folgende Herkunftstabelle beschreibt die Erstimplementierung vom
2026-09-24. „Unverändert“ bezieht sich auf deren damalige Übernahme, nicht
auf sämtliche späteren Checkout-Änderungen.

| | Herkunft |
|---|---|
| `TrackMoment`, `CapturePolicy`, `MomentStore`, `Scheduler`, `Job`, fünf Ausgänge, `snapshot()` | PR #15, **unverändert** (nur `TrackMoment.pixels` und `encode_pixels`/`decode_pixels` hinzugefügt) |
| `TorsoAttributor`, `Aggregation`, `NumberReading`, `lookup`, `BibAttempt`/`BibEvidence` | PR #10–#15, **unverändert** |
| Sichern, Nachfassen, Stornieren, Lesungen sammeln | vorher Methoden von `Simulation` in `review/sched_run.py`, jetzt **refaktoriert** nach `racevision/bib_flow.py` (`BibFlow.capture`, `query`, `apply`, `skip`, `forget`) |
| `scene.line_crossing` | aus `zone_events` herausgelöst, Verhalten gleich |
| `TrackingPipeline(retain_history=False)`, `FrameReader(input_args)`, `probe_video(input_args, timeout)` | **neu**, abwärtskompatibel |
| `racevision/doctr_reader.py` | verschoben aus `review/doctr_extractor.py`, unverändert (alte Datei re-exportiert) |
| `stream.py`, `live_state.py`, `live_api.py`, `monitor.py`, `live_config.py`, `live.py` | **neu** für Live v1 |

Warum `bib_flow.py` die beiden Pfade tatsächlich zusammenführt: Alles, was
entscheidet, *welche* Momente gesichert, *welche* Aufträge erzeugt,
*wie* Ergebnisse zugeordnet und *wann* Arbeit storniert oder nachgefasst
wird, steht nur noch dort. Offline (`sched_run.py`) und live (`live.py`)
rufen dieselben vier Methoden auf und unterscheiden sich nur darin, woher das
Bild kommt, wer die Uhr führt und wer den Extraktor aufruft:

| | Offline `sched_run.py` | Live `live.py` |
|---|---|---|
| Bilder | aufgezeichnete Beobachtungen, kein Bild (`image=None`) | RTSP, neuestes Bild, Ausschnitt als JPEG |
| Uhr für `capture(t, …, captured_at)` | Medienzeit des Bildes (`captured_at = t`) | Medienzeit des Bildes, `captured_at` = Live-Kante |
| Extraktor | `ReplayExtractor` im selben Thread | docTR im Worker-Thread, außerhalb der Sperre |
| `apply(job, attempt, finish)` | `finish` = simulierte Fertigzeit | `finish` = Live-Kante nach dem Leser |

*Gemessen:* `sched_run.py` erzeugt nach der Verlagerung Byte für Byte
dieselben Aufträge, Versuche, Telemetrie, Ereignisse und Zusammenfassungen
wie vorher (Varianten „unbegrenzt“, „4×“, „plausibel storniert alles“) und
für „4×“ dieselben Dateien wie der in PR #15 abgelegte Lauf `sched_4x`.

## Bild- und Lastverhalten

„Die Analyse nimmt nur das neueste Bild“ heißt genau:

1. **Dekodiert wird jedes Bild** (ffmpeg, eigener Thread). Hier geht nichts
   verloren; empfangene Bilder zählt `source.frames_received`.
2. **Zwischen Leser und Analyse liegt genau ein Platz** (`LatestFrame`). Legt
   der Leser ein Bild ab, bevor die Analyse das vorige genommen hat, wird das
   vorige **überschrieben** und in `source.frames_replaced` gezählt.
3. **Die Analyse nimmt das liegende Bild**, sobald sie mit dem vorigen fertig
   ist. Liegt es näher als `1 / analysis.max_rate_hz` am zuletzt analysierten,
   wird es verworfen und in `analysis.rate_skipped` gezählt (bei 10 Hz und
   einer CPU mit ~1 Bild/s praktisch nie).
4. **Nur analysierte Bilder** gehen durch Detektion, Tracking,
   Linienquerung und Sicherung. Im ersten Livetest waren das 506 von 11 758
   empfangenen Bildern (4,3 %, *gemessen*).

**Was dadurch verloren geht:** alles, was nur in nicht analysierten Bildern
zu sehen war. Betroffen sind

- das **Tracking**: größere Zeitschritte, Tracks zerbrechen, zwei
  gleichzeitig querende Läufer verschmelzen;
- die **Linienquerung**: sie braucht zwei analysierte Beobachtungen desselben
  Tracks auf beiden Seiten der Linie;
- die **Sicherung**: ein Moment kann nur aus einem analysierten Bild
  entstehen. Ein BIB, das nur zwischen zwei analysierten Bildern lesbar war,
  existiert für die BIB-Kette nicht.

Verlustzerlegung und Ratenversuch: [LIVE_TEST_V1.md](LIVE_TEST_V1.md).

**Was gepuffert wird und was nicht:**

| | gepuffert? | Grenze | bei Überlast |
|---|---|---|---|
| dekodierte Bilder | nein (ein Platz) | 1 | ältere werden ersetzt (gezählt) |
| Detektion/Tracking | nein | – | die Analyserate sinkt, die Analyse bleibt in der Gegenwart |
| Basis-Aufträge (gesicherte Ausschnitte) | ja | 2 je Track, 2 000 insgesamt, Alter bis zur längsten Consumer-Verzögerung (Standard 60 s) | aussichtsreichere Momente ersetzen wartende desselben Tracks (`dropped: superseded`); ältere verfallen (`stale`) |
| Reserve-Momente | ja | 40 je Track, 120 s | ältester wird verdrängt bzw. freigegeben (gezählt) |
| Nachfass-Aufträge | ja | wie Basis, werden zuerst verworfen | warten hinter der Basis |
| Monitoring-Bilder | nein (ein Platz) | 1 | ersetzt (gezählt) |
| Ereignisse | im Speicher und auf Platte | 100 000 im Speicher | ältestes fällt heraus, Cursor meldet `gap` |

Überlast der **Detektion** zeigt sich also als sinkende Analyserate (weniger
Information, aber aktuell), Überlast der **Extraktion** als Rückstand
(verspätetes Wissen, aber zunächst nichts verloren). Der Moment-Vorrat
puffert Extraktionsarbeit, **nicht** Bilder: Er kann ein nicht analysiertes
Bild nicht zurückholen.

**Bedeutung für kurze BIB-Sichtfenster (Ski).** Der Dichte-Versuch fand
lesbare BIBs oft nur 1–1,5 s lang ([DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md)).
Bei einer Analyserate r gibt es in einem Fenster w etwa r·w analysierte Bilder
– bei 1 Bild/s also ein oder zwei Chancen, und nur, wenn das Tracking den
Läufer dabei hält (*abgeleitet*). Die Sicherungsregel begrenzt die
Basis-Aufträge ohnehin auf höchstens 2 je Sekunde und Track; die dichtere
Reserve entsteht nur aus analysierten Bildern. Für Ski ist deshalb die
Analyserate selbst die erste Stellgröße, nicht der Vorrat (*Hypothese*, am
Crosslauf-Material über die Querungen gestützt, für Ski ungeprüft).

## Scheduler und Moment-Vorrat im Livepfad

Tatsächlich verwendete Werte (Standardwerte der Klassen, im Livedienst nicht
konfigurierbar):

| Regel | Wert | Stelle |
|---|---|---|
| Basis-Moment | höchstens alle 0,5 s je Track, Person ≥ 90 px hoch; bei unveränderter Ansicht (Mitte und Höhe innerhalb 10 % der Höhe) erst wieder nach 10 s | `CapturePolicy` |
| Reserve-Moment | jede weitere Beobachtung mit Person ≥ 150 px und Fußpunkt in `scene.near_zone` (ohne Nahzone: nur Höhe) | `CapturePolicy` |
| Reserve-Vorrat | 40 je Track, ältester fällt heraus (`reserve_evicted`); nach 120 s Medienzeit freigegeben (`reserve_released`) | `MomentStore` |
| Priorität | Basis immer vor Nachfassen; innerhalb der Klasse der **aussichtsreichste** Moment zuerst: Personenhöhe in Pixeln, ×0,75 wenn die Person am Bildrand abgeschnitten ist ([OVERLOAD_V1.md](OVERLOAD_V1.md); gemessen an einer Kamera und einem Video) | `Scheduler(order="promise")`, `scheduler.promise` |
| Je Track | höchstens 2 wartende Basis-Aufträge; ein aussichtsreicherer Moment ersetzt den am wenigsten aussichtsreichen → `dropped: superseded` | `Scheduler.per_track`, `live.BASE_JOBS_PER_TRACK` |
| Veraltet | Medienzeit älter als die längste `telemetry.consumer_delays_s` (Standard 60 s) → `skipped: stale`; verfallene verlassen die Schlange auch, wenn die Reihenfolge sie nicht erreicht | `Scheduler.stale_after` |
| Obergrenze | mehr als 2 000 wartende → `dropped: max_pending`, Nachfassen vor Basis, älteste zuerst | `Scheduler.max_pending` |
| Nachfassen | eine Zahlenlesung für einen noch nicht plausiblen Track holt dessen Reserve-Momente im Abstand ±1 s als Nachfass-Aufträge und öffnet ein Fenster bis +1 s, in dem neue Reserve-Momente sofort Aufträge werden | `BibFlow.apply/capture`, `window = 1.0` |
| Plausibel | storniert **nur wartende Nachfass-Aufträge** des Tracks (`cancelled: plausible`); Basis-Momente werden weiter gesichert **und** ausgewertet | `BibFlow(cancel_kinds=("follow_up",))` |
| Laufende | ein Worker, ein Auftrag zur Zeit | `LiveService._worker` |

Der Befund aus PR #15 bleibt damit erhalten: Stornierte „plausibel“ auch die
Basis, würde eine früh wiederholte Fehllesung eingefroren (661 → „5251“).
Weil die Basis weiterläuft, kann spätere unabhängige Evidenz den Leader noch
ändern; `LiveState` meldet dann `bib_candidates_changed` mit dem neuen Status
(Test `test_plausible_cancels_follow_up_but_not_base_work`).

**Die fünf Ausgänge** (jeder Auftrag endet in genau einem, `jobs.jsonl`):

| Ausgang | Grund (`reason`) | Bedeutung |
|---|---|---|
| `executed` | – | ausgewertet, der Leser lieferte Evidenz |
| `no_hit` | – | ausgewertet, der Leser lieferte nichts – technisch, keine Aussage über den Athleten |
| `skipped` | `stale` | nicht ausgewertet, älter als die längste Consumer-Verzögerung |
| `skipped` | `run_ended` | nicht ausgewertet, der Lauf endete (Verbindung weg, Dienst gestoppt) |
| `skipped` | `extractor_error: <Typ>` | der Leser warf eine Ausnahme |
| `cancelled` | `plausible` | wartender Nachfass-Auftrag, Track schon plausibel |
| `dropped` | `superseded` | ein aussichtsreicherer Moment desselben Tracks hat ihn ersetzt (höchstens 2 wartend je Track) |
| `dropped` | `max_pending` | mehr als 2 000 wartende Aufträge |

*Gemessen im Livetest:* `executed`, `no_hit` und `skipped: run_ended` kamen
real vor; `skipped: extractor_error` im Handtest mit einem absichtlich
fehlschlagenden Leser. Seit der Planung nach Aussicht (2026-09-27,
[OVERLOAD_V1.md](OVERLOAD_V1.md)) auch `dropped: superseded`, `skipped: stale`
und `cancelled: plausible`; `dropped: max_pending` trat live nicht auf und
ist durch die Scheduler-Tests abgedeckt.

**Bei ~1 analysiertem Bild/s greift das Nachfassen praktisch nicht**
(*gemessen*, drei Läufe): Fast jedes Bild eines sich bewegenden Läufers ist
mehr als 0,5 s nach dem letzten Basis-Moment und verändert, also Basis.
Reserve entsteht nur bei fast stehenden Personen im Nahbereich (27 im ersten
Lauf, alle ungenutzt freigegeben); in drei Läufen entstanden zwei
Nachfass-Aufträge, keiner wurde vor Laufende ausgewertet.

## Zeitmodell im Livebetrieb

| Feld | Bedeutung | Woher live | Uhr |
|---|---|---|---|
| `media_time` | wann etwas im Bild war | PTS des Bildes, von ffmpeg `showinfo` gemeldet (`timestamp_origin: source_pts`; nur wenn der PTS fehlt, `estimated`) | Medienuhr der Quelle; für RTSP setzt ffmpeg den Beginn der Verbindung auf etwa 0 (erste Bilder bei 1,6–3,2 s, *gemessen*) |
| Live-Kante | „jetzt“ im Medienmaß | `media_time` des neuesten **empfangenen** Bildes (`LatestFrame.edge`) | läuft mit dem Tempo, in dem die Quelle liefert; steht still, wenn der Stream steht |
| `captured_at` | Sicherungszeit eines Moments | Live-Kante, wenn die Analyse den Moment sichert (nach Detektion und Tracking dieses Bildes) | Medienuhr; *gemessen* Median 1,1 s nach `media_time` |
| `created_at` | Auftrag angelegt | = `captured_at`; Nachfass-Auftrag aus dem Vorrat: `known_at` der auslösenden Lesung | Medienuhr |
| `started_at` | Auftrag an den Worker vergeben | Live-Kante bei `Scheduler.next` | Medienuhr |
| `processed_at` | Leser fertig | Live-Kante nach der Rückkehr des Lesers | Medienuhr |
| `known_at` | ab wann Race Vision es wusste | BIB-Ereignisse: = `processed_at`; Tracking-Ereignisse: Live-Kante beim Verarbeiten des Bildes; `track_ended`: Live-Kante, wenn der Tracker aufgibt (mindestens 1,5 s nach `last_seen`) | Medienuhr |
| `recorded_at` | Schreiben des Ereignisses | `time.time()` | Wanduhr UTC des Dienstes |
| `clock_anchor` | Zuordnung Lauf ↔ Wanduhr | `media_time` und Empfangszeit des ersten Bildes | Wanduhr, enthält Netz- und Dekodierlatenz |

Alle Medien- und Wissenszeiten sind Sekunden **eines Laufs**; nach einer
Neuverbindung beginnt eine neue Achse mit neuer `run_id`. Live sind
`captured_at`, `started_at`, `processed_at` und `known_at` **beobachtet**,
nicht modelliert (offline waren sie simuliert). Sie sind in Medienzeit
gemessen, nicht in Wanduhrzeit: Liefert die Quelle in Echtzeit (Kamera,
`ffmpeg -re`), entsprechen Medien- und Wandsekunden einander (*abgeleitet*:
im Test 523,1 Mediensekunden in 527 Telemetriesekunden). Steht der Stream,
steht die Live-Kante; ein Auftrag, der danach fertig wird, bekommt die letzte
Kante (*abgeleitet* aus dem Code, nicht gezielt getestet). Eine Umrechnung
auf die Wettkampf- oder LPE-Uhr gibt es nicht; `clock_anchor` ist nur eine
Näherung.

Der Name `captured_at` bleibt aus PR #15; der Auftrag nannte dieselbe Größe
`secured_at`.

## Überlast, Fehler und Wiederanlauf

### Start vor Verfügbarkeit der Quelle

Der Dienst kann am Vorabend starten, auch wenn der konfigurierte MediaMTX-Pfad
(etwa `course-live`) noch keinen Publisher hat oder der RTSP-Server noch nicht
erreichbar ist. Maßgeblich ist die effektive Quell-URL: Ein ausgewähltes Profil
überschreibt `source.url`. Die Quelle wird ohne Versuchslimit erneut geprüft;
nach ihrer Wiederkehr beginnt die Analyse automatisch. Zur Retry-Pause kommen
die Zeit für Probe und Decoderstart hinzu.

Während des Wartens antwortet die API: `pipeline.running = true`,
`source.connected = false`, `source.state = unreachable` und `source.error`
enthält den letzten Probe-Fehler. Nach einem Laufende steht zunächst
`disconnected`, nach dem nächsten fehlgeschlagenen Probe `unreachable`.
`connected` bedeutet, dass Probe und Laufstart erfolgreich waren; tatsächliche
Bildverarbeitung ist an `source.frames_received`, `source.last_frame_at` und
`pipeline.analysis_frames` erkennbar. Bei jeder Neuverbindung entsteht eine
neue `run_id`; die zuletzt beendete bleibt während des Wartens im Status stehen.

Eine fehlende Quelle benötigt keinen systemd-Neustart. Die Unit hat keinen
Netzwerk-Preflight und keine Abhängigkeit von einem lokalen MediaMTX-Dienst.
`Restart=on-failure` mit `RestartSec=5` fängt Prozessfehler ab;
`RestartPreventExitStatus=2` sperrt Wiederholungen bei Konfigurationsfehlern.
`race-vision check` ist eine separate Diagnose, keine Startbedingung der Unit.

### Meldungen und Fehlerfälle

Bei nicht erreichbarer Quelle bleiben die Retry-Pausen unverändert bei
1, 2, 4, 8, 16 und danach dauerhaft 30 Sekunden. Der erste Fehler und die
frühen Backoff-Schritte erscheinen als WARNING. Im 30-Sekunden-Dauerretry
erscheint höchstens alle fünf Minuten eine WARNING `source still unavailable ...`;
die übrigen Versuche stehen auf DEBUG. Die Drosselung nutzt die monotone Uhr
und betrifft nur Logs: `source.state`, `source.error` und `source.connected`
werden bei jedem fehlgeschlagenen Versuch weiterhin aktualisiert.
Ein erfolgreicher Probe meldet einmal INFO `source connected ...`, ein
anschließendes Streamende einmal WARNING `source lost ...`. Dienststopp und
Analysefehler erzeugen keine solche Verlustmeldung. Nach einer Verbindung
beginnt die Log-Drosselung beim nächsten Ausfall neu.

| Situation | Verhalten | Sichtbar in | Geprüft |
|---|---|---|---|
| RTSP nicht erreichbar (Pfad ohne Publisher, Host weg) | `probe` (ffprobe, 15 s) scheitert → `source.state = unreachable` mit Fehlertext; neuer Versuch nach 1, 2, 4, 8, 16, 30, 30 … s; der Dienst läuft weiter | Status, Journal | *gemessen*: MediaMTX 404, Wiederholungen bis 30 s |
| RTSP-Abbruch (Publisher beendet) | Leser endet, Lauf endet (`run_ended`, Grund `end of stream`), Tracks werden abgeschlossen, wartende Aufträge `skipped: run_ended`; danach wie oben | Ereignisse, `jobs.jsonl` | *gemessen* |
| Stream steht (TCP offen, keine Daten) | ffmpeg-Socket-Zeitlimit 10 s → Lauf endet; Grund wird ebenfalls als `end of stream` protokolliert | wie oben | *gemessen* im Handtest: Ende nach 10,4 s |
| MediaMTX-Neustart | Lauf endet; erneute Probes, bis Server und Publisher wieder verfügbar sind, dann neuer Lauf | Status, `run_ended`, `run_started` | Integrationstest mit isolierter Instanz (`test_rtsp_reconnect`); gemeinsamer MediaMTX nicht neu gestartet |
| Wiederkehr der Quelle | nächster erfolgreicher `probe` → neuer Lauf, neue `run_id`, Track-IDs von vorn | `run_started` | *gemessen* |
| Leser wirft eine Ausnahme | Auftrag `skipped: extractor_error: <Typ>`, nächster Auftrag | `jobs.jsonl`, Journal | *gemessen* im Handtest (7 von 14 Aufträgen) |
| Extraktion überlastet | aussichtsreichste Momente zuerst, je Track höchstens 2 wartend (`superseded`), ältere als die längste Consumer-Verzögerung `stale`; die Schlange bleibt kurz ([OVERLOAD_V1.md](OVERLOAD_V1.md)) | `jobs.age_at_start_s`, `backlog_s`, `load`, Ausgänge | *gemessen* 2026-09-27: vorher Rückstand bis 666 wartend/300 s; mit der Regel höchstens 30 wartend, ausgewertete Momente im Median 3–5 s alt; `superseded` und `stale` live aufgetreten |
| Reserve-Vorrat voll | ältester Reserve-Moment des Tracks fällt heraus | `moments.reserve_evicted` | live **nicht erreicht** (0), Unit-Test |
| Detektion zu langsam | weniger analysierte Bilder, keine Warteschlange | `analysis.fps`, `frames_replaced` | *gemessen* |
| Monitoring-Ziel nicht erreichbar | ffmpeg endet → `monitoring.state = error`, Neustart nach 1, 2, 4 … 30 s; `offer()` bleibt unter 1 ms | Status | *gemessen* im Handtest (Fehlertext ist die letzte ffmpeg-Zeile, nicht immer die Ursache) |
| Monitoring-Ziel kommt wieder | nächster Neustart publiziert | Status | *gemessen* im Handtest |
| Netz zum Monitoring-Ziel hängt (TCP ohne Antwort) | der Publish-Thread kann im Schreiben hängen; Analyse unberührt | – | **ungetestet** |
| ungültige `race-vision.yml` oder unbrauchbares `analysis.device` (etwa `cuda` in der CPU-Installation) | `race-vision run` endet mit Exit-Code 2; die Unit startet **nicht** neu (`RestartPreventExitStatus=2`), `systemctl status` zeigt `failed` mit der Meldung im Journal | Journal, `race-vision check` | *gemessen* mit einer systemd-Benutzereinheit: 0 Neustarts; Gegenprobe Laufzeitfehler (Exit 1): neu gestartet |
| SIGTERM / `systemctl stop` | Lauf endet mit `stopped`, Dateien geschlossen, Prozess endet | Journal | *gemessen*: 4 s |
| Neustart des Dienstes | Speicherzustand weg; neue Ereignis-Epoche → Cursor alter Epoche bekommt `reset`; Laufdaten bleiben auf Platte | `events.epoch` | Epochenwechsel *gemessen*; `reset` für fremde Epoche *gemessen* |
| Schnelle Wiederholung „verbinden, sofort Ende“ | jede Verbindung ist ein Lauf mit eigenem Verzeichnis; die Pause beginnt nach erfolgreichem `probe` wieder bei 1 s | – | **ungetestet** |

## Telemetrie

Eine Zeile je Wandsekunde (`/api/v1/telemetry`, `telemetry.jsonl`, alle
30 s eine Kurzfassung im Journal). Fensterwerte beziehen sich auf die
letzten rund 10 s.

| Feld | Einheit | Berechnung | Aussage |
|---|---|---|---|
| `live_edge` | s Medienzeit | `timestamp` des neuesten empfangenen Bildes | läuft die Quelle? |
| `source.frames_received`, `fps_received` | Anzahl, Bilder/s | Leser | Quellbildrate |
| `source.frames_replaced` | Anzahl | in ② überschriebene Bilder | wie viel die Analyse auslässt |
| `analysis.frames`, `fps` | Anzahl, Bilder/s | analysierte Bilder | tatsächliche Analyserate |
| `analysis.lag_s` | s | Live-Kante minus `media_time` des zuletzt analysierten Bildes | Verzögerung der Analyse |
| `analysis.rate_skipped` | Anzahl | in ② wegen `max_rate_hz` verworfen | – |
| `tracks.active/confirmed/plausible/unresolved/retained` | Anzahl | aktive Tracks des Laufs nach Status; `retained` alle gehaltenen | Last, Stand |
| `moments.base/reserve/reserve_held/taken/evicted/released` | Anzahl, kumuliert | `BibFlow`, `MomentStore` | Sicherung |
| `jobs.pending` | Anzahl je Klasse | wartende Aufträge | Warteschlange |
| `jobs.backlog_s`, `oldest_pending_s` | s | Live-Kante minus `media_time` des ältesten wartenden Auftrags je Klasse bzw. insgesamt | Rückstand |
| `jobs.deadline_margin_s` | s je D aus `telemetry.consumer_delays_s` | D minus Rückstand der **Basis** | negativ: der älteste wartende Basis-Auftrag käme für D zu spät. Unter der Planung nach Aussicht ist das meist ein wenig aussichtsreicher Moment, der bis zum Verfall wartet – für die ausgewerteten gilt `age_at_start_s` |
| `jobs.outcomes` | Anzahl, kumuliert | Ausgänge | nichts verschwindet |
| `jobs.done_per_s`, `submitted_per_s` | 1/s | Fenster | Durchsatz |
| `jobs.service_s` | s | Mittel der letzten 30 Leseraufrufe | Kosten je Auftrag |
| `jobs.age_at_start_s` | s | Mittel der letzten 30: Live-Kante bei Vergabe minus `media_time` | wie alt ausgewertete Momente sind, wenn sie drankommen |
| `jobs.load` | – | `submitted_per_s × service_s` | über 1 wächst der Rückstand (*abgeleitet*, Warteschlangen-Grundsatz) |
| `monitoring.*` | Anzahl | angeboten, verworfen, gezeichnet, geschrieben, Neustarts | Monitoring |

Nicht in der Telemetrie: Zeitanteile je Stufe (Detektion, Tracking,
Sicherung). Sie stehen in `PipelineStats`, werden aber nicht ausgegeben;
die Aufschlüsselung in [LIVE_TEST_V1.md](LIVE_TEST_V1.md#leistung-je-stufe)
stammt aus einem getrennten Messlauf. Eine Ampel (grün/gelb/rot) ist
**nicht** implementiert; die Rohdaten (Tiefe des Rückstands, Sekunden mit
negativer Reserve, Erholung) stehen in `telemetry.jsonl`. Einen `speed`-Wert
wie bei ffmpeg gibt es bewusst nicht: Die Analyse hängt nie zurück, sie lässt
Bilder aus; Rückstand gibt es nur in der Extraktion.

## Monitoring-Stream

Die Bestandsaufnahme aller Monitorwerte, des JSON-Exports und der Grenzen
einer späteren synchronisierten Aufzeichnung steht im
[Prüfbericht Monitor-Diagnose](MONITOR_DIAGNOSE.md). Die Diagnoseaufzeichnung
ist dort bewertet, nicht implementiert.

### Teilnehmer-Overlay im Browser

Die Frontend-Ergänzung unter **Teilnehmer-Overlay** speichert Aktivierung,
Profil, API-URL und Automatik lokal im Browser (`localStorage`, Schlüssel
`racevision.participant-overlay.v1`). Standardmäßig ist sie deaktiviert;
die Automatik ist vorbelegt. Beim Einschalten und beim erneuten Öffnen mit
aktivierter Funktion wird sofort geladen, danach bei Automatik alle fünf
Minuten. **Jetzt aktualisieren** lädt manuell. Anzahl und Zeitpunkt beziehen
sich auf den letzten erfolgreichen Abruf in diesem geöffneten Monitor;
Teilnehmerdaten werden nur im Arbeitsspeicher gehalten.

Die Aktualisierung läuft unabhängig von Bild-/Ereignisabrufen, verwendet keine
parallelen Anfragen und bricht nach 15 Sekunden ab. Abruf- und Parserfehler
behalten die letzte erfolgreiche Liste samt Zeitstempel. Änderungen und
Nachmeldungen werden durch vollständigen Austausch der Zuordnung übernommen.
Beim Wechsel von URL oder Profil wird die bisherige Liste verworfen, damit
keine Namen eines anderen Wettkampfs erscheinen. Ausschalten beendet Intervall,
laufenden Abruf und Einblendung; ein abgebrochener Abruf darf keine Daten mehr
übernehmen.

Angezeigt werden frische `bib_reading`-Ereignisse aus dem bestehenden
Ereignis-Cursor: Nummer und zugehöriger Name unten rechts, bei unbekannter Nummer
nur die Nummer. Eine neue Nummer ersetzt die Einblendung für drei Sekunden;
wiederholte identische Lesungen desselben Tracks verlängern sie nicht. Alte
Historienereignisse, fremde Läufe und der Wartezustand ohne Bild erzeugen keine
Einblendung. Erkennungen, Historie, JSON-Export und API bleiben unverändert;
der Namensabgleich ist ausschließlich eine Anzeigehilfe.

**Wettkampfprofile.** `PARTICIPANT_PROFILES` in
`racevision/static/monitor.js` enthält pro Profil eine `url` und
`parse(data) -> Map<Bib, Name>`. Die Profilauswahl wird daraus aufgebaut;
ein weiterer Wettkampf kann so eine eigene URL und eine vollständig andere
Parserstruktur erhalten. Die URL des gewählten Profils kann im Monitor
überschrieben werden; eine abweichende Datenstruktur benötigt einen passenden
Profilparser. Das ist unabhängig von den RTSP-Profilen des Livedienstes.

Das Profil `sparkassenlaufcup2026` verwendet die RACE-RESULT-API für Event
`376529` mit `selectorResult=11`. Am 24.10.2026 lieferte der direkte Abruf
HTTP 200 und 213 Teilnehmer als JSON-Array mit `Bib`, `FirstName` und
`LastName` (beispielsweise `300 | Sophia Adlung`). Weitere Felder werden
ignoriert. Numerische BIBs werden zu String-Schlüsseln; String-BIBs behalten
führende Nullen. Inkompatible Datensätze und widersprüchliche Namen derselben
BIB führen zu einem Aktualisierungsfehler statt zu geratenen Zuordnungen.

**CORS.** Der Abruf mit der Monitor-Origin lieferte
`Access-Control-Allow-Origin: *`. Der einfache CORS-GET ohne Zugangsdaten ist
damit zugelassen; ein zusätzlicher Proxy ist für diese API nicht erforderlich.
Der echte Abruf wurde durch den Profilparser und direkt in Chromium von der
Monitor-Origin geprüft. Chromium-Tests prüfen außerdem das Overlay und seine
Bedienung mit synthetischen Ereignissen, einschließlich Desktop-/Mobilansicht.
Falls eine andere Datenquelle CORS verweigert, ist die kleinste Lösung eine
Freigabe der Monitor-Origin an der Datenquelle. Alternativ käme ein begrenzter
Pfad eines bereits vorhandenen Reverse-Proxys als gesonderter Auftrag infrage.
`mode: no-cors` liefert keine lesbare JSON-Antwort. Backend und API bleiben
unverändert; keine zusätzlichen Endpunkte, Proxys oder Dienste.

### Browseransicht am Livedienst

`http://127.0.0.1:8780/monitor` (auch `/`) zeigt das analysierte Livebild und
rechts die chronologischen BIB-Ereignisse. Der API-Port ist über `api.port`
konfigurierbar. Die Review-Startseite verlinkt auf den Livedienst desselben
Rechners am Standardport 8780; bei abweichendem API-Port die Adresse direkt
öffnen. Die Review-Anwendung muss für den Live-Monitor nicht laufen und wird
auch nicht mit dem Dienst installiert.

Der Browser aktualisiert Bild, Status und Ereignisse ungefähr einmal pro
Sekunde; das HTTP-Bild ist stets der letzte vorhandene Analyseframe. Die
Analyse- und RTSP-Publishraten bleiben über die bestehenden Einstellungen
bestimmt.

Die API startet vor dem Laden der Erkennungsmodelle und vor dem ersten
RTSP-Verbindungsversuch. Die Oberfläche zeigt bereits dann „Warte auf Stream“;
weder eine aktive Quelle noch eine erfolgreiche Modellinitialisierung sind
Voraussetzung für den ersten HTTP-Zugriff. Ein Modellfehler beendet den
Prozess weiterhin als Laufzeitfehler für systemd; der früh gestartete
API-Server wird dabei geschlossen. Nach erfolgreichem Modellstart laufen
die vorhandenen, unbegrenzten RTSP-Retries weiter.

Unter dem Bild stehen Rechner-CPU und -RAM sowie CPU/RAM des Race-Vision-
Prozesses. Der vorhandene Sekundenticker liest dafür `/proc/stat`,
`/proc/meminfo`, `/proc/self/statm` und die CPU-Zeit des eigenen Prozesses;
die Messung läuft auch ohne Quelle. Rechner-CPU bedeutet Anteil an der
Gesamtkapazität (0–100 %), Prozess-CPU 100 % je ausgelastetem logischem Kern,
also gegebenenfalls mehr als 100 %. Prozess-RAM ist RSS, Kindprozesse wie
ffmpeg sind nicht darin enthalten. Rechner-RAM ist Gesamt minus
`MemAvailable`, also unter Berücksichtigung zurückgewinnbarer Caches.
Ein eindeutig als CPU-Sensor erkennbarer Linux-Thermalsensor wird zusätzlich
angezeigt; ohne Sensor bleibt die optionale Temperatur weg. Fehlende Werte
erscheinen als „—“, veraltete Messwerte als solche, niemals als erfundene Null.
Es sind keine zusätzlichen Pakete, Agenten oder Messdienste erforderlich.

Der dauerhaft sichtbare Bereich **Wirksame Konfiguration** zeigt nur lesend das
ausgewählte Profil (oder direkte Quellkonfiguration), den tatsächlich
verwendeten Pfad, die RTSP-Quelladresse mit Server und Port, Transport,
Verbindungsstatus, letzte erfolgreiche Verbindung (UTC) und Version.
Die Werte stammen aus dem aufgelösten `LiveConfig` des laufenden Dienstes;
Profil- und CLI-Vorrang sind bereits angewendet. Es wird keine YAML-Datei im
Browser neu interpretiert. Die Anzeige maskiert Benutzername und Passwort;
die bestehende API maskiert das Passwort. Bei einer URL ohne expliziten Port
zeigt der Monitor den tatsächlich verwendeten RTSP-Standardport 554 an.
„Letzte Verbindung“ ist der Zeitpunkt des letzten erfolgreichen Probe-/
Laufstarts, keine Garantie für einen bereits analysierten Frame; der Wert
bleibt beim Abbruch erhalten und wird nach Wiederverbindung aktualisiert.
Vor der ersten erfolgreichen Verbindung steht „Noch keine Verbindung“.

**Kompaktes Desktoplayout.** Ab 1.000 CSS-Pixeln Fensterbreite ist die Seite
auf die verfügbare Fensterhöhe begrenzt: schmale Kopfzeile mit Version und
Verbindungsstatus, links das höhenbegrenzte 16:9-Bild samt Legende, rechts
die BIB-Historie. Analyse-/Rechnerwerte und die Streamkonfiguration stehen
darunter. Quelladresse, Stream und Transport sind ohne Aufklappen sichtbar.
Bei vielen Beobachtungen scrollt nur die Historienliste; Bild und wesentliche
Statuswerte werden nicht aus dem Fenster gedrängt. Das gilt auch während des
Wartens auf die Quelle. Auf schmalen Mobilfenstern ordnen sich die Bereiche
untereinander an; dort bleibt vertikales Seitenscrollen möglich.
Die Änderung betrifft HTML/CSS und Darstellung, nicht Medien- oder
Erkennungsverarbeitung. Die vorhandene Ansicht bleibt `/monitor`; eine
separate Dashboard-Route wird nicht eingeführt.

Bestandsaufnahme und kleinste Erweiterung des bisherigen Standes 0.1.3:

| Wunsch | Bereits vorhanden / wiederverwendet | Ergänzt |
|---|---|---|
| Analysiertes Livebild | `LiveService._labels`, ein Monitor-Renderer auf den tatsächlich analysierten Bildern; RTSP-Publisher nach MediaMTX | HTTP-JPEG desselben gerenderten Bildes und Browserseite am vorhandenen API-Server; keine zweite Dekodierung oder Inferenz |
| Personenboxen, BIB und Farben | Personenboxen, Track-ID, BIB-Leader, BIB-Farben und Detailinformationen | Boxfarbe für tatsächlichen Tracking-Lifecycle getrennt von der BIB-Farbe der Beschriftung; `no_attempt` und `no_reading` unterscheidbar, Legende |
| Beobachtungen nach Bildaustritt | `bib_reading`, `bib_candidates_changed`, `bib_plausible`, Late Binding und Trackdetails; beendete Tracks 15 min gehalten | Seitliche Ereignisliste, die nach Trackende und Quellenabbrüchen bestehen bleibt; Seiten mit 50 Einträgen, Live-Folgen und JSON-Export |
| Zeitpunkt, Qualität, Korrekturen | UTC `recorded_at`, Bildzeit `media_time`, Wissenszeit `known_at`, Track/Run, OCR-Score, Bildzahl, Stütze und unveränderliche Änderungsereignisse | Anzeige dieser Fakten, sichtbare Leader-/Statusänderungen; keine Umrechnung in angebliche Richtigkeitswahrscheinlichkeit |
| Stream und Leistung | Status-API, Telemetrie, Reconnect-Zähler, Laufende mit Grund | Gemeinsame Anzeige von Quellzustand, Analyse-/Quellrate, Analyseabstand, OCR-Rückstand, wartenden Aufträgen und Verbindungsenden |
| Offline-Review | Videosichtung, M3a-Kandidatenansicht, `/e2e` für gespeicherte BIB-Läufe | Link zum Livedienst; kein Umbau der Offline-Ansichten in eine zweite Live-Pipeline |

**Betreiberstart.** In der installierten `/etc/race-vision/race-vision.yml`
die vorhandenen Einträge anpassen (übrige Einstellungen beibehalten):

```yaml
profile: ""                       # ein Profil würde source.url überschreiben
source:
  id: course01
  url: rtsp://127.0.0.1:8554/course-live
  rtsp_transport: tcp
monitoring:
  enabled: true
  publish_url: auto               # course-live → course-racevision
api:
  enabled: true
  listen: 127.0.0.1               # Browser auf demselben Rechner
  port: 8780
```

MediaMTX darf entfernt stehen: dann die Quelladresse entsprechend ändern.
Das Monitoring bleibt der vorhandene RTSP-Publisher; MediaMTX muss das
Publizieren des abgeleiteten Pfads erlauben. Ein Publish-Fehler blockiert
das lokale HTTP-Bild und die Analyse nicht. Für das Browserbild sind weder
HLS/WebRTC-Konfiguration noch Browser-RTSP-Plugins erforderlich.

```bash
sudo race-vision check --config-only
sudo systemctl restart race-vision
journalctl -u race-vision -f
# Danach im lokalen Browser: http://127.0.0.1:8780/monitor
```

Der Dienst darf bereits am Vorabend laufen: bei fehlendem `course-live`
bleibt die Browserseite mit „Warte auf Stream“ und Fehlertext erreichbar.
Bei Wiederkehr startet die Analyse automatisch. Nach Unterbrechungen bleibt
die Liste erhalten, eine neue Verbindung erhält eine neue `run_id`.
Tracking-IDs sind nur innerhalb eines Laufs eindeutig. Die Box ist gelb für
`provisional`, blau für `confirmed`; die BIB-Beschriftung ist grau für
`no_attempt`, violett für `no_reading`, rot für `unresolved` und grün für
`plausible`. `confirmed` sagt nichts über die Nummer aus; `plausible` ist
keine menschlich verifizierte Identität.

**Zeiten und Rückstand.** Die Liste folgt der Ereignisreihenfolge, nicht der
Bildzeit: eine verspätete Lesung über eine bereits verschwundene Person kommt
später hinzu. UTC ist der Zeitpunkt der Meldung, keine vermessene
Kamera-Aufnahmezeit. Bild-/Wissenszeiten sind Mediensekunden des jeweiligen
Laufs. Analyseabstand ist die Differenz zur Live-Kante; OCR-Rückstand ist das
Alter des ältesten wartenden Auftrags, keine geschätzte Restdauer. Während
des Wartens werden alte Telemetrieraten nicht als aktuelle Leistung angezeigt.
Bildalter wird separat angezeigt; bei Quellen-/API-Ausfall, einem alten
Run-Bild oder mehr als zehn Sekunden ohne neues Renderbild wird das Bild
ausgeblendet. Ein stehengebliebenes Bild gilt damit nicht als Live-Nachweis.

**Historiengrenzen.** Die Browserseite liest den vorhandenen Ereignis-Cursor
mit Pagination, dedupliziert Meldungen und setzt nach API-Abbrüchen fort.
Quellenabbrüche löschen die Browserliste nicht. Ein Dienstneustart erzeugt
eine neue Epoche; bereits empfangene Browsermeldungen bleiben mit ihrer
Herkunft erhalten. Die API hält 100.000 Ereignisse, der Browser höchstens
100.000 angezeigte BIB-/Laufende-Einträge. Speicherlücken und Begrenzungen
werden ausdrücklich gemeldet. Beim Neuladen der Seite wird die noch
verfügbare API-Historie neu eingelesen; Browserdaten werden nicht dauerhaft
gespeichert. Der JSON-Export sichert die empfangenen Meldungen einschließlich
Lückenhinweisen. Vollständige, dauerhafte Ereignisse stehen weiterhin in
`<storage.dir>/runs/<run_id>/events.jsonl`; eine Archivansicht über mehrere
Dienstneustarts ist nicht Bestandteil dieser kleinen Erweiterung.

API und Browsermonitor haben dieselbe Bind-Adresse und keine Anmeldung.
Für einen anderen Rechner im vertrauenswürdigen Netz `api.listen` passend
setzen und `http://<Race-Vision-Rechner>:8780/monitor` öffnen
([Installation](INSTALLATION.md#ports-und-netz)).

### Bestandsaufnahme und Wettkampfansicht, 2026-10-07

Der Renderer und die Übergabe wurden vollständig geprüft. Keine zweite
Datenstruktur für Tracking/OCR wird aufgebaut. Verfügbare Daten und Anzeige:

| Vorhandene Quelle | Normal (`details: false`) | Details (`details: true`) |
|---|---|---|
| Track-ID, aktuelle Personenbox | Dauerhaft, alle Personen unabhängig von Rolle | Ebenso |
| Technischer Lifecycle | Keine BIB-Bestätigung daraus ableiten | Explizit `Track: provisional/confirmed`; `(vorl.)` in voller Beschriftung |
| BIB-Leader und technischer Regelstatus | Nummer `?` unresolved / `✓` plausible / `—` ohne Lesung | Ebenso, mit vorhandenen tatsächlichen Statuswechseln |
| `view.attempts`, `view.readings` | `OCR 7/4`, auch als benachbartes Panel bei kleiner Box | Ausgeschriebene Zähler; Alter hat Vorrang |
| `first_seen`, `last_seen` | Kein Alter in der Standardzeile | `Alter 40.0s`, beobachtete Medienzeitspanne |
| `bib_timeline` | Aktueller Zustand | Erstmaliges plausible aus erstem passenden Timeline-Eintrag, nicht `bib.known_at`; letzte tatsächliche Leader-/Statuswechsel |
| Zugeordnete Lesungen | Anzahl | Erste Wissenszeit, letzter OCR-Score, vorhandene Regionen der letzten Sekunde |
| Kandidaten, Frames, Stütze | Keine zusätzliche Historie | Vorhandene Alternativen/Evidenz bei Platz |
| Szenenlinien/-zonen, scene_events | Konfigurierte Geometrie | Zusätzlich vorhandene Querungszeiten/Name/Richtung und Boxunterkante als Hilfspunkt |
| Globale Telemetrie | Profil/source.id, fps, aktive Tracks, unresolved, Queuejobs/-tracks; Run-ID, Version/Commit klein | Zusätzlich ältestes wartendes Bild und Fristreserve |
| Grund fehlender OCR, Pending pro Track | Nicht ausreichend im übergebenen TrackView vorhanden | **Nicht erfunden**; keine Ursache aus null Attempts ableiten |

**Vorher:** Diese Daten waren bereits vorhanden; Standardpanels enthielten
zusätzlich Alter/Querung und deckten Bildflächen vollständig ab. Bei Platzmangel
konnten OCR-Zähler entfallen und Schrift bis zehn Pixel schrumpfen. Alternative
Labelpositionen hatten keine ausdrückliche Zuordnungslinie; nachfolgende Boxen
konnten bereits gezeichnete Texte kreuzen. Der Kopf bestand aus drei Zeilen.

**Jetzt:** Standardpanels zeigen nur ID/BIB und Attempts/Readings. Ein kleines
Personenrechteck wird nicht mit Diagnosezeilen gefüllt; notwendige Zähler stehen
in einem kompakten benachbarten Panel. Bevorzugte Schrift 16 px bei 960-px-Ausgabe,
normalerweise mindestens 12 px; nur außergewöhnlich lange Texte bei sehr
schmaler Gesamtausgabe benötigen kleinere Schrift. Kollisionen mit anderen
Panels und Personenboxen werden bei der Positionierung berücksichtigt.
Ausweichende Panels werden mit einer farbigen Linie und einem Ankerpunkt mit
der eigenen Box verbunden. Die Platzierungsreihenfolge ist nach Track-ID stabil;
keine neue zeitliche Layout-/Trackinghistorie wird geführt. Sämtliche Boxen
werden vor sämtlichen Labels gezeichnet.

Textflächen einschließlich des Kopfes sind halbtransparent; Schrift und
Umrisse bleiben deckend. Einstellbar ausschließlich für die Darstellung:

```yaml
monitoring:
  details: false
  background_opacity: 0.55  # 0 transparent, 1 deckend
  font_size: 16             # 12–28 px
```

Der Kopf nutzt zwei Zeilen, z. B. `START | 2.0 fps | Tracks 8 | ? 3 | Q 4
jobs/2 tracks`, darunter Run-ID/Version/Commit. Im Detailmodus kommen vorhandene
Queueinformationen hinzu. Die globale Queue ist **nicht** der Grund für einen
bestimmten Track ohne Lesung. ID-Sprünge, nicht getrackte Athleten und
Helfertracks können visuell erkannt werden; der Monitor diagnostiziert sie
nicht automatisch. Vorhandene Rollen werden nicht zu Athletenwahrheit umgedeutet.

Auch transparente Flächen und Kollisionsauswahl können in einem dichten Feld
nicht alle Texte gleichzeitig ohne Überdeckung zeigen. Die Ursprungsbilder
bleiben in der unabhängigen LPE/MediaMTX-Aufzeichnung erhalten. Scene-Profilierung
ist höchstens Folgearbeit, hier nicht implementiert. Streamprofile sind unverändert.


- **Bildquelle:** das Bild, das die Analyse gerade verarbeitet hat (②) – keine
  eigene Dekodierung. Bei ~1 analysiertem Bild/s ruckelt der Stream sichtbar.
- **Inhalt**, nur vorhandener Zustand: Personenbox und permanente technische
  Track-ID `T<id>`. Standard: `T4039  84 ✓`, `T4906  3 ?` oder `T12  —`.
  BIB-Beschriftung: grau = `no_attempt`, violett = `no_reading`
  (keine Ziffernlesung), rot = `unresolved`, grün = `plausible`.
  Boxfarbe: gelb = Tracking-`provisional`, blau = Tracking-`confirmed`.
  Das Häkchen ist keine verifizierte richtige BIB;
  Track-`confirmed` wird nicht als BIB-Bestätigung ausgegeben.
- **Kompakte Zusatzzeile:** `OCR 16/15` bedeutet ausgeführte eigene
  Versuche / zugeordnete Ziffernlesungen. Lesungen sind keine Anzahl erfolgreicher Jobs und können
  mehrere Regionen oder zugeordnete Nachbarlesungen umfassen. Das Trackalter steht in der Detailansicht. Bei Platzmangel
  entfallen optionale Details, nicht ID/Nummer oder die vorhandenen Zähler.
- **Positionierung:** bevorzugt innerhalb der beschnittenen Personenbox mit
  kontrastierendem Hintergrund. Kleine Boxen erhalten kleinere beziehungsweise
  zweizeilige Labels. Alternative Boxecken oder nahe Bildpositionen reduzieren
  Überschneidungen bereits platzierter Panels. In dichten Szenen bleibt
  unvermeidbare Überlappung möglich; keine Layoutlogik kann allen Text auf
  beliebig wenig Fläche darstellen.
- **Standardkopf:** Profil/Quellenkennung, Analyse-fps, wartende Jobs/Tracks,
  aktive Tracks und ungelöste BIB. Version/Commit (`*` bei lokal geändertem
  Checkout) und Run-ID zur Zuordnung. Keine langen Evidenzhistorien im
  Standardbild. Vollständige Telemetrie bleibt in der API.
- **Ausführliche Ansicht:** `monitoring.details: true` zeigt die vorhandenen
  längeren Trackdetails, erste Plausibilität, tatsächliche Statuswechsel,
  OCR-Score, Stütze/Alternativen und Fristreserven. Keine künstlichen
  Verdeckungs-/Abwesenheits-/Athletenzustände. Tracking-`(vorl.)` bezeichnet
  ausschließlich den technischen Lifecycle. Höchstens acht Zeilen je Box.
- **Linien/Zonen:** konfigurierte Szenenlinien orange, Zonenumrisse blau;
  orange Punkte markieren in der Detailansicht die untere Boxmitte.
  Vorhandene Querungen zeigen dort Name/Zeit/Richtung. Ohne
  vorhandene Linie wird keine Querung erfunden. Keine Fuß-Keypoints und
  keine Garantie offizieller Start-/Zielzeit.
- **BIB-Regionen:** Lesungen der letzten Sekunde Medienzeit magenta.
  Alle längeren Historien und Diagnosen bleiben über die
  [Track-API](API.md) erreichbar. Keine zweite Detektion, OCR oder
  eigener Evidenzspeicher. Keine Rohvideoaufzeichnung.
- **Übergabe:** Die Analyse ruft `offer()` auf (Ein-Platz, wartet nie; ein
  noch nicht gezeichnetes Bild wird ersetzt und in `dropped` gezählt). Ein
  Render-Thread zeichnet und skaliert auf `monitoring.width`.
- **Publizieren:** Ein zweiter Thread schreibt das jeweils neueste
  gezeichnete Bild mit fester Rate `monitoring.fps` in einen ffmpeg-Prozess
  (`rawvideo` → `libx264 -preset ultrafast -tune zerolatency`, GOP 2 s,
  `-f rtsp -rtsp_transport tcp`), der an die aufgelöste Ziel-URL
  publiziert (`monitoring.publish_url`, bei `auto` aus `source.url`
  abgeleitet: `finish-live` → `finish-racevision`, siehe
  [INSTALLATION.md](INSTALLATION.md#race-visionyml)); `race-vision check` und
  `/api/v1/status` zeigen sie. Zwischen zwei Analysebildern wird das letzte wiederholt.
- **Wiederanlauf:** Endet ffmpeg (Ziel weg), `state = error`, Neustart nach
  1, 2, 4 … 30 s; nach 10 s stabilem Betrieb beginnt die Pause wieder bei 1 s.
  Ändert sich die Bildgröße, startet der Encoder neu.
- **Warum die Analyse nicht blockiert:** Die Analyse berührt nur `offer()`
  (eine Zuweisung unter einer eigenen Bedingungsvariable, gemessen < 1 ms,
  auch bei unerreichbarem Ziel). Zeichnen, Kodieren und Netz laufen in den
  beiden Monitoring-Threads. Ein hängendes Schreiben blockiert nur den
  Publish-Thread (**ungetestet**).

**Last des Monitorings** (*gemessen* 2026-09-27, Lenovo M75q Gen 5, 12
logische CPUs, Quelle `finish-live` 1920×1080 mit 50 fps am lokalen MediaMTX
1.21.1, `bib.extractor: doctr`, keine Szene, `fps: 10`, `width: 960`; zwei
Läufe von je 75 s nacheinander aus dem Checkout, A ohne, B mit Monitoring):

| | A ohne | B mit Monitoring |
|---|---|---|
| CPU Race Vision (Prozessbaum) | 11,1 Kerne | 11,1 Kerne; davon Monitoring-ffmpeg ≈ 0,08 Kerne (6,9 s CPU) |
| System ausgelastet | 97 % | 97 % |
| Analyserate | 1,72 Bilder/s | 1,66 Bilder/s |
| docTR je Auftrag (`service_s`) | 2,54 s | 2,75 s |
| erledigte Aufträge | 0,51/s | 0,39/s |
| eingereichte Aufträge | 0,5–2,4/s | 1,0–5,6/s |
| Rückstand am Ende | 53 Aufträge, ältester 63 s | 227 Aufträge, ältester 69 s |
| Monitoring | – | `publishing`, 0 verworfen, `finish-racevision` im MediaMTX Monitor |

*Abgeleitet:* Das Monitoring selbst kostet wenige Prozent eines Kerns. Weil
die CPU schon ohne Monitoring voll ausgelastet ist, geht dieser Anteil der
Analyse ab; die Unterschiede bei Analyserate und docTR-Zeit (3 % bzw. 8 %)
liegen in dieser Größenordnung, sind aber mit zwei kurzen Läufen nicht von
Schwankungen zu trennen. Der Rückstand wuchs in **beiden** Läufen stetig; der
größere Rückstand in B folgt vor allem aus mehr eingereichten Aufträgen (mehr
Personen im Bild während B), nicht aus dem Monitoring. Die Überlast besteht
unabhängig vom Monitoring. Nicht mitgezählt: Der MediaMTX Monitor startet für
seine Vorschau einen eigenen ffmpeg-Prozess in MediaMTX
(`__preview__/finish-racevision`, `nice`, ein Thread).

## Laufdaten

Je Verbindung `<storage.dir>/runs/<run_id>/`:

| Datei | Inhalt |
|---|---|
| `run.json` | Quelle, Bildgröße, Version, Extraktor, Szene |
| `events.jsonl` | alle Ereignisse dieses Laufs wie in der API |
| `jobs.jsonl` | jeder Auftrag mit Ausgang, Grund, Zeiten, `service_s` |
| `attempts.jsonl` | jeder ausgeführte Versuch (`BibAttempt` mit `known_at`) |
| `telemetry.jsonl` | eine Zeile je Sekunde |
| `tracks.jsonl` | Track-Zusammenfassung beim Trackende, BIB-Stand **zu diesem Zeitpunkt** |
| `tracks_final.jsonl` | Endstand je Track (beim Vergessen nach 15 min oder am Laufende), mit BIB-Zeitleiste |

Nicht gespeichert werden die Personenbeobachtungen je Bild; eine
nachträgliche Auswertung des Trackings eines Livelaufs ist deshalb nur über
Ereignisse und Zusammenfassungen möglich. Eine automatische Löschung gibt es
in v1 nicht (erster Lauf: rund 2 MB für 9 Minuten).

## Erkenntnisse aus dem realen Livepfad

Belege und Zahlen in [LIVE_TEST_V1.md](LIVE_TEST_V1.md).

1. **Auf dieser CPU ist die Analyserate der Engpass.** Die Analyse erreichte
   ~1 Bild/s statt 10 Hz, weil Detektion und docTR sich die Kerne teilen:
   Detektion allein 2,7 Bilder/s, neben docTR 0,98 (*gemessen*). Gleichmäßige
   1 Hz verlieren 11–13 von 40 Zieleinläufen, 2 Hz 3, 5 Hz 1 (*gemessen*,
   Ratenversuch); live mit ungleichmäßiger Analyse gingen 20 verloren. Den
   Mehrverlust schreiben wir den Lücken ohne analysiertes Bild zu
   (*Hypothese*).
2. **Das Nachfassen aus PR #15 greift bei ~1 Bild/s praktisch nicht**
   (Abschnitt oben).
3. **Late Binding ist live der Normalfall**, durch den Rückstand der
   Extraktion verstärkt: alle plausiblen Nummern erst nach dem Trackende,
   bis 154 s nach der Medienzeit (*gemessen*).
4. **Ein Laufende verwirft den Rückstand.** Im Test endeten 8 von 21
   erkannten Zieleinläufen ohne einen einzigen ausgewerteten Moment, weil
   ihre Aufträge beim Stopp noch warteten (*gemessen*).
5. **Die Track-Zusammenfassung beim Trackende reicht als Endstand nicht**;
   deshalb `tracks_final.jsonl` (*gemessen*: 3 von 64 Tracks mit BIB-Stand
   am Trackende, 23 im Endstand).
6. **Die Architektur hält unter der gemessenen Last:** keine unbegrenzte
   Warteschlange, jeder Auftrag mit Ausgang, die Analyse bleibt in der
   Gegenwart, Monitoring und API bremsen nicht (*gemessen* für die
   aufgetretene Last; `stale`/`dropped`-Grenzen live nicht erreicht).

## Bekannte Grenzen

- eine Quelle, ein Worker, ein Prozess; nur CPU;
- nur ein über MediaMTX eingespielter Stream (niedrige Bitrate, 15–30 fps
  variabel), keine Kamera, kein Skilanglauf-Pulk, kein Mehrstundenlauf;
- eine Unterbrechung beendet den Lauf, wartende Aufträge verfallen,
  Track-IDs beginnen neu;
- Zustand nur im Speicher; Personenbeobachtungen werden nicht gespeichert;
- `TorsoAttributor._seen` und `CapturePolicy._last` wachsen mit der
  Laufdauer (klein, aber unbegrenzt);
- API und Monitoring ohne Anmeldung;
- docTR ist ein allgemeiner Texterkenner ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)),
  Lizenz der Gewichte ungeklärt ([THIRD_PARTY.md](../THIRD_PARTY.md)).

## Bewusst nicht gebaut

Mehrere Quellen oder Worker, verteilter Scheduler, Message-Broker (Redis,
RabbitMQ, Kafka), Kubernetes, GPU-Verteilung, Plugin-System, Health-Manager
und Ampel, Push-Transport, Schreiben in die `mediamtx.yml`, Löschen alter
Laufdaten, Optimierung für Skilanglauf.

## Telemetriefehler

Der Ticker protokolliert Ausnahmen mit Traceback und versucht den nächsten
Sekundentakt erneut. Ein fehlgeschlagener Takt wird nicht nachträglich als
erfolgreiche Messung ausgegeben; Lücken bleiben in den Laufdaten sichtbar.

## Begrenzung der Zuordnungshistorie im Dauerlauf

Im Livepfad läuft die Historie für festen Bildtext nach 120 Sekunden
Wissenszeit ab. Der Ticker räumt auch in OCR-Pausen ab; neue Versuche räumen
vor der Zuordnung ab. Kürzlich beendete Tracks bleiben innerhalb dieses
Fensters als Beleg für festen Bildtext erhalten. Beim Vergessen eines Tracks
entfällt außerdem dessen Zustand in `CapturePolicy._last`. Offline bleibt
die Zuordnungshistorie ohne gesetztes Zeitfenster unverändert.
