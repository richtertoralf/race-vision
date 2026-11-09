# Race-Vision-API v1: Vollständigkeit für Linda und Mittweida

Stand: 2026-11-09, Feldtestrechner `m75qgen5dev`. Untersuchung nur lesend:
GET-Abfragen an den laufenden Dienst, Lesen von Code, Journal und Run-Dateien.
Keine Änderung am Dienst, an Konfiguration oder Originaldaten.

**Kurzfassung.** Die API ist eine Live-Schnittstelle mit Kurzzeitgedächtnis.
Den Ereignisstrom liefert sie vollständig und exakt, aber nur bis zum nächsten
Dienstneustart. Tracks, BIB-Stände und die Time Machine liefert sie nur
15 Minuten nach Trackende, Runs nur für den aktuellen Lauf, Telemetrie nur für
die letzte Stunde. Für **Mittweida** liefert sie heute noch alle 7450 Ereignisse,
byte-gleich mit den Run-Dateien. Für **Linda** liefert sie nichts mehr. Eine
nachträgliche Auswertung einer ganzen Veranstaltung ist mit der API allein
nicht zuverlässig möglich.

## 1. Endpunkte und ihre Daten

Geprüfter Code: installierte Version `0.1.4` / `6d12ef9`
(`/opt/race-vision/racevision/live_api.py`, `live_state.py`, `live.py`).
`main` (`304640c`) hat an `live_state.py`, `live.py` und den REST-Routen keinen
geänderten Code. Die Befunde gelten deshalb auch für `main`.

| Endpunkt | Inhalt | Datenhaltung | Nach Speicherfrist / Neustart |
|---|---|---|---|
| `status` | Dienst, Version, Quelle, Pipeline, Monitoring, `events.epoch`/`latest_sequence`, letzte Telemetriezeile | Momentaufnahme | nur aktueller Zustand |
| `sources` | die eine Quelle | Momentaufnahme | – |
| `runs` | Runs mit `mode`, `config_version`, `connection_id`, `started_at`/`ended_at`, `clock_anchor` | Speicher; ein Run wird entfernt, sobald er keine gehaltenen Tracks mehr hat und nicht `current_run` ist | Heute nur noch `ba2ae306…`, weil er `current_run` blieb. `b6ce61` und `c855fe15` sind weg. |
| `tracks`, `bibs` | Track-Zusammenfassung mit BIB-Stand, `capture` (Relevanzentscheidung), Linienquerungen | Speicher, aktive Tracks + 15 min nach Trackende (`recent_s=900`) | leer |
| `tracks/{id}` | vollständiger Track: Lesungen, `bib_timeline`, `attempt_history`, `scene_events` | wie oben | HTTP 404 |
| `events` | Ereignisse in Sequenzreihenfolge, Cursor `<epoch>:<sequence>` | Ringpuffer im Speicher, 100 000 Ereignisse je Dienstinstanz | bleibt bis Neustart oder Überlauf; danach `reset`/`gap` |
| `lookup` | Time Machine für einen Run | nur Tracks im Speicher | leer; bei entferntem Run `run_id: null` |
| `telemetry` | Telemetriezeilen, 1 je Sekunde | Speicher, höchstens 3600 Zeilen | nur die letzte Stunde |

Nichts wird beim Dienststart von der Platte geladen. Die Run-Dateien
(`/var/lib/race-vision/runs/<run_id>/`) schreibt der Dienst nur. Die API liest sie nicht.

Testläufe: Öffentliche Endpunkte filtern Runs mit `mode != production` heraus.
Der Ereignis-Cursor läuft über gefilterte Testereignisse hinweg. Testdaten sind
nur über die Bedieneransicht `/api/v1/capture/observe/<endpoint>` sichtbar,
die keine Consumer-Schnittstelle ist. In der aktuellen Epoche gibt es keine
Testereignisse: `observe` und öffentliche Antwort sind gleich.

Zuordnung zur Veranstaltung: Kein Feld bezeichnet eine Veranstaltung.
`source_id` ist bei Linda und Mittweida gleich (`course01`). Die Zuordnung ist
nur über Wanduhr (`recorded_at`, `started_at`) und externes Wissen möglich.
`connection_id` steht in `/runs`, aber nicht in den Ereignissen. Mehrere Runs
derselben Verbindung lassen sich nur über `/runs` zusammenführen, solange
diese Runs noch gehalten werden.

## 2. Vergleich API ↔ gespeicherte Daten

Snapshot `api-snapshots/m75qgen5dev-20261109T201402Z/` (28 Abrufe), Vergleichsbasis:

- **Mittweida:** Run-Dateien (lokale Kopie auf dem Feldtestrechner, LFS `feldtest-mittweida-20261107-rohdaten`). Laut
  `SHA256SUMS` gleich mit den Originalen in `/var/lib/race-vision/runs`.
- **Linda:** LFS-Archiv `linda-reference-data-20261025` bzw.
  `linda/auswertung-runs-20261025.tar.gz`, am 09.11. gegen das Original geprüft.

### Mittweida (3 Runs, Epoche `3113f7878d25`)

| Größe | API heute | Run-Dateien | Bewertung |
|---|---|---|---|
| Runs | `/events`: 3 `run_started`/`run_ended`; `/runs`: nur `ba2ae306…` | 3 `run.json` | Metadaten (Modus, Regeln, `connection_id`) nur für 1 von 3 |
| Ereignisse | 7450, Sequenz 1–7450, lückenlos, `gap=false` | 7450 | **byte-gleich, jedes einzelne Ereignis** |
| Tracks | 2317 `track_started`/`track_ended` über `/events`; `/tracks` leer | 2317 in `tracks_final` | vollständig nur als Ereignisse |
| BIB-Lesungen | 460 `bib_reading` | 449 in `tracks_final` | Ereignisse vollständiger: `track_identity_reset` löscht 11 Lesungen aus dem Endzustand |
| Plausible Endstände | 89 Tracks, aus Ereignissen abgeleitet | 89 | identisch |
| Korrekturen | 3 Leaderwechsel während `plausible` (10→110, 19→116, 07→107), 1 Plausibilität durch Identitäts-Reset verworfen (Track 348, 236) | ebenso | nur aus Ereignissen nachvollziehbar |
| Ereignisreihenfolge / `known_at` | Sequenz streng monoton; `known_at` innerhalb jedes Runs nichtfallend (43 Rücksprünge, alle < 0,5 ms, Rundung) | gleich | in Ordnung |
| Medien-/Wissenszeit | `media_time`/`known_at` ab Verbindungsbeginn: `ba2ae306…` setzt bei 1564 s fort | gleich | Run-Grenzen nur mit `/runs` bzw. `run.json` interpretierbar |
| Relevanzentscheidung (`capture`) | nicht in Ereignissen; `/tracks` leer | `tracks_final.capture`: 133 relevant, 154 unklar, 1712 irrelevant (Hauptrun) | **fehlt in der API** |
| Versuche, Aufträge, Track-Bestätigung | – | `attempts.jsonl` (6430 Zeilen), `jobs.jsonl`, `tracks.jsonl`, `capture.jsonl` | nur Dateien |
| Telemetrie | 3600 Zeilen vom 09.11. (Leerlauf) | 13,3 MB vom 07.11. (3 Runs) | **fehlt in der API** |
| Erfassungsregeln (Polygon, Richtung) | – | `run.json.capture_regions` | nur Dateien |

### Linda (Run `20261025T083027-38df8f`, Vortag `20261024T130736-b2b863`)

Über die API nicht mehr abrufbar. Der Dienst wurde nach dem 25.10. mehrfach
neu gestartet, zuerst am 27.10. 06:47 UTC, zuletzt am 04.11. 06:58 UTC (Journal).
Jede Epoche beginnt leer, und es gibt **keinen Linda-API-Snapshot**.

Vorhanden sind nur:
- Die Run-Dateien: 10 129 Ereignisse, 15,4 MB Versuche, `tracks_final` usw.
- Der Browser-Export des Monitors `linda/api-beobachtungen-20261025.json`,
  Cursor `c50489abf66f:10131`. Er ist **kein** unveränderter API-Snapshot:
  - Er enthält nur 4814 BIB- bzw. Endereignisse des Hauptruns.
  - Jedes Ereignis hat zusätzlich `epoch` und `title`.
  - Ohne diese beiden Felder sind alle 4814 Ereignisse gleich mit `events.jsonl`.

## 3. Vollständigkeitsbewertung

| | Linda | Mittweida |
|---|---|---|
| Ereignisstrom über API | nein (Neustart) | **ja, vollständig und exakt**; aber nur bis zum nächsten Neustart des Dienstes |
| Tracks/BIB-Endstände über `/tracks`, `/bibs` | nein | nein (15-min-Frist) |
| Run-Metadaten über `/runs` | nein | 1 von 3 |
| Relevanz, Telemetrie, Regeln | nein | nein |
| Vollständig nur in Run-Dateien | ja | ja |

Die API liefert also nicht alles, was Race Vision gespeichert hat. Aus dem
Ereignisstrom sind Tracks, Lesungen, BIB-Verläufe, Korrekturen und Zeitachsen
rekonstruierbar. Nur dort, also nicht über die API, stehen: Relevanzentscheidung
der Erfassungsbereiche, Erfassungsregeln, Versuche ohne Treffer, Aufträge,
Track-Bestätigung, Telemetrie der Veranstaltung und Metadaten beendeter Runs.

## 4. Einschränkungen bei historischen Runs und Neustarts

1. **Neustart = Totalverlust in der API.** Die neue Epoche beginnt leer. Ein
   Cursor der alten Epoche bekommt `reset: true`. Eine Upgrade-Installation
   (`race-vision --upgrade`) startet den Dienst neu. Das nächste Upgrade
   entfernt also auch Mittweida aus der API.
2. **Ringpuffer 100 000 Ereignisse.** Mittweida hatte etwa 2600 Ereignisse/h.
   Ein langer Veranstaltungstag oder mehrere Tage ohne Neustart überlaufen den
   Puffer. Ältere Ereignisse liefert die API dann mit `gap: true` nicht mehr.
3. **15-Minuten-Frist** für Tracks und alles, was davon abhängt (`/tracks`,
   `/bibs`, `/tracks/{id}`, `/lookup`). Nach der Frist verschwinden auch Runs ohne
   Tracks aus `/runs`.
4. **Unbekannte `run_id` wird nicht als Fehler gemeldet.** `/tracks?run_id=<alt>`
   antwortet mit HTTP 200, leerer Liste und dem `current_run`. `/lookup` antwortet
   mit `run_id: null`. Ein Consumer kann „nie existiert“, „verfallen“ und
   „ohne Ergebnisse“ nicht unterscheiden.
5. **Vertrag unvollständig dokumentiert.**
   - Der Ereignistyp `track_identity_reset` (314× in Mittweida, mit `previous_bib`) fehlt in der Ereignistabelle von `docs/API.md`.
   - Das Feld `capture` in `/tracks` ist dort nicht beschrieben.
   - Das Feld `mode` steht in jedem Ereignis, aber nicht in der Liste der Pflichtfelder.
   - `docs/API.md` sagt, Medien-/Wissenszeit gälten „eines Laufs“. Tatsächlich zählen sie ab Verbindungsbeginn und laufen über Run-Grenzen derselben Verbindung weiter. Ein Absatz zu `connection_id` beschreibt das bereits, der Grundsatz oben aber nicht.

## 5. Eignung

**A. Livebetrieb – erfüllt, mit Bedingungen.** Mit Cursor-Polling auf
`/events` und Aufbau des Zustands aus `/status` und `/tracks` erfährt ein
Consumer jede Person (`track_*`), jede Lesung und jeden BIB-Stand genau einmal,
in Wissensreihenfolge und mit Late Binding. Das zeigt Mittweida mit 7450 von
7450 Ereignissen exakt. Bedingungen:
- Nach `reset` (Neustart) gehen Zwischenzeiten verloren, sobald die
  15-Minuten-Frist abgelaufen ist.
- Die Relevanzentscheidung der Erfassungsbereiche ist nicht im Ereignisstrom.
  Sie ist nur durch Abfrage von `/tracks` erreichbar, solange der Track gehalten
  wird. Für Mittweida war sie fachlich entscheidend (133 relevante von 1999 Tracks).

**B. Nachträgliche Auswertung – nicht erfüllt.** Es gibt keinen Zugriff auf
beendete Runs nach Frist oder Neustart, keinen Run-Katalog und keine Zuordnung
zur Veranstaltung. Dass Mittweida noch komplett lesbar ist, liegt nur daran,
dass der Dienst seit dem 04.11. nicht neu gestartet wurde. Garantiert ist das nicht.

**C. Reproduzierbare Tests – teilweise erfüllt.** Die Ereignisse tragen
`media_time`, `known_at` und `recorded_at` und sind exakt. Daraus lässt sich
nachvollziehen, was wann bekannt war. Es fehlen aber dauerhafte Abrufbarkeit,
Regeln, Relevanz und Run-Metadaten. Ein Consumer muss die Antworten selbst
sichern, und zwar vor Frist und Neustart. Den Abschnitt „was beobachtet“
bestimmen außerdem die Erfassungsregeln, und die liefert die API nicht.

## 6. Empfehlung

Die bestehende API genügt **unverändert nicht** für B und C. Für A genügt sie
mit den genannten Lücken. Ich empfehle keine neue parallele API, sondern eine
gezielte Ergänzung der vorhandenen Endpunkte. Die Daten liegen bereits in den
Run-Dateien. Noch nicht umgesetzt, nur zur Entscheidung:

1. **Gespeicherte Runs über `/runs` abrufbar machen.** Beendete Runs aus
   `runs/<run_id>/run.json` mit `ended_at`, `end_reason`, `mode`, `connection_id`,
   `config_version` und `capture_regions` liefern, auch nach Neustart.
   Kennzeichnung etwa `retained: false`.
2. **Ereignisse eines gespeicherten Runs.** `GET /api/v1/events?run_id=<id>&since=<sequence>`
   liest `runs/<id>/events.jsonl` seitenweise. Die Ereignisse sind bereits
   byte-gleich mit dem Live-Strom (Mittweida belegt).
3. **Endstand eines gespeicherten Runs.** `GET /api/v1/tracks?run_id=<id>` und
   `/tracks/{id}?run_id=` greifen nach Ablauf der Frist auf `tracks_final.jsonl`
   zurück. Damit sind auch `capture`, Lesungen, `bib_timeline` und
   `attempt_history` erreichbar.
4. **Fehler statt leerer Antwort.** Unbekannte `run_id` → HTTP 404.
5. **Relevanz in den Ereignisstrom.** Mindestens im `track_ended` das Feld
   `capture.relevance` mitgeben, damit ein Live-Consumer es ohne Zusatzabfrage hat.
6. **Zuordnung zur Veranstaltung.** Die Run-Kennung bleibt technisch. Eine
   Einsatz- oder Veranstaltungskennung im Run-Manifest ist bereits als Issue #82
   vorgesehen und sollte dort in `/runs` aufgenommen werden.
7. **Doku nachziehen:** `track_identity_reset`, `capture`, `mode`, Zeitbezug ab
   Verbindungsbeginn, Rückgabe bei unbekannter `run_id`.

Bis dahin gilt: Für Auswertung und Tests sind die Run-Dateien die maßgebliche
Quelle. Ein Consumer, der die API nutzt, muss den Ereignisstrom fortlaufend
selbst sichern.

## Artefakte

Ablage seit 2026-11-09 im Repository (Betreiberentscheidung: privates
Repository, Versionierung der vollständigen Antworten ohne Anonymisierung
erlaubt). Pfade relativ zu diesem Verzeichnis:

| Pfad | Inhalt |
|---|---|
| `api-snapshots/m75qgen5dev-20261109T201402Z/` | 28 unveränderte API-Antworten (`NNN-<name>.json`) mit `.meta.json` (URL, Parameter, HTTP-Status, Header, Anfrage-/Empfangszeit, Größe, SHA-256), `INDEX.json`, `SHA256SUMS`, `README.txt` |
| `api-snapshots/snapshot_api.py` | Abrufwerkzeug (nur GET) |
| `linda-20261025/browser-export/` | **Browser-Export, kein API-Snapshot**, siehe dortige `README.md` |
| `SHA256SUMS` | Prüfsummen aller Dateien dieses Verzeichnisses |

Mittweida-Ereignisse: `007-events-page001.json` enthält alle 7450 Ereignisse
der drei Mittweida-Runs, jedes byte-gleich mit `events.jsonl` der Run-Dateien.
Eine zusätzliche Kopie ist deshalb nicht nötig. Die Run-Dateien selbst liegen im
LFS-Archiv `artifacts/feldtest-mittweida-20261107-rohdaten.tar.zst`
([FELDTESTDATEN](../../../../docs/FELDTESTDATEN.md)).
`027-observe-events-page001.json` ist dieselbe Antwort über die
Bedieneransicht (byte-gleich, da keine Testereignisse vorhanden).

Vergleichsbasis Linda: LFS `linda-reference-data-20261025`,
`linda-vortag-20261024-run`.

Weiterer Befund bei der Prüfung auf Zugangsdaten: `track_identity_reset.previous_bib`
enthält das interne Feld `_key` (BIB-Zustandsschlüssel, Nummer oder `null`),
das `/tracks/{id}` entfernt. Das Feld ist kein Geheimnis, aber nicht Teil des
dokumentierten Vertrags.

Prüfung vor der Übernahme: keine Passwörter, Passphrasen, Tokens, Schlüssel,
Cookies, Autorisierungsheader oder URLs mit Benutzerinformationen. Einzige
URLs: `http://127.0.0.1:8780` (Abruf) und `rtsp://127.0.0.1:8554/...` (lokale
Quelle, ohne Zugangsdaten).
