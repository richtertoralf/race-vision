# Prüfbericht: Live-Monitor und synchronisierte Diagnose

Stand: 24.10.2026, Quellbasis 0.1.4 (`9848496`) mit optionalem Teilnehmer-Overlay.
Teil A ist eine Frontend-Erweiterung; Teil B dieses Berichts ist eine
Untersuchung. Eine Diagnose- oder Videoaufzeichnung wurde nicht ergänzt.

## Ergebnis und Abgrenzung

Die meisten benötigten Leistungsdaten werden bereits sekündlich einschließlich
UTC und CPU/RAM in `telemetry.jsonl` geschrieben. BIB-Ereignisse, OCR-Versuche,
Aufträge und Track-Zustände haben ebenfalls vorhandene Laufdateien. Für eine
Wettkampfauswertung ist deshalb keine zweite Messdatenerfassung nötig.

Der Browser zeigt HTTP-JPEGs des vorhandenen Renderers, keinen kontinuierlichen
Videostream. Für ein vollständiges Wettkampfvideo ist die Aufzeichnung des
bereits lokal eingehenden Originalpfads durch MediaMTX die kleinste sinnvolle
Ergänzung. Die Zuordnung dieses Videos zu den Race-Vision-Mediensekunden ist
noch zu kalibrieren und zu dokumentieren; eine exakte Einzelbildzuordnung ist
mit dem heutigen Browserexport nicht nachgewiesen.

Korrekturen gegenüber dem Auftragswortlaut:

- `provisional` / `confirmed` beschreiben den **Personentrack**, keine
  stabilisierte BIB-Bestätigung. `unresolved` / `plausible` sind getrennte
  BIB-Regelzustände. Auch `plausible` ist keine verifizierte Identität.
- „Bild“ und „bekannt“ in der Historie sind Mediensekunden, keine Bilddatei
  und kein bekannt/unbekannt-Abgleich mit der Startliste.
- Die Historie hat Seiten und „Live folgen“, aber keine bedienbare Such- oder
  Zustandsfilterung. Das Skript wählt fest vier Ereignistypen aus.

## 1. Datenfluss und Aktualisierung

Primäre Quellen: [live.py](../racevision/live.py) (`status`, `telemetry_row`,
`_ticker`, `run_once`, `RunFiles`), [resources.py](../racevision/resources.py),
[live_state.py](../racevision/live_state.py),
[monitor.py](../racevision/monitor.py), [live_api.py](../racevision/live_api.py)
und [monitor.js](../racevision/static/monitor.js).

`/api/v1/status` liefert aktuelle Zustände, die neueste Telemetrie und das
neueste Ressourcensample. Der Browser ruft Status, gegebenenfalls JPEG und
danach `/api/v1/events?since=…` nacheinander ab; Ereignisse werden über bis zu
zehn Seiten à 1.000 Einträge nachgeladen. Erst danach folgt eine Pause von
1.000 ms. Die sichtbare Frequenz ist somit **höchstens ungefähr 1 Hz** und
abhängig von Abrufdauer, Renderarbeit und Browserdrosselung. Jeder Abruf hat
acht Sekunden Timeout; ein Sekundenintervall garantiert keine maximale
Anzeigeverzögerung. Es gibt weder WebSocket noch Server-Sent Events.

Der Ticker wartet jeweils eine Sekunde plus Bearbeitungszeit, misst Ressourcen
einmal und erzeugt Telemetrie. Die Raten verwenden bis zu elf Tickerstände,
also ungefähr zehn Sekunden gleitende Historie. Track-/BIB-Zustände ändern sich
bei Analyse bzw. OCR-Ergebnis, nicht erst beim Browserabruf.

In der folgenden Tabelle bezeichnet **T** ein mit `time` (UTC), `run_id` und
`live_edge` versehenes Telemetriesample, im Lauf als `telemetry.jsonl`
gespeichert. **S** bezeichnet einen aktuellen Statuswert; der Status als Ganzes
wird heute nicht dauerhaft archiviert. Alle Tabellenwerte erreichen den
Browser über den beschriebenen Pollingzyklus.

| Anzeige | Erzeugung / tatsächliche Bedeutung | Zeit und Speicherung |
|---|---|---|
| Livebild | Renderer zeichnet bestehende Labels auf ein analysiertes Bild; JPEG einmal pro gerendertem Bild, letzter Snapshot über HTTP | Run, Medienzeit und Render-UTC als HTTP-Header; nur letzter Snapshot im RAM |
| Analyse | `analysis.fps`: Delta analysierter Bilder / monotone verstrichene Zeit im Ratenfenster | T, etwa 1 Hz |
| Quelle | `source.fps_received`: Delta **dekodierter** Bilder / monotone Zeit; keine direkte Messung der Kamera-Senderate | T, etwa 1 Hz |
| Analyseabstand | `analysis.lag_s = slot.edge - last_analysed`; Medienzeitabstand zur letzten Analyse | T, etwa 1 Hz |
| OCR-Rückstand | Größtes Alter eines **wartenden** Auftrags über die Auftragsarten; `live_edge - moment.media_time` | T, etwa 1 Hz; weder laufende OCR-Dauer noch individueller Erkennungsdelay |
| Wartende Aufträge | Browser summiert `jobs.pending` (`base`, `follow_up`); laufender Auftrag gehört nicht zur Warteschlange | Teilwerte in T, Summe nur Browserberechnung |
| Neuverbindungen | `source.reconnects` zählt beendete Verbindungsläufe vor erneutem Versuch; erfolglose Start-Probes zählen nicht einzeln | S, Zähler ohne eigenen Samplezeitpunkt; Laufgrenzen zusätzlich als Ereignisse |
| Letzter Frame (UTC) | `slot.edge_wall`: `time.time()` nach Übergabe eines dekodierten RGB-Bilds; in den Status erst am Ende einer Analyse übernommen | S mit UTC; weder Kamera-Aufnahmezeit noch für jedes Quellbild persistierte Empfangszeit |
| Lauf | `source.run_id`, neue Identität pro erfolgreicher Verbindung; Track-IDs und lokale Bildindizes beginnen erneut | S; Laufdateien, Ereignisse und T enthalten die Run-ID |
| RTSP-Monitor | Aktivierung und Publisherzustand `idle/publishing/error/stopped`; keine Bestätigung einer Wiedergabe beim Empfänger | S; Zustände/Zähler auch in T, Fehlertext dort ausgenommen |
| Rechner CPU | Delta `/proc/stat`, aggregiert über Rechner, Idle einschließlich I/O-Wait ausgeschlossen; 0–100 % | `resources.sampled_at` als Unixzeit; T, etwa 1 Hz |
| Rechner RAM | `/proc/meminfo`: `MemTotal - MemAvailable`, absolut und relativ; kein einfacher „freier Speicher“ | gleicher Ressourcensamplezeitpunkt, T |
| Race Vision CPU | Delta eigener User-/System-CPU (`os.times`) / monotone Zeit; 100 % je logischem Kern, alle eigenen Threads | gleicher Ressourcensamplezeitpunkt, T; Decoder-/Publisher-Kindprozesse fehlen |
| Race Vision RAM | Eigene residente Seiten aus `/proc/self/statm` × Seitengröße; Anteil am gesamten Rechner-RAM | gleicher Ressourcensamplezeitpunkt, T; kein gesamter Prozessbaum |
| CPU-Temperatur, falls vorhanden | Erster als CPU-Sensor erkannter `/sys/class/thermal`-Sensor | gleicher Ressourcensamplezeitpunkt, T |
| Bild / Bildalter unter dem Bild | Browser liest Medienzeit und Renderzeit aus JPEG-Headern; Alter aus geschätzter Serverzeit minus Renderzeit | Browserberechnung; nicht im BIB-Export gespeichert |
| Verbindung / Quellenfehler | Quellen-Probe, Start/Ende eines Laufs, Decoderfehler | S; `run_ended.reason` gespeichert, einzelne erfolglose Probes nur Dienstlog |

RAM ist jeweils ein Momentanwert. CPU ist ein Intervallmittel, die angezeigten
FPS sind ein längeres Mittel; eine gemeinsame UTC-Zeile macht diese Größen
nicht zu simultanen Punktmessungen. Fehlende Werte bleiben `null` bzw. „—“.
Ressourcen älter als fünf Sekunden werden im Browser als veraltet behandelt.
Für Telemetrie desselben verbundenen Laufs gibt es keinen entsprechenden
Altersfilter; nach Quellenabbruch werden Durchsatz-/Auftragsanzeigen verborgen.

| Wirksame Konfiguration | Herkunft / Änderungszeit / Speicherung |
|---|---|
| Aktives Profil | Aufgelöstes `LiveConfig.profile`, einschließlich CLI-Vorrang; beim Dienststart festgelegt; S |
| Quellstream | Pfad der tatsächlich aufgelösten Quell-URL; S, URL auch in `run.json` |
| RTSP-Quelladresse | Backend maskiert Zugangsdaten, Browser zusätzlich Benutzername und Standardport; S |
| Server / Port | Aus URL, Standard 554; S |
| Transport | `source.rtsp_transport`, im Browser mit Protokoll aus URL kombiniert; S |
| Verbindungsstatus | `starting/unreachable/connected/disconnected`; S |
| Letzte Verbindung (UTC) | `RunView.started_wall` bei `start_run`, bleibt nach Abbruch bestehen; S, Laufstart als Ereignis und in `run.json` |
| Version | `VERSION` und Build-/Git-Herkunft beim Start; S, Herkunft auch in `run.json` |

Zusätzlich bereits verfügbar, obwohl nicht alle Felder als Kachel erscheinen:
Quell-/Analyse-/Monitoringzähler, verworfene Bilder, Trackzahlen nach Zustand,
gehaltene Reservebilder, Job-Outcomes, Rückstände je Art, Fristreserve je
Consumerdelay, mittlere `service_s`, `age_at_start_s`, Ankunfts-/Erledigungsrate
und angebotene Last in T; aktuelle BIB-Zähler, Prozess-PID, Pipeline-/Workerzustand
und effektive Analyse-/BIB-/Szenen-/Speichereinstellungen in S. Diese vorhandenen
Strukturen sollten wiederverwendet werden, ohne erneut `/proc` abzufragen.

## 2. Was der vorhandene JSON-Export tatsächlich enthält

Der anonyme `click`-Handler von `#export` in `monitor.js` serialisiert
`{cursor: state.cursor, notices: [...state.notices], observations: state.history}`
mit `JSON.stringify(…, null, 2)`, erstellt einen JSON-Blob und lädt ihn über
einen temporären Link als `race-vision-beobachtungen.json` herunter. Die
Blob-URL wird nach einer Sekunde freigegeben. Es gibt keinen Export-Endpunkt.

`accept(packet)` speichert unveränderte Ereignisfelder plus `epoch` und den
browserseitigen Anzeigetitel `title`. Exportiert wird die **gesamte gehaltene**
Historie, nicht nur die sichtbare Seite. Folgende Typen werden aufgenommen:

| Typ | Gemeinsame und zusätzliche tatsächliche Felder |
|---|---|
| Alle vier | `sequence`, `type`, `source_id`, `run_id`, `track_id`, `media_time`, `known_at`, `recorded_at`; Browser ergänzt `epoch`, `title` |
| `bib_reading` | `number`, `score`, `query_track_id`, `reason`, `producer`, `region` |
| `bib_candidates_changed` | `leader`, `status`, `leader_evidence_span`, `candidates` als `[Nummer, Bildzahl, Stütze]`, `track_first_seen`, `track_last_seen` |
| `bib_plausible` | `bib`, `leader_evidence_span`, `track_first_seen`, `track_last_seen`, `track_active` |
| `run_ended` | `reason`; `track_id` ist `null` |

`recorded_at` ist UTC; `media_time` und `known_at` sind Mediensekunden des
Laufs, auf drei Dezimalstellen gerundet. Bib, OCR-Score und BIB-Regelbewertungen
sind je nach Typ enthalten. Der Tracking-Lifecycle fehlt in diesen realen
BIB-Ereignissen: `track_started` / `track_ended` tragen ihn, werden aber im
Browser verworfen. Aktuelle Tracks und Trackdetails liefern ihn über die
bestehende API. Ein historischer Lifecycle-Übergang wird nicht als eigener
Übergangsstrom gespeichert. `track_active` ist kein Ersatz für `confirmed`.

Beispiel nach tatsächlichem Schema, **synthetische Zeiten und Trackdaten**:

```json
{
  "cursor": "example:42",
  "notices": [],
  "observations": [{
    "sequence": 42, "type": "bib_reading", "source_id": "course01",
    "run_id": "example-run", "track_id": 8,
    "media_time": 12.5, "known_at": 15.2,
    "number": "300", "score": 0.91, "query_track_id": 8,
    "reason": "query_person", "producer": "test-reader", "region": null,
    "recorded_at": "2026-10-25T10:00:15.200Z",
    "epoch": "example", "title": "Lesung 300"
  }]
}
```

Der Export enthält **keine** Pixel, Videoclips, JPEG-URLs, `FrameContext`,
globalen Bildnummern, CPU/RAM-/Statuszeitreihen, Browser-Empfangs-/Anzeigezeiten
oder Teilnehmernamen. `region` ist eine Koordinatenbox, keine Bildreferenz.
Mit Run und Medienzeit lässt sich extern nach passendem Bildmaterial suchen;
dieses Material wird durch den Export nicht mitgeliefert.

Speichergrenzen und Lebensdauer:

- Browser: maximal 100.000 ausgewählte Beobachtungen, ohne zeitliche TTL;
  Seiten à 50. Quellenabbrüche und neue Dienste-Epochen löschen diese Liste
  nicht. Wiederholte Pakete werden anhand Sequenz/Epoche nicht doppelt übernommen.
- Browserneuladen: Liste und Cursor gehen verloren. Nur Overlay-Einstellungen
  sind in `localStorage`. Die noch im Dienst gehaltenen Ereignisse werden neu
  abgerufen; das rekonstruiert gegebenenfalls nur einen Teil der früheren Liste.
- Dienst: maximal 100.000 Ereignisse **aller acht** Typen im RAM; neue Epoche
  bei Neustart, keine Wiederherstellung aus Laufdateien. `gap/reset` zeigen
  Grenzen an. Beendete Trackdetails werden etwa 900 Sekunden gehalten.
- Laufdateien: keine entsprechende automatische Löschung durch Race Vision.

Der vorhandene Exportmechanismus kann später um einen optionalen, klar
benannten Kontext-/Manifestteil ergänzt werden. Für kontinuierliche Messwerte
ist das vorhandene `telemetry.jsonl` zweckmäßiger als eine immer größere
Browserhistorie oder eine zweite Kopie derselben Samples im BIB-Export.

## 3. Vorhandene Dateien und Zeitbasis

Unter `<storage.dir>/runs/<run_id>/` schreibt `RunFiles` bereits zeilenweise:

| Datei | Inhalt / Grenzen |
|---|---|
| `run.json` | Run, Quelle/URL, Start-UTC, Geometrie/FPS, Version, Leser, Szene; kein vollständiger Konfigurationssnapshot und kein `clock_anchor` |
| `events.jsonl` | Alle Ereignistypen mit UTC, Run und Medien-/Wissenszeiten; ohne Browser-`title`/`epoch` |
| `attempts.jsonl` | OCR-Versuche mit Evidenz und `FrameContext`: Quelle/Run, Medienzeit, Analyseindex, lokaler Decoderindex, Herkunft `source_pts/estimated/unspecified`; keine Bildpixel |
| `jobs.jsonl` | Moment-/Track-ID, Medienzeit, Sicherung/Anlage/Start/Verarbeitung in Mediensekunden, Outcome/Grund, reale OCR-`service_s` |
| `tracks.jsonl` / `tracks_final.jsonl` | Zustand bei Trackende bzw. später final, einschließlich BIB-/Szenenhistorie; nicht alle Personenboxen aller Frames |
| `telemetry.jsonl` | T einschließlich Ressourcen, Aufträgen, Raten und Monitoringzählern; etwa 1 Hz und abschließende Zeile pro Run |

Die Dateiausgabe ist zeilengepuffert, kein synchrones `fsync` je Sample.
`/api/v1/telemetry?seconds=N` liefert tatsächlich die letzten N **Zeilen**
(maximal 3.600), keine anhand UTC zugeschnittenen N Sekunden. Das entspricht
nur bei gleichmäßigen Ticks ungefähr einer Stunde. Ressourcen werden schon
vor dem ersten Run gemessen, aber ohne Run noch nicht als Telemetrie gespeichert.
Nach einem Run laufen RAM-Samples mit der vorherigen Run-ID weiter, während
`run_files` geschlossen ist; diese Wartezeit fehlt in der Laufdatei. Der
Browser zeigt in dieser Zeit aktuelle Ressourcen, aber keine aktive Analyse.

Zeitstempel und Genauigkeit:

| Größe | Herkunft / belastbare Aussage |
|---|---|
| `frame.timestamp` / `media_time` | FFmpeg `-copyts`, `showinfo pts_time`, Präsentationszeit im Reader-Lauf; bei unbrauchbarem PTS FPS-Schätzung mit Kennzeichnung |
| `source_index` / Analyseindex | Lokaler Decoder-/Analysezähler, keine globale Bildnummer; Auswahl kann Bilder auslassen |
| `known_at`, Jobzeiten | Live-Kante `slot.edge` bei Verarbeitung; gleiche Medienzeitdomäne wie Bild, **keine UTC** |
| `recorded_at`, `telemetry.time`, `resources.sampled_at` | System-Wanduhr des Race-Vision-Rechners (`time.time`, UTC/Unix); NTP-Sprünge möglich |
| CPU-/FPS-/OCR-Laufzeit | Deltas aus monotoner Uhr; OCR-`service_s` misst tatsächliche Worker-Laufzeit |
| `clock_anchor` in `/api/v1/runs` | Paar Medienzeit und Empfangs-UTC, Herkunft `receipt`; entsteht bei erster Übernahme in `LiveState` am Analyseende aus der dann neuesten Slot-Kante, nicht zwingend aus dem ersten Kamerabild |
| JPEG-Header | `X-Race-Vision-Run`, `X-Race-Vision-Media-Time`, `X-Race-Vision-Rendered-At`; UTC nach Rendern/JPEG-Kodieren, kein Kamera-Zeitstempel |
| Browserzeit | `Date.now`; Offset `status.now - Date.now()` nach Statusabruf. Keine RTT-Korrektur oder garantierte Uhrsynchronisation; Empfang/Anzeige wird nicht archiviert |

| Zuordnung | Bewertung |
|---|---|
| OCR-Versuch → interner Analyseframe | Direkte logische Referenz über dessen `FrameContext` innerhalb von Quelle/Run; das Bild selbst wird dadurch nicht dauerhaft gesichert. Der schlankere BIB-Export verliert diese volle Referenz und rundet Medienzeiten |
| Medienzeit → Empfangs-UTC; Erkennung → Leistungswerte | Näherung über Run-Anker bzw. benachbarte UTC-Samples; Empfangslatenz, Mittelungsfenster und fehlende Samples berücksichtigen |
| Kamera-Aufnahmezeit → Aufnahmeframe; Ereignis → erste Browseranzeige | Mit den heute archivierten Daten nicht zuverlässig nachgewiesen; PTS-Abgleich bzw. Browser-Anzeigezeit fehlen |

Eine Neuverbindung erzeugt neue Run-ID und neue lokale Zähler/PTS-Domäne;
Mediensekunden müssen nicht bei exakt null beginnen. Sie dürfen nie ohne
Run-ID über Unterbrechungen hinweg zusammengeführt werden. Kamera-UTC und
RTCP-/NTP-Zuordnungen werden vom Reader nicht als solche übernommen.

`known_at - media_time` beschreibt die Erkennungsverzögerung in der
Medienzeitskala. Bei stehender Live-Kante kann reale OCR-Zeit vergehen, ohne
dass diese Differenz entsprechend wächst. Der Empfangsanker erlaubt nur die
Näherung `UTC_receipt ≈ anchor.received_at + media_time - anchor.media_time`.
Netzwerk-/Decoderpuffer, Cloud-/SRT-Verzögerung, Uhrabweichungen und Drift sind
darin nicht bestimmt. Der Anker steht nur in der flüchtigen Run-API und fehlt
heute in `run.json`; er sollte bei späterer Diagnose gesichert werden.

Ein BIB-Ereignis kann nach Trackende ein älteres Bild betreffen (Late Binding).
Der Browser zeigt unabhängig davon das **neueste** JPEG. Weder das aktuelle
Bild noch die dreisekündige Namenseinblendung sind ein synchroner Replay des
OCR-Bilds. „Bildalter“ misst Zeit seit Rendern, nicht Alter seit Kameraaufnahme.
Die RTSP-Publisherausgabe hat durch Rohbildübergabe und feste Ausgaberate eine
eigene erzeugte Zeitachse mit Wiederholungen/Auslassungen; ihre Video-PTS sind
ebenfalls nicht ohne Nachweis die PTS des Originalstreams.

## 4. Aufzeichnungsvarianten und Aufwand

| Variante | Wiederverwendung / Bewertung |
|---|---|
| Bereits geladene JPEGs im Browser sichern | Kein zusätzlicher Bildabruf nötig; Header und Browser-Empfangszeit könnten je Bild in einer Begleitdatei stehen. Nur tatsächlich geladene Analysebilder, keine volle Kamerabildrate |
| JPEG → Canvas → `captureStream()` → `MediaRecorder` | Rein im Frontend möglich, aber zusätzliche Darstellung/Kodierung. Eigenes Diagnosevideo mit Browser-Zeitbasis; DOM-Overlay/Kacheln müssten ausdrücklich auf den Canvas gezeichnet werden. Kein direktes `img.captureStream()` |
| Originalpfad im lokalen MediaMTX aufzeichnen | Beste Wahl für vollständigen Wettkampf: vorhandenen Cloud-Pull und komprimierte Pakete verwenden, keine zweite Cloud-Verbindung und keine neue Inferenz/Kodierung |
| Bestehenden Race-Vision-RTSP-Monitorpfad aufzeichnen | Bereits kodiertes Diagnosebild mit eingebrannten Labels, ohne zusätzliche Race-Vision-Kodierung. Geringere Analysebildrate, Wiederholungen und eigene Zeitachse; Browser-Teilnehmeroverlay ist nicht enthalten |
| Ereignisclips | Vorlauf erfordert bereits laufende Aufnahme/Ringpuffer. Am einfachsten später aus Originalsegmenten anhand Bildzeit schneiden, nicht erst bei Meldung aufnehmen |

Canvas-Erfassung ist für dieselben JPEGs grundsätzlich origin-clean. Browser-
Container/Codecs sind per `MediaRecorder.isTypeSupported` zu prüfen (z.B.
WebM mit VP8/VP9, gegebenenfalls MP4/H.264). `timeslice` ist keine präzise
Uhr und entlastet RAM nur, wenn Chunks auch abgegeben werden. Ein über Stunden
wachsendes Blob-Array ist ungeeignet. Dauerhaftes direktes Schreiben mit
`showSaveFilePicker` benötigt einen unterstützten Browser, Benutzeraktion und
einen sicheren Kontext; die LAN-HTTP-Adresse ist dafür kein geeigneter Kontext.
Ein Tab kann gedrosselt, geschlossen oder neu geladen werden. Deshalb ist
Browservideo eher für kurze Sichtdiagnosen geeignet. Quellen:
[Canvas](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/captureStream),
[MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/start),
[Dateischreiben](https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker).

Lokaler **Befund auf diesem Rechner**, kein geänderter Betriebszustand:
MediaMTX 1.21.2 zieht `course-live` per SRT aus der Cloud, `sourceOnDemand: false`.
Race Vision liest den lokalen RTSP-Pfad. In der geprüften MediaMTX-Konfiguration
ist `record: false`, `playback: false`, `useAbsoluteTimestamp: false`.
Voreinstellungen: fMP4, Teile etwa 1 s, Segmentdauer mindestens 1 h,
`recordMaxPartSize: 50M`, automatische Löschung nach 1 Tag. Für einen späteren
Versuch wären ein expliziter absoluter Aufnahmeordner, Zeitzone/UTC im Namen,
Aufnahme nur am gewünschten Pfad und bewusste Aufbewahrung festzulegen.
Diese Optionen wurden nicht aktiviert. Referenz für die installierte Version:
[MediaMTX 1.21.2](https://github.com/bluenviron/mediamtx/blob/v1.21.2/mediamtx.yml).

MediaMTX unterstützt fMP4 und MPEG-TS. Die Aufnahme muxiert vorhandene
komprimierte Daten; zusätzlicher Aufwand entsteht vor allem durch Dateiausgabe,
Puffer und Betriebssystemcache. Konkrete CPU-/RAM-Zahlen sind ohne Quelle und
vergleichenden Lauf nicht gemessen. `recordMaxPartSize` ist keine Grenze des
gesamten MediaMTX-RAM. Eine Aufnahme kann auch bei geschlossenem Monitor laufen.
Segmenthaken liefern Pfad und Dauer für ein späteres Manifest; Start/Ende,
Unterbrechungen, neue Segmente und jede Run-Zuordnung müssen getrennt von einem
Dateinamen festgehalten werden. Die Kamera-Aufnahmezeit ist dadurch nicht bewiesen.

Planungsgrößen, **keine Messwerte**: Bei mittlerer Gesamtbitrate B Mbit/s
entstehen ungefähr `0,45 × B` GB pro Stunde (dezimal, zuzüglich Container).
4 / 8 Mbit/s bedeuten etwa 1,8 / 3,6 GB/h bzw. 10,8 / 21,6 GB in sechs Stunden.
Ein zusätzlich aufgezeichneter Monitorpfad benötigt eigenen Speicher.
JPEGs mit 100 KiB bei einem Bild/s benötigen etwa 0,37 GB/h.
Telemetrie mit angenommenen 1–3 KiB pro Zeile und einer Zeile/s benötigt
etwa 3,5–10,5 MiB/h. Browser-Canvas-Kodierung ist deutlich aufwendiger als
reines Muxen und muss auf der Zielhardware gemessen werden.

Für Vorlaufclips muss die Aufbewahrung mindestens Erkennungsverzögerung plus
gewünschten Vorlauf und eine Sicherheitsreserve abdecken. Eine starre kurze
Nachlaufaufnahme verliert sonst genau das frühere OCR-Bild. Segment-/GOP-Grenzen
begrenzen schnelles Schneiden ohne Neukodierung; beliebige exakte Schnittpunkte
können zusätzliche Dekodierung/Kodierung erfordern. Ein Wettbewerbsmitschnitt
mit späterer Clipauswahl ist einfacher als ein neuer Live-Clipdienst.

## 5. Kleinste spätere Erweiterung und Auswertung

Empfohlenes Zielbild, **noch nicht implementiert**:

1. Optionales Aufzeichnen des bereits eingehenden Originalpfads im vorhandenen
   lokalen MediaMTX; bestehende Race-Vision-Laufdateien gemeinsam archivieren.
2. Ein kleines Manifest verbindet Aufnahmesegmente, Quelle, Run-ID, effektive
   Konfiguration/Version und pro Run geprüfte PTS-/UTC-Anker. Die tatsächliche
   Zuordnung von Aufnahme-PTS und FFmpeg-Reader-PTS ist zuerst an sichtbaren
   Referenzen und über Unterbrechungen zu validieren. Ein bloßer gemeinsamer
   Rechner oder ähnlich aussehende UTC-Zeiten reichen nicht.
3. Vorhandenes `telemetry.jsonl` als Zeitreihe verwenden, nicht nochmals messen.
   JSONL passt zu verschachtelten/optionalen Feldern und fortlaufendem Schreiben;
   CSV ist ein abgeleitetes Analyseformat. Python kann JSONL zeilenweise mit
   `json.loads` lesen und gewünschte Spalten später per `csv` ausgeben.
4. Nur für bisher fehlenden Kontext ergänzen: Run-Anker dauerhaft speichern,
   Verbindungs-/Statusänderungen und Ressourcen auch außerhalb offener Runs
   optional protokollieren. Für Nachweis der **Browseranzeige** wären Browser-
   Empfang/Anzeigezeit, Event-ID und angezeigter JPEG-Run/-Zeit sowie verwendeter
   Teilnehmerlistenstand/Name notwendig. Der heutige Export enthält sie nicht.

| Vollständig im Frontend möglich | Außerhalb des Frontends erforderlich bzw. sinnvoll |
|---|---|
| Teilnehmerabgleich, Anzeige, Einstellungen; bereits implementiert | MediaMTX-Aufnahme ist bestehende Serverkonfiguration, keine Browserfunktion |
| Vorhandene Statusantworten optional mit Browser-Empfangszeit sichern, ohne neue Systemabfrage; kurze JPEG-/Canvas-Diagnose | Vollständige, browserunabhängige Wettkampfhistorie einschließlich Wartezeiten braucht dauerhafte Erfassung im vorhandenen Dienst bzw. vorhandene Laufdateien |
| Bestehenden JSON-Download um optionalen Kontext ergänzen, Daten begrenzt halten; keine neue Datenbank nötig | Dauerhafte Run-Anker wären eine kleine Backend-Ergänzung; Aufnahme-PTS-Zuordnung benötigt gesonderte Verifikation/gegebenenfalls Instrumentierung |

Auswertung zuerst nach Quelle/Run trennen: `media_time`/`FrameContext` dienen
der Bildsuche, `known_at` und `recorded_at` der Wissens-/Meldereihenfolge.
CPU/RAM/Backlog anhand `telemetry.time` und `resources.sampled_at` einem
Zeitfenster um die Erkennung zuordnen; Mittelungsfenster, fehlende Samples und
Quellenstillstand mitberücksichtigen. Job-`service_s` trennt reale OCR-Rechenzeit
von Medienalter und Wartezeit. Ereignisse zu Laufgrenzen und Aufnahmeunterbrechung
getrennt markieren. Teilnehmernamen benötigen einen gesicherten Listenstand,
weil Nachmeldungen und Namen später geändert sein können. Zusammenhänge zwischen
Last, Aussetzern und Erkennungsdelay sind zunächst Korrelationen, kein
Ursachennachweis. Für Modellprüfung ist das Originalvideo geeigneter als ein
bereits beschriftetes, heruntergerechnetes Diagnosevideo.

## 6. Prüfstand und nächste Abnahme

Teil A nutzt `bib_reading`: bereits einem Track zugeordnete Lesung, verfügbar
auch vor BIB-Plausibilität und nach Trackende. Tracking-`provisional/confirmed`
ist bewusst kein zusätzlicher Namensfilter. `bib_candidates_changed` kann allein
wegen neuer Stimmen erscheinen, `bib_plausible` erst spät; beide würden dieselbe
Lesung erneut einblenden. Der vorhandene Cursor unterdrückt wiederholte Pakete;
das Overlay unterdrückt zusätzlich unveränderte Nummern desselben Tracks.
Frische neue Nummern ersetzen einander für drei Sekunden; ohne passendes
Livebild wird nichts eingeblendet. Der Originalexport bleibt unverändert.

Die API-Prüfung am 24.10.2026 ergab 213 Teilnehmer, HTTP 200 und
`Access-Control-Allow-Origin: *`; `300 → Sophia Adlung` wurde durch den echten
Profilparser geprüft. Der Abruf aus Chromium von der tatsächlichen Monitor-
Origin gelang ebenfalls. Der installierte Dienst hatte erwartungsgemäß noch
keinen Run und keinen RTSP-Stream. Drei Statusproben zeigten Ressourcensamples
mit Abständen von etwa 1,0004 s; ohne Quelle kann keine reale Erkennungs- oder
Videolatenz gemessen werden. Dateien im geschützten Dienstspeicher wurden
nicht verändert; die Aussagen zur Dateiausgabe beruhen auf dem Quellcode.

Verifikation: 22 Offline-Frontendtests sowie 22 Monitor-/HTTP-/Ressourcen- und
Chromiumtests bestanden. Der Browserlauf nutzt synthetische Bild-/Ereignisdaten
am isolierten Testserver, prüft den bisherigen Export, Desktop-/Mobilgeometrie,
Overlay, Nachmeldungen, Fehlerfälle, Neuladen und automatische Aktualisierung.
Screenshots und Exporte liegen lokal unter `debug/browser-monitor/`.

Vor einer späteren Aufzeichnungsfreigabe: kurzer kontrollierter Lauf mit
Originalaufnahme, sichtbarer Zeit-/Bildreferenz und mindestens einem Reconnect;
Abgleich der Segment-PTS mit Run-/Attempt-Zeiten; Aufnahme an/aus unter gleicher
Last vergleichen (Rechnerwerte und vollständiger Prozessbaum, Datenträger);
anschließend längerer Stabilitätstest mit Speicherbudget. Noch keine
Aufzeichnungsfunktion, kein Recording-Schalter und keine neue Exportfunktion.
