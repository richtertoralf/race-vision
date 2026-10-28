# Konsolidierungsnachweise

Ausgangszweig `feat/capture-regions-replay`, HEAD `57a923f` plus lokale Änderungen
seit 27.10.2026. Maßgeblicher Abschlussbericht:
[GUI_LINDA_ABSCHLUSS_20261028.md](../../../docs/GUI_LINDA_ABSCHLUSS_20261028.md).

- `regression-1.txt`: Vollsuite, 371 Tests / 179,573 s; ein bekannter Rechte-Fixture-Fehler.
- `permission-fixture-tests.txt`: Korrektur des positiven Fixtures, 13 Tests erfolgreich.
- `pr58-merge.json`: tatsächlicher Merge des Zielbilds.
- Frühere Nachweise: `artifacts/gui-consolidation-20261028.manifest.json`,
  unveränderte Berichte in `review/{linda_video_integration,capture_overlay_fix,unified_gui_review,unified_gui_implementation,gui_workflow,monitor_bib_filters}`.

Archiv wiederherstellen, aus der Repositorywurzel:

```sh
git lfs pull --include artifacts/gui-consolidation-20261028.tar.zst
zstd -dc artifacts/gui-consolidation-20261028.tar.zst | tar -x
python3 review/archive_artifacts.py check artifacts/gui-consolidation-20261028.manifest.json --tree
```

Originalvideos und temporärer privater TLS-Testschlüssel sind ausgeschlossen.
Der Schlüssel des damaligen isolierten lokalen Transporttests ist keine
Voraussetzung für Modell-/GUI-Regressionen; bei Wiederholung ein neues lokales
Testzertifikat erzeugen. Das ausschließlich lokale Live-Protokoll wird nicht
veröffentlicht. Ungekürzte lokale Prozesslisten bleiben ebenfalls lokal.

- `manual-review-tests.txt`: 22 gezielte Tests einschließlich BIB-Klickprüfung erfolgreich.
- `manual-review-final.txt`: beide Browserprüfungen nach finaler Bilddimensionsbindung erfolgreich.
- `github-restore.json`: 543 Dateien des GUI-Archivs vollständig aus frischem GitHub-LFS-Download geprüft.
- `artifacts/gui-manual-review-20261028.manifest.json`: ergänzende Screenshots, Layout-/Filterbefunde und Exporte.


## Abschluss und vorhandene Linda-Läufe

- `pr62-merge.json`: GUI-Merge d37d9a1; `post-merge-tests.txt`: 22 bestandene Prüfungen.
- `development-activation.json`: kontrollierter Neustart nur der inaktiven Entwicklungsinstanz, 33 gespeicherte Dateien unverändert, Produktivprozess unverändert.
- `development-check.txt`, `development-filter-check.txt`: echte Linda-Vorschau und Filter auf Entwicklungsport 8781 read-only geprüft, ohne neue Inferenz.
- `manual-review-github-restore.json`: ergänzendes GUI-Archiv vollständig extern zurückgeladen und alle 44 Dateihashes geprüft.
- `existing-summary.json`, `loss-details.json`: vorhandenes 51-Minuten-Paar, identische Samples/Parameter und unterschiedliche Ergebnisse; keine neuen Läufe.
- `visual-check-plan.json`, `visual-checks.json`, `visual-checks/*.jpg`: vier gezielt ausgewählte Sichtprüfungen durch Codex, **keine repräsentative oder unabhängig menschlich freigegebene Ground Truth**.
- `bib7-events.json`, `bib7-source.json`: protokollierte Original-Lesungen/Bestätigung von BIB 7; getrennte Quelldatei vom A/B-Paar.
- `offline-code-comparison.json`: damalige Code-Hashes und AST-Vergleich. Fehlende vollständige B-Codefassung sowie fehlende OCR-Gewichtshashes bleiben Reproduktionslücken.

Die beiden ergänzenden Archive genauso wie oben wiederherstellen:

```sh
git lfs pull --include 'artifacts/gui-manual-review-20261028.tar.zst,artifacts/linda-existing-regions-assessment-20261028.tar.zst'
zstd -dc artifacts/gui-manual-review-20261028.tar.zst | tar -x
zstd -dc artifacts/linda-existing-regions-assessment-20261028.tar.zst | tar -x
python3 review/archive_artifacts.py check artifacts/gui-manual-review-20261028.manifest.json --tree
python3 review/archive_artifacts.py check artifacts/linda-existing-regions-assessment-20261028.manifest.json --tree
```

Am besten in einem separaten Checkout wiederherstellen. Vorhandene, abweichende
lokale Dateien nicht überschreiben. Das Linda-Archiv enthält unveränderte
JSON/JSONL-Rohdaten beider vorhandenen Läufe in `existing_runs/`, vier abgeleitete
Standbilder und ausgewählte Nachweise. **Keine vollständigen Originalvideos.**
Diese bleiben eine lokale Voraussetzung; ihre Pfade/Hashes stehen in den
Laufdateien bzw. `bib7-source.json`. Kein externer Originalvideo-Restore nachgewiesen.

Reine Auswertung wiederholen (Beispielpfad dieses Entwicklungsrechners):

```sh
python3 review/summarize_linda_existing.py   --data /home/tori/race-vision-region-workbench/data   --out /tmp/linda-existing-recheck
```

Für wiederhergestellte Rohdaten ein separates temporäres Verzeichnis mit
`workbench/runs` als Symlink auf das wiederhergestellte `existing_runs` verwenden
und dieses Verzeichnis an `--data` übergeben. Der Originalvideo-Pfad aus den
Laufmetadaten muss für die Quellhash-Prüfung existieren. Das Skript führt keine
Inferenz aus, verändert keine Originaldaten und schreibt nur nach `--out`.
Die Skriptauswahl der Detailfälle ist gezielt; sie ist keine Qualitätsstichprobe.

**Bewertung:** OCR-Aufträge −90,15 %, Prozess-CPU −14,69 % im vorhandenen Paar;
korrekte Bestätigungen 508/551 bei dessen strengen Regeln verloren. BIB 7 visuell
und anhand protokollierter Lesungen belegt. Kein Nachweis einer verbesserten
Gesamterkennungsquote. Empfehlung B im Abschlussbericht.

- `linda-assessment-github-restore.json`: 8,83-MB-Linda-Nachweisarchiv aus GitHub-LFS für d76a568 vollständig zurückgeladen; alle 31 Dateihashes geprüft. Kein externes Backup der Originalvideos damit behauptet.
- Implementierungsissues #59–#61 nach technischer Prüfung geschlossen, #48 bleibt für manuelle Betreiberabnahme offen. #58/#62 sind gemergt; ältere Experimente bleiben erhalten.
