# Race Vision – Dokumentationsübersicht

Jedes Thema hat genau einen primären Ort. Dort steht die vollständige
Information; andere Dokumente ordnen kurz ein und verlinken hierher bzw.
dorthin. Maßgeblich für implementiertes Verhalten sind Code, Tests und
Konfiguration – widerspricht ein Dokument ihnen, wird das Dokument korrigiert.

## Einstieg

| Thema | Primärer Ort |
|---|---|
| Field Baseline 0.1.3: Einsatzfreigabe, vorab festgelegter Vergleich, Messergebnisse und historischer STOPP | [FIELD_BASELINE_0_1_3.md](FIELD_BASELINE_0_1_3.md) |
| Feldtest Mittweida 07.11.2026: Vorbereitung, Aufbau, Testkonfiguration, Aufzeichnung, manuelle Referenz und Vergleich mit Linda | [FELDTEST_MITTWEIDA_20261107.md](FELDTEST_MITTWEIDA_20261107.md) |
| Feldtestdaten Linda und Mittweida: LFS-Archive, Videoquellenliste, Zeitbezug, Wiederherstellung auf anderen Rechnern | [FELDTESTDATEN.md](FELDTESTDATEN.md) |
| Verbindliches Zielbild: situationsabhängige Bildsicherung, asynchrone BIB-Auswertung, Qualitäts- und CPU-Abnahme; Zielwerte von gemessener Fähigkeit getrennt | [RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md) |
| Manuelle Linda-Abnahme 28.10.: aktueller Dienst, Teilnummernkonflikte, positive Belege und gezielte Stabilisierung | [Bestandsaufnahme 29.10.2026](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md) |
| Monitor: vier Bedienzustände, Erfassungsbereiche und Testlauf-Vergleich (`/testlauf`); Begriffe in Monitor und Review | [CAPTURE_REGIONS.md](CAPTURE_REGIONS.md) |
| Historische Konzeptprüfung: gemeinsame Live-/Datei-GUI und Erfassungspause | [Konsistenzprüfung](../review/unified_gui_review/20261027/REVIEW.md) |
| Einheitliche Datei-/RTSP-Erfassung, automatische Overlays, Pause und Betriebsmodi (lokal implementiert) | [Implementierung und Nachweise](../review/unified_gui_implementation/20261027/REPORT.md) |
| Projekteinstieg, Verantwortung, Verarbeitungsebenen, aktueller Stand, Quickstart | [README.md](../README.md) |
| Kurze Bedienungsanleitung: Einrichtung, Rohvideo, Monitor am Wettkampftag, Datensicherung, Wiederanlauf | [BEDIENUNG.md](BEDIENUNG.md) |
| Datierte Gesamtbewertung, Entwicklung der Befunde, vollständiges Untersuchungsregister mit Messmodi/Archiven, nächste fachliche Schritte | [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md) |
| Belegte Einsatzfälle, Capability Matrix, Betriebsgrenzen und Produktprioritäten, Stand 2026-10-07 | [RACE_VISION_CAPABILITY_MATRIX.md](RACE_VISION_CAPABILITY_MATRIX.md) |
| Historische Bestandsbewertung vor Livetest v2, Zeitstand 2026-10-04, übernommener Originalbericht | [BEWERTUNG_2026_10_04.md](BEWERTUNG_2026_10_04.md) |
| Frühere README-Zusammenfassungen: Versionsstände 0.1.3/0.1.4/Linda, Bewertung 2026-10-06, historische Untersuchungen | [BISHERIGE_BEWERTUNGEN.md](BISHERIGE_BEWERTUNGEN.md) |
| Arbeitsregeln für Coding-Agenten | [AGENTS.md](../AGENTS.md) (`CLAUDE.md` verweist nur darauf) |
| Verbindliche Sicherung und Wiederverwendung von Untersuchungen, auch Fehlversuchen und offenen PRs | [EXPERIMENT_POLICY.md](EXPERIMENT_POLICY.md) |
| Datiertes Sicherungsaudit: main/PR/lokal, tatsächliche LFS-/Restore-Nachweise und offene Datenlücken | [EXPERIMENT_AUDIT_20261025.md](EXPERIMENT_AUDIT_20261025.md) |

## Verarbeitung und Verträge

| Thema | Primärer Ort |
|---|---|
| Datenfluss, Stufen und Zuständigkeiten, Medienzeit, Quelle/Lauf, Felder und Zahlenwerte, geplanter Beobachtungsvertrag, Architekturprüfung und Lücken | [PIPELINE.md](PIPELINE.md) |
| Track Lifecycle: Zustände, Bestätigungsregel, zeitliche Semantik, Track-Zusammenfassung und Beobachtungsdateien | [TRACK_LIFECYCLE.md](TRACK_LIFECYCLE.md) |
| M3 BIB-Kandidaten: Auswahl, Bewertung, Crop-Herkunft, Größenleiter, M3-Ausgabe, M3-Evaluation mit Labels | [BIB_CANDIDATES.md](BIB_CANDIDATES.md) |
| BIB Localization: Smoke-Test, Training und Evaluation von `feasibility_v1`, Stand der Einbindung | [BIB_LOCALIZATION.md](BIB_LOCALIZATION.md) |
| BIB-Architektur: Extraktion, Zuordnung, Track-Evidenz, Szenen, gesicherte Momente und Scheduler; Ergebnistypen, Zeitachsen, Ausgänge, Herkunft, austauschbare Adapter, Ausgabe `bib_tracks` | [BIB_EVIDENCE.md](BIB_EVIDENCE.md) |
| Linda: vorhandenen BIB-Localizer und Konturen auf gesichteten Flächen/Negativquellen prüfen (#42) | [LINDA_BIB_SURFACE_PROBE.md](LINDA_BIB_SURFACE_PROBE.md) |
| Live Pipeline v1: Livedienst, Threads, Zeitmodell live, Überlast und Wiederanlauf, Telemetrie, Browsermonitor, Monitoring-Stream, Laufdaten, erster Livebetrieb | [LIVE.md](LIVE.md) |
| Livetest v1: Aufbau zum Nachstellen, Messungen, Verlustzerlegung, Ratenversuch, Leistung je Stufe, Fehlertests | [LIVE_TEST_V1.md](LIVE_TEST_V1.md) |
| Livetest v2: Abschlussauswertung auf der Zielhardware, echte Livezeiten, blinde Ground Truth | [LIVE_TEST_V2.md](LIVE_TEST_V2.md) |
| Skilanglauf-Startvideo: abgeschlossener OCR-Versuch, Betreiberprüfung und Archive; keine Track-Bewertung | [SKI_START_TEST_V1.md](SKI_START_TEST_V1.md) |
| Biathlon-Programmstream: abgeschlossener Versuch mit Kameraschnitten, Grafikmasken und mehreren Nummernpositionen | [BIATHLON_LIVE_V1.md](BIATHLON_LIVE_V1.md) |
| Biathlon P2: vollständige Abschlussforensik in K, frühere Zwischenanalyse und Abschnitt 23 erhalten | [BIATHLON_FORENSIK_P2_20261006.md](BIATHLON_FORENSIK_P2_20261006.md) |
| Speicherforensik, Archivprüfung und sicherer Bereinigungsplan ohne Löschung | [SPEICHERPLAN_20261007.md](SPEICHERPLAN_20261007.md) |
| REST-API v1: Endpunkte, Ereignisse, Cursor, Consumer-Vorgehen, Identitäten, Zeitachsen, Stabilität | [API.md](API.md) |
| Installation, Upgrade, Deinstallation, `race-vision.yml`, Kommando `race-vision`, MediaMTX und LPE | [INSTALLATION.md](INSTALLATION.md) |

## Ground Truth, Datensätze und Evaluation

| Thema | Primärer Ort |
|---|---|
| Menschliche Track-Urteile (Track Review): Labels, Datenformat, Auswertung | [GROUND_TRUTH_REVIEW.md](GROUND_TRUTH_REVIEW.md) |
| BIB-Box-Annotation (`/annotate`, Annotationssätze und Schema), Validierung, Deduplizierung, Split, COCO-Export, Datensatzzahlen, Archiv, `holdout-v1-bibs` | [BIB_DATASET.md](BIB_DATASET.md) |
| Bewertung von Localizer-Modellen: Rolle der Datensätze, Trennung dev/test, Zuordnung Zielperson/andere Person, Kennzahlen, Testbuch | [BIB_EVALUATION.md](BIB_EVALUATION.md) |
| Kausaler Linda-Replay, Quellenmanifest und Referenzgrenzen (#40) | [LINDA_OFFLINE_BENCHMARK.md](LINDA_OFFLINE_BENCHMARK.md) |
| Baseline `feasibility_v1` gegen `holdout-v1-bibs` (dev): Zahlen, Fehlerbilder, korrigierte Annahmen | [BIB_BASELINE_V1.md](BIB_BASELINE_V1.md) |
| OCR-Architekturversuch (docTR) und Zielbild der Stufen Lokalisieren → Zuordnen → Lesen → Track-Entscheidung | [OCR_PROBE_V1.md](OCR_PROBE_V1.md) |
| End-to-End-Lauf Crosslauf v1: ganze Szene, Late Binding, Time Machine, Zieleinläufe als Population, Ursachen, Regeln v2/v3 | [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md) |
| Dichtere Abfrage im Nahbereich v1: Planungsstrategien für Extraktionsversuche, Aufrufe gegen Nutzen, Lastsimulation | [DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md) |
| Überlast im Livebetrieb v1: Ursache der wachsenden Warteschlange, Lesbarkeit nach Personengröße, Planung nach Aussicht, Messung | [OVERLOAD_V1.md](OVERLOAD_V1.md) |
| Track-Entscheidung v1: eine Nummer je Track aus OCR-Lesungen, Filter gegen Einblendungen (Offline-Versuch) | [TRACK_DECISION_V1.md](TRACK_DECISION_V1.md) |
| Experiment E1 (mit Vorlauf E0): vorab festgelegter Test schneller Leser + strengere Bestätigung gegen 0.1.2, blinde Ground Truth, Kriterien, Ergebnis, Archiv | [E1_V1.md](E1_V1.md) |
| Relevanz und OCR-Last v1: für wen gelesen wird, Messung auf E1, Entscheidung BIB statt Rolle, Plan | [RELEVANCE_V1.md](RELEVANCE_V1.md) |
| Holdout-Test `holdout_v1`, Holdout-Review, Befunde, Beobachtungsgelegenheiten je Track, eingefrorener Stand | [HOLDOUT_V1.md](HOLDOUT_V1.md) |
| Temporale BIB-Studie v1: Design, vorab festgelegte Kennzahlen, Ergebnisse | [TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md) |
| Messwerte: Stufenkosten, Durchsatz gegenüber konfigurierter Rate, historische Baseline | [BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md) |

## Werkzeuge und Entwicklung

| Thema | Primärer Ort |
|---|---|
| Review-Anwendung: Start, Optionen, Seiten, Tastatur, Ablage der Urteile | [review/README.md](../review/README.md) |
| Entwicklungsumgebung, Datenablage, Git LFS, Tests | [DEVELOPMENT.md](DEVELOPMENT.md) |
| Drittmodelle, Abhängigkeiten und Lizenzen | [THIRD_PARTY.md](../THIRD_PARTY.md) |

## Offene Themen außerhalb der Dokumentation

Geplante Arbeiten und Studien werden als GitHub-Issues geführt, etwa bewegte
Kameras ([#1](https://github.com/richtertoralf/race-vision/issues/1)),
Holdout v2 ([#4](https://github.com/richtertoralf/race-vision/issues/4)) und
die temporale BIB-Studie ([#5](https://github.com/richtertoralf/race-vision/issues/5);
erste Ergebnisse in [TEMPORAL_BIB_V1.md](TEMPORAL_BIB_V1.md) und
[DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md)).
Ein Issue beschreibt eine Aufgabe, keinen implementierten Stand.

## Linda-Folgearbeiten

| Thema | Primärer Ort |
|---|---|
| Open-Source-Vergleich, praxisbezogene Lizenzkategorien, erste Empfehlung und erneute Recherche (#39) | [BIB_OPEN_SOURCE_20261025.md](BIB_OPEN_SOURCE_20261025.md) |
| Isolierter Linda-Detektorvergleich: identische Crops, Nicht-BIB-Fehler, CPU/RSS und Empfehlung (#42) | [LINDA_DETECTOR_COMPARISON_20261026.md](LINDA_DETECTOR_COMPARISON_20261026.md) |
| Linda: erste isolierte Personenzuordnungsprüfung, Objektbeleg und Mehrdeutigkeit (#43) | [LINDA_OWNERSHIP_PROBE_20261026.md](LINDA_OWNERSHIP_PROBE_20261026.md) |

- [GUI-Abschluss und vorhandene Linda-Ergebnisse, 28.10.2026](GUI_LINDA_ABSCHLUSS_20261028.md): Konsolidierung, Regression und begrenzte Bestandsbewertung.

Issue65: [Prüfnachweis der Bedienvereinfachung](../review/monitor_issue65/20261030/REPORT.md); primäre Bedienanleitung weiterhin [CAPTURE_REGIONS.md](CAPTURE_REGIONS.md).
