# Abnahme der Entwicklungsübergabe – 29.10.2026

**Ergebnis: Die technische Weiterarbeit nach GitHub-Clone ist nachgewiesen.**
Installation, 369 Regressionstests einschließlich drei Browserprüfungen,
15 gespeicherte Aggregationszustände und der tatsächliche Dateidienst mit frisch
bezogenen Personen-/OCR-Modellen funktionieren ohne private Linda-Dateien.
Dies ist keine Freigabe der BIB-Erkennungsqualität oder aller historischen Experimente.

## Geprüfter Stand und Isolation

Nach Merge von [PR64](https://github.com/richtertoralf/race-vision/pull/64)
wurde GitHub-`main` mit `GIT_LFS_SKIP_SMUDGE=1` in ein separates Verzeichnis
geklont: Commit `52ba738933174153b8c643494eac13870a927959`.
Anwendungscode, Requirements, Konfigurationsvorlagen und Tests stammen vollständig
aus diesem Clone. Anwendungscode unverändert gegenüber PR62 / `d37d9a1`.

Eigene echte `.venv`, kein Symlink, keine System-/User-Site-Pakete, kein altes
`PYTHONPATH`. CPU-PyTorch/torchvision und Runtime-Pakete frisch installiert;
eigene Playwright-Installation und eigener Chromium-Download. Modellcaches vorher
leer und ausschließlich unter `debug/dev/cache/` des Clones. Keine alte
unversionierte Datei und keine private Testaufnahme als Voraussetzung verwendet.

Getestet auf Ubuntu26.04.1/x86_64, Python3.14.4, CPU. Es ist ein unabhängiger
Checkout/venv auf demselben Linux-Rechner, **keine neu installierte Betriebssystem-VM**.
FFmpeg/Node/Systembibliotheken waren bereits installiert; deren Installation wurde
nicht erneut ausgeführt. Die konkreten Einrichtungsbefehle stehen ausschließlich
in [DEVELOPMENT.md](../../../../docs/DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg).
Der Zugriff auf das private GitHub-Repository und Internet für Pakete/Modelle sind
explizite Voraussetzungen. `pip-freeze.txt` erhält den aufgelösten Paketstand;
direkte Pins allein garantieren keinen beliebig später identischen Resolverstand.

## Ausgeführte Prüfungen

| Prüfung | Ergebnis und Grenze |
|---|---|
| CPU-Abhängigkeiten und `pip check` | installiert; keine defekten Requirements |
| Portabler Testsatz aus DEVELOPMENT | **369 Tests /116,264s, OK, keine Skips**; einschließlich Browserfälle für Monitor, Editor/Replay und einheitliche Erfassung |
| Historische v3-Zustände | **15/15 reproduziert**; belegt bestehende Fehler, keine Korrektur |
| Tatsächlicher Modellstart | RT-DETRv2 und docTR db_mobilenet_v3_large/parseq frisch geladen; Quellen, Größe und SHA-256 in `environment-models.json` |
| Dateiquelle | per dokumentiertem FFmpeg-Befehl erzeugtes H.264-Testbildvideo,12s,640×360,10fps; keine Linda-Datei |
| Laufende Analyse | tatsächliches Analysebild und analysierter Framezähler vorhanden, Modus `test` |
| Pause/Fortsetzen | KI pausiert; Vorschau steigt von Medienzeit0,8 auf1,4s; Fortsetzen erzeugt neuen Run und neues Analysebild |
| Tatsächlicher Browser am Modell-Dienst | `Erfassung läuft`→`Erfassung pausiert`; Polygonzeichnung freigegeben;1920×1080, Seitengesamthöhe1080, keine JavaScript-Fehler |
| Dienste | ausschließlich eigener Prozess auf127.0.0.1:18782 gestartet und beendet; vorhandene PIDs524730/972396 mit unveränderter Startzeit |

Browser-Regressionen verwenden kontrollierte Detektor-/Leser-Fixtures; der separate
Dateidienst lädt die echten Modelle. Das synthetische Bild enthält keine Athleten:
kein Nachweis korrekter Personen-/BIB-Erkennung daraus. Keine neue Linda-Testkampagne.
Ein echter RTSP-Server war für diesen Übergabetest nicht vorgesehen. Die optionale
MediaMTX-Prüfung und der historische LFS-BIB-Checkpoint-Test sind ausdrücklich
nicht Bestandteil des portablen Testsatzes. Sie werden nicht als bestanden gezählt.

`runtime-smoke.json` erhält API-Zustände ohne Bildbytes. Die für diesen Nachweis
verwendeten Clients `smoke.py` und `browser-smoke.cjs` liegen bei. Zum gezielten
Wiederholen nach Start des dokumentierten Dienstes aus der Repositorywurzel:

```bash
mkdir -p debug/handoff
.venv/bin/python review/manual_linda_status/20261028/fresh-clone/smoke.py
PLAYWRIGHT_MODULE="$PWD/debug/dev/browser/node_modules/@playwright/test" \
PLAYWRIGHT_BROWSERS_PATH="$PWD/debug/dev/browser-cache" \
node review/manual_linda_status/20261028/fresh-clone/browser-smoke.cjs
```

Diese Clients ändern nur den ausdrücklich dafür gestarteten Dienst auf18782.
Nicht gegen eine laufende Veranstaltungsinstanz einsetzen. Der Browser-Client
schreibt ein lokales Bild des synthetischen Tests, das nicht versioniert wird.

## Gefundene Fehler und Korrekturen

1. Der neue Installationsbefehl in PR64 enthielt `https://pypi.org` ohne `/simple`.
   Installation scheiterte mit fehlenden Paketversionen. Korrigierter Index
   `https://pypi.org/simple` installiert erfolgreich; Anleitung korrigiert.
   Beide Installationsprotokolle bleiben lokal im separaten Clone erhalten.
2. Zwei erste API-Smoketest-Clients verwendeten versehentlich GET statt POST für
   `acquisition/pause`. Erwartete HTTP400-Antwort; Client auf POST mit `{}` korrigiert.
   Die zwischenzeitliche Vermutung eines frühen View-Fehlers war falsch.
   Keine Änderung am Server. Korrigierte Prüfung erfolgreich.
3. Ein erster Umgebungsmanifest-Aufruf lief mit Systempython statt der neuen venv
   und brach bei der Pfadprüfung ab. Korrigierter Aufruf mit `.venv/bin/python`;
   maßgeblich ausschließlich dessen hier gespeichertes Manifest.
4. Zwei `ResourceWarning` zu absichtlich getesteten HTTP503/404-Antworten im
   Regressionstest; Testprozess Exit0, keine fehlgeschlagenen Assertions.

Fehlversuche sind keine Modell-/Erkennungsfehler. Vollständige Downloadlogs,
Browserbild, Modellcaches, Testvideo und erzeugte Runs bleiben lokal unter
`/home/tori/race-vision-handoff-20261029/debug/`; hier liegen nur kleine technische
Nachweise. Kein Modellgewicht oder Video wird zusätzlich nach GitHub hochgeladen.

## Verbliebene lokale Stände und Abgrenzung

`worktree-audit.json` und `other-checkouts.json` dokumentieren den geprüften
Checkout-Bestand vor dem Abschlusscommit. Alle aufgeführten HEADs sind in
Remote-Branches enthalten. Die PRs36/50/57 bleiben absichtlich offen; deren
experimentelle Verfahren sind keine Voraussetzung des aktuellen Anwendungsstarts.

Zwei alte Arbeitsverzeichnisse enthalten weiterhin lokale Änderungen:

- `race-vision-overlay-0.1.4` auf9848496: älterer Entwurf für Teilnehmernamen-
  Overlay samt Tests/Dokumentation. Nicht Bestandteil der aktuellen einheitlichen
  GUI, nicht für ihren Start erforderlich, nicht in diesem Auftrag integriert.
  Kein Nachweis einer externen Sicherung dieses uncommitteten Entwurfs. Die
  Dateien bleiben erhalten; eine spätere Übernahme wäre eine eigene fachliche
  Entscheidung, insbesondere bezüglich Teilnehmerauflösung im Consumer.
- `race-vision` aufd3752a0: lokale Option `--allow-configured-threads` im alten
  Live-v2-Versuchsskript. Bereits als historische Arbeit in PR36 und
  [Experimentprovenienz](../../../../docs/EXPERIMENT_PROVENIENZ_20261007.md)
  dokumentiert; nicht in den normalen Dienst eingebunden. Lokale Biathlon-/
  Annotationsartefakte ebenfalls erhalten, keine pauschale Bereinigung.

`retained-local-drafts.json` hält Identitäten der geänderten alten Dateien fest;
ein Hash ersetzt keine externe Sicherung. Diese Ausnahmen sind **keine fehlenden
Laufzeit-/Entwicklungsvoraussetzungen** für den nachgewiesenen aktuellen main-Stand.
Die Dokumentationskorrektur und dieser erst nach Merge mögliche Nachweis werden
als zusammengehöriger Dokumentationsfolge-PR veröffentlicht. Keine zusätzliche
Anwendungsfunktion und keine automatische Übernahme alter Experimente.

Die externe Sicherung sämtlicher privater Originale bleibt separat in#53 offen.
Ein neuer Agent kann die Anwendung ohne diese Daten entwickeln und testen;
vollständige visuelle Linda-Nachprüfung erfordert ihre gesonderte Bereitstellung.
Nächste fachliche Schritte stehen im
[Entwicklungsstand](../../../../docs/ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme).
