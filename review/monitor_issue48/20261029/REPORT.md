# Issue48: direkte Bereichbearbeitung und lesbare BIB-Labels

29.10.2026. **Implementiert und automatisiert geprüft; Betreiberabnahme offen.**
Ausgangsstand `6043fd353eb39c2c26aa42ae28a2c1d900fa3d2f`, Branch
`fix/monitor-region-edit`. Eigenes Arbeitsverzeichnis, damit Änderungen an
statischen Dateien nicht sofort im bestehenden Entwicklungsdienst wirksam werden.
Kein Deployment, keine Änderung produktiver Konfiguration oder Originaldaten.

## Änderung und Abgrenzung

- Direkt sichtbares **Bereich bearbeiten** in der Kopfleiste nutzt die vorhandene
  `acquisition/pause`-API. Erst nach bestätigter Pause wird der Editor freigegeben.
  Laufende Befehle sperren widersprechende Bedienung und veraltete Pollantworten.
- **Übernehmen & Erfassung fortsetzen** sendet den Entwurf an die vorhandene
  Resume-API, ohne Vorlagenspeichern. Der bestehende Abschnittswechsel erhält
  historische Tracks/Evidenz und beginnt neue; keine Änderung dieses Backends.
  Unfertige Polygone müssen vor dem Fortsetzen abgeschlossen werden.
- BIB im Browser-SVG mit22px, Track-ID mit13px, dunkle Hintergrundfläche und
  Bildrandbegrenzung. ✓ bedeutet Modellstatus `plausible`, ? vorläufig. Farben
  zeigen weiterhin Relevanz, nicht Richtigkeit. Personen ohne BIB behalten ihre
  Track-ID. Derselbe Renderer gilt für aktuelle und gespeicherte A/B-Ergebnisse.
- Keine Änderung an Personen-/OCR-Modellen, Tracking, BIB-Evidenzregeln,
  Scheduler, Consumer-APIs, Filterlogik oder Test-/Produktivtrennung.

Primäre Bedienanleitung: [CAPTURE_REGIONS.md](../../../docs/CAPTURE_REGIONS.md).
Der historische Befundbericht vom29.10. bleibt unverändert; dies ist die spätere
Umsetzung seiner beiden kleinen GUI-Anforderungen, keine neue Qualitätsbewertung.

## Prüfungen und Nachweise

**34 Tests in54,555s erfolgreich**, einschließlich der drei vorhandenen und
erweiterten Browserprüfungen. Anschließend ein gezielter zusätzlicher Durchlauf
des Dateibrowserfalls mit neuer Assertion gegen unfertiges Polygon.

```bash
export PLAYWRIGHT_MODULE="$PWD/debug/dev/browser/node_modules/@playwright/test"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/debug/dev/browser-cache"
.venv/bin/python -B -m unittest racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session
.venv/bin/python -B -m unittest \
  racevision.test_unified_session.UnifiedSessionTest.test_unified_browser_capture_pause_resume_and_aliases
```

Umgebung gemäß [DEVELOPMENT.md](../../../docs/DEVELOPMENT.md): Python3.14.4,
Playwright1.64.1/Chromium156, FFmpeg8.0.1. Tatsächlich wurde die bereits unabhängig
eingerichtete venv samt Browser aus `race-vision-handoff-20261029` verwendet;
Anwendungsimporte und statische Dateien stammen aus dem Issue48-Worktree.
Keine neue Paketinstallation oder Übernahme unversionierter Anwendungsteile.

| Prüfbereich | Ergebnis |
|---|---|
| Vier Bedienzustände × Datei/RTSP ×1920×1080/1366×768 | Aktionen sichtbar; Hauptseite ohne vertikales/horizontales Scrollen, auch bei langer BIB-Historie |
| Direkte Bearbeitung, beide Quellarten | erfolgreiche/verzögerte/abgelehnte Pause; Editor vorher gesperrt, danach freigegeben; Modus bleibt erhalten |
| Fehler beim Fortsetzen | Pause und geänderter Entwurf bleiben erhalten; wirksame Regeln werden nicht vorab überschrieben |
| Tatsächlicher Dateidecoder mit kontrollierten Detektor-/Leser-Fixtures | Bild läuft während KI-Pause weiter; gleiche Verbindung, neuer Run und neue Konfigurationsversion, ohne Vorlagenspeichern; alte Run-Daten vorhanden |
| Unfertiges Polygon | Fortsetzen abgelehnt, Pause bleibt bestehen; nach Abschluss reguläres Fortsetzen |
| Labels | ein-, zwei-, vierstellige Kandidaten und Tracks ohne BIB; größere BIB-Schrift, dunkle Fläche, vorläufig/plausibel unterscheidbar; auch bei Boxen außerhalb der Bildränder vollständig im Bild |
| Vorhandene Funktionen | BIB-Filter/Statuswechsel, Historie/Export, BIB-Klickprüfung, tatsächlicher A/B-Decoder-Replay, Dateisprung, Medienpause, Testdaten-Abschirmung und späte OCR nach Pause weiterhin bestanden |

`tests.txt`, `unfinished-polygon-test.txt`, `layout-results.json` und
`filter-results.json` erhalten die Resultate. `source-manifest.json` identifiziert
die geprüften Änderungen, ergänzend zur Git-Version dieses Berichts.

![Synthetischer Darstellungstest bei1366×768](labels-1366.png)

Das Bild wurde visuell geprüft. Hintergrund, Boxen und BIBs sind kontrollierte
Testdaten; insbesondere „3221 ✓“ ist **kein Befund einer richtigen Erkennung**.
Eine echte RTSP-Kamera und private Linda-Videos wurden in diesem GUI-Auftrag nicht
neu analysiert. RTSP-Browserabläufe sind API-Fixtures, der Dateitest benutzt
echte FFmpeg-Frames. Die ergonomische Abnahme durch den Betreiber bleibt offen.

## Fehler, Entscheidungen und zurückgestellte Ansätze

- Kein fehlgeschlagener Anwendungstest. Zwei bekannte `ResourceWarning` entstehen
  bei absichtlich getesteten HTTP503/404-Antworten; alle Assertions erfolgreich.
- `gh issue view` scheiterte am alten Projects-Classic-Feld der vorhandenen CLI;
  Issue und Kommentare über REST gelesen. Kein Einfluss auf die Anwendung.
- Erster Worktree-Aufbau startete versehentlich LFS-Smudge. Nur dieser eigene
  Filter wurde beendet; Git entfernte seinen unvollständigen neuen Worktree.
  Erneuter Aufbau mit `GIT_LFS_SKIP_SMUDGE=1`, keine privaten Originale kopiert.
- Neue Pipeline, anderer Renderer oder zusätzliche Konfigurationsschicht nicht
  eingeführt: vorhandenes SVG und vorhandene Pause-/Resume-API genügen.
- Automatische Platzierung ohne überlappende Labels bei dicht gedrängten Personen
  ist nicht Bestandteil. Bildrandbegrenzung ist kein Nachweis kollisionsfreier Labels.
- Keine Verbesserung der BIB-Qualität behauptet. #41–#43 und#63 bleiben getrennt;
  die hier geänderte Darstellung korrigiert keine falsche Nummer oder Zuordnung.

## Nächste Abnahme

Nach gesonderter Bereitstellung des geprüften Branches: Linda-Datei in `/monitor`
öffnen, Erfassung im Testmodus starten, **Bereich bearbeiten**, Polygon/Pfeil
verändern, **Übernehmen & Erfassung fortsetzen**. Prüfen, ob Beschriftungen im
bewegten Originalbild ausreichend lesbar sind. Test auch an der Livequelle beim
nächsten kontrollierten Einsatz. Issue48 bis dieser Betreiberabnahme offen lassen;
kein automatischer Neustart der Entwicklungs-/Produktivinstanz durch diesen PR.
