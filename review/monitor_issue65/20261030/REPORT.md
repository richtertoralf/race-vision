# Monitor für Vereinshelfer: Issue65

30.10.2026, **implementiert zur praktischen Freigabe**. Branch
`feat/monitor-operator-workflow`, Basis `1f4ed58eceafc36e3430f6c9d8bc4248689cec8a`.
Verbindlich ist die letzte Betreiberpräzisierung vom29.10. im
[Issue65](https://github.com/richtertoralf/race-vision/issues/65).
Keine Bereitstellung auf bestehendem Entwicklungs-/Produktivdienst und kein Merge.

## Bedienung und technische Entscheidung

- Linke Einrichtungsfolge: Quelle, optional Bereich, optional Richtung; Modus
  und Start/Fortsetzen sind im festen linken Fußbereich. Quelldetails und
  Expertenparameter scrollen unabhängig. Testlauf-Vergleich und Diagnose bleiben
  in derselben Anwendung, bestehende SVG-BIB-Labels und Filter erhalten.
- Jeder Quellenstart ist neutral, auch bei vorhandenen Quellvorlagen. Der
  aktuelle Decoder bleibt bei „Neu einrichten“ verbunden, seine Medienpause
  und Position werden nicht verändert. Der vorhandene Generation-/Abschnittswechsel
  verwirft fremde alte OCR-Evidenz; historische Ergebnisse werden erhalten.
- Reset aus bereit/pausiert/laufend setzt Regeln und Modus auf neutrale Defaults
  beziehungsweise Test. Bei laufender Erfassung ist eine Bestätigung erforderlich;
  Abbrechen lässt den Lauf unverändert. Reset startet keine neue Erfassung.
- Richtung ohne gezeichnetes Polygon nutzt intern die vorhandene Ganzbildfläche;
  technische Regeln wie Stillstand ebenso. Keine Änderung des `RegionEvaluator`
  oder seiner Winkel-/Relevanzlogik. Bei mehreren Flächen gilt die Richtungswahl
  jeweils für die ausgewählte Fläche.
- Start/Fortsetzen schreibt weiterhin die bestehende immutable Konfigurations-
  version. Jeder Run besitzt eindeutige Run-ID, Quelle, Erstellungszeit,
  Versionshash und den tatsächlich verwendeten Regelsnapshot. Inhaltsgleiche
  Regeln dürfen dieselbe Version verwenden. Keine zweite Persistenzschicht,
  kein erforderlicher Vorlagenname. RTSP-Quellen in Run-Metadaten bleiben maskiert.
- Kopfstatus benennt Test ohne Consumer-API-Ausgabe, Live mit API-Freigabe,
  Pause und Quellzustand in Worten und Farben. Kein Consumer-Empfang behauptet.
  Wechsel zu Live gibt ältere Testdaten nicht nachträglich frei.
- Freiwillige OCR-Diagnose an Trackkarten verwendet vorhandene Versuchszähler;
  fehlende Zähler werden als undokumentiert benannt. Historische Karten werden
  als letzter Abschnitt bezeichnet. Ein Testlauf-Vergleich fragt vor dem Beenden
  einer geöffneten interaktiven Quelle nach.

Primärer Bedienvertrag: [CAPTURE_REGIONS.md](../../../docs/CAPTURE_REGIONS.md).
API-Ergänzung: `POST /api/v1/capture/acquisition/reset` unter bestehendem
JSON-/Origin-Schutz. Keine geänderten Consumer-Endpunkte, Modelle oder Scheduler.

## Reproduzierbare Prüfung

Installation und Browserpaket gemäß [DEVELOPMENT.md](../../../docs/DEVELOPMENT.md).
Aus Repositorywurzel:

```bash
PLAYWRIGHT_MODULE="$PWD/debug/dev/browser/node_modules/@playwright/test" \
PLAYWRIGHT_BROWSERS_PATH="$PWD/debug/dev/browser-cache" \
.venv/bin/python -B -m unittest racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session
```

Verwendet wurde der separate Issue65-Checkout mit der bereits isoliert installierten
Übergabe-venv (Python3.14.4), Playwright1.64.1/Chromium156 und FFmpeg8.0.1.
Keine zusätzliche Paketinstallation, keine privaten Linda-Dateien. Tests erzeugen
Videos/Konfigurationen selbst in temporären Verzeichnissen. Alte Dienste
(PIDs524730 und1579313) mit unveränderten Startzeiten kontrolliert.

| Prüfung | Nachweis |
|---|---|
| Desktop1366×768 und1920×1080 | vier Zustände × Datei/RTSP, lange Historie; kein Hauptseiten-Scrollen; Modus/Start links auch mit offener Quellenwahl |
| Datei, tatsächlicher Decoder | Vorschau und gleiche Verbindung beim Reset; Medienzeit läuft weiter; neue Abschnitte ohne manuelles Speichern |
| RTSP-Bedienung | API-Fixtures für alle Zustände, Reset bereit/pausiert/laufend und Bestätigung/Abbruch |
| Neutrale Öffnung | Datei und RTSP trotz gespeicherter Quellregeln neutral; vorhandene Dateien bytegleich |
| Automatische Versionierung | Run-Manifest mit Quelle/Zeit/Version und verwendetem Snapshot; alte Versionsdatei nach Reset bytegleich |
| API-Freigabe | echte Service-Tests: Testbeobachtungen nicht in öffentlichen Tracks/BIBs/Ereignissen/Lookup; Live-Beobachtungen abrufbar; keine rückwirkende Testfreigabe |
| Vorhandene GUI | Bereichbearbeitung mit KI-Pause, Vorlagenverwaltung/Löschung, BIB-Filter, BIB-Prüfdialog, Export, Dateisprung/Medienpause und A/B-Replay |

**38 Tests in62,520s erfolgreich**, einschließlich vier Browserprüfungen.
Ein zusätzlicher Operator-Browserlauf sichert den konsistenten Vorschautext
„Quelle bereit“ ab (`status-test.txt`). `tests.txt` enthält den vollständigen Lauf. `test-history.json`
erhält auch Fehlversuche unverändert als Text mit Prüfsumme; `source-manifest.json`
identifiziert die geprüften Dateien zusätzlich zur Git-Version dieses Berichts.

## Erhaltene negative Ergebnisse

Erster Lauf:35 Tests, zwei Browserfehler. Eine Erwartung enthielt noch den alten
Statuswortlaut; außerdem war die neue Richtungssektion versehentlich im
Offline-Arbeitsbereich verborgen. Beides korrigiert. Danach zweimal38 Tests
bestanden. Eine zusätzliche Stillstands-/Resetprüfung zeigte anschließend einen
weiteren Fehler: Backendregeln waren neutral, die Checkbox blieb wegen fehlender
Flächenauswahl optisch gesetzt. Das Zurücksetzen der Formularfelder ist korrigiert.
Die abschließende Prüfung bezieht sich auf diese Korrektur. Bekannte
ResourceWarnings aus absichtlichen HTTP404/503-Prüfungen sind im Testlog erhalten.

## Grenzen und Freigabe

Eine neue reale RTSP-Kameraprüfung oder manuelle Linda-Abnahme wurde nicht
vorgenommen. Browsertests verwenden kontrollierte Erkennungs-Fixtures; der echte
Dateidecoder und die tatsächliche API-Datentrennung werden getestet. Daraus folgt
keine Erkennungsquote. Keine privaten Bilder/Rohdaten veröffentlicht.

Die normale API-Freigabe ist kein Zustellungsnachweis. Livebilder während einer
Erfassungspause werden nicht nachträglich analysiert; Dateien können bewusst neu
geprüft werden. Vorlagen und historische Runs bleiben erhalten. Die praktische
Prüfung des PRs und seine Freigabe liegen beim Betreiber; kein automatischer Merge.

![Einrichtung bei1366×768 mit offener Quellenwahl](setup-1366.png)

Synthetisches FFmpeg-Testbild, keine private Wettkampfaufnahme.
