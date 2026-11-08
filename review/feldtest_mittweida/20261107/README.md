# Feldtest Mittweida 07.11.2026 – Auswertung

Beobachtender Betrieb am Zieleinlauf des Sparkassenlaufcups Mittweida, Plan in
[FELDTEST_MITTWEIDA_20261107.md](../../../docs/FELDTEST_MITTWEIDA_20261107.md).
Software `main` `6d12ef9`, Version 0.1.4, Feldtestinstallation `/opt/race-vision`
auf dem Entwicklungsrechner, Quelle `rtsp://127.0.0.1:8554/course-live` (LPE →
SRT → MediaMTX, LPE-Produktion `mittweida-2026-11-07-20261106-170327`).
Auswertung 07./08.11.2026 aus den gesicherten Run-Dateien, keine neue Inferenz,
keine Änderung an Tracking, OCR oder Aggregation. Status: **bewertet, mit
offener menschlicher Sichtung und ohne offizielle Ergebnisliste**.

## Ergebnis in Kürze

- Der Stream lief von 15:29 bis 18:20 Uhr (14:29:33–17:20:17 UTC). MediaMTX
  zeichnete 18 Segmente mit 5,2 GB auf; Race Vision erzeugte drei Runs.
- Der Hauptrun `ba2ae306…` lief 2 h 25 min mit Polygon und Richtungspfeil:
  38.571 analysierte Bilder bei 4,4 Bilder/s, Rückstand p95 0,48 s, Rechner-CPU
  im Mittel 58 %, Warteschlange nie über 3 Aufträge. Kein Überlastzustand.
- Zieleinläufe mit lesbaren Nummern gab es von 16:07 bis 16:46 Uhr. In dieser
  Zeit entstanden 81 der 82 plausiblen Nummern, 73 davon in den drei
  Startnummernblöcken 100–147, 201–261 und 500–547.
- Von 30 gesichteten plausiblen Nummern des Hauptruns sind 10 sicher richtig,
  3 wahrscheinlich richtig, 12 am Standbild nicht prüfbar (Nummer verdeckt)
  und 5 falsch: dreimal eine angehängte Zusatzziffer (260→2601, 251→2517,
  231→2311), einmal keine Person in der Box (2571), einmal eine
  Platzierungstafel bei der Siegerehrung (1). Kein neuer Fehlertyp gegenüber
  Linda; die Zusatzziffer entspricht dem Linda-Fall 322→3221.
- Zwischen 17:00 und 17:10 Uhr wurde die Kamera auf die Siegerehrung bei
  Dunkelheit geschwenkt. Die Erfassung lief mit dem Polygon der Zielszene bis
  18:20 Uhr weiter: rund 2.900 OCR-Aufträge, 19 Lesungen, eine falsche
  plausible Nummer. Dieser Abschnitt ist für die Erkennung wertlos und für den
  Bedienablauf lehrreich.
- Der erste Run startete automatisch im Zustand „ganzes Bild, Produktivmodus“,
  bevor im Monitor Bereich und Richtung gesetzt waren. Seine sieben plausiblen
  Nummern stammen alle von Ordnern, Zuschauern und Boden; mit 35 wartenden
  OCR-Aufträgen und 24 s Wartezeit war er zeitweise überlastet.

## Datengrundlage

| Baustein | Stand |
|---|---|
| Run-Dateien | `/var/lib/race-vision/runs/<run_id>/`, kopiert nach `~/race-vision-data/feldtest_mittweida/20261107/runs/` (lokal, personenbezogene OCR-Rohdaten, nicht versioniert). Prüfsummen in `input-manifest.json`. |
| Aufzeichnung | `/var/lib/mediamtx/recordings/course-live/2026-11-07_*.mp4`, 18 fMP4-Segmente à 10 min, 5.198.164.295 Byte, Prüfsummen lokal in `SHA256SUMS`. Keine Kopie, keine Veröffentlichung. |
| Protokoll | Logger neben dem Dienst (Benutzer-Unit, 10:12–19:12 UTC, Endzeit 20:00 UTC): `runs.jsonl` mit sechs Zustandswechseln, 110 Statusschnappschüsse à 5 min mit Telemetrie und CPU/RAM. Lokal. |
| Zeitbezug | Medienzeit 0 = 14:29:37,3 UTC, aus 10.149 Telemetriezeilen (Spannweite 0,13 s). Segmentdateien sind nach UTC-Startzeit benannt; Standbilder liegen 0,3–0,5 s hinter dem Lesezeitpunkt. |
| Journal | `journalctl -u race-vision` und `-u mediamtx` des Tages, lokal im Protokollverzeichnis. |

Versioniert sind nur abgeleitete Daten ohne Personenbilder: `technical-metrics.json`,
`plausible-tracks.json` (Nummern, Zeiten, Aufzeichnungsposition), `bib-timeline-cases.json`
(Führungswechsel), `sighting-worklist.json`, `visual-judgments.json`, `input-manifest.json`
sowie die Skripte `analyze_runs.py` und `extract_stills.py`.

## Ablauf und Runs

| Run | Zeit UTC | Dauer | Regeln | Modus | Ende |
|---|---|---:|---|---|---|
| `20261107T142936-b6ce61` | 14:29:36–14:51:15 | 21,6 min | ganzes Bild, keine Richtung | Produktiv (unbeaufsichtigter Startzustand) | Bereich bearbeitet |
| `c855fe15bd18…` | 14:52:17–14:55:28 | 3,2 min | 1 Polygon, Richtung ±60° | Produktiv | Bereich bearbeitet |
| `ba2ae306b183…` | 14:55:40–17:20:17 | 144,6 min | 1 Polygon, Richtung ±60° | Produktiv | Stream beendet |

Der Plan sah den Modus **Test** und „Quelle öffnen“ als ersten Schritt vor. Im
Monitor wurde stattdessen die bereits laufende Erfassung über **Bereich
bearbeiten** angepasst; der Modus blieb Produktiv, der RTSP-Monitoring-Stream
lief dadurch den ganzen Nachmittag mit (101.625 geschriebene Bilder). Die
Zeitleiste des Loggers belegt diese Abfolge ohne Bedienernotizen
(`technical-metrics.json → logger.timeline`).

## Technische Kennzahlen Hauptrun `ba2ae306…`

| Kennzahl | Wert | Linda `20261028T095819` zum Vergleich |
|---|---:|---:|
| Quelle | 1280×720, 29,4 Bilder/s, 301.226 empfangen | – |
| Analysebilder | 38.571; 4,44/s (Median 4,59, min 2,99) | 12.276; 3,62/s |
| Rückstand Analyse | Mittel 0,34 s, p95 0,48 s, max 0,88 s | p95 0,51 s |
| Rechner-CPU | Mittel 58 %, p95 73 %, max 98,7 % | Mittel 50 % |
| Prozess-CPU | Mittel 648 %, p95 830 % | Mittel 574 % |
| RSS max | 1,19 GB | – |
| OCR-Aufträge ausgeführt | 4.388 (Basis 4.095, Nachfass 293); 851 mit Evidenz, 3.537 ohne Treffer | 5.686 |
| Relevanz bei Ausführung | 2.363 relevant, 2.025 unklar | 334 relevant / 16 unklar (kleinster Run) |
| Wartezeit / Bedienzeit | p95 0,20 s / p95 0,235 s; max. 3 wartende Aufträge | p95 0,175 s; max. 8 |
| Lesungen | 382, 166 verschiedene Nummern, Score Median 0,997 | – |
| Tracks | 1.999 (1.745 bestätigt), 788 jemals relevant, 133 zuletzt relevant, 275 Rolle Athlet | 759 jemals relevant |
| Identitäts-Resets | 314 (alle „capture continuity gap/jump“) | – |
| Plausible Nummern | 82 Tracks, 81 verschiedene; alle 82 jemals relevant | – |
| Erste Sichtung → plausibel | Median 6,5 s, p95 40 s (Trackbeginn, keine Ziellinie definiert) | – |
| Lesungen je plausiblem Track | Median 3, max 11 | – |

Linda-Werte aus
[technical-metrics.json](../../manual_linda_status/20261028/technical-metrics.json);
dort größtenteils sequenzieller Offline-Replay, also kein Echtzeitvergleich.
Mittweida lief live auf demselben Rechner: etwas höhere Analyse-Rate bei etwas
höherer CPU-Last, Rückstand gleich. Das Analyse-Limit von 10 Hz wurde nicht
erreicht; die CPU begrenzt die Rate wie in [LIVE.md](../../../docs/LIVE.md).

### Verlauf nach Zehn-Minuten-Fenstern (UTC)

| Fenster | neue Tracks | OCR-Aufträge | Lesungen | plausibel | Szene |
|---|---:|---:|---:|---:|---|
| 15:00–15:50 | 543 | 1.355 | 357 | 88 | Zieleinläufe, Tageslicht bis Dämmerung |
| 15:50–16:10 | 163 | 126 | 6 | 0 | Nachzügler, Dämmerung |
| 16:10–16:20 | 9 | 8 | 0 | 0 | Kamera umgesetzt, Bühne leer |
| 16:20–17:21 | 1.191 | 2.890 | 19 | 1 | Siegerehrung bei Dunkelheit |

Sonnenuntergang in Mittweida am 7. November gegen 16:35 Uhr Ortszeit (15:35 UTC).
Die letzten Lesungen fallen in die bürgerliche Dämmerung; ob die Dunkelheit oder
das Ende des Teilnehmerfelds die Lesungen beendet hat, lässt sich aus den Daten
nicht trennen (Szenenbilder 15:50 und 16:00 UTC zeigen noch Nachzügler).

## Sichtung am Original

`extract_stills.py` zieht je Arbeitslistenposition ein Standbild aus dem lokalen
Segment und zeichnet Personenbox (grün), OCR-Ausschnitt (gelb) und Lesefläche
(rot) des Lesezeitpunkts ein. Gesichtet wurden 47 Bilder durch den KI-Agenten,
Urteile in `visual-judgments.json`. **Das ersetzt keine menschliche Sichtung und
keinen Abgleich mit der Zeitnahme**; es ordnet die Fehlertypen ein.

| Gruppe | gesichtet | richtig | wahrscheinlich | nicht prüfbar | falsch |
|---|---:|---:|---:|---:|---:|
| Hauptrun, plausibel | 30 | 10 | 3 | 12 | 5 |
| Run 1 ganzes Bild, plausibel | 7 | 0 | 0 | 0 | 7 |
| Hauptrun, relevant ohne Nummer (Tag) | 6 | – | – | – | – |
| Hauptrun, relevant ohne Nummer (Nacht) | 4 | – | – | – | – |

Befunde:

- **Zusatzziffer** (3 von 30): 2601, 2517, 2311 bei lesbaren 260, 251, 231. Die
  richtige dreistellige Nummer war jeweils einmal gelesen, die vierstellige zwei-
  bis dreimal; die Aggregation v3 wertet die kürzere als Teil der längeren
  (`partial_of`) und bestätigt die längere. Gleicher Mechanismus wie Linda
  322→3221, Gegenstück zum Teilnummernfall 318→18. Gehört zu
  [#41](https://github.com/richtertoralf/race-vision/issues/41).
- **Teilnummern als Führung**: „12“ auf zwei verschiedenen Tracks, „30“, „002“,
  „1“; alle mit verdeckter Nummer. In der Zeitleiste finden sich 16 Suffix-
  und 4 Präfix-Wechsel (`bib-timeline-cases.json`), davon enden 15 richtig auf
  der längeren Nummer (etwa 5→255, 37→137, 118→18→118).
- **Zahl ohne Startnummer**: Siegerehrung „1“ (Urkunde), Run 1 mit 7 von 7
  Nummern auf Warnwesten, Jacken und Pflaster. Ohne Bereich und Richtung ist die
  Ausgabe am Zieleinlauf unbrauchbar; mit Bereich und Richtung trat der Fehler
  im Zieleinlauf nicht mehr auf, erst nach dem Kameraschwenk. Gehört zu
  [#42](https://github.com/richtertoralf/race-vision/issues/42)/[#43](https://github.com/richtertoralf/race-vision/issues/43).
- **Einstellige Korrekturen** laufen in 12 Fällen durch (131→133, 632→532,
  620→520, 303→503, 217→212); die Endnummer war in allen gesichteten Fällen die
  richtige. Typ 109→409 aus Linda damit bestätigt, nicht widerlegt.
- **Verpasste Zieleinläufe**: T496 (57 s relevant, Nummer 2xx sichtbar, keine
  Lesung) ist ein echter Fehltreffer. Von 133 zuletzt relevanten Tracks haben
  104 keine Lesung; die Stichprobe zeigt darunter überwiegend Ordner, Zuschauer
  und Kinder am oberen Wegende innerhalb des Polygons. Die Relevanzregel
  unterscheidet nicht zwischen Läufer und stehender Person; die vorhandene
  Stillstandsregel war nicht aktiv.
- **Zeitversatz der Standbilder**: 0,3–0,5 s; bei schnellen Läufern liegt die
  Box hinter der Person. Für eine belastbare Sichtung die Position um die
  Latenz des Decoders korrigieren oder das Analysebild aus dem Monitor-Export
  verwenden.

## Vergleich mit Linda (Erwartung aus dem Plan)

Vorab festgehalten war: kein neuer Fehlertyp, Teilnummernkonflikte bleiben,
solange #41 offen ist. Beides trifft zu. Unterschiede zur Linda-Situation:
Zieleinlauf statt Streckenkamera, Kinder- und Erwachsenenläufe mit drei
Nummernblöcken, Novemberlicht bis in die Dämmerung, Kamera nah an der Kegelgasse
mit Zuschauern und Ordnern im Bild. Eine Erkennungsquote wird wie bei Linda
nicht gebildet; jede falsche plausible Nummer ist oben einzeln benannt.

## Betrieb und Werkzeug

- Dienst und Logger liefen ohne Eingriff; die Quelle wurde nach dem Stream-Ende
  per API geschlossen. Statussicherung alle 5 min ersetzte die halbstündliche
  Handsicherung aus dem Plan.
- Abweichungen vom Plan: Produktivmodus statt Test, automatischer Run vor der
  Einrichtung, Monitoring-Stream aktiv, Kamera während laufender Erfassung
  umgesetzt, Monitor zeitweise vom Bediengerät nicht erreichbar (Firewall/Netz,
  nicht untersucht). Folgeaufgabe
  [#82](https://github.com/richtertoralf/race-vision/issues/82) (Einsatzkennung,
  Einsatzprotokoll, Export).
- Speicher: Runs 71 MB, Aufzeichnung 5,2 GB, Protokoll 31 MB.

## Reproduktion

```sh
python3 review/feldtest_mittweida/20261107/analyze_runs.py ~/race-vision-data/feldtest_mittweida/20261107
python3 review/feldtest_mittweida/20261107/extract_stills.py \
    ~/race-vision-data/feldtest_mittweida/20261107 /var/lib/mediamtx/recordings/course-live \
    ~/race-vision-data/feldtest_mittweida/20261107/frames
```

Beide Skripte lesen nur; das erste schreibt in sein eigenes Verzeichnis, das
zweite in den angegebenen lokalen Bildordner. Eingaben und Prüfsummen stehen in
`input-manifest.json`; die Run-Verzeichnisse selbst bleiben lokal.

## Offen

1. Menschliche Sichtung von mindestens 30 Zieleinläufen und Abgleich mit der
   offiziellen Ergebnisliste nach der Zuordnungsregel aus
   [FIELD_BASELINE_0_1_3.md](../../../docs/FIELD_BASELINE_0_1_3.md). Arbeitsliste
   mit Aufzeichnungspositionen: `sighting-worklist.json`.
2. Sicherung der Runs und der Aufzeichnung außerhalb dieser SSD nach
   [EXPERIMENT_POLICY.md](../../../docs/EXPERIMENT_POLICY.md); bisher nur lokale
   Prüfsummen.
3. Fachlich: Zusatzziffer und Teilnummer in #41 gemeinsam behandeln; Nummernkreis
   als optionales Wissen (Bestandsaufnahme Punkt 5) hätte 2601/2517/2311/2571
   und 2010 ausgeschlossen.
