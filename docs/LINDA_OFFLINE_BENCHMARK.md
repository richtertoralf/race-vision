# Linda: Offline-Replay und Referenzgrenzen

Primärer Ort der Grundlage zu [#40](https://github.com/richtertoralf/race-vision/issues/40).
Implementiert: `review/linda_replay.py`, ohne Inferenz oder neue Abhängigkeiten.
Die Originalauswertung und die produktive Konfiguration werden nicht verändert.

## Reproduktion

Beispiel mit **lokalen Entwicklungspfaden**; alle Eingaben sind konfigurierbar:

```bash
.venv/bin/python -B review/linda_replay.py \
  --archive /home/tori/linda-auswertung.tar.gz \
  --run-id 20261025T083027-38df8f \
  --cases /home/tori/linda-auswertung/vertiefung/videofaelle.json \
  --labels /home/tori/linda-auswertung/vertiefung/visuelle-pruefung.json \
  --out debug/linda-baseline-001
.venv/bin/python -B -m unittest review.test_linda_replay
```

Das Zielverzeichnis muss neu sein. Archive werden nur gelesen, nicht entpackt.
Ein Manifest erfasst die Prüfsummen der gelesenen Event-/Trackdateien,
optional übergebener Urteile/Fälle/Splits, Codecommit und Hashes der
Replay-/Aggregationsdateien, Python, Plattform und Regelversion. Die Events
nennen `doctr_v7`, enthalten aber keinen verifizierten Gewichts-Hash; die
fehlende Gewichtsprovenienz wird ausdrücklich ausgegeben. Das Werkzeug
behauptet keine Reproduzierbarkeit einer neuen OCR-Inferenz.

Ausgaben: `summary.json`, `manifest.json`, `episodes.json` und CSVs je Regel
für Zustandsprüfpunkte, gemeldete plausible BIBs, historische Entscheidungen
und gegebenenfalls diagnostische Einzelfälle. Laufzeitwerte variieren;
Zählwerte/Entscheidungen sind bei identischen Eingaben deterministisch.

## Kausalität und Meldungssemantik

`sequence` entscheidet über die Ankunftsreihenfolge; spätere Lesungen werden
auch bei gleicher oder rückdatierter `known_at` nicht vorweggenommen.
Zusätzlich filtert die Aggregation nach Wissenszeit. Versuchszähler stammen
aus der eingefrorenen `attempt_history`, gefiltert nach Wissenszeit; finale
Leader und Timelines sind keine Eingabe der neuen Regel.

Meldungen entstehen an `bib_candidates_changed`, also nach dem vollständigen
angewandten OCR-Auftrag. Wie `LiveState` merkt sich der Replay die zuletzt
plausibel gemeldete Nummer auch über eine zwischenzeitlich offene Phase.
Eine einzelne Hypothese wird dadurch nicht zur zusätzlichen Live-Meldung.
Die gespeicherten OCR-Lesungen bleiben unverändert; ein anderer Scheduler
oder neue Bildauswahl werden mit diesem Replay **nicht** simuliert.

## Baseline vom 25.10.2026

| Größe | Ergebnis |
|---|---:|
| Archivierte Events | 10.129 |
| Zugeordnete OCR-Zahlenlesungen | 1.083 |
| Unterschiedliche gelesene Zeichenfolgen | 247 |
| Personen-Tracks | 2.657 |
| Gespeicherte plausible BIB-Meldungen | 186 |
| An deren Wissenszeit reproduzierte v3-Entscheidungen | 186 / 186 |
| Erneut erzeugte Meldungen, gleiche Track-/BIB-Reihenfolge | 186 |
| Unterschiedliche plausible Zeichenfolgen | 149 |
| Jemals plausible / zuletzt plausible Tracks | 157 / 150 |

**Zeitgrenze des Exports:** T1770/BIB 239 wird aus den gerundeten Daten
bei 2233,534 statt 2234,248 Mediensekunden plausibel (0,714 s früher).
Die gespeicherte Entscheidung ist zuvor `unresolved`. An der früheren Stelle
liegt die rekonstruierte Scoresumme 0,9994 + 1,0 genau auf dem doppelten
Konkurrenzscore 2 × 0,9997. Das ist mit Rundung der gespeicherten Scores
vereinbar; die ursprünglichen ungerundeten Werte fehlen, die Ursache ist
damit nicht abschließend nachweisbar. Diese Abweichung steht im Ergebnis,
statt einen zeitlich bitgenauen Replay zu behaupten. An allen 186 tatsächlich
gespeicherten Meldungszeitpunkten stimmen Status und Leader überein.

Ein erster lokaler Lauf brauchte rund 0,06 CPU-Sekunden für die
Zustandsprüfpunkte. Das schließt Laden, finale Zusammenfassung und OCR aus;
es ist kein Leistungsnachweis der vollständigen Pipeline.

## Entwicklungsfälle und unabhängige Referenzen

Die vorhandenen 80 gezielt ausgesuchten Fälle bleiben **diagnostische
Entwicklungsfälle** mit ihrer ursprünglichen Reviewer-Herkunft. Ein Urteil
über eine OCR-Lesung wird weder auf andere Leader noch auf den gesamten
Track übertragen. Eine bestätigte Personenzugehörigkeit wird daraus nicht
abgeleitet. Die Ausgabe enthält ausdrücklich keine Precision/Recall-Werte
und keine Zahl bestätigter Wettkampfdurchläufe.

Zusätzlich erzeugt der Replay einen rein zeitbasierten Plan: 20 Sekunden
ab Medienzeit 120, danach alle 240 Sekunden. Linda liefert 28 Fenster;
Auswahl und Lage hängen weder von OCR noch von Teilnehmerliste/Zielzeiten ab.
**Diese Fenster sind noch nicht gesichtet oder als Test freigegeben.**
Sie tragen `pending` und `unassigned`. Eine spätere Sichtung muss alle
sichtbaren Personen, lesbare BIBs, Nicht-BIB-Quellen, Zuordnung und echte
Durchläufe getrennt beurteilen.

Ein optionaler `--episodes`-Plan wird auf unbekannte Testidentitäten,+fehlende Sichtung, gemeinsame physische Personen/BIB-Gruppen und benachbarte
Dev-/Testfenster (30 Sekunden Abstand) geprüft. Neue Track-IDs beweisen keine
anderen Personen. Vor einer Testfreigabe müssen **auch** die bisherigen
Entwicklungsfälle mit ihren Personen und benachbarten Sequenzen im selben
Splitmanifest enthalten sein. Der Generator erledigt diese Sichtung nicht.
Fehler werden dokumentiert und ergeben Exit-Code 2; Qualitätskennzahlen
bleiben auch bei einem formal gültigen Manifest gesperrt, bis eine tatsächlich
ausgewertete unabhängige Durchlauf-/Objekt-/Zuordnungsreferenz existiert.

#40 bleibt deshalb offen: Der kausale Replay ist implementiert; die zusätzliche
unabhängige visuelle Referenz und die darauf beruhende Qualitätsmessung stehen
aus. [#41](https://github.com/richtertoralf/race-vision/issues/41) kann die
bekannten Regelprobleme bereits als Entwicklungsregression untersuchen.
