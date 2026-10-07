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
  (21.951.744 Byte) wird nach der ergänzenden Sicherung über Git LFS erhalten; `biathlon-p2-final-20261007.summary.json`
  enthält seine Identität und die Archivzusammenfassung. Die zusätzliche
  `sources.json` erhält die Identitäten der 53 ausgeschlossenen nativen MKVs
  aus dem eingefrorenen Referenzmanifest.

Der erste Experiment-Commit enthält keine Annotationsbilder, Archive oder
Quellvideos. Die anschließend ausdrücklich beauftragte GitHub-Sicherung ergänzt
diese gezielt; ihr Umfang steht im folgenden Abschnitt.
Die Worklists enthalten Bildpfade und Prüfsummen; ohne die zugehörigen Bilder
ist kein vollständiger visueller Review möglich. JSON-Versionierung ist keine
Sicherung dieser Bildbytes. Vorhandene Einträge und Rohdaten werden nicht geändert.

## Sicherungsprüfung vor der ergänzenden GitHub-Sicherung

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

## Ergänzende GitHub-Sicherung des historischen Fehlerbelegstands

Die bisherigen Videos haben begrenzte Qualität. Künftige Entwicklung und
Qualitätsvergleiche sollen besseres, neues Material nutzen. Die hier gesicherten
Daten dienen der Erklärung früherer Fehler und Entscheidungen; sie sind keine
Freigabe oder repräsentative Benchmark für künftigen Betrieb.

Auf ausdrücklichen Auftrag werden zusätzlich über Git LFS aufgenommen:

- finales P2-Archiv einschließlich vollständigem Datei-/Hashmanifest;
- früher eingefrorenes P2-Forensikarchiv und Field-V7-Regressionsarchiv;
- `historical-annotation-images-20261007.tar.zst`: 973 Bilder der acht
  versionierten Annotationssätze. Alle Bilder passen zu den Worklist-SHA-256.
  Der Inhalt lässt sich direkt mit den Pfaden unter `review/annotation_sets/`
  wiederherstellen; die bestehenden Ignore-Regeln bleiben bestehen;
- `historical-native-cases-20261007.tar.zst`: sechs vollständige, unverändert
  kopierte native Segmente. Biathlon 0020 erhält den dokumentierten dichten
  Start mit Drops und Personenwechseln; 0021/0022/0023 die untersuchten
  Kameraabschnitte mit vier bereits fingerprint-verifizierten Bildankern;
  0039 den zeitlich zugeordneten späteren Identitätswechsel T12685.
  Live-v2 0009 und Biathlon 0022 sind exakt die beiden Quellsegmente des
  Field-V7-Vergleichs. Auswahl und Zeitzuordnungsgrenzen stehen in
  `artifacts/historical-native-cases-20261007.selection.json`.

Die Auswahl nutzt vollständige vorhandene Segmente, um Originalbytes,
Bildqualität und Zeitstempel ohne erneute Kodierung zu erhalten. Für Start und
T12685 ist die Run-/Aufnahme-Zuordnung aus dem historischen Zeitversatz
abgeleitet, nicht zusätzlich per Fingerprint verifiziert. Die Segmentauswahl
ersetzt keine vollständige Sicherung der historischen Videos. Nur fünf der
53 Biathlon-MKVs sind enthalten; alle übrigen Originale bleiben lokal.

Dateianzahl, Größe und Einzeldatei-SHA-256 der neuen Bündel werden vor dem
Upload geprüft. Die LFS-Dateien werden anschließend aus GitHub in ein frisches
Repository mit eigenem leerem LFS-Objektspeicher heruntergeladen und gehasht.
Der tatsächliche Abschlussnachweis wird separat versioniert; lokale LFS-Objekte
oder ein erfolgreicher Git-Push allein gelten nicht als Download-Nachweis.

Auch nach bestätigtem Download erfolgt keine Löschung. Eine spätere Bereinigung
muss berücksichtigen, dass die vollständigen alten Quellvideos bewusst nicht
auf GitHub gesichert sind.

### Verifizierter Abschluss

Die sechs LFS-Dateien mit zusammen 2.220.308.345 Byte wurden erfolgreich auf
GitHub gepusht und anschließend über HTTPS aus einem frischen Clone mit
anfangs leerem, eigenem LFS-Objektspeicher heruntergeladen. Alle sechs Größen
und SHA-256 stimmen mit den Git-LFS-Zeigern und den lokalen Originalen überein.
Der geprüfte Nutzdatencommit ist `62d1392`; der vollständige Abschlussnachweis
steht in `artifacts/historical-github-lfs-20261007.receipt.json`.

Damit ist eine unabhängige GitHub-Kopie des ausgewählten Fehlerbelegstands
bestätigt. Die Vollsammlung der alten nativen Videos ist weiterhin nicht extern
gesichert: fünf von 53 Biathlon-Segmenten sowie ein Live-v2-Segment sind enthalten.
Originalaufnahmen, übrige lokale Daten und ursprüngliche Manifeste bleiben
unverändert erhalten. Der Experiment-PR wird nicht automatisch gemergt.
