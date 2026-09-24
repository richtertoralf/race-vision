# Livetest v1: Crosslauf über MediaMTX

Erster Betrieb der Live Pipeline v1 ([LIVE.md](LIVE.md)) gegen einen
laufenden RTSP-Stream am 2026-09-24: Aufbau zum Nachstellen, Messwerte,
Zerlegung der Verluste gegenüber dem Offline-Lauf, Leistung je Stufe und
Fehlertests.

Kennzeichnung wie in [LIVE.md](LIVE.md): **gemessen**, **gesichtet**,
**abgeleitet**, **Hypothese**, **ungetestet**. Nichts hier ist menschliches
Ground Truth: Verglichen wird mit dem Offline-Lauf
[E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md) (10 Hz Analyse, unbegrenzte
Lesezeit), dessen Zahlen selbst eine Maschinenauswertung sind.

## Aufbau

| | |
|---|---|
| Rechner | Entwicklungs-VM, AMD Ryzen 7 2700, 16 vCPU (1 Thread je Kern), 7,9 GB RAM, keine GPU, Ubuntu 24.04.4 |
| MediaMTX | 1.21.0, lokal, gemeinsam mit LPE und mediamtx-monitor |
| Quelle | `crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4` (Git LFS): H.264 High, 1280×720, variable Bildrate 15–30 fps (Mittel 23,1), rund 600 kbit/s – schlechter als eine Livekamera |
| Einspielen | `ffmpeg -re -ss 460 -i <video> -map 0:v:0 -c copy -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/racevision-test/finish01` – eigener Testpfad, **nicht** `finish-live` (dort hängen LPE-Hooks und Aufnahme) |
| Race Vision | Checkout `feat/live-pipeline-v1` (Stand vor dem ersten Commit, fachlich gleich e79ff29), `.venv/bin/python -m racevision.live run --config dev.yml` |
| Konfiguration | `analysis.threads: 12`, `max_rate_hz: 10`, Szene `review/scenes/crosslauf-finish-live.json` mit `near_zone: zielkanal`, `bib.extractor: doctr`, `consumer_delays_s: [15, 60, 120]`, Monitoring an `racevision-test/monitor01` mit 10 fps, 960 px |
| Modelle | Detektor RT-DETRv2 `rtdetr_v2_r18vd` (640², Schwelle 0,25), ByteTrack mit den Vorgaben von `python -m racevision`, docTR 1.1.0 `db_resnet50` + `parseq` |
| Laufzeit | Lauf 1: 523 s Medienzeit (527 s Telemetrie), danach Publisher gestoppt; Lauf 2: 74 s (Neuverbindung); Lauf 3: 156 s mit frisch gebauter Umgebung und leeren Modell-Caches |

**Zeitachse:** Der Dienst verband sich rund 25 s nach dem Start des
Publishers; ffmpeg setzt den RTSP-Beginn auf etwa 0. Live-Medienzeit t
entspricht deshalb Aufnahmezeit t + 485,2 s (*gemessen* über die Querungen
von acht Läufern mit gleicher Nummer, Streuung ±0,3 s). Lauf 1 deckt die
Aufnahmezeit 488,4–1008,3 s ab.

**Nachstellen:**

```bash
ffmpeg -nostdin -re -ss 460 -i crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \
  -map 0:v:0 -c copy -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/racevision-test/finish01 &
cp config/race-vision.yml dev.yml   # source.url auf den Testpfad, Szene, Monitoring, storage.dir anpassen
./race-vision check --config dev.yml
./race-vision run --config dev.yml
```

Die Laufdaten liegen danach unter `<storage.dir>/runs/<run_id>/`. Ein
Einspielen trifft nie dieselbe Abtastphase: Einzelwerte schwanken von Lauf zu
Lauf (siehe Phasenversuch unten).

## Ergebnisse Lauf 1

| Größe | Wert (*gemessen*) |
|---|---|
| empfangene / ersetzte / analysierte Bilder | 11 758 / 11 250 / 506 (4,3 % analysiert) |
| Analyserate | 1 Bild in 490 von 526 Sekunden, 0 in 28, 2 in 8; zusammenhängend ohne Bild: 20 × 1 s, 1 × 2 s, 1 × 4 s |
| `lag_s` | Median 1,5 s, höchstens 4,4 s |
| `captured_at − media_time` | Median 1,1 s, höchstens 1,6 s |
| Momente | 283 Basis, 27 Reserve (0 genommen, 27 nach 120 s freigegeben) |
| Aufträge | 283 Basis: 50 Evidenz, 148 ohne Treffer, 85 `skipped: run_ended`; 0 Nachfassen |
| docTR je Auftrag (neben der Detektion) | Median 2,56 s, 90 % ≤ 2,86 s (198 Aufträge) |
| Wartezeit bis zur Auswertung (`started_at − media_time`) | Median 47 s, 90 % ≤ 147 s, höchstens 161 s |
| Rückstand der Basis | höchstens 162 s, Median 47 s; bis zu 91 wartende Aufträge |
| Sekunden mit negativer Fristreserve | D = 15 s: 415, D = 60 s: 218, D = 120 s: 113 von 527 |
| Ereignisse | 566: 204 × `track_started`, 204 × `track_ended`, 21 × `line_crossed`, 38 × `bib_reading`, 87 × `bib_candidates_changed`, 10 × `bib_plausible`, je 1 × Laufbeginn/-ende |
| `bib_plausible`: `known_at − media_time` | 13 … 154 s, alle erst nach dem Trackende bekannt (11,6 … 150,8 s danach) |
| Ressourcen (Stichprobe) | Dienst 1,4 GB RSS, 8,2 Kerne, 102 Threads; Dekoder-ffmpeg 0,19 Kerne; Monitoring-Encoder 0,11 Kerne |
| Monitoring | 506 angeboten, 0 verworfen, Ausgabe H.264 960×540 10 fps (*gesichtet* per `ffprobe` und Einzelbild) |

Alle 10 plausiblen Nummern stehen auch im Offline-Ergebnis. Eine scheinbare
Abweichung (Offline 555 ↔ Live 548) war eine Doppelquerung: Offline querten
548 und 555 innerhalb von 0,03 s; live gab es nur eine Querung, und die
wurde 548 gelesen (*gesichtet* an den Ereignissen).

## Verluste gegenüber dem Offline-Lauf

Querungen der Ziellinie Richtung Kamera im selben Abschnitt (Aufnahmezeit
488,4–1008,3 s): offline 41, davon 28 mit plausibler Nummer; live 21, davon
8. Die Zerlegung:

| Schritt | Zieleinläufe | Ursache | Beleg |
|---|---:|---|---|
| offline erkannte Querungen | 41 | – | E2E-Lauf, 10 Hz |
| live erkannte Querungen | 21 | Tracking bei ~1 Bild/s (unten) | *gemessen*, Zuordnung über Querungszeit ±2 s, Median-Abstand 0,2 s |
| … deren Momente vor Laufende ausgewertet wurden | 13 | Rückstand bis 160 s; die letzten 8 Querungen (ab Medienzeit 380 s) waren beim Stopp noch nicht an der Reihe, 46 ihrer Aufträge wurden `skipped: run_ended` | *gemessen* |
| … mit plausibler Nummer | 8 | weniger Versuche: live Median 3 ausgewertete Momente je Querender, offline 10 | *gemessen*; dieselben 13 Personen offline: 11 plausibel |

Für den Teil, in dem live alles ausgewertet wurde (Live-Medienzeit bis
361 s): offline 26 Querungen / 16 plausibel, live 13 / 8.

Die 8 nicht ausgewerteten Querungen sind ein Artefakt des Teststopps: Bei
weiterlaufender Quelle wären sie rund 160 s später ausgewertet worden
(*abgeleitet*). Die fehlenden 20 Querungen und die geringere Lesequote sind
echte Livefolgen.

**Wo die 20 Querungen verloren gehen – Ratenversuch.** Derselbe Abschnitt
offline mit gleichmäßiger Analyserate, sonst gleiche Einstellungen
(`python -m racevision --detection-fps F`), Querungen im gemeinsamen Fenster
488,4–983,0 s:

| Analyse | Querungen | Tracks (Offline-Lauf 460–983 s) | Beobachtungen je Track (Median) | Tracks mit ≤ 2 Beobachtungen |
|---|---:|---:|---:|---:|
| 10 Hz (E2E-Lauf) | 40 | 307 | – | – |
| 5 Hz, gleichmäßig | 39 | 251 | 24 | 10 % |
| 2 Hz, gleichmäßig | 37 | 192 | 13 | 17 % |
| 1 Hz, gleichmäßig | 29 | 163 | 5 | 36 % |
| 1 Hz, um 0,5 s verschobene Phase | 27 | 162 | 5 | 34 % |
| live, ~1 Bild/s ungleichmäßig | 20 | 204 (ganzer Lauf) | 3 | 48 % |

Jede offline gefundene Querung bei 1, 2 und 5 Hz ist auch eine der 10-Hz-
Querungen (keine neuen, nur fehlende).

Deutung:

- Die gleichmäßige 1-Hz-Abtastung allein verliert 11–13 von 40 Querungen
  (*gemessen*). Der Zufall der Abtastphase macht etwa ±2 aus (*gemessen*).
- Live gingen weitere 7–9 verloren. Kandidaten sind die ungleichmäßige
  Analyse (28 Sekunden ohne Bild, Lücken bis 4 s bei 1,5 s Track-Puffer) und
  die etwas geringere Rate (0,97 Bilder/s). Welcher Anteil worauf entfällt,
  ist nicht getrennt gemessen (*Hypothese*: vor allem die Lücken, weil jede
  Lücke über 1,5 s den Track beendet).
- Bei 2 Hz gehen nur 3 von 40 verloren, bei 5 Hz 1 (*gemessen*).

**Was das für die Aussage „CPU ist der Engpass, nicht die Architektur“
heißt:** Gemessen ist, dass auf dieser VM die Analyserate bei ~1 Bild/s lag,
weil Detektion und docTR die Kerne teilen (Leistung unten), und dass eine
gleichmäßige Analyserate von 2 Hz den größten Teil der Querungen
zurückbringt. Gemessen ist nicht, dass eine andere Hardware im Livebetrieb
2 Hz gleichmäßig schafft, und nicht, wie sich die BIB-Lesequote bei höherer
Rate verhält. Die Aussage „mindestens 5 Bilder/s werden benötigt“ aus dem
ersten Bericht war nicht belegt und ist ersetzt: Für die Linienquerung
reichen nach dieser Messung gleichmäßige 2 Hz weitgehend; ob das Nachfassen
aus PR #15 bei 2 Hz wirkt, ist ungeprüft (*Hypothese*: nein, erst wenn die
Analyse deutlich schneller ist als die Basis-Sicherung von 2 je Sekunde).

## Leistung je Stufe

Getrennter Messlauf auf derselben VM ohne andere Last (45 Bilder aus einem
dichten Abschnitt, 36 Personenausschnitte ≥ 150 px, `threads = 12` wie im
Livetest; Skript im Scratchpad, nicht im Repository). Dekoder und
Monitoring-Encoder als CPU-Zeit je 60 s Medienzeit gemessen.

| Stufe | Kosten (*gemessen*) | im Livebetrieb |
|---|---|---|
| ① Dekodieren (ffmpeg, 1280×720 H.264, jedes Bild, ~28 fps) | 13,1 CPU-s je 60 s = 0,22 Kerne | eigener Prozess; Live-Stichprobe 0,19 Kerne |
| ③ Detektion allein | 376 ms/Bild (2,7 Bilder/s) | – |
| ③ Detektion, während docTR läuft | **1 016 ms/Bild (0,98 Bilder/s)** | live ~1,0 Bilder/s – stimmt überein |
| ④ Duplikate + Tracking | 1,0 ms/Bild | vernachlässigbar |
| ⑤⑥ Zustand + Sichern inkl. JPEG (Median 2 Personen/Bild) | 0,3 ms/Bild; JPEG 0,25 ms je Ausschnitt, 10,5 KB statt 73 KB roh | vernachlässigbar |
| ⑦⑨⑩ `apply` + Live-Zustand | 0,14 ms/Auftrag | vernachlässigbar |
| ⑧ docTR allein | 1,61 s/Auftrag | – |
| ⑧ docTR, während die Detektion läuft | **2,32 s/Auftrag** | live Median 2,56 s |
| ⑭ Monitoring zeichnen (960 px) | 12,4 ms/Bild | eigener Thread, ~1 % eines Kerns |
| ⑭ Monitoring-Encoder (960×540, 10 fps) | 6,3 CPU-s je 60 s = 0,11 Kerne | Live-Stichprobe 0,11 Kerne |

**Was den Durchsatz begrenzt (*gemessen*):** Detektion und docTR teilen sich
dieselben Kerne (beide über torch, gemeinsamer Thread-Pool). Allein schafft
die Detektion 2,7 Bilder/s; läuft docTR daneben, sinkt sie auf 0,98 – genau
die Live-Analyserate. Umgekehrt braucht docTR daneben 2,3 s statt 1,6 s je
Auftrag, also höchstens ~0,43 Aufträge/s; im dichten Abschnitt kamen bis zu
0,9 Basis-Aufträge/s an (`load` > 1), daher der Rückstand. Tracking,
Sicherung, Scheduler, Zustand, API und Monitoring zusammen liegen unter 2 %
der Analysezeit. Die Grenze ist hier also der Rechenbedarf der beiden
Modelle auf derselben CPU.

*Abgeleitet:* Selbst ohne docTR käme die Detektion auf dieser VM nur auf
~2,7 Bilder/s; gleichmäßige 2 Hz wären damit nur ohne gleichzeitiges Lesen
erreichbar. *Nicht gemessen:* warum live 28 Sekunden ohne analysiertes Bild
blieben (Einzelzeiten je Bild werden live nicht erfasst).

## Fehlertests

| Test | Aufbau | Ergebnis |
|---|---|---|
| Quelle nicht erreichbar | Publisher beendet, Dienst läuft | `unreachable` mit „404 Not Found“, Wiederholungen nach 1, 2, 4, 8, 16, 30 s (*gemessen*) |
| Abbruch und Wiederkehr | Publisher beendet, später neu gestartet | `run_ended: end of stream`, 85 Aufträge `skipped: run_ended`, neuer Lauf mit neuer `run_id` (*gemessen*) |
| Stream steht | Publisher mit SIGSTOP angehalten, TCP offen | Lauf endet nach 10,4 s (Socket-Zeitlimit); Grund „end of stream“, nicht unterscheidbar (*gemessen*, Handtest mit `StreamSource`) |
| Leserfehler | Attrappen-Lauf, jeder zweite Leseraufruf wirft `RuntimeError` | 7 × `skipped: extractor_error: RuntimeError`, 7 × `executed`, Lauf läuft weiter und erreicht `bib_plausible` (*gemessen*, Handtest) |
| Monitoring-Ziel weg | `MonitorPublisher` an einen geschlossenen Port | `state: error`, 3 Neustarts in 5 s, `offer()` höchstens 0,4 ms (*gemessen*, Handtest) |
| Monitoring-Ziel da | an den MediaMTX-Testpfad | `publishing`, 39 Bilder in 4 s geschrieben (*gemessen*, Handtest) |
| Beenden | SIGTERM an den Dienst | `run_ended: stopped`, Prozess nach 4 s beendet (*gemessen*) |
| Neustart | zweite Dienstinstanz | neue Ereignis-Epoche; Cursor einer fremden Epoche → `reset: true` (*gemessen*) |
| frische Umgebung | venv neu aus `requirements*.txt`, leere Modell-Caches | Modelle geladen, Lauf und API wie erwartet (*gemessen*) |
| MediaMTX-Neustart, hängendes Netz zum Monitoring-Ziel, `stale`/`dropped` live | – | **ungetestet** |
