Unveränderte Antworten der Race-Vision-REST-API v1 (nur GET), abgerufen 2026-11-09 20:14:02.437–20:14:02.623 UTC.

Quellinstanz: m75qgen5dev, http://127.0.0.1:8780 (Feldtestinstallation /opt/race-vision, systemd race-vision.service)
API-Version: api_version "1"; Dienst 0.1.4, Commit 6d12ef9073636487b78daf76b6dc6adeb97f6181, dirty=false
Dienstinstanz: started_at 2026-11-04T06:58:35.437Z, Ereignis-Epoche 3113f7878d25, latest_sequence 7450
Quelle zum Abrufzeitpunkt: course01 rtsp://127.0.0.1:8554/course-live, state unreachable (404, Stream aus), current_run ba2ae306b1834eddbcd6276f2ca85390 (beendet 2026-11-07T17:20:17Z)

<nnn>-<name>.json       Antwortkörper byte-genau wie empfangen
<nnn>-<name>.meta.json  URL, Parameter, HTTP-Status, Header, Anfrage-/Empfangszeit (UTC), Größe, SHA-256
INDEX.json              alle Abrufe in Reihenfolge
SHA256SUMS              Prüfsummen aller Dateien dieses Ordners
Werkzeug: ../../snapshot_api.py (python3 -I snapshot_api.py http://127.0.0.1:8780 <ordner> 306 309 322)

Inhaltlich historisch: nur 007-events-page001.json (alle 7450 Ereignisse der Mittweida-Runs, Epoche 3113f7878d25).
Alle übrigen Endpunkte zeigen den Zustand vom 09.11. (leer bzw. 404 für Mittweida-Tracks; Telemetrie = letzte Stunde im Leerlauf).
Linda (24./25.10.) ist über die API nicht mehr abrufbar (Dienstneustarts seit 27.10.); es gibt keinen Linda-API-Snapshot.
Nicht nach GitHub hochladen (Feldtestdaten).
