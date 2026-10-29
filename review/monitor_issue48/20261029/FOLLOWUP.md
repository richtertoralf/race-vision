# Nachprüfung: Leerbild und Löschung benannter Vorlagen

29.10.2026, Betreiberbefunde nach Bereitstellung von PR68 / `c636aea`.
**Implementiert und geprüft.** Vorheriger Bericht und Messergebnisse bleiben
unverändert. Keine Änderung an Erkennungsmodellen oder BIB-Entscheidungen.

## Befunde und Korrekturen

1. Beim Start ohne Quelle wurde die zuletzt gespeicherte aktive Geometrie auf
   dem Platzhalterbild gezeichnet. Der Editor war richtigerweise gesperrt,
   dadurch war die sichtbare Geometrie dort nicht löschbar. Das SVG wird nun
   ohne offene Quelle ausgeblendet. Im Offline-Arbeitsbereich bleibt es auf
   einem ausgewählten Video verfügbar. Keine gespeicherte Geometrie wird gelöscht.
2. Benannte Vorlagen konnten gespeichert/geladen, aber nicht gelöscht werden.
   **Vorlagen verwalten** steht jetzt unabhängig vom Bereichseditor auch ohne
   Quelle oder bei laufender Erfassung zur Verfügung. Auswahl und **Vorlage löschen**
   mit Bestätigung entfernen nur diese benannte Vorlage. Speichern/Laden bleibt
   an den bearbeitbaren Editor gebunden.

`POST /api/v1/capture/config/delete` verwendet vorhandene Schreibroute, Sperre,
Namensvalidierung und Origin-Prüfung. Entfernt werden ausschließlich
`workbench/configs/<name>.json` und `config-sources/<name>.json`.
`active.json`, `source-configs/`, `config-versions/`, Editorentwurf, Runs und
deren Ergebnisse bleiben erhalten. Das Löschen einer Vorlage bedeutet deshalb
nicht, dass eine Kamera ihre bereits übernommenen Bereiche verliert.

## Tests und erhaltene Fehlversuche

- `empty-source-tests-first.txt`: 34 Tests, ein Fehler. Der erste Versuch setzte
  `.hidden` direkt am SVG; das erzeugt dort nicht das erforderliche DOM-Attribut.
  Browserprüfung erkannte den weiterhin sichtbaren Bereich. Korrektur:
  `toggleAttribute('hidden', ...)` mit bestehender `[hidden]`-CSS-Regel.
- `empty-source-tests-second.txt`: Leerquellenprüfung erfolgreich; ein bisheriger
  Dateibrowser-Resize-Test scheiterte beim Vergleich zweier getrennt abgefragter
  Layoutstände. Die Messung erfolgt jetzt in einem gemeinsamen Browserausdruck
  mit Poll auf deckungsgleiche Bild-/SVG-Geometrie. Kein festes Schlafintervall und
  keine Lockerung der bisherigen Toleranz von weniger als einem Pixel.
- `followup-tests.txt`: **35 Tests in55,144s, alle erfolgreich**, einschließlich
  der drei Browserprüfungen. Die bekannten ResourceWarnings der HTTP404/503-
  Fehlerpfadtests bleiben im vollständigen Log sichtbar.

Zusätzlich geprüft: gespeichertes Polygon/Pfeil bei Start und nach Trennen
unsichtbar, nach Quellöffnung wieder sichtbar; Vorlagenlöschung ohne Quelle,
Abbrechen und Serverfehler; ungültige/unbekannte Namen, Traversal und fremder
Origin; Erhalt anderer Vorlagen, aktiver/sourcebezogener/historischer
Konfigurationen und laufender Vergleichsarbeit. Bestehende Datei-/RTSP-
Bedienzustände, Filter, A/B-Replay und Erfassungsabschnitte weiter geprüft.

Reproduktion aus Repositorywurzel nach [Entwicklungsinstallation](../../../docs/DEVELOPMENT.md):

```bash
PLAYWRIGHT_MODULE="$PWD/debug/dev/browser/node_modules/@playwright/test" \
PLAYWRIGHT_BROWSERS_PATH="$PWD/debug/dev/browser-cache" \
.venv/bin/python -B -m unittest racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session
```

Tatsächlich verwendet: eigener Issue48-Worktree, bestehende isolierte Übergabe-
venv (Python3.14.4), Playwright1.64.1/Chromium156, FFmpeg8.0.1. Voraussetzungen
und Grenzen wie im [ersten Prüfbericht](REPORT.md). Tests löschen ausschließlich
selbst erzeugte Vorlagen in temporären Testverzeichnissen, keine Betreiberdaten.
Der normale Dienst wurde während der Implementierung nicht verändert.
