# Erfassungsbereiche / WebGUI / Replay – Implementierungsprüfung

Datum: 2026-10-26. Issues #48/#59/#60/#61, PR #62 auf PR #58.
**Technische Implementierungsprüfung, keine nachgewiesene Feldqualitätsverbesserung.**
Originalvideos und frühere Experimente bleiben unverändert. Das lokale
Live-Arbeitsprotokoll wird gemäß korrigiertem Betreiberauftrag nicht veröffentlicht.

## Vorabgrenze und Eingaben

Die erste Codeprüfung verwendet deterministische Detector-/OCR-Doubles, aber
echte ffmpeg-Decodierung, ByteTrack, CapturePolicy/MomentStore/Scheduler/BibFlow,
HTTP-Server, Dateipersistenz und Chromium. Dadurch sind Auswahl und Datenfluss
prüfbar, ohne Modellfehler als Referenz zu verwenden. Synthetisches Testvideo:
320×240, 10 fps, zwei Sekunden rote Fläche; Erzeugung und Fälle vollständig in
[racevision/test_workbench.py](../../../racevision/test_workbench.py).

Die Bedienprobe mit echtem Bild wählt `source_0000.mkv` aus dem früheren
Ski-Startversuch, +15 s. Kein Erkennungslauf und keine fachliche A/B-Studie auf
diesem Video gestartet. Originalidentität:
SHA-256 `527e93a3deb65a6dc332dc658159617944dec272b7d27690f16ffa2233dec65d`,
62.549.649 Bytes; vorhandenes [Quellmanifest](../../../artifacts/ski-start-20261006-sources.json).
Lokales Beispiel: `/home/tori/race-vision-ski-start-20261006/recordings/source_0000.mkv`.
Die Originalaufnahme ist weiterhin nur lokal nachgewiesen (#53).

Separater Modell-Smoke: selbst erzeugtes weißes Bild mit gedrucktem „507“;
vorhandene RT-DETRv2-/docTR-V7-/PARSeq-Caches, keine neuen Modelle oder Downloads.
Das prüft Aufruf, Pixel-/Koordinatenvertrag und Serialisierung, keine sportliche
Personen- oder BIB-Erkennungsqualität.

## Befunde

- Polygon zeichnen, Punkte hinzufügen/entfernen, Richtungspfeil ziehen,
  Passagelinie, Speichern/Laden und vollständiger GUI-A/B-Ablauf in Chromium
  automatisiert geprüft. Native Bildgröße und SVG deckungsgleich auch im
  schmalen Fenster. Echte Videobilder bei 1500×1050 und 620×950 geprüft;
  [breite Ansicht](editor-real-video-wide.png), [schmale Ansicht](editor-real-video-narrow.png),
  [Bedienreceipt](real-gui-check.json). Sichtung durch Codex, keine BIB-Ground-Truth.
- Erste Sichtprüfung: Pfeilkopf neben Endpunktgriff zu wenig deutlich. Zusätzliche
  Spitze im Pfeilverlauf ergänzt und erneut gesichtet. Die abgebildeten Tafeln
  zeigen die korrigierte Fassung; der frühere Befund bleibt hier dokumentiert.
- Richtung unklar bei kurzer Historie, spätere Gegenrichtung und Wiederzulassung;
  Stillstand auf Weglänge statt irreführendem Netto-Nullweg; überlappende
  ODER-Bereiche und unabhängige Linienereignisse getestet.
- Synthetische 10:1-Auswahl: ein zugelassener Track erzeugt einen Moment, zehn
  Außen-Tracks vermeiden Basisaufträge. Alle elf Boxen bleiben für Attribution
  erhalten. Kein Beleg einer 10:1-Modellkapazität oder einer richtigen BIB.
- Referenz und konfigurierte Variante decodieren tatsächlich neu; konfigurierte
  Außenfläche verhindert OCR-Aufträge, Originalvideobytes bleiben identisch.
  Keine unabhängige reale BIB-Quote daraus ableiten.
- Nichtnull-PTS-Ausschnitt, zusätzliche Videoablagen, Pfad-/Symlinkgrenzen,
  Cross-Origin-Schreibschutz, Abbruch/Neustart, Live-Linienprotokoll und
  historische Revisionsurteile getestet. OCR-Ausnahmen und Restqueue bekommen
  terminale Auftragsausgänge; fehlgeschlagene Läufe bleiben erhalten.
- [Modell-Smoke](model-smoke/result.json): null Personen auf synthetischem
  Zahlenbild, eine OCR-Textevidenz „507“. Aufrufzeiten 0,244 s Detektion und
  0,115 s OCR, sechs Threads. Einzelaufruf, keine Kapazitäts- oder Qualitätsaussage.

## Tests, Fehlschläge und Grenzen

[65er-Regression](regression-65.txt) und erste [sieben Integrationsfälle](integration-7.txt)
bestanden. Ein zuvor ergänzter Live-Test scheiterte zunächst, weil der Test
Roh-JSON ohne Validierung direkt in den internen Zustand setzte (`enabled`
fehlte): [Fehlerausgabe](integration-first-failure.txt). Der Test nutzt jetzt
wie die GUI den Aktivierungsweg. Das ist ein Testfixture-Fehler, kein als
behoben ausgegebener Produktfehler. Der uncommittete Zwischenstand selbst wurde
nicht vollständig archiviert; Ursache und minimale Abweichung sind dokumentiert.

[Erste Vollsuite](full-suite-first.txt): 356 Tests, sechs Fehlschläge und ein Fehler.
Vier Installations- und ein CLI-Test benötigten `.venv` am Worktree-Pfad; ein
Localizer-Test versuchte einen LFS-Zeiger als Modell zu laden. Vorhandene Umgebung
verknüpft und ausschließlich lokale LFS-Modellbytes ausgecheckt; die betroffenen
[41 Tests bestehen](recovered-41.txt). Keine neue Installation/Modellbeschaffung.

Der verbleibende Rechte-Test
`racevision.test_live_check.TestCheckCommand.test_valid_file_shows_effective_config_and_passes`
scheitert auch auf unveränderter PR-58-Basis `1851575`: temporäres Verzeichnis
für Dienstkonto `racevision` nicht schreibbar. [Basisgegenprobe](baseline-permissions.txt).
Nicht im Rahmen dieser Funktion umgeschrieben; keine vollständig grüne Vollsuite behauptet.
ResourceWarnings bei älteren HTTP-Fehlertests sind in Rohlogs erhalten.

Spätere gezielte [53er-Suite](latest-53.txt), [abschließende Regression](final-regression.txt)
und [OCR-Fehlerpfad](inference-failure-regression.txt) sind separat dokumentiert;
Tests enthalten keine behauptete globale Erkennungsgenauigkeit.

## Reproduktion

```bash
# Bestehende, passende Umgebung; keine Installation durch diesen Testaufruf.
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
  .venv/bin/python -m unittest racevision.test_workbench racevision.test_capture_regions \
  racevision.test_live racevision.test_live_monitor racevision.test_moments racevision.test_scene -q

# Optionaler echter Komponententest, nur mit vorhandenen Caches:
PYTHONPATH=. HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
DOCTR_CACHE_DIR=/home/tori/race-vision-live-v2/cache/doctr \
  .venv/bin/python review/capture_model_smoke.py /tmp/neuer-smoke-ordner
```

[Browser-Integration](../../../review/test_capture_gui.cjs) wird durch den
Python-Testserver gestartet. Die zusätzliche
[Realbild-Bedienprobe](../../../review/test_capture_real_video.cjs) nutzt eine
isolierte Entwicklungsinstanz auf 8781, wählt ausdrücklich nur ein Standbild
und speichert `gui-bedienprobe`; sie startet keine Inferenz. Dort enthaltene
Pfade sind lokale Beispiele. Erneute Sichtproben schreiben in einen neuen
Ausgabeordner, zum Beispiel:

```bash
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
  node review/test_capture_real_video.cjs http://127.0.0.1:8781 \
  race-vision-ski-start-20261006/recordings source_0000.mkv 15 /tmp/neue-sichtprobe
```

Eingabevideo und Modellcaches sind Voraussetzungen.
Der installierte Dienst auf 8780 und seine Konfiguration wurden nicht verändert.
Die Entwicklungsinstanz wurde auf Betreiberwunsch im LAN verfügbar gemacht;
`/capture/` liefert dort nach Prüfung HTTP 200. Keine neue Deploymentfreigabe.

Codeversionen: Regelkern `153cf61`; vollständiger Implementierungsstand ist der
Commit dieses Berichts in PR #62. Der Modell-Smoke hält den damals uncommitteten
Versionsstatus explizit fest. Die Replay-Laufmanifeste speichern zusätzlich
SHA-256 der verwendeten Python-Quellen; kein verschwiegenes Modelltraining.

## Sicherung und ausstehende fachliche Prüfung

Kleine Berichte, Skripte, Testlogs, Bildtafeln und synthetische Eingabe in Git;
Dateiidentitäten im begleitenden Manifest. Keine Originalvideos oder großen
LFS-Archive übertragen. Keine weiteren Wettkampfvideos ungefragt als neue
Qualitätsstichprobe ausgewählt. Linda/Erdmannsdorf/Oederan und Szenen mit vielen
Zuschauern, Rückläufern, Überlappungen und Stillstand sind nun nach manueller
GUI-Auswahl prüfbar; diese fachlichen Versuche sind noch ausstehend.
Weniger OCR im synthetischen Test ist keine belegte Verbesserung der Meldungen.

### Ergänzung: abschließender Default-Abgleich und externe Sicherung

Replay verwendet nun ausdrücklich dieselben 120 s Attributionshistorie und
denselben aus der Konfiguration abgeleiteten Scheduler-Verfall wie Live.
Diese Parameter sowie Capture-/Aggregations-/Modell-Producer sind Teil des
Laufmanifests und der Vergleichskompatibilität. Der sequenzielle Offline-
Zeitmodus bleibt getrennt vom Livebetrieb. [Erneute Replay-Regression](replay-final.txt).

Die siebzehn zum Commit `91df700` gehörenden Nachweisdateien wurden vollständig
von GitHub in ein separates Verzeichnis zurückgeladen und SHA-256-identisch
geprüft: [Restore-Receipt](github-restore.json). Originalvideos sind davon
nicht umfasst. Spätere Ergänzungen referenzieren diesen datierten Nachweis;
das Receipt behauptet keine Sicherung bislang unveröffentlichter Bytes.
