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
