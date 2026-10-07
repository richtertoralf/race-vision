# Forensik des Biathlon-Liveversuchs P2

Publikationshinweis 2026-10-07: historischer Untersuchungsbericht, kein
Bestandteil der 0.1.3-Erkennungslogik. Die darin genannten großen Laufarchive
und privaten Quellen bleiben separat lokal gesichert; sie sind keine
Installationsvoraussetzung und werden mit der Field Baseline nicht hochgeladen.


Run `20261006T203453-b90d7c`, Branch `test/biathlon-live-v1`.
Versuchsplan: [BIATHLON_LIVE_V1.md](BIATHLON_LIVE_V1.md).

**Abgeschlossen am 2026-10-07:** Die vollständige 3:30-h-Auswertung und
finale Sicherungsgrenzen stehen in Abschnitt K. A–I dokumentieren den früheren
69-Minuten-Stand; J die ergänzende Untersuchung von Schießstandabschnitt 23.
[Speicherbefund und Bereinigungsplan](SPEICHERPLAN_20261007.md).

## Untersuchungsgrenze und Belege

**Gemessen:** Unveränderlicher Snapshot vom 2026-10-06 gegen 21:44 UTC,
Auswertungsgrenze `known_at ≤ 4163 s` (69:23 min Run-Medienzeit).
Erstes analysiertes Bild 4,396 s, letztes berücksichtigtes Bild 4161,976 s.
Der Run lief während der Untersuchung weiter. Dies ist eine vollständige
Auswertung des eingefrorenen verfügbaren Abschnitts, **kein Abschlussbericht
über den gesamten 03:26-h-Programmloop oder alle ca. 80 Sportler**.

8470 Analysebilder und ebenso viele Auswahlprotokolle, 13052 abgeschlossene
Job-Outcomes, 10960 angewendete Attempts, 8780 Ereignisse innerhalb der Grenze,
4122 Telemetriezeilen nach 30 s Warmlauf. Zusätzlich Roh-OCR, gespeicherte
OCR-PNGs, Track-Zusammenfassungen, finale Trackdetails und API-Ressourcen.
Der Snapshot enthält 8781 aufeinanderfolgende Ereignisse ohne Sequenzlücke;
das letzte liegt hinter der Auswertungsgrenze. Dateien wurden bei laufender
Aufzeichnung nacheinander kopiert; Grenzfilter und offene Jobs verhindern,
dass nicht zeitgleiche Dateiende fälschlich als vollständiger Abschluss gelten.

Lokaler Belegordner: `/home/tori/race-vision-biathlon-20261006/forensic_20261006`.
`manifest.json` enthält Bytezahlen und SHA-256 der eingefrorenen Primärdateien.
`derived/summary.json`, `details.json`, `extra.json`, `tracks.json`,
`all_tracks.csv`, `no_attempt.csv`, `telemetry.csv`, `assignments.jsonl` und
`examples.json` enthalten nachvollziehbare abgeleitete Daten.
Die drei Auswerteskripte und die Bildmontage-Erzeugung verändern keine
Inferenzregeln. **Keine Änderung am laufenden Code, Konfiguration oder Dienst.**

**Gesichtet:** Kameratypen anhand gespeicherter Szenenbilder, nicht anhand
vorhergesagter BIBs. Segmentzuordnung:
Schießstand 1/2/3/5/7/12/13/14; Start 6/9/19/20/21/22;
Ziel 8/10/11/15/16/17/18; Segment 4 Schwarz-/Übergangsbild ohne Tracks.
Das ist eine manuelle geometrische Einordnung der Produktion, keine Engine-
Kameraerkennung und keine Personen-Ground-Truth. Einzelne Übergänge innerhalb
eines Segments sind ohne vollständige Bildprüfung nicht ausgeschlossen.

**Betreiberangabe:** grob 80 reale Sportler. Weder deren vollständige Liste,
noch Sichtbarkeit je Kamera, identitätsbezogene Annotation, Startzeitpunkte
oder unabhängige Referenznummern sind für diesen Run eingefroren.
Deshalb wird keine Athleten-Recall-Quote erfunden. Auch menschlich gesichtete
Cropbefunde unten sind keine automatisch erzeugte Ground Truth.

## A. Executive Summary

**Vorrangige Korrektur:** Die ergänzende Prüfung von Schießstandabschnitt 23
steht in Abschnitt J. Dort fehlen liegende Athleten bereits in Detektion/
Trackaktivierung, während viele Tracks Hintergrundpersonen betreffen.
Der Schießstand-Athletenfunnel muss vor OCR beginnen.

**Sehr wahrscheinlich mehrere Hauptursachen, je Kamera unterschiedlich:**

1. **Gemessen / Codebefund:** Größeneligibilität verhindert schon die
   Auftragserzeugung. 1939 technische Tracks ohne Attempt waren nie nach den
   protokollierten Regeln leseberechtigt. Besonders am Schießstand werden
   entfernte Personen ausgeschlossen; die Regel kennt keine Bahnnummer.
2. **Gemessen:** Im dichten Startfeld ist OCR tatsächlich knapp. Etwa 56 % der
   dort abgeschlossenen Job-Outcomes sind Drop/Skip/Cancel; Queue-Median 14,
   angebotene Last Median 1,86. Die Vermutung „OCR nicht überlastet“ ist dort
   falsch. Drei-Sekunden-Verfall und 16-Jobs-Limit kaschieren den Rückstau.
3. **Gesichtet:** Identitätsvermischung innerhalb einzelner Tracks ist belegt
   durch gespeicherte Cropfolgen: T4894 enthält erst Leibchenaufdruck 135,
   später 140; T4916 erst 137, später 140. Wiederholte OCR unter einer ID kann
   somit verschiedene Personen zusammenfassen. Das ist nicht lediglich ein
   schlecht lesender OCR-Recognizer.
4. **Gemessen / abgeleitet:** Nur ca. 2 Analysebilder/s, kurze Tracks,
   Verdeckungen und Resets erschweren die Evidenzakkumulation. 863/3231 Tracks
   dauern unter 2 s. Elf Abschnittsresets liegen zwischen Ansichten desselben
   Kameratyps. Ob jeder davon ein falscher Schnittalarm oder ein tatsächlicher
   Bildsprung derselben Kamera war, ist noch nicht bildweise verifiziert.
5. **Gesichtet / Codebefund:** Körperausschnitte sind keine BIB-Lokalisierung.
   Sie enthalten Nachbarpersonen, Kleidung und Fremdtext. Teilziffern und
   zusammengesetzte Regionen bleiben trotz relativer Größenregeln möglich.

**Nicht die alleinige Hauptursache:** Eine dauerhaft lange OCR-Warteschlange,
Monitoring-Drops, eine generelle Lesepause nach Fehlschlag, ein Rollenfilter
oder ein lebenslanges Vier-Versuche-Limit. Dafür gibt es keinen Beleg.
Monitoring hat im Snapshot keine Drops/Restarts. Das sagt nichts über die
vielen von der Analyse ersetzten Quellbilder aus. CPU war ebenfalls nicht
nachweislich frei: Python Median 674 %, inklusive Kindprozesse 776 %,
bezogen auf einen logischen Prozessor = 100 %. Keine pauschale Aussage
„CPU unproblematisch“ aus niedriger Queue ableiten.

**Sicherheit:** Filter/Outcomes/Regeln sehr gut belegt; unterschiedliche
Leibchen in einzelnen Trackfolgen direkt gesichtet. Deren Anteil am gesamten
Athletenverlust, reale Teilnehmerzahlen und korrekte plausible Nummern sind
ohne menschliche Referenz nicht quantifizierbar.

## B. Funnel – technische Tracks, keine Teilnehmerquote

Alle Prozentwerte dieser Tabelle beziehen sich auf 3231 ausgegebene technische
Track-IDs. Interne, nie ausgegebene Tracker-Hypothesen sind nicht im Nenner.
Lücken in der ID-Folge erlauben keine Teilnehmerzählung.

| Stufe / Zustand | Anzahl | Anteil |
|---|---:|---:|
| technische Tracks | 3231 | 100 % |
| beendet / noch aktiv am Stichtag | 3222 / 9 | 99,7 / 0,3 % |
| mindestens ein angewendeter OCR-Attempt | 1197 | 37,0 % |
| kein angewendeter Attempt | 2034 | 63,0 % |
| mindestens eine zugeordnete Ziffernlesung | 265 | 8,2 % |
| mindestens ein Nummernkandidat | 265 | 8,2 % |
| jemals plausible | 30 | 0,93 % |
| zum Stichtag plausible | 28 | 0,87 % |
| no_attempt | 2034 | 63,0 % |
| no_reading | 932 | 28,8 % |
| unresolved | 237 | 7,3 % |
| Tracking-Lifecycle confirmed | 2927 | 90,6 % |

**Gemessen:** 30 `bib_plausible`-Ereignisse, 20 verschiedene plausible
Nummernstrings. 605 `bib_reading`-Ereignisse. Kein separater BIB-Status
`confirmed`: `confirmed` beschreibt die bestätigte Personenspur, nicht eine
bestätigte Startnummer. Auch `plausible` ist eine technische Regel, keine Wahrheit.

Unter bereits beendeten Tracks: no_attempt 2031, no_reading 930, unresolved 233,
plausible 28. Das sind ihre rekonstruierten Zustände zum Stichtag, nicht immer
exakt die Zustände beim Trackende; verspätete Ergebnisse können nachkommen.
`tracks.jsonl` entsteht beim Ende, `tracks_final.jsonl` erst nach 900 s
Retention. Der Snapshot enthält deshalb nur 2553 finale Detailzeilen, aber
3222 Endzusammenfassungen. Finale Zeilen allein würden jüngere Tracks unterschlagen.

### Getrennt nach Kameratyp

**Gemessen mit gesichteter Segmentzuordnung.** Helfer, Trainer und Zuschauer
sind enthalten; die Tabelle ist ausdrücklich kein Einzelkamera-Athletenrecall.

| Messgröße | Start | Schießstand | Ziel |
|---|---:|---:|---:|
| technische Tracks | 393 | 2268 | 570 |
| mindestens ein Attempt | 304 (77,4 %) | 660 (29,1 %) | 233 (40,9 %) |
| mindestens eine Lesung / Kandidat | 101 (25,7 %) | 139 (6,1 %) | 25 (4,4 %) |
| jemals plausible | 9 | 18 | 3 |
| zuletzt plausible | 9 | 16 | 3 |
| no_attempt | 89 | 1608 | 337 |
| no_reading | 203 | 521 | 208 |
| unresolved | 92 | 123 | 22 |
| Personen-Lifecycle confirmed | 375 | 2068 | 484 |
| Trackdauer Mittel / Median, s | 11,63 / 6,24 | 15,63 / 6,82 | 11,07 / 2,74 |
| Attempts je Track Mittel / Median | 3,53 / 2 | 2,98 / 0 | 4,92 / 0 |
| erster Attempt: Abstand zur ersten Beobachtung Mittel / Median, s | 1,79 / 1,03 | 4,76 / 0 | 0,92 / 0 |
| erste zugeordnete Lesung bekannt: Abstand Mittel / Median, s | 9,86 / 6,88 | 18,31 / 9,92 | 19,36 / 7,56 |
| erstmals plausible: Abstand Mittel / Median, s | 19,88 / 24,90 | 34,31 / 24,33 | 17,57 / 5,18 |

Zeitstatistiken jeweils nur für Tracks, die die entsprechende Stufe erreichen;
erster Attempt meint Aufnahmezeit, Lesung/plausible die Wissenszeit. Diese
Abstände sind technische Diagnostik, **keine Bewertung „vor dem Start“**.
Dafür fehlen echte Startzeitpunkte. Ebenso fehlen die relevanten Zielereignisse.

### Drei-Kamera-Gesamterkennung und Camera-ReID

**Codebefund:** Es gibt keine kameraübergreifende Personenidentität, keine
semantischen Kameraprofile und keine ReID-Merkmale im aktuellen Test.
`camera_reidentification=false` ist eine wahrheitsgemäße Statusangabe, kein
Schalter, der eine vorhandene ReID nur deaktiviert. Der Cutpfad beendet Tracks;
neue IDs sammeln neue Evidenz. `camera_segment` bezeichnet einen zeitlichen
Abschnitt, nicht eine dauerhaft identifizierte Kamera.

**Gemessen:** 84 ist an Start und Schießstand technisch plausible; 3 an Start
und Ziel. Andere Strings erscheinen mehrfach innerhalb derselben Kamera,
z. B. 42 in T4787/T4808 und 113 in T4897/T5069. Das sind mögliche Wiederfunde
oder Doppelzählungen, kein Nachweis derselben realen Person. Ein-/zweistellige
Strings könnten Teilnummern oder Werbung sein; Nummern können über Rennklassen
wiederverwendet werden. „20 Strings / 80 Sportler = 25 %“ wäre unzulässig.

**Nicht bestimmbar:** Einzelkamera-Recall, kombinierter Recall und ob ein am
Start verpasster bestimmter Sportler später erfolgreich identifiziert wird.
Die Vereinigung unabhängig validierter Identifikationen kann auch ohne echte
ReID einen Gesamtrecall liefern, wenn eine Startliste Rennklasse und eindeutige
Nummer festlegt. ReID könnte zusätzlich Evidenz über Kameras zusammenführen
und Lücken schließen; ihr quantitativer Zusatznutzen ist hier nicht gemessen.
Vorhandene Ansatzpunkte: Zeitachsen, Kandidatenhistorien, Crop-Pixel,
Kamerasegment und Nummernevidenz. Bekleidungsembeddings, Rennen-/Klassenkontext,
kalibrierte Übergangszeiten und verlässliche Kamerakennung fehlen.

## C. Scheduler-Analyse

**Gemessen:** Ganze eingefrorene Strecke nach 30 s Warmlauf, 1-s-Telemetrie.
`service_s` ist der gleitende Mittelwert, nicht die Dauer jedes einzelnen Jobs.
`oldest_pending_s` wird nur bei nichtleerer Queue ausgewertet; Margins enthalten
auch leere Queues. Zeitreihe steht in `derived/telemetry.csv`.

| Messwert | Min | Median | Max |
|---|---:|---:|---:|
| pending base | 0 | 1 | 16 |
| pending follow_up | 0 | 0 | 0 |
| oldest_pending_s, nichtleer | 0,34 | 1,26 | 4,02 |
| service_s, gleitend | 0,117 | 0,271 | 0,527 |
| age_at_start_s, gleitend | 0,383 | 0,821 | 2,781 |
| done_per_s | 0 | 2,687 | 6,086 |
| submitted_per_s | 0 | 2,786 | 17,155 |
| load | 0 | 0,760 | 7,817 |
| margin 15 s | 10,98 | 14,48 | 15 |
| margin 60 s | 55,98 | 59,48 | 60 |
| aktive Tracks | 0 | 15 | 22 |
| unresolved Tracks | 0 | 1 | 11 |
| Analyse-fps | 1,59 | 1,99 | 2,90 |

**Gemessen:** 45,0 % der Telemetriepunkte mit leerer wartender Queue;
24,8 % mit angebotener Last >1. Ein gerade arbeitender Job ist nicht pending.
Leere Queue beweist deshalb keine ungenutzte CPU und nicht einmal Idle-OCR.

| Kamera | Queue-Median | Anteil Last >1 | Anteil Queue leer | Job no_hit / executed / dropped / skipped / cancelled |
|---|---:|---:|---:|---|
| Start | 14 | 87,4 % | 6,1 % | 1171 / 213 / 1390 / 306 / 38 |
| Schießstand | 1 | 25,0 % | 39,3 % | 6424 / 337 / 2 / 321 / 9 |
| Ziel | 0 | 3,3 % | 68,8 % | 2724 / 73 / 0 / 19 / 25 |

Zuordnung nach Job-Aufnahmezeit; Telemetrie an Schnittgrenzen kann noch Last
des vorigen Abschnitts enthalten. `skipped` enthält auch laufende Ergebnisse,
die nach einem Schnitt bewusst nicht mehr angewendet werden.

**Gemessen:** Insgesamt 10319 no_hit, 623 executed, 1392 dropped,
646 skipped (628 stale, 18 camera_cut_inflight), 72 cancelled (camera_cut).
13061 Bilder wurden als selected protokolliert, neun Jobs waren an der Grenze
noch offen. Rund 15,5 % der ausgewählten Gelegenheiten gingen allein durch
max_pending/stale verloren. Fast alle max_pending-Drops liegen am Start.

**Codebefund / abgeleitet:** FIFO ist nicht fair je Track. Bilder werden
pro Frame für alle geeigneten Personen eingereiht; bei mehr als 16 wartenden
Jobs wird der älteste verdrängt. Bei dauerhafter Überlast kann ein Track seine
bereits ausgewählten Bilder verlieren, während der 12-in-20-s-Zähler sie
weiter als verbrauchtes Budget zählt. Außerdem ersetzt der Admission-Check
bei zwei wartenden Jobs kein altes Bild durch ein besseres. P2 benutzt nicht
mehr die promise-Priorität; „große Tracks ständig bevorzugt“ wäre für diese
Scheduler-Reihenfolge falsch. Große Tracks werden aber schon durch Eligibility
systematisch häufiger zugelassen.

## D. OCR- und Crop-Analyse

**Gemessen:** 21818 referenzierte PNG-Eingaben der zum Stichtag angewendeten
Attempts gegen ihre gespeicherten SHA-256 geprüft: keine Abweichung.
Median Eingabegröße 76×94 Pixel; Breite 29–907, Höhe 54–602 Pixel.
Das ist die native Körperregion vor docTR-interner 384er-Aufbereitung, nicht
die Größe der Ziffern. Hochskalieren erzeugt keine fehlenden Details.

**Codebefund:** Rumpf x5–95 %, y12–68 %; Unterkörper x5–95 %, y55–97 %
der Personenbox. Bei Breite >1,2×Höhe ein horizontaler Körperbereich x/y5–95 %.
Die Maske wird vor JPEG-Sicherung und erneut nach Dekodierung angewendet.
Die gespeicherten PNGs entsprechen den tatsächlichen Eingabearrays. Sie
belegen nicht unkomprimierte Originalpixel: vor PNG war JPEG-Dekodierung.
Große untere Maske ab y78 % des Gesamtbildes schließt mögliche Beinnummern aus.
225 Teilregionen waren mindestens 85 % grau und übersprangen den Modellaufruf;
516 mindestens 50 % grau. Der überwiegende Teil war nicht großflächig maskiert.
Graue Pixelzählung kann auch natürlich graue Pixel erfassen.

**Gemessen:** In Rohdateien bis Aufnahmegrenze 10965 Jobs, 7462 ohne jedes
Rohwort, 9711 Rohwörter, davon 950 reine 1–5-stellige Zahlen. Fünf Rohjobs sind
noch nicht in den angewendeten Attempts der Wissensgrenze enthalten; nicht
fälschlich als zusätzliche fertige Attempts zählen. Auf verknüpften fertigen
Jobs: 166 Zahlwörter unter Score 0,5, 100 außerhalb relativer Geometrie;
684 geometrisch/scoreseitig geeignete Zahlregionen, davon 47 durch
„größte Region je Körperbereich“ verdrängt. Keine weitere Maskenüberlappung
im rekonstruierten Wortfilter. Auswahl/dedup reduziert zusätzlich Evidenzen.
`no_hit` bedeutet leer nach diesen Filtern, **nicht zwingend kein Rohtext**.

**Abgeleitet durch kausale Attribution-Rekonstruktion:** 591 query_person,
14 other_person, 27 ambiguous, 1 no_person, kein static_text unter ausgewählten
Evidenzen. Rekonstruktion nutzt gerundete gespeicherte Boxen; exakte historische
Attributionsentscheidungen wurden nicht vollständig gespeichert. Die 14
Fremdzuordnungen entsprechen den publizierten Reading-Gründen. Static-text-
Unterdrückung ist nach diesen Daten kein dominanter Verlustpfad.

**Gesichtet:** Erfolgreich plausible Beispielbilder 81/61/64/84/62 enthalten
jeweils große vordere Leibchenflächen. Keine automatische Referenzfestlegung.
Unresolved- und no_reading-Bilder enthalten verdeckte Leibchen, schmale
seitliche Ausschnitte und Personen ohne sichtbare BIB; leere Lesung ist dort
nicht automatisch ein Fehler. Ohne Human-Labels kein Anteil „klar lesbar,
aber falsch“ bestimmbar.

**Gesichtet, kritische Trackfolgen:**

- T4924, t3845,676: der 69×167-Pixel-Rumpfausschnitt enthält überlappende
  Körper-/Nummernfragmente; Rohlesung `06145`, Score 0,913. Später t3858,136
  ist im selben Track eine andere, frontal sichtbare Leibchenfläche mit 102,
  zunächst ausgewählt als `02`; t3862,216 liefert sie `102`. Die Hypothese
  „docTR liest die ganze Zeit denselben klaren Sportler 102 als 06145“ wird
  durch diese gespeicherten Pixel widersprochen.
- T4894: t3823–3833 Leibchenaufdruck 135, t3845–3866 Aufdruck 140.
  Ausgewählte Lesungen `35,135,135,140,40,140`.
- T4916: zunächst Aufdruck 137, später 140; Lesungen
  `37,137,0,140,140,40,10`. Daher nicht pauschal „137/140 OCR verwechselt“.

Bildfolgen: `derived/track_identity_sequences.jpg`, Beispielmontagen
`examples_plausible.jpg`, `examples_unresolved.jpg`, `examples_no_reading.jpg`.
Alle zeigen Beobachtungen, keine eingefrorenen Truth-Labels.

## E. Erfolgreiche und erfolglose technische Tracks

**Gemessen:** „Erfolgreich“ bedeutet hier nur technisch plausible. Die
fünf gesichteten großen Leibchenbilder passen zu den genannten Kandidaten;
eine unabhängige Ground Truth und Start-vorher/nachher-Wertung fehlen.
Höhe ist Median der gesamten Trackbox, nicht nur der erfolgreichen OCR-Bilder.
Abstände sind Median der Aufnahmezeiten abgeschlossener Attempts.

| Track | Kamera | Dauer s | Attempts / Lesungen | erster Attempt nach s | Attempt-Abstand s | Personenhöhe px | letzter Leader / Status |
|---|---|---:|---:|---:|---:|---:|---|
| 3213 | Schießstand | 39,72 | 24 / 5 | 0 | 1,06 | 694,9 | 81 plausible |
| 3372 | Schießstand | 61,06 | 31 / 16 | 13,14 | 1,10 | 242,9 | 61 plausible |
| 3943 | Schießstand | 88,50 | 22 / 5 | 46,36 | 1,16 | 73,7 | 64 plausible |
| 4039 | Schießstand | 31,64 | 16 / 15 | 1,20 | 1,68 | 226,5 | 84 plausible |
| 4048 | Schießstand | 22,52 | 8 / 4 | 3,02 | 1,70 | 174,1 | 62 plausible |
| 4894 | Start | 42,82 | 6 / 6 | 0 | 10,10 | 270,4 | 135 unresolved |
| 4903 | Start | 41,80 | 5 / 2 | 11,10 | 3,81 | 297,8 | 138 unresolved |
| 4906 | Start | 59,62 | 4 / 1 | 10,82 | 11,86 | 276,4 | 3 unresolved |
| 4916 | Start | 55,22 | 10 / 7 | 6,42 | 3,52 | 314,7 | 140 unresolved |
| 4924 | Start | 27,14 | 5 / 3 | 3 | 5,03 | 299,6 | 06145 unresolved |
| 4891 | Start | 51,04 | 5 / 0 | 0 | 10,35 | 244,3 | no_reading |
| 4915 | Start | 56,38 | 4 / 0 | 7,58 | 1,72 | 201,9 | no_reading |
| 3732 | Schießstand | 128,64 | 1 / 0 | 63,26 | — | 101,6 | no_reading |
| 3643 | Schießstand | 170,66 | 27 / 0 | 122,56 | 1,19 | 58,3 | no_reading |
| 1901 | Ziel | 249,90 | 151 / 0 | 0 | 0,96 | 202,9 | no_reading |
| 2224 | Ziel | 188,58 | 0 / 0 | — | — | 79,3 | no_attempt |
| 3245 | Schießstand | 181,04 | 0 / 0 | — | — | 74,7 | no_attempt |
| 5333 | Start | 67,62 | 0 / 0 | — | — | 119,4 | no_attempt |
| 5354 | Start | 37,70 | 0 / 0 | — | — | 120,3 | no_attempt |
| 38 | Schießstand | 47,50 | 0 / 0 | — | — | 86,7 | no_attempt |

**Konkrete Entwicklungs- und Entscheidungsverläufe:**

- T3213: Lesungen 81×4 und 511×1; 24 ausgewählt/angewendet,
  32 window_budget, 16 cadence, 4 pending_limit. Erst plausible bekannt
  2454,976. Kein verlorener Job; Mehrbildregel stabilisiert den Kandidaten.
- T3372: 31 Attempts, 61×7 sowie neun andere Lesungen; 26 small_person,
  39 window_budget. Erst plausible 2589,596. Frühe Größe verhindert Auswahl.
- T3943: 81 small_person, 26 ausgewählt, vier stale, 22 Attempts;
  64×4 und 9×1. Erst plausible 3097,456. Lange Trackdauer allein täuscht:
  erste tatsächlich gelesene Aufnahme erst 46,36 s nach Trackbeginn.
- T4039: 21 ausgewählt, fünf stale, 16 Attempts; 84×13, 81×2.
  Erst plausible 3138,076. T4048: 14 ausgewählt, sechs stale, acht Attempts,
  62×4, erst plausible 3151,516.
- T4894: 26 ausgewählt, 20 max_pending-Drops, sechs Attempts und sichtbarer
  Personenwechsel. Zwei Lesungen je vollständiger konkurrierender Nummer
  erfüllen exact3 nicht. T4903: 26 ausgewählt, 21 Drops, nur zwei Lesungen
  138, 0,62 s auseinander; Mindestabstand 0,75 s zählt sie nur als eine
  unabhängige Evidenz. Drei vollwertige Wiederholungen fehlen.
- T4906: 36 ausgewählt, 31 Drops, einmal stale; vier Attempts, nur `3` einmal.
  T4916: 36 ausgewählt, 26 Drops; widersprüchliche Personenfolge, keine drei
  zeitlich getrennten identischen Vollnummern. T4924: 18 ausgewählt, elf
  Drops, zweimal stale; fünf Attempts, drei zugeordnete verschiedene Zahlen.
  Der längste Kandidat gewinnt bei gleicher Anzahl den Leader-Tie, nicht
  aufgrund eines Nachweises höherer BIB-Wahrscheinlichkeit.
- T4891: 33 ausgewählt, 28 Drops, fünf no_hit; gesichteter Crop überwiegend
  Helferjacke. T4915: 36 ausgewählt, 31 Drops, einmal stale, vier no_hit.
  Das widerlegt ein Vier-Versuche-Limit: 32 Gelegenheiten gingen vorher verloren.
- T3732: 230 small_person, nur eine ausgewählte Aufnahme; T3643: 232
  small_person, erst spät 30 ausgewählt, drei stale, 27 no_hit. Gesichtet
  sind diese Beispielcrops keine klar frontal sichtbaren Sportler-BIBs.
- T1901: 151 selected/151 no_hit, 425 window_budget. Gesichtet eine Person
  ohne sichtbare BIB. Langlebige Hintergrundpersonen binden Aufwand.
- Die fünf no_attempt-Beispiele haben ausschließlich small_person-Entscheidungen;
  kein Job, kein Attempt und daher keine Kandidatenentwicklung.

Alle Einzelzeiten, komplette Kandidatenänderungen, Auswahlsummen und Job-Outcomes
für diese zwanzig Beispiele: `derived/examples.json`. Die Auswahl ist gezielt
zur Ursachenprüfung und keine repräsentative Qualitätsstichprobe.

## F. no_attempt vollständig aufgeschlüsselt

**Gemessen aus Auswahlprotokollen und angewendeten Attempts:**

- 1939 Fälle: niemals geeignete Größeneligibilität; nie ein Job ausgewählt.
- 94 Fälle: Bilder ausgewählt, aber kein angewendeter Attempt. Zusammen
  159 max_pending-Drops, 60 stale-Skips und neun camera_cut-Cancels; an der
  Auswertungsgrenze können einzelne ausgewählte Jobs noch offen sein.
- Ein weiterer Fall T1407: nur vier small_person-Entscheidungen. Aus den auf
  0,1 Pixel gerundeten gespeicherten Boxen wirkt eine Beobachtung gerade noch
  geeignet; das ungerundete Laufprotokoll entscheidet small_person. Kein
  belegter anderer Sperrmechanismus. Somit **1940 Fälle ohne Auswahl**.

`derived/no_attempt.csv` enthält **alle 2034 Fälle**, Trackdauer, Kameraabschnitt,
Boxgrößen Min/Median/P95/Max, Zahl geometrisch scheinbar geeigneter Beobachtungen,
jede protokollierte Auswahlursache und Job-Outcomes. `tracks.json` ergänzt alle
Auswahlzeiten und Zeitverläufe. Kein OCR-Crop wurde für niemals ausgewählte
Tracks gesichert. Nur native Aufnahme/gespeicherte Szenenbilder erlauben spätere
Rekonstruktion; Original- und Run-Zeit müssen dafür verifiziert synchronisiert
werden. Ohne menschliche Prüfung keine Aussage, ob es ein Sportler war und
seine BIB lesbar gewesen wäre.

**Codebefund:** Es existiert in diesem Run kein zulässiges Streckenpolygon,
kein Start-/Zielprofil und keine Linienzone (`scene.file` und `near_zone` leer).
„Innerhalb des zulässigen Bereichs“ ist daher kein separater Gate. Körpergröße
entscheidet, nicht Position im Athletenkorridor.

**Gemessen:** 417 Tracks mindestens 30 s, darunter 187 ohne Attempt.
119 Tracks 30–50 s mit höchstens vier Attempts; 93 davon nie größenberechtigt.
Ihre Auswahlprotokolle zusammen: 8912 small_person, 44 selected, 15 cadence.
Das erklärt viele Screenshot-Beispiele, aber im dichten Startfeld besteht
zusätzlich der klar belegte Drop-Pfad. Nicht alle niedrigen Zähler haben
dieselbe Ursache.

**Semantik:** no_attempt heißt hier „kein angewendetes Ergebnis im TrackView“,
nicht verlässlich „nie etwas angefragt“. Ein angefragter, dann verworfener Job
zählt nicht. Model-Exceptions würden ebenfalls diesen Pfad nehmen; im geprüften
Service-Log gibt es keinen solchen Fehlerbeleg. 18 Attempts mit Status error
sind gezielter Schnittschutz, keine OCR-Ausnahmen.

## G. Mögliche Telemetrie- und Zeitfehlinterpretationen

**Codebefund:**

- `first_seen`: Medienzeit der ersten ausgegebenen Beobachtung; interne
  Trackerentstehung steht ggf. früher in `tracking_first_seen`.
- `started_known_at`: Live-Medienkante bei erstmaliger Bekanntgabe des Tracks,
  keine Startzeit des Sportlers und keine UTC-Wanduhrzeit.
- Attempt `known_at`: Live-Medienkante nach Verarbeitung; Aufnahmezeit steht
  getrennt in `frame.timestamp`.
- **`bib.known_at` wird bei jedem `_update_bib` neu gesetzt**, sogar wenn
  Kandidaten/Status unverändert bleiben. Es ist der Aktualisierungszeitpunkt,
  nicht die erste Bestätigungszeit. T3213 erstmals grün/plausible 2454,976,
  spätestes finales `bib.known_at` 2478,916. T355 Differenz 74,78 s.
  Die Beobachtung „bereits grün, known_at später“ ist damit gut erklärbar.
  Historisch erste plausible-Zeit aus `bib_timeline` oder `bib_plausible` lesen.
- Monitor und API verwenden denselben `view.bib`-Status; kein belegter
  abweichender Grün-Status. Monitor zeigt das letzte analysierte Bild mit
  dem zum Rendern vorhandenen Wissensstand, nicht strikt den Wissensstand
  seiner Aufnahmezeit. Zusätzlich können Browser-/Streamingverzögerungen
  verschiedene API-/Bildmomente gegenüberstellen.
- `confirmed` ist Personen-Lifecycle; `plausible` betrifft BIB. `unresolved`
  hat Ziffernevidenz, `no_reading` hat Attempts ohne zugeordnete Ziffern.
- `no_hit` bedeutet technische leere ausgewählte Evidenz; docTR-Rohtext kann
  zuvor vorhanden gewesen sein. Der Overlay-OCR-Zähler zählt angewendete
  Attempts, nicht alle geplanten Jobs und nicht die zwei Teilregion-Modellaufrufe.
- Positive 15-/60-s-Margin beschreibt nur aktuell wartende Jobs. Bereits
  verdrängte/verfallene Gelegenheiten fehlen darin vollständig.
- `load` ist angebotene Rate × gleitender Service-Mittelwert. Es ist keine
  gemessene CPU-Auslastung und keine echte Busy-Zeit. Kurzfristige Spitzen
  sowie arbeitende Jobs/Grenzen der Rate berücksichtigen.
- `retained` ist der temporäre Speicherbestand samt beendeten Tracks,
  kein kumulativer Trackzähler und erst recht keine Teilnehmerzahl.
- Analysebildfeld `variant: v7-v3` ist geerbter Runnername. P2-Zuordnung ist
  durch Verzeichnis, Snapshot, Producer P2 und Experimentstatus belegt.
- Der Run erhält 50 fps, verarbeitet aber nur rund 2 fps; Latest-Frame-Slot
  ersetzt Zwischenbilder. Null Monitoring-Drops und keine Analysepause >1,5 s
  sind deshalb kein Beweis, dass kurze lesbare Momente erfasst wurden.

## H. Ursachen und konkrete Codepfade

| Mechanismus | Laufbefund / fachliche Wirkung | Codepfad |
|---|---|---|
| Größeneligibilität | Höhe ≥4 % Bildhöhe UND max(Höhe/1080, Breite/1920) ≥12 %; stehend meist mindestens 129,6 px hoch. 43,2 px allein genügt nicht. Keine Track-Rollen-/Bahnenregel. | `review/biathlon_live.py:BiathlonFlow.capture`, Zeile 172 |
| Rate / Budget | mindestens 0,6 s zwischen Auswahlen, höchstens 12 in gleitenden 20 s; keine Lebenszeitgrenze. Fehlschlag setzt keine zusätzliche Pause. Budget zählt selected, auch später verworfene Jobs. | `BiathlonFlow.capture`, Zeilen 170–183 |
| Standbilddedup | globales maskiertes 96×54-Fingerprint, MAE ≤0,25 unterdrückt neue Momente; 122 Entscheidungen, nicht dominanter Gesamtausfall. Kein personenspezifischer Bewegungsfilter. | `BiathlonFlow.capture`, Zeilen 164–174 |
| Admission | maximal zwei wartende Jobs je Track, nicht inklusive bereits laufendem Job; bei Grenze keine neue Auswahl. | `BiathlonFlow.capture`, Zeilen 168–175 |
| Queueverlust | FIFO, global 16, ältester Job bei Überlauf verworfen; Alter >3 s beim Start skipped. | `racevision/scheduler.py:Scheduler.submit/next`; P2-Werte in `BiathlonFlow.__init__` |
| Reserve / Follow-up | Biathlon überschreibt Basiscapture, sichert nur base; keine Reservemomente, follow_until nach Apply geleert. Folgefenster bringt hier keine Zusatzchancen. | `BiathlonFlow.capture/apply`, `racevision/bib_flow.py:BibFlow.apply` |
| Plausible-Suppression | Basisjobs gehen weiter, Default cancelt nur follow_up, die hier fehlen. Kein „nach vier Versuchen aufgeben“. | `BibFlow.apply`, `cancel_kinds=(follow_up,)` |
| Crop / Auswahl | native relative Körperfelder; docTR 384; reine 1–5 Ziffern ≥0,5; Geometrie; größtes Ziffernfeld je Teilregion; kein gelernter BIB-Flächennachweis. | `BiathlonReader.extract`, `select_regions`, `racevision/doctr_reader.py:DoctrSpotter.extract` |
| Attribution | Zahlenzentrum muss im Körperraum liegen; Vorderperson/Mehrdeutigkeit/Static-Text-Regeln. Keine ReID. | `racevision/bib_attribution.py:TorsoAttributor.assign` |
| Trackwechsel | Kalman + IoU, keine Appearance-/BIB-Identitätsprüfung. Verlorenpuffer 1,5 s; Fehlzuordnung kann lange weiterleben. | `racevision/tracking/bytetrack.py:ByteTracker.update`, `Track.predict` |
| Schnittreset | großflächiger Thumbnailwechsel beendet alle Tracks, behält ID-Zähler; storniert Queue, trennt laufende Ergebnisse nach Segment. Auch innerhalb derselben Kamera. | `review/biathlon_run.py:Service.before_frame`, `BiathlonFlow.cut/apply`, `CutWatch.update` |
| Aggregation | drei vollständige identische Lesungen ≥0,75 s getrennt, doppelte Anzahl gegen gleichlange Konkurrenz. Leader-Tie bevorzugt längere Zeichenfolge; keine Rekonstruktion verdeckter Ziffern. | `review/biathlon_live.py:Exact3.state`, `racevision/bib_track.py:Aggregation._separated` |
| Zeit / Publikation | latest bib.known_at ist Updatezeit; Historie enthält erste plausible-Zeit. | `racevision/live_state.py:LiveState._update_bib`, `racevision/monitor.py:track_label` |

**Gemessen / gesichtet:** Trackdauer Median 5,74 s, Maximum 363,22 s;
863 unter 2 s, viele langlebige Hintergrundpersonen. Mehrere plausible Tracks
mit derselben Nummer und mehrere Nummern unter derselben ID. Exakte
Personen-Splits/Doppelzählungen lassen sich ohne Identitätsannotation nicht
vollständig beziffern. Niedrige Analysefrequenz ist plausibler Verstärker,
aber ohne Zwischenbild-Detektoroutputs nicht als alleinige Ursache bewiesen.

## I. Priorisierte Vorschläge – nicht implementiert

### P0: wahrscheinlich größte Wirkung auf richtige Identifikationen

1. **Kamera- und Athletenbereiche sauber trennen.** Start, Schießstand, Ziel
   als wiederkehrende Kameras erkennen; geprüfte Zonen/Größenprofile je Kamera.
   Helfer nicht aus dem Tracking verschwinden lassen, aber deren OCR-Aufwand
   begrenzen. Entfernte Athleten nicht mit einer einheitlichen 12-%-Regel sperren.
   Wirkung ist zu testen: kleinere BIBs können trotzdem unlesbar sein.
2. **Identitätsreinheit vor Mehrbildbestätigung sichern.** Die gesichteten
   Trackvermischungen verhindern verlässliches Voting. Native Sequenzen und
   Detektor-/Zuordnungsentscheidungen prüfen; schnelleres günstiges
   Zwischenbildtracking oder Appearance-Unterstützung als isolierten Versuch.
   Nicht einfach IoU-Toleranz erhöhen oder alte Nummer auf neue Box übertragen.
   Schnittalarme innerhalb derselben Kamera gezielt validieren.
3. **Startfeld-OCR fair verteilen.** Echte ausgeführte Chancen je ungelöstem
   Track berücksichtigen, Budget nicht allein bei verlorenen Auswahlen verbrauchen;
   globale Drops und Konkurrenz durch Hintergrundpersonen reduzieren.
   Das ist keine pauschale 10-Hz-OCR-Forderung. Auf diesem Rechner müssen
   Bildsicherung, günstiges Tracking und teure OCR getrennt budgetiert werden.

### P1: danach sinnvoll

4. BIB-Fläche statt beliebigem Körpertext lesen; Front/Rücken/Seite/Bein und
   liegende Haltung anhand unabhängiger menschlicher BIB-Regionen prüfen.
   Größter Text und hohe OCR-Confidence beweisen keine BIB.
   Keine Wiedereinführung des früher verworfenen feasibility_v1 als Vorfilter.
5. Kurze native Sequenzen häufiger sichern, geeignete Momente später lesen;
   Original-Aufnahmezeit und echte Wissenszeit getrennt erhalten. Ziel benötigt
   kurze Ereignislatenz, Start „vor Start“, Schießstand längere Bestätigungszeit.
6. Aggregation erst auf identitätsreinen Tracks beurteilen; Voll-/Teillesungen,
   längere falsche Strings und getrennte unabhängige Wiederholungen prüfen.
   Eine gelockerte plausible-Regel allein erhöht auch falsche Ausgaben.

### P2: Optimierung und Produktdaten

7. Zeitsemantik in API klarer ausdrücken (`last_updated_known_at` versus
   historischer erster plausible-Zeitpunkt); Auswahl-/Ausführungs-/Verlustzähler
   zusammen anzeigen. Dies ist ein Vorschlag, keine neue API im aktuellen Run.
8. Erst nach kameraintern stabilen Beobachtungen echte Camera-ReID untersuchen.
   Zunächst validierte Nummer + Rennen/Klasse + Zeitfenster für die Vereinigung;
   Erscheinungsmerkmale nur ergänzend. Kein quantifizierter Zusatznutzen hier.
9. Detektor-/Thread-/Modelloptimierung nur mit identischen nativen Sequenzen,
   fairer Last und unabhängigen Labels. CPU-Hardware bleibt unverändert.

### Minimale zusätzliche Daten für eindeutige Messung

- Kleine **blinde Betreiberannotation** pro Kamera: reale Personidentität,
  Sportler/Rolle, lesbare BIB und deren Region, Verdeckung, tatsächlicher Start
  bzw. Zielzeitpunkt. Keine Modelllesungen vorschlagen. Gleiche reale IDs über
  Kameraabschnitte, Rennen/Klasse und tatsächliche Teilnehmerliste.
- Pro analysiertem Bild alle **Detektorboxen vor Tracking**, Matchpaare,
  IoU/Kalman-Kosten, LOST/REMOVED-/Resetgrund; sonst kann „gar nicht detektiert“
  nicht von „detektiert, nicht ausgegeben/zugeordnet“ getrennt werden.
- Pro Auswahl ungerundete Boxen, explizite Eligibility-Grenzwerte und
  Masken-/Cropanteile; Admission-Ablehnung, Job-ID, jeder spätere Verlust.
  Bereits vorhandene Logs reichen für die meisten Gates; Pixelrundung bleibt
  bei Grenzfällen offen.
- Exakte Attributionsentscheidungen und verworfene Wortregionen mit Filtergrund
  speichern. Rohwörter/PNG sind vorhanden, aktuelle Rekonstruktion nutzt
  gerundete Geometrie und kann historische Grenzfälle nicht exakt beweisen.
- OCR-Worker busy/idle als Zeitintervalle und Modellaufrufe je Körperregion;
  `load`/pending reichen nicht zur Messung wirklich ungenutzter Kapazität.
- Verifizierte Synchronisierung zwischen nativer Aufzeichnung, Run-PTS und
  Programmloop; Snapshot-PNGs nur minütlich ersetzen keine Zwischenbildsequenz.

**Beantwortung der Produktfrage:** Der vorliegende Abschnitt zeigt erhebliche
Verluste vor OCR, echte OCR-Überlast speziell am Start und nachweisbare
Identitätsvermischung. Er rechtfertigt weder „OCR ist generell frei“ noch
„wir finden unter 10 % der 80 Athleten“. Einzelkamera-Recall und kombinierter
Drei-Kamera-Recall bleiben ohne personenbezogene Referenz offen. Der aktuelle
Run liefert noch keinen belastbaren Nachweis zuverlässiger Athletenidentifikation.

## J. Vorrangiger Nachtrag: Schießstandabschnitt 23 neu untersucht

Dieser Nachtrag ergänzt die 69-Minuten-Gesamtauswertung, ersetzt deren Zahlen
nicht rückwirkend und setzt die Reihenfolge der Schießstanddiagnostik neu:
**reale Athleten → Detektor → Tracker → Relevanz → erst dann OCR.**
Die vorherigen technischen Funnels sind keine Athleten-Funnels.

### Umfang und native Pixel

**Gemessen:** Eigener zweiter Snapshot des Abschnitts 23, Medienzeit
4168,996–4709,616 s (69:29–78:29), 994 Analysebilder. Belege unter
`forensic_20261006/section23`. 518 ausgegebene technische Track-IDs,
182 davon mit angewendetem Attempt, 1626 Attempts, 51 Tracks mit Lesung,
79 Reading-Ereignisse und zwei plausible-Ereignisse. Keiner dieser Werte
bestimmt die Zahl realer Athleten. 9183 small_person-Entscheidungen,
1801 selected, 1507 window_budget, 672 pending_limit, 594 cadence, drei
repeated_scene. 1799 abgeschlossene Jobs: 1543 no_hit, 83 executed,
173 skipped; zwei ausgewählte Jobs am Grenzstand nicht abgeschlossen.

**Gemessen / gesichtet:** Vier native 1920×1080-Bilder zu den tatsächlichen
Analysezeiten 4289,316 / 4409,856 / 4530,176 / 4650,376 aus der unveränderten
Quellaufzeichnung wiedergefunden. Gespeicherte 32×18-RGB-Fingerprints sind
jeweils bytegleich, ihre SHA-256 stimmen überein. Das ist eine starke
Synchronisationsprüfung des Analysebildes, kein SHA-Nachweis aller originalen
Full-HD-Pixel, die damals nicht separat gehasht wurden. Ermittelter PTS-Versatz
zur Segmentaufzeichnung etwa +983,09 s. Herleitung und Suchfenster in
`native_reconstruction.json`, `recovery.log`; Native-PNGs mit SHA-256.

Erster Suchversuch hatte nur zeitlich nahe Treffer und scheiterte am noch
nicht abgeschlossenen CSV-Segment. Diese Dateien bleiben als `*_approx1.png`
erhalten und sind **nicht Grundlage der Detektorprobe**. Mit erweiterter
Zuordnung wurden die vier Fingerprint-Treffer gefunden. Die erste
Detektorprobe scheiterte an der Serialisierung einer DedupDecision; Fehlerlog
bleibt erhalten, anschließend korrekt mit Dataclass-Serialisierung wiederholt.
Das sind Fehler der Offline-Auswertung, keine Liveabstürze.

### A. Detektor und Filter

**Codebefund:** `racevision/detection.py:PersonDetector`,
`PekingU/rtdetr_v2_r18vd`, gepinnte Revision
`5650961749fa93567c0d46fc7f43ea4f9e914107`, COCO-Klasse `person`.
Vorverarbeitung RGB/255, gesamtes Bild auf 640×640 interpoliert, ohne
seitenverhältniserhaltendes Letterbox. Personenscore aus Sigmoid;
Detektorschwelle 0,25. Keine Mindesthöhe/-fläche, kein Positions-/Bewegungsfilter
und **kein Ausschluss breiter flacher Boxen im Detektor**.

**Codebefund:** Vor dem Tracker aktive Duplikatunterdrückung
`racevision/dedup.py:suppress_duplicates`: IoU ≥0,8 oder konservative
Enthaltungsregel (0,85, relative Fläche ≥0,25, ähnliche Breite ≥0,70,
horizontaler Mittenabstand). Das ist kein allgemeiner Aspect-Ratio-Ausschluss,
kann aber überlappende Teil-/Ganzkörperboxen beeinflussen.

**Codebefund:** `default_tracking` setzt ByteTrack `low_thresh=0,25`.
Standardwerte: sichere Zuordnung ab 0,5, **neuer Track ab 0,6**, verlorene
Tracks 1,5 s behalten, Ausgabe-Mindestfläche 0. Kein `height > width`-Gate.
Eine Box zwischen 0,25 und 0,6 kann vorhandene Tracks stützen, erzeugt allein
keinen neuen Track. Die OCR-Eignung ist ein späterer, unabhängiger Größenfilter.
Der OCR-Reader enthält sogar eine horizontale Körpervariante. Das beweist
keine zuverlässige Liegedetektion, widerspricht aber einer allgemeinen
Softwareannahme „nur stehende Boxen erlaubt“.

### B. Detektorprobe auf passenden nativen Analysebildern

**Gemessen offline:** Unveränderter Detektor und Live-Schwelle 0,25,
ein Thread, mit Duplikatunterdrückung geprüft. Keine Liveparameter geändert.
Zusätzliche 0,05-Ausgabe ausschließlich Diagnose aus demselben Modelloutput,
nicht neue Inferenz oder Produktionsschwelle. Das Replay ist keine historische
Aufzeichnung der ursprünglichen Detektoroutputs; unterschiedliche Threadzahl
und Full-HD-Fingerprintprüfung begrenzen Aussagen zu numerischen Grenzfällen.
Die zu gespeicherten Liveboxen passenden Scores liefern starke Konsistenz.

| Run-Medienzeit | rohe Personboxen ≥0,25 | nach Dedup | tatsächlich ausgegebene Live-Tracks |
|---|---:|---:|---:|
| 4289,316 | 28 | 25 | 9 |
| 4409,856 | 41 | 33 | 10 |
| 4530,176 | 23 | 23 | 17 |
| 4650,376 | 43 | 37 | 18 |

Diese Differenzen sind **nicht direkt Detektionsrecall**: schwache Boxen,
Duplikate und Trackeraktivierung müssen berücksichtigt werden. Niedrigschwellig
0,05 entstehen 135–167 Boxen je Bild, darunter viele unbrauchbare Hypothesen;
eine pauschale Schwellenabsenkung ist keine belegte Lösung.

**Gesichtet bei 4409,856:** Mehrere liegende Körper auf den Matten,
keine entsprechenden ausgegebenen Live-Tracks auf dieser Gruppe. Raw-Boxen
im Mattenbereich sind teilweise unvollständig oder umfassen den ankommenden
Sportler zusammen mit Matte/liegender Person. Scores etwa 0,26–0,48; keine
saubere stabile Ganzkörperverfolgung der liegenden Gruppe in diesem Bild.
Die nach Dedup verbleibenden schwachen Mattenboxen reichen nicht für die
0,6-Neutrackschwelle. Zwei unterschiedliche frühe Verlustpfade sind damit
sichtbar: unzuverlässige Körperlokalisierung und fehlende Trackaktivierung.
Kein Gesamtprozentsatz, da keine unabhängigen Körperboxen/Identitäten annotiert sind.

**Gesichtet / gemessen bei 4650,376:** Ein naher liegender Athlet wird
prinzipiell erkannt. Ganze horizontale Box etwa
`[796,458,1161,595]`, Score 0,431; stärkere Teilkörperbox
`[937,457,1161,563]`, Score 0,629. Beide bleiben nach Dedup erhalten.
Live verfolgt T6187 die stärkere, kürzere Box. Damit ist die Behauptung
„der Detektor kann grundsätzlich keine liegenden Personen“ **falsch**;
zuverlässige Erfassung aller liegenden Sportler ist ebenso wenig belegt.

**Gemessen T6187:** 15 Beobachtungen, 4644,736–4653,956 s, Dauer 9,22 s.
Sechs selected, vier small_person, vier pending_limit, einmal cadence.
Fünf fertige OCR-Inputs, überwiegend ohne Rohwörter; einmal `(`, einmal `-`.
Kein zugeordnetes Zahlreading. Endstatus no_reading. Bei t4650,376 ist die
Livebox nur ca. 228×105 px: weder Höhe/1080 noch Breite/1920 erreicht 12 %,
also small_person, obwohl die ganze reale Person deutlich breiter ist.
Die OCR-Eingaben `horizontal_body` enthalten überwiegend Oberkörper/Kopf;
die im nativen Bild sichtbare Beinnummer links am Körper liegt außerhalb
vieler stärkeren Teilbox-Crops. Hier ist fehlende OCR auf der Beinnummer
**Folge der unvollständigen Personbox**, nicht Beweis falscher OCR auf einer
vollständig übergebenen Nummer.

**Gemessen:** 20 IDs mit mindestens einer horizontalen Box in Abschnitt 23,
218 entsprechende Beobachtungen. Das sind keine 20 nachgewiesenen liegenden
Sportler; breite Oberkörper, Armhaltung und Personenüberlagerung können
ähnliche Geometrie erzeugen. Exakte Zählung liegender Personen, ihrer
Detektionen, Splits und Übergänge stehend→kniend→liegend erfordert die
menschliche Zuordnungsprüfung einer kontinuierlichen Sequenz. Die vier
Einzelbilder allein belegen keinen vollständigen Haltungsübergang.

### C. Rollenbewertung und OCR-Zielauswahl

**Codebefund:** Alle Beobachtungen bleiben `class=person`. Das ist für
Tracking korrekt. Die Bewegungs-Rollenbewertung erfolgt in
`TrackingPipeline.finalize → assess_record → roles.assess`, also beim
Abschluss des Tracks. Kein visueller Rollenklassifikator ist im aktuellen
`LiveService`-Aufbau angeschlossen. Laufende Tracks haben deshalb keine
wirksame Athlete-Zulassung; `BiathlonFlow.capture` prüft weder Rolle noch
Athletenzone. Auch eindeutig stationäre Helfer bekommen so OCR, solange
Größe und Budget passen. `unknown` ist kein Nachweis einer Sportlerrolle.

**Gemessen:** Von 505 Endzusammenfassungen des geprüften Abschnitts sind
500 role=unknown, fünf athlete; visual_evidence jeweils nicht verfügbar.
Das sind Modellrollen, keine reale Rollenverteilung. Bewegung allein darf
hier nicht „steht still = kein Athlet“ bedeuten: wartende und schießende
Athleten sind selbst lange stationär.

### D. T5429, T5497, T5527 ohne vorausgesetzte Sportlerrolle

**Gesichtet:** Für jede ID erster, mittlerer und letzter gespeicherter
Rumpfcrop geprüft; Montage `section23/requested_tracks.jpg`.
Die Bilder zeigen überwiegend rote Außenjacken an der Helfer-/Betreuerbande,
keine durchgehende Folge eines auf der Matte schießenden Sportlers. T5497
enthält am Ende zusätzlich einen vorbeifahrenden Sportler über der
Hintergrundperson. Die präzise Funktion Trainer/Offizieller/Zuschauer lässt
sich aus Kleidung allein nicht zuverlässig entscheiden. Eine eigene
„Helfer = Ground Truth“-Annotation wurde nicht erzeugt.

| Track | Dauer s | Attempts | zugeordnete Zahlen | ausgewählt | small_person | window_budget |
|---|---:|---:|---|---:|---:|---:|
| T5429 | 171,62 | 76 | 11 einmal | 78 | 79 | 142 |
| T5497 | 42,04 | 26 | 1 einmal | 26 | 0 | 36 |
| T5527 | 72,66 | 45 | 6 einmal | 46 | 0 | 54 |

**Gemessen:** Rollen am Ende bei allen drei unknown, visual_evidence null.
Die IDs verbrauchen zusammen 45,015 s OCR-Servicezeit von 488,919 s der
abgeschlossenen Jobs in Abschnitt 23, rund 9,2 %. **Das ist der Aufwand dieser
IDs, kein bewiesener 9,2-%-Helferanteil**, denn überlagerte/wechselnde Personen
und die nur stichprobenweise geprüften Crops verbieten diese Gleichsetzung.

**Abgeleitet / gesichtet:** Diese drei Beispiele dürfen nicht als
„lange beobachtete Athleten mit schlechter OCR“ verwendet werden. Die Daten
zeigen fehlende Relevanzselektion und teilweise unklare Identitätsreinheit.
Lange Helfertracks an sich sind kein Trackingfehler; ihre gleichrangige
OCR-Behandlung ist fachlich für diese Kamerasituation ungeeignet.

### E. Neu aufgebauter Athleten-Funnel für den Schießstand

| Stufe | im bestehenden Lauf bestimmbar? |
|---|---|
| reale Athleten im Bild, getrennte Personen | nur gesichtete Beispiele; Gesamtzahl offen |
| davon korrekt vom Detektor lokalisiert | vier Offlinebilder geprüft; Gesamtquote offen |
| davon stabiler, identitätsreiner Track | einzelne Fehl-/Erfolgsfälle belegt; Gesamtquote offen |
| davon als Athlete/relevant zugelassen | keine solche Zulassungsstufe im Test vorhanden |
| davon OCR / Lesung / Kandidat / plausible | technische Zähler vorhanden, Athletenanteil offen |
| BIB confirmed / richtig / vor Ereignis bekannt | kein BIB-confirmed-Status und keine Truth/Ereignisreferenz |

**Minimale zusätzliche Annotation:** Auf wenigen kontinuierlichen
Schießstandsequenzen alle realen Körper mit Person-ID, Haltung und Rolle
athlete / non-athlete / unklar markieren; BIB-Lesbarkeit separat. Für die
Rollen-Aufwandsquote Job-Aufnahmezeit einer solchen Person/Rolle zuordnen,
nicht ungeprüft die ganze langlebige Track-ID. Zwischen Helfer, Trainer,
Offizieller und Zuschauer kann zunächst eine gemeinsame non-athlete-Klasse
reichen. Danach rohe Detektorboxen, Trackerzuordnung und Jobs verbinden.
Die aktuelle Vierbildprobe ist eine gezielte Diagnostik, kein Dataset und
keine automatisch eingefrorene Ground Truth.

### F. Neue Priorität für den Schießstand

**P0, eigenständig:** Zuverlässige **Lokalisierung und Trackaktivierung
liegender, teilweise verdeckter Athleten** zuerst nachweisen. Der aktuelle
allgemeine Detektor und seine Neutrackschwelle liefern in den geprüften
Szenen keine ausreichende Grundlage, obwohl einzelne nahe liegende Personen
erkannt werden. Kein Beleg für eine generelle Softwareverwerfung horizontaler
Boxen; kein Anlass, blind Aspect-Ratio-/Scoregrenzen zu lockern.

**P0 parallel:** Relevante Körper statt stationärer Hintergrundpersonen für
OCR priorisieren, mit geprüftem Schießstandprofil; Trackidentität rein halten.
**Erst danach P1:** BIB-Flächen/Crops für die tatsächlichen Athleten prüfen.
Die vorherige pauschale Hypothese „Schießstand = schlechte Liege-BIB-Crops“
ist als Erklärung unzureichend und wird hier ausdrücklich korrigiert.

Der Offlineprobe-Zeitraum steht in `detector_probe.json`; kurzfristige
Live-Durchsatzwerte während dieser Zusatzlast nicht als unbeeinflussten
Vergleich interpretieren. Laufender Detektor, Tracker, Rollen-/OCR-Regeln,
API und Monitoring wurden nicht geändert.

## K. Abschlussauswertung des vollständigen P2-Runs — 2026-10-07 UTC

**Geltung:** Dieser Abschnitt ersetzt die Zahlenbasis der Zwischenanalyse A–I
für den vollständigen Run. Die frühere 69-Minuten-Auswertung und die gezielte
Abschnitt-23-Untersuchung J bleiben unverändert als historische Befunde erhalten.
Keine Hochrechnung. Kennzeichnungen: **gemessen** = vollständige gespeicherte
Datenauswertung; **gesichtet** = gezielte visuelle Stichprobe; **abgeleitet** =
Schluss aus Daten und Code; **Hypothese** = noch nicht unabhängig bewiesen.

### K1. Sicherung, Abschluss und Vollständigkeit

**Gemessen:** Start 2026-10-06 20:34:53,238 UTC, Ende 2026-10-07
00:04:57,583 UTC. Etwa 3:30:04 Wandzeit; letzte gültige Live-Medienkante
12603,936 s, letztes Analysebild 12603,316 s. Supervisorgrund
`planned_media_duration`, `run_ended.reason=stopped`. Inferenz, Recorder,
Supervisor und native Aufnahme sind beendet. MediaMTX und dessen unabhängige
Monitoring-Prozesse laufen weiter und wurden nicht angefasst.

Der finale lokale Snapshot liegt unter
`/home/tori/race-vision-biathlon-20261006/final_snapshot_20261007`.
`reference_manifest.json` friert 70.449 Originaldateien mit Größen, SHA-256,
mtime und Pfaden ein: 15.028.730.694 Byte (14,00 GiB). Das komplette alte
Arbeitsverzeichnis einschließlich P0/P1, P2, Aufnahmen, Provenienz und früherer
Forensik wurde inventarisiert. Kein früherer Snapshot wurde überschrieben.
Während der Hashaufnahme und der anschließenden Metadatenprüfung keine
Änderung. Eine abschließende Wiederprüfung wird separat protokolliert.

**Sicherungsgrenze:** Das Manifest ist ein festgelegter Inhaltsstand, keine
zweite Kopie sämtlicher Nutzdaten und keine Dateisystem-/WORM-Sperre. Das neue
Archiv `artifacts/biathlon-p2-final-20261007.tar.zst` enthält sämtliche
inventarisierten Nicht-MKV-Dateien: insbesondere alle OCR-PNGs, Szenenbilder,
Logs, Rohdaten, P0/P1, Code-Snapshots und die frühere Forensik sowie die finale
Ableitung. Die nativen MKV-Dateien sind vollständig gehasht, bleiben aber am
Originalort. Für eine vollständige unabhängige Sicherung ist eine externe
Kopie der MKVs und des Archivs erforderlich. Gleiches lokales Dateisystem ist
kein Schutz gegen SSD-Ausfall. Archivgröße, SHA-256 und Prüfung stehen im
zugehörigen Manifest; vor Erzeugung wurde die komprimierte Größe gemessen.

**Gemessene Abschlussprüfungen:**

- 10.254 `track_started` und genau ebenso viele `track_ended` und finale
  Trackdatensätze; alle finalen Tracks inaktiv.
- 28.386 lückenlos fortlaufende Ereignisse. Der reguläre API-Recorder enthält
  28.365; `api_shutdown.jsonl` ergänzt exakt die letzten 21. Vereinigte
  API-Ereignisse sind inhaltlich identisch zum Storage-Ereignisstrom.
- 41.390 ausgewählte Momente = 41.390 abgeschlossene Job-Outcomes.
  33.194 Attempts entsprechen exakt der Summe der finalen Trackzähler.
  33.119 `ok`, 75 `error` durch `camera_cut_inflight`.
- 33.194 Roh-OCR-Aufzeichnungen; 66.066 gespeicherte Eingabe-PNG-Referenzen,
  alle vorhanden und SHA-256-gleich dem Rohprotokoll. 2.110 zugerechnete
  Lesungen entsprechen exakt den finalen Reading-Listen.
- 25.510 Analysebilder und Auswahlprotokolle, 12.570 Telemetriezeilen,
  davon 12.540 ab Medienzeit 30 s. Letzter Queuezustand leer.
- Abschließende Attempts/Trackende können `known_at=12603,936` haben, obwohl
  `run_ended` mit 12603,896 protokolliert ist: getrennte Uhrabfragen in der
  Abschlusssequenz, kein Grund, diese gültigen letzten Zeilen zu verwerfen.

**Native Videogrenze:** 53 MKVs, letzte Segmentkante 12600,028 s der
Aufnahmezeit. Die native Kopie begann schon um 20:18:30 UTC mit `-t 12600`,
also vor P2. Die zuvor an vier Abschnitt-23-Bildern geprüfte PTS-Zuordnung
`source_pts = run_media_time + 983,09 s` ergibt native Abdeckung bis ungefähr
11616,94 s des Runs. Für die letzten rund 987 s / 16:27 min fehlt die
kontinuierliche native Kopie. Die volle OCR-PNG-/Protokollaufzeichnung reicht
bis zum Run-Ende. Diese Lücke ist nicht nachträglich heilbar; exakte native
Schnittzeiten im nicht aufgezeichneten Ende sind nur näherungsweise aus den
Analyseszenen rekonstruierbar. Die vier Fingerprint-Prüfungen ersetzen keine
Byteidentität jedes nativen Vollbilds. Ein Decoderhinweis
`co located POCs unavailable` steht im Capture-Log; kein Beleg für eine
komplette Beschädigung der Aufnahme.

### K2. Executive Summary und fachliche Aussage

**Abgeleitet, hohe Sicherheit für technische Ursachen:** Ein einziger
Engpass erklärt den Lauf nicht. Am Start ist der OCR-Zulauf wirklich
überlastet. Am Schießstand fehlen relevante Körper bereits in Detektion /
Trackaktivierung oder Größenzulassung, während Hintergrundpersonen viel
OCR bekommen. Am Ziel sind viele Tracks sehr kurz oder nicht größenberechtigt;
die meist leere OCR-Queue behebt das nicht. Ungezielte OCR auf Kleidung,
Identitätsvermischung und Bildumschnitte verschlechtern zusätzlich die
Nummernevidenz. Mehrbild-Voting kann wiederholte falsche Textziffern ebenso
stabilisieren wie eine richtige Startnummer.

**Widerspruch zu früheren Vermutungen:** „OCR ist nicht knapp“ ist für den
Start falsch; „Schießstand ist nur ein Liege-Crop-Problem“ greift zu spät;
„plausible = richtiger Athlet“ ist durch Helfer-Crops widerlegt. Ein pauschales
Heraufsetzen der OCR-Frequenz oder Lockern aller Schwellen ist nicht begründet.

**Nicht nachgewiesen:** Richtiger Einzelkamera-Recall, korrekte kombinierte
Drei-Kamera-Quote, Erkennung vor Start / am Zielereignis und die Gesamtquote
an ID-Switches. Es fehlen unabhängige Athleten-/Rollen-/BIB- und
Ereignisannotation. Weder 10.254 technische Tracks noch 61 verschiedene
plausible Ziffernstrings sind reale Teilnehmer. Die Betreiberangabe von etwa
80 Sportlern wird ausdrücklich nicht als Nenner benutzt.

### K3. Kameraeinordnung und vollständiger technischer Funnel

**Gesichtet:** Erste und letzte gespeicherte Szenenbilder aller 109
zeitlichen Segmente geprüft; `derived/camera_map.json` und Kontaktblätter
halten die Zuordnung fest. Start: 6/9/19–22/35–38/102/104–106;
Schießstand: 1–3/5/7/12–14/23/24/39/40/46/107–109;
unklar/weitere: 4 und 84–101; verbleibende Segmente Ziel.
Die Produktion enthält im Zielbereich unterschiedliche weite und nahe
Ansichten sowie zum Schluss bewegte Bilder hinter einer Abschlusstafel.
Deshalb wird nicht jeder Schnitt als Wechsel genau einer der drei festen
Kamerageometrien interpretiert. Semantischer Ort ist bestimmbar, physische
Kameraidentität ohne Produktionsmetadaten nicht durchgehend. Segment 4 ist
Schwarz-/Übergangsbild. Wetter/Overlays allein bestimmen keinen Kameratyp.
Die Stichproben schließen unerkannte Schnitte innerhalb von Segmenten nicht aus.

**Gemessen; Prozent jeweils bezogen auf technische Tracks der Zeile:**

| Ort | Tracks | ≥1 Attempt | Attempts | ≥1 Reading | Readings | Kandidat | je plausible | final plausible | no_attempt | no_reading | unresolved |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Start | 1153 | 923 (80.1 %) | 5129 | 245 (21.2 %) | 540 | 245 | 25 | 25 | 229 (19.9 %) | 679 (58.9 %) | 220 (19.1 %) |
| Schießstand | 7187 | 2273 (31.6 %) | 20997 | 494 (6.9 %) | 1124 | 494 | 52 | 48 | 4914 (68.4 %) | 1779 (24.8 %) | 446 (6.2 %) |
| Ziel | 1872 | 789 (42.1 %) | 6968 | 202 (10.8 %) | 446 | 202 | 16 | 15 | 1083 (57.9 %) | 587 (31.4 %) | 187 (10.0 %) |
| Weitere/unklar | 42 | 25 (59.5 %) | 100 | 0 (0.0 %) | 0 | 0 | 0 | 0 | 17 (40.5 %) | 25 (59.5 %) | 0 (0.0 %) |

Gesamt: 4.010 Tracks mit eigenem Attempt, 941 mit Lesung/Kandidat,
93 jemals plausible, 88 final plausible, 98 Plausible-Ereignisse und
61 verschiedene plausible Strings. Final: 6.243 no_attempt, 3.070 no_reading,
853 unresolved, 88 plausible. **Kein separater BIB-confirmed-Status.**
`lifecycle=confirmed` bestätigt den technischen Personentrack, nicht seine BIB.
Ein Sonderfall T10154 (Start) bekommt eine Nachbarzuordnung ohne eigenen
OCR-Auftrag; deshalb 230 Starttracks ohne eigenen Attempt, aber nur
229 final `no_attempt`. Die Summe eigener Null-Attempts ist 6.244.
Dieser Unterschied ist kein fehlender Datensatz.

| Ort | Lebensdauer Ø / Median s | Attempts Ø / Median | erster OCR-Start Median / P95 s | erste Lesung Median s | erstmals plausible Median s | Tracks <2 s |
|---|---|---|---|---|---|---|
| Start | 12.22 / 6.18 | 4.45 / 2 | 2.72 / 8.06 | 6.28 | 16.72 | 264 (22.9 %) |
| Schießstand | 14.20 / 6.42 | 2.92 / 0 | 2.56 / 24.18 | 8.89 | 21.18 | 1811 (25.2 %) |
| Ziel | 8.81 / 2.74 | 3.72 / 0.0 | 0.86 / 5.74 | 3.05 | 11.02 | 761 (40.7 %) |

Zeit bis OCR-Start nutzt `jobs.started_at − first_seen`, nicht das ausgewählte
Bilddatum. Das Feld `first_attempt_delay_s` im abgeleiteten Tracks-JSON ist
hingegen Bildzeit minus first_seen (Rundungsabweichungen ~0,0004 s), nicht
Queuewartezeit. Lesung/Plausible verwenden den ersten Übergang in der
Timeline, nicht den letzten API-Zustandszeitstempel. Diese Latenzen gelten nur
für die jeweils erreichte Stufe, sind kein Recall und am Start kein Urteil
„rechtzeitig“, solange der tatsächliche Start fehlt.

### K4. Scheduler, Fairness und Auslastung über den ganzen Lauf

**Gemessen:** Werte nach 30 s Warmlauf; Minuten-/Sekundenwerte sind auch in
`derived/telemetry.csv` vollständig verfügbar. `oldest` nur bei vorhandener
Queue; Last und Raten sind geglättete Telemetrie, nicht exakte CPU-Auslastung.

| Ort | pending min/med/max | oldest s min/med/max | service s min/med/max | done/submitted Median Hz | load min/med/max | Last >1 | Queue leer |
|---|---|---|---|---|---|---|---|
| Start | 0/13.0/16 | 0.34/2.08/3.50 | 0.117/0.245/0.535 | 3.50/6.47 | 0.04/1.61/7.95 | 72.7% | 14.2% |
| Schießstand | 0/2.0/16 | 0.34/1.70/4.40 | 0.197/0.288/0.583 | 2.90/3.17 | 0.15/0.90/2.89 | 37.4% | 30.4% |
| Ziel | 0/0.0/16 | 0.34/1.03/6.24 | 0.127/0.263/0.755 | 2.09/2.10 | 0.00/0.56/2.57 | 15.6% | 64.1% |

Follow-up-Pending ist im gesamten Lauf **0**. Base/Folge-Reserve darf hier
nicht als aktive Steuerung erklärt werden. `derived/per_camera.json` enthält
zusätzlich Min/Median/Max/P95 der Raten, FPS, aktiven und unresolved Tracks.

| Ort | ausgewählt | Attempt | ausgeführt/Auswahl | max_pending | stale | cut cancel | cut inflight | 15s margin min/med/max | 60s margin min/med/max |
|---|---|---|---|---|---|---|---|---|---|
| Start | 10292 | 5129 | 49.8% | 4492 | 556 | 115 | 13 | 11.50/13.06/15.00 | 56.50/58.06/60.00 |
| Schießstand | 23415 | 20997 | 89.7% | 119 | 2264 | 32 | 12 | 10.60/14.02/15.00 | 55.60/59.02/60.00 |
| Ziel | 7582 | 6968 | 91.9% | 26 | 413 | 175 | 48 | 8.76/15.00/15.00 | 53.76/60.00/60.00 |

**Start, abgeleitet:** 4.492 Drops + 556 Stale + 115 Cut-Cancel + 13
In-flight-Cut = 5.176/10.292 nicht regulär angewendete Jobs (50,3 %).
`BiathlonFlow.capture()` verbraucht das 12-in-20-s-Budget schon bei Auswahl,
auch wenn der Scheduler den Job danach verliert. In `Scheduler.submit()`
verdrängt das 16er Limit den ältesten wartenden Job; `next()` verwirft Bilder
älter als 3 s. FIFO nach Medienzeit ist **keine garantierte Fairness je
Athlet**. Ein begrenzter Queuepegel und positive 15/60-s-Margen verdecken
also einen erheblichen Verlust. 188 Starttracks haben ausgewählte Bilder,
aber keinen eigenen ausgeführten Versuch; 42 weitere nie Auswahl.
Einige große/kurze Tracks bleiben vollständig ohne Attempt. Die Messung
belegt Ungleichverteilung, aber ohne Rollen-/Personannotation nicht, dass
bestimmte reale Athleten systematisch schlechter behandelt werden.

**Schießstand, abgeleitet:** 119 Queue-Drops, aber 2.264 Stale-Skips.
Die Queue ist nicht überall frei (37,4 % Last >1), dennoch erklären diese
Verluste nicht die 4.753 niemals ausgewählten Null-Attempt-Tracks. Größen-
und Körperlokalisierung müssen separat betrachtet werden. Die Queue kann
mit Helferjobs beschäftigt sein; gesamt freie Kapazität ist kein Nachweis
für genügende Chancen auf dem relevanten Athleten.

**Ziel, abgeleitet:** Nur 26 Queue-Drops; 64,1 % der Telemetriepunkte Queue
leer. 413 Stale, 175 Cut-Cancel, 48 In-flight-Cut. Vor-OCR-Verluste dominieren
gegenüber max_pending: 1.027 Null-Attempt-Tracks werden niemals ausgewählt,
56 verlieren ihre ausgewählten Bilder vor Anwendung. Das ist kein Beweis,
dass diese 1.083 Tracks reale unerkannte Zieleinläufer sind.

**Ressourcen, gemessen:** Analyse-FPS Median 1,9, Mittel 2,026, Min/Max
1,39/3,0. 25.509 Bildabstände Median 0,52 s, Maximum 0,86 s; **keine** Lücke
>1,5 s. 629.978 empfangene Frames, 604.467 ersetzte Frames der
Latest-frame-Quelle; das sind bewusst nicht analysierte Quellbilder,
nicht Monitoring-Drops (Monitoring 0 Drops, 0 Restarts).
CPU Median Hauptprozess 694 %, Baum 796 % (100 % = ein logischer Kern).
RSS Median 1.079,7 MiB, Maximum 1.208,4 MiB; erste 30–600 s Median 1.032,6,
letzte 604 s 1.131,5 MiB. Anstieg beobachtet, keine bewiesene Speicherleck-
Diagnose. Ein leerer OCR-Puffer bedeutet wegen Detektion/Decoding nicht,
dass der Rechner insgesamt untätig ist.

### K5. Schießstand: Detektion vor Tracking vor Relevanz vor OCR

**Gesichtet / frühere Offlineprobe:** Die unverändert erhaltenen vier
nativen Abschnitt-23-Frames in J zeigen liegende Athleten ohne brauchbaren
Live-Track. Der allgemeine RT-DETRv2-r18vd@640 detektiert manche horizontalen
Körper, aber teilweise nur Teilkörper oder unter der Neutrackschwelle.
Die bereits durchgeführte Vierbildprobe wird jetzt nicht erweitert und nicht
als vollständige Quote ausgegeben. Rohdetektionen aller 25.510 Liveframes
sind **nicht gespeichert**; `analysis_frames` enthält ausgegebene
Trackbeobachtungen, nicht alle vom Detektor angebotenen Körper.

**Codebefund:** Klasse person; Detektorschwelle 0,25; ByteTrack low 0,25,
high 0,5, neue Identität erst 0,6, Lost-Frist 1,5 s, min_box_area=0.
Kalman + IoU, kein Erscheinungs-/Kleidungs-ReID. Kein generelles
height>width-Verbot und kein horizontaler Aspect-Ratio-Filter im Tracker.
Dedup-Kontainment kann Teil-/Ganzkörper beeinflussen; in der geprüften
4650,376-s-Szene blieben beide Boxen erhalten, also kein Beleg für Dedup als
alleinige Ursache. Vollkörper .431 gegenüber starkem Teilkörper .629 kann
aber die Aktivierung auf die falsche Region verschieben.

**Gemessen vollständig:** 375 Schießstand-IDs mit zusammen 4.367 horizontalen
Beobachtungen (width>1,2·height). Das sind **keine** 375 nachgewiesenen
liegenden Athleten. 4.751 eigene Null-Attempt-Tracks erfüllen in ihren
auf 0,1 px gerundeten Boxen niemals die Größenregel; zwei zusätzliche
Grenzfälle T1407 und T16634 sind wegen Rundung kein exakter Gegenbeweis.
Von 545 technischen Tracks mit 30–50 s Lebensdauer erhalten 345 höchstens
vier Versuche; 272 dieser 345 sind durchgehend größenunberechtigt.
Keine feste Vier-Versuche-Lebenszeitgrenze: T4143 erhält 191 Attempts in
363 s, andere Hintergrundpersonen ebenfalls sehr viele.

**Relevanz, Codebefund:** Rolle wird aus Bewegungsdaten beim Finalisieren
abgeleitet, nicht visuell erkannt und nicht als OCR-Zulassung verwendet.
7.097/7.187 Schießstandtracks enden `unknown`, 90 `athlete`; dies ist keine
verlässliche Rollen-Ground-Truth. Stationäre Helfer dürfen als Personen
lange getrackt werden, sollten fachlich aber nicht ungeprüft gleichrangige
OCR-Chancen erhalten. T5429/T5497/T5527 bleiben die gesichteten Helfer-
Beispiele aus J; keine Umdeutung zu Athleten. Eine vollständige
OCR-Zeitquote Athlete/Non-athlete bleibt ohne Jobzeit-Rollenannotation offen.

**Athleten-Funnel:** Reale Sportler → rohe Personendetektion → richtige
Trackaktivierung → identitätsreiner Track → Relevanz → Attempt → Reading →
plausible. Die ersten vier Stufen sind im kompletten Run ohne Annotation
und vollständige Detektorlogs nicht quantitativ bestimmbar. Die technische
Tabelle K3 beginnt ausdrücklich später. Positionswechsel stehend/kniend/liegend
sind einzelne gesichtete Problemstellen; eine vollständige Wechsel-/Verlustquote
ist nicht aufgezeichnet und wird nicht erfunden.

### K6. Ziel: gezielte Bildprüfung und Verluste

**Gesichtet:** Gespeicherte Szenen aus 25/29/33/41/79/103 wurden mit den
Boxen desselben Analyseframes versehen (`finish_S…jpg`). Beispielsweise
6016,476 s: naher Athlet und daneben Helfer sind beide getrackt; hinter der
Bande zusätzlich viele kleine Boxen. 6491,756 s: mehrere Athleten im
Nah-/Mittelbereich sind getrackt, aber zugleich Helfer und Hintergrund.
9136,256 s: sichtbarer Athlet auf der Zielzufahrt hat einen Track. Damit ist
„nur Helfer, nie Athleten“ für alle Zielbilder falsch. Diese Beispiele
beweisen umgekehrt keinen guten Durchlauf-Recall.

**Gemessen:** 761/1.872 Zieltracks (40,7 %) dauern <2 s, Median 2,74 s.
1.027 Tracks ohne Auswahl sind durchgehend größenunberechtigt. Ein schneller
Durchlauf bietet bei ~2 Hz nur wenige verschiedene Gelegenheiten. Die
.6-s-Cadence und Drei-Lesungen/.75-s-Unabhängigkeit begrenzen zusätzlich die
früheste Plausibilität. 4.651/6.968 OCR-Rohresultate ohne Textregion; nur
202 IDs bekommen zugerechnete Ziffern, 16 jemals plausible. Schnitte brechen
sogar begonnene Lesungen ab. Fehlende Rohdetektionen und Athletenannotation
verhindern die Trennung „gar nicht detektiert“ gegen „vom Tracker verloren“
für **jeden** realen Einläufer.

**Gesichtet, weiterer Fehler vor/bei OCR:** T8729 (317,30 s, 190 Attempts)
zeigt in den geprüften Crops eine dunkle Jacke ohne Sportler-Leibchen;
T14712 (155 s, 96 Attempts) eine rote Hintergrundjacke. Wiederholte
Textziffern ergeben final plausible `1`. Das ist ein belegter Fehlalarmtyp,
keine hochwertige Einzelkameraerkennung. OCR-Aufwand auf Helfern und
fehlende BIB-Flächenabgrenzung betreffen damit auch das Ziel.

### K7. Rohlesungen, Crops und Vergleichsfälle

**Gemessen:** docTR erhält die protokollierten PNGs nach Overlaymaskierung,
keine vollständigen unveränderten Personbilder. Torso x5–95 % / y12–68 %,
unten y55–97 %; horizontal breite Boxen x/y5–95 %. Diese Bereiche sind
Geometrie relativ zur **detektierten** Personbox, kein trainierter
BIB-Flächenfinder. Eine unvollständige Personbox kann Beine/BIB bereits
vor dem Reader abschneiden. Masken links/rechts oben und ab y78 % können
auch echte Körperinformationen überdecken; deren Flächen stehen pro Query
im Rohprotokoll. Frame-/Cropgrenzen bleiben rückverfolgbar.
Cropbreite Median 75 px, Höhe 94 px (alle 66.066 Eingaben); P95 244/280 px.
Große Monitorpersonen bedeuten nicht automatisch große Textziffern.

| Ort | Roh-OCR-Abfragen | ohne Textregion | ohne ausgewählte Ziffernevidenz |
|---|---|---|---|
| Start | 5129 | 3517 | 4574 |
| Schießstand | 20997 | 12791 | 19851 |
| Ziel | 6968 | 4651 | 6516 |
| Weitere/unklar | 100 | 58 | 100 |

`no_hit` meint keine verwertbare Evidenz nach Extraktion, nicht nachgewiesen
„keine BIB“. Rohtext kann Werbung sein, eine Ziffernregion unvollständig,
eine Nachbarperson eingeschlossen oder die eigene Nummer falsch gelesen.
T12645 liefert neben sichtbar derselben Athletenfläche wiederholt `000`
aus Kleidungssymbolen. T12119s spätere 216/218-Unstimmigkeit betrifft in den
geprüften Crops denselben Athleten: echter OCR-/Regionfehler, kein allein aus
Ziffernwechsel bewiesener Trackwechsel. Die Analyse montiert vorhandene
Crops; keine neue OCR, keine von uns erzeugte Ground Truth.

**Vergleichstabelle Ziel:** jeweils fünf finale plausible, unresolved,
no_reading und no_attempt; gezielt lang-/versuchsstarke technische Beispiele,
keine repräsentative Athlete-Stichprobe. Vollständige Werte einschließlich
Attempt-Abständen, Boxbreite/-höhe, Kandidaten und Jobgründen stehen in
`derived/diagnostics.json`; alle Tracks in `tracks.json`/`tracks.csv`.

| Track | final | Dauer s | Auswahl/Attempt/Reading | Leader | erster OCR-Start s | Attempt-Bildabstand Median s | max Höhe px |
|---|---|---|---|---|---|---|---|
| 8729 | plausible | 317.30 | 192/190/7 | 1 | 0.34 | 1.06 | 234.9 |
| 14712 | plausible | 155.00 | 96/96/16 | 1 | 0.60 | 0.98 | 545.4 |
| 8853 | plausible | 114.42 | 72/72/13 | 13 | 0.50 | 1.04 | 798.6 |
| 1866 | plausible | 55.62 | 36/36/6 | 3 | 1.06 | 0.98 | 831.8 |
| 9230 | plausible | 58.32 | 36/31/18 | 112 | 5.68 | 1.17 | 542.7 |
| 8730 | unresolved | 316.74 | 191/183/6 | 1 | 0.58 | 1.06 | 265.2 |
| 1814 | unresolved | 157.82 | 96/96/1 | 15 | 0.36 | 0.90 | 769.8 |
| 8471 | unresolved | 97.60 | 60/60/2 | 4 | 0.64 | 1.06 | 239.7 |
| 14435 | unresolved | 101.12 | 61/60/6 | 10 | 0.98 | 1.08 | 199.1 |
| 2276 | unresolved | 87.46 | 55/55/1 | 3 | 0.74 | 0.92 | 428.5 |
| 1901 | no_reading | 249.90 | 151/151/0 | — | 1.54 | 0.96 | 210.0 |
| 1732 | no_reading | 245.76 | 148/148/0 | — | 0.34 | 0.86 | 212.1 |
| 1733 | no_reading | 243.82 | 146/146/0 | — | 0.56 | 0.86 | 250.9 |
| 14711 | no_reading | 155.00 | 96/96/0 | — | 0.34 | 0.98 | 988.8 |
| 1900 | no_reading | 143.74 | 86/86/0 | — | 1.20 | 0.94 | 280.0 |
| 1592 | no_attempt | 34.98 | 0/0/0 | — | — | — | 47.6 |
| 1738 | no_attempt | 96.30 | 0/0/0 | — | — | — | 64.4 |
| 1850 | no_attempt | 41.82 | 0/0/0 | — | — | — | 125.4 |
| 2224 | no_attempt | 188.58 | 0/0/0 | — | — | — | 90.7 |
| 2225 | no_attempt | 49.14 | 0/0/0 | — | — | — | 81.0 |

Auch Start und Schießstand haben in `diagnostics.json` jeweils fünf Beispiele
pro Zustand. „Plausible“ in dieser Tabelle ist **kein Urteil richtig**.
Bei No-reading trotz vieler Attempts fehlt verwertbare Ziffernevidenz;
bei Unresolved fehlen hinreichend unabhängige/übereinstimmende dominante
Lesungen; bei Null-Auswahl wird überhaupt kein Query erzeugt.

### K8. Alle no_attempt-Fälle und Identitätsreinheit

**Gemessen:** `derived/no_attempt.csv` enthält **jede** der 6.244 IDs ohne
eigenen Attempt: Lebensdauer, Beobachtungen, max/Median-Boxgrößen, Auswahl,
Eligibilityentscheidungen, Job-Outcomes, Fehlergründe und Kamerasegment.
Es umfasst auch den Sonderfall T10154 mit zugeordnetem Reading.
5.839 IDs haben nie eine Auswahl, 405 haben 922 ausgewählte Jobs, die sämtlich
verfallen/gedroppt/abgebrochen wurden (533 max_pending, 330 stale,
58 camera_cut, 1 run_ended). Es gibt in P2 keine räumliche Lesezone,
Bewegungszulassung oder Rollen-Zulassung, an der diese IDs sonst scheitern
könnten. Zwei 0,1-px-Rundungsfälle bleiben bei nachgerechneter Größeneligibilität
unklar; die tatsächlichen `small_person`-Entscheidungen sind eindeutig geloggt.
„Wurde eine BIB wirklich sichtbar?“ ist ohne Annotation keine CSV-Spalte,
die automatisch belastbar ausgefüllt werden kann.

**Gesichtet / gemessen getrennt:** Zehn IDs enthalten mindestens zwei
verschiedene ≥3-stellige Strings mit je mindestens zwei Readings. Das ist
nur eine Verdachtsliste, keine zehn ID-Switches. Neue gesichtete Fälle:
T12685 zeigt zunächst einen Athleten mit anderem Leibchen/Kleidung als
später unter derselben Query-ID; T12119 zunächst eine rote Hintergrundjacke,
danach einen Athleten. Zusammen mit früher T4894 und T4916 sind mindestens
vier gesichtete unreine IDs dokumentiert, aber keine vollständige Quote.
T12645s `000` sowie 216/218 sind Gegenbeispiele zur automatischen
Gleichsetzung „anderer String = andere Person“. T7087/T8098 werden ohne
kontinuierliche Personenprüfung nicht als gesicherte Switches gezählt.

**Abgeleitet:** Track-Split = dieselbe reale Person bekommt mehrere IDs;
Merge/ID-Switch = eine ID enthält verschiedene reale Personen. Zahl kurzer
Tracks, fehlende Wiedererkennung und Resets zeigen Fragmentierungsrisiko,
quantifizieren aber keinen Split ohne Person-Ground-Truth. Ein in den
Monatagen zeitlich gefundener Cropvergleich ist noch keine vollständige
Tracking-Ground-Truth.

### K9. Kamerawechsel und kombinierte Identität

**Gemessen / gesichtet:** 108 Resets erzeugen 109 Segmente; 86 Übergänge
liegen innerhalb desselben semantischen Ortes, 22 zwischen Ortsgruppen.
„Gleicher Ort“ ist **nicht** automatisch „falscher Reset“: am Ziel wechseln
weite und nahe Ansichten, auf 84–101 bewegt sich die Kamera. Tafeln und
Schwarzbilder können ebenfalls die Cutheuristik auslösen. Im Startsegment
35–38 und Schießstand 12–14 sind zusätzlich Overlay-/Ansichtsänderungen
sichtbar. P2 schließt bei jedem erkannten Cut die aktuellen Tracks und
löscht lokale Zuordnungs-/Folgezustände; wiederkehrender Ort verbindet alte
IDs nicht. Genaue Schnitt-Recall/False-reset-Quote fehlt ohne Cutannotation.

**Codebefund:** `camera_reidentification=false` dokumentiert die tatsächliche
Abwesenheit einer kamerübergreifenden Personenidentität. `camera_segment`
ist eine fortlaufende Schnittnummer, kein stabiler Kameraschlüssel.
Gleiche OCR-Ziffern können Hinweise liefern, aber sind bei Fehlalarmen,
Teilnummern und unbekannter Nummerneindeutigkeit kein belastbares ReID.

**Gemessen, nur Stringmengen:** Start 24 verschiedene jemals plausible
Strings, Schießstand 33, Ziel 13; Vereinigungsmenge 61. Gemeinsame Strings:
Start/Schießstand {22, 3, 62, 84}; Start/Ziel {194, 3}; Schießstand/Ziel
{1, 112, 216, 3}. 37 Strings kommen im Schießstand/Ziel hinzu, die am Start
nicht plausible waren. **Nicht daraus ableiten**, dass 37 zuvor unerkannte
reale Athleten nachträglich gerettet wurden. Ein später richtig annotierter
BIB-Treffer könnte als produktspezifische Identität dienen, wenn eindeutige
Startliste, verifizierte Nummer und konfliktfreie Zeitevidenz vorliegen.
Das ist ein späterer Nachweis, kein vorhandener Mechanismus.

Einzelkamera-Recall bleibt offen; kombinierter Recall braucht die Vereinigungs-
menge unabhängiger **Person-IDs**, nicht Strings; Nutzen echter Camera-ReID
braucht zusätzlich kamerübergreifende Truth. Zuerst Lokalisierung/Relevanz
und Nummernrichtigkeit beheben: ReID repariert fehlende Körperdetektion oder
wiederholt falsch gelesene Jackenschrift nicht.

### K10. Telemetrie-/Zeitsemantik und konkrete Codepfade

**Codebefund / gemessen:** `first_seen` = erster ausgegebener Bildzeitpunkt;
`started_known_at` = Live-Medienkante der Bekanntgabe. `bib.known_at` =
Zeit der **letzten** Aktualisierung, auch ohne Zustandswechsel. Bei 93
jemals plausiblen IDs liegt dieser letzte Zeitstempel Median 11,52 s,
maximal 217,24 s nach dem ersten Plausible-Übergang. Damit kann ein früheres
grünes Overlay fachlich korrekt sein und der spätere API-Snapshot eine
spätere known_at zeigen. Erstes Grün aus `bib_timeline`/`bib_plausible`
rekonstruieren. Kein Beleg für eine zweite unabhängige Bestätigungslogik.
Wanduhr, Run-Medienzeit und native Stream-PTS sind verschiedene Zeitbasen.

| Ursache / Bedeutung | konkreter Pfad |
|---|---|
| Schwellwerte, Masken, zwei Leseregionen | `review/biathlon_live.py:BiathlonExtractor` |
| Größenregel → small_person | `review/biathlon_live.py:BiathlonFlow.capture` |
| 12/20-s-Budget bei Auswahl, .6-s-Cadence, pending 2 | dieselbe capture-Funktion |
| Queue 16, FIFO, Alter >3 s, Verdrängung ältester Jobs | `racevision/scheduler.py:submit`, `next` und `BiathlonFlow.__init__` |
| Cut: Cancel, In-flight-Evidenz verwerfen, keine Wiederverbindung | `BiathlonFlow.cut/apply`, `review/biathlon_live.py` und `racevision/live.py` |
| Detektionsschwelle und Overlaymasken vor Tracking | Biathlon-Liveadapter und gespeichertes `P2/config.yml` |
| neue Tracks erst .6, Kalman/IoU ohne Aussehen | `racevision/tracking/bytetrack.py:update`, `matching.py`, `kalman.py` |
| Personenbox-Dedup | `racevision/dedup.py` |
| Rollenabschluss aus Bewegung, kein OCR-Gate | `racevision/live.py` / Rollenassessment / `live_state.py:end_track` |
| Query-/Nachbarzuordnung, räumliche Textregionen | `racevision/bib_attribution.py` |
| exact3, Dominanz, keine BIB-confirmed-Stufe | `review/biathlon_live.py` Aggregator |
| latest bib.known_at und separate erste Timeline | `racevision/live_state.py:update_bib` |

**Keine fehlenden Mechanismen erfinden:** kein neues Localizer-Gate,
kein No-hit-Cooldown, keine lebenslange Vier-Versuche-Grenze, keine
bewegungsbasierte Athletenidentifikation und keine Camera-ReID in diesem
Test. Die rein geometrische Eligibility sperrt kleine Boxen auch auf
lang sichtbaren Personen; die fehlende Relevanzstufe lässt große Helfer
weiterlesen. Gesamt-CPU ist belastet, obwohl OCR lokal freie Slots hat.

### K11. Fehlende Daten und höchstens drei vorgeschlagene P0-Experimente

**Noch nicht implementiert / nicht gestartet.** Vollständige Referenzsicherung
auf einem unabhängigen Datenträger und freier Arbeitsraum zuerst. Nach
Archivprüfung/Bereinigungsfreigabe erst mit neuen expliziten Tests fortfahren.
P1 danach: BIB-Flächen lokalisieren statt Kleidung lesen, Masken prüfen,
Aggregation/known_at-Vertrag präzisieren. P2: ReID über verifizierte BIBs und
Startliste, Retention optimieren. Keine umfassende Engineänderung aus diesem
Produktionsstream ableiten.

#### P0-1 — Start: gleiche Chancen trotz Zulaufverlusten

**Eine Hypothese:** Auswahlbudget wird durch nie ausgeführte Jobs verbraucht;
eine Ausführungs-/Admission-basierte faire Vergabe erhöht die Anzahl korrekt
vor Start identifizierter Athleten. Betroffener Bereich künftig
`BiathlonFlow.capture` + `Scheduler.submit/next`; nur diese Hauptänderung,
Detektor, OCR und Aggregator identisch. Keine OCR-Hochfrequenz als zweite
Variante. Basis/Variante/Basis mit derselben kontinuierlichen Startsequenz.

**Truth:** 10–20 min kontinuierlicher Start, mindestens 20 unterscheidbare
Athleten mit Rolle, unabhängiger BIB, Lesbarkeitsfenster und realem Startzeitpunkt.
**Metrik:** korrekt plausible vor Start; Anteil Athleten mit mindestens drei
verschiedenen sinnvollen ausgeführten Bildern; Auswahl→Attempt-Verluste,
Attempt-Fairness, falsche plausible. **Aufzeichnen:** native Vollframes von
vor Inferenzstart bis nach Shutdown, Rohdetektor-/Trackerzuordnung,
Admissionentscheidung, nicht verbrauchtes/verbrauchtes Budget, Jobzeiten,
PNG/regionale Rohlesung, Events. **Erfolgskriterium vorab:** ≥15 Prozentpunkte
mehr lesbare Athleten mit drei Attempts und ≥10 Prozentpunkte mehr korrekt
vor Start, ohne zusätzliche falsche plausible Personen. **Abbruch:**
Speicher <5 GiB, Capturelücke, >1,5-s-Analysegap gehäuft oder Identitäts-/Truth-
Zuordnung ungeklärt; dann kein Qualitätsvergleich.

#### P0-2 — Schießstand: vollständiger Körper aktiviert einen Track

**Eine Hypothese:** Viele relevante liegende Körper sind im Detektor vorhanden,
werden aber wegen Aktivierung auf niedriger bewerteten Ganzkörperboxen nicht
zu brauchbaren Tracks. Zuerst unveränderte Rohdetektionsprüfung; nur wenn sie
bestätigt wird, **eine** Variante für die Neutrackaktivierung vollständiger
horizontaler Körper im Bereich `bytetrack.update` testen. Falls der Detektor
sie gar nicht liefert, Aktivierungsvariante verwerfen und Detektorfrage als
separaten späteren Auftrag behandeln. OCR/Scheduler unverändert lassen.

**Truth:** 5–10 min, mindestens 15 reale Athleten mit Bounding Box,
athlete/non-athlete/unklar, Haltung stehend/kniend/liegend und konsistenter
Person-ID; wenige handgeprüfte kontinuierliche Sequenzen statt Vollrennen.
**Metrik:** korrekt lokalisierte liegende Athleten → aktivierter identitätsreiner
Track, False-person-Rate auf Matten/Hintergrund. **Aufzeichnen:** sämtliche
Rohboxen/Score vor/nach Dedup, Schwellen-/Matching-/Aktivierungsgründe,
verlustfreie Frames; OCR nur nachgeordnet. **Erfolg:** ≥15 Prozentpunkte
mehr tatsächliche liegende Athleten mit ≥2-s-Track, höchstens +5 Prozentpunkte
Falschaktivierung. **Abbruch:** Rohdetektor-Recall unter 70 % im unabhängig
annotierten Satz (dann Hypothese falsche Ebene), anhaltende IDs auf Matten/
Ausrüstung oder fehlende Truth. Zahlen sind geplante Kriterien, keine Ergebnisse.

#### P0-3 — Ziel: mehr relevante Analysebilder durch begrenzte Bildregion

**Eine Hypothese:** Detektion auf der vollständigen Szene verbraucht zu viel
Zeit für einen schnellen Zielkorridor; eine pro fester Kamera annotierte
Analyse-ROI liefert auf derselben CPU mehr nutzbare Körperbilder je Durchlauf.
Künftig nur Detector-Input/Koordinatentransformation in `live.py`/Liveadapter
ändern; Trackerparameter, OCR-Cadence und Plausibleregel identisch.
Keine Mischung mit Start/Schießstand; nahe und weite Zielansicht getrennt.

**Truth:** 10–15 min einer wirklich festen Zielansicht, ≥20 Durchläufe mit
Person-ID, Box, Körper-/BIB-Lesbarkeitsfenster, Zielereignis; Helfer separat.
**Metrik:** Athleten korrekt detektiert/getrackt, nutzbare Analyseframes pro
lesbarem Durchlauf, richtige BIB bis Zielereignis, falsche plausible.
**Aufzeichnen:** 50-fps-Quelle mit PTS, ROI und alle Rawdetektionen, ausgelassene
Sourceframe-IDs, Trackzuordnungen, OCR-PNGs/Jobzeiten und Timeline.
**Erfolg:** mindestens 3 Analysebilder/s bei unverringertem Athlete-Detection-
Recall und ≥10 Prozentpunkte mehr korrekt rechtzeitige BIBs; kein zusätzlicher
plausibler Helfer. **Abbruch:** Kamera-/Zoomwechsel ohne korrekte ROI,
>5 Prozentpunkte verlorener Detection-Recall, fehlende native Aufzeichnung
oder Speicher <5 GiB. Falls die Aufnahme keine geeignete kontinuierliche
Zielansicht bietet, nicht durchführen.

### K12. Ausgeführte und nicht ausgeführte Arbeit

Vollständige JSONL-Neuauswertung, Event-/Zählerabgleich, OCR-PNG-Hashabgleich,
visuelle Szenen-/Cropdiagnostik und Archiv-/Plattenprüfung ausgeführt.
Die Skripte und Ergebnisse bleiben im finalen Belegordner und Archiv.
Keine neue Inferenz, keine neuen Modell-/Unit-Tests, da keine Engineänderung;
die ältere Vierbildprobe in J bleibt historisch gekennzeichnet.
**Keine Code-/Konfigurationsänderung, kein neuer Test, kein Dienstneustart,
kein Löschen, kein Commit/Push/Merge in diesem Auftrag.**
Dokumentation und neue Sicherungs-/Analyseartefakte sind die einzigen neuen
Arbeitsergebnisse. Die sichere Bereinigung ist nur vorgeschlagen:
[SPEICHERPLAN_20261007.md](SPEICHERPLAN_20261007.md).
