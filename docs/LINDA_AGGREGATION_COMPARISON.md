> Gesicherter Versuchsbericht aus fix/linda-exact-number-evidence. In `main` werden Bericht und Belege erhalten; experimenteller Code wird dadurch nicht aktiviert. Reproduktion: [Sicherungsbericht](EXPERIMENT_AUDIT_20261025.md).

# Linda: zweiter Vergleich einfacher Plausibilitätsregeln

Fortsetzung von [#41](https://github.com/richtertoralf/race-vision/issues/41)
und [PR #50](https://github.com/richtertoralf/race-vision/pull/50).
Die [erste Untersuchung](LINDA_AGGREGATION_EXPERIMENT.md) und deren Ergebnisse
bleiben unverändert erhalten. **Keine neue produktive Regel ausgewählt.**

## Vorab festgelegte Verfahren

Die Familie wurde [vor den neuen Ergebnissen in #41 festgehalten](https://github.com/richtertoralf/race-vision/issues/41#issuecomment-6402430056).
Keine BIB-Werte, Startliste, typische Nummernlänge oder Wettbewerbszugehörigkeit
gehen in Entscheidungen ein. Scoregrenze 0,5, zwei Bilder, Konkurrenzfaktor 2
und keine zusätzliche Mindestdauer bleiben unverändert. Es wurde kein
Schwellenraster optimiert.

| Regel | Unterschied |
|---|---|
| v3 | Unveränderte historische Teilnummernunterstützung |
| PR #50 | Nur exakte Scores; zusätzlich zwei Bilder Vorsprung bei enthaltenen konkurrierenden Zahlen |
| Exakte Scores | Gleiche exakte Evidenz, aber ohne diesen zusätzlichen Bildvorsprung; trennt dessen Wirkung vom Verzicht auf geliehene Teilnummern |
| Bildstimmen | Eine Stimme pro exaktem Medienbild statt Konfidenzsumme; alternative Hypothesen desselben Bildes zählen nicht mehrfach |
| Frühere Fragmente | Eine eindeutige Teilablesung darf eine längere Zahl nur unterstützen, wenn sie vollständig vor deren erster voller Lesung liegt. Spätere Verkürzung bestätigt keine frühere längere Lesung. Der längere Kandidat muss weiterhin mindestens so viele eigene Bilder haben. |

Die Alternativen leben ausschließlich unter `review/`. Die produktiven
Defaults von `Aggregation`, `BibFlow` und `LiveService` bleiben v3.

## Ergebnis an unveränderten Prüfpunkten

Alle 1083 archivierten Zahlenlesungen wurden kausal erneut ausgewertet.
Die 80 vorhandenen Sichtungen enthalten 29 richtige und 51 falsche einzelne
Lesungen; sie sind absichtlich ausgewählte **Entwicklungsdiagnostik**.
Die Einordnung gilt nur für die jeweils gesichtete Zeichenfolge am festgelegten
Prüfpunkt. Andere Leader desselben Tracks werden nicht nachträglich als
richtig oder falsch etikettiert.

| Regel | Alle plausiblen Meldungen | Richtige gesichtete Nummern am Prüfpunkt plausibel | Falsche gesichtete Nummern am Prüfpunkt plausibel |
|---|---:|---:|---:|
| v3 | 186 | 23 | 24 |
| PR #50 | 128 | 13 | 4 |
| Exakte Scores | 138 | 16 | 8 |
| Bildstimmen | 146 | 16 | 8 |
| Frühere Fragmente | 172 | 21 | 19 |

**Konkrete Verbesserung gegenüber PR #50:** Ohne dessen zusätzlichen
Bildvorsprung bleiben drei weitere richtige Prüfbestätigungen erhalten:
V059/323, V067/547 und V078/541. Gleichzeitig kehren vier falsche zurück:
V003/07, V005/17, V009/35 und V010/36. Der Bildvorsprung ist damit ein
nachweisbarer Teil der Regression, aber sein Weglassen löst die Konflikte nicht.

Die gerichtete Ergänzung erhält acht zusätzliche richtige Bestätigungen
gegenüber PR #50. Gegenüber v3 unterdrückt sie am ursprünglichen Prüfpunkt
fünf falsche Nummern: V004/09, V014/170, V018/2121, V019/2151 und V023/3221.
Zugleich fehlen zwei richtige: V057/62 und V077/106. Es entstehen an diesen
festen gesichteten Nummern keine zusätzlichen richtigen Bestätigungen gegenüber
v3, auch nicht unter den sechs korrekten ausschließlich vorläufigen Lesungen.

Diese Zahlen sind **keine Precision-/Recall-Messung**. Insbesondere sind
unterdrückte Fehlbestätigungen am ursprünglichen Prüfpunkt kein Beweis, dass
die Zahl später niemals erneut falsch gemeldet wird.

## Spätere Freigaben und Verzögerung

Für die 23 unter v3 am festen Prüfpunkt richtigen Kontrollfälle wurden die
ersten Ausgaben derselben Zeichenfolge auf demselben Track zusätzlich verglichen:

| Regel | Ohne spätere Ausgabe dieser Nummer auf diesem Track | Später als v3 ausgegeben | Größte zusätzliche Verzögerung dieser Kontrollfälle |
|---|---:|---:|---:|
| PR #50 | 3 | 7 | 1,666 s |
| Exakte Scores | 1 | 6 | 1,258 s |
| Bildstimmen | 1 | 6 | 0,918 s |
| Frühere Fragmente | 1 | 1 | 1,258 s |

Das ist ein Vergleich der Ausgaben, keine visuelle Bestätigung jedes späteren
Bildes. Bei der gerichteten Ergänzung fehlt V057/62 auf dem Track vollständig;
V077/106 wird 1,258 s später ausgegeben. V067/547 wird gegenüber v3 um
0,680 s früher ausgegeben. Ein früherer Zeitpunkt allein ist kein Qualitätsbeleg.

Auch die gesamte, überwiegend ungesichtete Ausgabe wird als Unterschied
pro Track-/BIB-Paar dokumentiert: PR #50 entfernt 57 Paare, exakte Scores 47,
Bildstimmen 43 (plus 4 neue), frühere Fragmente 16 (plus 2 neue).
Entfernte oder neue ungesichtete Paare werden ausdrücklich nicht pauschal als
Verbesserung oder Verschlechterung gewertet.

## Die drei bekannten Konflikte

| Regel | T1082: 3221 statt 322 | T1902: 2121 statt 212 | T2602: 07 statt 507 |
|---|---|---|---|
| v3 | Falsche 3221 ab 1399,988 s | Falsche 2121 ab 2284,280 s | Falsche 07 ab 3010,047 s |
| PR #50 | Keine 3221 | Keine 2121; 212 um 0,986 s später | Keine 07; 507 um 3,943 s später |
| Exakte Scores | Keine 3221 | Keine 2121; 212 ohne Zusatzverzögerung | 07 weiterhin ausgegeben; 507 später |
| Bildstimmen | 3221 erneut ab 1400,464 s | Keine 2121 | 07 weiterhin ausgegeben |
| Frühere Fragmente | Keine 3221 | Keine 2121; 212 ohne Zusatzverzögerung | 07 weiterhin ausgegeben; erste 507 ohne Zusatzverzögerung |

Die Bildstimmenregel zeigt das Risiko eines Vergleichs allein am alten
Meldungszeitpunkt: Dort ist 3221 noch offen, später reichen zwei falsche volle
Lesungen gegen eine richtige 322 zur Freigabe. Das ist keine erfolgreiche
Beseitigung des zugrundeliegenden Fehlermusters. Die visuelle Referenz bleibt
an ihren dokumentierten Einzelbildern verankert. Zusätzlich wurde die spätere
T1082-Lesung bei Medienzeit 1399,750 / Wissenszeit 1400,464 s aus dem archivierten
Video extrahiert und visuell geprüft: gedruckte BIB **322**, gemeldete **3221**.
Dieser [zusätzliche Bildbeleg](../review/linda_results/20261025-rule-comparison/supplemental-visual-review.json)
bestätigt den späteren Fehler der Bildstimmenregel. Er verändert nicht die
ursprüngliche 80er-Referenz oder deren Zählwerte.

## Kurze Sichtfenster, Kosten und Aussagegrenze

Alle Regeln akzeptieren im generischen Regressionstest zwei exakte ein- oder
zweistellige Lesungen in nur 30 ms. Es gibt keine Mindesttrackdauer.
Damit ist das Regelverhalten für kurze Evidenzfenster geprüft, aber keine
Erkennungsquote aller nur kurz sichtbaren Linda-Sportler nachgewiesen.
Die Einzelfallreferenzen liefern keine vollständige Dauer aller sichtbaren
lesbaren BIBs. Eine fehlende OCR-Lesung kann keine dieser Regeln rekonstruieren.

Die reine Aggregation sämtlicher gespeicherter Prüfpunkte brauchte pro Regel
in einem lokalen Lauf etwa 0,04–0,07 CPU-Sekunden. Video, OCR und der mögliche
zusätzliche Scheduler-Aufwand durch spätere Bestätigungen fehlen in diesem
Vergleich. Die bekannte Export-Rundungsgrenze von 0,714 s bei T1770 bleibt im
Benchmark ausgewiesen.

**Grenze der weiteren Optimierung:** Derselbe Verlauf aus einer längeren
und einer kürzeren OCR-Zahl kann sowohl eine zusätzliche falsche Ziffer als
auch eine ausgelassene richtige Ziffer beschreiben. Ohne unabhängigen Bildbeleg
entscheidet eine reine Zahlenregel diesen Fall nur aufgrund weiterer Annahmen.
Wiederholte exakte Zahlen belegen weder eine BIB-Fläche noch ihre Person.
Keine untersuchte Alternative erhält alle geprüften richtigen Bestätigungen
und verhindert zugleich die drei dokumentierten Konflikte. Weitere
Schwellenoptimierung auf dieser Stichprobe wäre kein belastbarer Fortschritt.

#41 bleibt offen und wird an diesem Punkt zugunsten der vorhandenen
Flächenprüfung in #42 zurückgestellt. Danach können neue unabhängige Evidenz
und die Personenzuordnung aus #43 die Kandidaten tatsächlich unterscheiden.
Ein neues Modell oder eine schwere Abhängigkeit ist damit nicht beschlossen.

## Reproduktion und gespeicherter Nachweis

```bash
.venv/bin/python -B review/linda_replay.py \
  --archive /home/tori/linda-auswertung.tar.gz --run-id 20261025T083027-38df8f \
  --cases /home/tori/linda-auswertung/vertiefung/videofaelle.json \
  --labels /home/tori/linda-auswertung/vertiefung/visuelle-pruefung.json \
  --compare-simple-rules --out debug/linda-round2
.venv/bin/python -B review/linda_rule_report.py debug/linda-round2 \
  --out debug/linda-round2/comparison.json
.venv/bin/python -B -m unittest review.test_linda_aggregation_rules \
  review.test_linda_replay review.test_linda_rule_report \
  racevision.test_bib_track racevision.test_live
```

Lokale Pfade sind Beispiele. 69 Tests bestanden, darunter Kausalität,
Duplikate, konkurrierende Vollzahlen, zeitgerichtete Unterstützung,
Ziffernumbenennung und Schutz vor Übertragung visueller Einzelurteile.
[Ergebnis und Provenienz](../review/linda_results/20261025-rule-comparison/)
halten die gemessenen Zählwerte, Regelversionen und Code-/Eingabehashes fest.
