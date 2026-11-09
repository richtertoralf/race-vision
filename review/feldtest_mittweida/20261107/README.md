# Feldtest Mittweida 07.11.2026 – Auswertung

Beobachtender Betrieb am Zieleinlauf des Sparkassenlaufcups Mittweida, Plan in
[FELDTEST_MITTWEIDA_20261107.md](../../../docs/FELDTEST_MITTWEIDA_20261107.md).
Software `main` `6d12ef9`, Version 0.1.4, Feldtestinstallation `/opt/race-vision`
auf dem Entwicklungsrechner, Quelle `rtsp://127.0.0.1:8554/course-live` (LPE →
SRT → MediaMTX, LPE-Produktion `mittweida-2026-11-07-20261106-170327`).
Auswertung 07./08.11.2026 aus den gesicherten Run-Dateien und der offiziellen
Ergebnisliste (raceresult), keine neue Inferenz, keine Änderung an Tracking, OCR
oder Aggregation. Status: **bewertet; menschliche Sichtung offen**.

## Ergebnis in Kürze

- Der Stream lief von 15:29 bis 18:20 Uhr (14:29:33–17:20:17 UTC). MediaMTX
  zeichnete 18 Segmente mit 5,2 GB auf; Race Vision erzeugte drei Runs.
- Der Hauptrun `ba2ae306…` lief 2 h 25 min mit Polygon und Richtungspfeil:
  38.571 analysierte Bilder bei 4,4 Bilder/s, Rückstand p95 0,48 s, Rechner-CPU
  im Mittel 58 %, Warteschlange nie über 3 Aufträge. Kein Überlastzustand.
- Zieleinläufe mit lesbaren Nummern gab es von 16:07 bis 16:46 Uhr. In dieser
  Zeit entstanden 81 der 82 plausiblen Nummern, 73 davon in den drei
  Startnummernblöcken 100–147, 201–261 und 500–547.
- Abgleich mit der Ergebnisliste: Alle 73 plausiblen Nummern des Hauptruns
  aus dem vergebenen Nummernkreis gehören zu einem Finisher, dessen Zielzeit
  39 bis 82 s (Median 50 s) nach der Lesung liegt. **Kein falsch positiver Fall
  innerhalb des Nummernkreises.** Die neun Nummern außerhalb (vierstellig,
  „12“, „30“, „002“, „1“) sind sämtlich falsch.
- Erkennungsrate je Wettbewerb, solange die Kamera auf der Zielgasse stand:
  2.560 m 26 von 57 Finishern (46 %), 8.650 m 26 von 45 (58 %), 4.400 m 21 von
  46 (46 %), zusammen 73 von 148 (49 %). Mindestens einmal gelesen wurden 94
  von 148 (64 %). Der 600-m-Kinderlauf fiel in den Run ohne Regeln (0 von 20),
  der 1.650-m-Lauf in den Kameraschwenk (0 von 22).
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
| Ergebnisliste | raceresult-API des Veranstalters (`selectorResult=12`), 209 Zeilen, 190 mit Zielzeit, fünf Wettbewerbe. Lokale Kopie `raceresult-selectorResult12.json` mit Namen, nicht versioniert; versioniert nur Nummern und Zeiten in `results-comparison.json`. |

Versioniert sind nur abgeleitete Daten ohne Personenbilder: `technical-metrics.json`,
`plausible-tracks.json` (Nummern, Zeiten, Aufzeichnungsposition), `bib-timeline-cases.json`
(Führungswechsel), `sighting-worklist.json`, `visual-judgments.json`, `input-manifest.json`
`results-comparison.json` sowie die Skripte `analyze_runs.py`, `extract_stills.py`
und `compare_results.py`.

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

## Abgleich mit der offiziellen Ergebnisliste

`compare_results.py` prüft jede plausible Nummer und jede einzelne Lesung gegen
die Ergebnisliste: Nummer vergeben, Zielzeit vorhanden, und Zielzeit im Fenster
nach der Lesung. Die Kamera stand nach Angabe des Betreibers etwa 30 s vor dem
Ziel; gemessen liegt die Zielzeit 39 bis 82 s nach der Lesung (Median 50 s,
Kinder und Walker am oberen Ende). Fenster: −15 bis +120 s.

| Wettbewerb | Nummern | Zieleinlauf (Ortszeit) | Finisher | plausibel erkannt | mindestens einmal gelesen | Kamera |
|---|---|---|---:|---:|---:|---|
| 600 m | 1–24 | 15:32–15:41 | 20 | 0 | 1 | Run 1, ganzes Bild, vor der Einrichtung |
| 2.560 m | 200–261 | 16:08–16:14 | 57 | 26 (46 %) | 40 (70 %) | Zielgasse |
| 8.650 m | 100–149 | 16:14–16:40 | 45 | 26 (58 %) | 31 (69 %) | Zielgasse, Dämmerung |
| 4.400 m | 500–550 | 16:31–16:49 | 46 | 21 (46 %) | 23 (50 %) | Zielgasse, Dämmerung |
| 1.650 m | 300–323 | 16:57–17:10 | 22 | 0 | 0 | Kamera auf Siegerehrung geschwenkt |

Befunde:

- **Keine falsch positive Nummer im Nummernkreis.** 73 von 73 plausiblen
  dreistelligen Nummern des Hauptruns passen zu Nummer und Zielzeit. Die
  Sichtung hatte 12 davon als „nicht prüfbar“ eingestuft; die Ergebnisliste
  bestätigt sie alle, auch 126 (T882) und 547 (T1072).
- **Alle neun Nummern außerhalb des Kreises sind falsch**: 2601, 2517, 2311,
  2571, 002, 30 sind nicht vergeben; 12 (zweimal) und 1 sind vergebene Nummern
  des 600-m-Laufs ohne Zielzeit, gelesen Stunden nach diesem Lauf, also
  Teilnummern beziehungsweise Fremdtext. Ein reiner Nummernkreis-Filter hätte
  sechs abgefangen, erst Startliste plus Zeitfenster je Wettbewerb alle neun.
- **Run 1 ohne Regeln**: 111 und 221 sind vergebene Nummern mit Zielzeit 30
  beziehungsweise 60 Minuten später, 1, 2, 11 gehören zum gleichzeitig
  laufenden 600-m-Lauf, passen aber zeitlich um 3 bis 5 Minuten nicht. Keine
  der sieben Nummern ist eine richtige Beobachtung.
- **Lesungen**: 460 Einzellesungen, davon 236 mit Nummer und Zeit passend, 103
  mit vergebener Nummer aber falscher Zeit (überwiegend Teilnummern, die mit
  den kleinen Nummern 1–24 des Kinderlaufs kollidieren), 89 nicht vergeben, 32
  ohne Zielzeit. Die Aggregation hat daraus 73 richtige und 9 falsche plausible
  Nummern gemacht und dabei alle falschen außerhalb des Kreises platziert.
- **Rate**: 49 % der Finisher der drei abgedeckten Wettbewerbe mit plausibler
  Nummer, 64 % mit mindestens einer passenden Lesung. Der Abstand zwischen
  beiden Werten ist der Spielraum der Aggregation; der Rest ist Sichtbarkeit
  der Nummer (Gurt, Arm, Jacke), siehe Sichtung.

## Vergleich mit Linda (Erwartung aus dem Plan)

Vorab festgehalten war: kein neuer Fehlertyp, Teilnummernkonflikte bleiben,
solange #41 offen ist. Beides trifft zu. Anders als bei Linda liegt mit der
Ergebnisliste erstmals eine vollständige Referenz vor; die Quote oben gilt für
diesen Zieleinlauf und diese Tragweise, nicht als allgemeiner Kennwert. Unterschiede zur Linda-Situation:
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
python3 review/feldtest_mittweida/20261107/compare_results.py ~/race-vision-data/feldtest_mittweida/20261107 30
python3 review/feldtest_mittweida/20261107/extract_stills.py \
    ~/race-vision-data/feldtest_mittweida/20261107 /var/lib/mediamtx/recordings/course-live \
    ~/race-vision-data/feldtest_mittweida/20261107/frames
```

Alle Skripte lesen nur; die ersten beiden schreiben in ihr eigenes Verzeichnis,
das dritte in den angegebenen lokalen Bildordner. Eingaben und Prüfsummen stehen in
`input-manifest.json`. Die Run-Verzeichnisse und das Protokoll liegen seit 09.11.2026 im LFS-Archiv
`artifacts/feldtest-mittweida-20261107-rohdaten.tar.zst`, Wiederherstellung siehe
[FELDTESTDATEN.md](../../../docs/FELDTESTDATEN.md).

## Offen

1. Menschliche Sichtung von mindestens 30 Zieleinläufen, vor allem der 75
   Finisher ohne plausible Nummer: Nummer verdeckt oder trotz sichtbarer Nummer
   verpasst? Arbeitsliste mit Aufzeichnungspositionen: `sighting-worklist.json`,
   fehlende Nummern je Wettbewerb in `results-comparison.json`.
2. Sicherung der Aufzeichnung außerhalb dieser SSD nach
   [EXPERIMENT_POLICY.md](../../../docs/EXPERIMENT_POLICY.md); bisher nur
   Prüfsummen in `artifacts/feldtest-videos-20261109.sources.json`. Runs und
   Protokoll sind seit 09.11.2026 per LFS gesichert und aus GitHub geprüft
   wiederhergestellt (#102).
3. Fachlich: Zusatzziffer und Teilnummer in #41 gemeinsam behandeln. Startliste
   mit Zeitfenster je Wettbewerb als optionales Wissen (Bestandsaufnahme Punkt 5)
   hätte alle neun falschen Nummern des Hauptruns ausgeschlossen, ein reiner
   Nummernkreis sechs.
4. Organisatorisch an den Veranstalter: Startnummer vorn auf der Brust, nicht am
   Gurt und nicht unter der Jacke; Kamera nicht während laufender Erfassung
   umsetzen.
