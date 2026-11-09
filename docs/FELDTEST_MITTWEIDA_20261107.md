# Feldtest Mittweida 07.11.2026 – Vorbereitung

**Stand 02.11.2026, vor dem Einsatz.** Race Vision wird beim Sparkassenlaufcup
Mittweida unabhängig von der LPE am Zieleinlauf beobachtend betrieben. Kein
Consumer ist angebunden; Ziel ist Datenqualität unter realen Bedingungen und
der Vergleich mit Linda (25.10., Abnahme 28.10.). Kein Codeumbau vor dem
Einsatz: Tracking, OCR und Aggregation bleiben der Stand von `main`.
Ergebnisse werden nach der [Experimentrichtlinie](EXPERIMENT_POLICY.md)
gesichert.

## Softwarestand und Prüfungen vor dem Einsatz

| Punkt | Stand |
|---|---|
| Software | `main` `400eae7`, Version 0.1.4. Der Bedienablauf aus #65 (PR #70, #69) ist enthalten: Quelle → Bereich (optional) → Richtung (optional) → Modus → Start unten links; neutrale Regeln bei neuer Quelle; Betriebsanzeige TEST/LIVE/PAUSIERT. |
| Offen, bewusst nicht vor Mittweida | #78 (Kamera aus Profil im Monitor wählen): für den Test genügt `profile:` in der Datei oder `--profile`. #41/#42/#43/#63 (Teilnummern, Hintergrundzahlen, Richtung): fachliche Stabilisierung erst mit den Mittweida-Daten. |
| Regressionstests (codex-dev, frische `.venv` nach README plus `requirements-ocr.txt`, 02.11.2026) | Dokumentierte datenunabhängige Auswahl aus [DEVELOPMENT.md](DEVELOPMENT.md#datenunabhängige-prüfungen): **382 Tests, 4 übersprungen, 14 Fehler**, alle mit derselben Ursache (Schreibrechte, siehe unten); keine fachlichen Fehlschläge. Linda-Nachweis `verify_aggregation.py`: 15 Entscheidungen reproduziert. Auf dem Feldrechner nach der Installation wiederholen. |

Umgebungsbedingter Befund des Testlaufs auf `codex-dev`, kein Produktfehler:

- `test_live_monitor.TestEffectiveMonitorStatus`, `TestLiveMonitor` und
  `test_live.TestLiveService` (14 Tests): `PermissionError …
  /var/lib/race-vision/workbench/active.json`. Diese Tests verwenden den
  Standard-Datenordner statt eines temporären; auf `codex-dev` gehört er dem
  Dienstkonto der installierten Instanz. Folgeaufgabe für die Testisolation,
  kein Einsatzrisiko.
- Ohne den optionalen Leser aus `requirements-ocr.txt` scheitern zusätzlich
  `test_doctr_reader`, weitere Monitor-Tests und die Installer-Staging-Tests
  (`test_install`); mit installiertem Leser laufen sie. Auf dem Feldrechner ist
  der Leser Pflicht.
- Nach dem Lauf meldet der Interpreter beim Beenden einen Daemon-Thread in
  `video.py` (`_enter_buffered_busy`); betrifft nur das Testende.

Die Linda-Nachweise bleiben reproduzierbar:
`PYTHONPATH=. .venv/bin/python review/manual_linda_status/20261028/verify_aggregation.py`.

## Aufbau am Zieleinlauf

| Baustein | Festlegung |
|---|---|
| Rechner | Feldrechner mit installiertem Dienst (`sudo ./install.sh`, danach `race-vision --version`); Zielhardware wie in [LIVE_TEST_V2.md](LIVE_TEST_V2.md). Vortag: `sudo race-vision --upgrade` auf `main`, `race-vision check`, Testauswahl aus DEVELOPMENT.md, `df -h /var/lib/race-vision` (mindestens 20 GB frei), Uhr per NTP. |
| Kameraquelle | Eine RTSP-Quelle am Zieleinlauf, unabhängig von der LPE: eigene Kamera über lokalen MediaMTX (`rtsp://127.0.0.1:8554/finish-live`) oder direkt die Kamera. Profil `finish` in `/etc/race-vision/race-vision.yml` eintragen (`profile: finish`, `profiles.finish.source_url`), Transport `tcp`. `race-vision check` muss die Quelle erreichen. |
| Bild | Kamera fest, Zielgerade quer oder leicht schräg, Startnummern frontal lesbar; keine Schwenks (#1). Höhe und Ausschnitt vor dem ersten Lauf mit einem Standbild im Monitor prüfen. |
| Erfassungsbereich und Richtung | Im Monitor (`/monitor`, [Bedienablauf](CAPTURE_REGIONS.md#monitor-bedienablauf-für-den-wettkampfbetrieb)): Polygon über die Zielgerade vor der Linie, Richtungspfeil in Laufrichtung, Toleranz ±60° unverändert. Screenshot des Bereichs ablegen. Beim ersten Lauf ohne Polygon beginnen, wenn die Aufstellung unklar ist; der Run speichert die Regeln ohnehin. |
| Betriebsmodus | **Test – keine API-Ausgabe** für alle Läufe; es gibt keinen Consumer. Ein kurzer Lauf in **Live/Produktiv** nur, um die API-Freigabe zu protokollieren (`/api/v1/status`, `/api/v1/tracks`). |
| Konfiguration | `analysis.max_rate_hz: 10`, `threads: 0`, `monitoring.enabled: false` (der Monitoring-Stream kostet CPU; die Browseransicht genügt), `storage.dir: /var/lib/race-vision`, `logging.level: info`. Nichts an Tracking-, OCR- oder Scheduler-Regeln ändern. |
| Aufzeichnung | Laufdaten entstehen je Run unter `/var/lib/race-vision/runs/<run_id>/` (`run.json`, `events.jsonl`, `jobs.jsonl`, `attempts.jsonl`, `telemetry.jsonl`, `tracks.jsonl`, `tracks_final.jsonl`). Zusätzlich das Quellvideo durchgehend aufzeichnen, sonst ist kein Offline-Vergleich möglich: MediaMTX `record` auf dem Pfad (wie bei Linda `/var/lib/mediamtx/recordings/…`) oder `ffmpeg -rtsp_transport tcp -i <URL> -c copy -f segment -segment_time 600 mittweida_%03d.mkv`. Zeitbasis des Videos (Dateiname, PTS) notieren. |
| Während des Laufs | Alle 30 Minuten `race-vision --status` und `curl -s http://127.0.0.1:8780/api/v1/status` in eine Datei; Monitor beobachten (Analysebilder/s, Rückstand, Queue). Bereich nur über **Bereich bearbeiten → Übernehmen & Erfassung fortsetzen** ändern (neuer Abschnitt, alte Daten bleiben). Keine Vorlagen laden. |
| Danach | Erfassung beenden, Runs und Videos mit `sha256sum` sichern, `race-vision --status` und Journal (`journalctl -u race-vision`) ablegen. Ablage unter `review/feldtest_mittweida/20261107/` nach [EXPERIMENT_POLICY.md](EXPERIMENT_POLICY.md); Originalvideos und Personenbilder bleiben lokal. |

## Manuelle Vergleichsdaten

Referenz ist die offizielle Ergebnisliste der Zeitnahme (Zielzeit, Startnummer,
Name bleibt lokal) plus eine Stichprobe gesichteter Zieleinläufe:

1. Mindestens 30 Zieleinläufe aus dem Video sichten: Quellzeit des
   Zielübertritts, Startnummer, Sichtbarkeit (frontal, teilverdeckt, Arm,
   Kleidung), Notiz. Vorlage: `visual-judgments.json` der Linda-Abnahme.
2. Zuordnung Beobachtung ↔ Referenz ausschließlich über Quellzeit und
   Personbox (nächstes analysiertes Bild innerhalb 0,75 s, IoU ≥ 0,35), nie über
   die Nummer selbst ([Field Baseline](FIELD_BASELINE_0_1_3.md#vorab-festgelegt-2026-10-07)).
3. Nur eindeutige vollständige Nummern bewerten; Teil- und Alternativlesungen
   gesondert zählen.

Kennzahlen je Run, wie bei Linda ermittelt (`technical-metrics.json`,
`analyze_existing.py` mit den lokalen Rohdaten):

| Kennzahl | Quelle |
|---|---|
| Analysebilder/s, Bildlücken, Queue-Alter, CPU | `telemetry.jsonl` |
| Aufträge, Versuche, verwertbare Lesungen | `jobs.jsonl`, `attempts.jsonl` |
| Tracks gesamt, relevant, mit plausibler Nummer | `tracks_final.jsonl` |
| richtige / falsche plausible Nummern in der Stichprobe | Sichtung + Referenz |
| Teilnummernfälle (Typ 318→18, 320→20) und echte Korrekturen (Typ 109→409) | `tracks_final.jsonl` Zeitleiste |
| Zeit vom Zielübertritt bis zur plausiblen Nummer | Ereigniszeit minus Sichtzeit |

## Vergleich mit Linda

Bezug: [Bestandsaufnahme 29.10.2026](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md)
mit den sechs Runs aus `review/manual_linda_status/20261028/technical-metrics.json`.
Gleiche Software (Aggregation v3 unverändert), gleiche Kennzahlen, gleiche
Zuordnungsregel. Unterschiede, die beim Vergleich benannt werden müssen:
Kamerastandort und Abstand, Lichtverhältnisse (Laufcup am Nachmittag im
November), Startnummerngröße und -material, Teilnehmerzahl und Dichte am
Ziel. Erwartung, vorab festgehalten: kein neuer Fehlertyp gegenüber Linda;
Teilnummernkonflikte treten weiter auf, solange #41 offen ist. Jede falsche
plausible Nummer wird einzeln angesehen, keine Gesamtquote verdeckt sie.

## Ablauf am Wettkampftag

- [ ] Vortag: Installation/Upgrade, `race-vision check`, Testauswahl, Speicherplatz, Uhr, OCR-Leser vorhanden (`.venv/bin/python -c "import doctr"` im Programmverzeichnis).
- [ ] Aufbau: Kamera, Stream prüfen (`race-vision --status`), Videoaufzeichnung starten, Zeitbasis notieren.
- [ ] Monitor: Quelle öffnen, Standbild prüfen, Bereich und Richtung setzen, Screenshot, Modus **Test**, **Erfassung starten**; Run-ID notieren.
- [ ] Je Lauf/Klasse: Run-ID, Startzeit, Besonderheiten (Sonne, Pulk, Verdeckung) im Protokoll.
- [ ] Halbstündlich: Status und API-Status sichern; bei Störung Journal.
- [ ] Nach dem letzten Lauf: Erfassung beenden, Runs, Videos, Status, Journal sichern, Prüfsummen.
- [ ] Danach: Sichtung der Stichprobe, Kennzahlen, Vergleich mit Linda, Bericht unter `review/feldtest_mittweida/20261107/`, Einordnung in [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md).

## Durchführung und Ergebnis (Nachtrag 08.11.2026)

Der Einsatz fand statt; Stream 15:29–18:20 Uhr, drei Runs, Hauptrun 2 h 25 min
mit Polygon und Richtung. Auswertung, Kennzahlen, Sichtung und Abweichungen vom
Plan: [Bericht](../review/feldtest_mittweida/20261107/README.md). Kurz: keine
Überlast (4,4 Analysebilder/s, Rückstand p95 0,48 s); 73 von 148 Finishern der
drei abgedeckten Wettbewerbe mit plausibler Nummer (49 %), 64 % mindestens einmal
gelesen, keine falsch positive Nummer im Nummernkreis laut Ergebnisliste; kein
neuer Fehlertyp gegenüber Linda (Zusatzziffer 260→2601, Teilnummern, Zahl ohne
Startnummer). Abweichend vom Plan lief die Erfassung im
Produktivmodus, startete automatisch vor der Einrichtung und lief nach dem
Kameraschwenk zur Siegerehrung eine Stunde auf einer falschen Szene weiter.
Menschliche Sichtung der verpassten Zieleinläufe steht aus. Folge:
[#82](https://github.com/richtertoralf/race-vision/issues/82).

## Nicht Bestandteil

Keine Änderung an OCR, Tracking, Aggregation oder Richtung vor dem Einsatz;
keine neue Oberfläche; keine Anbindung an die LPE oder einen anderen Consumer;
keine Veröffentlichung von Personenbildern oder Teilnehmerdaten.
