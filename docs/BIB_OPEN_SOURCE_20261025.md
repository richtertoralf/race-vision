# BIB-Verfahren: Recherche und erste Auswahl nach Linda

Primärer Ort des ersten Durchgangs zu [#39](https://github.com/richtertoralf/race-vision/issues/39).
Prüfdatum: **2026-10-25**. Die geprüften Revisionen, Zeitstände und
Dateiprüfsummen stehen in [der Quellenliste](BIB_OPEN_SOURCE_SOURCES_20261025.json).
Es wurden Quelltexte, Modellkarten und Lizenzdateien gelesen, keine fremden
Programme ausgeführt und keine neuen Modellgewichte installiert.

## Ergebnis und Entscheidung

Die bestehende Trennung `BibQuery` → `BibAttempt`/`BibEvidence` → Zuordnung →
Track-Evidenz ist für die untersuchten Ansätze ausreichend. `RtDetrBibLocalizer`
existiert bereits; seine frühere Verwendung als Vorfilter war zu langsam und
lieferte keinen belegten Gewinn ([Relevanzstudie](RELEVANCE_V1.md)). Ein anderer
Einsatz als gezielter Objektbeleg ist damit weder bewiesen noch widerlegt.

**Zuerst:** reproduzierbarer Replay gespeicherter OCR und Korrektur der
belegten Teilnummern-Bestätigung, ohne neues Modell. **Danach:** getrennte
Flächen-/Zuordnungs- und Crop-Versuche. Technisch interessante Kandidaten sind
RunnerBibTaggers ONNX-Flächendetektion, Faraphels Nano-/Medium-Detektor und
RapidOCR/PaddleOCR als OCR-Vergleich. Keiner wird allein wegen Copyleft verworfen.
Welche neuen Gewichte tatsächlich verglichen werden, bleibt eine begründete
Komponentenentscheidung nach Aufbau des Benchmarks. Eine ONNX-Konvertierung
ändert keine ursprünglichen Lizenzpflichten.

Es gibt **keinen nachgewiesenen CPU- oder Qualitätsgewinner auf Linda**.
Herstellerwerte, Foto-Batch-Ergebnisse und GPU-Echtzeit sind keine eigenen
Messungen auf dem vorhandenen Rechner. Alle ausgewählten Modelle müssen gegen
denselben aktuellen Leser und dieselben geprüften Fälle antreten.

## Tatsächlicher Einsatz und Lizenzkategorien

Das Repository ist privat; vorgesehen sind Eigenbetrieb auf eigenen Rechnern
oder VMs und möglicherweise kommerzielle Sportveranstaltungen, derzeit keine
Weitergabe. Eine spätere Veröffentlichung bleibt möglich. Die frühere
pauschale Copyleft-Ausschlussregel gilt für künftige Auswahlentscheidungen
nicht mehr. Es wird nur verwendet, was die jeweilige Lizenz tatsächlich deckt.

| Kategorie | Bedeutung |
|---|---|
| 1 | Ohne wesentliche zusätzliche Einschränkung im genannten Szenario nutzbar; Hinweise/Attribution bleiben relevant |
| 2 | Nutzbar unter konkret genannten Bedingungen; bei Netzwerkangebot oder späterer Weitergabe erneut prüfen |
| 3 | Nur begrenztes Experiment, soweit diese Nutzung bereits gedeckt ist; offene Produktions-/Artefaktfragen bleiben offen |
| 4 | Nutzungsrecht nicht ausreichend geklärt oder konkreter Einsatz ausgeschlossen; technische Referenz, keine ungeprüfte Übernahme |

**GPL:** Eigenbetrieb und kommerzielle Nutzung sind nicht pauschal verboten.
Bei Weitergabe sind insbesondere Lizenz-/Quellcodebedingungen für die
betroffenen Werke zu erfüllen; ein privates Repository ist kein Freibrief für
Weitergabe an beliebige Dritte. **AGPL:** Zusätzlich ist §13 für relevante
modifizierte Versionen mit entfernten Netzwerknutzern zu prüfen. Weder eine
Kamera-VM noch die Lizenzfamilie allein entscheidet über eine Quellcodepflicht
für das Gesamtsystem. **LGPL:** Bei späterer Weitergabe kommen je Version und
Einbindung Hinweise, Bibliotheksquellen und Austausch-/Relinking-Möglichkeiten
in Betracht. Kein pauschaler Ausschluss dynamischer Bibliotheken.
Primärtexte: [GPL](https://spdx.org/licenses/GPL-3.0-or-later.html),
[AGPL](https://spdx.org/licenses/AGPL-3.0-or-later.html),
[LGPL](https://spdx.org/licenses/LGPL-3.0-or-later.html).

Eigene Modelllizenzen sind separat zu lesen: **Non-Commercial** kann einen
bezahlten Veranstaltungseinsatz auch ohne Softwareweitergabe ausschließen.
Eine Codelizenz klärt nicht automatisch Gewichte, Datensätze oder Markenrechte.
Umgekehrt wird eine Datenlizenz nicht ungeprüft auf separat lizenzierte
Gewichte übertragen. Fehlende Datenherkunft wird als offene Frage benannt,
nicht als erfundenes allgemeines Nutzungsverbot.

## Pflichtkandidaten

### gheinrich/bibnumber

- **Verfahren:** Canny/SWT, Textfilter, Schräglagenkorrektur, Tesseract;
  HOG/lineare SVM aus bereits gefundenen langen Nummern für kurze Nummern.
  Einzelbilder/Fotoordner, kein kausaler Videotracker.
- **Reife/Wartung:** Stand 2015-07-29; C++ mit OpenCV-2.4-/Boost-/Leptonica-
  Umgebung. Hoher Portierungsaufwand; SWT-Vollbildsuche nicht als CPU-Liveweg
  nachgewiesen. Die dokumentierte Auslassung einstelliger BIBs widerspricht
  unserem Ziel.
- **Übernahme:** Veranstaltungseigene visuelle Anpassung ist eine relevante
  Idee, aber das Bootstrapping aus langen OCR-Nummern ist keine sichere
  Trainingswahrheit. Keine pauschale lange-Nummern-Regel übernehmen.
- **Rechte:** Gesamtprojekt ohne eindeutige Hauptlizenz; `TextDetection.cpp`
  und `bibnumber/textdetection.cpp` enthalten GPL-3.0-or-later-Hinweise.
  GPL-Anteile wären Kategorie 2 im Eigenbetrieb; Gesamtübernahme und
  Beispielbilder/SVM-Artefakte bleiben Kategorie 4 bis zur Klärung. Kein
  Ausschluss des Algorithmus allein wegen GPL, keine ungeprüfte Codekopie.

Quellen: [README](https://github.com/gheinrich/bibnumber/blob/370df5e6f649000899ab8a2d5d6b816a6ce1ee9b/README.md),
[GPL-Datei](https://github.com/gheinrich/bibnumber/blob/370df5e6f649000899ab8a2d5d6b816a6ce1ee9b/bibnumber/textdetection.cpp),
[HOG/SVM](https://github.com/gheinrich/bibnumber/blob/370df5e6f649000899ab8a2d5d6b816a6ce1ee9b/bibnumber/train.cpp).

### chbornman/RunnerBibTagger

- **Verfahren:** YOLO-BIB-Fläche als ONNX, RapidOCR/PP-OCR, relatives
  Ziffern-Höhenfilter und Metadatenexport. Letterboxing und NMS sind vorhanden;
  Text wird auf Ziffern reduziert. Letzteres kann fremden Text zu scheinbaren
  Nummern machen und ist kein automatisch geeigneter Race-Vision-Filter.
- **Reife/Wartung:** Stand 2026-02-12; CLI/GUI und Tests, aber Fotoverarbeitung
  ohne unsere Track-/Zeitevidenz. Autorwerte zu Tempo/Genauigkeit sind keine
  Linda-Benchmarks. Ein Detektoradapter wäre überschaubar; Gesamtprogramm und
  Metadatenverwaltung werden nicht benötigt.
- **Rechte:** eigener Code MIT (1), `pyexiv2` GPL-3.0 (2 im Eigenbetrieb,
  Weitergabepflichten prüfen). Die mitgelieferte ONNX-Datei erfordert Prüfung
  der YOLO-Gewichtsherkunft und Roboflow-Daten, deren Lizenzangaben teilweise
  nur den Plattformnamen nennen (3, keine automatische Produktionsfreigabe).
  ONNX-only bedeutet nicht lizenzfrei. Technisch priorisiert für #42.

Quellen: [Implementierung](https://github.com/chbornman/RunnerBibTagger/blob/aa8a40af9ba5dfa05dfc09187c7502a9f69df7be/bib_tagger.py),
[Lizenz](https://github.com/chbornman/RunnerBibTagger/blob/aa8a40af9ba5dfa05dfc09187c7502a9f69df7be/LICENSE),
[Datenangaben](https://github.com/chbornman/RunnerBibTagger/blob/aa8a40af9ba5dfa05dfc09187c7502a9f69df7be/README.md),
[pyexiv2](https://github.com/LeoHsiao1/pyexiv2/blob/c4e36f708d21ce59d69e08b854f7638f160799d5/LICENSE).

### Faraphel/MarathonBibDetector

- **Verfahren:** YOLO11-Flächendetektor, Nano-/Medium-Gewichte. Depth-Anything
  und OCR halfen beim Erzeugen der Trainingsannotation; sie sind nicht
  nachgewiesenermaßen als zusätzliche Live-Stufen erforderlich. Kein fertiger
  BIB-OCR-/Personenzuordnungsdienst, keine Veranstaltungsadaption.
- **Reife/Wartung:** Schulprojekt 2025, Kartenstand 2026-01-14. Unterschiedliche
  YouTube-Quellen und manuelle Bereinigung beschrieben; keine belastbare
  veröffentlichte CPU-/Linda-Evaluation. Kleinster Detektor ist ein sinnvoller
  Vergleichskandidat, der Nutzen bleibt offen.
- **Rechte:** Modellkarte erklärt Apache-2.0, nennt gleichzeitig
  `Ultralytics/YOLO11`; Basisartefakte/-rechte und YouTube-Datenherkunft sind
  nicht vollständig nachgewiesen. AGPL-Basis ist für Eigenbetrieb nicht
  automatisch ungeeignet; konkrete Gewichts-/Einbindungskette vor Verwendung
  dokumentieren (3 bei gedecktem isoliertem Experiment, sonst 4). Keine
  Lizenzfreigabe allein aus einem Kartenlabel.

Quellen: [gepinnte Modellkarte](https://huggingface.co/Faraphel/MarathonBibDetector/blob/c2147e843aef25af1174c55a7a3caf02abad14c2/README.md),
[Artefakte](https://huggingface.co/Faraphel/MarathonBibDetector/tree/c2147e843aef25af1174c55a7a3caf02abad14c2/weights),
[Ultralytics-Lizenz](https://github.com/ultralytics/ultralytics/blob/main/LICENSE).

## Weitere untersuchte Projekte

| Kandidat / geprüfter Stand | Technik und Reife | Rechte im tatsächlichen Szenario | Eignung / Aufwand |
|---|---|---|---|
| [ericBayless/bib-detector](https://github.com/ericBayless/bib-detector), 2021-06-01 | YOLOv4-tiny für BIB und separate Zifferndetektion; Notebooks und Webcam-Demo, alte Paketpins | Code MIT (1); eigene Gewichte, RBNR-/SVHN-Datenrechte separat prüfen (3/4). YOLOv4 ist nicht allein wegen des Namens Ultralytics-AGPL. | Explizite Vollnummernbewertung ist hilfreich. Zwei Modellaufrufe, neue Gewichte/Portierung; mittlerer bis hoher Aufwand, keine belegte CPU-Echtzeit hier. |
| [alexcu/hermes-bib-detect](https://github.com/alexcu/hermes-bib-detect), 2017-09-27 | Getrennte Personen-/BIB-/Textstufen, Faster-RCNN/Keras, Tesseract/Ruby; altes TensorFlow 1.3 | Code Apache-2.0 (1), Gewichte/Daten/Unterkomponenten separat (3) | Gute Stufentrennung als Referenz, die Race Vision bereits besitzt. Hoher Modernisierungsaufwand; kein sinnvoller kompletter Live-Ersatz. |
| [karna-sumit/race-bib-detector](https://github.com/karna-sumit/race-bib-detector), 2026-08-20 | YOLO-Personendetektion, Oberkörper-Crop, EasyOCR, Foto-API/Worker | Keine eindeutige Projektlizenz (4); private Fotos und YOLO-/OCR-Artefakte getrennt | Ähnlich zum heutigen Fehlerpfad. Oberkörper allein beweist keine BIB-Fläche. Durchsatzangabe mit 16 Workern nicht als CPU-Livebeleg übernommen. Nur technische Referenz. |
| [cbushnell/RaceBibRecognition](https://github.com/cbushnell/RaceBibRecognition), 2026-03-03 | EasyOCR plus InsightFace/Foto-Galerie; teils GPU-Abhängigkeiten | Projektlizenz fehlt (4). InsightFace-Code MIT, veröffentlichte Modellpakete laut Herausgeber nur nichtkommerziell zu Forschungszwecken (3 für gedeckte Forschung, 4 für bezahlten Einsatz ohne weitere Lizenz) | Gesichtsgalerie löst unsere BIB-Zugehörigkeit nicht automatisch; zusätzliche große Modelle und anderer Schwerpunkt. Nicht erste Wahl aus technischen Gründen. |
| [AmitSahoo45/biblocal](https://github.com/AmitSahoo45/biblocal), 2026-10-18 | CPU-/ONNX-Fotos, RapidOCR, Modell-Prüfsummen, Review/Replay von Schwellen; Tests | Code MIT, spezifische Modelle Apache-2.0 laut Artefaktliste (1); native LGPL-/MPL-Komponenten und spätere Verteilung beachten (2). RBNR-Beispiele nicht ungeprüft mitverteilen. | Reproduzierbarkeit und getrennte Review-Daten nützlich. Keine echte BIB-Flächendetektion/Personenzuordnung, startlistenabhängige Filter. OCR-Vergleich statt Gesamtübernahme; Aufwand mittel. |

Die Revisionen der Tabelle sind in der Quellenliste festgehalten; Aussagen zu
Wartung meinen beobachtete letzte Commits, keine Zusage des Maintainers.
Bei ericBayless sind kleine/augmentierte Datensätze und andere Testverteilungen
beschrieben. Bei BibLocal sind die ausgewiesenen Foto-Kennzahlen ausdrücklich
in-sample. Keine dieser Angaben ist ein unabhängiger Qualitätsnachweis auf Linda.

## Geeignete Bausteine und adaptive Verfahren

| Verfahren | Nutzen | Grenzen / erster Versuch |
|---|---|---|
| Vorhandener BIB-Localizer / kleiner spezialisierter Detektor | Objektbeleg statt beliebiger Zahl; bestehender `BibExtractor`-Adapter | Bisheriger Localizer zu langsam als Vorfilter. Nach geprüften Flächenreferenzen gezielt vergleichen, erst dann Modellentscheidung. |
| OpenCV-HOG + lineare SVM | Lokale Form-/Kantenmerkmale, geringe Modellgröße, CPU-fähig | HOG ist kein sicherer BIB-Klassifikator. Benötigt verlässliche Positiv-/Negativbeispiele; zehn positive Bilder allein genügen nicht. Perspektive, Faltung und wechselnde Ziffern erzeugen Varianz. |
| Kleine Farb-/Kanten-/Layoutvektoren + begrenzte Prototypen | Kein großes Training; bestehendes NumPy/Pillow, getrennte Layoutgruppen und Schattenbetrieb möglich | Gleiche Farbe/Form ist kein Objektbeweis. Zifferninhalt darf nicht zum Auswendiglernen derselben BIB führen. Neue Layouts bleiben unbekannt statt abgelehnt. |
| Clustering | Mehrere BIB-Gestaltungen statt Einheitsprofil | Cluster trennt ähnliche Bilder, nicht automatisch BIB von Kleidung. Unsichere Seeds dürfen keinen Cluster legitimieren. |
| RapidOCR/PaddleOCR, ONNX Runtime | Nachvollziehbare CPU-OCR-Alternative, spezifische Modelllizenz-/Hashliste verfügbar | Neue Gewichte erst nach Entscheidung und denselben Crop-/Negativtests. Erkennt ebenfalls allgemeinen Text; löst die Objektfrage nicht allein. |

[OpenCV-HOG](https://docs.opencv.org/4.x/d5/d33/structcv_1_1HOGDescriptor.html)
ist bereits als etablierter Baustein verfügbar, keine neu zu erfindende
Merkmalsfamilie. OpenCV und RapidOCR/PaddleOCR erklären Apache-2.0, ONNX
Runtime MIT. Versions-/Artefaktprüfung bleibt nötig.
Die konkrete [RapidOCR-3.10.0-Modellnotiz](https://github.com/RapidAI/RapidOCR/blob/v3.10.0/python/MODEL_LICENSES.md)
nennt die in BibLocal aufgeführten PP-OCRv6-ONNX-Hashes und Apache-2.0;
das ist stärker als die bloße Lizenz des Python-Pakets. Die Binärdateien
wurden hier nicht geladen oder deren Inhalt erneut gehasht.
[InsightFace](https://github.com/deepinsight/insightface/blob/master/README.md#license)
zeigt umgekehrt den Unterschied zwischen MIT-Code und eingeschränkten Gewichten.

Für #44 werden 5/10/20 **unabhängige zuverlässig belegte BIBs**, einschließlich
kurzer Nummern und mehrerer Layouts, als Versuchsgrößen dokumentiert. Das sind
Hypothesen, keine Freigabeschwellen. Wiederholte Bilder/Trackfragmente derselben
Person zählen nicht als neue Seeds. Objekt-, Nummern- und Personensicherheit
müssen aus den vorgelagerten Stufen kommen; Profilähnlichkeit darf nicht ihre
eigene Trainingswahrheit erzeugen. Zunächst nur begrenzter run-lokaler Speicher,
Reset am Runwechsel und protokollierte Ähnlichkeit ohne Entscheidungseinfluss.

## Bearbeitungsfolge und erste Auswahlgrenze

[#39](https://github.com/richtertoralf/race-vision/issues/39) →
[#40](https://github.com/richtertoralf/race-vision/issues/40) →
[#41](https://github.com/richtertoralf/race-vision/issues/41) →
[#42](https://github.com/richtertoralf/race-vision/issues/42) →
[#43](https://github.com/richtertoralf/race-vision/issues/43) →
[#44](https://github.com/richtertoralf/race-vision/issues/44) →
[#45](https://github.com/richtertoralf/race-vision/issues/45) →
[#46](https://github.com/richtertoralf/race-vision/issues/46).
Vorhandene #4/#5 liefern ergänzende Holdout-/Temporalreferenzen; sie werden
nicht als neue Linda-Themen dupliziert.

Der erste Recherchelauf ist mit dieser Gegenüberstellung und der
Quellenliste fachlich dokumentiert. **Noch keine Modellübernahme beschlossen:**
Für #42 ist zuerst die Objektqualität des kleinsten geeigneten vorhandenen
Detektors gegen den historischen Adapter zu prüfen; für #45 die vorhandene OCR
gegen gezieltere Crops. Ein neues Modell, Pose/Segmentierung oder eine schwere
Abhängigkeit braucht eine konkrete Vorlage mit Lizenzpfad und CPU-Budget.

## Spätere Aktualisierung von #39

#39 bleibt als Dachthema offen; sein dokumentierter erster Durchgang blockiert
die Folgeschritte nicht. Es wird kein periodischer Hintergrundauftrag angelegt.
Wenn die Recherche erneut ausgeführt wird:

1. Quellenliste lesen; aktuelle Code-/Modellrevision, Lizenzdatei,
   Gewichtsreferenz und zentrale Abhängigkeiten vergleichen. Unveränderte
   Projekte nur als erneut geprüft markieren, keine identische Vollanalyse.
2. Bei Änderungen genau die betroffenen Artefakte und Aussagen nachprüfen.
   `main`-Links allein ersetzen den gespeicherten Prüfstand nicht.
3. Zusätzlich nach neuen BIB-/Few-shot-/CPU-Verfahren suchen. Technische
   Eignung zuerst beurteilen, danach konkrete Nutzungsbedingungen zuordnen.
4. Vielversprechende Neuentdeckungen nach Duplikatprüfung als abgegrenzte
   Folgeaufgabe verknüpfen. Kein automatischer Modellwechsel.
5. Neue Revision, Quellen, Kategorieänderung und Ergebnis in derselben
   Dokumentationslinie und in #39 festhalten. Früheren Befund nicht als neuen
   unabhängigen Versuch zählen.

## Nachtrag 26.10.2026: genehmigter Offline-Vergleich

Die erste Recherche bleibt ein historischer Stand. Der [in #42 durchgeführte
Vergleich](LINDA_DETECTOR_COMPARISON_20261026.md) misst nun Runner-ONNX,
MarathonBibDetector Nano und den bisherigen Localizer auf identischen Linda-
Crops einschließlich Nicht-BIB-Objekten und CPU/RSS. Runner ist darin der
aussichtsreichste weitere Offline-Kandidat, mit Regressionen und Falschflächen;
keine produktive Modellfreigabe. Beide tatsächlich geprüften neuen Artefakte
nennen selbst AGPL-3.0. Das ergänzt die MIT-Projekt-/Apache-Modellkartenangaben,
ohne ungeprüft Rechte an Trainingsdaten oder eine Veröffentlichung zu behaupten.
Die gepinnten Quellen waren unverändert, daher keine erneute Vollrecherche.
