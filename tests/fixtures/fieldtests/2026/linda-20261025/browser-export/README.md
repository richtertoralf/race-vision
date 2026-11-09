# Linda 25.10.2026: Browser-Export (kein API-Snapshot)

`api-beobachtungen-20261025.json` ist **kein historischer API-Snapshot** und
keine unveränderte API-Antwort. Es ist ein Export aus dem Browsermonitor vom
25.10.2026, unverändert übernommen (SHA-256 siehe `../../SHA256SUMS`;
identisch mit `race-vision-beobachtungen.json` im LFS-Archiv
`linda-reference-data-20261025`).

Inhalt: `{"cursor": "c50489abf66f:10131", "notices": [], "observations": [...]}`

- 4815 Einträge, ausgewählt aus dem Ereignisstrom (`/api/v1/events`) der Epoche
  `c50489abf66f`:
  - 3544 `bib_candidates_changed`, 1083 `bib_reading`, 186 `bib_plausible`, 2 `run_ended`.
  - Run `20261025T083027-38df8f` mit 4814 Einträgen, `20261024T130736-b2b863` mit 1 Eintrag.
- Der Monitor hat jedem Eintrag die Felder `epoch` und `title` hinzugefügt.
- Ohne diese zwei Felder sind alle 4814 Einträge des Hauptruns byte-gleich
  zu `events.jsonl` des Runs. Geprüft am 09.11.2026 gegen die Run-Dateien,
  die ihrerseits gegen `/var/lib/race-vision/runs` geprüft sind.
- Es fehlen alle übrigen Ereignistypen (`track_started`, `track_ended`,
  `run_started`) und damit 5315 der 10 129 Ereignisse des Hauptruns. Vollständig
  sind sie nur in den Run-Dateien.
