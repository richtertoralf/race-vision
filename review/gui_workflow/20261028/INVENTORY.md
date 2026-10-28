# Bedienelemente und Abhängigkeiten vor der Vereinfachung

2026-10-28, lokaler Zweig `feat/capture-regions-replay`, Ausgangsstand und alle
HTML-IDs mit Prüfsummen in `inventory.json`, Quellen in `before-source.tar.gz`.
Vorherige Nachweise: `review/unified_gui_implementation/20261027/REPORT.md`.

| Vorhandene Gruppe | Abhängigkeiten | Neuer Ort |
|---|---|---|
| Quelle: Typ, RTSP-URL, freigegebene Verzeichnisse, Dateien, Metadaten | capture/session, source, files, info; Auswahl ist keine Produktivfreigabe | links, Quelldetails nach Öffnen einklappbar |
| Erfassung starten, pausieren, fortsetzen, Quelle öffnen/schließen | bestehende Backend-Sitzung; keine neue Client-Zustandsmaschine | zentrale Kopfleiste, nur nächste sinnvolle Hauptaktion |
| Polygon zeichnen, Punkte und Flächen bearbeiten | normalisierte Koordinaten im SVG über tatsächlichem Bild | links und im Bild; gesperrt während Erfassung |
| Richtung, Tempo, Stillstand, Passagelinie, Zeitfenster | bestehendes config-Objekt; Änderungen erst durch Fortsetzen | Richtung direkt, weitere Regeln eingeklappt |
| Benannte Vorlagen speichern/laden | configs, source-config; Speicherung aktiviert nichts | links, einklappbar |
| Vorschau, Medienpause, Seek, Bildschritt | native Datei oder vorhandener interaktiver Decoder; getrennt von KI-Pause | unter zentralem Bild; Zusatznavigation eingeklappt |
| Interaktive und historische Overlays | bestehende Sitzung oder ausgewählter A/B-Lauf, nie vermischen | ein Bild; Herkunft sichtbar, Archivwahl nur bei Offline-Vergleich |
| Status, CPU/RAM, wirksame Konfiguration | vorhandene Diagnoseabfragen | wenige Betriebswerte rechts, Einzelheiten im Diagnosedialog |
| Vollständige Ereignishistorie, Pagination, Export | ein vorhandener Ereigniscursor und begrenzter Historienpuffer | Diagnose; kompakte aktuelle Beobachtungen rechts aus demselben Puffer |
| A/B-Auftrag, Fortschritt, Abbruch, Ergebnisse, Sichturteile | unveränderte Replay-/Review-Endpunkte, exklusive Modellnutzung | optionaler Offline-Arbeitsbereich rechts, Bild bleibt sichtbar |

## Zustände aus vorhandenen Backenddaten

- Keine verbundene Quelle: Quelle wählen/öffnen; Bereichseditor im Standardbetrieb ausblenden.
- Verbundene Quelle, keine aktive KI und noch keine Regelversion: Quelle bereit; einrichten, Modus wählen, starten.
- Verbundene Quelle mit aktiver KI: Erfassung läuft; Hauptaktion Pause, Bereichseingaben gesperrt.
- Verbundene Quelle mit pausierter KI und Regelversion: Erfassung pausiert; bearbeiten und fortsetzen.

Verbindungsaufbau, Fehler und laufender Offline-Auftrag sind technische Hinweise,
keine zusätzlichen fachlichen Erfassungszustände. Offline-Bearbeitung bleibt
explizit möglich, ohne eine produktive Quelle zu aktivieren. Medienpause ändert
den KI-Zustand nicht. Keine neue Speicherung von Statusflags oder Konfiguration.

## Umsetzung und Prüfung

Eine `monitor.html`, eine `monitor.css`, ein `monitor.js` aus den bisherigen
Komponenten; alten eigenständigen Monitor-Bildrenderer im Browser entfernen.
Der externe Monitor-Endpunkt/Publisher bleibt unverändert. `/capture`, `/capture/`
und `/` leiten auf `/monitor` um. Interne `/api/v1/capture/*` bleiben unverändert.
Browsertests: beide Desktopgrößen, alle vier Zustände, beide Quelltypen,
lange Historie, Quellfehler, Editor-/Bildgeometrie, Diagnose/Export sowie A/B.
Keine Inferenz- oder Produktivkonfiguration verändern.
