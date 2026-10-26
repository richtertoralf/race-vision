# Linda: vorab festgelegter Gesamttest vorhandener Komponenten

Auftrag: Runner-ONNX, vorhandene Personenzuordnung, OCR und Track-Evidenz
zusammen prüfen; #41–#43, auf main nach #51/#52/#55. Keine Produktivänderung.

## Eingaben und Referenz

Plan: `review/linda_combined_results/20261026/plan.json`. Sieben diagnostische
12-s-Fenster: ein-/zweistellige BIBs, Überlappung/322, 212, 507, Kennzeichen,
Kleidungsaufdruck und gefaltete/verdeckt sichtbare Papier-BIB. Zusätzlich vier
neue, nach Zeit/Hash ausgewählte 12-s-Fenster mit 30-s-Abstand zu sämtlichen
bisher gesichteten Frames/Suchfenstern. Diese vier bleiben auch dann erhalten,
wenn sie keine Athleten zeigen. Bei fehlenden neuen Positiven wird vor OCR-/
Runner-Inferenz aus den übrigen zulässigen Fenstern in derselben Hashreihenfolge
nach zwei Fenstern mit sichtbarer BIB gesucht; diese positive Bedingung wird
getrennt von der unbedingten Stichprobe berichtet. Keine neue Parameterwahl.
Zeitabstand allein beweist keine physisch verschiedenen Personen; sichtbare
Wiederholungen/BIB-Gruppen werden ausgewiesen. Kein Training, keine externe
Testgenauigkeit. Visuelle Referenzen stammen vom Agenten, keine Doppelannotation.

Unveränderte native RGB-Frames werden bei 4 Hz nach Quell-PTS ausgewählt und
verlustfrei als lokale PNG-Bank mit Pixelhashes eingefroren. Alle Qualitäts-
varianten erhalten dieselben Bilder und dieselbe tatsächlich neu berechnete
Detektion/Deduplizierung/ByteTrack-Spur. Der Kerncode ist gegen den archivierten
installierten Linda-Quellstand bytegleich geprüft. Checkpointnamen/-hashes und
Paketversionen werden erfasst; historische ungerundete Zustände und Gewichts-
Hashes sind nicht vollständig archiviert, daher kein bitgenaues damaliges
Gesamtresultat behauptet. Clips beginnen mit leerem Tracking-/Evidenzzustand.

## Varianten vor Inferenz

1. `baseline_v3`: unveränderter FastDoctrSpotter, TorsoAttributor, Aggregation v3.
2. `runner_gate_v3`: gleiche OCR, zusätzlich mindestens 50 % Textregion von
   einem Runner-Vorschlag im gesicherten größeren Personencrop überdeckt.
3. `runner_crop_v3`: Runner-Regionen statt Torso für dieselbe OCR, v3.
4. `runner_crop_exact`: gleiche Extraktion, exakte Scorekonkurrenz ohne den
   zusätzlichen Zwei-Bilder-Vorsprung des ersten PR-50-Versuchs.
5. `runner_crop_exact_unique`: zusätzlich konkurrierende Torsohalter unsicher.
6. `runner_fallback_anchored_exact_unique`: wie 5; ohne Flächenvorschlag
   liefert alte OCR weiterhin vorläufige Evidenz. Plausibilität erfordert neben
   der exakten Bestätigung mindestens einen kausal bereits vorhandenen Runner-
   BIB-Lesehinweis derselben vollständigen Zahl mit eindeutigem Personenhalter.
   Ein Hinweis ist Modellinformation, keine geprüfte BIB-Wahrheit.

Runner RGB/0,25 wie im vorab erklärten Hauptvergleich #52, maximal drei
Flächen je Query. Flächencrops bekommen 10 % Rand, mindestens 2 px. Dieselbe
DB-MobileNet@384/PARSeq-OCR, kein neues OCR-Modell, kein Wort-Zusammenkleben,
keine Startlisten-/BIB-Wert-/Mindestziffern-Regel. Alle exakten Regeln behalten
0,5 OCR-Score, zwei Bilder und Faktor 2 der Konkurrenz. Ein- und zweistellige
Zahlen bleiben möglich. Keine nachträglichen Schwellenraster.

## Zeit, Kosten und Meldungen

Gemeinsame Tracking-Spur; CapturePolicy/MomentStore/Scheduler/BibFlow wie Linda.
Die Qualitätsuhr nimmt Frames zunächst ohne Hauptstufenverzögerung an. Ein
simulierter einzelner OCR-Worker nutzt tatsächlich gemessene Dienstzeiten,
inklusive Runner/OCR und Query-JPEG-Decoding; Resultate werden erst an deren
Fertigzeit angewandt. Gleiche Query-Ausgaben dürfen aus einem vollständigen
Cache wiederverwendet werden, ihre Dienstzeit wird dabei **nicht null**.
Cachetreffer, tatsächliche neue Inferenz und simulierte Kosten getrennt.
Maximal 15 s Nachlauf nach dem Fenster, danach noch wartende Jobs ausweisen.

Jede neu plausible Track-/Nummernmeldung wird wie LiveState erhalten, auch
spätere Fehlbestätigungen/Wechsel; nicht nur der letzte Track-Leader. Lesung,
Meldung, eindeutige Person und Durchlauf getrennt zählen. Visuelle Zuordnung
und Nummernprüfung erforderlich; Teilnehmer-/Zeitlisten sind keine Wahrheit.
Nicht beurteilbare Meldungen bleiben unbekannt. Gewinne, Verluste und späte
Meldungen für richtige Nummern ausdrücklich berichten.

Zusätzlich tatsächlicher getakteter Offline-Livestream für D02 und D05,
mit originaler nativer Quellrate und LatestFrame/LiveService/Worker. Baseline
und bevorzugte Kandidatenvariante in separaten Prozessen, CPU, sechs effektive
Torch-/OpenCV-Threads (Linda hatte `threads:0`, hier sind das auf diesem Host
sechs Torch-Threads). Monitoring/API deaktiviert, keine Netzquelle/Installation.
Wartealter, Dienstzeiten, ausgetauschte Frames, Queue, nach Fensterende
abgebrochene Arbeit, Prozess-CPU und RSS messen. Dieser Lauf hat echte
Thread-/Scheduler-Variation und darf nicht als deterministischer Replay gelten.

## Sicherung und Grenze

Alle alten Experimente bleiben erhalten. Rohoutputs, exakte ausgeführte OCR-
Query-Crops, visuelle Urteile, Code-/Gewichts-/Konfigurationshashes und
Wiederherstellungsnachweis sichern. Originalvideos und die größere lokale
verlustfreie Vollframe-Bank bleiben mit dokumentierten Hashes als bestehende
Quellvoraussetzung separat; keine unkontrollierte große Datenübertragung.
Ein vollständiger Restore des Originalvideobestands wird nicht behauptet.
Keine produktive Freigabe allein aus einer günstigen Entwicklungsstichprobe.

## Datiert ergänzte zweite Kombinationsrunde

Nach Sicht der ersten Meldungsanzahlen (Baseline26, Flächengate22, direkte
Flächen-OCR deutlich weniger) und visueller Referenzarbeit, aber ohne
Schwellen-/BIB-Wert-Anpassung, werden zwei fehlende Kombinationen ergänzt:
`runner_gate_exact_unique` (identische Gate-OCR-Ausgaben, exakte Konkurrenz
und Eindeutigkeit) und `runner_softgate_anchored_exact_unique` (unveränderte
OCR-Wörter vollständig behalten, nur geometrisch gestützte Wörter als
Objekthinweis markieren, Bestätigung über nummernspezifischen Anker und
exakte Konkurrenz). Diese sind **nachträgliche Entwicklungsvarianten**, keine
vorab unberührt gebliebenen unabhängigen Tests. Score/Überdeckung/Threads
bleiben unverändert. Alte Ergebnisse und die erste Sechserrunde bleiben
separat erhalten. Keine Produktionsänderung.

Native getaktete Prüfung ergänzt vor ihrem Beginn: zusätzlich D08, damit
kurze einstellige Passagen nicht nur unter der gemeinsamen4-Hz-Spur beurteilt
werden. Alle drei Kandidaten Baseline, hartes Gate/exakt/eindeutig und weiches
Gate/Anker/exakt/eindeutig laufen auf D02/D05/D08. Die Entscheidung stützt sich
nicht auf eine einzelne günstig gewählte Variante.
