> Gesicherter Versuchsbericht aus fix/linda-exact-number-evidence. In `main` werden Bericht und Belege erhalten; experimenteller Code wird dadurch nicht aktiviert. Reproduktion: [Sicherungsbericht](EXPERIMENT_AUDIT_20261025.md).

# Linda: exakte Evidenz als vorsichtiger Regelversuch

Entwicklungsversuch zu [#41](https://github.com/richtertoralf/race-vision/issues/41),
aufbauend auf dem [Offline-Replay](LINDA_OFFLINE_BENCHMARK.md).
**Ergebnis: bekannte Konflikte verhindert, aber relevante Regressionen. Keine
Freigabe als Ersatz der produktiven v3-Regel.**

## Implementierter Versuch

`ExactAggregation` verwendet denselben Datenvertrag, dieselben Scoreschwellen
und Wissenszeiten wie `Aggregation`. Sie wird im Offline-Replay zusätzlich
ausgewertet; `LiveService` und der Standard von `BibFlow` bleiben bei v3.
Es werden keine neuen Gewichte, Pakete oder Konfigurationsschlüssel eingeführt.

- Nur exakt gleiche vollständige Zeichenfolgen unterstützen einander.
  Enthaltene kürzere Zahlen leihen keine Scores oder Bilder an längere.
- Pro Nummer und Medienbild zählt höchstens der höchste Score, nicht jede
  alternative Hypothese desselben Bildes erneut.
- Alle Zahlen bleiben konkurrierende Kandidaten. Neben dem bisherigen
  Scoreabstand braucht der Leader bei einer enthaltenen konkurrierenden Zahl
  mindestens zwei zusätzliche exakte Bilder. Diese konservative Schranke
  verhindert die dokumentierte 2-gegen-1-Entscheidung bei `07`/`507`.
- Unverändert mindestens zwei Bilder, keine Mindestziffernzahl oder pauschale
  Mindestdauer. Zwei exakte ein-/zweistellige Lesungen in nur 30 ms können
  weiterhin plausibel sein. Ein einzelnes richtiges Bild bleibt sichtbar,
  aber vorläufig. Führende Nullen werden nicht veranstaltungsübergreifend
  verboten; in Linda sind sie laut Betreiber keine gedruckten BIBs.

Die Zwei-Bilder-Vorsprungregel ist eine **Entwicklungshypothese**, keine aus
unabhängigen Daten bestimmte optimale Schwelle. Teilfolgen verraten ohne
Zeichen-/Objektbeleg nicht, welche Länge tatsächlich gedruckt ist.

## Vollständiger Replay der gespeicherten OCR

| Größe | v3 | `4-experimental` |
|---|---:|---:|
| Plausible Meldungen | 186 | 128 |
| Unterschiedliche plausible Zeichenfolgen | 149 | 111 |
| Jemals plausible Tracks | 157 | 123 |
| Zuletzt plausible Tracks | 150 | 116 |

Diese Zählwerte sind **keine Qualitätsquoten**. Weniger Meldungen bedeutet
allein keine bessere Erkennung. Der Replay verwendet in beiden Fällen die
1083 tatsächlich archivierten Lesungen. Würde die neue Regel im Dienst später
bestätigen, könnte der Scheduler zusätzliche OCR-Aufträge ausführen; das ist
hier nicht simuliert und darf nicht als kostenfreie Verbesserung gelten.

## Belegte Konfliktfälle

Mediensekunden beziehen sich auf denselben Linda-Run, nicht auf UTC.

| Track / sichtbare BIB | v3-Meldung | Ergebnis des Versuchs |
|---|---|---|
| T1082 / 322 | `3221` ab 1399,988 s | Keine plausible Meldung; auch später zwei `3221` gegen eine `322` bleiben offen. Richtige einzelne `322` bleibt als Lesung erhalten. |
| T1902 / 212 | `2121` ab 2284,280 s, später `212` ab 2285,061 s | Keine `2121`; `212` ab 2286,047 s, also 0,986 s später als die richtige v3-Freigabe. |
| T2602 / 507 | `507` ab 3009,537 s, danach `07` ab 3010,047 s und wieder `507` | Keine `07`; `507` erst ab 3013,480 s, also 3,943 s später. |

Die visuell belegten Identitäten stammen aus der bereits vorhandenen
Fehleranalyse. Weitere Meldungen derselben Tracks werden dadurch nicht
pauschal visuell verifiziert.

## Regressionen an unveränderten diagnostischen Prüfpunkten

Die 80 früheren Sichtungen bleiben bewusst ausgewählte Entwicklungsfälle.
Gewertet wird ausschließlich die jeweilige gesichtete Nummer am ursprünglichen
Prüfpunkt, nicht ein beliebiger anderer Leader desselben Tracks.

| Schicht | Fälle | v3: gesichtete Nummer plausibel | Versuch: gesichtete Nummer plausibel |
|---|---:|---:|---:|
| Nicht gelistete plausible Zahlen, alle visuell falsch | 23 | 23 | 4 |
| Gelistete, ausschließlich vorläufige Lesungen | 33 | 0 | 0 |
| Systematisch ausgewählte gelistete plausible Fälle: 23 richtig, 1 falsch | 24 | 24 (23 richtig, 1 falsch) | 13 (13 richtig, 0 falsch) |

Am festen Prüfpunkt entfallen damit 20 zuvor visuell falsch belegte
Bestätigungen, zugleich aber **10 von 23 richtigen Bestätigungen**.
Diese Stichprobe ist keine repräsentative Gesamtpopulation; daraus wird
weder Precision noch Recall berechnet.

Die zehn betroffenen richtigen Fälle: V057/62, V059/323, V062/237,
V064/228, V067/547, V069/537, V074/129, V075/115, V077/106, V078/541.
Für die letzten sieben gibt die neue Regel dieselbe Nummer später auf dem
gleichen Track aus; das ist ein Ausgabevergleich, keine nachträgliche visuelle
Bestätigung der späteren Bilder. Bei den ersten drei fehlt die Freigabe auf
diesem Track vollständig. Die vier verbleibenden falschen gesichteten Nummern
zeigen ebenfalls: Wiederholte exakte OCR beweist keine echte Startnummer.

## Reproduktion und Prüfungen

Der Aufruf im [Benchmark-Dokument](LINDA_OFFLINE_BENCHMARK.md) wertet auf diesem
Branch beide Regeln aus. Zusätzlich entstehen CSVs mit entfernten/zusätzlichen
Track-/BIB-Paaren, Verzögerung der ersten Freigabe und den ursprünglichen
diagnostischen Prüfzuständen. Eingabe-, Code- und Regelhashes stehen im Manifest. Der [gespeicherte Lauf](../review/linda_results/20261025-exact-experimental/summary.json)
und sein [Manifest](../review/linda_results/20261025-exact-experimental/manifest.json)
enthalten die tatsächlich gemessenen Zählwerte und die Hashes des getesteten
Codezustands; die Commitreferenz ist dessen Basis vor dem Versuchscommit.

```bash
.venv/bin/python -B -m unittest racevision.test_bib_track \
  review.test_linda_replay racevision.test_live
```

61 Tests bestanden: ursprüngliche v3-Regressionen, bekannte Konflikte,
kurze BIBs, Bildduplikate, spätere Evidenz und die gemeinsame Verwendung der
Regel in echtem `BibFlow`/`LiveState` mit einem Testleser. Der Livedienst wird
dabei nicht gestartet oder umkonfiguriert.

Eine lokale Messung der gespeicherten Zustandsprüfpunkte ergab ungefähr
0,059 CPU-Sekunden für v3 und 0,041 für den Versuch. Das sind keine
OCR-/Video-/Gesamtsystemmessungen; insbesondere fehlt der mögliche zusätzliche
OCR-Aufwand infolge späterer Scheduler-Bestätigung.

## Konsequenz

#41 bleibt offen. Die bekannten Widersprüche lassen sich auf dieser Ebene
vorsichtiger behandeln; ein zuverlässiger Ersatz mit erhaltenen kurzen
korrekten Freigaben ist durch diesen Versuch nicht nachgewiesen.
Vor einer produktiven Auswahl sind die Regressionen und eine unabhängige
visuelle Referenz aus #40 zu berücksichtigen. Flächen-/Personenbelege aus
#42/#43 werden weiterhin benötigt. Es wird kein neues Modell vorweggenommen.
