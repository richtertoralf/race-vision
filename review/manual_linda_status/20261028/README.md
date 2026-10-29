# Linda-Bestandsaufnahme: Übergabe und Reproduktionsgrenzen

Untersuchung28.–29.10.2026, Dokumentationskonsolidierung29.10.2026. Primärer Bericht:
[Bestandsaufnahme](../../../docs/LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md).
Keine neue Inferenz, keine neue Aggregations-/Richtungsregel, kein Deployment.

## Versionierter Umfang

Bewusst ausgewählte technische Belege, **keine Originalvideos, Personenbilder,
Teilnehmernamen oder vollständigen personenbezogenen Run-/OCR-Rohdaten**:

- `aggregation-cases.json`: drei Run-/Track-Fälle, erforderliche Zahlen/Score-/
  Medien-/Wissenswerte und erwartete Zustände;15 v3-Entscheidungen reproduzierbar.
- `verify_aggregation.py`: prüft diese gespeicherten Entscheidungen mit unveränderter
  Aggregation. Die neutralen Producer-/Zuordnungsplatzhalter beeinflussen diese
  reine Aggregationsfunktion nicht; kein Nachweis der Attribution durch diesen Test.
- `positive-cases.json`, `background-case.json`: ausgewählte numerische Positivfälle
  und T26-Region/Zustand; Herkunft der Sichturteile ausdrücklich getrennt.
- `technical-metrics.json`: sechs Runs, Auftragszahlen, Relevanz-/Queue-/CPU-Daten,
  ausgewählte Track-Raten, Quellnamen und Konfigurationsversionen.
- `correction-409.json`: ausgewählter Zahlen-/Statusverlauf109→409, Run205556/T3.
  Sichtbare409 ist Betreiberbeobachtung; keine neue visuelle Freigabe beim Abschluss.
- `direction-checkpoints.json`: drei gespeicherte T1-Entscheidungen mit wieder-
  berechneten Winkeln75,88°/59,52°/60,52°. Ursache der Bewegungsschwankung offen.
- `visual-judgments.json`: getrennte textliche Sichturteile der zehn früheren
  gezielten Stills. Keine repräsentative oder unabhängig menschlich freigegebene
  Gesamtannotation. Codex-Sichtung und Betreiberurteile bleiben unterschieden.
- `video-manifest.json`, `input-manifest.json`: Originalpfade und Prüfsummen der
  damals gelesenen Dateien. Beispiele dieses Entwicklungsrechners, keine
  Produktvoraussetzung eines bestimmten Benutzer-/Verzeichnisnamens.
- `analyze_existing.py`: ursprüngliche Auswertungsmethode, benötigt lokale Rohdaten.
- `focused-regression.txt`:23 bestehende Unit-Tests erfolgreich.

## Reproduktion ohne private Daten

Aus Repositorywurzel mit bestehender Umgebung:

```sh
PYTHONPATH=. .venv/bin/python review/manual_linda_status/20261028/verify_aggregation.py
.venv/bin/python -m unittest racevision.test_bib_track racevision.test_capture_regions -q
```

Codebasis `82f876c57524ee13413131ef2aecc9df90b3de6d`, unveränderte v3;
Daten sind auf gespeicherte Präzision gerundet. Alle15 Führungs-/Statusentscheidungen
passen. Damit wird ein Fehler reproduziert, **keine neue Regel validiert**.
Dokumentationsprüfungen und Veröffentlichungsnachweise werden separat ergänzt.

## Lokal erhalten, bewusst nicht veröffentlicht

Im selben Arbeitsverzeichnis bleiben `frames/`, `*-events.json`, `*-attempts.json`,
`analysis.json`, Detailentwurf, Zwischenindizes, lokale Status-/Prozessantworten
und `local-history/` erhalten. Die `.gitignore`-Regel schützt vor versehentlichem
Hinzufügen; sie löscht nichts. Das lokale Live-Protokoll bleibt ebenfalls lokal.
`output-manifest.json` erfasst den früheren Arbeitsstand, nicht den späteren
Publikationsstand. Vor Veröffentlichung geänderte README/Verifier/Report sind
in `local-history/` erhalten; spätere Publikationsprüfsummen sind separat.

Originale liegen weiterhin in den durch `video-manifest.json` bezeichneten
Verzeichnissen; Run-Daten unter
`/home/tori/race-vision-region-workbench/data/runs/`. Keine neuen Videokopien.
Insbesondere09:00/10:00 werden unter `/var/lib/mediamtx/recordings/course-live/`
referenziert,08:30 unter `/home/tori/race-vision-linda-videos/course-live/`.
Kein neuer externer Backupnachweis dieser privaten Originale. #53 bleibt relevant.

Zum Wiederholen der vollständigen Telemetrie-Ableitung den Untersuchungsordner
zunächst separat kopieren, `ROOT` im kopierten `analyze_existing.py` bei anderer
Datenablage anpassen und mit `python3` ausführen. Es liest vorhandene Daten und
schreibt ausschließlich abgeleitete Auswertungen in sein eigenes Verzeichnis.
Vorhandene datierte Ergebnisse nicht überschreiben.

Definitionen: ausgeführt=`executed` oder`no_hit`, nicht erfolgreiche BIB.
Trackrate=ausgeführte unterschiedliche Momente/gesamte beobachtete Medienspanne,
keine annotierte Lesbarkeitsdauer. Relevanz stammt vom ursprünglichen Bildzeitpunkt.
CPU/FPS werden nur bei zunehmendem Analysebildzähler stichprobenweise ausgewertet;
kein Wandzeitintegral, Übergangseffekte möglich. `avoided_base` ist keine
kontrafaktisch gemessene vollständige OCR-/CPU-Einsparung.

## Grenzen und erhaltene Korrekturen

- Erste Suche verwendete irrtümlich Ereignistyp`number_reading` statt`bib_reading`;
  kein Schluss auf fehlende Lesungen aus diesem Fehlversuch.
- Früher Index nutzte`source` statt`source_url`; erste T58/T61-Auswahl betraf den
  falschen Run095819. Maßgeblich T58/T61 in182900 und finale Tabellen.
- Systempython ohne Pillow: vorhandene venv verwendet, nichts installiert.
- Stills sind gezielte FFmpeg-Zeitsuchen, kein Nachweis byteidentischer früherer
  Decoderframes. Winzige T26-Pixelstruktur nicht als sicherer Text interpretiert.
- Erste Textfassung nannte letzte Dienstquelle09:00; gespeicherter Status belegte
  bereits10:00. Im Bericht datiert korrigiert, alter lokaler Text erhalten.
- Alte Runs melden57a923f+dirty, spätere d37d9a1. Vollständige historische
  In-Memory-Versionen und OCR-Gewichtshashes fehlen teilweise.
- Negative Ergebnisse und positive Beispiele erhalten; fehlende BIB ohne
  Lesbarkeitsreferenz bleibt unbekannt, nicht automatisch Fehler.

## Anschluss ohne Doppelarbeit

#48: direkte Bereichbearbeitung und lesbare Labels, Filter bereits vorhanden.
#41: Teilnummernkonflikte und Erhalt echter Korrekturen; PR#50 hat Regressionen.
#42/#43: T26-Objekt-/Personenzuordnung, kein Kennzeichenbefund an dieser Region.
#63: tatsächliche Ursache der Richtungswechsel einschließlich Boxfolge/Overlayzeit
noch prüfen, seitliche Skatingbewegungen berücksichtigen. Adaptive OCR später
in#5/#45/#46. Keine neuen Issues oder neuen Modellentscheidungen nötig.


## Neuer Entwicklungsrechner

[Konkrete Einrichtung](../../../docs/DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg)
mit eigenem venv, isolierten Caches, datenunabhängigen Tests und synthetischer
Dateiquelle. Der verpflichtende frische Clone von GitHub-main erfolgt nach
Dokumentationsmerge; sein Ergebnis wird gesondert dokumentiert. Bis dahin ist
die vollständige praktische Rechnerübergabe noch nicht abgenommen.

**Ergänzung29.10.2026 nach Merge PR64:** Die oben angekündigte Prüfung ist
abgeschlossen.369 portable Tests einschließlich Browsern,15 Aggregationszustände
und tatsächlicher Dateidienst mit frisch geladenen Modellen erfolgreich.
[Ergebnis, reproduzierbare Clients, Paket-/Modellnachweise und Grenzen](fresh-clone/README.md).
Der zuvor offene Abnahmestatus ist damit für die technische Entwicklungsübergabe
erledigt; private Originale und historische optionale Experimente bleiben getrennt.

[Veröffentlichte Issue-Ergänzungen](issue-updates.json) erhalten den konkreten
Arbeitsauftrag für #41/#42/#43/#48/#63; Dokumentation schließt diese nicht.
