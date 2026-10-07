# Field Baseline 0.1.3 – Integrationsprüfung und Einsatzfreigabe

Aktueller Freigabestand: **GO für beobachtenden Betrieb**, siehe die datierte
[Produktentscheidung](#produktfreigabe-für-beobachtenden-betrieb-2026-10-07-nach-dem-stopp).
Der ursprüngliche Vergleichsplan, Befund und STOPP bleiben darunter erhalten.

## Vorab festgelegt (2026-10-07)

Status: Kandidat, nicht veröffentlicht oder installiert. Einziger Unterschied
im Erkennungspfad gegenüber dem normalen Dienst ist der Leser einschließlich
Rumpfcrop: db_mobilenet_v3_large@384 + PARSeq, x 0,05–0,95 und y 0,15–0,85
relativ zur Personbox. RT-DETRv2 R18vd@640, ByteTrack, v3, CapturePolicy und
Produktivscheduler bleiben gleich. Kein P2-/FinishWindow-Code im Runtime-Pfad.

Vergleich: alter Normaldienst (DoctrSpotter db_resnet50 + PARSeq auf bisherigem
Personcrop) gegen neuen Normaldienst (FastDoctrSpotter). Je Quelle zuerst alt,
dann neu; keine Nachjustierung von Capture, Scheduler oder Aggregation.

Vorhandene Quellen, Auswahl nach Verfügbarkeit menschlicher Referenzen bzw.
bereits forensisch untersuchtem Kamerabereich, vor Kenntnis neuer Ergebnisse:

- Crosslauf: native `source_0009.mkv` aus Live-v2, Quell-PTS 2710–2890 s,
  180 s. Eingefrorene menschliche Annotation vom 05.10. als begrenzte Referenz.
- Biathlon P2: native `source_0022.mkv`, Quell-PTS 5292–5412 s, 120 s;
  Schießstandabschnitt 23 (P2-Zeit ungefähr Quell-PTS minus 982,55 s).
  Keine vollständige Ground Truth; plausible Ausgaben sind keine richtigen
  Nummern. Detektionsgrenzen liegender Personen werden nicht verändert.

Zeitlich getakteter Replay in Originalauflösung/-bildrate mit dem normalen
LiveService und dessen Einplatz-Frameübergabe. Nur die Testquelle taktet native
Frames in Echtzeit; Tracking/Capture/Worker/Scheduler sind Produktivcode.
Analyse threads=0, max_rate_hz=10, keine Szene/Zone, Monitoring für den
Leistungsvergleich aus; separat kurzer echter RTSP-/API-/Publish-Smoke.
Modelle werden vor Laufbeginn geladen; erste 10 s werden bei Leistungswerten
als Warmlauf ausgeschlossen. Kein künstliches Abarbeiten der Queue nach Ende.

Messwerte: analysierte Bilder/s und Bildlücken, tatsächliche Job-Servicezeit,
Queue-Zeitreihe/Maximum/Alter, ausgeführte Attempts, verwertbare Readings,
plausible Nummern und Referenzzuordnung. Referenzen werden ausschließlich über
Quellzeit und Personbox zugeordnet, nicht über Nummern: nächstes analysiertes
Bild innerhalb 0,75 s, IoU mindestens 0,35; mehrdeutige/fehlende Zuordnung
separat. Nur eindeutige vollständige menschliche Nummern bewerten; partielle
und alternative Annotationen nicht als exakte Wahrheit behandeln. Ungematchte
plausible Ausgaben sind unverifiziert, nicht automatisch falsch.

GO: merkliche Laufzeitverbesserung (Ziel mindestens 20 % geringere mediane
OCR-Zeit oder 20 % höhere Analyse-fps), keine klare Verschlechterung eindeutig
zugeordneter Qualitätsreferenzen, keine schlechtere Queue-Stabilität und keine
neue offensichtliche Fehlklasse. Bei kleiner Referenzzahl wird jede zusätzliche
falsche plausible Ausgabe einzeln untersucht, nicht durch eine Gesamtquote
verdeckt. Unklare relevante Verschlechterung bedeutet STOPP vor Veröffentlichung.
Keine aus diesen kurzen Ausschnitten abgeleitete globale Recall-Behauptung.

## Umsetzung und Ergebnisse vor der Produktfreigabe

**STOPP vor Veröffentlichung, Stand 2026-10-07.** Der schnelle Leser ist als
lokaler Kandidat integriert und geprüft, aber die Qualitätsschranke ist nicht
eindeutig grün. Keine Versionserhöhung, kein Commit/Push/PR/Merge, keine
Installation/Aktivierung und kein Reboot. Dies ist kein veröffentlichtes 0.1.3.

### Architektur (gesichtet)

`racevision/doctr_reader.py` enthält `FastDoctrSpotter` als kleine Erweiterung
des bestehenden `DoctrSpotter`, einschließlich produktivem `torso_query`.
`live.build_extractor("doctr")` erzeugt im Kandidaten ausschließlich diesen
Leser. Der bisherige Grundleser bleibt für Vergleich und vorhandene
Versuchswerkzeuge verfügbar; kein paralleler OCR-Worker und kein Import aus
`review/` im Runtime-Pfad. Producer: `doctr_v7`, Version `field_v1`, vollständige
384-/Crop-Einstellungen in den Attempts.

Geometrie, Rundung und Koordinaten stimmen in 100 Vergleichen mit der bisherigen
V7-Funktion überein. Drei neue Tests prüfen Modellwahl/384, Crop-Clipping,
leere Ausschnitte, Pixelbesitz und Evidenzkoordinaten im Originalbild.
Prüfsummen vergleichen Detektor, Trackingmodule, Pipeline, Capture/MomentStore,
Scheduler, Flow, Attribution und Aggregation mit HEAD `18db6cb`: unverändert.
Die bereits vorbereiteten Profil-/Monitoränderungen bleiben im Arbeitsbaum.

### Leistungsvergleich (gemessen)

Je Quelle ein alter und ein neuer Durchgang, keine Langzeit-/Driftprüfung.
FPS und Queue nach 10 s Warmlauf; Attempts/Readings über den gesamten Ausschnitt.
Servicezeiten nur tatsächlich ausgeführter Jobs nach Warmlauf. Readings sind
technisch verwertbare Ziffernlesungen, keine richtigen Nummern.

| Quelle / Leser | Analyse-fps | OCR-Service Median / Maximum, s | Queue Median / Maximum | ältestes Bild Median / Maximum, s | Attempts | Readings | jemals plausible technische Tracks |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cross alt | 2,49 | 2,455 / 2,713 | 52 / 67 | 58,96 / 62,30 | 73 | 31 | 6 |
| Cross V7 | 3,26 | 0,125 / 0,479 | 0 / 5 | 0 / 2,28 | 822 | 165 | 29 |
| Biathlon alt | 2,05 | 2,742 / 3,628 | 97 / 120 | 59,24 / 62,50 | 44 | 19 | 1 |
| Biathlon V7 | 2,57 | 0,130 / 0,651 | 1 / 12 | 0,48 / 18,00 | 583 | 54 | 6 |

Analyse-fps verbessern sich um 30,9 % beziehungsweise 25,2 %. Keine Bildlücke
über 1,5 s in den ausgewerteten Leistungsfenstern. Queue und Laufzeit sind
klar besser. Im Biathlon bleibt zeitweilig Follow-up-Arbeit liegen; eine kleine
Queue bedeutet nicht automatisch, dass jeder Auftrag innerhalb 15 s startet.
Technische Tracks: Cross 133/134, Biathlon 170/183 (alt/V7), keine Teilnehmerzahl.
Abschluss jeweils `end of replay`, kein Absturz oder Extractorfehler.

### Qualitätsreferenz und STOPP (gemessen / abgeleitet)

Im vorab gewählten Crossfenster liegen 13 eindeutige vollständige menschliche
Nummern. Alle 13 sind bei beiden Varianten rein geometrisch zugeordnet.
Alt: drei richtige plausible Referenzen, keine falsche plausible Ausgabe in
dieser Teilmenge. V7: alle 13 richtig plausibel, **eine Referenz mit zusätzlicher
falscher plausibler Ausgabe**. Korrekt und falsch sind bewusst nicht disjunkt.
Ungeprüfte Ausgaben außerhalb dieser Referenzteilmenge sind keine Fehlerquote.

Konkreter Fall: menschliche Referenz `r/person_034.jpg`, **507**, V7-Track T224.
Drei Referenzbilder passen mit IoU 0,794 / 0,968 / 0,544 auf denselben Track.

| Quell-/Wissenszeit, s | tatsächlich bekannter Zustand |
|---:|---|
| 2835,32 | `107`, unresolved; eine Lesung 0,8353 aus Bild 2834,58 |
| 2836,00 | `107`, plausible; zusätzliche Teillesung `07` mit 0,9982 aus Bild 2834,90 |
| 2836,48 | `507`, unresolved; erste vollständige richtige Lesung aus Bild 2836,06 |
| 2837,08 | `507`, plausible; zweite richtige Lesung aus Bild 2836,62 |

Falsch grün für 0,48 s; richtig grün 1,08 s nach der falschen Freigabe.
`107` wurde **nicht zweimal vollständig** gelesen: v3 zählt die kompatible
Teillesung `07` als Unterstützung. Die schnellere Pipeline erreicht diese
frühen kleinen Ausschnitte; die unveränderte v3-Regel gibt sie zu früh frei.
Der alte Leser liefert für diese Referenz keine plausible Nummer. Spätere
Korrektur beseitigt eine bereits abrufbare falsche Live-Ausgabe nicht.

**Abgeleitet:** V7 ist deutlich schneller und verbessert die richtigen
Referenzausgaben stark. Der Versuch beweist nicht, dass V7 allgemein schlechter
liest oder statistisch erheblich mehr Fehler erzeugt. Die zusätzliche falsche
Freigabe in nur 13 Referenzen lässt die geforderte Qualitätsfreigabe aber nicht
eindeutig zu; nach der vorab festgelegten konservativen Schranke wird deshalb
nicht veröffentlicht. Die Fehlerart war in früheren v3-Untersuchungen bekannt
([Live-v2](LIVE_TEST_V2.md)); hier ist sie in der ausdrücklich neuen Kombination
mit normaler CapturePolicy und normalem Scheduler erneut konkret nachgewiesen.
Keine nachträgliche Änderung dieser Regeln, keine Übernahme von exact2/exact3.

Biathlon hat für diesen Ausschnitt keine vollständige menschliche Referenz.
Die 1/6 plausiblen Tracks sind **nicht** als richtige Athleten-BIBs bewertet.
Der Schießstandausschnitt reicht auch nicht zur Qualitätsfreigabe für Start
oder Ziel. Keine selbst erzeugte Ground Truth, keine neuen globalen Quoten.

### Tests und echter RTSP-Smoke (gemessen)

291 Tests bestanden: vollständige dokumentierte Kernsuite einschließlich
Field-, Monitor-, neuem Reader- und Installations-/Upgrade-/Rollback-Tests.
Nur im Testlauf wurde der dokumentierte Host-Sonderfall
`live_check._service_account -> None` gemockt; der produktive Rechtecheck ist
unverändert. Die drei neuen Reader-Tests zusätzlich separat bestanden.
`git diff --check` bestanden. Keine neue Abhängigkeit.

Erster Smoke mit vorhandener Betreiberquelle `finish-live`: MediaMTX 404,
API blieb erreichbar, automatische Wiederholungen 8/16/30 s beobachtet,
SIGTERM und Exit 0. Kein tatsächlicher Publish mangels Quellbild.

Zweiter Smoke mit kurzem nativen Cross-Replay auf eigenem RTSP-Pfad:
Run `20261007T145656-8a0df4`, 26,64 s einschließlich Start/Stop; API-Port 8793,
Publish `racevision-v7-field-smoke`, 28 analysierte und 97 publizierte Bilder,
keine Monitor-Drops/Restarts. MediaMTX-Pfad tatsächlich ready; ffprobe
bestätigt 960×540 @10 fps. Status, Tracks, BIBs und Events erfolgreich abgefragt.
SIGTERM und Exit 0; nur die eigenen Testprozesse beendet. Normal-/Detailbilder
sind Renderings desselben tatsächlich analysierten Frames mit dessen echten
Trackdaten, kein Qualitätsnachweis. Keine native Videoaufzeichnung durch
Race Vision. Quellverlust mit anschließender Wiederkehr wurde nicht zusätzlich
getestet; der Release-/Deploymentpfad wird wegen STOPP nicht begonnen.

### Sicherung und Betriebsstand

Vergleichsrohdaten, vier Dienstlogs, Beobachtungen, Job-/Attempt-/Track-/Event-
und Telemetriedateien, Testprotokoll, Smoke/API/Publish-Nachweise, Quellverweise,
eingefrorene Referenzkopien und Code-/Diff-Snapshot liegen im lokalen Archiv
`artifacts/field-v7-regression-20261007.tar.gz` mit SHA-256-Manifest.
Keine privaten Rohvideos im Archiv; native Quellen separat per Hash referenziert.
Archiv nicht auf GitHub veröffentlicht. Bestehende P2-/Live-v2-Daten unverändert.

| Abschlussfrage | tatsächlicher Stand |
|---|---|
| GO/STOPP | STOPP vor Veröffentlichung; Qualität nicht eindeutig freigegeben |
| GitHub-Commit / neue Version | kein neuer; main zuletzt 18db6cb, weiterhin 0.1.2 |
| Fresh Install 0.1.3 aus GitHub | nicht ausgeführt: kein veröffentlichter Kandidat |
| installiert | 0.1.2, c08dde1; kein Upgrade |
| race-vision | disabled / inactive, unverändert |
| MediaMTX | enabled / active, unverändert |
| Produktions-API | 8780 antwortet nicht: Dienst inaktiv |
| Produktionsquelle | Betreiberkonfiguration finish-live; aktuell 404 |
| Produktionsmonitor | Konfiguration auto → finish-racevision; kein neuer Produktivpublish |
| Boot-Readiness für gewünschten 0.1.3-Stand | RED: nicht veröffentlicht/installiert/aktiviert |

Release-Scope wurde lokal inventarisiert. `review/live_v2_run.py`, P2-Werkzeuge,
Annotationsextraktionen, große Biathlonarchive und private Videos wurden nicht
staged oder committed. Auch keine fremden lokalen Änderungen zurückgesetzt.
Zusätzliche Betriebshürde bei künftig freigegebenem Upgrade: `sudo -n` verlangt
interaktive Authentifizierung. Es wurde keine Root-Installation versucht.

Damals nächster Entscheidungspunkt: entweder diesen ausdrücklich dokumentierten kurzen
Fehlalarm für die **beobachtende** Baseline bewusst akzeptieren und die
Freigabeschranke entsprechend neu beauftragen, oder einen getrennten Auftrag
zur frühen falschen Plausibilität stellen. Keine solche Änderung im Test,
keine stillschweigende Anpassung von v3, Capture oder Scheduler.


## Produktfreigabe für beobachtenden Betrieb (2026-10-07, nach dem STOPP)

**GO durch ausdrückliche Betreiberentscheidung.** Die konservative
Qualitäts-STOPP-Schranke wurde nach Kenntnis des belegten 107 → 507-Falls
für den **beobachtenden** Field-Baseline-Betrieb aufgehoben. Die obigen
Messwerte, der damalige STOPP und das unveränderte Rohdatenarchiv bleiben
historisch erhalten. Es wurde keine Qualitätsregel nachträglich angepasst.

Version **0.1.3 Field Baseline** verwendet FastDoctrSpotter
(db_mobilenet_v3_large@384 + PARSeq; Rumpfcrop x 0,05–0,95, y 0,15–0,85),
den normalen RT-DETRv2 R18vd@640, ByteTrack, v3, normale CapturePolicy und
normalen Produktivscheduler. Kein P2-/FinishWindow-/BiathlonFlow,
keine Schnittresets oder neue ReID. Einzige Erkennungsänderung gegenüber
0.1.2 ist der Leser einschließlich seines Crops. Streamprofile, CLI-Auswahl,
transparenter Monitor und Status-Profilangaben ergänzen die Bedienung.

Freigabe umfasst Live-Beobachtung, Monitoring, lokale Analysedatensammlung,
API-Konsum und spätere Auswertung. Rohvideoaufzeichnung bleibt bei LPE/MediaMTX.
Keine Freigabe für ungeprüfte automatische Teilnehmeridentität, direkte
Ergebnisentscheidung oder automatische Korrektur von Zeitnehmerdaten.
LPE läuft unabhängig in der Cloud und darf die API-Werte derzeit nicht
ungeprüft als sichere Teilnehmeridentität übernehmen.

`plausible` ist technische Aggregation, keine Ground Truth. Bei schnellen
oder partiellen Lesungen kann v3 eine falsche plausible Nummer ausgeben und
später korrigieren. Beispiel 507 → vorübergehend 107 → 507: bewusst akzeptiert
für diese Einsatzgrenze, keine globale Fehlerrate daraus abgeleitet.
Lifecycle `confirmed` bestätigt weiterhin ausschließlich den Track.

Die technischen Veröffentlichungsschranken bleiben bestehen: erneut
Kern-/Reader-/Field-/Monitor-/Installations-/Upgrade-/Rollback-Tests,
Diff-Prüfung und kurzer RTSP-Smoke; danach Veröffentlichung über PR/Merge,
neuer ausschließlich aus GitHub erzeugter Checkout mit neuer venv und
frischen Modellcaches. Upgrade erst nach erfolgreicher Fresh-Install-Prüfung,
Betreiberdatei unverändert, kein Reboot. Der ältere Betriebsstand in der
Tabelle oben gehört zum ursprünglichen STOPP, nicht zum Deploymentnachweis.

Release-Nachweise werden separat datiert ergänzt; keine neuen Qualitätsläufe.


### Erneute technische Prüfung vor Veröffentlichung (2026-10-07)

**Gemessen:** Nach Versionserhöhung auf 0.1.3 erneut 291 Tests bestanden
(Kern, Reader, Field, Monitor, Installation/Upgrade/Rollback; dokumentierter
Servicekonto-Mock ausschließlich im Testsatz). `git diff --check` bestanden.
Keine Anpassung von Erkennungs-/Aggregations-/Schedulerregeln.

Kurzer RTSP-Replay-Smoke, Run `20261007T165100-c5a036`: Version 0.1.3,
26 analysierte und 87 publizierte Bilder, 26,65 s inklusive Start/Stop.
Status/Tracks/BIBs/Events erreichbar, MediaMTX-Pfad tatsächlich ready,
ffprobe 960×540 @10 fps, keine Monitor-Drops/Restarts, SIGTERM/Exit 0.
Eigene Replay-/Monitoring-Pfade und API-Port, Betreiberdatei unverändert.
Lokale Nachweise: `debug/release-0.1.3-20261007` (nicht im Release enthalten).
Dieser technische Smoke ist keine neue Qualitätsmessung.

Release-Scope: Runtime/Field und Produktdokumentation; historische Biathlon-
Forensik in separatem Dokumentationscommit. Keine P2-Runner/Flows,
`review/live_v2_run.py`, lokalen Annotationsextraktionen, Debug-/Replaydaten
oder privaten Rohvideos. Große Forensikarchive bleiben separat lokal.
Installation und Bootzustand müssen anschließend am freigegebenen GitHub-
Commit geprüft werden; der Smoke ersetzt keinen Dienst-/Rebootnachweis.
