# Race Vision

[![Version 0.1.4](https://img.shields.io/badge/version-0.1.4-blue)](VERSION)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue?style=flat-square)](LICENSE)
![Computer Vision](https://img.shields.io/badge/Computer_Vision-526EAF?style=flat-square)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)
![Transformers](https://img.shields.io/badge/Hugging_Face-Transformers-FFD21E?style=flat-square)
![docTR](https://img.shields.io/badge/OCR-docTR-00897B?style=flat-square)

**Race Vision erkennt in Videos von Ausdauerwettkämpfen Sportler und ihre
Startnummern** – derzeit für Crosslauf und Rollski. Daraus entstehen
zeitgestempelte Beobachtungen: welche Startnummer (BIB) wann und wo im Bild zu
sehen war, mit den zugehörigen Erkennungswerten. Andere Anwendungen rufen diese
Beobachtungen über eine REST-API ab.

**Status:** In Entwicklung – als Dienst installierbar; Personenerkennung,
Tracking und Livebetrieb sind implementiert, das Lesen der Startnummern ist
experimentell ([Entwicklungsstand](docs/ENTWICKLUNGSSTAND.md)).

**Kurzanleitung:** [Race Vision bedienen](docs/BEDIENUNG.md) führt von der
Installation über den Monitor am Wettkampftag bis zur Datensicherung.

## Was Race Vision heute kann

- **Personen erkennen und verfolgen:** Personendetektion und Tracking durch das
  Video, mit Rolleneinschätzung aus der Bewegung, optional zusätzlich per
  Bildmodell.
- **Startnummern suchen und lesen:** geeignete Originalbilder je Person sichern,
  die Startnummernfläche finden und die Nummer lesen; die Lesung wird der
  Person zugeordnet und je Track mit Wissensstand geführt.
- **Live auswerten:** Ein Dienst analysiert einen laufenden RTSP-Stream (etwa
  von MediaMTX) dauerhaft und gibt Ereignisse und Zustand über eine REST-API
  und einen Monitoring-Stream aus ([Livebetrieb](docs/LIVE.md), [API](docs/API.md)).
- **Im Browser beobachten:** Die Ansicht `/monitor` zeigt analysiertes Bild,
  Startnummern-Historie mit nachvollziehbaren Korrekturen, Auslastung und die
  wirksame Konfiguration; für Live- und Dateiquellen mit Erfassungsbereichen.
- **Offline analysieren:** Videos auswerten, Beobachtungen als JSONL, Debugvideo
  und eine Review-Anwendung zum Sichten und Annotieren.

Für den betreuten Field-Betrieb stehen optionale Streamprofile
`start`/`course01`/`finish` und die kompakte Monitoransicht zur Verfügung.
Konfiguration, Start/Stop und Grenzen:
[Field-Baseline](docs/INSTALLATION.md#field-baseline-eine-quelle-beobachten).
Streamprofile ändern keine Erkennungsregeln; die Rohaufzeichnung übernimmt LPE/MediaMTX.

**ML-Modelle und Technologien:** RT-DETRv2 erkennt Personen über PyTorch und Hugging Face Transformers; ein eigener ByteTrack-basierter Tracker verfolgt sie durch das Video. Der docTR-basierte Leser liest Startnummern, während SigLIP2 optional die visuelle Rolleneinschätzung ergänzt. Die Modellinferenz läuft derzeit auf der CPU. Details zu Modellen und Lizenzen: [THIRD_PARTY.md](THIRD_PARTY.md).

Nicht implementiert: mehrere Quellen oder Worker, Push-Transport,

## Grenzen der Startnummernerkennung

- Eine als `plausible` gemeldete Nummer bestätigt eine Modellregel, nicht ihre
  Richtigkeit. Race Vision ist nicht freigegeben für ungeprüfte
  Teilnehmeridentität, Ergebnisentscheidungen oder die automatische Korrektur
  von Zeitnehmerdaten ([Field Baseline 0.1.3](docs/FIELD_BASELINE_0_1_3.md)).
- Falsche Teillesungen und ausgelassene brauchbare Bilder sind belegt
  ([Livetest v2](docs/LIVE_TEST_V2.md),
  [Linda-Bestandsaufnahme](docs/LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md)).
  Eine globale Erkennungsquote gibt es nicht.
- Belegte Einsatzfälle und Grenzen je Sport- und Kamerasituation:
  [Capability Matrix](docs/RACE_VISION_CAPABILITY_MATRIX.md).

## Verantwortung

Race Vision liefert Beobachtungen. Es entscheidet **nicht** über
Teilnehmerauflösung, Ergebnisse, Platzierungen, Finisher,
Produktionsentscheidungen, Grafikeinblendungen oder consumer-spezifische
Confidence-Grenzen. Startlistenabgleich und Produktionslogik gehören zu den
Consumern (etwa GFX Engine oder Live Production Engine), nicht zum Kern.

## Verarbeitungsebenen

```text
Video → Personen → Tracks → Athleten → BIB-Kandidaten / gesicherte Momente
      → BIB-Extraktion → Zuordnung → Track-Evidenz → Beobachtungen
```

| Ebene | Stand |
|---|---|
| **Person** – Personendetektion mit RT-DETRv2 | implementiert |
| **Track** – Tracking mit ByteTrack/Kalman und technischem Lifecycle `provisional`/`confirmed` | implementiert |
| **Athlete / Role Assessment** – Rolle aus Bewegung, optional zusätzlich Bildmodell SigLIP2 | implementiert; `unknown` ist ein gültiges Ergebnis |
| **BIB Candidate** (M3) – Auswahl weniger Originalbilder je Track, Export unskalierter Crops | implementiert |
| **Gesicherte Momente, Scheduler** – Bildausschnitte je Track sichern, Auswertung nach Priorität einteilen | implementiert, offline und im Livedienst |
| **BIB-Extraktion** – Startnummernfläche finden (`feasibility_v1`) und Nummer lesen | Ergebnistypen und Localizer-Adapter implementiert; Lesen mit docTR als experimentellem, optionalem Leser (im Livedienst) |
| **Zuordnung, Track-Evidenz** – Lesung einer Person zuordnen, Nummer je Track mit Wissenszeit | implementiert, offline und im Livedienst |
| **Observation** – Ausgabe | Personenbeobachtungen als JSONL; Offline-Track-Ansicht `bib_tracks`; live: REST-API v1 mit Ereignissen und Zustand ([docs/API.md](docs/API.md)) und Monitoring-Stream |

`confirmed` ist ein technischer Tracking-Zustand: Die Spur ist stabil. Er
bestätigt weder einen Athleten noch eine Startnummer. Ebenso ist eine
automatische Rolle keine bestätigte Wettkampfteilnahme und ein BIB-Kandidat
keine gelesene Nummer. Rolle, Lifecycle und Kandidatenauswahl verteilen
Rechenaufwand; ob eine Beobachtung verwendbar ist, entscheidet der Consumer.

Der geplante Beobachtungsvertrag – Live-Beobachtungen, aktueller
Track-Zustand, abgeschlossene Zusammenfassung – und die bereits vorhandenen
Felder für Zeit, Quelle und Position stehen in
[docs/PIPELINE.md](docs/PIPELINE.md).

Die belegten Einsatzfälle und derzeitigen Produktgrenzen stehen in der
[Capability Matrix, Stand 2026-10-07](docs/RACE_VISION_CAPABILITY_MATRIX.md).
Sie trennt brauchbare betreute Anwendung, technische Livefähigkeit und
noch unzureichend geprüfte Sport-/Kamerasituationen.

## Kamera-Baseline

Entwicklungsbasis ist eine **statische Kamera** mit direkter Sicht auf die
Athleten. Bewegte Produktionskameras, PTZ und Kamerabewegungskompensation
sind ein eigenes, späteres Thema (Issue
[#1](https://github.com/richtertoralf/race-vision/issues/1)).

## Race Vision als Dienst betreiben

Normaler Weg auf einem eigenen Race-Vision-Rechner (Ubuntu 26.04, Python 3.14; Details,
Pfade und Konfiguration: [docs/INSTALLATION.md](docs/INSTALLATION.md)):

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/richtertoralf/race-vision.git
cd race-vision
sudo ./install.sh

sudo editor /etc/race-vision/race-vision.yml   # Quelle, Monitoring-Ziel eintragen
sudo race-vision check                         # Konfiguration prüfen (wie nginx -t)
sudo systemctl enable --now race-vision        # einmal aktivieren: startet ab jetzt auch beim Booten
systemctl status race-vision
race-vision --status                          # Quelle, Betrieb und geprüfte Browser-URLs im LAN/VPN
journalctl -u race-vision -f

curl http://127.0.0.1:8780/api/v1/status
```

Also: installieren → Konfiguration anpassen → prüfen → Dienst einmal
aktivieren. Nach späteren Änderungen: [Konfiguration](#konfiguration).

### Aktualisieren und entfernen

| Befehl | Zweck |
|---|---|
| `race-vision --version` | installierte Version, Commit, Branch und Herkunft |
| `race-vision --status` | Quelle, Dienstzustand und geprüfte Browser-URLs |
| `sudo race-vision --upgrade` | auf den neuesten Stand des installierten Branches aktualisieren; `--source PFAD` aus einem Checkout |
| `sudo race-vision --uninstall` | Programm entfernen; Konfiguration und Laufdaten bleiben |
| `sudo race-vision --uninstall --purge` | zusätzlich Konfiguration, Laufdaten, Modell-Caches und Dienstkonto entfernen |

Ablageorte: `/opt/race-vision` (Programm), `/etc/race-vision` (Betreiberkonfiguration),
`/var/lib/race-vision` (Laufdaten und Modell-Caches). Details:
[Installation und Betrieb](docs/INSTALLATION.md).

## Konfiguration

| Ort | Inhalt | Geändert von |
|---|---|---|
| `/etc/race-vision/race-vision.yml` | Quelle bzw. Streamprofile, Monitoring-Stream, Analyse, API, Laufdatenverzeichnis | Betreiber im Editor |
| `/var/lib/race-vision/workbench/` | Erfassungsbereiche | Weboberfläche `/monitor` |

Nach jeder Änderung an der Datei: `sudo race-vision check` (zeigt die
wirksame Konfiguration; 0 gültig, 1 Fehler), dann
`sudo systemctl restart race-vision`. Race Vision liest die Datei nur beim
Start; es gibt keine Dateiwache. Erfassungsbereiche wirken sofort. Upgrade und
`--uninstall` lassen die Datei unverändert, `--purge` entfernt sie. Die API
und die Weboberfläche haben keine Anmeldung. Alle Einstellungen, Prioritäten,
Wirksamkeit und Rechte: [Konfiguration](docs/INSTALLATION.md#konfiguration).

## Entwicklung im Checkout (Quickstart)

Die folgenden Wege sind Entwicklungs- und Versuchsbetrieb aus dem Checkout,
kein Produktionsbetrieb.

Umgebung anlegen (FFmpeg muss installiert sein):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Ein Video analysieren:

```bash
.venv/bin/python -m racevision \
  --input pfad/zum/video.mp4 \
  --start 0 --duration 30 \
  --output debug/lauf.mp4
```

Das schreibt ein Debugvideo sowie `debug/lauf.jsonl` (Beobachtungen) und
`debug/lauf.tracks.jsonl` (Track-Zusammenfassungen). `--roles visual`
ergänzt die Rolleneinschätzung um das Bildmodell.

BIB-Kandidaten aus diesem Lauf auswählen und ausschneiden:

```bash
.venv/bin/python -m racevision.m3a \
  --scene lauf \
  --video pfad/zum/video.mp4 \
  --observations debug/lauf.jsonl \
  --summaries debug/lauf.tracks.jsonl \
  --out debug/m3a-candidates
```

Livedienst zum Entwickeln direkt aus dem Checkout gegen einen RTSP-Stream
starten (Konfiguration: Kopie von `config/race-vision.yml` anpassen; für den
Betrieb den Dienst oben verwenden):

```bash
.venv/bin/pip install -r requirements-ocr.txt   # Leser (optional)
./race-vision check --config meine.yml
./race-vision run --config meine.yml
curl -s http://127.0.0.1:8780/api/v1/status
```

Review-Anwendung lokal starten und unter `http://127.0.0.1:8770` öffnen:

```bash
python3 review/server.py --host 127.0.0.1
```

Umgebung, Tests und Datenablage: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Weiterführende Dokumentation

[docs/INDEX.md](docs/INDEX.md) nennt für jedes Thema das zuständige Dokument.
Die wichtigsten:

- [Bedienungsanleitung: Einrichtung, Monitor, Datensicherung](docs/BEDIENUNG.md)
- [Pipeline-Verträge und Datenfluss](docs/PIPELINE.md)
- [Aktuelle Bewertung und vollständiges Untersuchungsregister](docs/ENTWICKLUNGSSTAND.md)
- [Bisherige Bewertungen und Versionsstände](docs/BISHERIGE_BEWERTUNGEN.md)
- [Live Pipeline v1](docs/LIVE.md), [API](docs/API.md), [Installation und Betrieb](docs/INSTALLATION.md)
- [Track Lifecycle](docs/TRACK_LIFECYCLE.md)
- [BIB-Kandidaten (M3)](docs/BIB_CANDIDATES.md)
- [BIB-Box-Annotation und Datensatz](docs/BIB_DATASET.md)
- [BIB Localization](docs/BIB_LOCALIZATION.md)
- [BIB-Architektur: Extraktion, Zuordnung, Track-Evidenz, Scheduler](docs/BIB_EVIDENCE.md)
- [End-to-End-Lauf Crosslauf](docs/E2E_CROSSLAUF_V1.md)
- [Holdout v1: Befunde und Review](docs/HOLDOUT_V1.md)
- [Review-Anwendung](review/README.md)
- [Modelle und Lizenzen](THIRD_PARTY.md)

## Mitmachen

Das Repository ist derzeit privat. Fehler, Beobachtungen aus Einsätzen und Ideen
laufen über Issues in diesem Repository; Umgebung und Tests für die Mitarbeit am
Code beschreibt [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Lizenz

Copyright 2026 Toralf Richter.

Der eigene Code und die eigene Dokumentation sind unter der [Apache License 2.0](LICENSE) veröffentlicht. Eigene Videoaufnahmen dürfen ebenfalls unter dieser Lizenz verwendet werden. Fremdkomponenten, Modellgewichte und fremde Videoquellen behalten ihre jeweiligen Lizenzen und Nutzungsbedingungen; siehe [THIRD_PARTY.md](THIRD_PARTY.md).

## RICHTER.PROJECTS

**Möglichkeiten schaffen.** Race Vision gehört zu RICHTER.PROJECTS und soll
aus vorhandenen Kamerabildern nachvollziehbar machen, welche Startnummer wann
und wo zu sehen war – als Beobachtung, die Menschen und andere Systeme prüfen
und weiterverwenden. Videos, Annotationen und Erfahrungen aus Einsätzen helfen,
die Erkennung zu verbessern.
