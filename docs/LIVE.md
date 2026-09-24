# Live Pipeline v1

Primärer Ort für den Livebetrieb: wie Race Vision einen laufenden RTSP-Stream
dauerhaft analysiert, welche Komponenten dabei zusammenwirken, welches
Zeitmodell gilt, wie Überlast, Fehler und Wiederanlauf aussehen und was die
Telemetrie bedeutet. Die REST-API steht in [API.md](API.md), Installation und
`race-vision.yml` in [INSTALLATION.md](INSTALLATION.md), die fachlichen
Bausteine der BIB-Kette in [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand (2026-09-24):**

- **implementiert und real getestet:** eine RTSP-Quelle, ein Rechner, ein
  Prozess. Personenerkennung und Tracking, gesicherte Momente, Scheduler,
  docTR als Leser, Zuordnung, Track-Evidenz, Ereignisse, REST-API,
  Telemetrie, Monitoring-Stream nach MediaMTX, Neuverbindung, sauberes
  Beenden. Getestet mit einem aufgezeichneten Crosslauf, der über den
  lokalen MediaMTX als RTSP-Stream eingespielt wurde (siehe
  [Messung](#erster-livebetrieb-2026-09-24)).
- **implementiert, nur in einer Staging-Umgebung getestet:** `install.sh`,
  `upgrade.sh`, `uninstall.sh` (siehe [INSTALLATION.md](INSTALLATION.md#geprüft)).
- **nicht implementiert:** mehrere Quellen, mehrere Worker, GPU-Verteilung,
  Push (SSE/WebSocket), Health-Ampel, Startlistenabgleich.

## Datenfluss

```text
MediaMTX / RTSP (lokal oder entfernt)
  │
  ▼  Leser-Thread: ffmpeg dekodiert jedes Bild, behält nur das neueste  (stream.py)
  │                ersetzte Bilder werden gezählt
  ▼  Analyse-Thread: Personenerkennung → Tracking                        (pipeline.py)
  │                  → Momente sichern (Ausschnitt als JPEG)              (bib_flow.py, moments.py)
  │                  → Basis-Aufträge an den Scheduler                   (scheduler.py)
  │                  → Track-Ereignisse, Linienquerung                   (live_state.py)
  │                  → Monitoring-Bild anbieten (verwirft, wartet nie)   (monitor.py)
  ▼  Worker-Thread: Auftrag → docTR → Zuordnung → Track-Evidenz          (doctr_reader.py, bib_flow.py)
  │                 → Nachfassen / Stornieren, BIB-Ereignisse
  ▼  Zustand + Ereignisse (live_state.py) ──┬── REST /api/v1/…          (live_api.py)
                                            ├── Laufdaten runs/<run_id>/*.jsonl
                                            └── Telemetrie je Sekunde (Ticker-Thread)
Monitoring-Thread: zeichnet vorhandenen Zustand → ffmpeg → RTSP-Publish
```

Eine Sperre (`LiveState.lock`) schützt jede Zustandsänderung; Modellaufrufe
(Detektion, docTR) laufen außerhalb. Der Dienst ist ein Prozess
(`python -m racevision.live run`, installiert als `race-vision.service`).

## Derselbe fachliche Code wie offline

Die fachliche Logik aus PR #15 (sichern, Basis vor Nachfassen, Nachfassen
um eine Zahlenlesung, „plausibel“ storniert nur Nachfass-Arbeit) liegt jetzt
in `racevision/bib_flow.py` und wird von beiden Aufrufern benutzt:

| | Offline (`review/sched_run.py`) | Live (`racevision/live.py`) |
|---|---|---|
| Bilder | aufgezeichnete Beobachtungen in Medienzeit | RTSP, neuestes Bild |
| Uhr | simulierte Live-Kante | echte Live-Kante (neuestes empfangenes Bild) |
| Extraktor | `ReplayExtractor` (gespeicherte docTR-Ergebnisse) | docTR auf dem gesicherten Ausschnitt |
| Worker | simuliert, feste Bearbeitungszeit | ein Thread, gemessene Bearbeitungszeit |
| Sichern, Einteilen, Zuordnen, Aggregieren | `BibFlow`, `Scheduler`, `TorsoAttributor`, `Aggregation` | dieselben Klassen |

*Nachweis:* Nach der Verlagerung erzeugt `sched_run.py` für „unbegrenzt“,
„4×“ und „plausibel storniert alles“ Byte für Byte dieselben Aufträge,
Versuche, Telemetrie und Zusammenfassungen wie vorher; für „4×“ auch dieselben
wie der in PR #15 abgelegte Lauf `review/e2e_runs/sched_4x`.

Erhalten bleibt der Befund aus PR #15: **Eine plausible Nummer stoppt nicht
die Basisarbeit eines Tracks.** Plausibilität storniert nur wartende
Nachfass-Aufträge; spätere unabhängige Basis-Evidenz kann eine frühe
wiederholte Fehllesung noch überstimmen (Test
`test_plausible_cancels_follow_up_but_not_base_work`).

## Komponenten

| Modul | Verantwortung | Eingabe → Ausgabe | Zustand | Fehlerverhalten |
|---|---|---|---|---|
| `stream.py` | Verbindung, Dekodieren, neuestes Bild | RTSP → `Frame` mit PTS-Medienzeit | ein Bild, Zähler | Abbruch/Stille (10 s Socket-Timeout) beendet den Lauf |
| `pipeline.py` | Detektion, Tracking, Lifecycle, Rollen am Trackende | Bilder → Beobachtungen, Zusammenfassungen | aktive Tracks; live ohne Zeitleiste (`retain_history=False`) | Ausnahme beendet den Lauf, Dienst verbindet neu |
| `bib_flow.py` | Momente sichern, Aufträge, Nachfassen, Stornieren, Zuordnung, Lesungen | Beobachtungen + Bild → Aufträge; Versuch → Lesungen | Vorrat, Warteschlange, Lesungen je Track | nicht auswertbarer Auftrag → `skipped` mit Grund |
| `doctr_reader.py` | Text lesen (experimenteller Leser) | Ausschnitt → `BibAttempt` | Modell | Ausnahme → Auftrag `skipped: extractor_error: …` |
| `live_state.py` | Wissen und Reihenfolge des Wissens | Beobachtungen, Versuche → Ereignisse, Track-Zustand | Tracks (aktiv + 15 min nach Ende), 100 000 Ereignisse, 3600 Telemetriezeilen | begrenzt, ältestes fällt heraus (`gap` im Cursor) |
| `live_api.py` | REST v1, nur lesend | HTTP GET → JSON | keiner | 400/404 mit `error` |
| `monitor.py` | Bild mit vorhandenem Zustand, RTSP-Publish | Bild + Labels → Stream | ein Bild | Ziel weg → Neustart mit Pause, Analyse unberührt |
| `live.py` | Threads, Läufe, Telemetrie, Laufdaten, `check` | Konfiguration → Dienst | je Lauf `runs/<run_id>/` | Quelle weg → Neuverbindung mit Pause 1…30 s |

Warum diese Grenzen: Der Leser darf die Analyse nie aufhalten (sonst wächst
eine Warteschlange und die Analyse hinkt der Gegenwart hinterher); die
Analyse darf nie auf die Extraktion warten (Momente werden gesichert, nicht
ausgewertet); Monitoring und API lesen nur. Jede Grenze ist eine
Ein-Platz-Übergabe oder eine Sperre, keine Queue-Infrastruktur.

## Zeitmodell im Livebetrieb

Das Zeitmodell aus [BIB_EVIDENCE.md](BIB_EVIDENCE.md#vier-zeitpunkte-fünf-ausgänge)
gilt unverändert; live entstehen die Zeitpunkte real statt simuliert.

| Feld | Bedeutung | Herkunft live |
|---|---|---|
| `media_time` | wann etwas im Bild war | PTS des Bildes (ffmpeg `showinfo`), Sekunden der Laufzeitachse |
| `captured_at` | wann der Moment gesichert wurde (Sicherungszeit) | Live-Kante, als die Analyse das Bild verarbeitet hat; gemessen im Median 1,1 s nach `media_time` |
| `started_at`, `processed_at` | Beginn und Ende der Auswertung eines Auftrags | Live-Kante beim Start und beim Ende des docTR-Aufrufs |
| `known_at` | ab wann Race Vision es wusste | Live-Kante beim Eintragen des Ergebnisses (= `processed_at`) bzw. beim Verarbeiten des Bildes (Tracking, Linienquerung) |
| `recorded_at` | Wanduhr (UTC) beim Schreiben des Ereignisses | Systemuhr des Dienstes |

*Live-Kante* ist die Medienzeit des neuesten empfangenen Bildes. Alle
Medienzeiten und Wissenszeiten sind Sekunden **eines Laufs** (einer
Verbindung); nach einer Neuverbindung beginnt eine neue Achse mit neuer
`run_id`. Für die Zuordnung zur Wanduhr trägt jeder Lauf einen
`clock_anchor` (erste Medienzeit und UTC-Empfangszeit); er enthält Netz- und
Dekodierlatenz und ist keine gemessene Aufnahmezeit. Eine genaue Uhr-Abbildung
auf LPE oder die Wettkampfuhr ist nicht Teil von v1.

Der Name `captured_at` bleibt aus PR #15 bestehen; im Auftrag hieß dieselbe
Größe `secured_at`. Ein zweiter Name für dieselbe Zeit wurde bewusst nicht
eingeführt.

Late Binding bleibt sichtbar: Ein Ereignis `bib_plausible` trägt die
Medienzeit der Evidenz und den Wissenszeitpunkt; ein Track kann lange nach
seinem Ende eine Nummer bekommen. Die Time-Machine-Abfrage
(`/api/v1/lookup`) beantwortet, was zu einer Medienzeit bei einem
Wissensstand bekannt war.

## Überlast, Fehler und Wiederanlauf

| Situation | Verhalten | Sichtbar in |
|---|---|---|
| Quelle nicht erreichbar | Prüfen alle 1, 2, 4 … 30 s; Dienst läuft weiter | `status.source.state = unreachable`, `error`; Log |
| Stream bricht ab / bleibt stehen | Lauf endet (`run_ended`, Grund), Tracks werden abgeschlossen, wartende Aufträge `skipped: run_ended`; neue Verbindung = neuer Lauf | Ereignisse, `runs`, `jobs.jsonl` |
| Analyse langsamer als die Quelle | nur das neueste Bild wird analysiert, ältere werden ersetzt | `source.frames_replaced`, `analysis.fps`, `analysis.lag_s` |
| Extraktion langsamer als die Sicherung | Aufträge warten; Basis vor Nachfassen; nach 300 s `skipped: stale`; über 2 000 wartenden Aufträgen `dropped` (Nachfassen zuerst) | `jobs.pending`, `backlog_s`, `deadline_margin_s`, `outcomes`, `load` |
| Reserve-Vorrat voll | je Track höchstens 40 Reserve-Momente, ältester fällt heraus; nach 120 s Medienzeit freigegeben | `moments.reserve_evicted`, `reserve_released` |
| Leser wirft einen Fehler | Auftrag `skipped: extractor_error: <Typ>`, weiter mit dem nächsten | `jobs.jsonl`, Log |
| Monitoring-Ziel weg | ffmpeg-Neustart mit Pause, Bilder verworfen | `monitoring.state/error/restarts/dropped` |
| Dienst beendet (SIGTERM) | Lauf endet mit `stopped`, Dateien geschlossen | Log, `run_ended` |
| Dienstneustart | Speicherzustand ist weg; neue Ereignis-Epoche → Consumer bekommt `reset` | `events.epoch`, Laufdaten bleiben auf Platte |

**Ausgänge eines Auftrags** (unverändert aus PR #15, jeder mit Grund):

| Ausgang | Bedeutung |
|---|---|
| `executed` | ausgewertet, der Leser hat Evidenz geliefert |
| `no_hit` | ausgewertet, der Leser hat nichts geliefert – ein technisches Ergebnis, keine Aussage über den Athleten |
| `skipped` | nicht ausgewertet: `stale` (zu alt), `run_ended` (Lauf beendet), `extractor_error: …` |
| `cancelled` | nicht ausgewertet: Nachfass-Arbeit entwertet, Track war schon plausibel (`plausible`) |
| `dropped` | nicht ausgewertet: mehr als 2 000 wartende Aufträge (`max_pending`) |

Kein Auftrag verschwindet ohne Ausgang; `jobs.jsonl` enthält jeden.

## Telemetrie

Eine Zeile je Sekunde Wanduhr (`/api/v1/telemetry`, `telemetry.jsonl`, alle
30 s eine Kurzfassung im Journal). Werte mit Fenster beziehen sich auf die
letzten rund 10 s.

| Feld | Einheit | Berechnung | Aussage |
|---|---|---|---|
| `live_edge` | s Medienzeit | Zeit des neuesten empfangenen Bildes | läuft die Quelle? |
| `source.fps_received` | Bilder/s | empfangene Bilder im Fenster | Quellbildrate |
| `source.frames_replaced` | Anzahl | vor der Analyse überschriebene Bilder | wie viel die Analyse auslässt |
| `analysis.fps` | Bilder/s | analysierte Bilder im Fenster | tatsächliche Detektionsrate |
| `analysis.lag_s` | s | Live-Kante minus Medienzeit des zuletzt analysierten Bildes | Verzögerung der Analyse |
| `tracks.active/confirmed/plausible/unresolved` | Anzahl | aktive Tracks des Laufs nach Status | Last und Stand |
| `moments.*` | Anzahl, kumuliert | gesicherte Basis-/Reserve-Momente, Vorrat, verdrängt, freigegeben, genommen | Sicherung |
| `jobs.pending` | Anzahl je Klasse | wartende Aufträge | Warteschlange |
| `jobs.backlog_s`, `oldest_pending_s` | s | Live-Kante minus Medienzeit des ältesten wartenden Auftrags | Rückstand |
| `jobs.deadline_margin_s` | s je Consumer-Verzögerung D | D minus Rückstand der Basis | negativ: ein Consumer mit Verzögerung D bekommt Basis-Ergebnisse zu spät |
| `jobs.outcomes` | Anzahl, kumuliert | Ausgänge wie oben | nichts verschwindet |
| `jobs.done_per_s`, `submitted_per_s` | 1/s | ausgewertete bzw. neue Aufträge im Fenster | Durchsatz |
| `jobs.service_s` | s | mittlere docTR-Dauer der letzten 30 Aufträge | Kosten je Auftrag |
| `jobs.load` | – | `submitted_per_s × service_s` | über 1: der Rückstand wächst |
| `monitoring.*` | Anzahl | angeboten, verworfen, gezeichnet, geschrieben, Neustarts | Monitoring |

Eine Ampel (grün/gelb/rot) ist **nicht** implementiert. Die Rohdaten dafür
sind vorhanden: Wann `deadline_margin_s` für ein D negativ war, wie tief
`backlog_s` wurde und wie schnell er nach einem Pulk wieder fiel, lässt sich
aus `telemetry.jsonl` ablesen. `speed < 1` im Sinne von ffmpeg gibt es hier
nicht: Die Analyse nimmt immer das neueste Bild und läuft der Quelle nie
hinterher; Rückstand entsteht nur in der Extraktion und steht dort.

## Monitoring-Stream

Zeichnet auf jedes analysierte Bild: Personenbox (Farbe nach BIB-Status:
grün plausibel, gelb unentschieden, grau ohne Lesung), `T908 128 ✓` /
`T860 057 ?` / `P12` (P = vorläufiger Track), BIB-Regionen der letzten Sekunde
(magenta) und zwei Kopfzeilen mit Telemetrie (Tracks, unentschieden, Analyse-
rate, wartend, Rückstand, Fristreserve je D). Ausgabe mit fester Bildrate
(`monitoring.fps`), zwischen zwei Analysebildern wird das letzte wiederholt –
das Bild ruckelt mit der Analyserate. Es läuft keine zweite Detektion und kein
zweites OCR; bei Überlast werden Monitoring-Bilder verworfen, nie die Analyse
gebremst. Publiziert wird per ffmpeg (`libx264`, `ultrafast`) an
`monitoring.publish_url`; MediaMTX verteilt den Stream weiter.

## Laufdaten

Je Verbindung `<storage.dir>/runs/<run_id>/`:

| Datei | Inhalt |
|---|---|
| `run.json` | Quelle, Bildgröße, Version, Extraktor, Szene |
| `events.jsonl` | alle Ereignisse dieses Laufs wie in der API |
| `jobs.jsonl` | jeder Auftrag mit Ausgang, Grund, Zeiten, Bearbeitungsdauer |
| `attempts.jsonl` | jeder ausgeführte Versuch (`BibAttempt`, mit `known_at`) |
| `telemetry.jsonl` | eine Zeile je Sekunde |
| `tracks.jsonl` | Track-Zusammenfassung beim Trackende, BIB-Stand **zu diesem Zeitpunkt** |
| `tracks_final.jsonl` | Endstand je Track (beim Vergessen nach 15 min oder am Laufende), mit BIB-Zeitleiste |

Eine automatische Löschung gibt es in v1 nicht; der Umfang ist klein (erster
Lauf: rund 2 MB für 9 Minuten).

## Erster Livebetrieb (2026-09-24)

**Aufbau:** Entwicklungs-VM (16 vCPU, 7 GB RAM, keine GPU), MediaMTX 1.21.0
lokal. Ein aufgezeichneter Crosslauf (`crosslauf/finish-live/…941466.mp4`,
1280×720 H.264) wird ab 460 s mit `ffmpeg -re -c copy` als RTSP auf den
Testpfad `racevision-test/finish01` publiziert – ein **eingespielter** Stream,
keine Kamera. Dienst aus dem Checkout mit Szene `crosslauf-finish-live`
(Nahzone `zielkanal`), docTR, Monitoring an `racevision-test/monitor01`.
Die Werte sind echte Live-Inferenz auf dieser Hardware.

| Größe | Wert |
|---|---|
| Laufdauer (Medienzeit) | 523 s, davon ein dichter Zieleinlauf-Abschnitt |
| empfangene / ersetzte / analysierte Bilder | 11 758 / 11 250 / 506 |
| Analyserate | Median 1,0 Bilder/s (höchstens 1,4) |
| Analyseverzögerung `lag_s` | Median 1,5 s, höchstens 4,4 s |
| `captured_at − media_time` | Median 1,1 s, höchstens 1,6 s |
| docTR je Auftrag (neben der Detektion) | Median 2,56 s, 90 % ≤ 2,86 s |
| Aufträge | 283 Basis: 50 Evidenz, 148 ohne Treffer, 85 `skipped: run_ended`; 0 Nachfassen |
| Rückstand der Basis | höchstens 162 s, Median 47 s; bis zu 91 wartende Aufträge |
| Sekunden mit negativer Fristreserve | D = 15 s: 415, D = 60 s: 218, D = 120 s: 113 von 527 |
| Ereignisse | 204 Tracks, 21 Linienquerungen, 38 Lesungen, 10 × `bib_plausible` |
| `bib_plausible`: `known_at − media_time` | 13 … 154 s; alle erst **nach** dem Trackende bekannt |
| Ressourcen | Dienst 1,4 GB RSS, rund 8 Kerne; Dekoder 0,2 Kerne, Monitoring-Encoder 0,1 Kerne |
| Neuverbindung | Publisher beendet → `run_ended: end of stream`, Wiederholung mit 1…30 s Pause, Publisher neu → neuer Lauf |
| Beenden (SIGTERM) | Lauf `stopped`, Dienst beendet |

**Vergleich mit dem Offline-Lauf desselben Abschnitts** (10 Hz Analyse,
unbegrenzte OCR-Zeit, [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md); das ist
kein menschliches Ground Truth):

| | offline | live auf dieser VM |
|---|---:|---:|
| Tracks | 307 | 204 |
| Querungen der Ziellinie Richtung Kamera | 40 | 21 |
| davon mit plausibler Nummer | 27 | 8 |

Alle 10 live plausiblen Nummern kommen auch im Offline-Ergebnis vor; 542
erscheint zweimal, weil der Track desselben Läufers bei 1 Bild/s zerbrach.

## Erkenntnisse aus dem realen Livepfad

1. **Auf dieser CPU begrenzt die Detektion, nicht nur das Lesen.** Detektion
   und docTR teilen sich die Kerne; die Analyse erreicht rund 1 Bild/s statt
   10 Hz. Das halbiert die erkannten Zieleinläufe: Schnelle Läufer bewegen
   sich zwischen zwei Bildern zu weit, Tracks zerbrechen, und eine
   Linienquerung braucht zwei Beobachtungen desselben Tracks auf beiden
   Seiten.
2. **Das Nachfassen aus PR #15 greift bei 1 Bild/s praktisch nicht.** Bei
   so seltener Analyse wird fast jedes brauchbare Bild ein Basis-Moment;
   Reserve-Momente entstanden einmal, Nachfass-Aufträge nie. Der Nutzen des
   Nachfassens (7/7 Einzel-Lesungs-Fälle) setzt die Analyse-Dichte des
   Dichte-Versuchs voraus.
3. **Late Binding ist live der Normalfall, verstärkt durch Überlast.** Alle
   plausiblen Nummern wurden erst nach dem Trackende bekannt, bis zu 2,5
   Minuten nach der Medienzeit. Die API muss (und kann) das tragen; ein
   Consumer mit 120 s Verzögerung hätte in 113 von 527 Sekunden trotzdem zu
   spät gefragt.
4. **Die Track-Zusammenfassung beim Trackende reicht als Endstand nicht**:
   Die Nummer kommt meist später. Deshalb gibt es `tracks_final.jsonl`
   zusätzlich zu `tracks.jsonl`.
5. **Die Architektur hält:** keine Queue ist unbegrenzt gewachsen, jeder
   nicht ausgeführte Auftrag hat einen Ausgang, die Analyse blieb bei
   Extraktionsrückstand in der Gegenwart, Monitoring verwarf nichts.

## Bekannte Grenzen

- eine Quelle, ein Worker, ein Prozess; nur CPU getestet;
- nur ein eingespielter Stream getestet, keine echte Kamera, kein
  Skilanglauf-Pulk, kein Mehrstunden-Dauerlauf;
- ein Lauf endet bei jeder Unterbrechung, wartende Aufträge dieses Laufs
  werden nicht mehr ausgewertet; Track-Kennungen beginnen neu;
- Zustand nur im Speicher, nach einem Neustart nur über die Laufdaten
  nachvollziehbar;
- die Erkennung statischer Texte (`TorsoAttributor`) und die Regeln je Track
  in `CapturePolicy` wachsen mit der Laufdauer (klein, aber unbegrenzt);
- docTR ist ein allgemeiner Texterkenner, nicht auf Startnummern trainiert
  ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)).

## Bewusst nicht gebaut

Mehrere Quellen oder Worker, verteilter Scheduler, Message-Broker (Redis,
RabbitMQ, Kafka), Kubernetes, GPU-Verteilung, Plugin-System, Health-Manager
und Ampel, Push-Transport, Schreiben in die `mediamtx.yml`, Speicher-
Aufräumen der Laufdaten, Optimierung für Skilanglauf.

## Nächste Schritte

Technisch notwendig vor einem produktiven Einsatz:

- auf der Zielhardware messen (GPU oder eine CPU mit deutlich mehr Leistung):
  Analyserate ≥ 5 Hz ist die Voraussetzung für Tracking-Qualität und
  Nachfassen;
- eine echte Kamera über MediaMTX über mehrere Stunden (Speicher, Dateien,
  Neuverbindungen);
- die Installation auf einem Zielsystem mit `sudo` ausführen (bisher nur
  Staging-Test).

Sinnvoller nächster Meilenstein: LPE als erster Consumer der API
(`/events?since=`, `lookup`), Uhrzuordnung zwischen `clock_anchor` und der
LPE-Zeitbasis.

Spätere Skalierung: mehrere Quellen, eigene Worker für Detektion und Lesen,
schnellerer oder startnummernspezifischer Leser.
