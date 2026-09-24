# Race Vision

Race Vision analysiert Videos von Ausdauerwettkämpfen – derzeit Crosslauf und
Rollski – und soll daraus zeitgestempelte Beobachtungen liefern: welche
Startnummer (BIB) wann und wo im Bild zu sehen war, mit den zugehörigen
numerischen Erkennungswerten.

Heute erkennt Race Vision Personen, verfolgt sie als Tracks, schätzt ihre
Rolle ein und wählt je Track geeignete Originalbilder für einen späteren
Leseversuch aus. Die Bausteine für Startnummern – Extraktion, Zuordnung zur
Person, Nummer je Track mit Wissensstand, gesicherte Momente und
Scheduler – sind implementiert und über eine ganze aufgezeichnete Szene
erprobt, laufen aber nur offline und noch nicht in der Verarbeitungskette.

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
| **Gesicherte Momente, Scheduler** – Bildausschnitte je Track sichern, Auswertung nach Priorität einteilen | implementiert, nur offline genutzt |
| **BIB-Extraktion** – Startnummernfläche finden (`feasibility_v1`) und Nummer lesen | Ergebnistypen und Localizer-Adapter implementiert; Lesen nur als Experiment mit docTR außerhalb der Abhängigkeiten |
| **Zuordnung, Track-Evidenz** – Lesung einer Person zuordnen, Nummer je Track mit Wissenszeit | implementiert, nur offline genutzt |
| **Observation** – Ausgabe | Personenbeobachtungen als JSONL implementiert; Offline-Track-Ansicht `bib_tracks` mit Zeitleiste; Live-BIB-Beobachtungen und öffentliche Schnittstelle sind Zielbild |

`confirmed` ist ein technischer Tracking-Zustand: Die Spur ist stabil. Er
bestätigt weder einen Athleten noch eine Startnummer. Ebenso ist eine
automatische Rolle keine bestätigte Wettkampfteilnahme und ein BIB-Kandidat
keine gelesene Nummer. Rolle, Lifecycle und Kandidatenauswahl verteilen
Rechenaufwand; ob eine Beobachtung verwendbar ist, entscheidet der Consumer.

Der geplante Beobachtungsvertrag – Live-Beobachtungen, aktueller
Track-Zustand, abgeschlossene Zusammenfassung – und die bereits vorhandenen
Felder für Zeit, Quelle und Position stehen in
[docs/PIPELINE.md](docs/PIPELINE.md).

## Aktueller Stand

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
- **Grenze:** Auf der Entwicklungs-VM (CPU) ist das Lesen etwa 2,7-mal zu
  langsam für Echtzeit, schon ohne Nachfassen.
- **Nächste Schritte:** Aufrufer der BIB-Bausteine in der Pipeline mit
  gespeicherten Bildausschnitten; ein schnellerer Leser; Prüfung gegen eine
  echte Ergebnisliste; Material aus dem Skilanglauf.

Nicht implementiert: BIB-Verarbeitung in der Pipeline, Leser als
Race-Vision-Abhängigkeit, Live-Worker, öffentliche API, Startlistenabgleich,
Integration in Produktionssysteme.

## Kamera-Baseline

Entwicklungsbasis ist eine **statische Kamera** mit direkter Sicht auf die
Athleten. Bewegte Produktionskameras, PTZ und Kamerabewegungskompensation
sind ein eigenes, späteres Thema (Issue
[#1](https://github.com/richtertoralf/race-vision/issues/1)).

## Quickstart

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

Review-Anwendung lokal starten und unter `http://127.0.0.1:8770` öffnen:

```bash
python3 review/server.py --host 127.0.0.1
```

Umgebung, Tests und Datenablage: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Weiterführende Dokumentation

[docs/INDEX.md](docs/INDEX.md) nennt für jedes Thema das zuständige Dokument.
Die wichtigsten:

- [Pipeline-Verträge und Datenfluss](docs/PIPELINE.md)
- [Track Lifecycle](docs/TRACK_LIFECYCLE.md)
- [BIB-Kandidaten (M3)](docs/BIB_CANDIDATES.md)
- [BIB-Box-Annotation und Datensatz](docs/BIB_DATASET.md)
- [BIB Localization](docs/BIB_LOCALIZATION.md)
- [BIB-Architektur: Extraktion, Zuordnung, Track-Evidenz, Scheduler](docs/BIB_EVIDENCE.md)
- [End-to-End-Lauf Crosslauf](docs/E2E_CROSSLAUF_V1.md)
- [Holdout v1: Befunde und Review](docs/HOLDOUT_V1.md)
- [Review-Anwendung](review/README.md)
- [Modelle und Lizenzen](THIRD_PARTY.md)
