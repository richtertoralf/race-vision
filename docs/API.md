# Race-Vision-API v1

Primärer Ort für den maschinenlesbaren Vertrag des Livebetriebs
([LIVE.md](LIVE.md)). HTTP/REST, JSON, Standardbibliothek
(`racevision/live_api.py`). Der Consumer-Vertrag ist lesend; schreibend sind
nur die Bedienerendpunkte der Weboberfläche unter `/api/v1/capture/`
([Bediener-API](#erfassungsabschnitte-betriebsmodus-und-bediener-api)). Die API hat keine
Anmeldung. Die API ist der vorgesehene Integrationsweg für
LPE und andere Consumer: Sie funktioniert gleich, ob der Consumer auf
demselben Rechner, im selben Netz oder entfernt läuft; sie setzt keinen
gemeinsamen Speicher, keine gemeinsamen Dateien und keine gemeinsame
MediaMTX-Instanz voraus.

**Stand (2026-09-24):** implementiert und gegen einen laufenden Dienst
abgefragt (Beispiele unten stammen daraus, gekürzt). Noch kein Consumer
angebunden; LPE nutzt die API noch nicht.

## Field-Baseline-Status, Ergänzung 2026-10-07

`GET /api/v1/status` liefert zusätzlich `profile`: den gewählten
Streamprofilnamen oder `null` bei der bisherigen direkten Quellkonfiguration.
Vorhanden bleiben `version`, `commit`, `branch`, `dirty` (Git/BUILD-Provenienz),
`source.id`, die passwortmaskierte `source.url`, `source.run_id` und
`monitoring.publish_url` (maskiert, `null` bei deaktiviertem Monitoring).
Profil und effektive URLs sind fest für einen Dienststart; ein Reconnect
ändert die Run-ID. Consumer-Endpunkte und Ereignisse bleiben lesend; keine aktive
Übertragung an andere Systeme. Auswahl: [Installation](INSTALLATION.md#field-baseline-eine-quelle-beobachten).

Seit 0.1.3 gilt ausdrücklich die Freigabe für beobachtenden API-Konsum,
Datensammlung und spätere Auswertung. LPE darf Kandidaten oder `plausible`
nicht ungeprüft als sichere Teilnehmeridentität verwenden, Ergebnisse
entscheiden oder Zeitnehmerdaten automatisch korrigieren. v3 kann eine
vorläufig falsche plausible Nummer später korrigieren; belegter akzeptierter
Fall 107 → 507 und Grenzen: [Field Baseline](FIELD_BASELINE_0_1_3.md).
Keine Änderung des Pull-Vertrags und keine Push-/Schreibintegration.

## Grundsätze

- **Pull.** Consumer fragen ab. `GET /api/v1/events?since=<cursor>` liefert
  alle Änderungen seit dem letzten Abruf; die übrigen Endpunkte liefern den
  aktuellen Zustand. Push (SSE/WebSocket) ist nicht Teil von v1.
- **Zwei Zeitachsen.** `media_time`: wann etwas im Bild war. `known_at`: ab
  wann Race Vision es wusste. Beide in Sekunden **eines Laufs**. Eine Nummer
  kann Sekunden oder Minuten nach dem Trackende bekannt werden und gilt
  trotzdem für die frühere Medienzeit desselben Tracks (Late Binding).
  `recorded_at` ist die UTC-Wanduhr des Dienstes beim Schreiben eines
  Ereignisses. Zeitmodell: [LIVE.md](LIVE.md#zeitmodell-im-livebetrieb).
- **Identitäten.** `source_id` (konfigurierte oder stabile GUI-Quell-ID), `run_id` (ein
  Erfassungsabschnitt mit unveränderlichem Modus und Regelsnapshot), `track_id` (eindeutig
  nur innerhalb eines Laufs). Ein Track ist immer `(run_id, track_id)`.
- **Keine fachliche Entscheidung.** `plausible` ist eine benannte Regel über
  die Evidenz ([BIB_EVIDENCE.md](BIB_EVIDENCE.md)), keine bestätigte
  Startnummer. „Keine Lesung“ ist ein technisches Ergebnis, keine Aussage
  über den Athleten. Startlisten, Ergebnisse und Produktionsentscheidungen
  bleiben beim Consumer.
- **Zahlen bleiben Zahlen.** Scores, Stütze und Bildanzahl werden
  mitgeliefert, nicht in Klassen übersetzt.

## Endpunkte

| Endpunkt | Zweck |
|---|---|
| `GET /api/v1/status` | Dienst, Version, Quelle, Pipeline, Monitoring, Ereignis-Epoche, letzte Telemetriezeile |
| `GET /api/v1/sources` | die Quelle (v1: genau eine) mit Verbindungsstatus |
| `GET /api/v1/runs` | laufende und noch gehaltene Läufe mit Uhranker |
| `GET /api/v1/tracks?state=all\|active\|ended&run_id=` | aktive und kürzlich beendete Tracks (15 min nach Ende) |
| `GET /api/v1/bibs?bib=plausible\|read&state=all\|active\|ended&run_id=` | nur Tracks mit zugeordneter Leader-Nummer; Standard `plausible`, `read` schließt vorläufige `unresolved`-Lesungen ein |
| `GET /api/v1/tracks/{track_id}?run_id=` | ein Track mit BIB-Stand, Zeitleiste, Lesungen, Versuchen, Linienquerungen |
| `GET /api/v1/events?since=<cursor>&limit=` | Ereignisse in Wissensreihenfolge |
| `GET /api/v1/lookup?media_time=&known_at=&run_id=` | Time Machine: wer war zur Medienzeit da, was war zum Wissenszeitpunkt bekannt |
| `GET /api/v1/telemetry?seconds=` | Telemetriezeilen der letzten Sekunden (höchstens 3600) |
| `GET /api/v1/monitor/frame.jpg` | letztes gerendertes Monitorbild des aktuell verbundenen Laufs als JPEG; 503, wenn Monitoring aus ist, kein Bild vorliegt oder die Quelle getrennt ist |

`/monitor` ist der reguläre GUI-Endpunkt für die Erfassung, `/testlauf` der
Testlauf-Vergleich. `/` und `/monitor/` antworten auf GET/HEAD mit HTTP 302 und
`Location: /monitor`, `/testlauf/` entsprechend mit `/testlauf`. `/capture`,
`/capture/` und alte Capture-Asset-Adressen sind entfernt (GET 404, HEAD 405);
keine Weiterleitung. Beide Routen liefern dieselbe `monitor.html`; `stage.js`
(Videobühne, Bereichseditor, Dateiauswahl, Vorlagen) lädt je Route
`monitor.js` oder `testlauf.js`. Berechnungen ohne DOM-Zugriff stehen in
`capture-logic.js`. Dazu kommen die mit der Review-Anwendung
geteilten Dateien `race-vision.css` und `common.js`.
Die internen `/api/v1/capture/*`-Endpunkte bleiben bestehen. Bedienung:
[Erfassungsbereiche](CAPTURE_REGIONS.md).
`monitor/frame.jpg` bleibt der kompatible Endpunkt des optionalen externen
Monitor-Renderers. Testmodus und Erfassungspause sperren dieses Bild. Die GUI
verwendet stattdessen die vorhandenen Decoder-/Analysebilder über `capture/view`.
Alle Antworten haben `Cache-Control: no-store`.

### Erfassungsabschnitte, Betriebsmodus und Bediener-API

`connection_id` bezeichnet die Quellverbindung, `run_id` den fachlichen Abschnitt.
Pause/Fortsetzung können mehrere Runs derselben Verbindung erzeugen. Ein neuer
Run beginnt auch nach Dateisprung, Quelle-/Moduswechsel oder Neuverbindung.
`(run_id, track_id)` bleibt der Identitätsschlüssel. Medienzeit bleibt die Zeit
der Quelle und wird bei bloßer Erfassungsfortsetzung nicht auf null gesetzt.
Manifeste und `/runs` enthalten `mode`, `config_version` und `connection_id`.

Normale Endpunkte `/runs`, `/tracks`, `/tracks/{id}`, `/bibs`, `/events` und
`/lookup` liefern ausschließlich Produktivbeobachtungen. Ereigniscursor schreiten
auch über ausgefilterte Testereignisse fort. Alte Testdaten werden durch einen
späteren Produktivstart nicht nachträglich freigegeben. Status/Telemetrie bleiben
technische Dienstinformationen; BIB-Zähler im Testmodus werden öffentlich genullt.

Die gemeinsame **Bedieneransicht** darf unter `/api/v1/capture/observe/<endpoint>`
auch Testdaten sehen. Das ist keine zusätzliche Consumer-Schnittstelle und keine
Authentisierungsgrenze: der gesamte API-Port bleibt nur für vertrauenswürdige
Netze vorgesehen. Ein `include_test`-Queryparameter an öffentlichen Endpunkten
kann die Trennung nicht aufheben.

| Bediener-Endpunkt unter `/api/v1/capture/` | Vertrag |
|---|---|
| `GET session` | Quelle, Verbindung, Erfassung, Modus, Regelversion, Medienpause, Fehler |
| `GET view` | JPEG als Base64 und dazu passende Boxen/Tracks/BIBs; bei Erfassungspause neuestes Decoderbild ohne alte Overlays |
| `POST source` | `{kind:"file",path,start}` oder `{kind:"rtsp",url}`; verbindet als pausierte Testerfassung und liefert `suggested_config` |
| `POST acquisition/pause` | Sperrt neue KI-Arbeit und verspätete OCR-Veröffentlichung, Decoder bleibt verbunden |
| `POST acquisition/reset` | Beendet die KI-Erfassung über die bestehende Abschnittsgrenze, setzt Regeln auf neutrale Defaults und Modus auf Test. Verbindung/Medienposition und gespeicherte Runs/Versionen bleiben erhalten. Kein automatischer Neustart der Erfassung. |
| `POST acquisition/resume` | `{config,mode:"test"\|"production"}`; validiert, persistiert Snapshot und beginnt neuen Abschnitt; Fehler lässt Pause bestehen |
| `POST media` | Datei: `{paused:true\|false}` oder `{seek:Sekunden}`; keine automatische Produktivfreigabe |
| `POST disconnect` | Beendet Quelle und Erfassung |
| `POST config/delete` | `{name}`; entfernt ausschließlich die benannte Vorlage und ihre Namenszuordnung. Aktive Regeln, quellbezogene Einstellungen, unveränderliche Konfigurationsversionen und Run-Ergebnisse bleiben erhalten. Antwort `{deleted:name}`; ungültiger oder unbekannter Name: HTTP400. Ohne geöffnete Quelle nutzbar; gleicher Origin-/JSON-Schutz wie andere Schreibzugriffe. |

Ein bereits laufender Modellaufruf kann nach Pause noch zurückkehren; sein
Ergebnis wird mit Verwerfungsgrund archiviert. Der nächste Abschnitt startet
erst nach seinem Abschluss. Vorschau und Analyse lesen nicht konkurrierend
aus dem Decoder: `peek()` beobachtet eine begrenzte aktuelle Bildreferenz,
`take()` gehört der Verarbeitung. Die GUI zeigt bei aktiver KI das Analysebild
mit seinen eigenen Boxen und dem Rückstand zur Quellzeit, keine alten Boxen auf
einem späteren Bild. Die vorhandenen Replay-Endpunkte bleiben erhalten.

Ohne `run_id` gilt der aktuelle Lauf. Fehler: HTTP 400 (ungültiger
Parameter) oder 404 (unbekannter Endpunkt, unbekannter oder nicht mehr
gehaltener Track), jeweils `{"error": "…"}`. Keine Authentisierung: den Port
nur in vertrauenswürdigen Netzen öffnen ([INSTALLATION.md](INSTALLATION.md#ports-und-netz)).

Die Nummernansicht `/bibs` liefert dieselbe Hülle wie `/tracks` mit
`current_run` und `tracks`, aber ohne Tracks ohne zugeordnete Nummer.
`plausible` bedeutet eine Modellentscheidung und keine bestätigte Richtigkeit.
Der vollständige Track- und Ereignisvertrag bleibt für Diagnose und Annotation
erhalten. Während eines bereits laufenden Livetests kann
`review/live_v2_bib_api.py` diese reine Leseansicht auf einem eigenen Port
bereitstellen, ohne die Inferenz neu zu starten. Beispiel des lokalen Tests:
`http://192.168.95.145:8783/api/v1/bibs`. Der Helfer fragt ausschließlich
die vorhandene Track-API ab und führt keine zusätzliche Erkennung aus.

## Ereignisse und Cursor

```bash
curl -s 'http://racevision:8780/api/v1/events?since=0f4c1cfc8afc:14&limit=500'
```

```json
{
  "epoch": "0f4c1cfc8afc",
  "events": [ … ],
  "next": "0f4c1cfc8afc:170",
  "reset": false,
  "gap": false,
  "oldest_sequence": 1,
  "latest_sequence": 170,
  "more": false
}
```

- `sequence` ist streng monoton innerhalb einer **Epoche** (eine laufende
  Dienstinstanz). Der Cursor ist `"<epoch>:<sequence>"`; Zeitstempel sind
  kein Cursor.
- Ohne `since` beginnt die Antwort beim ältesten gehaltenen Ereignis.
- `next` ist der Cursor für den nächsten Abruf; `more: true` heißt, dass
  wegen `limit` (Standard 1000, höchstens 10 000) noch Ereignisse folgen.
- `reset: true`: Der Cursor gehört zu einer anderen Epoche (Dienst neu
  gestartet) oder liegt in der Zukunft. Die Antwort beginnt beim ältesten
  Ereignis; der Consumer sollte seinen Zustand aus `/tracks` neu aufbauen.
- `gap: true`: Ereignisse zwischen Cursor und `oldest_sequence` sind aus dem
  Speicher gefallen (gehalten werden 100 000). Vollständig bleiben sie in
  `runs/<run_id>/events.jsonl` auf dem Race-Vision-Rechner.

Alle Ereignisse tragen `sequence`, `type`, `source_id`, `run_id`, `track_id`
(oder `null`), `media_time`, `known_at` und `recorded_at`.

| `type` | Wann | `media_time` / `known_at` | weitere Felder |
|---|---|---|---|
| `run_started` | Verbindung zur Quelle steht | `null` / `null` | `width`, `height`, `source_fps` |
| `run_ended` | Stream beendet, abgebrochen oder Dienst gestoppt | Live-Kante / Live-Kante | `reason` |
| `track_started` | erste Beobachtung eines Tracks | erste Medienzeit / Live-Kante beim Verarbeiten | `lifecycle` (`provisional`/`confirmed`), `bbox` |
| `line_crossed` | Fußpunkt quert eine Szenenlinie | interpolierte Querung / Live-Kante | `line`, `direction` (+1 = zur Kamera, bei der Crosslauf-Szene) |
| `bib_reading` | eine Zahlenlesung wurde einem Track zugeordnet | Bild der Lesung / Ende der Auswertung | `number`, `score`, `query_track_id`, `reason`, `producer`, `region` |
| `bib_candidates_changed` | Leader, Status oder Kandidaten eines Tracks ändern sich (auch `no_attempt` → `no_reading`) | letzte Lesung des Leaders / Ende der Auswertung | `leader`, `status`, `leader_evidence_span`, `candidates` (`[Nummer, Bilder, Stütze]`), `track_first_seen`, `track_last_seen` |
| `bib_plausible` | der Status wird `plausible` oder der plausible Leader wechselt | wie oben | `bib`, `leader_evidence_span`, `track_first_seen`, `track_last_seen`, `track_active` |
| `track_ended` | der Tracker gibt den Track auf | letzte Medienzeit / Live-Kante | `first_seen`, `lifecycle`, `role`, `bib` (Stand zu diesem Zeitpunkt) |

Ein Track kann nach `track_ended` noch `bib_*`-Ereignisse bekommen. Fällt
ein plausibler Track durch neue Evidenz zurück, zeigt das ein
`bib_candidates_changed` mit dem neuen Status.

Beispiel aus dem Test (Track 42 querte die Ziellinie bei 33,1 s, wurde
zuletzt bei 36,9 s gesehen; die Nummer war erst bei 56,4 s plausibel):

```json
{"sequence": 71, "type": "bib_plausible", "source_id": "finish01",
 "run_id": "20260924T194532-5a8ff6", "track_id": 42,
 "media_time": 35.459, "known_at": 56.439, "bib": "553",
 "leader_evidence_span": [34.259, 35.459],
 "track_first_seen": 25.012, "track_last_seen": 36.948, "track_active": false,
 "recorded_at": "2026-09-24T17:46:29.181Z"}
```

```json
{"sequence": 15, "type": "bib_reading", "source_id": "finish01",
 "run_id": "20260924T194532-5a8ff6", "track_id": 2,
 "media_time": 3.024, "known_at": 14.781, "number": "554", "score": 1.0,
 "query_track_id": 2, "reason": "query_person", "producer": "doctr_spotter",
 "region": [799.3, 375.6, 826.9, 391.6], "recorded_at": "2026-09-24T17:45:47.644Z"}
```

```json
{"sequence": 19, "type": "line_crossed", "source_id": "finish01",
 "run_id": "20260924T194532-5a8ff6", "track_id": 9,
 "media_time": 17.473, "known_at": 18.646, "line": "ziellinie", "direction": 1,
 "recorded_at": "2026-09-24T17:45:51.386Z"}
```

## Abholen durch einen Consumer (etwa LPE)

Ein Polling-Consumer bekommt jede Änderung genau einmal und in
Wissensreihenfolge, wenn er so vorgeht:

1. **Einstieg.** `GET /api/v1/status` → Cursor `C = "<events.epoch>:<events.latest_sequence>"`
   merken, **dann** `GET /api/v1/tracks` (und bei Bedarf `/runs`) als
   Ausgangszustand laden. Der Zustand kann schon Änderungen nach `C`
   enthalten; die folgenden Ereignisse werden deshalb idempotent angewendet
   (Schritt 3).
2. **Schleife.** `GET /api/v1/events?since=C&limit=1000`, Ereignisse in
   `sequence`-Reihenfolge verarbeiten, `C = next`. Ist `more` wahr, sofort
   wieder abfragen, sonst nach dem Poll-Takt (etwa 1–2 s, wie
   `LPE_POLL_INTERVAL`).
3. **Idempotent anwenden.** Zustand je `(run_id, track_id)` führen;
   `bib_candidates_changed`/`bib_plausible` ersetzen den BIB-Stand des Tracks,
   wenn ihr `known_at` nicht älter ist als der gespeicherte. `bib_reading`
   kann über `(run_id, track_id, media_time, number, query_track_id)`
   dedupliziert werden. Innerhalb einer Epoche wiederholt sich keine
   `sequence`.
4. **`reset` oder `gap`.** Die Race-Vision-Instanz wurde neu gestartet bzw.
   Ereignisse sind aus dem Speicher gefallen: abgeleiteten Zustand verwerfen
   und mit Schritt 1 neu beginnen. Vollständig bleiben die Ereignisse in
   `runs/<run_id>/events.jsonl` auf dem Race-Vision-Rechner.
5. **Neuer Lauf.** `run_started` mit neuer `run_id` heißt: neue Zeitachse,
   Track-IDs beginnen neu. Tracks des alten Laufs bekommen keine weiteren
   Ereignisse (wartende Arbeit des alten Laufs wird `skipped: run_ended`).

**Late Binding im Consumer.** Ein Track ist von `track_started`
(`media_time` = erste Beobachtung) bis `track_ended` (`media_time` = letzte
Beobachtung) anwesend. Eine Nummer gilt für diese ganze Anwesenheit, auch
wenn sie erst später bekannt wird: `bib_plausible` mit `known_at` nach dem
`track_ended` ist der Normalfall (im ersten Livetest alle 10 Fälle,
[LIVE_TEST_V1.md](LIVE_TEST_V1.md)). Ein Consumer mit Verzögerung D zeigt zur
Medienzeit m, was bis `known_at ≤ m + D` bekannt war – entweder aus den
gesammelten Ereignissen oder mit `GET /api/v1/lookup?media_time=m&known_at=m+D`
(nur für den aktuellen und noch gehaltenen Lauf). Die Zuordnung der
Medienzeit zur Uhr des Consumers ist in v1 nur über den Empfangsanker
`clock_anchor` der Läufe möglich (enthält Netz- und Dekodierlatenz).

**Menge.** Im ersten Livetest 566 Ereignisse in 523 s (etwa 1,1 je Sekunde)
bei einem dichten Zieleinlauf-Abschnitt.

## Aktueller Zustand

Die Telemetrie enthält zusätzlich `jobs.pending_tracks`: Anzahl unterschiedlicher
Tracks mit wartenden Leseaufträgen, über alle Auftragsarten hinweg dedupliziert.
`jobs.oldest_pending_s` bezeichnet das Alter des ältesten wartenden Bildes in
Mediensekunden, nicht die geschätzte Abarbeitungsdauer; bei leerer Queue ist
es `null`. Bereits laufende Aufträge sind in diesen Warteschlangenwerten nicht
enthalten.

`GET /api/v1/tracks/42` (gekürzt):

```json
{
  "run_id": "20260924T194532-5a8ff6", "track_id": 42, "active": false,
  "first_seen": 25.012, "last_seen": 36.948,
  "started_known_at": 25.945, "ended_known_at": 40.255,
  "lifecycle": "confirmed", "role": "unknown", "bbox": [767.5, 195.3, 973.0, 716.3],
  "bib": {"leader": "553", "status": "plausible", "known_at": 58.771,
          "attempts": 5, "readings": 3,
          "candidates": [{"number": "553", "frames": 3, "support": 2.938,
                          "first_media_time": 34.259, "last_media_time": 36.948,
                          "partial_of": []}]},
  "readings": [{"number": "553", "score": 0.938, "media_time": 34.259, "known_at": 50.403,
                "reason": "query_person", "producer": "doctr_spotter", "…": "…"}],
  "bib_timeline": [
    {"known_at": 43.221, "leader": null, "status": "no_reading", "readings": 0, "candidates": []},
    {"known_at": 50.403, "leader": "553", "status": "unresolved", "readings": 1, "candidates": [["553", 1, 0.938]]},
    {"known_at": 56.439, "leader": "553", "status": "plausible", "readings": 2, "candidates": [["553", 2, 1.938]]},
    {"known_at": 58.771, "leader": "553", "status": "plausible", "readings": 3, "candidates": [["553", 3, 2.938]]}],
  "line_crossings": [{"kind": "cross", "name": "ziellinie", "media_time": 33.128, "direction": 1,
                      "known_at": 34.259}],
  "attempt_history": [[43.221, false], [45.354, false], [50.403, true], [56.439, true], [58.771, true]]
}
```

`GET /api/v1/tracks?state=active` liefert je Track dieselben Grundfelder
(`run_id`, `track_id`, `active`, `first_seen`, `last_seen`,
`started_known_at`, `ended_known_at`, `lifecycle`, `role`, `bbox`, `bib` mit
`leader`/`status`/`known_at`/höchstens drei `candidates`, `attempts`,
`readings`, `line_crossings`), ohne Lesungen und Zeitleiste. Gehalten werden
aktive Tracks und beendete bis 15 Minuten nach ihrem Ende.

`GET /api/v1/runs` (echtes Beispiel):

```json
{"current_run": "20260924T194532-5a8ff6",
 "runs": [{"run_id": "20260924T194532-5a8ff6", "source_id": "finish01",
           "started_at": "2026-09-24T17:45:32.082Z", "ended_at": null, "end_reason": null,
           "width": 1280, "height": 720, "source_fps": 30.0, "live_edge": 134.105,
           "clock_anchor": {"media_time": 1.957, "received_at": "2026-09-24T17:45:34.671Z",
                            "origin": "receipt"}}]}
```

`bib_timeline` enthält jeden Wissensstand: Der Stand zu einem Wissenszeitpunkt
k ist der letzte Eintrag mit `known_at ≤ k`. `GET /api/v1/tracks` liefert
dieselben Grundfelder ohne Lesungen und Zeitleiste für alle gehaltenen Tracks.

## Time Machine

```bash
curl -s 'http://racevision:8780/api/v1/lookup?media_time=30.0&known_at=40.0'
```

liefert alle Tracks, die zur Medienzeit 30,0 s im Bild waren, mit dem Stand,
der bei Wissenszeit 40,0 s bekannt war (ohne `known_at`: jetzt). Jeder
Eintrag trägt `leader`, `status`, `leader_evidence_span` und `projected`:
`true`, wenn die abgefragte Medienzeit außerhalb der eigenen Lesungen des
Leaders liegt – die Nummer gilt dann nur über die Track-Identität.

## Status und Telemetrie

`GET /api/v1/status` (gekürzt):

```json
{
  "api_version": "1", "service": "race-vision", "version": "0.1.0",
  "commit": "3273425", "branch": "feat/live-pipeline-v1", "dirty": true,
  "started_at": "2026-09-24T17:28:15.586Z", "now": "2026-09-24T17:28:58.880Z",
  "pipeline": {"running": true, "analysis_frames": 32, "extractor": "doctr", "worker": "busy"},
  "source": {"id": "finish01", "url": "rtsp://127.0.0.1:8554/racevision-test/finish01",
             "connected": true, "state": "connected", "error": null, "reconnects": 0,
             "run_id": "20260924T192822-e9b70c", "live_edge": 35.131, "frames_received": 508},
  "monitoring": {"enabled": true, "publish_url": "rtsp://127.0.0.1:8554/finish-racevision",
                 "publish_url_derived": true, "state": "publishing", "dropped": 0, "restarts": 0, "…": "…"},
  "events": {"epoch": "c6651548c92c", "latest_sequence": 17},
  "telemetry": {"live_edge": 34.664,
                "analysis": {"fps": 1.0, "lag_s": 1.8, "…": "…"},
                "tracks": {"active": 2, "confirmed": 1, "plausible": 0, "unresolved": 0},
                "jobs": {"pending": {"base": 2, "follow_up": 0}, "oldest_pending_s": 49.5,
                         "deadline_margin_s": {"15": -34.5, "60": 10.5},
                         "outcomes": {"no_hit": 37, "executed": 10}, "load": 0.5, "…": "…"}}
}
```

`monitoring.publish_url` ist die tatsächlich verwendete Ziel-URL (Passwort
als `***`; `null`, wenn Monitoring aus ist), `publish_url_derived` sagt, ob
sie nach `publish_url: auto` aus `source.url` abgeleitet ist
([INSTALLATION.md](INSTALLATION.md#race-visionyml)).

Zusätzliche Statusfelder für den lokalen Browsermonitor:

| Feld | Bedeutung |
|---|---|
| `profile` | bereits wirksam ausgewähltes Profil, sonst `null` |
| `configuration.path`, `api`, `analysis`, `bib`, `scene`, `storage` | im Prozess wirksamer Dateipfad und Einstellungen nach Profil-/CLI-Auflösung; keine Kopie unmaskierter Quell- oder Profil-URLs |
| `pipeline.reader` | Klassenname des tatsächlich geladenen BIB-Lesers, sonst `null` |
| `bib_counts.readings`, `plausible_tracks`, `scope` | Zahlenlesungen und plausible Track-Nummern der gehaltenen Tracks des aktuellen Laufs, mit explizitem Geltungsbereich |
| `source.url` | tatsächliche Quelladresse nach Profilauflösung, Passwort und Authentifizierungswerte in Queryparametern maskiert |
| `source.server`, `source.port`, `source.stream`, `source.rtsp_transport` | effektiver Host, Port (Standard 554), Pfad und RTSP-Transport |
| `source.last_connected_at` | UTC des letzten erfolgreichen Probe-/Laufstarts, vor der ersten Verbindung `null`; bleibt nach Abbruch erhalten |
| `resources.sampled_at` | UTC-Unixsekunden der letzten Linux-Auslastungsmessung, auch ohne Stream |
| `resources.host.cpu_percent` | Gesamt-CPU 0–100 %, Delta seit dem vorigen Sekundentakt; erste Messung `null` |
| `resources.host.memory_used_bytes`, `memory_total_bytes`, `memory_percent` | RAM: Gesamt minus `MemAvailable`, in Bytes und Prozent |
| `resources.host.cpu_temperature_c` | optionaler erkennbarer CPU-Thermalsensor in °C, sonst `null` |
| `resources.process.pid`, `cpu_percent`, `memory_rss_bytes`, `memory_percent` | Race-Vision-Prozess mit allen Threads: 100 % CPU je logischem Kern; RAM als RSS und Anteil am Rechner-RAM; ohne Kindprozesse |

Fehlende Linux-Werte bleiben `null`. Derselbe `resources`-Snapshot steht in
Telemetriezeilen laufender Läufe; es gibt keinen weiteren Polling-/Messdienst.
Die API wird bereits vor Modellladen und Quellenprobe gestartet.

`GET /api/v1/telemetry?seconds=1` (echte Zeile aus dem dritten Livelauf;
`follow_up`-Rückstand 130,9 s: ein Nachfass-Auftrag wartet hinter der Basis):

```json
{"rows": [{"time": "2026-09-24T17:47:47.134Z", "run_id": "20260924T194532-5a8ff6", "live_edge": 134.405,
  "source": {"connected": true, "frames_received": 2965, "fps_received": 17.98, "frames_replaced": 2833},
  "analysis": {"frames": 130, "fps": 1.0, "lag_s": 1.566, "rate_skipped": 0},
  "tracks": {"active": 0, "confirmed": 0, "plausible": 0, "unresolved": 0, "retained": 61},
  "moments": {"base": 78, "reserve": 3, "reserve_held": 1, "reserve_taken": 1,
              "reserve_evicted": 0, "reserve_released": 1},
  "jobs": {"pending": {"base": 27, "follow_up": 1}, "backlog_s": {"base": 54.311, "follow_up": 130.915},
           "oldest_pending_s": 130.915, "deadline_margin_s": {"15": -39.311, "60": 5.689, "120": 65.689},
           "outcomes": {"no_hit": 36, "executed": 14}, "done_per_s": 0.4, "submitted_per_s": 0.1,
           "service_s": 2.641, "age_at_start_s": 4.2, "load": 0.264},
  "monitoring": {"state": "publishing", "offered": 130, "dropped": 0, "rendered": 130,
                 "written": 1324, "restarts": 0}}]}
```

`source.state`: `starting`, `connected`, `disconnected` (Lauf beendet,
Neuverbindung folgt) oder `unreachable` (Quelle antwortet nicht, `error`
nennt den Grund). Passwörter in URLs werden als `***` ausgegeben. Die
Telemetriefelder sind in [LIVE.md](LIVE.md#telemetrie) beschrieben.

## Stabilität

Für v1 gelten als stabil: Pfade und Parameter oben, die Felder
`sequence`, `type`, `source_id`, `run_id`, `track_id`, `media_time`,
`known_at`, `recorded_at`, die Ereignistypen und ihre genannten Felder,
das Cursor-Format und die Bedeutung von `reset`/`gap`. Neue Felder können
hinzukommen; Consumer ignorieren unbekannte Felder. Telemetriefelder sind
Betriebsdaten und können sich mit der Messung ändern. Eine inkompatible
Änderung bekommt einen neuen Pfad (`/api/v2/`).
