# Feldtestdaten Linda und Mittweida: Ablage und Wiederherstellung

Stand: 2026-11-09. Ziel: Auswertung der Feldtests auf einem anderen Rechner
fortsetzen, ohne Zugriff auf die Feldtestinstallation. Rechnernamen und Pfade
sind die der lokalen Einrichtung zum Zeitpunkt der Feldtests (Beispiel:
Feldtestrechner `m75qgen5dev`, Datenablage `~/race-vision-data/` nach
[DEVELOPMENT](DEVELOPMENT.md)). Diese Seite ist ein Wegweiser; Ergebnisse stehen in
den verlinkten Berichten.

## Was liegt wo

| Daten | Ablage | Wiederherstellung |
|---|---|---|
| Linda 25.10.: Run `20261025T083027-38df8f`, Konfiguration, API-Export, Teilnehmerabgleich, Auswertungsprogramme | Git LFS `artifacts/linda-reference-data-20261025.tar.zst` (seit 25.10.; am 09.11. gegen das Original in `/var/lib/race-vision/runs` geprüft: 7/7 Dateien bytegleich) | siehe unten |
| Linda 25.10.: ausgewählte Bilder | Git LFS `artifacts/linda-reference-images-20261025.tar.zst` | siehe unten |
| Linda 24.10.: Run `20261024T130736-b2b863` (Verbindungstest, 4 min, keine Tracks) | Git LFS `artifacts/linda-vortag-20261024-run.tar.zst` | siehe unten |
| Mittweida 07.11.: drei Runs, Logger-Zeitleiste `runs.jsonl`, Statusschnappschüsse, Journale, Stills, `SHA256SUMS` | Git LFS `artifacts/feldtest-mittweida-20261107-rohdaten.tar.zst` | siehe unten |
| Mittweida 07.11.: Auswertung, Skripte, abgeleitete JSON | `review/feldtest_mittweida/20261107/` (PR #85) | Git |
| API-Snapshots (echte Antworten vom 09.11., darin alle 7450 Mittweida-Ereignisse) und Linda-Browser-Export (kein API-Snapshot), Bericht zur Vollständigkeit der API | `tests/fixtures/fieldtests/2026/` ([README](../tests/fixtures/fieldtests/2026/README.md)) | Git |
| Videos beider Feldtests (69 Dateien, 22,7 GB) | **nicht auf GitHub**; Identität, Größe, SHA-256, Zeitraum in `artifacts/feldtest-videos-20261109.sources.json`; Ablageorte je Aufnahmekette siehe [Videoablage](#videoablage) | siehe [Videoablage](#videoablage) |
| Offizielle Ergebnisliste Mittweida (mit Namen) | nicht versioniert | öffentliche raceresult-API neu abrufen (URL im Mittweida-Bericht) |

Die Teilnehmerliste von Linda (`raceresult-teilnehmer.json`, mit Namen) ist
seit dem 25.10. Teil des privaten LFS-Archivs `linda-reference-data-20261025`.
Das Repository ist privat; vor einer Veröffentlichung müssen solche Dateien
entfernt werden.

## Wiederherstellen auf einem anderen Rechner

```sh
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/richtertoralf/race-vision.git
cd race-vision
git lfs install --local --skip-smudge
for a in linda-reference-data-20261025 linda-vortag-20261024-run feldtest-mittweida-20261107-rohdaten; do
  git lfs pull --include artifacts/$a.tar.zst
  python3 review/archive_artifacts.py check artifacts/$a.manifest.json
  zstd -dc artifacts/$a.tar.zst | tar -x          # nach experiments/ (nicht versioniert)
  python3 review/archive_artifacts.py check --tree artifacts/$a.manifest.json
done
```

Ergebnis: `experiments/linda-reference-20261025/`,
`experiments/linda-vortag-20261024/`, `experiments/feldtest-mittweida-20261107/`.

## Videoablage

Es gibt zwei getrennte Aufnahmeketten mit unterschiedlichen Dateien:

| Aufnahmekette | Dateien in der Quellenliste (`kind`) | Ablage | Verwendung |
|---|---|---|---|
| LPE-Aufnahmen | `video-lpe-kopie`: 37 Linda-Dateien | LPE-Volumen bei Hetzner; von dort bereits nach `codex-dev` geholt (Angabe des Betreibers, 2026-11-09); Kopie auf `m75qgen5dev` unter `~/race-vision-data/linda/videos/` | Originale für Sichtungen |
| MediaMTX-Aufnahmen auf dem Feldtestrechner | `video-mediamtx-original`: 14 Linda-, 18 Mittweida-Dateien | `m75qgen5dev`, `/var/lib/mediamtx/recordings/course-live/`; weitere Kopie nicht bekannt | genau der Stream, den Race Vision per RTSP las; Referenz für die zeitliche Zuordnung |

Noch nicht geprüft: welche Dateien auf `codex-dev` bytegleich vorliegen.
Prüfung dort nach `git pull` (Videoverzeichnis anpassen):

```sh
python3 -c 'import json;[print(v["sha256"]) for v in json.load(open("artifacts/feldtest-videos-20261109.sources.json"))["videos"]]' > /tmp/v.sha
find <videoverzeichnis> -name '*.mp4' -exec sha256sum {} + | grep -F -f /tmp/v.sha
```

Die Ausgabe nennt jede bytegleiche Datei mit ihrem Pfad, unabhängig von der
Verzeichnisstruktur; nicht genannte Einträge der Quellenliste fehlen dort.
Fehlende Dateien, vor allem die MediaMTX-Aufnahmen für die zeitliche
Zuordnung, von `m75qgen5dev` über LAN oder WireGuard holen, nie über
Cloud-Dienste (erste Zeile: LPE-Kopien, zweite: MediaMTX-Aufnahmen):

```sh
python3 -c 'import json;[print(v["path"].replace("~/","")) for v in json.load(open("artifacts/feldtest-videos-20261109.sources.json"))["videos"] if v["path"].startswith("~/")]' > /tmp/v-home.txt
python3 -c 'import json;[print(v["path"]) for v in json.load(open("artifacts/feldtest-videos-20261109.sources.json"))["videos"] if v["path"].startswith("/")]' > /tmp/v-abs.txt
rsync -a --partial --files-from=/tmp/v-home.txt tori@m75qgen5dev:  ~/race-vision-data/
rsync -a --partial --files-from=/tmp/v-abs.txt  tori@m75qgen5dev:/ ~/race-vision-data/import-m75/
```

Danach jede Datei gegen `sha256` in der Quellenliste prüfen. MediaMTX-Aufnahmen
liegen auf `m75qgen5dev` unter `/var/lib/mediamtx/recordings/course-live/`
(für `tori` lesbar), die LPE-Kopien von Linda unter
`~/race-vision-data/linda/videos/`.

## Zeitbezug für die Zuordnung zu den Aufnahmen

- `run.json.started_at`, `events.jsonl.recorded_at`, `telemetry.jsonl.time`:
  Wanduhr in UTC.
- `media_time`, `known_at`: Sekunden ab dem **RTSP-Verbindungsaufbau**, nicht
  ab dem Run-Start. Bei Mittweida setzen `c855fe15…` und `ba2ae306…` die
  Zeitbasis der Verbindung `20261107T142936-b6ce61` fort (`run.json.connection_id`;
  Verbindungsstart `last_connected_at` = 2026-11-07T14:29:36.80Z in
  `runs.jsonl`). `ba2ae306…` beginnt deshalb bei `media_time` ≈ 1564 s.
- `recorded_at` ≈ Verbindungsstart + `known_at` + ca. 0,5 s (beide Feldtests).
- MediaMTX-Dateiname = Segmentstart in UTC; Dauer per ffprobe (in der
  Quellenliste als `end_utc`). Das erste Segment beginnt vor dem
  Verbindungsaufbau (Mittweida ca. 3,8 s, Linda ca. 16 s).
- Offen: genauer Versatz zwischen Video-PTS und `media_time` (unter 1 s bis
  wenige Sekunden). Vor einer Sichtung an 2–3 eindeutigen Bildankern prüfen,
  z. B. an Stills aus `frames/`.
- Die LPE-Kopien von Linda stammen aus einer anderen Aufnahmekette (Dateinamen
  ca. 6 s abweichend); Referenz für die Zuordnung sind die MediaMTX-Aufnahmen.
- Der im Mittweida-Bericht genannte Versatz von ca. 50 s (Kamera vor dem Ziel)
  ist räumlich bedingt, kein Uhrenfehler.

## Grenzen

- Die LPE-Originale liegen laut Betreiber zusätzlich auf dem Hetzner-Volumen
  und auf `codex-dev`; die MediaMTX-Aufnahmen des Feldtestrechners haben nach
  aktuellem Stand keine unabhängige Kopie. Ein LFS-Archiv ersetzt die
  Originalvideos nicht.
- Linda lief mit einem Build `0.1.4` Commit `9848496`, `dirty: true`; der
  exakte Codestand ist nicht vollständig rekonstruierbar.
- Mittweida lief mit `0.1.4` Commit `6d12ef9`, sauber.
