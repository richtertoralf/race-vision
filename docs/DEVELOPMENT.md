# Entwicklung

Entwicklungsumgebung, Datenablage und Prüfwege. Was die Stufen fachlich tun,
steht in den Fachdokumenten ([Übersicht](INDEX.md)).

## Umgebung

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu \
  $(grep -hoE '^torch(vision)?==[^ ]+' requirements.txt requirements-ocr.txt)
.venv/bin/python -m pip install -r requirements.txt -r requirements-ocr.txt
```

Die erste Zeile holt `torch` und `torchvision` als CPU-Build mit den Pins aus
den Requirements; ohne sie lädt pip den CUDA-Build von PyPI. Python 3.12 bis
3.14, Begründung der Versionen in
[INSTALLATION.md](INSTALLATION.md#python-pakete-und-versionswahl). docTR
braucht `libGL.so.1` (apt: `libgl1`).
Zusätzlich nötig: FFmpeg mit `ffprobe` für Videoeingang und Crop-Harvest, und
Git LFS für Videos, Modellgewichte und Datenarchive (`git lfs pull`). Modelle
von Hugging Face werden beim ersten Lauf in den lokalen Cache geladen; Lizenzen
stehen in [THIRD_PARTY.md](../THIRD_PARTY.md).

Die Review-Anwendung und die meisten Review-Werkzeuge brauchen nur die
Python-Standardbibliothek. Skripte, die Modelle, Videos oder `racevision`
verwenden, laufen mit `.venv/bin/python`.

## Daten im Repository

| Ort | Inhalt | Versioniert |
|---|---|---|
| `crosslauf/`, `rollski/` | Aufnahmen der Entwicklungsquellen | Git LFS |
| `youtube/` | weitere Quellen; nur das Sayda-Video des BIB-Datensatzes ist in Git LFS | teilweise |
| `holdout-videos/` | Quellen der Holdout-Tests | nein; Identität und Prüfsummen in `artifacts/holdout-v1-sources.json` |
| `debug/` | Ausgaben von Läufen (Debugvideos, Beobachtungen, M3a) | nein |
| `artifacts/` | unveränderliche Archive mit Prüfsummen-Manifest (BIB-Datensatz, Holdout-Laufdaten, Review-Bilder, Experimente E0/E1) | Git LFS |
| `experiments/` | entpackte Arbeitskopien der Experimente E0/E1 (`artifacts/experiment-e0-v1.tar.zst`, `artifacts/experiment-e1-v2.tar.zst`); Quellvideos nur mit Prüfsumme in `artifacts/experiments-e0-e1-sources.json` | nein |
| `review/bib_runs/` | Trainingskonfiguration, Verlauf, Metriken und Checkpoint des BIB-Localizers | Checkpoint in Git LFS |
| `review/e2e_runs/` | End-to-End-Läufe: Track-Ansichten, Auswertungen, Sichtungen; Rohdaten (`*.jsonl`) als Archiv unter `artifacts/` | teilweise |
| `review/scenes/` | Szenen je Kamerastandort (Zonen, Linien) | ja |
| `review/*.json` | menschliche Urteile und Arbeitslisten | ja |

docTR ist eine optionale Abhängigkeit (`requirements-ocr.txt`) für den
Leser des Livedienstes; in der Entwicklungs-`.venv` ist es installiert. Die
Experimente von 2026-09-23 liefen noch in einer getrennten Umgebung
([OCR_PROBE_V1.md](OCR_PROBE_V1.md#aufbau)).

`*.jsonl` ist grundsätzlich von Git ausgeschlossen. Laufdaten, auf denen eine
Auswertung beruht, werden deshalb als Archiv unter `artifacts/` gesichert
(`review/archive_artifacts.py`, siehe [HOLDOUT_V1.md](HOLDOUT_V1.md)).

## Tests

Headless-Status (lokale HTTP-Testports nötig, ohne Kamerastream oder Modelle):

```bash
.venv/bin/python -B -m unittest -v racevision.test_operator_status
```

Prüft mehrere LAN-/VPN-Adressen, gesperrte bzw. Loopback-/Einzel-IP-Bindung,
abweichende API-/Review-Ports, gestoppte/deaktivierte/nicht erreichbare Dienste,
fremde Server auf einem erwarteten Port, fehlende Routen, Review-Prozessaufruf,
Konfigurationsvorrang, Zähler älterer APIs, Passwortmaskierung und CLI-Weitergabe.
Die HTTP-Probes werden durch einen echten lokalen Attrappenserver ergänzt.
`test_live_monitor.TestEffectiveMonitorStatus` sichert die im laufenden Dienst
gemeldeten Konfigurationsfelder und den Geltungsbereich der BIB-Zähler ab.

Kern (Pipeline, Tracking, Lifecycle, Rollen, M3, Verträge):

```bash
.venv/bin/python -B -m unittest racevision.test_tracking racevision.test_m2 \
  racevision.test_m21 racevision.test_m3a racevision.test_contracts racevision.test_context \
  racevision.test_bib_evidence racevision.test_bib_track racevision.test_scene \
  racevision.test_moments racevision.test_doctr_reader racevision.test_monitor racevision.test_field_baseline racevision.test_live racevision.test_live_check racevision.test_install
```

`test_live` prüft Konfiguration, Ereignis-Cursor, Zustand, Late Binding,
`BibFlow`, Bildübergabe, Monitoring, API und einen ganzen Lauf des
Livedienstes mit Attrappen für Quelle, Detektor und Leser (ohne ffmpeg und
Modelle). `test_live_check` prüft `race-vision check` (effektive
Konfiguration, maskierte Passwörter, Fehlermeldungen je Schlüssel), den
RTSP-`OPTIONS`-Test gegen lokale Attrappen, die CUDA-Sperre, die Exit-Codes
beim Start und die feste Detektor-Revision. `test_install` führt `install.sh`, `upgrade.sh` und
`uninstall.sh` in einem Staging-Präfix aus (ohne root, systemd und pip),
dazu die Python-Prüfung, den Abbruch beim venv-Bau und ob die torch-Pins der
Requirements zur `.venv` passen.

Zwei Fälle hängen von der Umgebung ab, nicht vom Code: Der
`feasibility_v1`-Test in `test_bib_evidence` scheitert, wenn der Checkpoint
nur als Git-LFS-Zeiger vorliegt (ohne `git lfs pull`), und
`test_live_check` erwartet einen Rechner **ohne** Dienstkonto `racevision` –
auf einem Rechner mit installiertem Dienst prüft `check` die Rechte dieses
Kontos und meldet das Testverzeichnis als nicht schreibbar.
Den realen Livebetrieb gegen MediaMTX beschreibt
[LIVE_TEST_V1.md](LIVE_TEST_V1.md).

Gezielter RTSP-Wiederanlauftest mit `ffmpeg`, `ffprobe` und MediaMTX ab 1.21.2
im `PATH` (bei fehlenden Programmen übersprungen):

```bash
.venv/bin/python -B -m unittest -v racevision.test_rtsp_reconnect
```

Startet eine isolierte MediaMTX-Instanz und einen synthetischen Publisher auf
lokalen Testports, ohne installierte Dienste zu verändern. Prüft fehlendes
`course-live` beim Dienststart, späteren Analysebeginn, Publisher-Abbruch,
TCP-Stillstand und MediaMTX-Neustart mit anschließender Wiederaufnahme im
selben Dienstprozess. Die API bleibt während des Wartens erreichbar; jede
Verbindung bekommt eine neue `run_id`. Detektor als Attrappe, kein OCR-Modell;
kein Qualitäts- oder Übernachttest. Dauer etwa ein bis zwei Minuten,
temporäre Dateien unter `debug/`. In einer Sandbox müssen lokale Testports
erlaubt sein. Die Unit wird zusätzlich durch `TestStartupExitCodes` in
`test_live_check` geprüft; der RTSP-Test startet selbst keine systemd-Unit.

Browsermonitor und HTTP-Bilder (keine Modelle; lokale Testports nötig):

Die Teilnehmer-Overlay-Ergänzung lässt sich außerdem ohne
Netzwerk, Kamera, lokalen Server oder zusätzliche Pakete mit Node prüfen:

```bash
node review/test_participant_overlay.cjs
```

Die Tests laden das echte Monitorskript in eine kleine DOM-/Timer-Attrappe.
Geprüft werden Einstellungen und Neuladen, Sofortabruf, Fünf-Minuten-Intervall,
Nachmeldungen/Änderungen/Löschungen, unbekannte BIBs, drei Sekunden Anzeige,
Abruffehler/Timeout/Erholung, Abbruch beim Ausschalten und Quellenwechsel,
Anfragededuplizierung sowie unveränderte Ereignisse und Historie. Der echte
Profilparser wird mit Beispielen der verifizierten RACE-RESULT-Struktur,
Umlauten, String-/Zahlen-BIBs, ungültigen Daten und widersprüchlichen Duplikaten
geprüft; ein Test verwendet ein weiteres Profil mit anderer Struktur.
Diese Tests ersetzen keine Prüfung des gerenderten Layouts in Chromium.
Den tatsächlichen API-/CORS-Befund beschreibt
[LIVE.md](LIVE.md#teilnehmer-overlay-im-browser).

Vorhandene HTTP-/Browserprüfungen:

Eine separate Browser-Testumgebung kann außerhalb des Repositorys installiert
werden (Node.js ab 20 vorausgesetzt; Ubuntu/Debian, `npm` gegebenenfalls mit
`sudo apt-get install npm` installieren):

```bash
mkdir -p "$HOME/.local/share/race-vision-browser"
npm install --prefix "$HOME/.local/share/race-vision-browser" --no-save @playwright/test@1.64.1
"$HOME/.local/share/race-vision-browser/node_modules/.bin/playwright" install --with-deps chromium
```

Damit lautet `PLAYWRIGHT_MODULE`:
`$HOME/.local/share/race-vision-browser/node_modules/@playwright/test`.
Es entstehen keine zusätzlichen Laufzeitabhängigkeiten des Monitors.

```bash
.venv/bin/python -B -m unittest -v racevision.test_live_monitor racevision.test_resources
# Mit der separaten oder einer anderen vorhandenen Playwright-Installation:
PLAYWRIGHT_MODULE=/pfad/zu/node_modules/@playwright/test \
  .venv/bin/python -B -m unittest -v racevision.test_live_monitor
```

Ohne `PLAYWRIGHT_MODULE` wird nur der Chromium-Test übersprungen. Dieser
prüft Warten ohne Quelle, Cursor-Pagination, späte Lesung nach Trackende,
Leader-Korrektur, Quellen-/API-Abbruch, alte Run-Bilder, Bildalter,
Wiederverbindung, Historienlücke, neue Epoche, Export und mobiles Layout.
Er verwendet API-Fixtures mit ausdrücklich synthetischen Beobachtungen;
kein Genauigkeitsnachweis. Screenshots und Export unter
`debug/browser-monitor/`. Der Chromium-Test rendert außerdem 1920 × 1080
und 1366 × 768 jeweils mit Bild und im Wartezustand bei 300 Historieneinträgen.
Er prüft Fenstergrenzen aller wesentlichen Bereiche und Werte, dauerhaft
sichtbare Quelladresse/Transport, 16:9-Geometrie und dass ausschließlich die
Historienliste scrollt. Nachweise: `desktop-<Breite>x<Höhe>-live.png`,
`desktop-<Breite>x<Höhe>-waiting.png` und `layout-results.json` in diesem
Verzeichnis. Der Teilnehmerteil prüft Ein-/Ausschalten, Sofortabruf, unbekannte
BIBs, Nachmeldungen, Weiterbetrieb bei API-Fehlern, drei Sekunden Anzeige,
Einstellungen nach Neuladen und das Fünf-Minuten-Intervall mittels Browseruhr.
Screenshots: `participant-overlay-1366.png` und `participant-overlay-390.png`.
Der bestehende JSON-Export wird vor und nach Aktivierung geprüft.
Die Python-Tests prüfen außerdem echte HTTP-Antworten,
die Trennung von Tracking-/BIB-Farben und dass ein Renderer sowohl
RTSP-Picture als auch JPEG liefert. Reale RTSP-Wiederaufnahme bleibt der
separate Test `test_rtsp_reconnect` oben. Zusätzliche Tests sichern den
HTTP-Zugriff während blockiertem Modellladen, Bereinigung nach Modellfehler,
Profilvorrang, maskierte IPv6-URLs und Standardport, letzte erfolgreiche
Verbindung, Auslastung vor dem ersten Lauf sowie CPU-Deltas, RSS,
Rechner-RAM und fehlende/ungeeignete Temperatursensoren ab.

Review-Anwendung und Review-Werkzeuge:

```bash
python3 review/test_server.py
python3 review/test_ground_truth.py
python3 review/test_bib_candidates.py
python3 review/test_localization_review.py
python3 review/test_holdout_review.py
python3 review/test_temporal_bib.py
python3 review/test_e2e_view.py
.venv/bin/python review/test_holdout_bib_gt.py    # braucht racevision
.venv/bin/python review/test_holdout_bib_eval.py  # braucht torch
.venv/bin/python review/test_track_decision.py  # braucht torch
.venv/bin/python review/test_annotation.py    # braucht NumPy
```

Die Server-Tests starten einen echten Server auf einem freien lokalen Port
und brauchen weder Netzwerk noch die realen Videos. Die Regression-Fixture
`racevision/fixtures/contracts.json` friert Kandidatenwerte, Reihenfolge,
Pixel-Hashes und Pipeline-Beobachtungen ein; was sie absichert, steht in
[PIPELINE.md](PIPELINE.md#verifikation).

Die Tests sind funktionale Regressionstests, keine Genauigkeits- oder
Geschwindigkeitsmessungen. Messungen stehen in
[BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md) und werden mit
`review/benchmark_stages.py` erzeugt.

## Review-Server in der Entwicklung

```bash
python3 review/server.py --host 127.0.0.1    # nur diese Maschine
python3 review/server.py                     # lauscht auf 0.0.0.0:8770
```

Ohne `--host` ist der Server im lokalen Netz erreichbar und hat keine
Authentifizierung. Adressen eines bestimmten Entwicklungsrechners sind
Beispiele, keine Produkteigenschaft. Einzelheiten:
[review/README.md](../review/README.md).

## Vor dem Abschluss einer Änderung

- passende Tests aus der Liste oben ausführen,
- `git diff --check` und `git status` prüfen,
- geändertes Verhalten an der zuständigen Dokumentationsstelle nachführen
  ([INDEX.md](INDEX.md)).

## Field-Baseline-Prüfung 2026-10-07

Neue Tests in `racevision.test_field_baseline`: Profilauswahl/Vorrang,
Quell-/Publish-URL und Ableitung, ungültige Profile/Rückkopplung, unveränderte
Erkennungseinstellungen, Statusfelder/Passwortmaskierung, kompakte echte
Zähler, kurze/lange Nummern an allen Bildrändern, benachbarte Panels,
kompakte Kopfzeile und Stop des Publishers.

Kurzer echter Smoke-Test aus dem Checkout mit `finish-live`, ausgewähltem
Profil `finish`, eigenem API-Port 8793 und Publish-Pfad
`racevision-field-smoke`: sechs analysierte Bilder, 30 publizierte Bilder,
keine Monitor-Drops/Restarts; SIGTERM, Exit-Code 0 nach insgesamt 41,28 s
inklusive Modellstart. Keine Videoaufzeichnung. Lokaler Nachweis:
`debug/field-smoke/result.json` und `service.log` (nicht versionierte
Diagnosedaten). Kein Langtest, kein Qualitätsbenchmark, keine Änderung am
installierten Dienst. Smoke-Stand war Version 0.1.2, Commit 18db6cb mit
lokalen Änderungen; kein Release. Die abschließende Verkleinerung der
Metadatenzeile wurde anschließend durch Renderer-/Integrationstests geprüft.

Der direkte Lauf von Monitor/Live/Check hatte einen Fehler aufgrund des
vorhandenen Kontos `racevision` und des unzugänglichen temporären Testordners
(siehe bekannte Einschränkung oben). Derselbe Testsatz plus neue Tests
besteht mit einer ausschließlich im Testlauf gesetzten Attrappe
`live_check._service_account -> None`. Der produktive Rechtecheck bleibt
unverändert; keine Berechtigungen wurden für den Test gelockert.

## Wettkampfmonitor-Prüfung 2026-10-07

53 Tests aus `test_monitor`, `test_field_baseline`, `test_live` und
`test_live_check` bestanden; derselbe dokumentierte `_service_account`-Mock
für den umgebungsabhängigen Rechtecheck wie oben. Neue Fälle prüfen
halbtransparente Hintergründe einschließlich vollständig transparent/deckend,
OCR-Zähler auch bei winzigen Boxen, alle Bildränder, dichte/überlappende Boxen,
keine Lesung/unresolved/plausible, 40-s-Track, Lifecycle-Trennung,
erste Plausibilität aus Timeline statt letzter `bib.known_at`, Normal-/Detailmodus
und ungültige Transparenz-/Schriftgrößenwerte. Kein Langtest.

Echter kurzer RTSP-Smoke-Test: Run `20261007T112254-9d40d9`, Quelle
`finish-live`, separates Monitoring `racevision-monitor-smoke` und API-Port
8793; 15 analysierte und 81 publizierte Bilder, keine Monitor-Drops/Restarts,
SIGTERM und Exit-Code 0, 22,93 s einschließlich Start/Stop. Beispielbilder
`debug/monitor-usability-smoke-20261007/normal.png` und `details.png` sind
nachträgliche Renderings **desselben letzten tatsächlich analysierten Frames
mit den tatsächlich übergebenen Trackdaten**, keine erfundenen BIBs. Die
Detailansicht wurde aus diesem Snapshot gerendert; der kurze Publish-Test
nutzte die Normalansicht. `snapshot.json`, `result.json`, `service.log` und
`images.manifest.json` sichern Kontext/Prüfsummen lokal, nicht versioniert.
Die abschließende Priorisierung der ersten Plausibilität wurde durch Tests
verifiziert; die Beispielbilder enthalten noch keine plausible BIB. Keine fortlaufende
Rohvideoaufzeichnung; keine historischen Testdaten geändert.

Die Bilder zeigen die Lesbarkeit des Monitors, nicht einen Qualitätsnachweis
für BIB/Tracking. Dichte Diagnosepanels können sich weiter überdecken.
Erkennungsalgorithmen, CapturePolicy, Scheduler und Evidenz wurden bei diesem
Auftrag nicht verändert; Profile und Dienstinstallation ebenfalls nicht.
