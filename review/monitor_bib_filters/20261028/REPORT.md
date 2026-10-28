# Monitor: BIB-Liste filtern – 28.10.2026

## Auftrag und Grundlage

GUI-only-Erweiterung der bestehenden einheitlichen `/monitor`-Ansicht auf
`feat/capture-regions-replay`, Ausgangs-HEAD
`57a923f1fed16437cc7cb57307d5d646b905db3b` mit bereits uncommittierter
GUI-/Sitzungsimplementierung. Der Ausgangsstand der betroffenen Dateien liegt
in `before.tar.gz`; `baseline.json` nennt die Dateien. Frühere Nachweise unter
`review/gui_workflow/20261028/` bleiben unverändert.

Frage: Kann die rechte Liste tatsächliche Lesungen und plausible BIBs getrennt
anzeigen, ohne Ereignisse oder BIB-Regeln zu verändern? Vergleichsgrundlage
sind kontrollierte API-Ereignisse, dokumentierte Capture-Zeitpunkte und die
bestehenden Datei-/Replay-Regressionen. Keine Aussage zur OCR-Genauigkeit.

## Änderung

- Drei Filter: **Erkannt** (Standard), **Plausibel**, **Alle**; zusätzliche
  standardmäßig aktivierte Checkbox **Nur relevante Personen**.
- Eine Karte je Track im aktuellen/letzten Abschnitt. Lesungen und
  Statusänderungen aktualisieren diese Karte, neueste Änderungen oben.
  Plausibilität wird ausschließlich aus bestehenden Modellmeldungen gelesen.
  Konkurrierende OCR wird zusätzlich angezeigt, nicht als neuer Modellentscheid.
  Eine reine Lesung ohne Statusmeldung bleibt ausdrücklich ohne BIB-Status.
- Reine Leer-/Versuchsmeldungen verschwinden aus **Erkannt**. **Alle** ohne
  Checkbox zeigt auch solche Tracks. 30 Karten zunächst, weitere nachladbar;
  Liste scrollt selbst, Videobild bleibt stehen.
- GUI verwendet bereits vorhandene `observe/events`, `observe/tracks`,
  `observe/runs` und Analysepakete aus `capture/view`. Laufmetadaten binden
  Track-Snapshots an Quelle und Konfigurationsversion. Kein neuer API-Endpunkt.
- Relevanz ist an den Bildzeitpunkt der angezeigten Evidenz gebunden. Kein
  Fortschreiben der aktuellsten Position auf frühere Lesungen. Ohne aktive
  Bereiche gilt die dokumentierte Gesamtes-Bild-Regel, belegt durch identische
  Quelle/Konfigurationsversion der Laufmetadaten.
- Track-Lifecycle und Identitätsresets sind in der Diagnose sichtbar. Frühere
  OCR darf nach Reset nicht die neue Evidenzphase beschriften. Diagnose und
  JSON-Export bleiben ungefiltert; Export ergänzt beobachtete Relevanz,
  Track-Snapshots und Laufmetadaten.

Geändert wurden für diesen Auftrag `static/monitor.html`, `static/monitor.js`,
Browserprüfungen sowie Dokumentation. Bestehendes CSS genügt. Backend,
Erkennungsmodelle, OCR, Aggregation, API-Daten und Konfiguration unverändert.
`backend-verification.json` vergleicht sechs Kernmodule mit dem vorherigen
GUI-Nachweis. Beide Dienste liefen mit denselben PIDs weiter; keine Neustarts.

## Tests und Gegenbefunde

- `test-1.txt`: 13 Tests, ein fehlgeschlagener Browser-Assert. Test stand nach
  Pagination weiterhin auf alter Historienseite. Korrigiert durch explizites
  Aktivieren von Folgen, kein Löschen oder Verbergen von Ereignissen.
- `test-2.txt`: 34 Tests, eine echte GUI-Regression erkannt: ohne aktive Bereiche
  erzeugt der vorhandene Backendpfad keine einzelnen Capture-Entscheidungen.
  Strikte Behandlung aller fehlenden Entscheidungen als unbekannt ließ die
  Standardliste leer. Korrektur: vorhandene Gesamtes-Bild-Regel berücksichtigen,
  gebunden an den tatsächlichen Abschnitt, keine neue Relevanzheuristik.
- `test-3.txt`: 34 Tests bestanden (54,393 s): Monitor, UnifiedSession, Workbench.
  Browser: sechs Filterkombinationen; verzögerte Bestätigung; Rücknahme;
  konkurrierende Lesung; Identitätsreset; späte alte Lesung; Relevanz von
  früherem Bild trotz später irrelevanter Position; Snapshot-Wiederherstellung;
  führende Null unverändert; 30/60-Karten-Nachladen und vollständiger Export.
- 16 Layoutkombinationen: vier Bedienzustände × Datei/RTSP × 1920×1080 und
  1366×768, über 1.000 Historieneinträge. Hauptseite ohne Desktop-Scrollen,
  Videobild sichtbar. Screenshots und Rohbefunde in den Testunterverzeichnissen.
- `final-tests.txt`: erneute Monitor-/UnifiedSession-Prüfung nach Absicherung
  der Quellen-/Konfigurationsbindung: 22 Tests bestanden (42,780 s).
- `development-browser.txt`, `development-filters.txt`: read-only-Prüfung der
  bestehenden Entwicklungsinstanz auf Port 8781, reale Linda-Zielkamera-Vorschau,
  Filtersteuerung und beide Desktopgrößen. Vorher/Nachher-Erfassungskonfiguration
  unverändert. Keine Erfassung gestartet, keine Modelle zusätzlich ausgeführt.
- HTTP-503/404-ResourceWarnings stammen aus vorhandenen Fehlerpfadprüfungen;
  sie werden im Rohprotokoll erhalten und sind keine fehlgeschlagenen Assertions.

Synthetische Ereignisse prüfen Darstellungssemantik, nicht die tatsächliche
Qualität von OCR oder Personenzuordnung. UnifiedSession nutzt echten Dateidecoder
mit deterministischen Modellsubstituten. Der Linda-Check prüft Originalbilder
im Browser; kein neuer Feldtest und kein physischer RTSP-Kameratest.

## Grenzen und verworfene Ansätze

Die bestehende API bietet in BIB-Ereignissen keine vollständige historische
Relevanz. Polling kann relevante Bildzeitpunkte verpassen. Nach spätem Öffnen
oder Neuladen können deshalb korrekt gelesene BIBs bei aktivem Relevanzfilter
fehlen: Anzeige **Relevanz nicht dokumentiert**, Zähler und abschaltbarer Filter.
Zeitliche Nachbarschaft oder aktuelle Polygonlage sind ausdrücklich kein
Ersatznachweis. Die Cache-Zeitauflösung entspricht der Millisekundenrundung der
Ereignis-API; es wird keine längere Zeittoleranz angenommen.

Die Browserhistorie, Track-/Relevanz-/Laufpuffer sind begrenzt (100.000); bestehende
Dienst-Retention gilt weiterhin. **Alle** bedeutet alle aktuell verfügbaren
Trackkarten des Abschnitts, nicht eine automatische Rekonstruktion aller
Archivläufe. Dauerhafte Originalereignisse unter `runs/` werden nicht verändert.
Ein API-Ringverlust wird weiterhin in der Diagnose gemeldet.

Verworfen: zuletzt bekannte Relevanz rückwirkend anwenden; jede OCR-Lesung zur
plausiblen BIB erklären; irrelevante Tracks auf API-Seite löschen; neue Pipeline
oder zusätzliche historische Inferenz. Unnötig: neue CSS-/Backend-Komponenten.

## Reproduktion und Sicherung

Vorhandene Umgebung: `.venv` des Entwicklungsrechners, bestehendes Playwright.
Keine Installation neuer Abhängigkeiten. Beispielaufruf auf diesem Rechner:

```bash
GUI_TEST_OUTPUT=/tmp/race-vision-filter-check \
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
.venv/bin/python -m unittest racevision.test_live_monitor racevision.test_unified_session racevision.test_workbench -q
```

`review/check_monitor_bib_filters.cjs BASE_URL OUTPUT_DIR` prüft die laufende
Entwicklungs-GUI ohne Steuerbefehle an die Erfassung. `source-snapshot.tar.gz`
sichert Code/Tests/Dokumentation des Abschlussstands; `source-manifest.json`
enthält Dateihashes. `artifacts.sha256` enthält Nachweishashes. Archive werden
lokal vollständig gelesen und mit den Quelldateien verglichen.

Originalvideos werden nur referenziert, nicht kopiert oder verändert. Die im
Linda-Vorschaucheck verwendete Datei ist in der vorherigen Untersuchung samt
SHA-256 dokumentiert. Alle neuen Nachweise sind **nur lokal gesichert**; kein
GitHub-Push, keine externe Restore-Prüfung und keine Produktionsfreigabe.

Sicherungshinweis: Der erste Snapshotversuch erwartete irrtümlich eine
`pyproject.toml`; dieses Repository verwendet `requirements.txt` und
`requirements-ocr.txt`. Der abgebrochene Teilstand bleibt als
`source-snapshot-incomplete.tar.gz` erhalten. Der vollständige Snapshot verwendet
die vorhandenen Requirements-Dateien.
