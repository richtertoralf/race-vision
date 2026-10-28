# Monitor und Linda: Entwicklungsabschluss 28.10.2026

**Ergebnis:** Die einheitliche GUI ist übernommen und für die manuelle Abnahme
bereit. Erfassungsregeln reduzieren die OCR-Last deutlich, können aber richtige
Bestätigungen verlieren. **Empfehlung B: quellenbezogen und nach Sichtprüfung
verwenden, keinen pauschal verlustfreien Standard behaupten.**

## GitHub und technischer Stand

- [PR #58](https://github.com/richtertoralf/race-vision/pull/58), Zielstellung:
  Merge `2af973f19b867fa01970c645c6479ee8157b76b3`.
- [PR #62](https://github.com/richtertoralf/race-vision/pull/62), vollständige GUI:
  Merge `d37d9a12405b515b182a595c45eb2d31d011c9a5`; Implementierungscommits
  `3a13a954c55e78f2d286d0cd49037e3142e641fd` und
  `9c67059749c8da692a3a385af33072c397a19654`.
- Abschlussauswertung und Nachweise: `d76a568294d63bf46d6eff333d706e2f123a3bc0`
  auf `main`. Technische Teilissues #59–#61 abgeschlossen; #48 bleibt für die
  manuelle Betreiberabnahme offen. Keine weiteren Funktions-PRs angelegt.
- Nur `/monitor`; `/capture` und alte Assets entfernt, auch als Redirect.
  Bestehende interne APIs, Live-/Dateiquellen, Polygon-/Richtungseinstellungen,
  Start/Pause/Fortsetzung, automatische Personen-/BIB-Overlays, Filter,
  Diagnose/Export und optionaler Offlinevergleich bleiben erhalten.
- Klick auf eine BIB zeigt ursprüngliche OCR-Lesungen und ihr Original-/Analysebild,
  getrennt vom beim Öffnen bekannten Status und späteren Bestätigungen.
  Test-/Produktivtrennung und neue Evidenzabschnitte beim Fortsetzen bleiben aktiv.

Vollsuite: **371 Tests, 370 bestanden**, ausschließlich der bekannte positive
Rechte-Fixture-Test fehlgeschlagen. Sein temporäres Verzeichnis war nicht für
das vorhandene Dienstkonto schreibbar. Nur Testfixture korrigiert; danach **13/13
betroffene Tests bestanden**. Anschließend **22/22** Monitor-/Sitzungstests,
**2/2** abschließende Browserprüfungen und **22/22** Post-Merge-Prüfungen bestanden.
Browsernachweise umfassen sechs Filterkombinationen und 16 Layoutkombinationen
(vier Zustände, Datei/RTSP, 1920×1080/1366×768). Keine neue Video-Testkampagne.

Die zuvor inaktive Entwicklungsinstanz auf Port 8781 wurde mit dem gemergten
Stand gestartet und ohne neue Erfassung geprüft: Original-Linda-Vorschau,
Filter, feste Desktopaufteilung. **33 gespeicherte Konfigurations-/Ergebnisdateien
bytegleich**, Produktivprozess unverändert. Originalvideos weder verändert noch
veröffentlicht. Ältere Experiment-PRs #36/#50/#57 bleiben offen und erhalten.

## Vorhandener Streckenkamera-Vergleich

Quelle `course-live/2026-10-25_09-30-05-865308.mp4`, **0–3060 s**, 1280×720,
4 Analysebilder/s, CPU mit sechs Threads. Vorhandene Läufe vom 27.10.2026:
A `4125c97d875d4256bccd8498c0a77ec9`, B `dcfe0d40f9c64629bb76498b632c76a5`.
A ohne Bereiche; B mit gespeichertem Streckenpolygon und Richtungspfeil,
**20° Toleranz**, ohne Tempo-/Stillstandsfilter. Die vollständigen Konfigurationen
stehen unverändert in den gesicherten `result.json`-Dateien.

Quell-SHA-256 erneut geprüft; Quelle, Zeitraum, Modell-/OCR-/Aggregationsparameter
gleich. **Alle 12.240 protokollierten Zeitpunkte, Track-IDs, Boxen und
Regelbewertungen stimmen überein.** Keine erneute Inferenz. Einige Datei-Hashes
von GUI-/Live-Modulen unterscheiden sich wegen damaliger paralleler Entwicklung;
Kern-Inferenzmodule sind identisch, die Offline-Methode `_run` ist gegenüber dem
archivierten A-Stand AST-identisch. Kein vollständiger B-Dateisnapshot gefunden;
OCR-Gewichtshashes stehen nicht in den damaligen Laufmetadaten. Diese Grenzen
werden nicht durch einen vermeintlich exakten Commit-Nachweis verdeckt.

| Kennzahl | A: Referenz | B: konfiguriert |
|---|---:|---:|
| Analysebilder / Personen-Tracks | 12.240 / 849 | 12.240 / 849 |
| Ausgeführte OCR-Aufträge | 8.972 | 884 (**−90,15 %**) |
| Wegen Regeln vermiedene Basisgelegenheiten | 0 | 7.871 |
| Prozess-CPU-Zeit | 17.912,82 s | 15.282,28 s (**−14,69 %**) |
| Bearbeitungszeit | 3.143,75 s | 2.718,24 s (**−13,54 %**) |
| OCR-Stufenzeit | 436,25 s | 50,37 s |
| CPU-Auslastung (100 % = ein Kern) | 569,79 % | 562,21 % |
| Prozess-RAM, Stichprobenmaximum | 849,17 MiB | 852,49 MiB |
| Queue-Maximum / am Ende offen | 7 / 0 | 4 / 0 |
| Bildsicherung → OCR, p95 | 0,187 s | 0,399 s |
| Plausible Meldungen / Track-Nummer-Paare | 88 / 87 | 73 / 73 |

Die 8.088 weniger ausgeführten OCR-Aufträge sind nicht derselbe Zähler wie die
7.871 vermiedenen Basisgelegenheiten: auch Nachfassaufträge und deren Ausgänge
ändern sich. Trackzahlen sind keine Athletenzahlen, plausible Meldungen keine
Richtigkeitsbelege. 19 nur in A gemeldete Track-Nummer-Paare und fünf nur in B
sind Prüfhinweise. Kein Recall-/Precision-Nachweis. Verzögerungen betreffen
unterschiedliche Auftragspopulationen; weniger OCR senkt nicht jeden p95-Wert.

CPU-Einordnung: AMD Ryzen 5 8500GE, sechs Kerne / zwölf Threads. Die
Personendetektion beansprucht weiterhin rund 2.472–2.504 s und dominiert.
B benötigt offline weniger als die Videolaufzeit, ist aber kein Nachweis für
kleine Zwei-Kern-VMs oder dauerhaft eingehaltene Live-Latenzen. Einzelnes
sequenzielles Paar, keine kontrollierte Wiederholungs-/Laststudie.

## Konkrete Belege und Grenzen

Vier gezielte Originalstills klären vorhandene Meldungen; keine neue Detektion
oder große Ground Truth. Sichtung durch Codex, keine unabhängig menschlich
freigegebene Gesamtbewertung:

- **508, T451, 1189,751 s:** im Original gut lesbar. A bestätigt korrekt,
  B hat am Trackende keine Lesung. Fußpunkt y≈0,9959 liegt unter der
  Polygonunterkante y≈0,986; die Richtung passt. Ein realer Verlust durch Auswahl.
- **551, T488, 1275,029 s:** im Original gut lesbar. A plausibel, B nur eine
  unbestätigte Lesung. Innerhalb des Polygons, aber Richtungsabweichung bei
  20° Toleranz; zweite Bestätigungsgelegenheit entfällt.
- **13, T403, 1077,281 s:** weit entfernter Offizieller außerhalb des Bereichs;
  B führt keinen OCR-Versuch aus. Im Still keine lesbare BIB 13. Die genaue
  Quelle der A-Lesung bleibt offen; kein gesicherter Falschpositiv-Zähler daraus.
- **BIB 7:** anderes Streckensegment `2026-10-25_08-30-05-896432.mp4`, Lauf
  `20261028T095819-e18bec`, **T19**. Auf dem Kinder-BIB im Original eindeutig
  sichtbar; protokollierte Lesungen bei **242,987 und 243,259 s**, plausible
  Bestätigung bekannt ab **244,031 s**. OCR-Fläche liegt auf der Nummer.
  Dies ist ein konkreter positiver Einzelbeleg, kein A/B-Qualitätsnachweis.

Die Regeln sind ein sinnvolles Werkzeug zur Laststeuerung. **Die untersuchte
strenge Polygon-/20°-Konfiguration nicht unverändert als allgemeine Vorgabe
verwenden:** zwei richtige Bestätigungen gehen nachweislich verloren. Die später
manuell gespeicherte Konfiguration ist nicht dieselbe wie dieses alte B-Paar;
ihre Verlustfreiheit wurde hier nicht neu gemessen. Bei der Abnahme besonders
Bildränder und abweichende Laufwege prüfen. OCR-/Personenzuordnungsfragen bleiben
in #41–#43; keine automatischen produktiven Konfigurationsänderungen.

## Manuelle Linda-Abnahme im Monitor

1. Entwicklungsinstanz unter `/monitor` öffnen, links **Videodatei** wählen,
   `course-live/2026-10-25_08-30-05-896432.mp4` auswählen. Für BIB 7 zunächst
   unter **Bildschritte und genaue Position** etwa **230 s** einstellen und
   **Standbild laden**. Original bleibt unverändert.
2. **Quelle öffnen**, gespeicherten Bereich und Pfeil im Bild kontrollieren,
   **Test – keine Weitergabe** belassen, **Erfassung starten**. Bild, Boxen,
   Track-IDs, BIB-Liste, Analysegeschwindigkeit und Bildrückstand bleiben auf
   1920×1080 gleichzeitig ohne Hauptseiten-Scrollen sichtbar.
3. Standardliste: **Erkannt + Nur relevante Personen**. Zum Suchen übersehener
   Tracks **Alle** wählen und Checkbox ausschalten; die Liste scrollt intern.
4. BIB anklicken: zwischen ursprünglichen OCR-Lesungen wechseln, Originalbild,
   OCR-Fläche, vorhandene zeitgleiche Personenbox und Bestätigungszeit vergleichen.
   **Zurück zur Erfassung** schließt die Prüfung; kein Seek oder Neustart der
   laufenden Erkennung. Für neueren Status aktualisierte Karte erneut öffnen.
5. Bereich ändern: **Erfassung pausieren**, im weiterlaufenden Bild bearbeiten,
   **Erfassung fortsetzen**. Alte Evidenz bleibt im alten Abschnitt. Diagnose,
   vollständige verfügbare Historie und Export liegen unter **Diagnose & Historie**;
   vorhandene A/B-Ergebnisse unter **Offline-Vergleich**. Kein neuer A-Lauf nötig.

Fehlende historische Relevanz wird nicht geschätzt; Checkbox ausschalten, um
solche Karten zu sehen. Personenboxen nur bei vorhandenem zeitgleichem
Analysebild; ansonsten OCR-Fläche im Original. Datei-Seek ist nicht garantiert
bildgenau. RTSP ohne erhaltenes Bild/Aufzeichnung ist nicht rückspulbar.

Drei Nachweisarchive wurden vollständig aus GitHub LFS in einen getrennten
Speicher zurückgeladen und gegen alle Dateihashes geprüft (543, 44 und 31
Dateien je Archiv). Dies umfasst keine Sicherung der privaten Originalvideos.

[Nachweise, Rohdaten und Reproduktion](../review/consolidation_linda/20261028/README.md).
