# Linda: Protokoll für den isolierten BIB-Modellvergleich

Vor Modellinferenz festgelegt für #42; die Betreiberfreigabe umfasst
RunnerBibTagger-ONNX, Faraphel Nano und den unveränderten RT-DETR-Localizer.
Keine Produktivänderung und kein Training. Ausgangspunkt: PR #51.

## Referenz und Erweiterung

- Ursprüngliche 21 Flächenreferenzen bleiben unverändert; alle Modelle
  bekommen dieselben Bilder und Ausschnitte. Bei alten Positivbildern sind
  nur Ziel-BIBs vollständig annotiert: fremde Vorschläge dort nicht pauschal
  als Falschflächen ausgeben. Alte Negativbilder sind vollständig gesichtet.
- Zusätzlicher modellblinder Videopool: Medienzeit 60, danach alle 120 s
  bis <6600 s; Frames im Abstand ≤30 s zu einem der bisherigen 80 Belege
  entfallen. Alle verbleibenden 39 Frames werden vor neuer Inferenz gesichtet.
- Aus diesem Pool werden sichtbare BIB-Personen, Kennzeichen und
  Kleidungsaufdrucke/Muster als zusätzliche Referenz gewählt, ohne neue
  Modell- oder OCR-Ausgabe. Pro Frame höchstens zwei BIB-Personen, von links
  nach rechts; wiederholte offensichtlich gleiche Personen werden gruppiert.
  Negativobjekte und unsichere Regionen getrennt annotieren.
- Kleine, gefaltete und verdeckte sichtbare BIBs ausdrücklich kennzeichnen.
  Wenn der Pool keine Kategorie ausreichend liefert, eine ergänzende
  videobasierte Auswahl vor der Inferenz dokumentieren; keine Auswahl nach
  neuen Modellfehlern. Vollständigkeit und Reviewer-Herkunft speichern.
- Die Auswahl ist unabhängig von den neuen Detektoren, aber kein Nachweis
  personell unabhängiger oder repräsentativer Generalisierung. Derselbe
  Kamerastandort, dasselbe Ereignis und mögliche Wiederholungsdurchläufe
  bleiben Grenzen. Originale Aufnahmen und Sichtungen werden nicht verändert.

## Vergleich und Kosten

Identische Pixel je Person-/OCR-Crop für alle Modelle. Alte reale Cropboxen
unverändert; neue menschlich festgelegte Personenboxen mit derselben
OCR-Proportion x 5–95 %, y 15–85 % und Review-Rand 25 px. Vorverarbeitung
des jeweiligen Modells dokumentieren (RT-DETR unverändert, YOLO-Letterbox).

Native Arbeitspunkte vorab: RT-DETR 0,10; RunnerBibTagger und Faraphel/YOLO
0,25. Zusätzlich deskriptive Kurven bei 0,01/0,05/0,10/0,25/0,50/0,75/0,90;
keine Gleichsetzung der Scores oder nachträgliche Freigabeschwelle aus der
kleinen Erweiterung. Rohvorschläge bis 0,01, begrenzte Zahl pro Bild;
NMS/Max-Detections und tatsächliche Modellrevisionen protokollieren.

IoU ≥0,5 und ≥0,3, verpasste BIB-Flächen, negative Vorschläge pro Bild und
konkrete Objektklassen. Bei vollständigen neuen Annotationen alle sichtbaren
BIBs einschließlich Nachbarpersonen annotieren; richtige fremde BIB ist kein
Nicht-BIB-Fehler, aber auch kein Eigentumsnachweis. Für abgeschnittene Crops
Vollreferenz, sichtbaren Schnitt und Sichtflächenverlust getrennt ausweisen.

Je Modell eigener Prozess, gleiche CPU-Threadzahl 2, drei Aufwärmaufrufe,
drei Messwiederholungen je Bild/Crop. Laden, Inferenz plus eigenes Pre-/
Postprocessing, Wandzeit und Prozess-CPU-Zeit getrennt; CPU-Auslastung mit
100 % = ein logischer Kern. Baseline-/geladener/Spitzen-RSS und Backend-
Versionen speichern. Kein gleichzeitiger Modelllauf. Wiederholungen messen
Kosten, erzeugen keine neuen unabhängigen Qualitätsbeispiele.

## Modell-/Lizenzgrenze

Runner: gepinnte MIT-Projektquelle einschließlich angebotenem ONNX-Artefakt,
gegebenenfalls abgeleitete YOLO-Rechte zusätzlich berücksichtigen. Faraphel:
explizite Apache-2.0-Modellkarte, YOLO11-Basis gesondert; Ultralytics-Inferenz
unter AGPL-3.0 im privaten Offline-Eigenbetrieb. Keine fremde Komplett-App,
keine Trainingsdatenübernahme, keine Netzwerkanwendung des Experiments und
keine Weitergabe der neuen Gewichte. Quellen-/Lizenztexte und Artefakthashes
vor Nutzung erfassen. Datenherkunftslücken als solche dokumentieren, weder
ein pauschales Copyleft-Verbot noch eine ungeprüfte Produktionsfreigabe.

Abhängigkeiten ausschließlich in einer separaten Analyseumgebung; bestehende
Torch/OpenCV-Bibliotheken bevorzugen. OpenCV-DNN für ONNX zuerst prüfen;
bei Export-Inkompatibilität CPU-ONNX Runtime gezielt statt Fremd-App.
