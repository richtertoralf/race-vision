# Livetest v2 – Abschlussauswertung auf der Zielhardware

<!-- FINAL_V2_REPORT -->

**Stand 2026-10-06:** Qualitäts- und Integritätsauswertung abgeschlossen.
Drei vollständige Wiederholungszyklen ausgewertet; neun Videos und
Rohdatenarchiv mit Prüfsummen fertiggestellt und geprüft.
Alle Aussagen unten sind als **gemessen**, **gesichtet**, **abgeleitet** oder
**Hypothese** eingeordnet. Das historische Vorbereitungsprotokoll steht am Ende.

Gesamtbewertung und Einordnung gegenüber sämtlichen früheren Untersuchungen:
[ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md). Das unveränderte Archiv enthält
den Berichtssnapshot vor dieser redaktionellen Gesamteinordnung; Messwerte,
Vorabplan und historische Zwischenberichte wurden dadurch nicht geändert.

## Antwort auf die Kernfrage

**Abgeleitet aus echten Livemessungen:** Auf diesem Lenovo M75q Gen 5 mit
Ryzen 5 8500GE ist Detektion plus V7-Lesen technisch tragfähig. Rund 4,1
Analysebilder/s, median 0,14 s je OCR-Auftrag und typischerweise weniger als
zwei Sekunden bis zur richtigen plausiblen Nummer nach dem geometrischen
Zielübertritt sind auf dieser CPU gemessen, nicht aus Wiedergabezeiten
angenommen. Die räumlich und zeitlich begrenzte Auswahl verhindert den
früheren Dauerstau. Bessere Hardware ist für diesen technischen Nachweis
nicht erforderlich.

Die gegenwärtige Nummernentscheidung reicht für eine verlässliche automatische
Ausgabe noch nicht. `exact2` verringert in der Stichprobe falsche plausible
Nummern, verliert jedoch richtige Treffer und erreicht weiterhin 6,3 % falsche
unter den prüfbaren ausgegebenen Personen-/Nummerpaaren. Der vorab festgelegte
Qualitätsmaßstab ist in keiner Variante vollständig erfüllt. Die Richtung
CPU-Inferenz + Zielzone + wiederholte kurze Lesungen ist sinnvoll;
Bestätigung und Teillesungen sind der nächste Engpass.

## Was tatsächlich gelaufen ist

**Gemessen:** F_A1 (V7/v3), F_B (V7/exact2), F_A2 (V7/v3), jeweils rund
133 Minuten Livebetrieb, am 2026-10-05 von 16:15 bis 22:54 UTC. Pro Variante
wird ein vollständiger, bildlich verifizierter Wiederholungszyklus ausgewertet.
Warmlauf und erster angeschnittener Zyklus sind ausgeschlossen; über 60 s
Nachlauf sind in allen Fällen vorhanden. Medienzeit und run_id blieben über
die Wiederholungsgrenzen erhalten. Die installierte `race-vision.service`
und `/opt/race-vision` wurden nicht gestartet oder geändert. Arbeit nur im
lokalen Branch `test/live-v2`; während der Messung kein Commit, Push oder
Merge. Auf späteren Betreiberauftrag wird dieser Entwicklungsstand mit
Dokumentation und Archiv nach GitHub übernommen. Der installierte Dienst
bleibt davon unverändert.

Gemeinsame Auswahl: V7 `db_mobilenet_v3_large@384 + parseq`, Rumpfausschnitt
x=5–95 %, y=15–85 %, RT-DETRv2 R18 bei 640, CPU mit sechs Torch-Threads,
ein Leser, maximal 15 gestartete Aufträge je Track; Fußpunkt-Korridor und
Aufnahmefenster −3/+2 s zur Zielmattenquerung. Vorherige Bilder werden gepuffert;
OCR beginnt erst nach beobachteter Vorwärtsquerung. Die Wartezeit im Puffer
gehört zur gemessenen Wissenslatenz.

**Nicht gelaufen:** Die ursprünglich vorgesehene unveränderte 0.1.2-Basis
mit zwei vollständigen Wiederholungen. Der Betreiber ließ die unergiebigen
Vorläufe abbrechen und durch die Auswahlregeln ersetzen. Ebenso keine
ONNX-/int8-Variante, kein Eingang 480, keine alternative Threadaufteilung
und kein relativer Mindestgrößenfilter für BIB. Daher kein sauberer
vollständiger Qualitätsvergleich gegen unverändertes 0.1.2.

Der Monitor wurde beim regulären Start von F_B erweitert. F_A1 verwendet
noch den alten Renderer, F_B und F_A2 denselben neuen Renderer. Zusätzlicher
Zeichenaufwand ist ein möglicher Ressourcen-Einfluss; Tracking, Auswahl,
Leser und Aggregation wurden dadurch nicht verändert.

## Quelle, Wiederholungsdauer und Zeitgrenzen

**Gemessen:** Der empfangene OBS/MediaMTX-Stream `finish-live` hat 1280×720
bei 50 fps. Die Originaldatei des Betreibers lag nicht vor. Referenz ist die
per Stream-Copy gesicherte Aufnahme, keine Behauptung einer byteidentischen
OBS-Datei oder ungeprüfter nativer OBS-Einstellungen.

80 Vergleichssegmente enthalten 1.196.290 Video-Pakete. Ihre sortierten
Präsentationszeitstempel laufen durchgehend in Schritten von 20 ms; keine
Lücken oder Duplikate. Die Wiederholungsdauer wurde anhand bewegter Bildinhalte
in jedem Lauf unabhängig geprüft; statische/mehrdeutige Treffer verworfen.
Robuster Wert **3890,480006 s ≈ 1:04:50,48**, aus mehr als zehn über mindestens
1000 s verteilten Bildpaaren je Lauf. Abweichungen einzelner Paare durch
Analyseabtastung und Stream-Jitter sind in `loop_verification.json` erhalten.
Dies ist keine Mikrosekunden-genaue Vermessung der OBS-Datei.

Ein wiederkehrendes bewegtes Bild bei Referenzzeit 115,153789 s in
`A1_attempt02` definiert den gemeinsamen Zyklusanker. Er muss nicht dem
Dateianfang entsprechen: Ein vollständiger Wiederholungszyklus enthält
alle Quellabschnitte. Ankerwahl und Zuordnung verwenden keine Nummern.

| Lauf | run_id | Zyklusbeginn (Medien-s) | Zyklusende (Medien-s) | verfügbarer Nachlauf |
|---|---|---:|---:|---:|
| F_A1 | `20261005T161549-f7afea` | 1018.285689 | 4908.765695 | 3053.8 s |
| F_B | `20261005T182844-52b3c0` | 824.286067 | 4714.766073 | 3248.9 s |
| F_A2 | `20261005T204139-92ff61` | 630.180100 | 4520.660106 | 3443.9 s |

**Abgeleitet:** Die Zuordnung zwischen gespeicherten Run-Bildern und
Stream-Aufnahme wurde zusätzlich durch dekodierte Bildfingerprints mit
Original-PTS geprüft: maximal rund 0,04 s Residuum. Phasenzuordnungen zur
älteren Annotationsreferenz sind gröber (bis etwa 0,56 s Streuung); für
präzise Zielzeitvalidierung reichen sie nicht.

## Ground Truth und Personenidentität

**Gemessen:** Betreiber hat 60 blinde Tafeln vollständig annotiert.
Eingefrorene Kopie `ground_truth_frozen_20261005T170939Z`, alle vier
Manifest-Prüfsummen bei der Endauswertung unverändert: 46 eindeutige
vollständige Nummern, eine Alternative, fünf Teilnummern, eine sichtbar
unlesbare BIB, sieben ohne sichtbare BIB. Keine vom Modell vorgeschlagenen
oder vom Agenten erfundenen Nummern. Keine Startliste bereitgestellt.

**Alle 46 eindeutigen Nummern sind dreistellig.** Ein- und zweistellige BIB
sind fachlich gültig, aber in dieser eindeutigen Referenzpopulation nicht
vertreten. Für sie lässt sich aus diesem Versuch keine Erkennungsquote
oder geeignete Mindestlängenregel ableiten.

Die zufällige Stichprobe stammt aus geometrischen Querungstracks zweier
Referenzintervalle, ab 150 px Personenhöhe, Seed 20261005. Keine vollständige
Zählung aller Personen des gesamten Videos. Rollen: 58 A, eine K, eine unklar.
Sämtliche sieben Fälle ohne sichtbare BIB sind aus dem Trefferquoten-Nenner
für lesbare Personen ausgeschlossen; verdeckte/seitlich getragene BIB sind
kein Erkennungsfehler, solange keine falsche Nummer ausgegeben wird.
Einzelansichten beweisen keine BIB-Abwesenheit während des ganzen Tracks.

Live-Zuordnung erfolgt vor Zugriff auf menschliche Nummern anhand Zeit und
Geometrie: ±0,8 s, IoU-/Zeitscore ≥0,5, Vorsprung ≥0,1 gegenüber anderem
Track, eindeutige Trackzuordnung. F_B hat eine unsichere Zuordnung (Person 049),
F_A2 zwei (013, 040); sie zählen konservativ als fehlende richtige Treffer.
Ihre möglichen Ausgaben sind nicht als richtig oder falsch bestätigt.
Die Zahlen falscher Ausgaben sind daher nur für geometrisch zugeordnete
Personen vollständig. Keine Zuordnung nach passender OCR-Nummer und keine
stille Absenkung der vorab verwendeten Schwellen.

## Richtige und falsche plausible Nummern

**Gemessen**, je vollständigem Zyklus. `plausible` bedeutet erfüllte
Modellregel, keine bestätigte Richtigkeit. „Im Bild“ endet an der letzten
Personenbeobachtung des zugeordneten Tracks; ohne manuell annotiertes
physisches Verlassen des Bildes ist dies ein Tracking-Proxy. Eine falsche
Ausgabe zählt auch dann, wenn kurz danach eine Korrektur folgt.

| Lauf | Regel | geometrisch zugeordnet | richtig im Bild | richtig bis Ende +15 s | richtig bis Ende +60 s | Personen mit falscher plausibler Nummer | falsche / prüfbare ausgegebene Paare |
|---|---|---:|---:|---:|---:|---:|---:|
| F_A1 | v3 | 60/60 | 33/46 | 34/46 (73.9%) | 34/46 | 5 | 5/39 (12.8%) |
| F_B | exact2 | 59/60 | 30/46 | 30/46 (65.2%) | 30/46 | 2 | 2/32 (6.3%) |
| F_A2 | v3 | 58/60 | 36/46 | 37/46 (80.4%) | 37/46 | 3 | 3/40 (7.5%) |

**Gemessen:** Auf sieben zugeordneten Fällen ohne sichtbare BIB gab es in
jeder Variante null plausible Ausgaben. Das ist ein Befund für diese sieben
Fälle, kein globaler Nachweis gegen Zuschauer-/Logo-Fehler.

Personen-/Nummerpaar = ein Track und eine ausgegebene Nummer, unabhängig
von wiederholten Ereignissen. F_A1: 41 Paare in der zugeordneten Stichprobe,
davon fünf falsch, 34 richtig und zwei nicht exakt prüfbar; F_B: 33 = zwei
falsch + 30 richtig + eins nicht prüfbar; F_A2: 42 = drei falsch + 37 richtig
+ zwei nicht prüfbar. Anteil bekannter falscher an **allen** Stichprobenpaaren
somit mindestens 12,2 % / 6,1 % / 7,1 %. Anteile ohne vollständige Nummernreferenz 4,9 % / 3,0 % /
4,8 %. **Globale Fehlerrate aller ausgegebenen Stream-Nummern: nicht bestimmbar**
mit dieser Stichprobe; nicht untersuchte Ausgaben bleiben unbewertet.

**Zusätzlich abgeleitet aus Teilannotation:** `?` bezeichnet genau eine
unsichere Ziffer. Auch ohne deren Wert ist `59` unvereinbar mit `?59`
(F_A1), und `18` mit `?18` (F_B/F_A2). Je Lauf somit ein weiteres sicher
falsches Paar unter den zuvor ohne vollständige Nummernreferenz aufgeführten
Ausgaben. Die vorab abgegrenzte Hauptauswertung der 46 vollständigen Nummern
oben bleibt unverändert. Einschließlich dieser Längenwidersprüche sind
mindestens **6/41 (14,6 %) / 3/33 (9,1 %) / 4/42 (9,5 %)** aller ausgegebenen
Stichprobenpaare falsch. F_A1/F_A2 enthalten daneben jeweils eine Ausgabe
bei sichtbar unlesbarer BIB, deren Richtigkeit unbekannt bleibt.
Die Zusatzprüfung steht getrennt in `supplement.json`; sie ergänzt keine
Ziffer und zählt kompatible Teilnummern nicht als bewiesene richtige Treffer.

**Gepoolt gemessen:** v3 über F_A1/F_A2: 69/92 richtige während Beobachtung,
71/92 bis +15 s und +60 s (77,2 %), acht Personenvorkommen mit falscher Nummer,
acht falsche unter 79 prüfbaren Paaren (10,1 %). Zwei Wiederholungen derselben
46 Quellpersonen, keine 92 unabhängigen Personen. exact2: 30/46 bis +15 s
(65,2 %), zwei falsche unter 32 prüfbaren Paaren (6,3 %).

**Abgeleitete Unsicherheit:** Wilson-95-%-Intervalle für die 15-s-Ausbeute
59,7–84,4 % / 50,8–77,3 % / 66,8–89,3 %; für falsche prüfbare Paare
5,6–26,7 % / 1,7–20,1 % / 2,6–19,9 %. Diese beschreiben nur die kleine
Stichprobe, keine Korrektur für Detektionsauswahl oder wiederholte Personen.
Der v3-Wiederholungsunterschied beträgt 6,5 Prozentpunkte und bleibt unter
der vorab genannten 10-Punkte-Driftgrenze. Exakte Reproduzierbarkeit ist
damit nicht bewiesen; Abtastphase und kurzfristige Verdeckung variieren.

**Gemessenes Fehlerbild:** exact2 gab `64` für annotierte `164` und `30`
für `530` plausibel aus. v3 unter anderem `53`→`153`, `56`→`156`,
`1221`→`122`; in der Wiederholung wurde `500` später durch `00` abgelöst.
**Abgeleitet:** Exakt wiederholte Teillesungen können die Zweifachregel
passieren; spätere Evidenz kann eine richtige Nummer verschlechtern.
**Hypothese:** bessere Rand-/Vollständigkeitsevidenz und Behandlung von
Teillesungen innerhalb eines Tracks können diese Fehler reduzieren.
Die Beispiele beweisen nicht die visuelle Ursache und rechtfertigen kein
pauschales Verbot kurzer gültiger Nummern.

## Diagnose fehlender Treffer

**Gemessen**, auf die lesbare Stichprobe beschränkt:

| Ursache im aufgezeichneten Evidenzpfad | F_A1 | F_B | F_A2 |
|---|---:|---:|---:|
| kein eigener gestarteter OCR-Versuch, keine zugeordneten Ziffern | 4 | 4 | 2 |
| versucht, keine zugeordneten Ziffern | 0 | 3 | 1 |
| Ziffern gelesen, niemals die vollständige richtige Nummer | 3 | 3 | 3 |
| vollständige richtige Nummer nur in einem Lesebild | 4 | 5 | 1 |
| vollständige richtige Nummer mehrfach, Regel dennoch ungelöst | 1 | 0 | 0 |
| geometrische Identität unsicher | 0 | 1 | 2 |

Dies sind Evidenz-Kategorien, keine vom Agenten erzeugte Sichtbarkeits-
Ground Truth. In F_A1 und F_B erhielten dieselben vier Referenzpersonen
(003, 028, 044, 054) keinen OCR-Versuch; in F_A2 noch 044 und 054.
Die Kern-API meldet für mehrere davon dennoch eine Linienquerung.
Der strengere Auswahlpfad lässt sie nicht automatisch als Leseauslöser zu.

**Aus gespeicherten Boxen abgeleitet:** Bei 003 fällt am relevanten
Übergang der obere Boxrand zeitweise unter den 1-%-Innenabstand. Bei 044
springt die untere Boxkante über die Linie bis außerhalb des Korridors;
bei 054 bis nahe an den unteren Bildrand. Bei 028 wird die Box vor einer
messbaren Querung stark verkürzt. Zwei aufeinanderfolgende vollständig
geeignete Boxen fehlen jeweils am Trigger. Deshalb werden bereits
gepufferte lesbare Momente teilweise gar nicht gelesen.

**Hypothese:** Die Kopplung zwischen Lesebild-Eignung und genau zwei
Crossing-Boxen ist zu empfindlich gegen einzelne Detektionsausreißer,
Verdeckung und Sprünge. Ein Sprung kann auch einen Identitätswechsel
anzeigen; aus Boxen allein ist die Ursache nicht bewiesen. Die vorhandenen
Puffer sollten in einem neuen Vergleich mit robuster, zeitlich begrenzter
Triggerbehandlung genutzt werden, ohne plötzlich fremde Nummern an einen
gewechselten Track zu hängen. Kein Vorschlag, Kopf-/Zuschaueraufträge
unbegrenzt wieder einzuschalten. Die tatsächliche Fußquerung muss separat
gegen eine menschliche Zeitreferenz geprüft werden.

## Wissenslatenz

**Gemessen bei erfolgreichen richtigen Ausgaben**, nicht bei den fehlenden
Treffern. Zielübertritt ist geometrisch abgeleitet aus Boxunterkante und
konfigurierter Linie. Es gibt keine menschlich eingefrorenen Fuß-Querungszeiten
oder offiziellen Transponderzeiten für diesen Vergleich.

| Lauf | nach geometrischem Übertritt: Median / p90 / Maximum | nach erster voll lesbar annotierter Stichprobenansicht: Median / p90 / Maximum |
|---|---:|---:|
| F_A1 | 0.80 / 1.36 / 1.67 s | 1.81 / 2.14 / 2.28 s |
| F_B | 0.80 / 1.12 / 1.28 s | 1.82 / 2.16 / 2.20 s |
| F_A2 | 0.86 / 1.36 / 1.91 s | 1.90 / 2.34 / 3.00 s |

Die Spalte zur Lesbarkeit ist ein **abgeleiteter Stichproben-Proxy**:
der erste vom Betreiber mit vollständiger Nummer markierte Ausschnitt, nicht
das erste tatsächlich lesbare Videobild. Teilweise negative Werte sind möglich,
wenn Race Vision die Nummer bereits vor der zuerst annotierten Ansicht wusste.
Eine exakte Latenz ab erster Video-Lesbarkeit bleibt ohne weitere menschliche
Zeitannotation offen; keine solche Ground Truth selbst erzeugt.

## Ressourcen, Warteschlange und Lesefenster

**Gemessen**, nur vollständiger Zyklus. CPU 100 % = ein logischer Kern;
Dienstwert enthält Detektion/OCR/Threads, FFmpeg läuft in eigenen Prozessen.

| Lauf | Ø Analyse-fps | Queue max: Tracks / Jobs | OCR Median / p90 (s) | Bildalter beim OCR-Start Median / max (s) | Ø Dienst-CPU | medianes Dienst-RSS |
|---|---:|---:|---:|---:|---:|---:|
| F_A1 | 4.125 | 3 / 12 | 0.137 / 0.216 | 1.52 / 7.36 | 630.6 % | 1055.4 MiB |
| F_B | 4.155 | 3 / 15 | 0.143 / 0.234 | 1.53 / 7.56 | 635.3 % | 1055.8 MiB |
| F_A2 | 4.113 | 3 / 18 | 0.145 / 0.236 | 1.58 / 7.48 | 632.6 % | 1048.8 MiB |

In jedem Zyklus null Abstände zwischen Analysebildern >1,5 s,
null verworfene Monitorbilder und null Monitor-Neustarts. Je zwei stabile
FFmpeg-Prozesse verbrauchten im Mittel rund 47 % und 9,4 % eines Kerns;
alle Prozess-IDs und Zeitreihen in `process_resources.csv`. Die separate
Stream-Copy war in allen Livevarianten vorhanden; Recorder und Kopierprozess
sind nicht Bestandteil des Dienst-RSS.

**Gemessen über jeweils rund 133 Minuten:** Zehn-Minuten-RSS-Mediane
F_A1 etwa 1039→1063 MiB, F_B 1036→1065 MiB, F_A2 1029→1053 MiB.
F_A1 erreicht zwischenzeitlich 1073 MiB und sinkt wieder. **Abgeleitet:**
kein starkes unbegrenztes Anwachsen im gemessenen Zeitraum; kleiner Anstieg
und Allokator-Hochwasser bleiben sichtbar. Kein Nachweis für einen
mehrtägigen ununterbrochenen Prozess, da die Varianten neu gestartet wurden.

**Gemessen:** 194 / 190 / 196 geeignete Querungstracks im Zyklus; median
neun, maximal elf gestartete Lesungen je Querungstrack. Alle Zeitpunkte
innerhalb −3/+2 s, keine Verletzung des 15er-Budgets. Erstes Lesebild im
Median bei ungefähr −2,7 s, letztes bei +1,1 s. Manche Boxen verlassen den
Korridor oder werden angeschnitten, bevor +2 s erreicht ist.

**Abgeleitet aus Code und Messung:** Die Regel mindestens 1/3 s seit dem
letzten ausgewählten Analysebild führt bei 4,1 Hz häufig zur Auswahl jedes
zweiten Bildes, also ungefähr 2,1 ausgewählten Bildern/s. Ein Maximum von
15 Versuchen wird nicht ausgeschöpft; drei tatsächlich gleichmäßig verteilte
Versuche/s sind nicht nachgewiesen. Eine Auswahl nach fortgeschriebenem
Sollraster wäre ein eigenständiger Folgeversuch, keine nachträgliche Änderung
der ausgewerteten Läufe.

## Integrität und Nachbearbeitung

**Gemessen:** 8236 / 8131 / 7966 Ereignisse in Laufdateien und API-Cursor-
Aufzeichnung inhaltlich Feld für Feld gleich, keine Sequenzlücken, kein Reset, in
allen Fällen `run_ended` enthalten. Zusammen 24.333 Ereignisse. Drei bzw.
vier frühe API-Verbindungsfehler während Start/Shutdown sind aufgezeichnet;
keiner im stabilen Bereich. Enddaten aus `api_shutdown.jsonl` schließen
Ereignisse ein, die nach dem letzten normalen Poll geschrieben wurden.

Rohantworten bleiben unverändert erhalten. Zusätzlich je vollständigem
Zyklus eigene JSONL-Ausschnitte bis +60 s, mit Wanduhrzeit, Run-Medienzeit
und ursprünglichen Payloads. Ausschneiden nach Empfangs-Livekante;
volle Vorhistorie im Archiv erhalten. Ereignispayloads an Grenzen werden
nicht verändert oder heimlich gekürzt. Laufdateien `events`, `jobs`,
`attempts`, `telemetry`, `tracks`, `tracks_final` vollständig enthalten.

Die beiden Dauerlaufkorrekturen (Ticker überlebt Ausnahmen;
Attributionshistorie nach Alter begrenzt und Capture-Zustand beim Vergessen
abgeräumt) sowie Tests sind im Code-Snapshot und Diff einzeln nachprüfbar.

## Monitor: implementierte Beobachtbarkeit

**Gesichtet und getestet:** Dauerhaft sichtbare Track-ID; kontrastreiche
Beschriftung bevorzugt innerhalb der Box, mit Umbruch/kompakter Darstellung
und Begrenzung auf das Videobild. Vorläufige Tracking-IDs bleiben kenntlich.
Vorhandene BIB-Zustände grau/rot/grün mit Kandidat bzw. plausiblem Leader;
„plausibel“ ist keine menschliche Wahrheitsbestätigung. Bestehende Daten zu
Track-Alter, OCR-Versuchen/Lesungen, stützenden Bildern, Evidenzwerten,
erster Lesung und erster plausibler Nummer werden weitergereicht. FPS,
Queue-Tracks/-Aufträge, Alter und Deadline-Abstände bleiben erhalten.
Abgeschlossene Tracks werden kurz im Kopfbereich angezeigt.

Vorhandene Linienquerung samt Zeitpunkt, Boxfußpunkt und tatsächlich
verwendetem Auswahlkorridor sind sichtbar. Das System hat **keine**
anatomischen Fuß-Keypoints, keinen verlässlichen Zustand „BIB verdeckt“
oder „BIB vorhanden, aber OCR leer“ und keine kalibrierte Wahrscheinlichkeit
für die Richtigkeit einer Nummer. Diese Zustände wurden nicht erfunden.
Ein Widerspruch zeigt sich in vorhandenen Kandidaten/Evidenzdaten; eine
menschlich validierte Konfliktklasse gibt es nicht. Vollständige OCR-Historie
liegt in Ereignissen, nicht als dauernde Textwand im Videobild.
Primäre Beschreibung: [LIVE.md](LIVE.md#monitoring-stream).

## Videos und Archiv

Videos außerhalb des Repositorys, lokales Beispielverzeichnis
`/home/tori/race-vision-live-v2/rendered_20261006/`: je F_A1/F_B/F_A2
`*_delay0.mp4`, `*_delay15.mp4`, `*_delay60.mp4`, mit eigenem SHA-256-Manifest.
**Gemessen und geprüft:** Alle neun fertigen MP4s mit 1280×720 und
vollständigen 50 fps, ohne fehlende oder doppelte PTS. F_A1 je 194.525
Bilder / 3890,50 s, F_B/F_A2 je 194.524 Bilder / 3890,48 s. Die geringe
Dauerdifferenz ergibt sich aus der Auswahl ganzer Quellbilder am Zyklusrand.
Gemeinsames `video_index.manifest.json` enthält SHA-256, Formatprüfung
und Hashes der verwendeten Ereignis-, Geometrie-, ASS- und Quellmanifestdateien.
Referenz ist die Stream-Aufnahme;
Audio entfällt. H.264-Ausgabe mit sichtbaren Overlays ist neu kodiert,
die externe Stream-Copy bleibt unverändert. Geometrie stammt ausschließlich
von gespeicherten Analysebildern; keine erneute Detektion oder OCR.

Wissensregel für jedes Bild: `known_at ≤ Run-Medienzeit + Verzögerung`.
Auch Geometrie wird erst nach ihrer Erfassung sichtbar; letzte vorhandene
Box maximal 1,5 s. ASS-Overlays werden in kurzen Zeitabschnitten gezeichnet,
Wissensgrenzen auf 10 ms **nach oben** gerundet, niemals vorgezogen.
Zeitzeile aktualisiert einmal pro Sekunde; exakte PTS-Zuordnung im Manifest.
`unresolved` rot, `plausible` grün, ohne Lesung grau; ID und Nummer bleiben
im sichtbaren Bild. Orange: virtuelle Linie/Boxfußpunkt, blau: tatsächlicher
Lesekorridor. Die Auflösung ist nicht mit 50-fps-Inferenz zu verwechseln.

Rohdatenarchiv: `artifacts/live-test-v2-20261006.tar.zst`, Manifest daneben.
Enthält vollständige Aufzeichnungen aller drei Varianten, alte Vorläufe,
Ground Truth, blinde Bildtafeln, Zyklusauswertung, Umgebungsinformationen,
Code-Snapshot und Einzeldatei-Prüfsummen. Wie bei E1 werden Quellvideos nicht
in das Rohdatenarchiv dupliziert. Externe Stream-Segmente, Modellgewichte
und fertige Videos sind separat mit SHA-256 erfasst und am Testrechner
aufbewahrt. Das externe Quellenmanifest ist im Archiv enthalten; die
OBS-Originaldatei bleibt unbekannt. Keine Veröffentlichung oder Git-Übernahme.

**Prüfungen:** 74 Tests für Live-Datenfluss, Monitor, Evidenz, Puffer/
Vergessen, Szene, Varianten und finale Zeit-/Integritätslogik sowie 26
Annotationstests bestanden. Finale Auswertungsskripte kompilieren;
`git diff --check` ohne Befund. Rohdatenprüfung: 60 JSONL-Dateien,
659.699 vollständige, parsebare Zeilen. Video-Fingerprints und
Kandidat→plausibel→Korrektur-Verlauf stichprobenartig gesichtet. Das
Archivverfahren prüft nach Erstellung sämtliche enthaltenen Dateien
gegen Größe und SHA-256; das Manifest dient als Nachweis.
**Abschlussprüfung:** alle 480 Dateien bestanden; Archiv-SHA-256
`b4acaf7884c49a4afe935fa8e7c22cfe5791a574b655db09177a9c7979a23d7e`.
Dateien: [Archiv](../artifacts/live-test-v2-20261006.tar.zst),
[Archivmanifest](../artifacts/live-test-v2-20261006.manifest.json).

## Entscheidungsregel und nächste Arbeit

**Abgeleitet:** Technische Tragfähigkeit erfüllt (≥2 Hz, ≤1 % große
Bildlücken, kein beobachteter Threadausfall, kein starker Speicheranstieg).
Qualitätsmaßstab für unmittelbare oder um 15 s verzögerte automatische
Ausgabe nicht erfüllt: exact2 65,2 % richtige und 6,3 % falsche unter
prüfbaren Paaren; v3 gepoolt 77,2 % richtige und 10,1 % falsche. Außerdem
fehlt eine vollständige Annotationspopulation. Die 80-%-Grenze war ein
Arbeitskriterium, keine Forderung nach 100 % aller Sportler.

Auf derselben Hardware zuerst robuste Nutzung bereits gepufferter Bilder
bei einzelnen ungültigen Triggerboxen, fortgeschrittene Bildauswahl innerhalb
des Fensters und eine robuste Nummernevidenz gegen wiederholte Teillesungen
prüfen. Bereits richtige Leader dürfen durch kürzere Folgelesungen nicht
leicht verschlechtert werden; eine pauschale Mindestlänge wäre für gültige
kurze BIB falsch. Relative BIB-Geometrie wäre zusätzliche Evidenz, benötigt
aber eine begründete Regel und eigene Prüfung. Fehlende/verdeckt getragene
BIB weiter als unbekannte Sichtbarkeit behandeln.

Gezielter nächster Vergleich auf denselben eingefrorenen Personen, ergänzt
um **blind** annotierte echte ein-/zweistellige BIB, falls eine belastbare
Aussage zu diesen Nummern gebraucht wird. Keine neue breite Annotation vor
technisch brauchbarer Kandidatenregel. Fuß-Keypoints, menschliche erste
Lesbarkeit, offizielle Crossing-Referenz und globaler Personenpool sind
separate fachliche Erweiterungen. Bessere Hardware ist kein Vorschlag.

<details>
<summary>Vorbereitungs- und Änderungsprotokoll (historisch)</summary>

# Livetest v2 – gute Bildqualität auf der Zielhardware

**Stand:** Vorbereitung, noch kein Testdurchlauf und keine Qualitätsauswertung.
Kennzeichnungen: **gemessen**, **gesichtet**, **abgeleitet**, **Hypothese**.
Grundlagen: [LIVE.md](LIVE.md), [API.md](API.md), [E1_V1.md](E1_V1.md),
[RELEVANCE_V1.md](RELEVANCE_V1.md), [OVERLOAD_V1.md](OVERLOAD_V1.md).

## Frage

Liefert Race Vision auf dem Lenovo M75q Gen 5 mit Ryzen 5 8500GE und
CPU-Inferenz im tatsächlichen Livebetrieb rechtzeitig richtige Nummern mit
wenigen falschen, wenn das Material gut lesbar ist? Hardware bleibt fest.

## Vorab festgelegt

Festgelegt am 2026-10-04 vor dem ersten Livetest-v2-Durchlauf. Änderungen
werden mit UTC-Zeit vor den betroffenen Läufen als Nachtrag festgehalten.
Die Materialidentität und Loop-Anker werden nach Betreiberangabe ergänzt,
bevor ausgewertete Durchläufe beginnen. Der Plan ist kein Messergebnis.

### Varianten und Reihenfolge

| Durchlauf | Kennung | Leser | Regel |
|---|---|---|---|
| 1 | A1 | 0.1.2: db_resnet50@1024 + parseq, Person | v3 |
| 2 | B | V7: db_mobilenet_v3_large@384 + parseq, Rumpf | v3 |
| 3 | A2 | wie A1 | v3 |
| 4 | C | wie B | exact2 |
| 5 | A3 | wie A1 | v3 |

Jeder Eintrag umfasst einen vollständigen Videoloop. B verändert das
Leserpaket gegenüber A; C verändert nur die Regel gegenüber B. V7 verwendet
wie E1 x=5–95 %, y=15–85 % der Personenbox. Die obere Crop-Grenze kann
Hüftnummern verlieren; das ist Teil der geprüften V7-Variante.
`exact2` verwendet die eingefrorene E0-Entscheidung: mindestens zwei exakte
Lesebilder, doppelt so viele wie Konkurrenten gleicher Länge, Sperre bei
längeren gelesenen Präfix-/Suffix-Erweiterungen. Teillesungen stützen keine
längere Nummer. Kein Startlisten-Gate.

Für alle gleich: Personendetektor RT-DETRv2 R18, 640, Schwelle 0,25;
CPU mit 6 Torch-Threads, Analyseobergrenze 10 Hz; ein OCR-Worker;
Basis vor Nachfassen, Aussicht zuerst, zwei wartende Basisaufträge je Track,
Verfall 60 s; Monitoring 960 px/10 fps auf eigenem Pfad; eigene API und
Speicherablage. Die beiden Dauerlaufkorrekturen gelten auch für die Basis.
Damit ist A fachlich 0.1.2, jedoch kein byteidentischer Lauf der Installation.

Keine zusätzlichen Modellvarianten im ersten Test: zunächst den fehlenden
Nachweis Detektion + V7 echt live erbringen. ONNX/int8, Eingang 480,
Thread-Aufteilung und neue Teillesungsregeln wären weitere Experimente und
werden aus diesen Ergebnissen nicht nachträglich ausgewählt. Kein Localizer
als Vorfilter, keine Lesepausen nach Fehlversuchen.

### Zeit und Ausschlüsse

Nach jedem Start mindestens 30 s Warmlauf ab dem ersten analysierten Bild.
Der erste angeschnittene Loop wird vollständig verworfen. Ausgewertet wird
ab der nächsten verifizierten Loop-Grenze nach Warmlauf; volle Medienzeit
und run_id werden beibehalten. Nach dem ausgewerteten Loop läuft dieselbe
Variante mindestens 60 s weiter, um späte Nummern zu erfassen. Danach
sauber stoppen; Randloops und Nachlauf separat kennzeichnen.

Loop-Länge kommt aus der Originaldatei und wird mit Betreiberangabe geprüft.
Loop-Anker je run_id durch zeitliche Zuordnung markanter Bildereignisse
zwischen Originalvideo und RTSP bestätigen; mindestens zwei Stellen und
zwei aufeinanderfolgende Grenzen prüfen, ohne Nummern zu lesen. Keine
Zuordnung allein aus Dienststart oder geschätzter Empfangslatenz.
Bei Drift, Reconnect, API-Verlust oder fehlender Quellenidentität ist der
betroffene Durchlauf ungültig; Wiederholung derselben Variante, keine
stille Ersetzung. Wiederholungen bleiben im Status und Archiv sichtbar.

### Ground Truth

Der Betreiber annotiert blind; das Werkzeug schlägt keine Nummern vor.
Ein vom OCR unabhängiger Offline-Referenzlauf mit 640/5 Hz erzeugt den
Personenpool und Vergleichsbilder für Trackbrüche. Eingeschlossen werden
Tracks mit mindestens einem Bild ab 150 px Personenhöhe. Die Grenze ist
nur die Annotationspopulation, kein Live-Gate. Alle übrigen Tracks und
Ausgaben werden separat berichtet; keine Behauptung globaler Abdeckung.
Pro Track zeitlich verteilte große Originalbilder, ohne OCR- oder BIB-Ausgabe.
Unklare Identitäten werden vom Betreiber geprüft; Referenztracks sind keine
Ground-Truth-Personen. Übersehene Personen müssen zusätzlich am Original
markiert werden, sonst gilt die Quote nur für den Referenzpool.

Rolle und BIB: lesbar mit Nummer, sichtbar unlesbar, keine sichtbar, unklar.
Zusätzlich Quellenzeit des ersten lesbaren Bildes und gegebenenfalls
Ziellinienzeit, sowie Zuordnung von Live-Tracks zu Personen über Bilder.
Eine vorhandene Startliste dient nur der zusätzlichen Plausibilitätsprüfung.
Vor jeder Qualitätsauswertung vollständig annotieren, durch Betreiber
bestätigen, unveränderliche Kopie und SHA-256 einfrieren. Loop-Wiederholungen
sind dieselben Personen und keine unabhängigen neuen Beispiele.

### Messgrößen und Entscheidungsregel

Je Durchlauf und je Variante gepoolt: richtige plausible Nummer bis zum
letzten sichtbaren Bild, bis 15 s und bis 60 s danach, jeweils relativ zu
lesbaren Personen. Personen mit mindestens einer falschen plausiblen Nummer
werden auch dann als falsch gezählt, wenn später eine Korrektur kommt.
Bei Personen ohne sichtbare BIB zählt jede plausible Nummer als falsch.
Unlesbar/unklar: Ausgaben getrennt als nicht prüfbar, nicht als richtig.

Zusätzlich: falsche eindeutige Person-Nummer-Paare / alle ausgegebenen
Person-Nummer-Paare und / prüfbare Paare; wiederholte Ereignisse desselben
Paares werden nicht mehrfach gezählt. Anteil nicht prüfbarer Ausgaben nennen.
Latenz ab Ziellinie und erstem menschlich lesbaren Bild bis erster richtiger
plausibler Ausgabe (Median, p90, Maximum). Ende bedeutet letztes sichtbares
Bild der Person, nicht verspätete Track-Ende-Meldung.

Ressourcen und Last: Analyse-fps, tatsächliche Bildabstände und Anzahl >1,5 s,
OCR-service_s, Warteschlange, age_at_start_s, CPU pro Prozess (100 %=ein Kern),
RSS-Verlauf, Empfangs-fps und Monitoring-Ausfälle. Nur beobachtete Livezeiten;
keine aus E1 angenommenen Lesezeiten.

Arbeitskriterium für brauchbaren **um 15 s verzögerten** Betrieb: mindestens
80 % richtige plausible Nummern bis 15 s nach Verlassen des Bildes,
höchstens 2 % falsche unter prüfbaren ausgegebenen Person-Nummer-Paaren,
keine falsche Ausgabe auf Personen ohne BIB. Für unmittelbare Ausgabe gilt
dieselbe Ausbeute vor dem letzten sichtbaren Bild. Beide Urteile getrennt.
Mindestens 40 unterschiedliche lesbare Quellpersonen, vollständige
Annotationspopulation und verlustfreie gültige Läufe nötig; sonst nur
Machbarkeitsbefund. Punktwerte und Unsicherheit nennen, kein
Produktionsnachweis aus wenigen fehlerfreien Fällen.

Technische Tragfähigkeit: im vollständigen Loop durchschnittlich ≥2 Hz
Analyse, Bildlücken >1,5 s höchstens 1 % der Abstände, kein unerklärtes
Anwachsen von RSS, kein Threadausfall; Warteschlange und verfallene Aufträge
berichten. Diese Grenzen sind Arbeitskriterien, keine Naturkonstanten.
A1/A2/A3 einzeln vergleichen. Abweichung der richtigen 15-s-Ausbeute um
>10 Prozentpunkte oder der Analyserate um >20 %: Drift/Phasenrauschen
untersuchen, kein sicherer Variantenvergleich. Bestehen und relative
Verbesserung sind getrennte Aussagen.

## Farben und nachträgliches Video

| Status | Farbe | Text |
|---|---|---|
| no_attempt / no_reading | grau | Track-ID; bisher keine zugeordneten Ziffern |
| unresolved | rot | Track-ID, vorläufiger Leader mit ? |
| plausible | grün | Track-ID und Nummer |

Bei Gleichstand ohne Leader rot mit ? ohne erfundene Nummer. Grau behauptet
nicht, dass eine Person keine BIB trägt. Technischer Lifecycle ändert die
BIB-Farbe nicht. Rendern in Originalauflösung und voller Quellbildrate:
Geometrie aus gespeicherten Analysebildern, BIB-Status aus Ereignissen mit
known_at ≤ run-Medienzeit des Bildes + D. Ausgaben D=0/15/60 s getrennt;
keinen Endstand rückwirkend verwenden. Position zwischen Analysebildern ist
nur zuletzt beobachtet, keine zusätzliche Detektion. Letzte Box maximal
1,5 s halten und an Trackende entfernen. Wissenszeit und Bildzeit anzeigen.

## Ablage und Fortsetzung

Vorläufiger Status: `experiments/live-v2/status.json`, append-only
Fortschritt `experiments/live-v2/progress.jsonl`. Konfiguration, Quellenhash,
Codehash, Start/Stop, Ausschlüsse, Cursor und Loop-Anker sichern.
Je Variante/Durchlauf API-Rohantworten (Cursor vollständig auslesen),
Status, Telemetrie und Track-Zustand pro Sekunde; Ereignisse auf
Sequenzkontinuität und gegen Laufdateien prüfen. Zusätzlich jedes analysierte
Bild mit allen Personenboxen und Zeitstempeln aufzeichnen, da die API keine
vollständige Boxhistorie bietet. Prozessressourcen pro Sekunde erfassen.

Laufdateien events/jobs/attempts/telemetry/tracks/tracks_final unverändert
sichern. Rohdatenabschluss als Archiv mit Manifest unter `artifacts/`,
gerenderte Videos außerhalb des Repositorys mit SHA-256. Noch kein Archiv
oder Video erstellt; Originalvideo und Betreiberannotation fehlen.

## Tatsächlicher Stand

- **Gemessen:** 46 funktionale Tests für Livepfad, BIB-Entscheidung und
  Momentverwaltung nach den Dauerlaufkorrekturen bestanden.
- **Gesichtet:** MediaMTX meldete bei der Vorbereitung einen aktiven Pfad
  `finish-live` in 1280×720. Quellenidentität noch nicht bestätigt.
- Kein Livetest-v2-Durchlauf, keine Qualitätsauswertung, keine Ground Truth.

## Nachtrag 2026-10-04T22:05:59.993006+00:00: Stream als Referenz

Der Betreiber hat angewiesen, ausschließlich den bereits laufenden Stream
zu verwenden; die OBS-Originaldatei ist nicht verfügbar. Vor dem ersten
Durchlauf wird daher der empfangene RTSP-Stream verlustfrei per Stream-Copy
als segmentierte Matroska-Aufnahme gesichert. Diese Aufnahme ist die Referenz
für Annotation und Rendering; ihre Prüfsumme beweist nicht die Identität
der OBS-Originaldatei. Gemessen wurden 1280×720 und 50 fps im Stream.
Die behauptete native Ausgabe bleibt ohne Originaldatei ungeprüft.

Vorläufige Periodendauer: 3890 s (Betreiber: ca. 1:04:50). Zur Verifikation
werden markante Bildereignisse und Bildfingerprints über aufeinanderfolgende
Perioden verglichen. Ein eindeutig wiederkehrendes Ereignis definiert einen
Zyklusanker; ein kompletter Zyklus enthält alle Videoabschnitte auch dann,
wenn der Anker nicht dem Anfang der OBS-Datei entspricht. Erste angeschnittene
Zyklen bleiben ausgeschlossen. Die exakte Periode wird aus Wiederholungen
abgeleitet und vor der Qualitätsauswertung im Status festgehalten.

Die Stream-Aufzeichnung läuft neben allen Varianten; kein zusätzliches
Transkodieren. Damit sind ihre kleinen Kosten in jedem Liveversuch enthalten.
API-Aufzeichnung pro Sekunde: Telemetrie mit überlappendem Zeitfenster,
Trackübersicht vollständig, Details aktiver oder seit dem vorigen Takt
geänderter Tracks. Unveränderte beendete Tracks werden nicht wiederholt
mit ihrer ganzen Historie abgefragt. Das verhindert, dass der Testrecorder
selbst mit Laufdauer immer mehr API-Last erzeugt. Ereignisse bleiben vollständig
und werden zusätzlich gegen die Laufdateien abgeglichen.

## Nachtrag 2026-10-04: Zielmatte und Erfassungsfenster

Betreibervorgabe während der Vorbereitung: optimaler Erfassungsbereich von
drei Sekunden vor bis zwei Sekunden nach Übertritt der roten Zeitnahmematte.
**Gesichtet:** Im gesicherten Streambild `finish-mat-inspection.jpg` bei
1280×720 liegt die Matte ungefähr im Viereck (456,419), (970,448),
(966,464), (453,433). Eine vorläufige Mittellinie verläuft von (455,426)
nach (968,456); die Position muss bei Kamerabewegung erneut geprüft werden.
Es handelt sich um eine visuelle Schätzung, nicht um eine vermessene Linie.

**Abgeleitet:** Als Übertrittsindikator eignet sich der Mittelpunkt der
unteren Personenboxkante, sofern die Füße sichtbar und die Box vollständig
sind. Er wird gegen die schräg verlaufende Linie innerhalb der Laufbahn
geprüft, nicht gegen eine feste Bildhöhe. Wechsel von der entfernten zur
nahen Seite, zeitliche Interpolation und eine kleine Hysterese sollen
Boxzittern abfangen. Verdeckung und unvollständige Boxen können den Zeitpunkt
verfälschen; Stichproben am Referenzvideo bleiben erforderlich.

**Zielbild, noch nicht implementiert:** Das Fenster [Übertritt − 3 s,
Übertritt + 2 s] steuert die Auswahl der Lesebilder. Für die drei Sekunden
davor ist ein begrenzter Bild-/Ausschnittpuffer oder eine vorgezogene
Annäherungsentscheidung erforderlich. Spätere Verarbeitung dieser Bilder
ist keine rückwirkend verfügbare Liveerkennung: maßgeblich bleibt `known_at`.
Die laufende Basisvariante wurde durch diese Festlegung nicht verändert.
Eine solche Auswahl muss als eigene vorab dokumentierte Variante getestet
werden, damit der Vergleich der Leser nicht mit einem Auswahlwechsel
vermischt wird. Die Lage der Matte ist keine Startnummern-Ground-Truth.

## Nachtrag 2026-10-04: Nicht lesbare und fehlende BIB

Betreibervorgabe: Keine vollständige Erkennung aller Läufer anstreben;
offensichtlich nicht nutzbare BIB sollen nicht unbegrenzt Rechenzeit binden.
Die Trefferquote bleibt auf Personen mit nach eingefrorener menschlicher
Annotation lesbarer BIB bezogen. Personen ohne BIB und mit sichtbar
unlesbarer BIB werden getrennt ausgewiesen; falsche plausible Nummern bei
Personen ohne BIB bleiben Fehler. Die frühere vorgeschlagene 80-%-Schwelle
ist eine vorläufige Testentscheidung, keine vom Betreiber geforderte Quote.

**Implementiert:** Die Track-API meldet `no_attempt`, `no_reading`,
`unresolved` oder `plausible`. `no_reading` bedeutet ausschließlich
erfolgloses Lesen, nicht eine nachgewiesen fehlende BIB. Der blinde
Annotationssatz sieht lesbar mit Nummer, sichtbar unlesbar, keine BIB
sichtbar und unklar vor. Ein einzelnes Bild ohne sichtbare BIB belegt
nicht, dass im gesamten Track keine BIB vorhanden ist.

**Zielbild, noch nicht implementiert:** Eine separate BIB-Sichtbarkeitsbewertung
am API-Track mit `unknown`, `visible_readable`, `visible_unreadable` oder
`absent`, samt Herkunft, Bezugszeitraum und Wissenszeitpunkt. Menschliche
Annotation und automatische Einschätzung bleiben getrennt. Ein automatisch
vermutetes `absent` muss durch die blinde Annotation überprüft werden;
ohne Sichtbarkeitsevidenz bleibt der Wert `unknown`. Der bestehende Leser
liefert noch keinen belastbaren Abwesenheitsnachweis. Eine Reduktion der
Leseaufträge wird daher zunächst über das Zielmattenfenster untersucht,
nicht über Lesepausen nach Fehlversuchen oder den verworfenen Localizer.
Die laufende Basismessung und ihre Rohdaten werden nicht nachträglich geändert.

## Nachtrag 2026-10-04: API-Zeitpunkt des Linienübertritts

**Implementiert, im aktuellen A1-Vorlauf noch nicht aktiviert:** Die API
unterstützt bereits `line_crossed` und `line_crossings` am Track.
`media_time` ist der aus zwei Fußpunktbeobachtungen interpolierte
Übertrittszeitpunkt; `known_at` ist der Wissenszeitpunkt der Beobachtung.
Es handelt sich um eine Videomessung, nicht um die offizielle Zeitnahme.
Die gesichtete Zielmattenlinie wurde in `review/live_v2_finish_scene.json`
vorbereitet. Aktivierung erfolgt über `scene.file` beim Start einer Instanz;
die laufende A1-Konfiguration enthält noch keine Szene. Die reine Szene
besitzt keine Zonen und verändert damit keine Near-Zone-Auswahl für OCR.
Für Vergleiche müssen die Aktivierungsgrenzen explizit angegeben und
fehlende Übertrittsereignisse gegebenenfalls aus den gesicherten
Trackbeobachtungen abgeleitet statt als live gemessen bezeichnet werden.

## Nachtrag 2026-10-04: Warteschlangenanzeige

Auf Betreiberwunsch zeigt das Monitoring unterschiedliche wartende Tracks,
wartende Aufträge und das Alter des ältesten wartenden Bildes in Sekunden.
`jobs.pending_tracks` steht zusätzlich in der API-Telemetrie. Die Sekunden
sind der Rückstand in Medienzeit, keine geschätzte Abarbeitungsdauer.
Der A1-Vorlauf `A1_attempt02` wurde nach etwa 22 Minuten vor einem vollständigen
Zyklus beendet und unverändert als Vorbereitung erhalten. `A1_attempt03`
startet mit dieser reinen Anzeige-/Telemetrieänderung; die Lese- und
Schedulingregeln bleiben gleich. Die externe Stream-Copy läuft weiter.

## Nachtrag 2026-10-04: Entfernung zur Zielmatte

Betreibervorgabe: Außerhalb des relevanten Zielmattenbereichs keine neuen
OCR-Aufträge erzeugen; Tracking und Personenzuordnung sollen weiterlaufen.
Diese Einschränkung ist eine eigene Auswahlvariante und im Basislauf noch
nicht aktiviert. Bereits gesicherte Ausschnitte aus dem erlaubten Bereich
dürfen später gelesen werden, auch wenn die Person inzwischen weit entfernt
ist. Ausschlaggebend ist die Position beim Aufnahmezeitpunkt, nicht beim
Beginn der OCR. Die vollständigen Personenboxen müssen auch beim Filtern
der Leseaufträge für die Zuordnung fremder Ziffern erhalten bleiben.

Das zeitliche Fenster −3/+2 s und eine räumliche Begrenzung sind getrennt:
Eine feste Pixelentfernung ist wegen Perspektive und Geschwindigkeit kein
exaktes Zeitfenster. Für eine kausale Vorab-Auswahl sind eine ausgewiesene
Annäherungsschätzung oder ein begrenzter Ausschnittpuffer nötig. Eine
Near-Zone alleine reicht im bestehenden Code nicht als OCR-Sperre: sie
steuert Reservebilder, während Basisaufträge unabhängig davon entstehen.

## Nachtrag 2026-10-04: Kopf-/Zuschauerausschnitte

**Gesichtet:** Im Monitoring-Kontrollbild des A1-Vorlaufs erscheint ein
naher Zuschauer als Kopf-/Schulterausschnitt am unteren Bildrand (Track 4).
**Gemessen:** Die API dieses Tracks in `A1_attempt03` meldet sechs
ausgeführte Versuche, null zugeordnete Lesungen, Status `no_reading`.
Das ist kein menschlicher Nachweis fehlender BIB für den gesamten Track.

**Abgeleitet aus Code:** Die CapturePolicy prüft Höhe, zeitlichen Abstand
und Boxänderung; sichtbarer Rumpf und Entfernung zur Zielmatte sind für
Basisaufträge keine Voraussetzung. Ein angeschnittener Track erhält im
Scheduler nur einen Aussichtsabschlag (Faktor 0,75), kein Leseverbot.
Große nahe Kopfboxen können deshalb dennoch viele Aufträge auslösen.

**Zielbild:** In der Auswahlvariante müssen sowohl Basis- als auch
Reserve-/Folgeaufträge die Zielbereichs- und Ausschnittprüfung erfüllen.
Ein unvollständiger Fußpunkt am Bildrand darf keinen Linienübertritt
vortäuschen. Ein pauschales Verbot aller unten angeschnittenen Personen
wird nicht verwendet, weil dabei tatsächlich sichtbare BIB am Rumpf
verloren gingen. Die Personen bleiben für Tracking und Zuordnung erhalten;
eine Ausschnittsperre ist keine Aussage `absent` über die BIB.

## Nachtrag 2026-10-04: Dauerhaft sichtbare Personen und Lesebudget

Betreiberbeobachtung: Lange sichtbare Personen verursachen unnötige
wiederkehrende Aufträge. **Abgeleitet aus Code:** Auch bei unveränderter
Ansicht erzeugt die Basisregel nach zehn Sekunden wieder einen Auftrag;
bei Bewegung früher. Die bestehende Grenze von zwei wartenden
Basisaufträgen pro Track ist keine Grenze der insgesamt ausgeführten
Versuche und umfasst keine Folgeaufträge.

**Vorab festgelegtes Ziel der Auswahlvariante, noch nicht aktiviert:**
höchstens 15 tatsächlich begonnene OCR-Versuche pro Track über Basis- und
Folgeaufträge gemeinsam; höchstens drei unterschiedliche Aufnahmebilder
pro Mediensekunde im Zielmattenfenster. Wartende Aufträge müssen mit dem
verbleibenden Budget begrenzt und beim Erreichen der Grenze beendet werden.
Eine lange Sichtbarkeit allein bedeutet weder Zuschauerrolle noch fehlende
BIB. Neu vergebene Track-IDs derselben Person können das Trackbudget umgehen;
dieses Restrisiko wird anhand der Trackwechsel gesondert geprüft.

## Nachtrag 2026-10-04: Nummernansicht der API

Auf Betreiberwunsch ist `/api/v1/bibs` als gefilterte Trackansicht
implementiert. Standardmäßig nur Leader mit Status `plausible`, optional
`bib=read` auch vorläufige Leader. Die laufende Instanz erhält diese Ansicht
über den rein lesenden Helfer auf Port 8783; keine Änderung der laufenden
Inferenz, keine Unterbrechung oder Cursoränderung. Alle ursprünglichen
Tracks und Ereignisse bleiben für die vollständige Messung erhalten.

## Diagnose 2026-10-04: Nutzung des Zielmattenfensters im A1-Vorlauf

**Abgeleitet:** Die gesicherten Personenboxen wurden nachträglich gegen
die vorläufige Zielmattenlinie geprüft, mit interpoliertem Fußpunkt und
Richtung zur Kamera. 38 geometrische Erstübertritte lagen mindestens
65 Sekunden zurück. Dies sind Tracks, nicht durch Ground Truth bestätigte
Läufer; angeschnittene Boxen und Trackfragmentierung können enthalten sein.

**Gemessen an diesen abgeleiteten Fenstern:** Im Fenster −3/+2 Sekunden
lagen median zehn analysierte Personenbilder, aber nur median 1,5 begonnene
OCR-Versuche auf Bildern dieses Fensters. Fünf der 38 Fenster hatten keinen
begonnenen Versuch. Die spätere OCR dieser Bilder ist eingeschlossen;
dies ist keine Quote rechtzeitig bekannter Nummern. Medianes Bildalter
beim Beginn dieser Versuche: 3,62 Sekunden. Diagnose-Datei außerhalb des
Repositorys: `A1_attempt03/finish_window_diagnostic.json` im Testverzeichnis.

**Gemessen:** Bei der Diagnose meldete die Telemetrie etwa 1,9 Analyse-fps,
2,37 Sekunden pro OCR-Auftrag sowie 51 wartende Aufträge für 31 Tracks;
das älteste wartende Bild war etwa 60 Sekunden alt (Momentaufnahme).
**Abgeleitet:** Der Basislauf nutzt kein zielmattengebundenes Lesefenster,
priorisiert nach Boxgröße und hält nur zwei Basisaufträge pro Track.
Dadurch können Bilder am Ziel ersetzt und durch größere Zuschauerboxen
verdrängt werden. Mehr Aufträge allein beseitigen die begrenzte OCR-Kapazität
nicht. Die Pflichtmessung V7 und eine getrennte Zielbereichs-Auswahlvariante
bleiben erforderlich; es wurde hier keine Erkennungsqualität bewertet.

## Vorab-Nachtrag 2026-10-04: Abbruch und neuer technischer Vorversuch

Der Betreiber bittet wegen der Kosten menschlicher Annotation um Prüfung
des Abbruchs und Neustarts mit den ergänzten Auswahlregeln. Entscheidung
vor neuer Datensammlung: Der unveränderte Basislauf und seine automatische
Variantenfolge werden beendet. Die bisherigen Abschnitte bleiben als
technische Vorläufe erhalten, ohne beauftragte Qualitätsannotation. Es wurde
noch kein vollständiger verifizierter Durchlauf ausgewertet. Der bisherige
A–B–A-Plan ist damit nicht ausgeführt; die neue Auswahl darf nicht als
unveränderte Basis 0.1.2 bezeichnet werden.

Zunächst startet ein **technischer Vorversuch `finish-v7-v3`** (V7 gemeinsam
mit Detektion, 600 Mediensekunden nach Start). Kein Qualitätsurteil, keine
Annotation dieses Vorversuchs. Vor dem Start festgelegte Auswahl:

- Geometrie ausschließlich 1280×720, Linie (455,426)–(968,456).
- Vorläufiger Laufbahnbereich als Polygon (800,200), (1110,200),
  (900,600), (80,600); visuell geschätzt, kein vermessener Zeitbereich.
- Vollständige Box als günstiger Kopf-/Fuß-Sichtbarkeitsproxy: Abstand
  oben/unten jeweils >1 % Bildhöhe, seitlich >0,5 % Bildbreite,
  Boxhöhe/Boxbreite ≥1,2. Verdeckung wird damit nicht erkannt.
- Fußpunkt muss im Laufbahnbereich liegen. Positive Linienquerung zwischen
  zwei geeigneten Beobachtungen mit höchstens 1,5 s Abstand erforderlich.
- Vor der Querung nur ein beschränkter Puffer: drei Sekunden, höchstens
  neun Ausschnitte pro Track. Keine OCR für Personen ohne Querung.
- Erst bei beobachteter Querung werden gespeicherte Bilder aus −3/+2 s
  freigegeben; danach nur bis zwei Sekunden nach Querung. Abtastung
  höchstens alle 1/3 s, maximal 15 ausgewählte Bilder und 15 begonnene
  Versuche pro Track. Analyse kann langsamer sein; 15 ist kein Pflichtwert.
- Es entstehen ausschließlich Basisaufträge; Reserve-/Folgeaufträge werden
  für diese Auswahl nicht erzeugt. Alle Personenboxen bleiben für Attribution
  erhalten. Tracking und vollständige API-Aufzeichnung laufen weiter.
- Keine Lesepause nach Fehlversuchen, kein Localizer, keine Aussage
  „keine BIB“ aus einer erfolglosen OCR. Der relative Größenfilter ist
  bewusst noch keine Aktivierungsbedingung: Ohne validierte Schwelle wäre
  er ein zusätzlicher, unkontrollierter Einfluss. Ein-/zwei-/dreistellige
  Nummern bleiben zulässig; Regel v3 unverändert für diesen technischen Probe.

Vier Tests prüfen die kausale Fensterauswahl, den beschränkten Zuschauerpuffer,
das Versuchslimit und die Ablehnung einer anderen Bildauflösung. Rohdaten
enthalten `selection.jsonl` mit Auswahlgrund, Querungszeit und Budget je Track.
Die Zielmatte ist gleichzeitig als Szene für API-Linienereignisse aktiv.

Entscheidungsregel vor Sichtung der neuen Messwerte: Den Vorversuch auf
Thread-/API-Fehler, Auswahlen außerhalb des Fensters und Budgetüberschreitung
prüfen; bei Fehler sofort abbrechen. V7-Lesezeit und tatsächlich begonnene
Versuche auf geeigneten Übertritten berichten. Erst wenn die Auswahl technisch
funktioniert und nach Sichtung geeignete Zielbilder tatsächlich gelesen
werden, eine neue vollständige Variantenfolge festlegen und eine gemeinsame
blinde Referenzpopulation zur Annotation bereitstellen. Damit wird teure
Annotation nicht zur Fehlersuche am Scheduler eingesetzt. Graue Boxen allein
sind kein Qualitätsurteil. Der Vorversuch bleibt außerhalb der formalen
Qualitätsauswertung.

### Erster technischer Befund des neuen Vorversuchs

**Gemessen, kurze Momentaufnahme nach dem Neustart:** V7 und Detektion
laufen gemeinsam live auf der CPU. Etwa 4,3 Analysebilder/s; nach den ersten
32 abgearbeiteten Aufträgen mediane Lesezeit 0,1775 s. Drei geeignete
geometrische Querungstracks erhielten 10, 11 und 11 begonnene Versuche aus
ihrem Zielmattenfenster; keine dieser gespeicherten Auftragsbildzeiten lag
außerhalb −3/+2 s, kein Track überschritt 15. Zwischenzeitlich war die Queue
leer. Diese Tracks sind noch keine durch menschliche Annotation bestätigten
Läufer; es wurden keine Startnummern als Ground Truth vorgeschlagen.

Dieser kombinierte technische Vorversuch verändert Leser und Auswahl
gegenüber dem alten Vorlauf und isoliert deren einzelne Beiträge nicht.
Er beweist bereits gemeinsamen echten CPU-Livebetrieb, aber noch keine
richtige oder rechtzeitige Startnummernquote.

Der erste vorbereitete blinde Vorschaujob enthielt keine geeigneten Bilder
und wurde nicht zur Annotation angeboten. Dabei war die Offline-Cadence
versehentlich mit `1/5` Hz statt `5` Hz angegeben; der vorbereitende Code
ist korrigiert. Alte Ausgaben werden erhalten, der Satz gilt nicht als
bereit. Während dieses Vorversuchs wird keine zusätzliche Offline-Detektion
für Annotation gestartet.

## Vorab festgelegt, 2026-10-05: Vollständige Vergleichsläufe nach dem Vorversuch

Der Betreiber hat die technische Sichtung, neue Vergleichsläufe und einen
gemeinsamen blinden Annotationssatz beauftragt. Vor neuer Messung festgelegt:
F_A1 `finish-v7-v3`, F_B `finish-v7-exact2`, F_A2 `finish-v7-v3`.
Die Auswahl aus dem Vorversuch bleibt unverändert. Pro Versuch 7960
Mediensekunden: ausreichende Abdeckung für angeschnittenen Vorlauf, einen
vollständigen Zyklus und Nachlauf. Gezählt werden erst nach Warmlauf und
verifizierter Periodenzuordnung vollständige Zyklen. Diese Folge ersetzt
den abgebrochenen ursprünglichen Plan; sie ist keine unveränderte Basis
0.1.2. Zwischen A und B ändert sich ausschließlich die Bestätigungsregel.
Die historische exact2-Regel bevorzugt längere Erweiterungen; das bleibt
ein ausdrücklich zu prüfendes Risiko bei gültigen einstelligen Nummern.

**Gesichtet:** Zwei unveränderte Referenzbilder zeigen vollständige Personen
am Ziel im passenden Bereich. **Gemessen:** Alle 19 geometrischen positiven
Querungstracks im technischen Vorversuch erhielten Leseaufträge; kein
geometrisch erkannter Übertritt ging durch die Auswahl verloren. Nicht
detektierte Personen sind damit nicht geprüft.

**Abgeleitet:** Drei bewegte Referenzereignisse wiederholen sich nach etwa
3890,4 s, Auflösung der Suche 0,1 s. Das bestätigt die Größenordnung der
Betreiberangabe. Zuordnung neuer Läufe und Periodendrift werden anhand
gesicherter Bildsignaturen geprüft; kein vorläufiger Zeitanker wird als
exakte OBS-Dateigrenze bezeichnet.

Für wirtschaftliche Annotation zunächst eine Zufallsstichprobe von 60
geometrischen Zielübertrittstracks aus den vorhandenen Referenzbeobachtungen,
Seed 20261005, unabhängig von OCR, Rollen und Ergebnissen. Drei Ansichten
pro Person um die Querung werden in einem Bild zusammengefasst. Keine
Startnummer, automatische Rolle oder Ergebnisfarbe wird vorgegeben.
Dies ist ein gemeinsamer Referenzsatz für alle neuen Varianten, keine
Qualitätsannotation der alten Vorläufe. Die private Zuordnung enthält
Referenzzeit und Geometrie, nicht die menschliche Ground Truth.

Qualitätsquoten gelten zunächst ausschließlich für die referenzierte
Stichprobe und die tatsächlich abgedeckten Bildbereiche. Sie beweisen
keine Vollständigkeit der Personendetektion im gesamten Video. Mindestens
40 eindeutig lesbare, verschiedene Personen sind weiterhin für eine
tragfähige Qualitätsentscheidung erforderlich; andernfalls wird der Satz
vor Qualitätsauswertung blind erweitert. Zweifelhafte Identitäten werden
nicht still zusammengeführt. Zeit ab Zielübertritt wird ausgewertet;
exakte erste Lesbarkeit erfordert gegebenenfalls ergänzende Videosichtung.
Einzelbilder ohne BIB bleiben „keine BIB sichtbar“, nicht automatisch ein
Nachweis fehlender BIB während des ganzen Tracks. Auswertung erst nach
ausdrücklicher Fertigmeldung des Betreibers und eingefrorener Ground Truth.

### Ausführung und Betreiberaufgabe, 2026-10-05

**Implementiert und geprüft:** Gemeinsamer Satz `live_v2_shared_60` mit
60 Bildtafeln, maximal drei Ansichten pro Person. Ausgewählt wurden
geometrische Querungstracks ausschließlich aus den Referenzbeobachtungen
der beiden alten A1-Vorläufe; OCR und Rollen wurden weder geladen noch
für die Stichprobe verwendet. Damit umfasst die Referenz nur deren
abgedeckte Zeitbereiche. Bildsignaturen gleichen die Ausschnitte mit den
gesicherten Streamsegmenten ab; keine Originaldatei wird vorausgesetzt.
Die Annotations-API liefert 60 Tafeln ohne vorhandene Urteile; Bildabruf
und neuer Live-API-/Monitoringstatus wurden erfolgreich abgefragt.

Lokale Testadresse: `http://192.168.95.145:8772/annotate?set=live_v2_shared_60`.
Pro Tafel: Rolle A/K/?; BIB der Zielperson in einer geeigneten Ansicht
einrahmen, Zuordnung zur Zielperson und Lesbarkeit wählen, bei Lesbarkeit
Nummer eingeben. Eine passende Ansicht genügt. Sind in sämtlichen Ansichten
keine BIB sichtbar, N; bei Unsicherheit U. Eine sichtbare unlesbare BIB
wird als Box mit X markiert. Die Ground Truth bleibt beim Betreiber;
keine Modellnummern vergleichen oder übernehmen. Fertigmeldung nötig,
bevor die Urteile als feste Ground Truth für Qualitätsauswertung dienen.

**Gestartet:** F_A1 am 2026-10-05 gegen 16:15 UTC, danach automatisch F_B
und F_A2. Geschätzte gesamte Sammeldauer 6 h 40 min; OBS muss das gleiche
Material ohne Kamera-, Auflösungs- oder Loopänderung weiter senden.
Eine neue Stream-Copy liegt separat in `comparison_recordings`; die alte
zwölfstündige Aufnahme wird nicht verändert. Die Annotationsvorbereitung
war vor Start der Messung abgeschlossen, sodass keine zusätzliche
Offline-Detektion mit der Liveinferenz konkurriert.

## Eingefrorene Ground Truth und erste Teilprüfung, 2026-10-05

Der Betreiber hat alle Tafeln fertig gemeldet und die Prüfung beauftragt.
**Gemessen:** 60/60 Annotationen vorhanden, Schema vollständig, Rollen
vorhanden, keine widersprüchlichen vollständigen/partiellen Nummernangaben.
46 eindeutige vollständige Nummern, eine vollständige Alternative, fünf
Teilnummern, eine sichtbar unlesbare BIB, sieben Fälle ohne sichtbare BIB.
Rollen: 58 A, eine K, eine unklar. Die 46 eindeutigen Nummern sind verschieden.
Die Originalurteile wurden nicht geändert. Eine schreibgeschützte Kopie
mit Manifest und SHA-256 wurde unter
`ground_truth_frozen_20261005T170939Z` im externen Testverzeichnis gesichert.
Teilnummern bestätigen keinen exakten Treffer; Alternativen werden hier
noch nicht in die eindeutige Trefferquote aufgenommen.

**Abgeleitet:** Für F_A1 stimmen 15 bzw. zehn Bildsignaturpaare mit den
beiden Referenzintervallen überein; die Streuung der abgeleiteten zeitlichen
Versätze beträgt 0,52 bzw. 0,34 Sekunden. Personen werden zunächst allein
über Zeit und Boxüberlappung zugeordnet, bevor menschliche Nummern gelesen
werden: Zeitbereich ±0,8 s, Überlappungs-/Zeitscore mindestens 0,5,
Abstand zum zweitbesten Kandidaten mindestens 0,1, eindeutige Trackzuordnung.
Diese zeitliche Präzision ist keine offizielle Zeitnahmegenauigkeit.

**Gemessen in einer vorläufigen Teilprüfung, noch kein vollständiger Zyklus:**
34 Referenzpersonen waren einschließlich Nachlauf beobachtet und geometrisch
zugeordnet, darunter 23 mit eindeutiger vollständiger Nummer. 15 erhielten
die richtige plausible Nummer während der Sichtbarkeit, 16 bis 15 s und
ebenso 16 bis 60 s nach Trackende. Bei drei dieser Personen gab es zuvor
eine falsche plausible Nummer; Korrektur nach 0,18 bis 0,52 s. Unter den
19 ausgegebenen verschiedenen Personen-/Nummerpaaren mit eindeutiger
Ground Truth waren drei falsch. Diese Zahl gilt ausschließlich für diese
referenzierte Teilmenge, nicht für alle Ausgaben des Streams. Bei sieben
zugeordneten Personen ohne sichtbare BIB gab es keine plausible Ausgabe.
Medianer Wissenszeitpunkt richtiger Ausgaben: etwa 0,96 s nach dem
abgeleiteten Übertritt. Quelle: `F_A1/sample_preliminary_1791220395.json`.

**Abgeleitet:** Die Verarbeitung ist zeitlich brauchbar, aber die Regel v3
gibt gelegentlich Teillesungen oder eine zusätzliche Ziffer zu früh als
plausibel frei. Spätere Korrektur beseitigt den Live-Fehler nicht. Der
laufende Vergleich bleibt unverändert; exact2 und Wiederholung müssen noch
gemessen werden. Die vorhandene Teilprüfung bestätigt noch keine endgültige
Trefferquote, keine geringe globale Fehlerrate und keine Vollständigkeit
der Detektion. Der erste vollständig verifizierte Zyklus und der restliche
Annotationssatz sind vor Abschluss auszuwerten.

### Zwischenstand 2026-10-05 gegen 17:18 UTC

**Gemessen, weiterhin vorläufiger Teilzyklus F_A1:** 58/60 Referenzpersonen
einschließlich Nachlauf beobachtet und geometrisch zugeordnet; davon 44 mit
eindeutiger vollständiger Nummer. 32 richtige plausible Nummern während
Sichtbarkeit, 34 bis 15 s und 34 bis 60 s nach Trackende. Fünf Personen mit
falscher plausibler Ausgabe: drei kurz danach korrekt, zwei bisher ohne
richtige plausible Ausgabe. Sieben zugeordnete Fälle ohne sichtbare BIB
weiterhin ohne plausible Nummernausgabe. Median der richtigen Wissenszeiten
etwa 0,84 s nach abgeleiteter Querung. Quelle:
`F_A1/sample_preliminary_1791220723.json`; keine vollständige Zyklusauswertung.

Technischer Stand: etwa 4,1 Analysebilder/s, mediane OCR-Zeit 0,133 s
nach 1574 abgearbeiteten Aufträgen, aktuelle Queue leer. Momentanes RSS des
Dienstprozesses etwa 1,02 GiB, dessen CPU etwa sechs Kerne ausgelastet;
Dekodierung/Monitoring sind zusätzliche Prozesse. Diese Momentaufnahme
beweist keine dauerhafte Speicherstabilität. Keine Monitor-Neustarts;
die Datensammlung läuft weiter. F_B startet nach Ende der A1-Abdeckung
voraussichtlich gegen 18:28 UTC, danach F_A2.


## Nachtrag 2026-10-05 17:46 UTC: Beobachtbarkeit des Monitors

Auf Betreiberauftrag wird ausschließlich die Darstellung erweitert
([LIVE.md, Monitoring-Stream](LIVE.md#monitoring-stream)). Die laufende
Variante F_A1 wird nicht neu gestartet. Der nächste reguläre Start lädt den
neuen Renderer; F_A1 benutzt damit noch die alte Anzeige, F_B und F_A2 die
neue. OCR, Tracking, Auswahlfenster, Budgets und Evidenzregeln bleiben gleich.
Zusätzliche Zeichenarbeit ist ein möglicher Einfluss auf CPU und Analyse-fps;
die Ressourcenwerte von F_A1 und den folgenden Varianten sind unter diesem
Vorbehalt zu vergleichen. Keine zusätzliche Streamdekodierung.

Die Testfassung reicht zusätzlich den bereits tatsächlich verwendeten
`finish_capture`-Korridor aus `live_v2_finish.py` an den vorhandenen Monitor
weiter. Dies verändert weder die Szenenlinien des Kernzustands noch die
Auswahlregeln. Crossing-Anzeige und Auswahlquerung sind weiterhin verschiedene
bestehende Pfade: Die Kern-API interpoliert Querungen der Boxunterkante; die
Testauswahl verlangt zusätzlich geeignete Boxen und einen Beobachtungsabstand
von höchstens 1,5 Sekunden. Sichtbare Füße werden anatomisch nicht geprüft.

Nicht vorhanden sind ein zuverlässiger Zustand „BIB verdeckt/abwesend“,
Fuß-Keypoints, eine kalibrierte Nummernwahrscheinlichkeit und automatische
Identitäts-/Crossing-Validierung. Sinnvolle Folgearbeit: fachlich annotierte
BIB-Sichtbarkeit; vollständige OCR-Verläufe im gezielt auswählbaren Detail-
Consumer; Track-Kontinuität/ID-Wechsel gegen menschliche Referenz; getrennte
Validierung der Boxfußpunkt-Querung gegen sichtbare Füße und Referenzzeiten.


Prüfung dieser Anzeigeänderung: 39 Tests bestanden (Live-Datenfluss,
Monitor-Randfälle und Evidenz-Snapshot, Szenengeometrie, Finish-Auswahl und
Variantenhelfer); `git diff --check` ohne Befund. Darstellungsvorschau aus
einem Stream-Einzelbild und anschließendem API-Snapshot außerhalb des
Repositorys: `monitor_preview_20261005.png` im Testdatenverzeichnis.
Bild und Boxen sind dabei nur zeitlich angenähert, kein synchroner Nachweis
für Trackingqualität. Render-Stichprobe auf diesem Rechner: 20 Bilder mit
vier Tracks, durchschnittlich 20,3 ms je Bild; keine Lastmessung für dichten
Zieleinlauf. Aktivierungsstand steht in
`experiments/live-v2/monitor_status.json`: vorbereitet für nächsten regulären
Variantenstart, F_A1 läuft weiterhin mit altem Renderer.


</details>
