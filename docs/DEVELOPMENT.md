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

Kern (Pipeline, Tracking, Lifecycle, Rollen, M3, Verträge):

```bash
.venv/bin/python -B -m unittest racevision.test_tracking racevision.test_m2 \
  racevision.test_m21 racevision.test_m3a racevision.test_contracts racevision.test_context \
  racevision.test_bib_evidence racevision.test_bib_track racevision.test_scene \
  racevision.test_moments racevision.test_monitor racevision.test_live racevision.test_live_check racevision.test_install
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
