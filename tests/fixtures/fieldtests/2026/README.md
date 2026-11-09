# Feldtests 2026: API-Snapshots Linda und Mittweida

Unveränderte Antworten der Race-Vision-REST-API v1 vom Feldtestrechner und
der Linda-Browser-Export, als Grundlage für Consumer-Untersuchungen (z. B.
LPE-Programmmanager) ohne Zugriff auf den Feldtestrechner.

Betreiberentscheidung vom 2026-11-09: Das Repository ist privat. Die
vollständigen Antworten mit Startnummern, Ereignissen und Zeitstempeln werden
ohne Anonymisierung versioniert. Der Hinweis „Nicht nach GitHub hochladen“ in
`api-snapshots/m75qgen5dev-20261109T201402Z/README.txt` stammt aus der
Erfassung und ist durch diese Entscheidung überholt. Die Datei bleibt
unverändert, weil sie Teil des geprüften Originalsatzes ist.

| Pfad | Art | Veranstaltung |
|---|---|---|
| `api-snapshots/m75qgen5dev-20261109T201402Z/` | **echte API-Antworten**, abgerufen 2026-11-09 20:14:02.437–20:14:02.623 UTC | Mittweida 07.11.2026: `007-events-page001.json` enthält alle 7450 Ereignisse. Übrige Endpunkte zeigen den Zustand vom 09.11. |
| `linda-20261025/browser-export/` | **Browser-Export des Monitors, kein API-Snapshot** | Linda 25.10.2026 |
| `BERICHT_API_VOLLSTAENDIGKEIT.md` | Untersuchungsbericht: Endpunkte, Vergleich mit Run-Dateien, Eignung, Empfehlung | beide |
| `SHA256SUMS` | Prüfsummen aller Dateien dieses Verzeichnisses | – |

Quellinstanz: `m75qgen5dev`, `http://127.0.0.1:8780`. Dienst 0.1.4, Commit
`6d12ef9`, `api_version` `1`, Ereignis-Epoche `3113f7878d25`, Dienststart
2026-11-04T06:58:35Z. Parameter je Abruf stehen in `*.meta.json` und
`INDEX.json`.

Es gibt keinen historischen API-Snapshot von Linda. Der Dienst war bis zum
09.11. mehrfach neu gestartet worden, und die API hält nichts über einen
Neustart hinweg. Die vollständigen Linda-Run-Dateien liegen im LFS-Archiv
`artifacts/linda-reference-data-20261025.tar.zst`
([FELDTESTDATEN](../../../../docs/FELDTESTDATEN.md)).

Prüfen nach dem Clone:

```sh
cd tests/fixtures/fieldtests/2026 && sha256sum -c SHA256SUMS
(cd api-snapshots/m75qgen5dev-20261109T201402Z && sha256sum -c SHA256SUMS)
```
