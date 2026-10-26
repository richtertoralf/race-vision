# Kombinierter Linda-Test: Reproduktion und Sicherungsumfang

Primärer Ergebnisbericht: [LINDA_COMBINED_BENCHMARK_20261026.md](../../../docs/LINDA_COMBINED_BENCHMARK_20261026.md).
Vor-Inferenz-Plan und alle Amendments stehen neben dieser Datei. Quellstand,
Pakete, Modelle, sieben verwendete Originalvideos und ihre Hashes:
`environment-models-sources.json`; pro Qualitäts-/nativem Lauf zusätzlich
Treiber-/Komponentenhashes in dessen `manifest.json`. Exakte ausgeführte
Quellsnapshots liegen auch im Archiv. Produktionscode basiert auf
82fb5dba97b0b55c687f5fd0899087b75551dfbe; installierter Linda-Code separat geprüft.

## Entscheidungsstufe ohne Videos, Gewichte oder Modellinferenz

Archiv gemäß `artifacts/linda-combined-pipeline-20261026.manifest.json`
materialisieren und im Repository-Wurzelverzeichnis auspacken:

```bash
git lfs pull --include artifacts/linda-combined-pipeline-20261026.tar.zst
zstd -dc artifacts/linda-combined-pipeline-20261026.tar.zst | tar -x
python3 review/archive_artifacts.py check \
  artifacts/linda-combined-pipeline-20261026.manifest.json --tree
```

Ein Python mit den vorhandenen Race-Vision-Abhängigkeiten NumPy/Pillow ist
nötig; die Replay-Stufe lädt keine Torch-/OCR-/Runner-Modelle. Dokumentiertes
lokales Beispiel: `/opt/race-vision/.venv/bin/python`. Keine neue Installation
in der produktiven Umgebung erforderlich. Pro Variante einen neuen Zielordner:

```bash
python review/linda_combined_run.py \
  --inputs experiments/linda-combined-pipeline-20261026/inputs.json \
  --tracking experiments/linda-combined-pipeline-20261026/tracking-full.json \
  --cache experiments/linda-combined-pipeline-20261026/query-cache \
  --variant runner_gate_exact_unique \
  --recorded-services experiments/linda-combined-pipeline-20261026/quality/runner_gate_exact_unique/manifest.json \
  --out debug/new-combined-replay/runner_gate_exact_unique
```

Acht Varianten entsprechen den acht Unterordnern in `quality/`. Diese
Reproduktion verwendet tatsächlich gemessene Dienstfolgen mit exakten
OCR-Versuchen und überprüft, dass jeder Dienst zum ausgewählten Job passt.
Vergleich: `(track_id,bib,media_time,known_at)` jeder `declarations`-Zeile
pro Episode gegen die archivierten Originalausgaben. Keine Verwechslung mit
einer unabhängigen Neu-Inferenz. Anschließend `linda_combined_evaluate.py`
mit `--reference review/linda_combined_results/20261026/manual-track-reference-v1.json`,
`--results debug/new-combined-replay`, `--out debug/new-combined-evaluation`.
Addendum zur zeitlichen Identität weiterhin ausdrücklich berücksichtigen.

Native Auswertung ohne Inferenz erneut berechnen:

```bash
python review/linda_combined_native_evaluate.py \
  --results experiments/linda-combined-pipeline-20261026/native \
  --out debug/new-native-summary.json
```

Die manuell festgehaltenen visuellen Urteile sind keine automatisch erzeugte
Ground Truth. `visually_matching_source_numbers` und unsichere aktuelle
Personenzuordnung sind getrennte Felder.

## Erneute Bild-/Modellverarbeitung: lokale Voraussetzungen

Die archivierten `query-cache/images/*.jpg` sind die **exakten ausgeführten**
Personen-Moment-JPEGs mit Bytehash. Cachemetadaten enthalten vollen Framekontext,
Floatkoordinaten, Pixelhash des decodierten Querys, OCR-Ausgaben, Produzent und
Dienstzeiten. Re-Inferenz dieser Querys ist mit den dokumentierten Modell-
gewichten möglich. Auswahl/Scheduler auf geänderten Komponenten kann aber
neue, nicht archivierte Momente anfordern: Cache ist kein vollständiges Video.

Für erneute komplette Decodierung/Personendetektion sind sieben Originalvideos
sowie `source-video-index.json` nötig. Die Originale und die624 verlustfreien
Vollframe-PNGs bleiben **nur lokal**. Eingabemanifest referenziert ihre
Originalpfade und Pixel-/Dateihashes; keine vollständige externe Originalsicherung
behauptet. #53 bleibt offen. Kein umfangreicher Originaltransfer ausgeführt.
Das Archiv sichert die vollständige **Entscheidungs-Reproduktion**, nicht einen
kalten Wiederaufbau des gesamten Feldtests.

Mit lokalen Originalen lassen sich Frames über `linda_combined_prepare.py`
(`--plan`, `--video-index`, neues `--out`) regenerieren. Manifestzusammenführung
von D08/I05 und Vollpräzisions-Tracking stehen in den erhaltenen Eingaben;
bei neuem Ablagepfad nur eine **Kopie** des Eingabemanifests entsprechend
anpassen, geänderten Manifesthash im neuen Tracking erfassen, Pixelhashes gegen
die alte Liste prüfen. Kein Überschreiben historischer Manifeste.
`linda_combined_tracking.py --inputs ... --out ...` berechnet neue Spuren.
`linda_combined_run.py` ohne `--recorded-services` führt Modelle aus;
`--runner-weights` zeigt auf den dokumentierten Runner-Checkpoint.

OCR-Caches: `DOCTR_CACHE_DIR=/home/tori/race-vision-live-v2/cache/doctr`
(lokales Beispiel), `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`.
Torch/OpenCV sechs effektive Threads durch Treiber; keine neuen Gewichte
oder kompletten Fremdanwendungen installiert. Qualität mit vorhandenem
`/opt/race-vision/.venv/bin/python`, nativer Lauf mit bestehendem isoliertem
`/home/tori/race-vision-linda-modellvergleich/debug/model-venv/bin/python`
wegen dessen vorhandenem psutil. `linda_combined_live.py --inputs ...
--variant ... --runner-weights ... --out ...` spielt D02/D05/D08 zeitgetaktet
ab. Dieser nebenläufige Pfad ist nicht bitdeterministisch.

## Erhaltene Gegenbefunde

Alle acht Qualitätsrunden, drei native Runden, erste gerundete Tracking-Spur,
ursprüngliche Pläne, Prüfbilder, abgebrochener Start ohne psutil, erster
Parserfehler bei Job-Outcomes und zuerst fehlgeschlagener Localizer-Test bleiben
getrennt erhalten. Der Localizer-Test besteht nach lokalem LFS-Checkout aus
vorhandenem Cache. Keine produktive Aktivierung; kein Experimentbranch gelöscht.

Externer Download-/Dateihashnachweis und daraus erneut ausgeführter
Achtvarianten-Replay werden als separate Receipts neben dieser Datei gesichert.
Das lokale Vorab-Receipt bleibt als eigener, schwächerer Nachweis erhalten.

Die Git-Ansicht der CSV verwendet LF-Zeilenenden; die ursprüngliche
CRLF-Ausgabe bleibt bytegleich im unveränderlichen Archiv erhalten. Zahlen
und Urteile sind identisch.

Geprüft am2026-10-26: vollständiger frischer GitHub-LFS-Download34326596Bytes,
5495/5495 Mitglieder hashgleich, alle139 Deklarationen der8 Varianten aus
Restore identisch. Nachweise: `external-download-receipt.json`,
`external-restore-replay-receipt.json`, `external-replay.log` und der historische
Aufrufquelltext `external-restore-command.py`. Das Skript legt neue Zielordner
an; vor Wiederholung andere frische Zielnamen wählen. Es überträgt keine
Originalvideos und installiert keine Modelle.
