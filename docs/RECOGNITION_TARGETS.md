# Verbindliche Zielstellung der BIB-Erkennung

Stand **2026-10-26**, Betreiberauftrag nach Linda; primärer Ort für künftige
fachliche Anforderungen und Abnahmeregeln. **Zielbild, keine Einsatzfreigabe.**
Historische Messungen, Freigaben und verworfene Experimente bleiben unverändert
im [Untersuchungsregister](ENTWICKLUNGSSTAND.md). Die
[Capability Matrix](RACE_VISION_CAPABILITY_MATRIX.md) beschreibt den belegten
Betriebsumfang, dieses Dokument die künftig zu erreichende Leistung.

## 1. Feste Anforderungen und offene Zielwerte

| Verbindlich | Noch zu validieren, vor einem Abnahmetest festzulegen |
|---|---|
| Eine Instanz verarbeitet genau einen Videostream; lokale CPU-Nutzung ohne verpflichtenden Cloud-KI-Dienst. | Tragfähige Anzahl gleichzeitig relevanter Personen `N` auf der Ziel-CPU, je Quellen-/Sichtbarkeitsbedingung. Kein Versprechen einer unbegrenzten Personenzahl. |
| Mindestens **drei erfolgreiche vollständige BIB-Lesungen pro Sekunde und relevanter Person**, sofern die Quelle genügend verschiedene lesbare Beobachtungen enthält. | Erreichbarkeit dieser festen Erfolgsrate; nötige Versuchsdichte und sichere Betriebsgrenzen. Die Rate darf nicht nachträglich auf drei Versuche oder drei Analysebilder umgedeutet werden. |
| Einzelpersonen, mehrere gleichzeitige Sportler, Überlappung/Verdeckung/Positionswechsel und bis **10:1** Zuschauer/Offizielle zu relevanten Personen gehören zum Prüfumfang. | Größere Dichten, Bild-/Zifferngrößen, Perspektive, Kompression, Licht und Sichtdauern, für die das Ziel tatsächlich belegt wird. |
| Kurz sichtbare, gefaltete und ein-/zweistellige BIBs bleiben gültige Fälle; Brust/Bauch/Rücken/Bein je tatsächlich sichtbarem Material. | Maximal zulässiges Bildalter `L`, Frist bis erster Lesung/Bestätigung und maximale erneute Prüfwartezeit `R` für zurückgestellte Kandidaten. Keine aus Consumer-Puffern abgeleitete Live-Freigabe. |
| Keine bestätigte BIB aus Kennzeichen/Kleidungszahlen/Hintergrund; richtige vollständige Zahl **und** richtige physische Person erforderlich. Keine Übertragung fremder Evidenz bei Trackwechsel. | Umfang einer unabhängigen Referenz, statistische Unsicherheit und zusätzliche globale Qualitätsgrenzen; keine behauptete Nullfehlerrate aus null Fehlern in einer kleinen Stichprobe. |
| Unsichere Relevanz bewirkt keinen endgültigen Ausschluss. Weniger Falschmeldungen durch verlorene richtige Lesungen allein ist keine Verbesserung. | Konkrete Priorisierung und Wiederprüfung samt nachgewiesener Kostenersparnis. Hier wird keine Regel implementiert oder ausgewählt. |

Noch offene Werte sind keine Absenkung der festen Anforderungen. Ein Lauf
kann Teilnachweise liefern; ohne vorab festgelegtes `N`, `L`, `R`, Referenz und
Quellbedingungen gibt es keine vollständige Zielerfüllungs- oder Freigabeaussage.

## 2. Was genau gezählt wird

| Größe | Zähleinheit und Grenze |
|---|---|
| Analysiertes Videobild | Quellbild, auf dem die Personenpipeline läuft; ein Bild kann mehrere Personen enthalten. Analyse-fps sind keine BIB-Leserate. |
| OCR-Versuch | Tatsächlich ausgeführte Verarbeitung eines Personen-/BIB-Ausschnitts. Leer, falsch, Teilzahl und Wiederholung bleiben Versuche, keine Erfolge. |
| Erfolgreiche BIB-Lesung | Vollständige exakte gedruckte Zahl an einer visuell referenzierten BIB der **richtigen physischen Person**, aus einer eigenen Quellbeobachtung. Ungeklärte Herkunft/Identität ist kein Erfolg. |
| Bestätigte BIB-Meldung | Zeitlich verfügbarer Ausgabeübergang nach Evidenzprüfung; `plausible` bezeichnet heute eine technische Regel, keine erwiesene Richtigkeit. Drei Lesungen verlangen nicht drei identische Ausgabemeldungen. |
| Durchlaufereignis | Referenziertes Auftreten/Passieren einer realen Person; weder Track-ID noch BIB-String allein beweist einen eigenen Durchlauf. |

Deduplizierung je physischer Person und Quellbeobachtung: mehrere Crops,
Skalierungen, OCR-Varianten oder Hypothesen desselben Bildes zählen höchstens
einmal. Wiederholte Standbilder/dupliziertes Quellmaterial erzeugen keine neuen
unabhängigen Lesungen. Echte zeitverschiedene Aufnahmen können verschiedene
Beobachtungen sein; ihre OCR-Fehler sind trotzdem nicht statistisch unabhängig.
Trackfragmente vervielfachen weder Personen noch die Erfolgszahl. Bloßes
Fortschreiben einer bekannten Track-/Profilnummer ist keine neue Lesung.

**Prüfdefinition der drei Lesungen:** Medienzeit und Verarbeitungs-/Wissenszeit
getrennt erhalten. Für jede Referenzperson in jedem vollständig lesbaren,
gleitenden Einsekundenfenster müssen mindestens drei eigene, richtige
Quellbeobachtungen erfolgreich gelesen werden. Das Ergebnis jedes Fensters
muss spätestens bis Fensterende plus dem **vorab** festgelegten Budget `L`
vorliegen. Zusätzlich darf **jede gezählte Lesung** zwischen ihrem Quellzeitpunkt
und tatsächlicher Fertigstellung höchstens `L` alt sein; Alter und längste
Erfolgslücke berichten. Quell-PTS und reale Verarbeitungsuhr nachvollziehbar
zuordnen; eine am Clipende eingefrorene Live-Edge ersetzt keine Fertigstellungszeit.
Unbegrenzter Nachlauf oder nur hohe Offline-Durchsatzwerte bestehen
diesen Live-Nachweis nicht. Bereits bestätigte Personen bleiben im Leseraten-
Nenner, solange die Bedingung gilt; Meldungen dürfen dedupliziert bleiben.

Für kurze zusammenhängende lesbare Intervalle `0 < T < 1 s` gilt als
zählbare Konkretisierung `ceil(3*T)` erfolgreiche eigene Beobachtungen, soweit
diese in der Quelle vorhanden sind; absolute Anzahl, `T`, erste Lesung und
Ausgabealter gesondert berichten. Fehlen schon quellseitig genügend verschiedene
lesbare Bilder, ist das Ziel für diesen Fall nicht erfüllbar: separat ausweisen,
keine bestandene Rate behaupten. Eine einzelne richtige Lesung darf vorläufig
bleiben; Kurzsichtbarkeit legitimiert keine unsichere Bestätigung.

„Hinreichend sichtbar/lesbar“ bestimmen **modellunabhängige visuelle Urteile**
auf nativen Frames: vollständige Ziffern lesbar, echte BIB und Person eindeutig.
Zeitintervalle, BIB-/Ziffernpixelgröße, Unschärfe, Verdeckung und Grenzfälle
mitführen. Kein Mindestmaß aus bisherigen 90/150/400-px-Personenfiltern ableiten.
Auch vom Detektor verpasste Referenzpersonen zählen; unklare Fälle getrennt,
nicht nach Modellmisserfolg aus dem Nenner entfernen. Unterbrochene Sichtbarkeit
wird je lesbarem Teilintervall bewertet, nicht als durchgehend lesbar fingiert.

## 3. Relevanz: Ressourcen verteilen, Chancen erhalten

Maßgeblich ist **mögliche sichtbare BIB**, nicht Sportlerrolle, Bewegung oder
Teilnehmerlistenstatus. Eine BIB-tragende Person am Rand kann relevant sein;
ob eine Beobachtung zum Wettkampf-/Zielereignis gehört, ist eine eigene Frage.
„Noch keine BIB gesehen“ bedeutet unbekannt, nicht „trägt keine BIB“.

| Entscheidung | Zulässige Bedeutung / erforderlicher Nachweis |
|---|---|
| Priorisieren | Vielversprechender aktueller BIB-/Qualitätshinweis erhält bevorzugte Bearbeitung. Weder Objekt- noch Personensicherheit dadurch bestätigt. |
| Zeitweise zurückstellen | Fehlender/unsicherer Hinweis senkt vorübergehend die Priorität. Erneute Prüfung spätestens innerhalb des festgelegten `R`, Reaktion auf neue Ansicht/Sichtbarkeit und keine dauerhafte Verdrängung nachweisen. |
| Vollständig ausschließen | Kein endgültiges Aussondern aufgrund unsicherer Rolle, Größe, fehlendem Flächentreffer oder erfolgloser OCR. Ein aktuell nicht prüfbares Bild darf entfallen; die spätere Personchance bleibt erhalten. |

Eine frühere BIB ist keine dauerhafte Identitätsgarantie derselben Track-ID.
Neue Flächendetektoren sind **Kandidaten für ein Priorisierungssignal**, kein
freigegebenes Ausschluss-Gate. Gemessen werden müssen Gesamtgewinn einschließlich
aller Prüfaufrufe auf den zehnfachen Nicht-BIB-Anteil, zusätzliche CPU/RAM,
verpasste kurze Fenster, Erstlese-/Wiederprüfzeit und Fehlpriorisierung.
Ein Signal spart erst Ressourcen, wenn seine gesamten zusätzlichen Prüf-/
Wiederprüfkosten kleiner sind als die tatsächlich vermiedenen OCR-Kosten,
bei erhaltener richtiger Abdeckung. Für Runner ist das bisher nicht belegt;
PR #57 belegt Mehrkosten der getesteten Kombinationen.
Isolierte Modellzeiten mit zwei Threads aus PR #52 dürfen nicht zu OCR-Zeiten
anderer Eingaben/Threadzahlen addiert und als Gesamtbudget ausgegeben werden.
Signalbudget und explizite Wiederprüfung sind offene Anforderungen, kein
Beschluss für flächendeckende Runner-Aufrufe oder einen neuen Scheduler.

## 4. CPU-Machbarkeit: notwendiges Budget, noch kein Leistungsnachweis

Referenzhardware: **ThinkCentre M75q Gen 5, Ryzen 5 8500GE, sechs Kerne /
zwölf logische CPUs**, CPU-Inferenz, dokumentierte Threadzahl und verfügbare
RAM-Menge (historische Referenz: 14 GiB); keine iGPU-Beschleunigung unterstellen.
Der Nachweis umfasst Decoder,
Personendetektion/Tracking, Relevanzprüfung, OCR/Zuordnung/Evidenz und den
jeweils angegebenen API-/Monitorbetrieb, Konkurrenz und Speichergrenzen.

`N` zählt gleichzeitig lesbare Referenzpersonen; weitere verdeckte/mögliche
BIBs bleiben zusätzliche Kandidatenlast. Mit `p` als unbekanntem Anteil
vollständiger richtiger Lesungen pro Versuch gilt für getrennte Personenversuche
mit höchstens einem zählbaren Personenerfolg je Versuch: bereits im idealisierten
Mittel sind mindestens `3*N/p` Versuche/s erforderlich.
Für einen sequenziellen Leser mit **angenommen konstanten** 0,14 s je Versuch:

| Gleichzeitig relevante Personen `N` | Mindestversuche/s bei `p=1` | Idealisierte Belegung des sequenziellen Lesers |
|---|---:|---|
| 1 | 3 | Rechenbeispiel: 0,42 s pro Sekunde; grundsätzlich plausibel, Zielerfüllung unbewiesen. |
| 2 | 6 | Rechenbeispiel: 0,84 s; sehr knapp, bei `p=0,8` schon 1,05 s. |
| 3 / 4 | 9 / 12 | Rechenbeispiel: 1,26 /1,68 s; für diesen sequenziellen Leser über Budget. |

**Keine gemessenen Kapazitätsgrenzen:** 0,14 s ist aus Live-v2 ein Median,
kein konstanter Mittelwert; `p` wurde für das neue Ziel nicht bestimmt. Die
Live-v2-Zeit nutzt bereits sechs Torch-Threads; zwölf logische CPUs vervielfachen
den Durchsatz nicht automatisch.
Detektion, zusätzliche Flächenprüfung, Hintergrundversuche und Latenzspitzen
fehlen im Rechenbeispiel. Andere Parallelität wird hier weder eingeführt noch
als kostenloser Ausweg vorausgesetzt. Ein oder zwei Personen sind damit nicht
freigegeben, drei Personen sind nicht als hardwarebedingt unmöglich bewiesen.

Vorhandene CapturePolicy liefert Basisaufträge frühestens alle 0,5 s und
bei ähnlicher Ansicht erst später; Reserve/Nachfassen sind zusätzliche,
anlassbezogene Chancen, keine kontinuierliche Drei-Lesungen-Garantie
([Code](../racevision/moments.py), [BibFlow](../racevision/bib_flow.py)).
Auch das historische 1/3-s-Auswahlintervall bei etwa 4,1 Analyse-fps beweist
keine 3 Hz. In PR #57 liegen native Gesamtanalysewerte nur bei 114/36 ≈3,17
bzw. 95/36 ≈2,64 und 93/36 ≈2,58 Bildern/s; Mittelwerte beweisen weder
per-Person-Erfolge noch Ausschluss jeder schlechten Einsekundenphase.

## 5. Frühere Entscheidungen und heutige Komponentengrenzen

| Grundlage | Belastbarer Befund und Konsequenz |
|---|---|
| [Holdout v1](HOLDOUT_V1.md) | Bewegungs-Rollengate verliert bei Rollski geschätzt 73 % relevanter geeigneter Tracks, grob 51–87 %; Bildmodell war dabei aus. Kein Beleg für eine verlässliche Rollentrennung, kein erneutes hartes Rollengate. |
| [Relevanz v1](RELEVANCE_V1.md) | Betreiberentscheidung: BIB statt Rolle. Orakel reduziert Last, ist kein implementierbares Signal. Alter Localizer 0,210 s gegenüber V7 0,042 s auf denselben 100 Momenten: als Vorfilter zu teuer. Fehlversuchspause k=3/2s senkt richtige Bestätigungen 27→23; längere Pausen verlieren mehr. |
| [E1](E1_V1.md) | V7/exact2 nach Vorabregeln verworfen: vier Personen mit falscher Bestätigung gegenüber einer Person in der langsamen Basis; weniger falsche Ausgaben durch kaum ausgeführte richtige Lesungen ist kein ausreichender Maßstab. Korrekte einstellige BIBs dürfen nicht mit Teilzahlen verwechselt werden. |
| [Live-v2](LIVE_TEST_V2.md) | Gemeinsamer CPU-Betrieb technisch belegt, etwa 4,1 Analyse-fps/0,14 s OCR-Median, Qualitätsmaßstab verfehlt. Querungszone und −3/+2-s-Fenster sind versuchsspezifisch; kein allgemeines Vorstart-/Strecken-/Skilanglaufrezept und kein Drei-Erfolgslesungen-Nachweis. |
| [PR #50](https://github.com/richtertoralf/race-vision/pull/50), [Bericht](LINDA_AGGREGATION_COMPARISON.md) | Exakte Konkurrenz verhindert bekannte falsche Bestätigungen und verliert richtige. Im gezielten Prüfbestand 23 richtige/24 falsche Prüfbestätigungen bei v3 gegenüber 13/4 im ersten Experiment; keine Gesamtfehlerquote und kein produktiver neuer Standard. |
| [PR #51](https://github.com/richtertoralf/race-vision/pull/51), [#52](https://github.com/richtertoralf/race-vision/pull/52), [Detektorvergleich](LINDA_DETECTOR_COMPARISON_20261026.md) | Größerer Personencrop hilft Lokalisierung. Runner RGB 28/32 BIB-Flächen und ein Vorschlag auf 18 Negativfenstern, Referenz 20/32 und neun; isoliert 119 ms/255 MiB gegenüber 345 ms/719 MiB bei zwei Threads. Nano schneller (53 ms), aber 5/32. Weder OCR-/Personensicherheit noch billige Lastselektion bewiesen; Aufruf je Person kostet bei 10:1 selbst viel. |
| [PR #54](https://github.com/richtertoralf/race-vision/pull/54) | Verbindliche [Experimentrichtlinie](EXPERIMENT_POLICY.md): auch negative Resultate, Referenzen, Kosten und Wiederherstellungsgrenzen erhalten. #53 ist das Sicherungs-Issue. |
| [PR #55](https://github.com/richtertoralf/race-vision/pull/55), [Zuordnungsprobe](LINDA_OWNERSHIP_PROBE_20261026.md) | Eindeutiger Halter beseitigt nicht alle Hintergrundfehler; Objektfilter entfernt Fehlquellen, verliert aber eine echte gefaltete Fläche. Geometrische Personenbox ist kein Körper-/Eigentumsbeweis. |
| [PR #57](https://github.com/richtertoralf/race-vision/pull/57), [Bericht am geprüften Commit](https://github.com/richtertoralf/race-vision/blob/2948e765ec94bb52bd6a4f3197226b6d2061c284/docs/LINDA_COMBINED_BENCHMARK_20261026.md) | Gate/exakt/eindeutig senkt falsche Meldungen 6→1, passende Track/BIB-Paare 18→17, verliert 13; native passende Quellmeldungen 5→1/3, CPU +11–12 %, RAM +116–121 MiB. Trackwechsel vor Ausgabe und übersehene echte 1 belegt. Keine Gesamtverbesserung freigegeben; direkte Crop-OCR verschlechtert richtige Bestätigungen. |

PR #50 und #57 sind am Prüfstand offen; #51/#52/#54/#55 in `main`.
#56 ist ein **Issue** zur Offline-Prüfung sichtbarer Körperregionen, kein
abgeschlossener Segmentierungsversuch. Es liefert noch keinen billigen oder
sicheren Relevanzfilter. Historische Aussage „feste höhere Frequenz hilft
nicht“ betrifft die damalige Versuchsstrategie; die neue feste **Erfolgsrate**
legt weder pauschale OCR-Abtastung noch einen technischen Lösungsweg fest.

## 6. Nachweise und nächste offene Fragen

Vor der nächsten technischen Änderung unter #40/#46 einen vorab eingefrorenen
Vergleich planen: `N=1,2,3,4` als **Prüfpunkte, keine zugesagte Vierer-Kapazität**;
je ohne Zuschauer und mit `10*N` gleichzeitig sichtbaren Nicht-BIB-Personen
(eine Gesamtszene mit `11*N` Personen, keine vervielfältigten Kopien derselben Person),
zusätzlich Überlappung/Identitätswechsel und kurze Ski-/Ein-/Zweistellerfälle.
Quellenrate, Pixelmaße, lesbare Zeitintervalle, N/Dichte und Körperansichten
annotieren; native Zeitbasis, L/R, CPU-/RAM-Budget, Warm-/Kaltstart und Testdauer
vorher festlegen. Rückstellungen dürfen kurze echte Sichtfenster nicht systematisch
auslassen; deren Verlust zählt auch bei späterer Wiederprüfung.
Dauerlast muss eine wachsende Queue und später nachgeholte Erfolge erkennen.

Pro physischer Referenzperson und Zeitfenster: eigene Quellframes, Sichtbarkeit,
Versuche, korrekte vollständige Lesungen, verpasste Chancen, Erstlesezeit,
Erfolgslücken und Verfügbarkeit. Zusätzlich jede richtige/falsche/unklare
bestätigte Meldung, fremde Zuordnung und verlorene frühere richtige Meldung;
CPU-Zeit/Auslastung, Peak-RSS einschließlich Kinder, Dienst-/Wartealter p50/p95,
maximale Queue und Rückstellungen/Verfall. Ungeprüfte Fälle separat.

**Qualitätsfreigabe:** Bekannte Kennzeichen-/Kleidungs-/Fremdpersonen- und
Identitätswechsel-Regressionen dürfen im Abnahmesatz nicht bestätigt werden.
Gleichzeitig richtige Abdeckung, kurze/einstellige Fälle und rechtzeitige
Erfolgsrate paarweise gegen unveränderte Baseline prüfen. Unterlassen zählt
als verlorene Chance, nicht korrigierte Lesung; ein Falschmeldungsrückgang
allein genügt nicht. Neue unabhängige Sequenzen/Personen neben Linda-Entwicklungs-
fehlern, visuell geprüfte Referenz und Unsicherheit sind Pflicht. Kein Go aus
Agentenlabels oder Modellresultaten allein; keine rückwirkende Heilung früherer
falscher Ausgaben. Für breite Aussagen fehlen weiter belastbare Referenzen.

| Offene Frage / vorhandenes Issue | Erforderliche Klärung vor Implementierungsentscheidung |
|---|---|
| [#40](https://github.com/richtertoralf/race-vision/issues/40), [#5](https://github.com/richtertoralf/race-vision/issues/5) | Wo gibt es native, zeitlich annotierte BIB-Sichtbarkeit samt physischer Identität, insbesondere kurz/einstellig? Geometrische M3-Fenster sind keine Lesbarkeitswahrheit. |
| [#42](https://github.com/richtertoralf/race-vision/issues/42) | Spart ein Flächenhinweis einschließlich aller Prüf-/Wiederholkosten tatsächlich OCR-Arbeit, ohne kurze positive Chancen zu verlieren? Wie groß ist R? Keine Wiederholung des alten Localizer-Gates ohne neuen Nachweis. |
| [#41](https://github.com/richtertoralf/race-vision/issues/41), [#43](https://github.com/richtertoralf/race-vision/issues/43), [#56](https://github.com/richtertoralf/race-vision/issues/56) | Wie werden vollständige Zahl, wirkliche Trägerperson und zeitliche Identität unabhängig abgesichert, ohne dass ein Objekt-/Körperhinweis falsche Sicherheit erzeugt? |
| [#45](https://github.com/richtertoralf/race-vision/issues/45) | Warum bleibt sichtbare 1 schon vor Aggregation ohne Evidenz; welche Crop-/Zeit-/Quellbedingungen ermöglichen drei vollständige Erfolge statt nur Versuche? |
| [#46](https://github.com/richtertoralf/race-vision/issues/46) | Welches N/L/R und welches CPU-/RAM-/Quellprofil erfüllen gleichzeitig Rate und Qualität? Grenzfälle und Nicht-Erfüllung offenlegen; keine Hardwarefreigabe allein aus dem Budgetmodell. |

Bestehende Issues werden ergänzt; keine doppelte Scheduler-/Architekturstudie.
[#44](https://github.com/richtertoralf/race-vision/issues/44) bleibt zunächst
Schattenprofil, [#48](https://github.com/richtertoralf/race-vision/issues/48)
spätere Einsatzprofile. **Dieser Arbeitsschritt ändert nur Ziel/Dokumentation
und Issue-Anforderungen: keine Modelle, Scheduler-Optimierung oder Produktivcode.**

Prüfstand: `main` 82fb5dba97b0b55c687f5fd0899087b75551dfbe,
PR50 `29c3c97e3c5e4e9d9408f50612b60b19fdfa98ad`, PR57
`2948e765ec94bb52bd6a4f3197226b6d2061c284`. Reine Auswertung vorhandener
Berichte/Code/GitHub-Stände; keine neuen Versuche oder Modellmessungen.
