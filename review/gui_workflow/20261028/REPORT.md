# Ein Monitor, vier Bedienzustände

2026-10-28. **Lokal implementiert, getestet und auf dem Entwicklungsdienst
bereitgestellt.** Keine GitHub-Veröffentlichung und keine Änderung des
Produktivdienstes. Arbeitszweig `feat/capture-regions-replay`, Ausgangs-HEAD
`57a923f1fed16437cc7cb57307d5d646b905db3b` plus vorherige lokale GUI-Arbeiten.

## Ausgangspunkt und Entscheidung

[Inventar](INVENTORY.md) und `inventory.json` dokumentieren Bedienelemente,
Abhängigkeiten und Ausgangsdateien. Die Seite zeigte vorher Quelleneditor,
Erfassung, A/B-Tests, Tabellen, Diagnose und vollständige Historie gleichzeitig
untereinander. Vorheriger Stand: `before-source.tar.gz`; frühere Untersuchungen
unter `review/unified_gui_implementation/20261027/` bleiben unverändert.

Die vorhandenen Komponenten wurden zusammengeführt und umgeordnet. Keine neue
Anwendung, Datenbank, Modelle oder Inferenzpipeline. Die Hauptseite ist jetzt
**ausschließlich `/monitor`**. GET und HEAD auf `/capture`, `/capture/`, `/` und
`/monitor/` liefern HTTP 302 auf `/monitor`. Alte Capture-Asset-Adressen werden
weitergeleitet. Es existieren nur `monitor.html`, `monitor.css`, `monitor.js`;
die drei alten Capture-Dateien wurden entfernt. Interne Capture-APIs bleiben
unverändert. Die einzige Backendänderung dieses Auftrags betrifft GUI-Routing
und HEAD-Unterstützung für diese Seiten/Weiterleitungen.

## Bedienung und Bildschirmaufteilung

| Zustand | Nächste Hauptaktion | Bearbeitung |
|---|---|---|
| Keine Quelle | Quelle öffnen, nach Auswahl | zunächst Quelle wählen |
| Quelle bereit | Erfassung starten | Polygon/Richtung und Betriebsmodus |
| Erfassung läuft | Erfassung pausieren | Bereiche gesperrt, Bild mit automatischen Overlays |
| Erfassung pausiert | Erfassung fortsetzen | Bereiche auf weiterlaufendem Bild bearbeiten |

Die Zustände werden aus der vorhandenen Backend-Sitzung abgeleitet, nicht als
zweite Erfassungssteuerung gespeichert. Medienpause bleibt unabhängig. Oben
steht die Hauptaktion mit Zustandsbeschreibung; im aktiven Betrieb ist Test bzw.
Produktiv ausdrücklich sichtbar. Quellenwechsel erfolgt durch Schließen und
erneutes Öffnen. Fortsetzen verwendet die vorhandene Verbindung und bewertet
kein möglicherweise maskiertes oder verändertes URL-Feld erneut.

Links stehen Quelle und kompakte Bereichswerkzeuge; Punkte, weitere Bewegungs-
regeln und Vorlagen sind einklappbar. Das Video bleibt mittig im verfügbaren
Platz, ohne dass Overlay und Bild auseinanderlaufen. Beschriftungen haben
13 Bildschirm-Pixel und werden nicht durch das normierte SVG gestaucht.
Rechts stehen wenige Betriebswerte und höchstens 30 aktuelle Trackkarten.
Rechte Kurzliste und vollständige Historie verwenden denselben Ereignispuffer.
Eine einzelne spätere OCR-Lesung ersetzt dort keinen vorhandenen Modellentscheid.
Neue Quellen ohne Erfassungsabschnitt erhalten keine alten Karten.

**Diagnose & Historie** öffnet ausführliche Statusinformationen, OCR-Details,
Ressourcen, Konfiguration, Pagination und JSON-Export im Dialog.
**Offline-Vergleich** zeigt die vorhandenen A/B-, Ergebnis- und Bewertungswerkzeuge
im rechten Arbeitsbereich; das zentrale Bild bleibt sichtbar. Die Seitenpaneele
scrollen unabhängig. Kleine Fenster unter 900 Pixel Breite werden gestapelt.
Bedienungsanleitung: [CAPTURE_REGIONS.md](../../../docs/CAPTURE_REGIONS.md).

## Nachweise

- `acceptance-tests.txt`: **80 Tests bestanden**, 50,395 s. Bestehende Live-,
  Monitor-, Replay-, Bereichs-, Moment- und Abschnittstests einschließlich Browser.
- `gui-tests-2.txt`: 15 gezielte GUI-/Monitorprüfungen bestanden, 30,250 s.
- `browser-final.txt`: drei Browserprüfungen nach der Beschriftungsanpassung
  bestanden, 20,562 s. Abschließende Kurzlisten-/Textprüfung: ebenfalls drei Tests bestanden in
  21,136 s (`browser-final-2.txt`). Zwei gezielte Prüfungen der Archiv-/Standard-
  trennung zusätzlich in `archive-separation-tests.txt`.
- `routes-install-tests.txt`: zwei Tests bestanden, 29,153 s: kanonische URL,
  GET/HEAD-Redirects, nur eine HTML-/CSS-/JS-Oberfläche und Installation,
  Upgrade/Rollback/Entfernung ausschließlich in temporärem Testpräfix. Keine
  echte Systeminstallation, kein systemd-Eingriff.
- `final-browser-2/layout-results.json`: **16 Kombinationen**, vier Zustände ×
  Datei/RTSP × 1920×1080/1366×768, mit über 1.000 Historieneinträgen. Hauptseite
  bleibt innerhalb 1080/768 Pixel Höhe, Bildschirmbreite wird nicht überschritten.
  Video bei 16:9 etwa 707/429 Pixel hoch. Hauptaktion und Bild bleiben sichtbar.
  Quellenfehler, Cursorfortsetzung, Historienlücken, Dienstneustart, Pagination,
  Testkennzeichnung und Export ebenfalls geprüft. Quellenzustände dieser
  Layoutmatrix werden deterministisch über API-Antworten vorgegeben.
- `test_unified_session` verwendet zusätzlich echten FFmpeg-Dateidecoder,
  Tracking-/BIB-Komponenten und deterministische Inferenz: tatsächlicher Start,
  Pause, Bildfortschritt, Polygon, Fortsetzung, Seek, BIB `7` im Bild und Testfilter.
- Vorhandener A/B-Browsertest läuft weiterhin mit echten Videoframes und prüft
  Editor, Speicherfunktionen, Vergleiche, gespeicherte Overlays und Zeitgrenzen.

Reproduktion aus dem Repository, mit vorhandener Umgebung:

```sh
GUI_TEST_OUTPUT=/neuer/nachweisordner \
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
.venv/bin/python -m unittest racevision.test_live racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session \
  racevision.test_capture_regions racevision.test_moments -q
```

### Echte Linda-Datei und RTSP-Bilder

`real-1/evidence.json` und sechs Screenshots: Original-Zielaufnahme
`finish-live/2026-10-25_08-25-45-616480.mp4`, ab +1800 s direkt als Datei und
unverändert über lokalen RTSP-Transport; vorhandene Modelle, zwei CPU-Threads,
maximal vier Analysebilder/s. Prüfung bei **1366×768**. Automatische Overlays
(10 Personenlabels im Datei-Bild, 8 im RTSP-Bild), Erfassungspause mit weiterlaufender
Vorschau ohne neue Analyse/Neuverbindung, Polygonänderung, neuer Abschnitt nach
Fortsetzung sowie Consumer-Testfilter bestanden. Keine BIB-Lesung in diesen
kurzen Abschnitten; BIB-Texte separat mit deterministischer `7` geprüft.
Diese Bilder entstanden vor der letzten Änderung der Bildschirm-Schriftgröße;
abschließende Geometrie-/Lesbarkeitsprüfungen stehen in der Browsermatrix.

Vorhandenes MediaMTX-Binary auf separatem Port 18554, Testdienst auf 8782;
Konfigurationen und Streamcopy-Aufruf liegen in `mediamtx.yml`, `isolated.yml`,
`publisher-command.json`. Kein physischer Wettkampf-Livestream verfügbar:
RTSP-Nachweis mit Originalaufzeichnung, kein neuer Feldtest. Testprozesse danach
beendet, siehe `cleanup.json`. Keine Erkennungsquote oder CPU-Verbesserung behauptet.

Video 1.861.355.624 Bytes, SHA-256
`7192c88f0c54fcc0d74159c05b72d00338414bcbd3de2e2175353d73739dcbf9`;
gegen früheres Inventar unverändert (`source-verification.json`). Keine Kopie
oder Umkodierung des Originals. Modell-/Umgebungsvoraussetzungen entsprechen
[vorheriger Referenz](../../unified_gui_implementation/20261027/environment.json).

## Negative Ergebnisse und Grenzen

- Erster Offline-Browsertest wählte den Quelltyp nicht ausdrücklich; der neue
  Datei-Bereich war bei RTSP folgerichtig ausgeblendet. Ablauf korrigiert.
- Ein alter Selektor traf wegen verschachtelter Details zwei `summary`-Elemente;
  eindeutige ID verwendet. Keine Änderung der Erfassung nötig.
- HEAD auf alte GUI-URLs lieferte zunächst 405; GUI-Router um denselben Redirect
  wie GET ergänzt und gezielt getestet.
- Unmittelbar nach Fensterverkleinerung erfasste ein Test Overlay und Video
  während unterschiedlicher Layoutphasen. Er wartet nun auf gleiche Geometrie;
  die Layoutmatrix prüft Bild, Paneele und Hauptaktion separat.
- Die ersten simulierten Vorschau-Screenshots verwendeten ein bereits vom alten
  Monitor beschriftetes JPEG. Fixture durch Rohbild ersetzt, sodass nur die
  gemeinsame GUI Boxen zeichnet; Pausentests prüfen keine alten Overlays.
- Abschließende Sichtprüfung: Standard-Dateivorschau konnte automatisch auf
  alte A/B-Läufe verweisen (etwa „außerhalb des analysierten Abschnitts“).
  Historische Overlays/Abfragen jetzt ausschließlich im expliziten Offline-
  Arbeitsbereich; Standardvorschau zeigt den nächsten Bedienungsschritt.
  Regression prüft Wechsel in beide Richtungen ohne neue Inferenz.
- Keine zweite HTML-Seite als versteckte Ausweichlösung. Keine neue Zustands-
  Maschine oder getrennte Historienpuffer für Kurzliste und Diagnose.
- Keine Befragung unerfahrener Vereinsmitarbeiter; Verständlichkeit ist anhand
  der geforderten Reihenfolge umgesetzt und technisch geprüft, noch kein
  empirischer Nutzertest. Kein neuer Langzeit-, Last- oder Erkennungsqualitätstest.
- Desktop-Nachweise gelten für die genannten CSS-Viewportgrößen bei normalem
  Zoom. Kleine Fenster werden bewusst anders angeordnet.

## Bereitstellung, Erhaltung und Sicherung

Nur Entwicklung auf **8781**, Prozess 662436 → 723268, mit unveränderter
`development.yml` und `--paused`. 31 JSON-/Konfigurationsdateien blieben bytegleich;
Produktivprozess 524730 auf 8780 behielt seinen Startzeitpunkt. Receipts:
`development-before.json`, `development-activation.json`.

Abnahme über **http://192.168.95.144:8781/monitor**: beide Capture-URLs leiten
weiter, originale Linda-Auswahl und Vorschau funktionieren, gespeicherte Regeln
und Erfassungszustand unverändert. Screenshots `development-linda-1920.png` und
`development-linda-1366.png`, `development-browser-final.txt`/JSON. Keine Erfassung
für den Betreiber automatisch gestartet.

`backend-verification.json` bestätigt bytegleiche Verarbeitungskomponenten gegen
den finalen Snapshot vom 27.10.: LiveService, Workbench, LiveState, StreamSource,
Monitor-Publisher und BibFlow. Die übrigen im Git-Status sichtbaren Änderungen
an diesen Dateien stammen vom vorherigen Auftrag, nicht von dieser Vereinfachung.

`source-snapshot.tar.gz`, `source-manifest.json` und `test-artifacts.tar.gz`
sichern den aktuellen lokalen Stand und Nachweise einschließlich JSONL-Rohdaten.
Prüfsummen in `artifacts.sha256`; lokale Archive werden zurückgelesen und geprüft.
**Nur lokal gesichert**, keine neue externe Wiederherstellung/GitHub-Veröffentlichung.
Frühere Ergebnisse bleiben unverändert; lokales Live-Protokoll ergänzt die Nachweise.
