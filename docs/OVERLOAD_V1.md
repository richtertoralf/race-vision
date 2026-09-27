# Überlast im Livebetrieb v1 (Auftragsplanung nach Aussicht)

Primärer Ort für die Analyse der wachsenden Auftragswarteschlange im
Livedienst, die daraus abgeleitete Planungsregel und ihre Messung. Wie der
Livedienst plant, steht in [LIVE.md](LIVE.md#scheduler-und-moment-vorrat-im-livepfad);
Grundlage der Planung ist [BIB_EVIDENCE.md](BIB_EVIDENCE.md#momente-sichern-inferenz-einteilen).

> **Geltungsbereich:** Alle Messungen beruhen auf **einer Kamera und einem
> Video** (Erdmannsdorf-Zieleinlauf als Testvideo, siehe unten). Die
> Regelwerte – Personenhöhe als Maß, ×0,75 für abgeschnittene Personen,
> höchstens 2 wartende Aufträge je Track – sind daran gewählt und für andere
> Kamerapositionen, Auflösungen oder Sportarten nicht geprüft. Ob gelesene
> Nummern stimmen, ist nicht bewertet.

**Stand:** 2026-09-27, Lenovo M75q Gen 5 (12 logische CPUs, keine GPU),
Ubuntu 26.04.1, Python 3.14.4, torch 2.12.1+cpu, docTR 1.1.0.
**Implementiert** im Livedienst; die Offline-Wiedergabe `review/sched_run.py`
nutzt unverändert die bisherige Reihenfolge.

## Material und was es trägt

Quelle ist `finish-live` am lokalen MediaMTX: ein etwa einstündiges
Testvideo (Erdmannsdorf), das OBS in Endlosschleife per RTMP sendet. Das
Video stammt von YouTube (720p25, etwa 1 Mbit/s, mit Overlays); OBS schneidet
ein Overlay-Feld ab, sodass stellenweise nur etwa 350 px Bildbreite bleiben,
skaliert auf 1920×1080 und sendet mit 50 fps. Es gibt minutenlange Phasen
ohne Zieleinläufe und enge Pulks mit Zieleinläufen im Sekundentakt.

- **Last** (Ankünfte, Rückstand, CPU) ist an diesem Material aussagekräftig.
- **Lesequalität nicht:** `no_hit` bei dieser Quelle ist kein Nachweis über
  docTR. Ob gelesene Nummern stimmen, ist nicht geprüft (keine Ground Truth).
  Bewertet wird nur relativ: wann und wie oft eine Planungsregel Nummern
  liefert, die bei unbegrenzter Rechenzeit lesbar wären.
- **Videoloop:** Um etwa 22:30 Uhr MESZ (≈ 20:30 UTC) begann die Datei von
  vorn; OBS und der RTMP-Stream liefen weiter. Für Race Vision ist das kein
  neuer Lauf: Medienzeit und `run_id` laufen durch, sichtbar ist nur der
  Inhalt (mehr Tracks ab 20:31 UTC).

## Befund im Livedienst (vorher)

Dienst 0.1.1 mit Monitoring, 10 Minuten Telemetrie über die API
(20:23–20:33 UTC, *gemessen*):

- Der Worker schafft stetig 0,3–0,4 Aufträge/s (2,85 s je docTR-Aufruf),
  eingereicht werden in Pulks bis 6,5/s. Der Rückstand wächst auf 666
  wartende Aufträge; ab etwa 5 Minuten ist der älteste 300 s alt, danach
  verfallen Aufträge als `skipped: stale` (221 bis zum Ende).
- Ausgänge: 227 `no_hit`, 1 `executed`, 221 `stale`. 3 Lesungen
  („156“, „33“, „49“), jede **220–302 s** nach dem Bild (`known_at −
  media_time`) und Minuten nach Trackende.
- Deshalb zeigt das Monitoring keine BIB-Labels: Es zeichnet Nummern nur für
  aktive Tracks und Regionen der letzten Sekunde.

## Ursache

**Kapazität** (*gemessen*, Mitschnitt des Streams, jede Stufe allein bzw.
beide gleichzeitig wie im Dienst):

| | Detektion | docTR |
|---|---|---|
| allein, 6 Threads (torch-Standard) | 200 ms/Bild | 1,32 s/Ausschnitt |
| gleichzeitig, 6/6 Threads (wie im Dienst) | 1,93 Bilder/s | 0,53 Ausschnitte/s |
| gleichzeitig, 8/4 bzw. 4/8 Threads | 2,52 bzw. 1,68 Bilder/s | 0,42 bzw. 0,53 Ausschnitte/s |

Eine andere Thread-Aufteilung verschiebt nur Leistung zwischen den Stufen;
docTR schafft neben der Detektion höchstens etwa 0,5 Aufträge/s.

**Ankünfte** (*gemessen*, Wiedergabe von zwei Mitschnitten mit den Komponenten
des Dienstes bei 1,8 Analysebildern/s): 1,2 Basis-Aufträge/s im ruhigen Teil
(5 min), 3,4/s im dichten Teil (10 min, 219 Tracks). Jede analysierte
Beobachtung einer sich bewegenden Person ab 90 px wird ein Basis-Auftrag – im
Pulk ein Vielfaches der Kapazität. Das hatte der Dichte-Versuch vorhergesagt
([DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md#last-simulation-aus-den-zeitstempeln-des-laufs):
Last 2,7 im Mittel auf der CPU).

**Reihenfolge:** Die älteste Medienzeit zuerst heißt bei dauerhafter
Überlast: Jeder Auftrag wird später fertig als der vorige, bis er nach 300 s
verfällt. Die späten, großen Bilder eines Tracks kommen zuletzt in die
Schlange und damit zuletzt oder gar nicht dran.

## Wann BIBs lesbar sind

docTR einmal auf **jedem** Basis-Moment des dichten Mitschnitts (alle ab
423 px, von den kleineren eine Stichprobe von 174; *gemessen*):

| Personenhöhe (1080p) | ausgewertet | mit Nummer |
|---|---|---|
| unter 250 px | 113 | 0 |
| 250–400 px | 61 | 1 (2 %) |
| 400–600 px | 215 | 34 (16 %) |
| 600–800 px | 172 | 90 (52 %) |
| ab 800 px | 167 | 109 (65 %) |

- 61 der 219 Tracks sind überhaupt lesbar; ihre Treffer liegen im Median bei
  **89 %** der Trackdauer, 108 von 234 in den letzten 10 %: Läufer werden
  lesbar, kurz bevor sie das Bild verlassen.
- Am Bildrand abgeschnittene Personen liefern bei gleicher Höhe seltener eine
  Nummer (600–800 px: 3 von 23 statt 87 von 149; ab 800 px: 18 von 41 statt
  91 von 126).

Das Trackende ist live nicht vorher bekannt. Beobachtbar sind die Größe der
Person und ob sie abgeschnitten ist.

## Entscheidung

Im Livedienst (`racevision/scheduler.py`, `racevision/live.py`):

1. **Nach Aussicht statt nach Alter:** innerhalb der Basis zuerst der
   aussichtsreichste Moment, `promise` = Personenhöhe in Pixeln, ×0,75 wenn
   die Person am Bildrand abgeschnitten ist (`quality.cut_off`).
2. **Höchstens 2 wartende Basis-Aufträge je Track:** Ein aussichtsreicherer
   Moment ersetzt den am wenigsten aussichtsreichen (`dropped: superseded`).
   Überholte Bilder desselben Läufers stauen sich nicht mehr.
3. **Verfall nach der längsten Consumer-Verzögerung** (Standard 60 s statt
   300 s): Ein späteres Ergebnis ist für jeden Consumer zu spät. Verfallene
   Aufträge verlassen die Schlange aktiv, auch wenn die Reihenfolge sie nie
   erreichen würde.

Unverändert: Basis vor Nachfassen, Nachfassen und „plausibel“ wie bisher,
Sicherungsregel, keine feste Mindestgröße. Kleine Momente werden
ausgewertet, wenn nichts Aussichtsreicheres wartet (Lücken zwischen
Zieleinläufen); eine feste Grenze wie 400 px gälte nur für diese Kamera.

**Verworfen:** Thread-Aufteilung (verschiebt nur Leistung, siehe oben);
nur die Verfallszeit senken (Ergebnisse kommen dann nach knapp 60 s statt
nach 300 s, weiterhin keines rechtzeitig); feste Mindesthöhe (kamera- und
quellenabhängig).

## Messung der Regel

Simulation über den dichten Mitschnitt mit den echten `BibFlow`/`Scheduler`,
gespeicherten docTR-Ergebnissen und festem Aufwand je Auftrag
(`sim.py`-Wiedergabe, nicht eingecheckt; *simuliert*). „Rechtzeitig“ heißt
bekannt innerhalb von D nach dem Bild bzw. `plausible` innerhalb von D nach
Trackende. Referenz bei unbegrenzter Rechenzeit: 61 Tracks mit Nummer, 46
`plausible`.

| 2,85 s je Auftrag (wie live) | vorher: älteste zuerst, 300 s | je Track 1 | **je Track 2 (gewählt)** | je Track 3 |
|---|---|---|---|---|
| Tracks mit Nummer | 24 | 54 | **56** | 53 |
| … davon binnen 15 s / 60 s | 0 / 0 | 52 / 54 | **45 / 56** | 45 / 52 |
| Tracks `plausible` | 4 | 16 | **33** | – |
| … davon binnen 15 s / 60 s nach Trackende | 0 / 0 | 14 / 16 | **21 / 32** | – |
| Lesung nach dem Bild, Median | 302 s | 4,7 s | **7,2 s** | 7,6 s |
| wartend höchstens / ältester | 1 386 / 506 s | 33 / 63 s | **64 / 63 s** | 91 / 62 s |

Bei 2,0 s je Auftrag: vorher 10 `plausible`, keiner rechtzeitig; je Track 2:
39 `plausible`, 39 binnen 60 s. Je Track 2 statt 1, weil ein Track erst mit
mehreren übereinstimmenden Lesungen `plausible` wird. Der Randfaktor 0,75
bringt einen kleinen Vorteil (je Track 2, 2,85 s: 45 statt 40 Tracks binnen
15 s; 33 statt 31 `plausible`).

**Live** (Dienst aus dem Checkout gegen den Stream, Monitoring an, zwei
Fenster von 4 Minuten, *gemessen*):

| | Fenster 1 | Fenster 2 |
|---|---|---|
| eingereicht / Last | 1,3 Aufträge/s / 3,4 | 3,1 Aufträge/s / 7,9, bis 8 aktive Tracks |
| wartend höchstens, ältester | – (Telemetrie ausgefallen, siehe unten) | 30, 62 s |
| Alter ausgewerteter Momente bei Beginn | Median 3,2 s, 90 % ≤ 33 s | Median 4,6 s, 90 % ≤ 40 s |
| Lesungen | 9 auf 3 Tracks, alle 3 `plausible` („116“, „128“, „137“), Median 4,6 s nach dem Bild | keine – 20 ausgewertete Momente ab 600 px, kein lesbarer Zieleinlauf |
| Ausgänge | 212 ersetzt, 66 kein Treffer, 12 Evidenz, 25 verfallen | 197 ersetzt, 91 kein Treffer, 2 Evidenz, 34 verfallen |

Im ersten Fenster fiel der Telemetrie-Thread aus: `live.py` las die interne
Heap-Struktur des Schedulers, deren Einträge sich geändert hatten. Behoben
(`Scheduler.pending()`, Test mit wartenden Aufträgen), im zweiten Fenster
geprüft. Die Lesungen des ersten Fensters sind davon unberührt.

## Telemetrie unter der neuen Regel

`jobs.backlog_s`, `oldest_pending_s` und `deadline_margin_s` beziehen sich auf
den **ältesten wartenden** Auftrag. Das ist jetzt meist ein wenig
aussichtsreicher Moment, der bis zum Verfall wartet; die Fristreserve wird
dadurch oft negativ, obwohl die ausgewerteten Momente früh drankommen. Neu
ist deshalb `jobs.age_at_start_s`: mittleres Alter der letzten 30
ausgewerteten Momente zu Beginn ihrer Auswertung.

## Grenzen und offen

- Ein Material, eine Kamera: Randfaktor und „2 je Track“ sind daran gewählt.
  Richtig oder falsch gelesene Nummern sind nicht bewertet.
- Die Analyserate bleibt 1,5–1,9 Bilder/s; kurze Sichtfenster
  ([LIVE.md](LIVE.md#bild--und-lastverhalten)) begrenzt weiterhin die
  Detektion. Mehr Kapazität bringt nur ein schnellerer Leser oder eine GPU.
- Dauerbetrieb als systemd-Dienst über Stunden mit der neuen Regel ist nicht
  gemessen (zwei Fenster von 4 Minuten).
- Nicht umgesetzt, als Folgeaufgaben: Tracks, die schon `plausible` sind, bei
  Überlast nachrangig behandeln; der Telemetrie-Thread stirbt bei einer
  Ausnahme still (so geschehen im ersten Fenster); die Wiedergabeskripte und
  Mitschnitte dieser Messung sind nicht eingecheckt.
