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
| Systemjournale (race-vision, mediamtx; Linda 23.–25.10., Mittweida ganzer 07.11.), `race-vision.yml`, `mediamtx.yml`, Konfigurationsversionen und quellbezogene Einstellungen der Erfassung, Prüfsummen des Modell-Caches | Git LFS `artifacts/feldtest-ergaenzung-20261109.tar.zst` (am 09.11. nur lesend kopiert, auf Zugangsdaten geprüft) | siehe unten |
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
for a in linda-reference-data-20261025 linda-vortag-20261024-run feldtest-mittweida-20261107-rohdaten feldtest-ergaenzung-20261109; do
  git lfs pull --include artifacts/$a.tar.zst
  python3 review/archive_artifacts.py check artifacts/$a.manifest.json
  zstd -dc artifacts/$a.tar.zst | tar -x          # nach experiments/ (nicht versioniert)
  python3 review/archive_artifacts.py check --tree artifacts/$a.manifest.json
done
```

Ergebnis: `experiments/linda-reference-20261025/`,
`experiments/linda-vortag-20261024/`, `experiments/feldtest-mittweida-20261107/`,
`experiments/feldtest-ergaenzung-20261109/`.

### Konfiguration je Run

| Run | Veranstaltung | Konfiguration |
|---|---|---|
| `20261024T130736-b2b863`, `20261025T083027-38df8f` | Linda | `race-vision.yml` (im Linda-Archiv und in `feldtest-ergaenzung-20261109`, bytegleich); damals noch keine Erfassungsregeln |
| `20261107T142936-b6ce61` | Mittweida | `race-vision.yml`; Regelversion `08788e25…` **nicht als Datei gespeichert** (siehe Lücken) |
| `c855fe15…` | Mittweida | `race-vision.yml`; Regelversion `ce865d28…` als Datei in `feldtest-ergaenzung-20261109` |
| `ba2ae306…` | Mittweida | `race-vision.yml`; Regelversion `6f69909…` als Datei in `feldtest-ergaenzung-20261109` |

Der Versionsname ist `sha256(json.dumps(config, sort_keys=True))`
(`racevision/workbench.py`); für beide gespeicherten Versionen am 09.11.
nachgerechnet, ihre Bereiche entsprechen `capture_regions` in `run.json`.

## Videoablage

Videos werden nicht über dieses Repository verteilt. Die Originalvideos von
Linda und Mittweida liegen auf dem LPE-Volumen bei Hetzner und auf
`codex-dev` (Angabe des Betreibers, 2026-11-09) und gehören zum
LPE-Datenbestand. Das Repository enthält nur Identität, Größe, Zeitbezug und
Zuordnung.

| Aufnahmekette | Manifest | Ablage | Verwendung |
|---|---|---|---|
| LPE-Aufnahmen | `artifacts/feldtest-videos-20261109.sources.json` (`kind: video-lpe-kopie`, 37 Linda-Dateien) | LPE-Volumen (Hetzner), `codex-dev`; Kopie auf dem Feldtestrechner | Originale für Sichtungen |
| MediaMTX-Aufnahmen des Feldtestrechners | `artifacts/feldtest-mediamtx-aufnahmen-20261109.manifest.json` (14 Linda-, 18 Mittweida-Dateien, 8,82 GB; je Datei Veranstaltung, Größe, SHA-256, Start/Ende UTC, überlappende Race-Vision-Runs) und `…sha256` (Format von `sha256sum`) | nur Feldtestrechner, `/var/lib/mediamtx/recordings/course-live/`; am 09.11. 32/32 unverändert | genau der Stream, den Race Vision per RTSP las; Referenz für die zeitliche Zuordnung |

Die MediaMTX-Aufnahmen sind eine eigene Aufnahme des SRT-Stroms auf dem
Feldtestrechner mit eigenen Segmentgrenzen; bytegleiche Gegenstücke im
LPE-Bestand sind nicht zu erwarten. Zuordnung: Linda 24.10. 13:07 →
Run `20261024T130736-b2b863`; 24.10. 21:14 (207 KB) ohne Run; 25.10. 08:30–10:21
→ `20261025T083027-38df8f`; Mittweida 07.11. 14:29–17:20 → `b6ce61`,
`c855fe15`, `ba2ae306` (Segment 14:49:34 überlappt alle drei).

Abgleich auf `codex-dev` nach `git pull` (Videoverzeichnis anpassen):

```sh
cut -d' ' -f1 artifacts/feldtest-mediamtx-aufnahmen-20261109.sha256 > /tmp/mtx.sha
python3 -c 'import json;[print(v["sha256"]) for v in json.load(open("artifacts/feldtest-videos-20261109.sources.json"))["videos"]]' > /tmp/all.sha
find <videoverzeichnis> -name '*.mp4' -exec sha256sum {} + > /tmp/vorhanden.sha256
grep -F -f /tmp/mtx.sha /tmp/vorhanden.sha256   # MediaMTX-Aufnahmen, bytegleich vorhanden
grep -F -f /tmp/all.sha /tmp/vorhanden.sha256   # alle bekannten Feldtestvideos
```

Nicht genannte Einträge liegen dort nicht bytegleich vor. Ohne Bytegleichheit
erfolgt die Zuordnung über die Zeitbezüge im Manifest.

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

## Verbleibende Lücken (Stand 2026-11-09)

- **Regelversion `08788e25…` des Mittweida-Runs `b6ce61`:** nie als Datei
  gespeichert. Sie ist nachweislich der Hash der Standardregeln ohne
  Erfassungsbereich (`{"version":1,"areas":[],"motion_window":1.0,"min_observation":0.3,"max_gap":1.0}`)
  und damit **rekonstruierbar, aber nicht original vorhanden**.
- **Linda über die API:** kein historischer API-Snapshot. Vorhanden sind die
  vollständigen Run-Dateien und ein Browser-Export (Auswahl von Ereignissen).
- **Mittweida über die API:** `/tracks`, `/bibs`, `/lookup`, `/runs` (2 von 3
  Runs) und die Telemetrie des Veranstaltungstags waren beim Snapshot nicht
  mehr abrufbar. Die Inhalte stehen in den Run-Dateien.
- **LPE-Aufnahmen von Mittweida:** liegen nicht auf dem Feldtestrechner und
  gehören zum LPE-Datenbestand; nicht Teil dieses Repositorys.
- **Linda-Build `dirty: true`:** exakter Codestand nicht rekonstruierbar.
- **Modell-Cache:** nur Prüfsummen, keine Kopie der Gewichte.
- **MediaMTX-Aufnahmen (8,82 GB):** bewusst nicht im Repository; nur auf dem
  Feldtestrechner, belegt durch Manifest. Ob `codex-dev` bytegleiche Kopien
  hat, ist ungeprüft (Abgleich siehe [Videoablage](#videoablage)).

## Grenzen

- Die LPE-Originale liegen laut Betreiber auf dem Hetzner-Volumen und auf
  `codex-dev`. Die MediaMTX-Aufnahmen des Feldtestrechners sind nur dort
  gespeichert und im Repository nur per Manifest belegt.
- Linda lief mit einem Build `0.1.4` Commit `9848496`, `dirty: true`; der
  exakte Codestand ist nicht vollständig rekonstruierbar.
- Mittweida lief mit `0.1.4` Commit `6d12ef9`, sauber.
