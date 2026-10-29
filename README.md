# Race Vision

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue?style=flat-square)](LICENSE)
![Computer Vision](https://img.shields.io/badge/Computer_Vision-526EAF?style=flat-square)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)
![Transformers](https://img.shields.io/badge/Hugging_Face-Transformers-FFD21E?style=flat-square)
![docTR](https://img.shields.io/badge/OCR-docTR-00897B?style=flat-square)

**ML-Modelle und Technologien:** RT-DETRv2 erkennt Personen über PyTorch und Hugging Face Transformers; ein eigener ByteTrack-basierter Tracker verfolgt sie durch das Video. Der docTR-basierte Leser liest Startnummern, während SigLIP2 optional die visuelle Rolleneinschätzung ergänzt. Die Modellinferenz läuft derzeit auf der CPU. Details zu Modellen und Lizenzen: [THIRD_PARTY.md](THIRD_PARTY.md).

**Weiterentwicklung nach Linda (29.10.2026):** Die gemeinsame GUI unter
`/monitor` verarbeitet Live- und Dateiquellen mit Erfassungsbereichen, Pause/
Fortsetzung und BIB-Filtern. Technischer Abschluss ist keine Qualitätsfreigabe.
Einstieg für Folgearbeiten: [Entwicklungsstand und nächste Schritte](docs/ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme),
[manuelle Befunde](docs/LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md),
[Tests und Schutz laufender Dienste](docs/DEVELOPMENT.md#bestehende-entwicklungs--und-produktivdienste).
[Neuer Linux-Rechner: konkrete Einrichtung](docs/DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg).
Kleine Stabilisierungsschritte, keine neue Pipeline.

**0.1.4 – Live-Monitor und Betriebsstatus:** Der vorhandene Livedienst bietet
unter `/monitor` eine kompakte Browseransicht mit analysiertem Bild,
BIB-Historie und nachvollziehbaren Korrekturen, Auslastung und wirksamer
Streamkonfiguration. `race-vision --status` zeigt Dienstzustand und geprüfte
Browser-URLs über die passenden LAN-/VPN-Adressen. Der Monitor ist bereits
beim Modellstart und ohne Videoquelle erreichbar; Wiederanlauf und die
Erinnerung an den manuellen Autostart-Schritt sind getestet. Keine Änderung
der Erkennungsmodelle oder der fachlichen BIB-Regeln.
Einrichtung und Grenzen: [Livebetrieb](docs/LIVE.md#browseransicht-am-livedienst)
und [Betriebsstatus](docs/INSTALLATION.md#status-auf-einem-headless-server).

**0.1.3 Field Baseline:** freigegeben für betreute Live-Beobachtung,
Monitoring, Datensammlung, API-Konsum und spätere Auswertung. Der normale
Livepfad verwendet jetzt den schnellen V7-basierten Leser; Tracking,
CapturePolicy, Scheduler und v3 bleiben unverändert. `plausible` ist technische
Aggregation, **keine Wahrheitsgarantie**. Keine Freigabe für ungeprüfte
Teilnehmeridentität, Ergebnisentscheidung oder automatische Korrektur von
Zeitnehmerdaten. Der belegte kurzzeitige Fehler 107 → 507 bleibt bewusst
akzeptiert und dokumentiert: [Field Baseline 0.1.3](docs/FIELD_BASELINE_0_1_3.md).

Race Vision analysiert Videos von Ausdauerwettkämpfen – derzeit Crosslauf und
Rollski – und soll daraus zeitgestempelte Beobachtungen liefern: welche
Startnummer (BIB) wann und wo im Bild zu sehen war, mit den zugehörigen
numerischen Erkennungswerten.

Heute erkennt Race Vision Personen, verfolgt sie als Tracks, schätzt ihre
Rolle ein und wählt je Track geeignete Originalbilder für einen späteren
Leseversuch aus. Die Bausteine für Startnummern – Extraktion, Zuordnung zur
Person, Nummer je Track mit Wissensstand, gesicherte Momente und
Scheduler – sind implementiert. Seit Live Pipeline v1 analysiert ein Dienst
einen laufenden RTSP-Stream (etwa von MediaMTX) dauerhaft mit demselben Code
und gibt Ereignisse und Zustand über eine REST-API und einen
Monitoring-Stream aus ([docs/LIVE.md](docs/LIVE.md)).

Für den betreuten Field-Betrieb stehen optionale Streamprofile
`start`/`course01`/`finish` und die kompakte Monitoransicht zur Verfügung.
Konfiguration, Start/Stop und Grenzen:
[Field-Baseline](docs/INSTALLATION.md#field-baseline-eine-quelle-beobachten).
Streamprofile ändern keine Erkennungsregeln; die Rohaufzeichnung übernimmt LPE/MediaMTX.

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

## Historische Bewertung vom 2026-10-06

**Technisch tragfähiger CPU-Livebetrieb, Qualität noch nicht ausreichend
für verlässliche automatische Nummernausgabe.** Im lokalen Livetest v2
liefen Detektion und schneller V7-Leser auf dem Lenovo M75q Gen 5 gemeinsam
mit rund 4,1 Analysebildern/s. Zielzone und begrenztes Lesefenster verhindern
den früheren Dauerstau. Falsche Teillesungen und ausgelassene brauchbare
Bilder an der Linie bleiben die wichtigsten offenen Probleme.

Die drei ausgewerteten Wiederholungszyklen liefern bis Trackende +15 s
34/46, 30/46 und 37/46 richtige Nummern. Das sind 46 eindeutig annotierte,
dreistellige Nummern auf derselben Videoquelle, kein globaler Qualitätswert.
Nicht sichtbare BIB zählen nicht als fehlgeschlagene Erkennung.
`plausible` bestätigt eine Modellregel, nicht die Richtigkeit der Nummer.
Details, falsche Ausgaben und Grenzen: [Livetest v2](docs/LIVE_TEST_V2.md).

**Arbeitsabschluss 2026-10-06:** Auch der anschließende
[Skilanglauf-Leibchenversuch](docs/SKI_START_TEST_V1.md) ist beendet und
archiviert. Wegen Sprüngen und Standbildern wird dessen Material ausschließlich
für OCR-Einzelbildbefunde verwendet, nicht zur Bewertung von Tracks oder
Zuordnung. Werbung, unvollständige Textregionen und falsche Ziffern bleiben
relevante Befunde; die getesteten Auswahlregeln sind keine Produktionslösung.

**Biathlonversuch abgeschlossen, 2026-10-07:** Der
[Programmstream](docs/BIATHLON_LIVE_V1.md) wurde 3:30 h auf dieser CPU geprüft.
Die [vollständige Forensik, Abschnitt K](docs/BIATHLON_FORENSIK_P2_20261006.md)
trennt Start-Überlastung, Schießstand-Detektion/Relevanz und Zielverluste vor OCR.
10.254 technische Tracks und 93 jemals plausible Tracks sind kein Athleten-Recall;
Helfer-Fehlalarme und unreine Identitäten sind belegt. Menschliche Referenz fehlt.
Alle OCR-Eingaben und Laufdaten sind inventarisiert; die native Kopie endet
etwa 16½ min vor Run-Ende. [Sicherungs-/Speicherplan](docs/SPEICHERPLAN_20261007.md).
Keine neue Engineänderung oder weiterer Test aus dieser Analyse. Auf Basis
des bisherigen Skilanglaufvideos werden keine weiteren Verbesserungen vorgenommen.
Alle Testprozesse dieses Skilanglaufversuchs sind beendet. Review-Werkzeuge
und bisherige Untersuchungen bleiben verfügbar; Varianten unter `review/`
sind Versuchswerkzeuge, kein Release. Installierter Dienst unverändert,
Hardwaretausch kein Bestandteil der Lösung.

Die [Gesamtbewertung mit Untersuchungsregister](docs/ENTWICKLUNGSSTAND.md)
ordnet sämtliche bisherigen Studien, Messmodi, Zwischenstände, Archive und
offenen Nachweise ein. Frühere Offline- und simulierte Ergebnisse bleiben
als historische Befunde erhalten; sie sind keine direkten Live-Vergleiche.

## Implementierung und historische Untersuchungen

- **Offline-Analyse** eines Videos: Detektion, Tracking, Lifecycle, Rollen,
  Ausgabe von Beobachtungen und Track-Zusammenfassungen als JSONL,
  Debugvideo.
- **M3-Kandidatenauswahl** mit Export unskalierter Crops aus den
  Originalbildern.
- **Review-Anwendung** zum Sichten von Videos und Tracks, für menschliche
  Track-Urteile, zur BIB-Box-Annotation (`/annotate`) und für
  Holdout-Reviews.
- **BIB-Datensatz:** Für die Entwicklung der BIB-Lokalisierung steht ein
  vollständig annotierter und validierter BIB-Box-Datensatz mit
  reproduzierbarem Train/Validation/Test-Split und COCO-Export zur Verfügung.
- **Erster BIB-Localizer** (`feasibility_v1`) als Machbarkeitsnachweis,
  evaluiert auf dem Testsplit und auf einem Holdout mit neuen Quellen.
- **End-to-End-Lauf** über eine ganze Crosslauf-Szene (57,5 min): Von 81
  Zieleinläufen mit lesbarer Startnummer haben 65 am Ende eine plausible
  Track-Nummer, ohne plausible falsche Nummer; bekannt im Median 4 s nach der
  Ziellinie ([docs/E2E_CROSSLAUF_V1.md](docs/E2E_CROSSLAUF_V1.md)).
  Gezieltes rückwirkendes Nachfassen hebt das im Offline-Code-Pfad (mit einem als
  4-mal schneller angenommenen Leser) auf 73 richtige bei 2 falschen
  ([docs/DENSE_QUERIES_V1.md](docs/DENSE_QUERIES_V1.md),
  [docs/BIB_EVIDENCE.md](docs/BIB_EVIDENCE.md#umsetzung-offline-code-pfad)).
  Ansicht der Läufe in der Review-Anwendung unter `/e2e`.
- **Live Pipeline v1:** eine RTSP-Quelle dauerhaft, REST-API mit
  Ereignis-Cursor und Time Machine, Telemetrie, Monitoring-Stream nach
  MediaMTX, Installation als Dienst (`install.sh`, `race-vision --upgrade`).
  Erster Livebetrieb mit einem eingespielten Crosslauf-Stream: funktioniert
  Ende-zu-Ende, auf der Entwicklungs-CPU aber nur rund 1 analysiertes Bild/s
  (Detektion und docTR teilen sich die Kerne) und ein Leserückstand bis
  160 s; live 21 statt offline 41 erkannte Zieleinläufe im selben Abschnitt,
  bei gleichmäßigen 2 Hz wären es 37 ([docs/LIVE_TEST_V1.md](docs/LIVE_TEST_V1.md)).
- **E1 (vorab festgelegter Test, 2026-10-02):** Ein schnellerer docTR-Leser
  mit strengerer Bestätigung (V7 + `exact2`) bestätigt live-skaliert 27 von 75
  lesbaren Personen rechtzeitig (0.1.2: 1), aber 4 Personen falsch (0.1.2: 1).
  Ergebnis: verworfen; der Livedienst bleibt bei 0.1.2
  ([docs/E1_V1.md](docs/E1_V1.md)).
- **Zielhardware:** Lenovo ThinkCentre M75q Gen 5 (AMD Ryzen 5 8500GE,
  CPU-Inferenz; vorhandene Radeon-iGPU wird nicht genutzt); der Dienst ist
  dort installiert, E1 lief dort. Ältere Messungen
  (u. a. Livetest v1) stammen von einer Entwicklungs-VM.
- **Nach E1 noch offen gewesen:** gemeinsamer Echtzeitnachweis des schnellen
  Lesers und der Detektion auf der Zielhardware. Livetest v2 hat diesen
  technischen Nachweis erbracht; echte Kamera, geringe Fehlerrate und
  Generalisierung sind weiterhin offen. Die damaligen Folgefragen bleiben
  in [docs/E1_V1.md](docs/E1_V1.md#offen) dokumentiert.
- **Lokaler Livetest v2 (2026-10-05, Branch `test/live-v2`):** Detektion und
  V7 liefen auf der Ziel-CPU gemeinsam mit rund 4,1 Analysebildern/s.
  Zielzone und begrenztes Lesefenster machen die Verarbeitung technisch
  tragfähig; die aktuelle Bestätigung liefert in der eingefrorenen Stichprobe
  noch zu viele falsche plausible Nummern. Kein Produktionsnachweis und kein
  vollständiger Vergleich gegen unverändertes 0.1.2
  ([docs/LIVE_TEST_V2.md](docs/LIVE_TEST_V2.md)).

Nicht implementiert: mehrere Quellen oder Worker, Push-Transport,
Startlistenabgleich, Integration in Produktionssysteme.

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
aktivieren. Nach jeder späteren Änderung an der Konfiguration:
`sudo race-vision check`, dann `sudo systemctl restart race-vision`. Race
Vision liest die Datei nur beim Start; es gibt keine Dateiwache.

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

- [Pipeline-Verträge und Datenfluss](docs/PIPELINE.md)
- [Aktuelle Bewertung und vollständiges Untersuchungsregister](docs/ENTWICKLUNGSSTAND.md)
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

## Lizenz

Copyright 2026 Toralf Richter.

Der eigene Code und die eigene Dokumentation sind unter der [Apache License 2.0](LICENSE) veröffentlicht. Eigene Videoaufnahmen dürfen ebenfalls unter dieser Lizenz verwendet werden. Fremdkomponenten, Modellgewichte und fremde Videoquellen behalten ihre jeweiligen Lizenzen und Nutzungsbedingungen; siehe [THIRD_PARTY.md](THIRD_PARTY.md).
