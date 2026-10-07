# Experiment- und Forensiknachweise — 2026-10-07

Diese Ergänzung erhält Versuchscode und menschliche Annotationen. Die Biathlon-
Komponenten bleiben eigenständige Review-/Experimentwerkzeuge und werden nicht
in die installierte Race-Vision-Laufzeit übernommen. Es gibt keine zusätzliche
Freigabe für Erkennungsqualität oder Produktionsbetrieb.

## Aufgenommener Stand

- `review/biathlon_live.py`, `biathlon_run.py`, `biathlon_watch.py` und
  `test_biathlon_live.py`: bytegleich zum lokalen P2-Code-Snapshot.
- `review/live_v2_run.py`: opt-in `--allow-configured-threads`; der normale
  vorregistrierte Versuch bleibt auf CPU mit sechs Threads beschränkt.
- Worklists und Ground Truth für E0 Erdmannsdorf, E1 active1/4/5,
  frauenstart/frauenziel, roles und Live-v2 shared_60. Der Rollen-Satz hat
  188 Einträge, davon sind 110 als vollständig markiert. Der leere
  `live_v2_preview_001`-Satz wird nicht aufgenommen.
- Kleine Archivmanifeste und finales Receipt. Das große finale P2-Manifest
  (21.951.744 Byte) bleibt lokal; `biathlon-p2-final-20261007.summary.json`
  enthält seine Identität und die Archivzusammenfassung. Die zusätzliche
  `sources.json` erhält die Identitäten der 53 ausgeschlossenen nativen MKVs
  aus dem eingefrorenen Referenzmanifest.

Annotationsbilder, Archive und Quellvideos sind nicht Teil dieses Commits.
Die Worklists enthalten Bildpfade und Prüfsummen; ohne die zugehörigen Bilder
ist kein vollständiger visueller Review möglich. JSON-Versionierung ist keine
Sicherung dieser Bildbytes. Vorhandene Einträge und Rohdaten werden nicht geändert.

## Sicherungsprüfung

Am 2026-10-07 sind die aktuellen E0/E1-Annotations-JSONs bytegleich im lokalen
`/home/tori/race-vision-e1/backups/annotation_sets_20261004T211410Z.tar.gz`
nachgewiesen, einschließlich `e1_roles`. Auch das Archiv vom 01.10. 22:20:18 UTC
enthält die übrigen hier aufgenommenen E0/E1-Sätze bytegleich. Das sind Kopien
auf demselben Datenträger, keine unabhängige externe Sicherung.

Die beiden JSONs von `live_v2_shared_60` stimmen mit den Einträgen des vorhandenen
Live-v2-Archivmanifests überein. Die Archiv-SHA-256 der drei folgenden Archive
wurden erneut berechnet und stimmen mit ihren Manifesten überein:

| Archiv | Byte | SHA-256 |
|---|---:|---|
| biathlon-forensic-p2-20261006.tar.gz | 28509104 | bcf1a4ac0ad2f2c4eaf66dea557be29cd61cff21914162bddbbbd63fc6750c82 |
| biathlon-p2-final-20261007.tar.zst | 1132232981 | 9edb070aefd7757d35de1b386f3dae66adc34d1fe828e07282cd4c0bcd7728cb |
| field-v7-regression-20261007.tar.gz | 2633113 | a948736b40064f5d24b86251b189b7351cd7d51fd9d7f3fc0720b1def7411e36 |

Die 53 nativen Biathlon-MKVs umfassen laut Referenzmanifest 9.453.114.464 Byte;
keines dieser Videos ist im finalen P2-Archiv enthalten. Das finale Receipt
meldet zudem ungefähr 987 Sekunden fehlenden nativen Nachlauf. Ein späterer
Backup kann diese fehlenden Bilder nicht wiederherstellen.

`findmnt` und `lsblk` zeigen nur eine physische SSD und kein eingehängtes NAS
oder zweites Datenlaufwerk. In den geprüften Receipts und Sicherungsnachweisen
findet sich keine verifizierte unabhängige Kopie der MKVs, des finalen P2-Archivs
oder der Field-V7-Regression. Damit ist eine externe Sicherung nicht bestätigt;
ein nicht eingehängter oder nicht dokumentierter Backup kann nicht ausgeschlossen
werden. Die Quellvideos der Field-V7-Regression bleiben ebenfalls externe
Abhängigkeiten des Regressionarchivs.

## Bedingungen vor einer möglichen Bereinigung

Zuerst Archivdateien, vollständiges P2-Manifest, 53 native Biathlon-MKVs und
Field-V7-Quellen auf einem zweiten Datenträger/NAS unabhängig kopieren. Am Ziel
Dateianzahl, Größe und SHA-256 gegen die festgelegten Manifeste prüfen und einen
separaten Kopier-/Verifikationsnachweis aufbewahren. Annotationsbilder ebenfalls
unabhängig sichern, bevor lokale Kopien entfernt werden könnten.

Danach können nur nachweislich bytegleiche Rohdaten-Duplikate oder regenerierbare
Zwischendateien einzeln geprüft werden. Dieser Commit erteilt keine Löschfreigabe.
Es wurden keine Dateien gelöscht. Native Quellen, menschliche Annotationen und
Manifeste sind keine pauschalen Bereinigungskandidaten.
