# Dichtere Abfrage im Nahbereich v1 (Planungsversuch)

Primärer Ort für den Versuch, ob mehr Extraktionsversuche in dem kurzen
Abschnitt, in dem die Startnummer groß ist, fehlende Nummern liefern – und
welche Planung dafür am wenigsten Aufrufe braucht. Grundlage ist der Lauf
[E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md); Architektur:
[BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand:** Design festgelegt am 2026-09-24, **bevor** die zusätzliche
Extraktion lief (Commit `24737ed`); ausgewertet am selben Tag. Es ist ein
Versuch, keine beschlossene höhere Frequenz.

## Fragen

1. Lösen zusätzliche Versuche die 7 Zieleinläufe mit genau einer
   vollständigen Lesung?
2. Wie viele zusätzliche docTR-Aufrufe braucht das?
3. Wie viele zusätzliche Fehllesungen entstehen?
4. Ist eine feste höhere Frequenz sinnvoll, oder eine adaptive Planung nach
   Größe, Ansichtsänderung und bisheriger Evidenz?
5. Ab wann hat ein Track genug Evidenz, sodass weitere Versuche entfallen
   können?

## Aufbau

Personenerkennung und Tracking werden **nicht** neu gerechnet; es zählen nur
die Analysebilder des vorhandenen Laufs (10 Hz).

**Nahbereich** (aus den vorhandenen Lesungen abgeleitet: 98 % entstanden bei
≥ 150 px Personenhöhe): Personenbox ≥ 150 px hoch **und** Fußpunkt in der
Zone `zielkanal` der Szene.

**Eine Extraktion, viele Strategien:** docTR läuft einmal über **alle**
Analysebilder im Nahbereich der 111 Zieleinläufe (4 408 neue Versuche
zusätzlich zu den vorhandenen). Jede Strategie wählt daraus eine Teilmenge;
Zuordnung (v2) und Aggregation (v3) laufen je Strategie neu über genau diese
Teilmenge. Außerhalb des Nahbereichs gilt für alle Strategien die bisherige
Planung.

| Strategie | im Nahbereich |
|---|---|
| **B** Basis | bisherige Planung: höchstens alle 0,5 s, bei unveränderter Ansicht erst nach 10 s |
| **F5** | fest alle 0,2 s |
| **F10** | jedes Analysebild (10 Hz) |
| **G** größenabhängig | ≥ 300 px jedes Analysebild, 150–300 px alle 0,3 s |
| **F10-S**, **F5-S**, **G-S** | wie oben, aber **Abbruch**: keine weiteren Versuche, sobald der Track zur Zeit des Bildes bereits als `plausible` bekannt ist (Wissenszeit ≤ Bildzeit) |
| **N** Nachfassen | Basis, aber nach der ersten bekannten Zahlenlesung des Tracks jedes Analysebild bis `plausible` |

Wissenszeit wie im Lauf: Bildzeit + 2 s angenommene Verarbeitungszeit. Für
die Abbruch- und Nachfassregeln wird der Stand mit der Zuordnung aus
**F10** bestimmt (die Zuordnung hängt über den Filter für festen Bildtext
schwach von der Auswahl ab); die Kennzahlen jeder Strategie werden danach mit
eigener Zuordnung berechnet.

## Kennzahlen

Je Strategie, auf den 111 Zieleinläufen:

- **Aufrufe:** docTR-Versuche im Nahbereich und insgesamt; für Nicht-
  Zieleinläufe wird die Zahl der Aufrufe im Nahbereich nur gezählt.
- **plausible Nummern**, Statuswechsel gegenüber B.
- **die 7 Einzel-Lesungs-Tracks** (48, 135, 167, 190, 684, 753, 828) und
  die übrigen 39 gesichteten Fehlschläge: gelöst, wenn `plausible` mit der
  gesichteten Nummer.
- **Fehllesungen:** Zahl der vollständigen Konkurrenznummern je Track
  (`conflicts`); plausible Nummern, die von B abweichen oder neu sind, werden
  **alle gesichtet** (richtig/falsch).
- **Zeit:** Wissenszeit der ersten plausiblen Nummer relativ zur
  Zielquerung.
- **Evidenz-Sättigung:** für F10, nach wie vielen Versuchen im Nahbereich ein
  Track plausibel wird (Verteilung).

## Grenzen

- Falsche Nummern bei Nicht-Zieleinläufen unter dichter Abfrage werden nicht
  gemessen (keine Extraktion dort); dort nur die Kosten.
- 10 Hz ist die Obergrenze, weil Personenboxen nur für Analysebilder
  vorliegen; die Videoquelle hat 15 fps.
- Eine Szene, schwaches Material, keine menschliche Nummernwahrheit außer der
  Sichtung.

## Ergebnisse (2026-09-24)

4 408 zusätzliche docTR-Versuche in 8 560 s (1,94 s je Versuch, ein Prozess,
alle Kerne der Entwicklungs-VM). Daten: `review/e2e_runs/crosslauf_0931_dense/`
(`study.json`, `load_sim.json`, `checked_numbers.json`); Auswertung
`review/dense_study.py simulate`, Lastsimulation `review/load_sim.py`.
Nach dem Design ergänzt: Strategie **NR** (siehe unten) und die Regelvariante
`min_separation`.

**Richtigkeit** wurde gegen die an den Bildern geprüften Nummern bewertet
(`checked_numbers.json`, Sichtung durch Claude): Die 65 im Basislauf
plausiblen Zieleinläufe gelten als richtig; jede neue oder geänderte
plausible Nummer wurde einzeln angesehen.

### Strategien (Regel v3, 111 Zieleinläufe)

| Strategie | docTR-Aufrufe im Nahbereich | plausibel richtig / falsch | 7 Einzel-Lesungen gelöst | Median Wissenszeit nach Zielquerung |
|---|---:|---:|---:|---:|
| B Basis | 839 | 65 / 0 | 0 | 4,0 s |
| N Nachfassen (live, 2 s Latenz) | 1 027 | 68 / 1 | 1 | 4,0 s |
| **NR Nachfassen rückwirkend** | 1 970 | **72 / 3** | **7** | 3,3 s |
| G-S größenabhängig + Abbruch | 1 863 | 70 / 4 | 4 | 3,7 s |
| F5-S 5 Hz + Abbruch | 1 940 | 71 / 3 | 5 | 3,6 s |
| F10-S 10 Hz + Abbruch | 3 848 | 75 / 8 | 7 | 3,3 s |
| F10 10 Hz | 5 247 | 75 / 6 | 7 | 3,3 s |

Die „7 Einzel-Lesungen“ sind die im Design genannten Tracks; bei einem davon
(684) war die einzige Basislesung falsch (344 statt 544), gezählt wird die
richtige Nummer.

**NR** (nach dem Design ergänzt): Sobald die Basisplanung eine erste
Zahlenlesung liefert, werden die **bereits gesicherten** Momente desselben
Tracks im Abstand von ±1 s um diese Lesung ausgewertet – auch rückwirkend.
Das ist nur mit einem Vorrat gesicherter Momente möglich; live mit 2 s
Latenz (N) kommt das Nachfassen meist zu spät.

Feste Frequenzen hätten zusätzlich **2 300 (5 Hz) bzw. 4 526 (10 Hz)**
Aufrufe für Nicht-Zieleinläufe im Nahbereich gekostet, überwiegend stehende
Personen; deren Fehllesungen sind nicht gemessen.

**Falsche plausible Nummern** unter dichter Abfrage: Teilnummern („08“ von
208, „13“, „50“), Trikotaufdruck („92“), Fehllesung („1104“ statt 104),
Hintergrund bei einer Helferin („1“, „31“) und eine falsche Zuordnung („108“,
die Nummer eines Mannes, an das Kind vor ihm gebunden). Grund: Bei 10 Hz
wiederholt sich dieselbe Fehllesung in aufeinanderfolgenden Bildern; zwei
Bilder sind dann keine zwei unabhängigen Bestätigungen.

**Richtig korrigiert** hat die dichte Abfrage u. a. Track 684: Die einzige
Lesung im Basislauf war 344, die Bilder zeigen 544. Außerdem fand sie zwei
Nummern (230, 127), deren BIB in keinem Basisbild lesbar war.

**Regelvariante `min_separation`** (Bilder zählen erst ab Abstand):

| Strategie | 0 s | 0,5 s | 1,0 s |
|---|---:|---:|---:|
| B | 65 / 0 | 64 / 0 | 57 / 0 |
| NR | 72 / 3 | 68 / 1 | 65 / 0 |
| F10-S | 75 / 8 | 70 / 2 | 67 / 1 |

Sie senkt falsche Nummern, kostet aber richtige; keine Einstellung dominiert.
Die verbleibenden Fehler sind überwiegend keine Planungsfehler (Teilnummer,
Trikotaufdruck, Fehllesung) – sie brauchen eine Startliste, einen besseren
Leser oder eine Regel für kurze Nummern.

**Evidenz-Sättigung** (F10): Ein Track wird im Median nach **10** Versuchen im
Nahbereich plausibel (90 %: 36). Nach „plausibel“ weiter zu fragen, bringt
nichts: Abbruch spart 26 % der Aufrufe (F10 → F10-S) und schadet nicht.

### Last (Simulation aus den Zeitstempeln des Laufs)

Ankunft = Medienzeit der angefragten Momente, Bearbeitung 1,94 s je Versuch
(gemessen) bzw. ein Viertel davon („4×“, z. B. eine GPU oder ein schnellerer
Leser – angenommen, nicht gemessen), ein Worker, FIFO.

| Strategie | Last bei 1× (Mittel / stärkste Minute) | 4×: verpasst bei D = 15 s | 4×: verpasst bei D = 60 s | 4×: Median-Latenz |
|---|---|---:|---:|---:|
| B | 2,7 / 5,1 | 21 % | 0 % | 3,4 s |
| N | 2,8 / 5,6 | 33 % | 1 % | 5,2 s |
| NR | 3,3 / 7,7 | 73 % | 54 % | 66 s |
| F5-S | 3,3 / 9,6 | 69 % | 47 % | 52 s |
| F10-S | 4,4 / 16,0 | 98 % | 96 % | 655 s |

Mit **Priorität** statt FIFO (Basis-Momente vor Nachfass-Momenten, NR, 4×):
Die Basis verpasst bei D = 60 s **nichts** (wie B allein); die
Nachfass-Momente werden in Lastpausen ausgewertet, im Median nach 443 s.

## Deutung

1. **Mehr Versuche lösen die Einzel-Lesungs-Fälle** – aber nicht als feste
   höhere Frequenz: Sie kostet ein Vielfaches, zieht Fehllesungen nach sich
   und verlagert Rechenzeit auf stehende Personen.
2. **Am meisten bringt gezieltes, evidenzgesteuertes Nachfassen** (NR): Die
   erste Lesung zeigt, wann die BIB lesbar ist; die gesicherten Bilder um
   diesen Moment herum sind die wertvollsten. Das setzt voraus, dass diese
   Bilder **gesichert** wurden, bevor feststand, dass sie gebraucht werden.
3. **Genug Evidenz beendet die Arbeit:** Nach „plausibel“ werden keine
   weiteren Versuche gebraucht (Abbruch spart ein Viertel).
4. **Dichte Evidenz braucht eine dichte-bewusste Plausibilitätsregel**; die
   Wahl zwischen mehr richtigen und weniger falschen Nummern ist eine
   Consumer-Entscheidung, der Core liefert die Kandidaten mit Stütze.
5. **Diese CPU trägt die Kette nicht in Echtzeit** – schon die Basisplanung
   ist im Mittel 2,7-fach überlastet. Ein Puffer glättet Spitzen, aber keine
   Dauerüberlast. Mit etwa vierfacher Leistung trägt sie die Basis bei 60 s
   Verzögerung vollständig; Nachfassen passt dann nur mit Priorität in die
   Lastpausen.

## Grenzen

- Eine Szene (Zieleinlauf, meist einzelne Läufer), kein Pulk; 10 Hz als
  Obergrenze der Dichte.
- Richtigkeit an der Sichtung, nicht an menschlicher Wahrheit; die Regeln und
  NR wurden am selben Lauf entwickelt.
- Lastsimulation mit gemessener CPU-Zeit und angenommener 4-facher Leistung,
  ein Worker, keine echte Latenzmessung; Nachfass-Latenz bei Priorität ist
  eine Simulation.
