> Gesicherter Versuchsbericht aus experiment/linda-bib-surfaces. In `main` werden Bericht und Belege erhalten; experimenteller Code wird dadurch nicht aktiviert. Reproduktion: [Sicherungsbericht](EXPERIMENT_AUDIT_20261025.md).

# Linda: erste Flächenprüfung mit vorhandenen Komponenten

Entwicklungsstand zu [#42](https://github.com/richtertoralf/race-vision/issues/42).
Ausgangspunkt ist die Grenze der Zahlenaggregation in #41: Eine wiederholte
Zahl beweist weder eine BIB-Fläche noch ihre Person. **Kein produktives Gate,
kein neues Modell und keine Konfigurationsänderung.**

## Vor Inferenz festgelegte Referenz

[Auswahlplan in #42](https://github.com/richtertoralf/race-vision/issues/42#issuecomment-6402492736):
alle neun bisherigen Nicht-BIB-Belege V012/015/026/035/037/038/041/047/049;
dazu die sechs korrekt gelesenen, nur vorläufigen V033/048/050/051/052/054 und
die ersten sechs korrekten systematischen plausiblen Fälle V057–V062.

Die zwölf sichtbaren nummerntragenden Flächen wurden vor Anzeige neuer
Modellvorhersagen manuell umrandet. Die neun negativen Personenausschnitte
wurden visuell auf sichtbare BIBs geprüft. Die
[Annotation](../review/linda_surface_annotations/20261025-initial.json)
wurde vor der Inferenz separat committed. Sie stammt von einer
Agenten-Sichtung, ist nicht unabhängig durch den Betreiber bestätigt.

Bei Positiven ist nur die jeweilige sichtbare Ziel-BIB annotiert, nicht jede
mögliche Fläche einer Nachbarperson. Deshalb werden andere Modellboxen in
positiven Bildern **nicht** automatisch als Falschflächen gezählt.
Bei den neun geprüften Negativbildern ist dagegen keine BIB sichtbar.
Die ungefähren Boxgrenzen umfassen sichtbares Papier einschließlich Falten;
Verdeckung wird nicht durch erfundene unsichtbare Boxteile ergänzt.

Das ist eine gezielte Entwicklungsdiagnostik, keine repräsentative Population
oder unabhängige Testreferenz. Einstellige Nummern, direkt bedruckte textile
BIBs, Rücken- und Bein-BIBs sind nicht ausreichend abgedeckt. Es gibt keine
Freigabe oder Verbesserungsaussage für diese Gruppen.

## Verglichene Verfahren

1. Bereits vorhandener `RtDetrBibLocalizer` mit unverändertem Checkpoint
   `feasibility_v1`, Originalprozessor 640 × 640 ohne Padding. Kein neues
   Training. Lizenz-/Datenherkunft bleiben wie in
   [THIRD_PARTY.md](../THIRD_PARTY.md) dokumentiert; dieser Lauf ist ein
   begrenztes Offline-Experiment, keine kommerzielle Modellfreigabe.
2. Einfache Konturvorschläge mit bereits verfügbarem OpenCV: Canny 50/150,
   konvexe Vierecke, Polygonapproximation 3 % Umfang, mindestens 16 px²,
   Höhe mindestens 4 px, Seitenverhältnis 0,5–6 und Rechteckfüllung mindestens
   0,65. Ein Viereck ist nur ein geometrischer Vorschlag, kein BIB-Beweis.
   Diese Merkmale werden nicht als Pflicht für Papier-BIBs übernommen.

Beide laufen auf zwei Eingaben desselben archivierten Moments: größerer
Personenausschnitt mit 25 px Review-Rand sowie ursprünglicher OCR-Ausschnitt.
Es sind Rekonstruktionen aus gespeicherten JPEG-Bildbelegen, keine
pixelidentischen gesicherten Live-Crops. OCR wird nicht neu ausgeführt.

Der Localizer speichert Vorschläge ab 0,01; bewertet wird am bereits
historisch verwendeten Arbeitspunkt 0,10. Die vorhandenen IoU-Schwellen
0,5 und 0,3 dienen zum Vergleich mit der gesichteten Fläche. Zusätzlich wird
beschreibend geprüft, ob eine Vorschlagsbox mindestens die Hälfte der alten
OCR-Ziffernregion enthält. Diese Überdeckung ist kein Eigentums- oder
Richtigkeitsbeweis und wird nicht zu einer produktiven Regel.

## Gemessenes Ergebnis

| Verfahren / Ausschnitt | Ziel-BIB getroffen IoU ≥ 0,5 | IoU ≥ 0,3 | Negativbilder mit Vorschlag | Vorschläge auf Negativbildern |
|---|---:|---:|---:|---:|
| Localizer / Person | 11 / 12 | 11 / 12 | 3 / 9 | 5 |
| Localizer / bisheriger OCR-Crop | 6 / 12 | 11 / 12 | 1 / 9 | 1 |
| Konturen / Person | 0 / 12 | 0 / 12 | 0 / 9 | 0 |
| Konturen / bisheriger OCR-Crop | 0 / 12 | 0 / 12 | 0 / 9 | 0 |

Der größere Eingang verbessert hier die vollständige Flächenlokalisierung,
erzeugt aber zusätzliche falsche Objektvorschläge. Die Konturmethode
unterdrückt alle Negativvorschläge um den Preis sämtlicher Positivfälle.
Sie ist in dieser Form ungeeignet. Das widerlegt nicht andere klassische
Verfahren und begründet kein Nachoptimieren auf diesen 21 gesehenen Bildern.

Als **hypothetische zusätzliche Voraussetzung zur alten OCR-Region**:
Der Localizer im Personenausschnitt unterstützt elf der zwölf positiven und
keine der neun negativen Ziffernregionen. Im OCR-Crop unterstützt er ebenfalls
elf positive, aber zusätzlich eine negative Region. Das liefert konkrete
Bildbelege für eine mögliche Trennung, jedoch keine gemessene Verbesserung
der gesamten BIB-Meldungspipeline oder Personenzuordnung. Kein Gate eingebaut.

## Visuell überprüfte Beispiele und Grenzen

- **V033 / BIB 13:** Im Personencrop ist die richtige Papierfläche sichtbar,
  der höchste lokale Score bleibt bei ungefähr 0,072 unter dem Arbeitspunkt.
  Im OCR-Crop erscheint ein Vorschlag mit ungefähr 0,160 über den Ziffern;
  seine Box ist kleiner als die gesamte BIB-Fläche. Ein pauschaler
  Flächenschwellwert könnte gerade diese richtige Lesung verlieren.
- **V050 / BIB 312:** Eine Vordergrundperson verdeckt einen Teil der Zielperson.
  Der größere Crop liefert einen Flächenbeleg, der enge OCR-Crop stützt die
  alte Ziffernregion nicht. Cropwahl und Personenzuordnung sind getrennt zu
  beurteilen; kein Beweis für verbesserte OCR.
- **V049 / Kennzeichen hinter roter Jacke:** Im OCR-Crop bezeichnet der
  Localizer die Kennzeichen-/Frontregion als `bib`, Score ungefähr 0,164.
  Die Box wurde im Bild geprüft. Ein BIB-Modell allein beseitigt diesen
  Hintergrundfehler nicht. Das bleibt auch Aufgabe von #43.
- **V035 / Hose und Boden:** Im großen Crop entsteht eine falsche Box über
  unterem Bein/Boden, ohne sichtbare BIB.
- **V047 und V049:** Zusätzlich sehr flache Vorschläge, teils deutlich unter
  einem Pixel Höhe. Positiver Modellscore bedeutet keine geometrisch robuste
  Fläche. Ausgaben bleiben ungekürzt dokumentiert; kein nachträglich passend
  eingestellter Größenfilter.

Die letzten drei Negativbilder enthalten fünf Falschvorschläge im größeren
Crop, aber keine überdeckende Box an ihrer früheren negativen Ziffernregion.
**Null dortige Überdeckungen bedeutet nicht null Falschflächen.** Im engeren
Crop sitzt der falsche V049-Vorschlag unmittelbar an der Kennzeichenlesung.
Unbekannte Personenzugehörigkeit bleibt als Unsicherheit gespeichert.

### Übergabe an die räumliche Zuordnung (#43)

In V041 (T241, 175,094 s) und V049 (T3696, 5450,083 s) liegt sogar die
**gesamte** OCR-Zahlenregion innerhalb der jeweiligen Personenbox, nicht nur
ihr Mittelpunkt. Die normierten Mittelpunkte sind ungefähr (0,545; 0,209)
und (0,773; 0,650). Beide wurden archiviert als `query_person` zugeordnet,
obwohl die visuelle Quelle ein Kennzeichen hinter der Person ist.
Die [nachrechenbare Geometrie](../review/linda_surface_results/20261025-initial/ownership-geometry.json)
zeigt: Der bloße Wechsel von Mittelpunktprüfung zu vollständigem
Rechteckeinschluss beseitigt diese beiden Fehler nicht. Eine neue
Track-ID oder höhere OCR-Konfidenz fügt keinen Körperbeleg hinzu.
Es wurde keine neue Zuordnungsregel auf diese beiden Fälle zugeschnitten.

## Kosten und nächste Entscheidung

CPU mit zwei Torch-Threads, ein nicht gewerteter Aufwärmaufruf:
Median etwa **0,343 s Wandzeit und 0,685 CPU-Sekunden pro Localizer-Crop**,
höchstens etwa 0,356 s Wandzeit. Das Laden brauchte ungefähr 0,351 s.
Die Konturmethode brauchte 0,0008–0,0021 s Wandzeit im Median, erfüllt aber
die Objektaufgabe hier nicht. Zwei Localizer-Crops pro Anfrage würden grob
0,69 s zusätzliche serielle Wandzeit benötigen; das ist eine Abschätzung,
kein gemessener Livebetrieb. OCR, Tracking, Scheduler und Video fehlen.
Die beiden Crops ergänzen sich in einzelnen Fällen; eine Kombination wurde
nicht anhand dieser Stichprobe zum neuen Standard erklärt.

Der vorhandene Localizer ist ein diagnostischer Objektbeleg, aber weder
ausreichend sicher noch als ständiger CPU-Vorfilter freigegeben. #42 bleibt
offen. Nächster sinnvoller Vergleich: kleiner spezialisierter vorhandener
BIB-Detektor aus #39, dieselben vorab gesichteten Eingaben und ergänzte
unabhängige Referenz. Neue Gewichte benötigen laut Auftrag vorher eine
begründete Entscheidung zu Lizenzpfad und CPU-Budget. Neue Modelle,
Pose-/Segmentierungsstufen oder schwerere Pakete wurden nicht installiert.
#43 kann die belegten Kennzeichen-/Überlappungsfälle räumlich untersuchen;
bloße Detektion reicht dafür nicht aus.

### Konkrete Vorlage für den nächsten Modellversuch

Empfohlen wird als begrenzter nächster Vergleich
[`RunnerBibTagger/models/bib_detector.onnx`](https://github.com/chbornman/RunnerBibTagger/blob/aa8a40af9ba5dfa05dfc09187c7502a9f69df7be/models/bib_detector.onnx),
Revision `aa8a40af9ba5dfa05dfc09187c7502a9f69df7be`, Git-Blob-ID
`a6ac856f006448fcd36e2c4beb7b9e4282a99cd9`, 37.928.199 Bytes laut
Quellbaum. Diese Git-Objekt-ID ist **kein** SHA-256 der noch nicht geladenen
Gewichte. Das Projekt enthält bereits BIB-spezifische ONNX-Ausgabe,
Letterboxing und NMS; es wird keine neue Personendetektion oder OCR benötigt.

- Zunächst isoliert offline, keine Produktivabhängigkeit: vorhandenes
  OpenCV-DNN als erster Laufzeitversuch. Dessen Kompatibilität mit diesem
  Export ist noch nicht gemessen. Falls es den Export nicht unterstützt,
  wäre CPU-ONNX Runtime eine gesondert ausgewiesene zusätzliche Abhängigkeit;
  im aktuellen venv ist sie nicht installiert.
- Derselbe eingefrorene 21er-Diagnosesatz, ergänzte unabhängig ausgewählte
  und gesichtete Fälle vor einer Qualitätsentscheidung. Originale bleiben
  unverändert. Eigene Scores nicht mit RT-DETR-Scores gleichsetzen.
- CPU-Zielhypothese: unter 0,10 s Wandzeit pro Crop bei einem Thread;
  Ladezeit, RSS und negative Flächen getrennt protokollieren. Das ist eine
  Vergleichsgrenze, **kein** behaupteter Vorteil dieses ungemessenen Modells.
- [Projektcode MIT](https://github.com/chbornman/RunnerBibTagger/blob/aa8a40af9ba5dfa05dfc09187c7502a9f69df7be/LICENSE).
  Gewichts-/YOLO-Basiskette und die in #39 dokumentierten Roboflow-Datenangaben
  sind separat zuzuordnen. GPL/AGPL wären im privaten Offline-Eigenbetrieb
  kein pauschaler Ausschluss; unvollständige Datenangaben sind auch keine
  erfundene generelle Sperre separat lizenzierter Gewichte. Nutzung nur im
  tatsächlich gedeckten Umfang, keine Produktions-/Weitergabefreigabe aus
  dem MIT-Codeetikett ableiten.

Die Vorlage ist noch keine Zustimmung zur Übernahme. Der ursprüngliche
Entwicklungsauftrag verlangt eine vorherige Entscheidung bei neuen
KI-Modellen oder ungeklärter Lizenzkette. Bis dahin werden diese Gewichte
nicht installiert und keine neue Laufzeit eingebunden.

## Reproduktion

```bash
.venv/bin/python -B review/linda_surface_probe.py \
  --reference review/linda_surface_annotations/20261025-initial.json \
  --cases /home/tori/linda-auswertung/vertiefung/videofaelle.json \
  --images /home/tori/linda-auswertung/vertiefung/bilder \
  --checkpoint review/bib_runs/feasibility_v1/best \
  --threads 2 --out debug/linda-surfaces
.venv/bin/python -B -m unittest review.test_linda_surface_probe
```

Lokale Pfade sind Beispiele. Bildhashes stehen an der gesichteten Referenz;
Code-/Checkpoint-/Konfigurationshashes, Versionen, Arbeitspunkt, Vorschläge,
CPU-/Wandzeiten und Einzelfallauswertung im
[gespeicherten Nachweis](../review/linda_surface_results/20261025-initial/).
Die ungekürzten Rohvorschläge liegen unverändert als
[LFS-Archiv](../artifacts/linda-surface-probe-20261025-initial.tar.zst)
mit [Dateiprüfsummenmanifest](../artifacts/linda-surface-probe-20261025-initial.manifest.json).
Vier Tests prüfen Koordinaten, Textüberdeckung versus Flächen-IoU,
Annotationsgrenzen und die funktionsfähige, aber unzureichende Konturmethode.
