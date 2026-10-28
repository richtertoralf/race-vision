# Capture: Personen- und BIB-Overlays wiederhergestellt

2026-10-27, lokal implementiert und geprüft. Grundlage: Branch
`feat/capture-regions-replay`, HEAD `57a923f`, plus lokale Linda-Integration.
Vorheriger vollständiger Quellsnapshot: `../../linda_video_integration/20261027/source-snapshot.tar.gz`.

## Ursache und Umfang

Der alte Capture-Code zeichnete `overlayTracks` aus Ergebnis-/Live-Standbildern.
Native Videowiedergabe gab es dort noch nicht. Die Linda-Integration ergänzte
Originalvideo-Wiedergabe, leerte aber in `playerSource()` und `preview()` die
Trackliste und lud keine zeitpassenden Ergebnisse nach. `showRun()` versteckte
zudem die Playerbedienung. Der SVG-Zeichner und die gespeicherten Analyseergebnisse
blieben vorhanden. Nachgewiesene Visualisierungs-/Anbindungslücke, kein durch
diese Änderung nachgewiesener Detektions- oder Trackingausfall.

Capture verwendet jetzt den vorhandenen `sample`-Endpunkt. Auswahl eines
konkreten A-/B-Laufs, automatischer Vorschlag zur Datei, Sprung zum analysierten
Abschnitt, Boxen/IDs/BIB-Status auch im nativen Player und im Standbild. Zeitbezug:
Playerzeit + gespeicherter Quellursprung; nächstes Analysebild, maximal eine
Analyseperiode Abstand, höchstens 0,5 s. Keine Interpolation. Leere/zeitfremde
Daten, Quellenwechsel und Laden eines noch nicht dekodierten Videobilds zeigen
keine alten Boxen. Verspätete Antworten werden verworfen. Eine laufende Analyse
kann nur bereits gespeicherte Abschnitte zeigen.

Nur HTML/JS und Tests/Dokumentation geändert. Kein neuer API-Endpunkt,
keine zusätzliche Inferenz, kein Modell-, Regel- oder Produktivumbau. Der aktive
Betreiberlauf wurde nicht unterbrochen; die statischen Dateien sind nach
Neuladen ohne Serverneustart verfügbar. Keine GitHub-Veröffentlichung.

## Nachweise

- `regression-final.txt`: 12 Workbench-Tests inkl. Chromium erfolgreich,
  12,595 s. Vorhandene API-/Replay-/Editorprüfungen bleiben bestehen.
- Browserregression ergänzt: BIB 7 aus deterministischer Test-OCR,
  Personenbox/wechselnde Track-ID/Bewegung, Play/Pause/Seek, responsive
  Überlagerung, A/B-Auswahl, Datenlücke, Bereichsgrenze, Ausschalten,
  Quellenwechsel und verspätete HTTP-Antwort nach Quellenwechsel.
- `real-3/evidence.json` und Screenshot: gespeicherter echter Linda-Lauf
  `eee1ebdc718b4530b9a893e8b7997737`, Zielkamera +1800–1802 s. Elf sichtbare
  Tracklabels während Wiedergabe, außerhalb des Intervalls keine Boxen.
  Laufende Betreiberanalyse `4125c97d875d4256bccd8498c0a77ec9` und deren aktive
  Konfiguration vor/nach unverändert; keine neue reale Inferenz gestartet.
- Im echten kurzen Ausschnitt keine BIB vorhanden. BIB-Textdarstellung über
  Testlesung 7 nachgewiesen, keine behauptete Linda-Erkennungsverbesserung.

## Fehler und Grenzen

`regression-1.txt` erwartete fälschlich immer T1; die synthetische Bewegung
führte zu T2. Test prüft jetzt vorhandene ID und Positionsänderung. Keine
Anpassung des Trackers. Regressionen 2/3 und final bestanden.

Real-1/2 prüften Boxen, bevor das native große MP4 dekodierbereit war. Diagnose
`debug-overlay-2.txt`: korrekte gespeicherte Samples vorhanden, Player noch
`readyState=0`, Seek noch ausstehend. UI meldet nun Laden und wartet mit Boxen
auf das Bild; Real-3 wartet ausdrücklich auf dekodierbereites Video und besteht.
Die erste Diagnose wartete versehentlich auf die Sichtbarkeit eines HTML-option;
zweite Diagnose wartet auf dessen Existenz. Fehlprotokolle bleiben erhalten.

Abfragen höchstens fünf pro Sekunde, höchstens Analyserate, nur eine offene
Anfrage. Bei pausiertem abgeschlossenem Bild Wiederverwendung. Der vorhandene
JSONL-Endpunkt scannt bis zur gewünschten Zeit; große Archive können die Anzeige
verzögern. Keine Kapazitätsgarantie. Auswahl nach Pfad/Größe ist kein erneuter
kryptografischer Nachweis einer zwischenzeitlich veränderten Datei.

## Reproduktion und Ablage

```bash
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
 .venv/bin/python -m unittest racevision.test_workbench -q
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
 node review/test_capture_overlay_real.cjs http://192.168.95.144:8781 \
 eee1ebdc718b4530b9a893e8b7997737 /neuer/ausgabeordner
```

Quellsnapshot und `manifest.json` sichern den lokalen Stand; `checksums.json`
die kleinen Nachweise. Originaldaten und frühere Untersuchungen unverändert.
Keine externe Sicherungsbestätigung. Bedienung in
[CAPTURE_REGIONS.md](../../../docs/CAPTURE_REGIONS.md), einschließlich Kurzanleitung
zur Unterscheidung von Capture und Monitor. Die anschließend gewünschte
GUI-Vereinheitlichung ist eine separate Konzeptprüfung, noch nicht implementiert.
