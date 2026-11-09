# Entwicklungsstand und Untersuchungsregister

Primärer Ort für die übergreifende Bewertung, die Entwicklung der Befunde
und den Zugang zu bisherigen Untersuchungen. Fachliche Details und
Messprotokolle bleiben in ihren jeweiligen Dokumenten. Dieses Register
ersetzt keine Messung und ändert keine Rohdaten, Annotationen oder Kriterien.

**Sicherungsstand 2026-10-25:** Verbindliche Regeln stehen in
[EXPERIMENT_POLICY.md](EXPERIMENT_POLICY.md), tatsächliche Nachweise und
verbleibende Lücken im [Sicherungsaudit](EXPERIMENT_AUDIT_20261025.md).
Die folgenden historischen technischen Bewertungen bleiben erhalten.
Archivierung einer abgelehnten Variante ist keine produktive Aktivierung.

**Verbindliches Entwicklungsziel ab 2026-10-26:**
[RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md) definiert situationsabhängige
Bildsicherung, asynchrone Auswertung, Qualität und offene CPU-Betriebsgrenzen.
Die folgenden historischen Messwerte sind kein Nachweis dieser neuen Vorgabe.

## Weiterarbeit nach der Linda-Abnahme

Stand29.10.2026: Anwendungscode aus PR#62 (`d37d9a1`); dokumentierter main-Stand
vor dieser reinen Dokumentationskonsolidierung `82f876c`. Aktuellen HEAD und Dienste
bei Arbeitsbeginn prüfen. **Stabilisieren, kein Neubau.**

Dokumentationsmerge PR64: `52ba738`; anschließend frischer GitHub-main-Clone mit
eigener Python-Umgebung und frisch bezogenen Modellen geprüft. **369 Tests und
Dateidienst erfolgreich**, keine privaten Videos nötig. Konkrete
[Einrichtung](DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg) und
[Abnahmenachweis samt Grenzen](../review/manual_linda_status/20261028/fresh-clone/README.md).
Die Folgekorrektur betrifft nur die Installationsanleitung und diesen Nachweis.

1. [Manuelle Bestandsaufnahme](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md):
   Ist-Stand, positive/negative Fälle und offene Abnahme. Primärer Befundbericht.
2. [Architektur](PIPELINE.md), [BIB-Evidenz](BIB_EVIDENCE.md) und
   [Bedien-/Regelvertrag](CAPTURE_REGIONS.md): vorhandene Komponenten verwenden.
3. Bedien-/Labelkorrekturen in[#48](https://github.com/richtertoralf/race-vision/issues/48)
   am29.10.2026 **implementiert und automatisiert geprüft**: „Bereich bearbeiten“
   mit bestätigter KI-Pause, „Übernehmen & Erfassung fortsetzen“, größere BIB-Labels.
   [Nachweise und Abnahmegrenzen](../review/monitor_issue48/20261029/REPORT.md).
   Nächster Schritt ist die Betreiberabnahme nach gezielter Bereitstellung, kein
   automatisches Deployment aus dem Commit. BIB-Filter sind bereits vorhanden;
   keine zweite Filter-/Inferenzarchitektur.
4. Fachlich[#41](https://github.com/richtertoralf/race-vision/issues/41): Teilnummern
   stabilisieren, echte Korrektur109→409 und kurze BIBs erhalten. Hintergrundfall
   T26 zu[#42](https://github.com/richtertoralf/race-vision/issues/42)/[#43](https://github.com/richtertoralf/race-vision/issues/43),
   Richtung zu[#63](https://github.com/richtertoralf/race-vision/issues/63).
   Keine offenen Qualitätsfragen allein durch Dokumentation schließen.
5. [Tests und Betriebsschutz](DEVELOPMENT.md#bestehende-entwicklungs--und-produktivdienste)
   sowie[Experimentrichtlinie](EXPERIMENT_POLICY.md) beachten; neue Ergebnisse
   dauerhaft sichern. **PR#36/#50/#57 bleiben experimentell/offen**; insbesondere
   #50 verliert bekannte richtige Bestätigungen und ist kein freigegebener Standard.

Die Dokumentationskonsolidierung ist kein Deployment. Private Originalvideos,
Bildbelege und vollständige Run-Rohdaten bleiben an den dokumentierten lokalen
Orten; veröffentlichte Prüfsummen ersetzen deren externe Sicherung nicht.

## Feldtest Mittweida 07.11.2026

Vorbereitung, Aufbau, Testkonfiguration, Aufzeichnung und Auswertungsplan mit
Vergleich zu Linda: [FELDTEST_MITTWEIDA_20261107.md](FELDTEST_MITTWEIDA_20261107.md).
Durchgeführt am 07.11.2026, Auswertung im
[Feldtestbericht](../review/feldtest_mittweida/20261107/README.md): Hauptrun
2 h 25 min ohne Überlast; laut Ergebnisliste 49 % der Finisher mit plausibler
Nummer und keine falsch positive Nummer im Nummernkreis, Fehler außerhalb sind
Zusatzziffer, Teilnummer und Zahl ohne Startnummer wie bei Linda. Menschliche
Sichtung der verpassten Zieleinläufe offen; Bedienlehren in
[#82](https://github.com/richtertoralf/race-vision/issues/82).

## Bedienvereinfachung Issue65 – Umsetzung zur Freigabe

Auf Basis von main1f4ed58 im Branch `feat/monitor-operator-workflow`: Start/Modus
fest unten links, optionale Bereich-/Richtungswahl, neutraler Quellenstart und
„Neu einrichten“ über die vorhandene Abschnittssteuerung. Erweiterte Parameter
und Vorlagen bleiben optional. Prominente Test-/Live-/Pause-/Quellenanzeige;
OCR-, Tracking- und Richtungsentscheidungen unverändert.
[Bedienung](CAPTURE_REGIONS.md) und
[Abnahmebericht](../review/monitor_issue65/20261030/REPORT.md).
Dieser Stand wird als PR zur praktischen Freigabe vorgelegt, **nicht automatisch
gemergt oder auf die bestehenden Dienste ausgerollt**.

## Gesamtbewertung 2026-10-06

**Abgeleitet:** Race Vision ist auf dem richtigen technischen Weg für
CPU-Inferenz auf dem vorhandenen Lenovo ThinkCentre M75q Gen 5 mit Ryzen 5
8500GE. Die Architektur aus gesicherten Bildern, getrenntem Leser,
Zuordnung, Track-Evidenz und getrennten Medien-/Wissenszeiten ist sinnvoll.
Gemeinsamer Livebetrieb ist inzwischen gemessen. Eine ausreichend
fehlerarme automatische Startnummernausgabe ist noch nicht nachgewiesen.
Hardwaretausch ist weder Voraussetzung noch vorgeschlagene Folgearbeit.

**Gemessen im [Livetest v2](LIVE_TEST_V2.md):** V7 und Personendetektion
liefen gemeinsam rund 6 h 38 min auf der Ziel-CPU. Drei vollständige
Wiederholungszyklen sind ausgewertet. Rund 4,1 Analysebilder/s, median
0,14 s pro OCR-Auftrag, keine Analysebildlücken über 1,5 s in den
Auswertungszyklen, kein früherer Dauerstau. Die richtige plausible Nummer
war bei erfolgreichen Fällen median rund 0,8–0,9 s nach der geometrischen
Querung bekannt. Das ist eine bedingte Latenz erfolgreicher Fälle, kein
Beleg für alle Personen und keine offizielle Zielzeitmessung.

**Gemessen, Qualität:** v3 erreicht bis Trackende +15 s 34/46 und in der
Wiederholung 37/46 richtige Nummern; exact2 30/46. Im Hauptvergleich mit
vollständiger Nummernreferenz sind 5/39, 2/32 und 3/40 ausgegebene
Track-/Nummerpaare falsch. Einschließlich sicherer Widersprüche zu
Teilannotationen (`?` = genau eine unbekannte Ziffer) sind mindestens
6/41, 3/33 und 4/42 aller Stichprobenpaare falsch. Spätere Korrekturen
beseitigen den ursprünglichen Livefehler nicht. Kein Lauf erfüllt den
vorab festgelegten Qualitätsmaßstab vollständig.

**Grenzen:** 60 blind annotierte Referenzpersonen; nur 46 eindeutige
vollständige Nummern, sämtlich dreistellig. Wiederholungen zeigen dieselben
Quellpersonen. Die Stichprobe erlaubt keine globale Fehlerrate des Streams,
keinen vollständigen Personen-Recall und keine Qualitätszusage für echte
ein-/zweistellige Nummern. Nicht sichtbare BIB zählen nicht als Fehler
fehlender Erkennung. Der unveränderte 0.1.2-Vergleich wurde auf
Betreiberauftrag abgebrochen; keine nachträglich erfundene A–B–A-Basis.
Quelle ist eine OBS-Wiedergabe über MediaMTX, kein neuer echter Kameralauf;
die OBS-Originaldatei war nicht verfügbar.

## Arbeitsabschluss nach Skilanglaufversuch, 2026-10-06

**Gemessen:** Der zusätzliche [Skilanglaufversuch](SKI_START_TEST_V1.md)
ist beendet: rund 4 h 20 min korrigierter Lauf, 10.061 OCR-Aufträge,
median 0,141 s Leserzeit, rund 3,65 Analysebilder/s. API-Ereignisse vollständig
gesichert. Wegen Videosprüngen keine Track-, Zuordnungs- oder Crossingbewertung.

**Gemessen gegen 60 Betreiberurteile:** 30 vollständig lesbare Einzelbilder,
26 Nicht-Sportler und vier Teilfälle. Historische OCR enthält in 18 der
30 lesbaren Bilder die richtige Nummer; kein repräsentativer Qualitätswert.
Höhere Textdetektor-Auflösung korrigiert Fälle, verschlechtert andere und
kostet mehr Rechenzeit. Relative Regionsgeometrie ist ein Kandidat zur
Textauswahl, noch kein validierter BIB-Flächendetektor. Keine Regel übernommen.

**Entschieden durch Betreiber:** Entwicklung mit diesem Material abgeschlossen.
Weitere Verbesserungen erst mit neuem, besserem Video. Daten, menschliche
Urteile, Fehlversuch, Vergleiche, Code und Berichte bleiben nachvollziehbar
archiviert; Quellaufzeichnungen separat mit SHA-256. GitHub-Übernahme der
Versuchswerkzeuge und Dokumentation ist kein Deployment des Dienstes.

## Implementierung, Versuch und Betriebsstand auseinanderhalten

| Bereich | Stand im untersuchten Checkout |
|---|---|
| Kern | Detektion, Tracking, Lifecycle, Rollen, Momente, Scheduler, OCR-Adapter, Zuordnung, Track-Evidenz und REST-API implementiert; [PIPELINE.md](PIPELINE.md), [BIB_EVIDENCE.md](BIB_EVIDENCE.md), [API.md](API.md) |
| Livebetrieb | Eine RTSP-Quelle, CPU-Inferenz, Telemetrie, Wiederanlauf und Monitoring vorhanden; [LIVE.md](LIVE.md) |
| Dauerlaufkorrekturen | Ticker fängt Ausnahmen ab; Attributionshistorie im Livepfad nach Alter begrenzt; vergessene Tracks räumen Capture-Zustand ab. Einzeln prüfbare Patches und Tests im v2-Archiv |
| Live-v2-Auswahl | V7, szenenspezifischer Korridor, −3/+2-s-Pufferfenster (OCR erst nach beobachteter Querung) und höchstens 15 Aufträge sind **lokale Testvarianten** in `review/live_v2_*.py`, keine allgemeine Produktionskonfiguration |
| Monitor | ID und BIB-Status im sichtbaren Bild, bevorzugt in der Box; vorhandene Zeit-/Evidenzwerte, Linie/Boxfußpunkt und Queue sichtbar. Darstellung verändert keine OCR-/Trackingentscheidung; [LIVE.md](LIVE.md#monitoring-stream) |
| Zielquerung | Bestehende virtuelle Linie und Querung der Boxunterkante; keine anatomischen Fuß-Keypoints oder gegen Transponderzeiten validierte Zielzeit |
| Fehlende BIB | Keine Lesung bedeutet unbekannte Sichtbarkeit. Kein verlässlicher Zustand „verdeckt“, „abwesend“ oder „BIB-Fläche erkannt, OCR leer“ |
| Sicherheit der Nummer | `plausible` ist eine technische Aggregationsregel; Modellscore/Evidenz sind keine kalibrierte Richtigkeitswahrscheinlichkeit |
| Betrieb am Versuchsabschluss vor GitHub-Übernahme | Arbeit zunächst lokal im Branch `test/live-v2`. Testprozesse beendet; installierter Dienst und `/opt/race-vision` unverändert. Die anschließende GitHub-Übernahme von Code, Doku und Archiv ist kein Release oder Deployment |

Die Radeon-iGPU des Rechners wird für die Inferenz nicht verwendet.
Historische Formulierungen „keine GPU“ meinen in den Versuchen CPU-Inferenz;
sie sind kein vollständiges Hardwareinventar.

## Wie sich die Bewertung verändert hat

| Zeit / Untersuchung | Damaliger Befund | Heutige Einordnung |
|---|---|---|
| M1–M3 und Holdout, bis 2026-09-23 | Personen-/Track-Pipeline und Crop-Auswahl funktionieren; Rollen- und Größenfilter verlieren Gelegenheiten | Fundament bleibt sinnvoll; Track-/Crop-Zahlen ohne Wahrheit sind kein Personen-Recall |
| Localizer, temporale Studie, OCR- und Track-Versuche, 2026-09-23 | Schlechte Localizer-Generalisierung; kurze/unterbrochene Gelegenheiten; OCR direkt auf Person-Crops ist ein Kandidat | Ein Localizer ist kein notwendiger V7-Vorfilter; mehr Bilder allein können falsche Evidenz vervielfachen |
| E2E und dichte Abfrage, 2026-09-24 | Offline vielversprechende Ausbeute, Nachfassen hilft; Teillesungen und Fremdzuordnung bleiben | Beleg für Potenzial, nicht für dieselbe Qualität unter Live-Rechenbudget; Wissenszeiten teilweise angenommen |
| Livetest v1, 2026-09-24, Entwicklungs-VM | Gemeinsamer Betrieb mit schwerem Leser nur rund 1 Hz und erheblichem Rückstand | Historischer Rechner-/Leserbefund; nicht die Leistung des heutigen v2-Aufbaus |
| Überlast, 2026-09-27, Zielrechner | Bessere Auftragsplanung nötig; große Queue und ungünstiges Material | Lastbefund trägt, Richtigkeit der Nummern wurde dort nicht bewertet |
| E0/E1, 2026-09-28 bis 2026-10-02 | V7 schneller, exact2 verliert an falsch bestätigten Nummern; E1 nach Vorabregel verworfen | Wiedergabe gespeicherter Vorhersagen mit angesetzten Lesezeiten; kein gemeinsamer vollständiger Echtzeitnachweis |
| Relevanz, bis 2026-10-04 | Localizer vor V7 teurer als Lesen; Lesepausen verlieren richtige Nummern | Diese konkreten Ansätze bleiben verworfen. Orakel-Filter sind Obergrenzen, keine implementierte Sichtbarkeitserkennung |
| [Bestandsbewertung vor v2](BEWERTUNG_2026_10_04.md), 2026-10-04 | Richtung sinnvoll; Hardware kein Ausschlussgrund, gemeinsamer Echtzeitnachweis offen; zwei Dauerlaufmängel | Historische Bewertung erhalten. Echtzeitfrage und Dauerlaufkorrekturen inzwischen bearbeitet; Qualitätswarnung bleibt |
| Livetest v2, 2026-10-05 / Abschluss 2026-10-06 | Gemeinsame CPU-Inferenz tragfähig; Teillesungen und ausgelassene Triggerbilder weiterhin problematisch | Technischer Nachweis erbracht, Qualitätsmaßstab verfehlt; nächste Arbeit an Auswahl und Evidenz statt Hardware |

## Untersuchungsregister

Das Register nennt den Messmodus ausdrücklich. Zahlen verschiedener
Populationen, Rechner, Materialqualitäten und Zeitmodelle dürfen nicht als
direkter Fortschrittsvergleich gegeneinander gerechnet werden.

| Untersuchung | Modus / Referenz | Primärer Bericht und Belege |
|---|---|---|
| M1–M3, Raten und Stufenkosten | Offline, Entwicklungs-VM; konfigurierte Rate von gemessenem Durchsatz getrennt | [BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md), Auswahl-/Evaluationsdetails [BIB_CANDIDATES.md](BIB_CANDIDATES.md) |
| Holdout v1 und Track-Review | Eingefrorener Offline-Lauf; erst Track-/Crop-Verlustrechnung, danach getrennte menschliche Stichprobe | [HOLDOUT_V1.md](HOLDOUT_V1.md); [Laufmanifest](../artifacts/holdout-v1-run.manifest.json), [Review-Bilder](../artifacts/holdout-v1-review-frames.manifest.json), [Quellen](../artifacts/holdout-v1-sources.json) |
| BIB-Box-Datensatz und Localizer | Annotierter Train/Val/Test-Split, Smoke-Test, Training `feasibility_v1` | [BIB_DATASET.md](BIB_DATASET.md), [BIB_LOCALIZATION.md](BIB_LOCALIZATION.md); [Datensatzmanifest](../artifacts/bib-dataset-v1.manifest.json) |
| Localizer auf neuen Quellen | Menschliches `holdout-v1-bibs` dev/dev2; kein unberührter Testnachweis | [BIB_BASELINE_V1.md](BIB_BASELINE_V1.md), [Evaluationsregeln/Testbuch](BIB_EVALUATION.md); [dev-Crops](../artifacts/holdout-v1-bibs-crops.manifest.json), [dev2-Crops](../artifacts/holdout-v1-bibs-dev2-crops.manifest.json) |
| Temporale BIB-Studie | Localizer auf gesicherten Beobachtungen; Trefferfenster sind nicht reine Sichtbarkeitswahrheit | [TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md); [Manifest](../artifacts/temporal-bib-v1-run.manifest.json) |
| OCR-Architekturversuch | Offline-dev; historische Transkription zunächst durch Agent, dann menschlich bestätigt/korrigiert | [OCR_PROBE_V1.md](OCR_PROBE_V1.md); dort Eingaben, Ausgaben und Herkunft |
| Erste Track-Entscheidung | Offline-dev, gespeicherte OCR-Lesungen, wenige Bilder je Track | [TRACK_DECISION_V1.md](TRACK_DECISION_V1.md); dort Regeln, Zahlen und Grenzen |
| E2E Crosslauf | Offline, 57,5-min-Szene; angenommene Wissenslatenz und nachgelagerte Sichtung | [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md); [Manifest](../artifacts/e2e-crosslauf-0931-v1.manifest.json) |
| Dichtere Abfrage / Nachfassen | Offline-Strategien und Lastsimulation; schnellerer Worker teilweise angenommen | [DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md), [Code-Pfad](BIB_EVIDENCE.md#umsetzung-offline-code-pfad); [Manifest](../artifacts/e2e-crosslauf-0931-dense-v1.manifest.json) |
| Livetest v1 | Echte RTSP-Verarbeitung auf VM; Vergleich zum Offline-Ergebnis statt unabhängiger menschlicher Nummern-GT | [LIVE_TEST_V1.md](LIVE_TEST_V1.md); dort Laufdateien und Reproduktion |
| Überlast v1 | Echte Live-Lastmessung auf Zielrechner, keine Nummernqualitätsauswertung | [OVERLOAD_V1.md](OVERLOAD_V1.md); dort Material, Regel, Messung und Grenzen |
| E0 | Entwicklungsmaterial; Betreiber-GT mit vorherigen Agentenvorschlägen, nicht blind; Scheduler-Wiedergabe | [E1_V1.md](E1_V1.md#vorlauf-e0); [E0-Manifest](../artifacts/experiment-e0-v1.manifest.json) |
| E1 | Blind eingefrorene GT, gespeicherte Vorhersagen, vorab Kriterien; live-skalierte Zeiten | [E1_V1.md](E1_V1.md); [ursprüngliches Manifest](../artifacts/experiment-e1-v1.manifest.json), [erweiterte Fassung](../artifacts/experiment-e1-v2.manifest.json), [Quellidentitäten](../artifacts/experiments-e0-e1-sources.json) |
| Relevanz / OCR-Last | E1-Simulation und Orakel; zusätzlich echte isolierte Localizer-/V7-Zeiten; menschliche Rollen-/BIB-Stichprobe | [RELEVANCE_V1.md](RELEVANCE_V1.md); Ergebnisse in erweiterter E1-Archivfassung |
| Vor-v2-Bestandsbewertung | Code-/Dokumentsichtung, damalige Tests; keine neue Live-Qualitätsmessung | [BEWERTUNG_2026_10_04.md](BEWERTUNG_2026_10_04.md); übernommene Bewertung mit Quellenhash |
| Livetest v2 inklusive Vorläufe | Echte gemeinsame CPU-Inferenz auf Zielrechner; blind eingefrorene Betreiber-GT; drei vollständige Zyklen | [LIVE_TEST_V2.md](LIVE_TEST_V2.md); [Archivmanifest](../artifacts/live-test-v2-20261006.manifest.json), [Archiv](../artifacts/live-test-v2-20261006.tar.zst) |
| Skilanglauf-Start, abgeschlossen | Einzelbild-OCR und Betreiberurteile; keine Track-/Crossingqualität | [SKI_START_TEST_V1.md](SKI_START_TEST_V1.md); [Rohdatenmanifest](../artifacts/ski-start-20261006.manifest.json), [Quellidentitäten](../artifacts/ski-start-20261006-sources.json); Bericht/Archiv in main, native Videos nur lokal nachgewiesen |
| Korrektur Zielbild / Skimaterial-Eignungsprüfung, 2026-10-26 | Drei Erfassungsmomente/s nur Hypothese; Startprobe liefert keine Doppelstock-Phasenreferenz. 299 native Frame-Hashes, 72 Vorschaumomente; keine Inferenz/Qualitätsquote | [Zielbild](RECOGNITION_TARGETS.md); [Plan, Befund und Reproduktion](../review/capture_target_review_20261026/REPORT.md); kleine Nachweise in PR #58, Originale nur lokal, teilweise gesichert (#53) |
| Erfassungsbereiche / WebGUI / Replay, 2026-10-26 | Gemeinsamer Regelkern, Browsereditor und echte Neuauswertung implementiert; technische Tests, keine belegte Feldqualitätsverbesserung | [Bedienung und Grenzen](CAPTURE_REGIONS.md); [Prüfnachweise](../review/capture_workbench_results/20261026/REPORT.md); PR #62, Issues #48/#59–#61 |
| Linda-Originalvideos in Entwicklungs-GUI, 2026-10-27 | Lokale Integration: 37 Originale inventarisiert; native Wiedergabe/Editor und echter 2-s-A/B-Lauf geprüft, kein Qualitätsbenchmark | [Integrationsbericht](../review/linda_video_integration/20261027/REPORT.md); Grundlage PR #62, Änderungen nur lokal auf Betreiberauftrag |
| Capture-Overlays bei nativer Wiedergabe, 2026-10-27 | Visualisierung korrigiert; gespeicherte Linda-Tracks und synthetische BIB-Lesung geprüft, keine neue reale Inferenz | [Befund und Regressionen](../review/capture_overlay_fix/20261027/REPORT.md), lokaler Entwicklungsstand |
| Einheitliche GUI und Erfassungsabschnitte, 2026-10-27 | Datei-/RTSP-Bedienung, automatische Overlays, Pause ohne Decodertrennung und Testfilter lokal implementiert; keine Änderung der BIB-Regeln | [Bericht und Reproduktionsnachweise](../review/unified_gui_implementation/20261027/REPORT.md); lokaler GUI-Zweig, keine GitHub-Veröffentlichung |
| GUI nach Bedienablauf, 2026-10-28 | Ein Endpunkt /monitor, vier Zustände, feste Desktopspalten, untergeordnete Diagnose/Offline-Werkzeuge; bestehende Verarbeitung unverändert | [Inventar und Prüfbericht](../review/gui_workflow/20261028/REPORT.md); lokal, keine GitHub-Veröffentlichung |
| BIB-Filter im Monitor, 2026-10-28 | GUI-Projektion mit Erkannt/Plausibel/Alle, zeitbezogener Relevanz, einer Karte je Track; Ereignisse und Erkennung unverändert | [Prüfbericht](../review/monitor_bib_filters/20261028/REPORT.md); lokal, keine GitHub-Veröffentlichung |
| GUI-Abschluss und vorhandene Linda-Streckenläufe, 2026-10-28 | #58/#62 gemergt; OCR −90,15 %, Prozess-CPU −14,69 %, aber bestätigte 508/551 gehen verloren; manuelle BIB-Bildprüfung verfügbar | [Abschlussbericht](GUI_LINDA_ABSCHLUSS_20261028.md), keine pauschale Qualitätsfreigabe |
| Biathlon v1 und P2-Abschlussforensik | Programmstream, Kameraschnitte, Anfangs-/Queue-/Identitätsfehler; kein Kamera-Qualitätsholdout | [BIATHLON_LIVE_V1.md](BIATHLON_LIVE_V1.md), [BIATHLON_FORENSIK_P2_20261006.md](BIATHLON_FORENSIK_P2_20261006.md); [PR #36](https://github.com/richtertoralf/race-vision/pull/36), [Sicherungsnachweis](EXPERIMENT_PROVENIENZ_20261007.md), [historischer externer Restore](../artifacts/historical-github-lfs-20261007.receipt.json). Vollsammlung nicht extern gesichert. |
| Field Baseline 0.1.3 / Field-V7-Regression | Eingefrorene Feldbaseline und verworfene Regression; getrennt von späterem Linda | [FIELD_BASELINE_0_1_3.md](FIELD_BASELINE_0_1_3.md); [Regressionsmanifest](../artifacts/field-v7-regression-20261007.manifest.json), [Quellenauswahl](../artifacts/historical-native-cases-20261007.selection.json) |
| Feldtest Mittweida 07.11.2026 | Live am Zieleinlauf, Feldtestinstallation `6d12ef9`; drei Runs, Abgleich mit der offiziellen Ergebnisliste (73 von 148 Finishern plausibel, 49 %; keine falsch positive Nummer im Nummernkreis), 47 vom KI-Agenten gesichtete Standbilder, keine menschliche Sichtung | [Bericht und abgeleitete Daten](../review/feldtest_mittweida/20261107/README.md); Runs und Protokoll als [LFS-Archiv](../artifacts/feldtest-mittweida-20261107-rohdaten.manifest.json), Videos nur lokal ([Feldtestdaten](FELDTESTDATEN.md)); [#82](https://github.com/richtertoralf/race-vision/issues/82) |
| API-Vollständigkeit Linda/Mittweida, 2026-11-09 | REST-API v1 hält nur Speicherzustand: Ereignisse bis Neustart (Mittweida 7450/7450 byte-gleich), Tracks 15 min, Linda nicht mehr abrufbar; nachträgliche Auswertung nicht erfüllt, gezielte Ergänzung empfohlen, nicht umgesetzt | [Bericht und Snapshots](../tests/fixtures/fieldtests/2026/BERICHT_API_VOLLSTAENDIGKEIT.md) |
| Oberflächen abgeschlossener Experimente entfernt, #86 Schritt 1 | M3a-Eignungsansicht, Localization-Smoke-Ansicht, `/e2e`, `ski_ocr*.html` samt Endpunkten; keine Daten gelöscht | [Archivhinweis](../review/README.md#entfernte-experimentansichten); Code zuletzt in `6d12ef9` |
| Manuelle Linda-Abnahme 28.10. / Bestandsaufnahme 29.10.2026 | Sechs Ausgangsruns, zehn gezielte Stills, 15 v3-Zustände; zusätzlich409-Verlauf und drei Richtungsprüfpunkte, keine globale Quote | [Bericht](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md), [technische Nachweise und lokale Sicherungsgrenzen](../review/manual_linda_status/20261028/README.md); keine Funktionsänderung |
| Linda: Teilnehmer-, Zeit- und Videoabgleich | Feldlauf, 222 Startnummern; ausgewählte visuelle Diagnostik, keine globale Erkennungsgenauigkeit | [Datenmanifest](../artifacts/linda-reference-data-20261025.manifest.json), [Bildauswahl](../artifacts/linda-reference-20261025.selection.json). Ursprünglicher Bericht/Skripte/Labels im Paket `linda-auswertung/`; Videooriginale bleiben separat lokal. |
| Linda: Open-Source-Recherche | Quell-/Lizenzprüfung, kein Modellbenchmark | [BIB_OPEN_SOURCE_20261025.md](BIB_OPEN_SOURCE_20261025.md), [#39](https://github.com/richtertoralf/race-vision/issues/39), gemergter [PR #47](https://github.com/richtertoralf/race-vision/pull/47); Recherche bleibt Dachthema |
| Linda: erste Offline-Grundlage | Kausaler Replay gespeicherter OCR; keine neue Inferenz | [LINDA_OFFLINE_BENCHMARK.md](LINDA_OFFLINE_BENCHMARK.md), [#40](https://github.com/richtertoralf/race-vision/issues/40), gemergter [PR #49](https://github.com/richtertoralf/race-vision/pull/49); unabhängige visuelle Durchlaufreferenz weiterhin offen |
| Linda: verworfener exakter und zweiter Regelvergleich | Fünf Regeln, 80 gezielte Entwicklungsbelege; Tradeoffs/Regressionen erhalten | [Erster Versuch](LINDA_AGGREGATION_EXPERIMENT.md), [Vergleich](LINDA_AGGREGATION_COMPARISON.md), [#41](https://github.com/richtertoralf/race-vision/issues/41), offener [PR #50](https://github.com/richtertoralf/race-vision/pull/50); Berichte/Daten in Sicherungsstand, Code nur als [Quellsnapshot](../artifacts/experiment-code-snapshots-20261025.manifest.json), v3 unverändert |
| Linda: erste Flächenprüfung | Bestehender Localizer/Konturen, 21 vor Inferenz gesichtete Fälle, keine neue Modellfreigabe | [Bericht](LINDA_BIB_SURFACE_PROBE.md), [#42](https://github.com/richtertoralf/race-vision/issues/42), gemergter [PR #51](https://github.com/richtertoralf/race-vision/pull/51); [Rohvorschläge](../artifacts/linda-surface-probe-20261025-initial.manifest.json), [exakte Referenzpixel](../artifacts/linda-reference-images-20261025.manifest.json) |
| Linda: genehmigter Vergleich externer BIB-Detektoren | **Offline bewertet**, 50 Fälle/100 identische Crops; Runner aussichtsreichster Kandidat mit Gegenbefunden, keine Produktivfreigabe | [Bericht](LINDA_DETECTOR_COMPARISON_20261026.md), [PR #52](https://github.com/richtertoralf/race-vision/pull/52), [#42](https://github.com/richtertoralf/race-vision/issues/42), [Archiv](../artifacts/linda-detector-comparison-20261026.manifest.json); alte Vorbereitung `593c61b` bleibt zusätzlich erhalten |
| Linda: erste Personenzuordnungsprüfung | 27 Regionen /26 Frames, neue Offline-Rekonstruktion; Eindeutigkeit hilft bei Konkurrenz, Objektfilter verliert eine echte Fläche; keine Produktivfreigabe | [Bericht](LINDA_OWNERSHIP_PROBE_20261026.md), [#43](https://github.com/richtertoralf/race-vision/issues/43), [PR #55](https://github.com/richtertoralf/race-vision/pull/55), [Archiv](../artifacts/linda-ownership-probe-20261026.manifest.json) |

### Sicherungsgrad dieses Registers

Die Berichte der historischen Zeilen liegen in `main`; ihre Nutzdaten haben
unterschiedlichen Sicherungsumfang. Das [Audit](EXPERIMENT_AUDIT_20261025.md)
trennt vollständig hashgeprüfte Wiederherstellungen, nur nachgewiesenen
Remotezugriff, historische Restore-Receipts und rein lokale/missing Quellen.
Ein Registerlink auf ein Archiv oder offenes PR ist allein keine Aussage,
dass sämtliche Originalquellen extern gesichert oder alle Läufe erneut
reproduziert wurden. Erforderliche Schritte stehen in [#53](https://github.com/richtertoralf/race-vision/issues/53).

## Nachvollziehbarkeit der Zwischenstände

- Ein Messbericht beschreibt seinen damaligen Versuchsstand. Dessen Zahlen,
  Kriterien, abgebrochene Läufe und negative Befunde bleiben erhalten.
  Datierten Nachtrag von einer ursprünglichen Vorabfestlegung unterscheiden.
- [LIVE_TEST_V2.md](LIVE_TEST_V2.md) beginnt mit dem Abschlussbericht;
  darunter bleibt das vollständige Vorbereitungs-/Änderungsprotokoll im
  aufklappbaren Abschnitt erhalten, einschließlich vorläufiger Teilprüfungen.
- Die alte E1-Archivfassung bleibt neben der ergänzten Fassung bestehen.
  Das v2-Archiv enthält einen Code-/Dokumentationssnapshot **vor dieser
  neuen Gesamteinordnung**, außerdem unveränderte API-/Laufdaten, GT,
  Vorläufe, Auswertung und einzeln prüfbare Dauerlaufpatches.
- v2: 480 Archivdateien nach Größe und SHA-256 geprüft; 24.333 Ereignisse
  ohne Cursor-/Sequenzverlust abgeglichen; neun native Videos mit 50 fps
  und Prüfsummen. Reproduktion/Ablage im [Abschlussbericht](LIVE_TEST_V2.md#videos-und-archiv).
  Quellaufnahmen, Gewichte und Videos bleiben externe Dateien mit Manifest;
  ein Rohdatenarchiv allein ersetzt diese externen Quellen nicht.
- Projektdateien unter `experiments/` sind teilweise lokale Arbeitsdaten;
  für eingefrorene Belege sind Archiv und Manifest maßgeblich. Der aktuelle
  lokale v2-Fortsetzungsstatus ist `experiments/live-v2/status.json`.
- **Keine 100-%-Forderung:** Trefferquote nur für lesbare Personen;
  unbekannte/verdeckt getragene BIB nicht als negative Erkennung werten.
  Unklare Wahrheit separat ausweisen. `?49` darf bekannte Stellen belegen,
  darf aber weder eine fehlende Ziffer erraten noch `49` als vollständige
  richtige Lesung bestätigen.

## Nächste fachliche Schritte

1. **Bildauswahl an der Linie reparieren und gezielt prüfen:** Gepufferte
   brauchbare Bilder bei einzelnen Boxausreißern/überprungenem Korridor
   nicht verlieren. Im v2-Median nur neun Versuche je Querungstrack, maximal
   elf; die konfigurierte Mindestlücke 1/3 s ergibt bei rund 4,1 Hz nicht
   automatisch drei Versuche/s. Die Triggerdiagnose steht im v2-Bericht.
2. **Nummernevidenz gegen Teillesungen prüfen:** Wiederholungen sind oft
   korrelierte Fehler. Eine richtige längere Nummer darf nicht leicht durch
   eine kürzere Folgelesung abgelöst werden. Kurze echte BIB bleiben gültig;
   keine pauschale Mindestziffernzahl. Relative BIB-Geometrie ist ein
   möglicher zusätzlicher Hinweis, bisher nicht implementiert/validiert.
3. **Gezielter neuer Vergleich mit Vorabplan:** Vorhandene eingefrorene GT
   für Entwicklung verwenden; ein zusätzlicher echter Holdout bleibt für
   Generalisierungsnachweis nötig. Ein-/zweistellige BIB blind ergänzen,
   wenn Regeln zu deren Behandlung belastbar beurteilt werden sollen.
   Breite neue Annotation erst nach technisch brauchbarer Variante.
4. **Eigene Validierung für Identität, Sichtbarkeit und Crossing:**
   Track-Brüche, Fremdzuordnung, erste wirkliche Lesbarkeit und anatomische
   Fußquerung brauchen passende menschliche Referenzen. Consumer-Integration
   folgt auf brauchbare Erkennung; sie behebt diese Fehler nicht.

**Hypothesen, keine zugesagten Verbesserungen:** robustere Auswahl,
Teillesungsbehandlung, relative BIB-Größe, ONNX/int8 oder andere
Threadaufteilung müssen einzeln gemessen werden. Localizer-Vorfilter und
Fehlversuchspausen haben in den bisherigen konkreten Versuchen verloren;
deren Befunde werden durch den erfolgreichen technischen v2-Lauf nicht
aufgehoben. Bewegte Kameras bleiben ein eigenes, unvalidiertes Thema.
