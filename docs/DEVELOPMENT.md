# Entwicklung

Entwicklungsumgebung, Datenablage und Prüfwege. Was die Stufen fachlich tun,
steht in den Fachdokumenten ([Übersicht](INDEX.md)).

## Lokaler Entwicklungsrechner: Arbeitskopien, Daten und Dienst

Beispiel des bestehenden Entwicklungsrechners (`m75qgen5dev`), Stand
2026-10-30. Pfade sind lokale Konvention, keine Produkteigenschaft.

| Frage | Antwort |
|---|---|
| Quellcode | `~/race-vision`, einziger regulärer Checkout, Branch `main`. `/opt/race-vision` ist die produktive Installation (`race-vision.service`), kein Entwicklungscheckout; dort nichts ändern. |
| Parallele Arbeit | nur temporäre Worktrees, siehe unten. `git worktree list` zeigt alle aktuell benötigten Arbeitskopien; weitere Klone gibt es nicht. |
| Forschungsdaten | `~/race-vision-data/`, außerhalb des Repositorys, siehe Tabelle unten. Skripte lesen `RACE_VISION_DATA` (Standard `~/race-vision-data`). |
| Entwicklungsinstanz | aus `~/race-vision`: `HF_HUB_OFFLINE=1 DOCTR_CACHE_DIR=~/race-vision-data/live-v2/cache/doctr .venv/bin/python -m racevision.live run --paused --config ~/race-vision-data/dev/development.yml`, GUI `http://127.0.0.1:8781/monitor`. Diese Datei ist die einzige lokale Entwicklungskonfiguration; Laufdaten in `~/race-vision-data/dev/storage/`, Log und PID in `~/race-vision-data/dev/`. Die docTR-Gewichte stammen aus dem gepinnten live-v2-Cache, Hugging-Face-Modelle aus dem Standardcache. |
| Tests | [Datenunabhängige Prüfungen](#datenunabhängige-prüfungen) und [Tests](#tests); Linda-Bedienprobe `review/test_unified_real.cjs` nutzt `linda/videos`. |
| Offene Arbeiten | offene [Issues](https://github.com/richtertoralf/race-vision/issues) und [Pull Requests](https://github.com/richtertoralf/race-vision/pulls) auf GitHub, fachliche Einordnung in [ENTWICKLUNGSSTAND](ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme). Lokal gibt es keine ungesicherten Entwicklungsstände außerhalb dieser Liste. |

**Worktrees:** Neue Aufgaben im bestehenden Repository bearbeiten. Nur bei
paralleler Arbeit einen temporären Worktree neben dem Repository anlegen und
nach Merge oder anderweitiger Sicherung wieder entfernen:

```bash
cd ~/race-vision && git fetch origin
git worktree add ../race-vision-wt-<thema> -b <branch> origin/main
ln -s ../race-vision/.venv ../race-vision-wt-<thema>/.venv   # gemeinsame Abhängigkeiten; Tests dort mit .venv/bin/python …
git worktree remove ../race-vision-wt-<thema>   # nach Merge bzw. Push
git worktree prune
```

Keine dauerhaften Klone oder Verzeichnisse je Issue oder Experiment im
Home-Verzeichnis. Ergebnisse gehören nach [EXPERIMENT_POLICY](EXPERIMENT_POLICY.md)
ins Repository oder als Archiv nach Git LFS; große Originaldaten nach
`~/race-vision-data/`.

**Datenablage `~/race-vision-data/`** (bis 2026-10-30 einzelne Ordner im
Home-Verzeichnis; ältere Berichte und Manifeste nennen noch die alten Pfade,
Inhalte sind unverändert und über SHA-256 prüfbar):

| Ordner | Inhalt | Früherer Pfad |
|---|---|---|
| `linda/videos/` | 37 Linda-Originalvideos (`start-live`, `course-live`, `finish-live`, `master-program`), nur lokal | `~/race-vision-linda-videos/` |
| `linda/auswertung/`, `linda/*.json`, `linda/*.tar.gz` | Teilnehmerabgleich vom 25.10., API-Beobachtungen, gesicherte Laufdateien | `~/linda-auswertung/`, `~/race-vision-beobachtungen.json` |
| `live-v2/` | Livetest v2: native Aufnahmen, Ground Truth, Läufe, Renderings ([LIVE_TEST_V2](LIVE_TEST_V2.md)) | `~/race-vision-live-v2/` |
| `biathlon-20261006/` | Biathlon P0–P2: 53 native MKVs, Laufdaten, Forensik | `~/race-vision-biathlon-20261006/` |
| `ski-start-20261006/` | Ski-Start-Test: native Aufnahmen, OCR-Review | `~/race-vision-ski-start-20261006/` |
| `e0/`, `e1/` | Experimente E0/E1: Material, Ground Truth, Auswertung | `~/race-vision-e0/`, `~/race-vision-e1/` |
| `bib-dataset-v1/` | 240 Crops des BIB-Datensatzes, Standard-Bildwurzel von `review/bib_train.py`, `bib_eval.py`, `bib_dataset.py`; aus `artifacts/bib-dataset-v1.tar.zst` entpackt (siehe [BIB_DATASET](BIB_DATASET.md#archiv-und-reproduzierbarkeit)) | `~/race-vision-m3a/debug/m3a-candidates/` |
| `live-test-0.1.2/` | Lauf- und Systemprotokolle des Livetests 0.1.2 | `~/20260927T215138-118a3a/`, `~/lt-0.1.2/` |
| `linda/recherche-20261025/` | Recherche zu externen BIB-/OCR-Projekten (READMEs, Lizenzen, Modellangaben) | `~/race-vision-linda-recherche/` |
| `linda/benchmark-pr50/` | Offline-Benchmarkläufe zu PR #50 (Plausibilitätsregeln) | `debug/` im Worktree `~/race-vision-linda-benchmark/` |
| `linda/combined-pipeline-pr57/` | Eingaben, Replays und Screening der kombinierten BIB-Meldungen zu PR #57 | `debug/` im Worktree `~/race-vision-linda-gesamttest/` |
| `live-v2/checkout-experiments/` | Patches, Preview-Fix und Statusdateien des Livetests v2, nicht versioniert | `~/race-vision/experiments/live-v2/` |
| `field-0.1.3-20261007/` | Feldtest- und Release-Nachweise 0.1.3 (Readiness, Smoke-Tests, v7-Regression) | `~/race-vision/debug/` |
| `participant-overlay-0.1.4/` | Browser-Screenshots und Beobachtungen zum Teilnehmer-Overlay (PR #71) | `debug/` in `~/race-vision-overlay-0.1.4/` |
| `dev/` | `development.yml` und Laufdaten der Entwicklungsinstanz; `development-before-20261030.yml` und `server-20261029.log` aus der alten Einrichtung | `~/race-vision-region-workbench/` |

Die Originalvideos liegen nur hier und nicht auf GitHub; ein unabhängiges
Backup besteht nicht. Was zusätzlich als LFS-Archiv gesichert ist, steht im
[Quelleninventar](../artifacts/experiment-audit-20261025/local-source-inventory.json).
Feldtestdaten Linda und Mittweida (LFS-Archive, Videoquellenliste, Zeitbezug,
Wiederherstellung auf anderen Rechnern): [FELDTESTDATEN](FELDTESTDATEN.md).

## Neuer Linux-Entwicklungsrechner: konkreter Einstieg

Am29.10.2026 nach PR64 mit frischem GitHub-main-Clone geprüft:
**369 Regressionstests,15 gespeicherte v3-Zustände und tatsächlicher Dateidienst
mit neu geladenen Modellen erfolgreich**. Isolation, Paket-/Gewichtshashes,
Fehlversuche und Grenzen stehen im
[Übergabenachweis](../review/manual_linda_status/20261028/fresh-clone/README.md).

Voraussetzungen: Linux x86_64, Python3.12–3.14, mehrere GB freier Speicher für
CPU-Pakete/Modelle, Zugriff auf das private Repository sowie Internet beim
Erstaufbau. Die Anwendung benötigt für Dateiquellen keinen lokalen MediaMTX-
oder systemd-Dienst. Keine Installation nach `/opt`/`/etc` für Entwicklung nötig.
Auf Ubuntu24.04/26.04 (Systempakete nur installieren, wenn fehlend):

```bash
sudo apt-get update
sudo apt-get install -y git git-lfs python3 python3-venv ffmpeg \
  ca-certificates fonts-dejavu-core libgl1 libglib2.0-0t64
# HTTPS-Zugriff auf das private Repo vorher über eigenen GitHub-Zugang einrichten.
# Keine automatischen Downloads historischer Videos/Experimente:
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/richtertoralf/race-vision.git
cd race-vision
git lfs install --local --skip-smudge
python3 -m venv .venv
export PYTHONNOUSERSITE=1
unset PYTHONPATH
.venv/bin/python -m pip --isolated install --index-url https://download.pytorch.org/whl/cpu \
  $(grep -hoE '^torch(vision)?==[^ ]+' requirements.txt requirements-ocr.txt)
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple \
  -r requirements.txt -r requirements-ocr.txt
.venv/bin/python -m pip check
```

Die direkten Python-Versionen sind gepinnt. Transitive Abhängigkeiten werden vom
Resolver ergänzt; das konkrete `pip freeze` des Übergabetests wird mitgesichert.
Kein Anspruch auf bitidentischen Resolverstand für beliebig spätere Installation.
Nicht die `.venv` eines anderen Worktrees verlinken. Systempython plus dieses
venv genügen; `pip install -e .` ist nicht erforderlich (Start aus Repositorywurzel).

### Datenunabhängige Prüfungen

```bash
.venv/bin/python -B -m unittest \
  racevision.test_tracking racevision.test_m2 racevision.test_m21 racevision.test_m3a \
  racevision.test_contracts racevision.test_context racevision.test_bib_evidence.TestContracts \
  racevision.test_bib_track racevision.test_scene racevision.test_moments \
  racevision.test_doctr_reader racevision.test_monitor racevision.test_field_baseline \
  racevision.test_live racevision.test_live_check racevision.test_install \
  racevision.test_live_monitor racevision.test_resources racevision.test_operator_status \
  racevision.test_capture_regions racevision.test_workbench racevision.test_unified_session \
  racevision.test_media racevision.test_capture_logic
PYTHONPATH=. .venv/bin/python review/manual_linda_status/20261028/verify_aggregation.py
```

Diese Auswahl verlangt keine Linda-Dateien, Personendetektor-/OCR-Gewichte oder
historischen LFS-Checkpoints. FFmpeg, freie lokale Testports und die installierten
Python-Pakete werden benötigt. `test_capture_logic` prüft die reinen Funktionen
der Erfassungsseiten mit Node (`node --test`, ohne npm-Pakete) und wird ohne Node
übersprungen. Browserfälle werden ohne Playwright ausdrücklich
übersprungen, übrige GUI/API-/Dateiquellentests laufen. **Nicht blind `discover`
nach einem Clone ohne LFS ausführen:** `test_bib_evidence.TestRtDetrLocalizer`
prüft derzeit nur Dateiexistenz, erkennt einen LFS-Zeiger nicht; dafür muss der
optionale `review/bib_runs/feasibility_v1/best/model.safetensors` geladen sein.
Der positive Rechte-Fixture-Test wurde in#62 korrigiert; ein vorhandenes
Dienstkonto erfordert keine produktiven Rechteänderungen oder Test-Mocks mehr.

Optionale echte Browserregression (Node≥20 und npm; eigener Browserdownload):

```bash
npm install --prefix debug/dev/browser --no-audit --no-fund @playwright/test@1.64.1
export PLAYWRIGHT_BROWSERS_PATH="$PWD/debug/dev/browser-cache"
debug/dev/browser/node_modules/.bin/playwright install chromium
# Auf einem frischen minimalen System ggf. Playwright-Systembibliotheken installieren:
# sudo debug/dev/browser/node_modules/.bin/playwright install-deps chromium
export PLAYWRIGHT_MODULE="$PWD/debug/dev/browser/node_modules/@playwright/test"
.venv/bin/python -B -m unittest racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session
```

### Entwicklungsdienst mit eigener lokaler Quelle starten

Caches und Daten werden ausschließlich im neuen Checkout angelegt. Downloads
gehen zu Hugging Face und Mindee, nicht zu einem alten Entwicklungsrechner:

```bash
export HF_HOME="$PWD/debug/dev/cache/huggingface"
export DOCTR_CACHE_DIR="$PWD/debug/dev/cache/doctr"
export TORCH_HOME="$PWD/debug/dev/cache/torch"
mkdir -p debug/dev/videos
ffmpeg -v error -f lavfi -i testsrc2=size=640x360:rate=10 -t 12 \
  -c:v libx264 -pix_fmt yuv420p debug/dev/videos/test.mp4
.venv/bin/python - <<'PYCFG'
from pathlib import Path
import yaml
root = Path('debug/dev').resolve()
config = {
    'source': {'id': 'development', 'url': 'rtsp://127.0.0.1:8554/not-used'},
    'analysis': {'device': 'cpu', 'threads': 2, 'max_rate_hz': 4},
    'api': {'listen': '127.0.0.1', 'port': 18782},
    'storage': {'dir': str(root/'data')},
    'workbench': {'video_root': str(root/'videos')},
    'monitoring': {'enabled': False}, 'bib': {'extractor': 'doctr'},
}
(root/'development.yml').write_text(yaml.safe_dump(config))
PYCFG
.venv/bin/python -m racevision.live run --paused --config debug/dev/development.yml
```

`http://127.0.0.1:18782/monitor` öffnen, Videodatei`test.mp4` wählen, **Quelle
öffnen**, **Test – keine Weitergabe**, **Erfassung starten**. Alternativ eigene
lokale Datei im freigegebenen Ordner; keine private Linda-Datei erforderlich.
Bei belegtem Port eigenen Port wählen. Der RTSP-Platzhalter wird wegen`--paused`
nicht benötigt. Modellstart kann dauern; API/GUI sind bereits dabei erreichbar.
Das synthetische Video prüft Empfang/Analyse/Bedienung, nicht BIB-Genauigkeit.
Mit Strg+C nur diesen Vordergrundprozess beenden; keine Systemdienste steuern.

**Modelle:** Standard-RT-DETRv2 von`PekingU/rtdetr_v2_r18vd`, Revision
`5650961749fa93567c0d46fc7f43ea4f9e914107` (`racevision/detection.py`). OCR:
`python-doctr==1.1.0`, Field-Leser`db_mobilenet_v3_large`+`parseq`; die konkreten
Gewichts-URLs stehen in den Modellkonfigurationen dieses gepinnten Pakets,
Download von`doctr-static.mindee.com`. Bezugsquellen/Lizenzgrenzen:[THIRD_PARTY](../THIRD_PARTY.md).
SigLIP-Rollenmodell, Runner-ONNX und experimentelle BIB-Localizer sind **keine**
Voraussetzung des normalen Live-/Dateidienstes. Erfolgreich geladene Gewichte
und Hashes werden im Übergabenachweis protokolliert. Ohne Internet und ohne
bereitgestellten Modellcache ist nur die datenunabhängige Test-/Dokumentations-
arbeit möglich; der Dienst braucht dann explizit extern bereitgestellte Gewichte.

### Welche Untersuchungen brauchen externe Daten?

| Ohne private Linda-Daten | Zusätzliche Voraussetzungen |
|---|---|
| Obige Kern-/API-/Browserregressionen, synthetische Dateiquelle | öffentlich beziehbare Pakete/Browser/Modelle entsprechend Testumfang |
|15 gespeicherte v3-Zustände, dokumentierte409-Korrektur und Richtungswinkel prüfen | kuratierte kleine JSON-Dateien im Repository, keine Videos |
| Telemetrie-Ableitung vollständig wiederholen | ursprüngliche Run-JSONL-Dateien gemäß `input-manifest.json` |
| Visuelle Richtigkeit/Personenzuordnung und neue Linda-Inferenz prüfen | private Originalvideos, ggf. gespeicherte Bild-/Trackdaten; Pfade/Hashes im Nachweis, nicht aus Git automatisch verfügbar |
| Historische Modelle/Benchmarks | jeweilige dokumentierte LFS-Archive gezielt laden; keine Voraussetzung für normale GUI-Weiterentwicklung |

Der[Übergabenachweis](../review/manual_linda_status/20261028/README.md) trennt
veröffentlichte technische Reproduktion von nur lokal erhaltenen privaten Daten.
Absolute Pfade in historischen Review-Skripten sind Szenarioeingaben, keine
notwendigen Laufzeitpfade. Insbesondere`review/test_unified_real.cjs` ist eine
lokale Linda-Bedienprobe und nicht Bestandteil des obigen portablen Testsatzes.
Ihr RTSP-Teil erwartet zusätzlich einen lokalen Stream unter
`rtsp://127.0.0.1:18554/linda-test`; ohne ihn endet sie nach dem Dateiteil.

## Bestehende Entwicklungs- und Produktivdienste

Vor Arbeiten laufende Prozesse, deren Arbeitsverzeichnis/Konfigurationspfad,
Quellen und Erfassungszustand prüfen; ein Checkout-HEAD ist kein Nachweis des
bereits geladenen Python-Codes. Konkrete datierte Entwicklungs-/Produktivinstanzen
stehen in der[Bestandsaufnahme](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md#1-github-checkout-und-laufender-dienst).
Bestehende Erfassungen nicht ungefragt stoppen, umstellen oder für Tests verwenden.
Auch statische GUI-Dateien aus einem laufenden Checkout können sofort wirksam
werden. Produktivdienst nicht aus einem Dokumentationsmerge automatisch upgraden.

Für die nächste Stabilisierung zuerst vorhandene[technische Linda-Belege](../review/manual_linda_status/20261028/README.md)
und Regressionen verwenden. Der dortige v3-Nachweis funktioniert ohne Videos oder
Modelle; Unit-/Browserprüfungen unten bleiben maßgeblich. Rohvideos, Bilder und
bestehende Run-Dateien nicht durch einen neuen Testlauf ersetzen.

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

Verbindliche Sicherungs-/Abschlussregeln stehen ausschließlich in
[EXPERIMENT_POLICY.md](EXPERIMENT_POLICY.md). Dieser Abschnitt beschreibt die
vorhandenen Ablageorte und Werkzeuge.

Für reine Quell-/Metadaten-Snapshots rohe Git-Blobs lesen oder LFS-Smudge
ausdrücklich deaktivieren (`GIT_LFS_SKIP_SMUDGE=1`). Auch `git archive` kann
in der vorhandenen Git-/LFS-Umgebung unerwartet Nutzdaten nachladen. Ein
Quell-Snapshot mit LFS-Zeigern enthält nicht automatisch die referenzierten
Video-/Modellbytes.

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
der historische Rechte-Fixture-Fehler in `test_live_check` wurde inzwischen
in PR#62 behoben (temporäres Testverzeichnis explizit schreibbar); die unten
beschriebenen alten Mock-Workarounds sind keine aktuelle Einrichtungsvoraussetzung.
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

```bash
.venv/bin/python -B -m unittest -v racevision.test_live_monitor racevision.test_resources
# Optional mit einer bereits vorhandenen Playwright-Installation, ohne Neuinstallation:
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
Verzeichnis. Die Python-Tests prüfen außerdem echte HTTP-Antworten,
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
python3 review/test_localization_review.py
python3 review/test_holdout_review.py
python3 review/test_temporal_bib.py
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
