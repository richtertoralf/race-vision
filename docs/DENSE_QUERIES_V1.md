# Dichtere Abfrage im Nahbereich v1 (Planungsversuch)

Primärer Ort für den Versuch, ob mehr Extraktionsversuche in dem kurzen
Abschnitt, in dem die Startnummer groß ist, fehlende Nummern liefern – und
welche Planung dafür am wenigsten Aufrufe braucht. Grundlage ist der Lauf
[E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md); Architektur:
[BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand:** Design festgelegt am 2026-09-24, **bevor** die zusätzliche
Extraktion lief. Es ist ein Versuch, keine beschlossene höhere Frequenz.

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

## Ergebnisse

Folgen nach dem Lauf.
