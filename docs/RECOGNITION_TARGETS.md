# Verbindliche Zielstellung der BIB-Erkennung

Stand **2026-10-26, korrigierter Betreiberauftrag zu PR #58**.
Primärer Ort für fachliche Anforderungen; **Zielbild, keine Einsatzfreigabe**.
Die [Capability Matrix](RACE_VISION_CAPABILITY_MATRIX.md) beschreibt belegte
Fähigkeiten, das [Untersuchungsregister](ENTWICKLUNGSSTAND.md) bewahrt Experimente.

**Korrektur:** Die frühere Vorgabe „mindestens drei erfolgreiche vollständige
BIB-Lesungen pro Sekunde und Person“ wird zurückgenommen. Sie verwechselt
Gelegenheiten zur Bildaufnahme mit erfolgreicher Auswertung und verlangt auch
bei stehenden Personen unnötige Wiederholungen. Damit entfallen ebenfalls
`ceil(3*T)` erfolgreiche Lesungen in kurzen Fenstern, die feste Erfolgsrate für
bereits bestätigte Personen sowie das darauf beruhende `3*N/p`-OCR-Budget.
Die alte Formulierung bleibt im Git-Stand `85d49869` nachvollziehbar;
historische Experimente und Messwerte werden **nicht** umgeschrieben.

## 1. Fachliches Ziel und Einsatzbedingungen

Eine Instanz verarbeitet genau **einen Videostream**, lokal und ohne
verpflichtenden Cloud-KI-Dienst. Race Vision soll geeignete Bildmomente während
der Sichtbarkeit einer Person sichern und ihre tatsächlich lesbare, korrekt
getragene BIB zuverlässig und personenrichtig auswerten. Fertigstellung nach dem
Verlassen des Kamerabilds ist zulässig; hohe OCR-Frequenz ist kein Selbstzweck.

| Situation | Erforderliches Verhalten |
|---|---|
| Startbereich | Die Stand-/Präsentationszeit für eine zuverlässige Erkennung nutzen. Keine dauernd hohe OCR-Frequenz oder fortgesetzte Erfolgslesungen nach sicherer Erkennung fordern. |
| Crosslauf | Bei überwiegend aufrechter Bewegung eine ordnungsgemäß getragene, unter den Aufnahmebedingungen sichtbare und lesbare BIB zuverlässig erkennen. Dauerhaft verdeckte oder falsch getragene BIBs müssen nicht erfolgreich gelesen werden. |
| Skilanglauf / Skisport | Kurzzeitige freie Ansichten zwischen Körperhaltungen/Bewegungen erfassen. Etwa ein Sekundenzyklus mit etwa einem Drittel guter Sichtbarkeit ist eine Ausgangshypothese, keine allgemeine gemessene Eigenschaft. **Mindestens drei zeitlich verteilte Erfassungsmomente/s/relevanter Person** zunächst untersuchen; höhere oder adaptive Frequenz anhand tatsächlicher Phasenabdeckung vergleichen. Keine drei OCR-Erfolge/s verlangen. |

Einzelpersonen, mehrere gleichzeitige Sportler, Überlappung, Verdeckung und
Positionswechsel sowie bis **10:1 Zuschauer/Offizielle zu relevanten Sportlern**
gehören zum Prüfumfang. Kurz sichtbare und ein-/zweistellige BIBs einschließen.
Faltung oder Teilverdeckung ist kein pauschaler Ausschluss: lesbare freie
Gelegenheiten bleiben positive Fälle. Dauerhaft objektiv unlesbare BIBs sind
kein Erkennungsversagen; dennoch sind Quellen-/Aufnahmegrenzen separat zu berichten.

**Feste Qualitätsanforderungen:** Keine bestätigten falschen Zahlen,
Autokennzeichen, Kleidungs- oder Hintergrundzahlen; vollständige Zahl und richtige
physische Trägerperson sind erforderlich. Keine fremde Evidenzübertragung bei
Trackwechsel. Weniger falsche Meldungen durch Unterlassen richtiger Erkennung
allein gilt nicht als Verbesserung. Null Fehler in einer kleinen Stichprobe
belegen keine allgemeine Nullfehlerrate.

## 2. Beobachten, sichern, auswerten: fünf getrennte Größen

| Stufe | Zählweise |
|---|---|
| 1. Personenbeobachtung / Videoanalyse | Analysierte Quellframes und darin beobachtete Personen. Quellen-fps und Analyse-fps getrennt; verpasste Referenzpersonen bleiben sichtbar in der Auswertung. |
| 2. Gesicherter Bildmoment | Ein zeitlich eigener Quellmoment mit tatsächlich verfügbarem Bildinhalt, ursprünglicher Medienzeit sowie Personen-/Ausschnittgeometrie. Nur ein gespeicherter Metadatensatz genügt nicht. Wiederholungen desselben Bildes/Crops erhöhen die Anzahl nicht. |
| 3. OCR-Versuch | Tatsächlich ausgeführte Auswertung eines Ausschnitts; leer, falsch, Teilzahl und erneute Verarbeitung bleiben Versuche. Nicht jeder gesicherte Moment muss OCR auslösen. |
| 4. Korrekte vollständige Lesung | Exakte gedruckte Zahl von einer visuell referenzierten echten BIB der richtigen physischen Person; ungeklärte Herkunft/Identität zählt nicht als Erfolg. |
| 5. Bestätigte BIB-Meldung | Verfügbare Ausgabe nach Evidenzprüfung. Technisches `plausible` ist kein Richtigkeitsbeweis; Lesungen und Meldungen werden nicht gleichgesetzt. |

Ein Durchlaufereignis ist zusätzlich eine reale Personenpassage, weder Track-ID
noch BIB-String allein. Trackfragmente vervielfachen keine Referenzpersonen.
Mehrere Skalierungen, Crops oder OCR-Hypothesen desselben Quellbildes zählen
höchstens als ein Erfassungsmoment/eine erfolgreiche Quelllesung pro Person.
Standbilder oder technische Bildwiederholungen erzeugen keine unabhängige
Bildinformation; ein anderer Frame-Hash beweist umgekehrt keine neue Bewegungsphase.
Zeitlich eigene Bilder können korrelierte OCR-Fehler besitzen.

Sicherung und asynchrone Auswertung sind zu entkoppeln: kurzfristige OCR-Last
innerhalb des vereinbarten Betriebsbereichs darf nicht automatisch die entscheidenden
Sichtphasen vernichten. Medienzeit, Quellframe, Run, Track/Identitätsphase und
Geometrie müssen bis zur verspäteten Ausgabe erhalten bleiben; Speicher-,
Verarbeitungs- und Verfügbarkeitszeit getrennt protokollieren. Eine spätere
Neubelegung derselben Track-ID darf alte Bilder/Lesungen nicht übernehmen.

**Noch festzulegen:** endliche Bild-/Queue-Budgets einschließlich Bytes,
Aufbewahrungsdauer, zulässige Nachverarbeitungsdauer `D`, maximale Wiederprüffrist
`R` und Verhalten bei Lastgrenze, Streamende oder Abbruch. Keine unbegrenzte
Warteschlange, keine unbegründete Echtzeitfrist. `D` gilt ab Aufnahme bis zur
verfügbaren Erkennung, einschließlich Nachlauf; keine bei Clipende eingefrorene
Live-Edge als Uhr verwenden. Verluste und nicht fristgerecht ausgewertete Fälle
berichten. Bestehende Consumer-Puffer sind keine fachliche Festlegung von `D`.

## 3. Relevanz und vorhandene Architektur

Relevanz bedeutet **mögliche sichtbare BIB**, nicht Sportlerrolle oder
Teilnehmerlistenstatus. „Noch keine BIB gesehen“ bleibt unbekannt.
Aussichtsreiche Kandidaten bei Bildauswahl und späterer OCR bevorzugen;
keine gleichmäßige teure OCR-Verteilung auf alle erkannten Personen verlangen.
Zeitweise Zurückstellung muss Wiederprüfung innerhalb eines zu validierenden `R`
und Reaktion auf neue Ansicht ermöglichen. Ein aktuell ungeeignetes Bild darf
entfallen; endgültiger Personenausschluss wegen unsicherer Rolle, Größe,
fehlendem Flächentreffer oder erfolgloser OCR ist nicht das Ziel.

Die vorhandenen Bausteine sind zuerst zu verwenden; keine vorsorgliche neue
Pipeline, Verwaltungsschicht oder Datenbank. Codeprüfung am Stand `85d49869`:

| Vorhanden | Tatsächliche Grenze gegenüber dem Ziel |
|---|---|
| [TrackMoment / CapturePolicy](../racevision/moments.py): Quellkontext, Track, Personen-/Crop-Box, alle Personen des Frames, JPEG-Pixel; Basisintervall 0,5 s, Änderungs-/Näheprüfung | Auswahl erst nach Personenanalyse. 0,5 s ist keine 3-Hz-Sicherungsgarantie; zusätzliche Reserven sind bedingt. JPEG-Erzeugung kostet Zeit im Erfassungspfad. |
| [MomentStore](../racevision/moments.py): standardmäßig 40 Reserven/Track, 120 s Medienzeit | Begrenzter Arbeitsspeichervorrat, keine dauerhafte Video-/Crashsicherung. Verdrängung/Verfall können Chancen verlieren; Tracklimit ist kein globales Bytebudget. |
| [BibFlow](../racevision/bib_flow.py): Basisjobs, Reserven und Nachfassen um erste Zahl, ursprüngliche Zeit/Personen im Job | Reserven um ±1 s werden anlassbezogen genutzt; ohne erste Zahl kann diese Gelegenheit ungenutzt bleiben. Vergessen alter Tracks begrenzt Evidenzhaltung. Gespeicherte Boxen beweisen keine richtige physische Identität. |
| [Scheduler](../racevision/scheduler.py): endliche Queue, Basis-/Nachfassklassen, Größen-/Randansicht als `promise`, Verfall/Ersetzung protokolliert | Live höchstens zwei wartende Basisjobs/Track; Ersatz ist kein garantierter Reservetransfer. Größe ist kein Lesbarkeits-/BIB-Nachweis. Defaults 2000 Jobs/300 s, live abweichender Verfall; keine zugesagten Betriebsbudgets. |
| [Live-Worker](../racevision/live.py): OCR in eigenem Thread, Auswertung alter gesicherter Momente während weiterer Beobachtung | CPU-/Lock-Konkurrenz bleibt; LatestFrame kann Bilder vor der Analyse überschreiben. Nach Verlassen ist Verarbeitung möglich, aber durch Verfall/Pruning begrenzt. Bei Runende werden wartende Jobs als `run_ended` übersprungen; kein garantierter Nachlauf oder persistenter Wiederanlauf. |

Runner und andere Flächendetektoren sind mögliche **Priorisierungssignale**,
keine freigegebenen Ausschluss-Gates. Ihre Kosten auf allen Kandidaten samt
Wiederprüfung bei 10:1 sind einzurechnen. PR #52 belegt bessere Flächentreffer,
PR #57 jedoch Mehrkosten und verlorene richtige Meldungen der getesteten
Kombinationen; ein kostengünstiges Relevanzsignal ist damit nicht bewiesen.
Rollenfilter und erfolglose frühere Localizer-Vorfilter nicht ungeprüft wiederholen.
Die ursprünglichen drei Einsatzprofile in [#48](https://github.com/richtertoralf/race-vision/issues/48)
wurden durch Betreiberauftrag vom 2026-10-26 durch universelle Erfassungsbereiche
mit optionalen Bewegungsregeln ersetzt: [Umsetzung](CAPTURE_REGIONS.md).
Die Situationsziele bleiben fachliche Prüffälle, keine drei getrennten Pipelines.

## 4. Messplan und offene Betriebsgrenzen

Die Referenz entsteht **vor** Verfahrensauswahl aus nativen Bildern:
physische Person, echte BIB, korrekt getragen, vollständige Zahl tatsächlich
lesbar, zusammenhängende lesbare Phasen, Pixelgröße, Verdeckung/Unschärfe und
Quellstörungen. Unklare Fälle separat; nicht nach Modellmisserfolg aus dem
Nenner entfernen. Dauerhaft verdeckt/falsch getragen/unlesbar als eigene
Kategorien ausweisen. Neben bekannten Linda-Fehlern unabhängige Personen/Sequenzen
verwenden; automatische Labels ohne visuelle Bestätigung sind keine Ground Truth.

| Kennzahl | Messbare Definition / Bericht |
|---|---|
| Erfassungsmomente | Anzahl unterschiedlicher gesicherter Momente je sichtbarer Referenzperson, pro Sichtintervall und gleitender Sekunde; tatsächliche Abstände, längste Lücke, Quellen-/Analyseverluste. Referenzrelevanz und technische Priorität getrennt. |
| Erfasste lesbare Bewegungsphasen | Phasen mit mindestens einem gesicherten, selbst lesbaren Moment / alle visuell referenzierten lesbaren Phasen. Zusätzlich Anteil lesbarer Zeit mit Erfassung; vollständige Quellphasen prüfen, nicht nur bereits ausgewählte Crops. |
| Richtig erkannte lesbare BIBs | Physische Personenpassagen mit mindestens einer vollständigen richtigen Lesung / alle Passagen mit objektiv lesbarer BIB-Gelegenheit. Separat korrekte personenrichtige bestätigte Meldung bis `D` und absolute Lesungs-/Meldungszahlen; keine Rate aus Teilnehmerlistenabdeckung. |
| Fehler und verlorene Chancen | Jede falsche bestätigte Meldung, falsche Zahl/Teilzahl/Nicht-BIB-Quelle/Fremdperson und Trackübertrag getrennt; Mehrfachmeldungen separat. Fehler nicht durch spätere Korrektur löschen. Verlustkette: lesbar in Quelle → beobachtet → gesichert → erhalten → ausgewertet → richtig gelesen → richtig bestätigt. |
| Stufenkosten | Wall- und CPU-Zeit für Decode, Personenanalyse/Tracking, Auswahl/JPEG-Sicherung, Flächenprüfung, OCR, Zuordnung/Evidenz; CPU-Auslastung, Threads und Peak-RSS einschließlich Kindprozessen. |
| Warteschlange | Zufluss, Bearbeitung, Bestand/Bytes, ältester Job, Höchststand, Verdrängung/Verfall/Abbruch mit Gründen; Anstieg während Laststoß und Abbauzeit danach, unerledigte Arbeit am Ende. |
| Verfügbarkeit | Aufnahme → Sicherung → OCR-Beginn/-Ende → bestätigte Ausgabe, jeweils p50/p95/Maximum; nach Personenaustritt fertiggestellte Fälle separat. Nicht fertiggestellte Fälle bleiben im Nenner. |
| Mehrpersonen-Kapazität | Dieselben Qualitäts-/Phasen-/Latenzmaße je Person bei `N=1,2,3,4` als Prüfpunkten, jeweils ohne und mit `10*N` Nicht-BIB-Personen, zusätzlich überlappend und kurz sichtbar. Keine zugesagte Vierer-Kapazität; keine künstlich vervielfältigten Personen als unabhängige Referenz. |

Die Ski-Hypothese wird bei verschiedenen Phasenlagen und Quellen-Jitter gegen
höhere und adaptive Erfassung verglichen; auch Erstbeobachtung ohne bisherigen
BIB-Hinweis testen. Drei Momente gebündelt in wenigen Millisekunden erfüllen
keine zeitlich verteilte Erfassung. Bei idealen 3 Hz beträgt die Lücke 333 ms:
ein kürzeres lesbares Fenster kann vollständig dazwischenliegen, bei periodischer
Bewegung wiederholt. Das ist ein geometrisches Risiko, **kein gemessener Ski-Verlust**.
Für kurze Sichtintervalle absolute Gelegenheiten/gesicherte Phasen berichten;
keine künstliche Mindestzahl erfolgreicher Lesungen vorgeben.

**Bisheriger Ski-Nachweis:** [Temporale Studie](TEMPORAL_BIB_V1.md) untersucht
Skating, keine verlässlichen Doppelstock-Sichtphasen. Die neue begrenzte
[Quellenprüfung](../review/capture_target_review_20261026/REPORT.md) sichtete
vorab ausgewählte Startaufnahmen: überwiegend Aufstellung, keine belastbare
Phasenreferenz. Sie bestätigt weder die ausreichende noch die unzureichende
Abdeckung durch 3 Hz. Dafür fehlen verifizierte kontinuierliche Doppelstock-
sequenzen mit unabhängiger Lesbarkeitsannotation. Eine höhere/adaptive Frequenz
ist daher zu prüfen, noch nicht als notwendig oder ausreichend festgelegt.

Zielhardware: **Ryzen 5 8500GE, sechs Kerne/zwölf logische CPUs**, historisch
14 GiB RAM. Threadzahl, konkurrierende Last, Quellrate/-größe, Monitor/API und
native Zeitbasis angeben. Erfassungsrate und tatsächlich ausgewählte OCR-Rate
sind getrennte Lasten: viele gesicherte Bilder müssen nicht alle gelesen werden.
Asynchronität kann Laststöße abfangen, aber kein dauerhaftes Kapazitätsdefizit
beseitigen. Mit gemessenem OCR-Zufluss `λ` und Bearbeitungsrate `μ` ist für
Queue-Abbau im längerfristigen Mittel `λ < μ` nötig; Capture-/Speicher-/Analyse-
kosten bleiben zusätzlich zu messen. Ein OCR-Median von 0,14 s aus Live-v2
ersetzt weder Durchsatzmessung noch Kapazitätsnachweis. PR #57 analysierte in
36 s nur 114 beziehungsweise 95/93 Bilder (≈3,17/2,64/2,58 fps); nachgelagerte
Sicherung kann ausgelassene Quellmomente nicht zurückholen. Die getesteten
Varianten belegen daher keine gleichmäßige 3-Hz-Erfassung. Entkopplung allein
beseitigt auch keine Konkurrenz um dieselbe CPU. Isolierte Modellzeiten
verschiedener Threadzahlen/Inputs dürfen nicht zu einem Gesamtbudget addiert werden.

**Vor einer Abnahme festzulegen:** tragfähiges `N`, Aufnahmebedingungen,
Phasenabdeckungs-/Erkennungsziel und Referenzumfang, `D`, `R`, globale Speicher-/
Queue-Grenzen und definierte Laststöße/Dauerlast. Die 3-Hz-Ski-Hypothese ist kein
fester Abnahmewert. Ohne diese Festlegungen nur Teilnachweise ausweisen. Bekannte
Nicht-BIB-/Fremdpersonen-Regressionen müssen im Abnahmesatz ausbleiben; gleichzeitig
richtige Erkennung, kurze/einstellige Fälle und Chancenverluste paarweise gegen
die unveränderte Baseline prüfen. Kein Freigabenachweis allein durch weniger OCR.

## 5. Bewahrte Entscheidungen und Ergebnisse

| Grundlage | Belastbarer Befund und Konsequenz |
|---|---|
| [Holdout v1](HOLDOUT_V1.md) | Bewegungs-Rollengate verliert bei Rollski geschätzt 73 % relevanter geeigneter Tracks, grob 51–87 %; Bildmodell war dabei aus. Kein Beleg für eine verlässliche Rollentrennung, kein erneutes hartes Rollengate. |
| [Relevanz v1](RELEVANCE_V1.md) | Betreiberentscheidung: BIB statt Rolle. Orakel reduziert Last, ist kein implementierbares Signal. Alter Localizer 0,210 s gegenüber V7 0,042 s auf denselben 100 Momenten: als Vorfilter zu teuer. Fehlversuchspause k=3/2s senkt richtige Bestätigungen 27→23; längere Pausen verlieren mehr. |
| [E1](E1_V1.md) | V7/exact2 nach Vorabregeln verworfen: vier Personen mit falscher Bestätigung gegenüber einer Person in der langsamen Basis; weniger falsche Ausgaben durch kaum ausgeführte richtige Lesungen ist kein ausreichender Maßstab. Korrekte einstellige BIBs dürfen nicht mit Teilzahlen verwechselt werden. |
| [Live-v2](LIVE_TEST_V2.md) | Gemeinsamer CPU-Betrieb technisch belegt, etwa 4,1 Analyse-fps/0,14 s OCR-Median, Qualitätsmaßstab verfehlt. Querungszone und −3/+2-s-Fenster sind versuchsspezifisch; kein allgemeines Vorstart-/Strecken-/Skilanglaufrezept und kein allgemeiner Nachweis gesicherter lesbarer Bewegungsphasen. |
| [PR #50](https://github.com/richtertoralf/race-vision/pull/50), [Bericht](LINDA_AGGREGATION_COMPARISON.md) | Exakte Konkurrenz verhindert bekannte falsche Bestätigungen und verliert richtige. Im gezielten Prüfbestand 23 richtige/24 falsche Prüfbestätigungen bei v3 gegenüber 13/4 im ersten Experiment; keine Gesamtfehlerquote und kein produktiver neuer Standard. |
| [PR #51](https://github.com/richtertoralf/race-vision/pull/51), [#52](https://github.com/richtertoralf/race-vision/pull/52), [Detektorvergleich](LINDA_DETECTOR_COMPARISON_20261026.md) | Größerer Personencrop hilft Lokalisierung. Runner RGB 28/32 BIB-Flächen und ein Vorschlag auf 18 Negativfenstern, Referenz 20/32 und neun; isoliert 119 ms/255 MiB gegenüber 345 ms/719 MiB bei zwei Threads. Nano schneller (53 ms), aber 5/32. Weder OCR-/Personensicherheit noch billige Lastselektion bewiesen; Aufruf je Person kostet bei 10:1 selbst viel. |
| [PR #54](https://github.com/richtertoralf/race-vision/pull/54) | Verbindliche [Experimentrichtlinie](EXPERIMENT_POLICY.md): auch negative Resultate, Referenzen, Kosten und Wiederherstellungsgrenzen erhalten. #53 ist das Sicherungs-Issue. |
| [PR #55](https://github.com/richtertoralf/race-vision/pull/55), [Zuordnungsprobe](LINDA_OWNERSHIP_PROBE_20261026.md) | Eindeutiger Halter beseitigt nicht alle Hintergrundfehler; Objektfilter entfernt Fehlquellen, verliert aber eine echte gefaltete Fläche. Geometrische Personenbox ist kein Körper-/Eigentumsbeweis. |
| [PR #57](https://github.com/richtertoralf/race-vision/pull/57), [Bericht am geprüften Commit](https://github.com/richtertoralf/race-vision/blob/2948e765ec94bb52bd6a4f3197226b6d2061c284/docs/LINDA_COMBINED_BENCHMARK_20261026.md) | Gate/exakt/eindeutig senkt falsche Meldungen 6→1, passende Track/BIB-Paare 18→17, verliert 13; native passende Quellmeldungen 5→1/3, CPU +11–12 %, RAM +116–121 MiB. Trackwechsel vor Ausgabe und übersehene echte 1 belegt. Keine Gesamtverbesserung freigegeben; direkte Crop-OCR verschlechtert richtige Bestätigungen. |


Ergänzend: [Dichte Queries](DENSE_QUERIES_V1.md) belegt den Nutzen früher
gesicherter Nachbarmomente, aber auch Fehler und große Verzögerungen bei zu
viel Nachfassen. [Live-v2](LIVE_TEST_V2.md) hielt bereits Bilder vor einer
Querung vor. Diese Versuche begründen Wiederverwendung, keine neue Pipeline
und keine pauschale Frequenzempfehlung. Historische Laufzeiten/Nachläufe bleiben
Versuchsergebnisse, keine verbindliche Echtzeit- oder Nachlaufanforderung.

PR #50/#57 sind am Prüfstand offen, #51/#52/#54/#55 in `main`; #56 ist ein
Issue, kein abgeschlossener Segmentierungsversuch. Prüfstand: `main`
`82fb5dba97b0b55c687f5fd0899087b75551dfbe`, PR50
`29c3c97e3c5e4e9d9408f50612b60b19fdfa98ad`, PR57
`2948e765ec94bb52bd6a4f3197226b6d2061c284`.

## 6. Bestehende Aufgaben statt neuer Parallelaufträge

| Issues | Nächste zu beantwortende Frage |
|---|---|
| [#5](https://github.com/richtertoralf/race-vision/issues/5), [#40](https://github.com/richtertoralf/race-vision/issues/40) | Welche nativen Ski-Sichtphasen und physischen Identitäten sind verlässlich referenziert? Welche Gelegenheiten gehen zwischen Quelle, Sicherung und OCR verloren? |
| [#42](https://github.com/richtertoralf/race-vision/issues/42) | Spart ein Flächenhinweis bei 10:1 einschließlich Prüfung/Wiederprüfung Rechenzeit, ohne lesbare Phasen auszulassen? |
| [#41](https://github.com/richtertoralf/race-vision/issues/41), [#43](https://github.com/richtertoralf/race-vision/issues/43), [#56](https://github.com/richtertoralf/race-vision/issues/56) | Wie bleiben vollständige Zahl, tatsächliche Trägerperson und ursprüngliche Identität auch nach verspäteter Verarbeitung abgesichert? |
| [#45](https://github.com/richtertoralf/race-vision/issues/45) | Welche gesicherten lesbaren Momente scheitern an Crop/OCR, etwa die echte 1, und welche fehlen bereits durch Auswahl/Überlast? |
| [#46](https://github.com/richtertoralf/race-vision/issues/46) | Welche situationsabhängige Erfassung, `N/D/R` und endlichen Puffer erfüllen Qualität und Kapazität zusammen? Wie schnell wird eine Laststoß-Queue wieder abgebaut? |

[#44](https://github.com/richtertoralf/race-vision/issues/44) bleibt zunächst
Schattenprofil, #48 universelle Erfassungsbereiche mit bewahrtem historischem Profilentwurf. Die [Experimentrichtlinie](EXPERIMENT_POLICY.md)
gilt unverändert. **Dieser PR korrigiert Ziele und Issue-Anforderungen und prüft
vorhandenes Material; keine produktiven Code-, Modell-, Scheduler- oder
Konfigurationsänderungen, keine neue Inferenz.**
