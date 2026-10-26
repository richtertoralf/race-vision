# Linda: kombinierte BIB-Erkennung, 2026-10-26

**Bewertet, ausschließlich offline; #41–#43; [PR #57](https://github.com/richtertoralf/race-vision/pull/57).** Runner-ONNX ist weiterhin ein
vielversprechender Flächendetektor. Keine getestete Kombination rechtfertigt
jedoch einen Wechsel des produktiven Standards oder einen unbeaufsichtigten
Praxistest: Falschmeldungen sinken in der gemeinsamen Bildfolge, richtige
Bestätigungen gehen verloren; unter tatsächlicher CPU-Konkurrenz fällt die
Zahl richtiger Meldungen zusätzlich. Sichere Personenidentität bleibt offen.

## Ausgangspunkt und überprüfte Voraussetzungen

Basis ist `main` **82fb5dba97b0b55c687f5fd0899087b75551dfbe**, nach den
abgeschlossenen PRs [#51](https://github.com/richtertoralf/race-vision/pull/51),
[#52](https://github.com/richtertoralf/race-vision/pull/52) und
[#55](https://github.com/richtertoralf/race-vision/pull/55). Zehn zentrale
Laufzeitdateien wurden gegen den archivierten installierten Linda-Code
bytegleich geprüft: Leser, BibFlow, Aggregation, Zuordnung, Momente,
Scheduler, LiveService, Pipeline, Detektor und ByteTrack. Nachweis:
[`linda-code-identity.json`](../review/linda_combined_results/20261026/linda-code-identity.json).
Der Versuch verändert weder `racevision/` noch die produktive Konfiguration.

Das ist eine **neue Verarbeitung des Linda-Videos mit unveränderter
Referenzimplementierung**, keine bitgenaue Wiederholung aller historischen
Linda-Meldungen. Leere Clipzustände, neue Laufplanung, historische Floatzustände
und nicht vollständig gesicherte damalige Gewichtsidentitäten begrenzen den
Vergleich. Die ursprünglichen Meldungen und PR-50-Ergebnisse bleiben erhalten.

Versuchsplan, Änderungen der Auswahl und zweite Entwicklungsrunde:
[Protokoll](LINDA_COMBINED_PROTOCOL_20261026.md),
[Plan](../review/linda_combined_results/20261026/plan.json),
[Amendment](../review/linda_combined_results/20261026/round2-amendment.json).
Vor OCR-Inferenz eingefrorene Grundlage: **13 × 12 s, 624 native RGB-Bilder
bei 4 Hz**; eine gemeinsame neue Personendetektion/Deduplizierung/ByteTrack-Spur.
D01–D08 diagnostisch, D01/D08 benachbart mit denselben Personen. I01–I04 sind
vier neue, nach Zeit/Hash und Abstand ausgewählte, unverändert behaltene
Fenster; überwiegend Zuschauer/Hintergrund. I05 wurde separat nach sichtbarer
Papier-BIB ausgewählt: ein kurzer Durchlauf mit BIB **409**, ungefähr eine
Sekunde sichtbar. Nur ein zusätzlicher positiver Fall, keine ausreichend große
unabhängige Qualitätsstichprobe; zeitlicher Abstand garantiert keine neue Person.
Kein Training, keine Anpassung anhand von BIB-Werten, keine Startlistenfilter.

Agentengestützte visuelle Einzelprüfung, keine unabhängige Doppelannotation:
23 deklarierende Track-Referenzen mit großen Körperansichten, Anfang/Ende-
Kontrolle, zusätzliche Prüfung aller 16 verschiedenen fraglichen Quellmomente,
aller neun nativen Ausgabefälle und der übersehenen BIB 1.
[Referenz v1](../review/linda_combined_results/20261026/manual-track-reference-v1.json)
bleibt unverändert; das
[Korrektur-/Grenzenaddendum](../review/linda_combined_results/20261026/visual-review-addendum.json)
präzisiert gemischte Tracks und ersetzt keine alten Bytes. Nicht jede sichtbare
Person wurde vollständig annotiert. Daher **keine globale Precision/Recall,
keine Zählung aller tatsächlichen Athleten/Durchläufe**.

## Varianten und Zähleinheiten

Alle Varianten verwenden dieselbe DB-MobileNet@384/PARSeq-OCR. Runner läuft
RGB mit Score 0,25, höchstens drei Flächen je Personencrop. Das vorhandene
Moment speichert bereits den größeren Personencrop mit Rand; Runner sieht
diesen, die Referenz-OCR intern den bisherigen Torso. Direkte Flächen-OCR
bekommt 10 % Rand, mindestens 2 Pixel; keine zusätzliche Entzerrung.

- **Gate:** bisherige OCR, nur Wörter mit mindestens 50 % Überdeckung durch
  einen Runner-Vorschlag weitergeben.
- **Crop:** gleiche OCR auf vorgeschlagener BIB-Fläche statt Torso.
- **Exakt:** höchste exakte Scores pro Medienbild; vollständige Zahlen
  konkurrieren, Teilablesungen bestätigen keine längere Zahl. Bestehende
  Parameter 0,5 / zwei Bilder / Faktor 2 bleiben; kein zusätzlicher
  Zwei-Bilder-Vorsprung aus dem ersten PR-50-Versuch.
- **Eindeutig:** mehrere geometrische Torsohalter bleiben unsicher. Das
  beweist weder Objektart noch stabile Trackidentität.
- **Anker/Fallback:** Bestätigung erfordert zusätzlich einen bereits bekannten
  flächengestützten Hinweis derselben vollständigen Zahl. Ohne Vorschlag
  bleibt bisherige OCR vorläufig erhalten. **Softgate** behält alle bisherigen
  OCR-Wörter, markiert geometrisch gestützte Wörter zusätzlich als BIB-Hinweis.
  Modellhinweise sind keine visuelle Wahrheit.

Gezählt wird jeder tatsächliche Übergang `bib_plausible`, einschließlich
zwischenzeitlicher Falschbestätigung und späterer Korrektur. „Passend“ unten
bedeutet numerisch passend zur visuell überprüften Quell-/Trackphase; dies
beweist **keine durchgängig richtige Personenzuordnung**. Ein Track/BIB-Paar
ist keine eindeutige physische Person; Lesungen und Durchläufe werden nicht
als Meldungen mitgezählt. Die Baseline hat 19 passende Meldungen, aber nur
18 unterschiedliche passende Track/BIB-Paare: 212 wird nach falschem 2121
erneut richtig bestätigt.

## Gemeinsame Bildfolge: tatsächliche plausible Meldungen

Die Capture-Uhr nimmt die gemeinsame Spur ohne zusätzliche Detektionslatenz
an. Ein einzelner Worker verwendet gemessene OCR-/Runner-Dienstzeiten;
Ergebnisse werden erst bei Fertigstellung angewandt. Höchstens 15 s Nachlauf.
Das ist ein kausaler Qualitätsvergleich, kein Echtzeitdurchsatznachweis.

| Kombination | Passende Zahlenmeldungen | Falsche | Unklar | Passende Track/BIB-Paare | Erforderliche Extraktor-CPU, s |
|---|---:|---:|---:|---:|---:|
| Unveränderte v3 | 19 | 6 | 1 | 18 | 273,0 |
| Runner-Gate + v3 | 17 | 4 | 1 | 17 | 553,2 |
| Runner-Crop + v3 | 12 | 4 | 0 | 12 | 437,3 |
| Runner-Crop + exakt | 9 | 4 | 0 | 9 | 449,5 |
| Runner-Crop + exakt + eindeutig | 10 | 3 | 0 | 10 | 445,2 |
| Crop/Fallback + Anker + exakt + eindeutig | 9 | 4 | 0 | 9 | 615,2 |
| Runner-Gate + exakt + eindeutig, Runde 2 | 17 | 1 | 0 | 17 | 565,8 |
| Runner-Softgate + Anker + exakt + eindeutig, Runde 2 | 16 | 2 | 0 | 16 | 600,7 |

Detaillierte einzelne Meldungen einschließlich Quellzeit, Verfügbarkeitszeit,
Track und Urteil:
[CSV](../review/linda_combined_results/20261026/quality-declarations.csv),
[Summen/Gewinne/Verluste/Verzögerungen](../review/linda_combined_results/20261026/quality-summary.json).
Cachetreffer behalten ihre ursprünglichen gemessenen Inferenzkosten;
„erforderliche CPU“ ist die Summe der benötigten Dienste einschließlich
wiederverwendeter Aufrufe, getrennt von tatsächlich erneut ausgeführter Inferenz.
Die gemeinsame Personendetektion ist hier ausgeschlossen und im nativen Test enthalten.

**Belegter Nutzen:** Gate/exakt/eindeutig entfernt fünf der sechs falschen
Referenzmeldungen; kein neues richtiges Track/BIB-Paar gewonnen. Der bisher
richtige Fall **13 / D01 / Track 3 geht verloren**. Das ist ein verlorenes Paar,
nicht zwei verlorene Personen. Die Softgate-Alternative verliert zusätzlich 322;
ein shirtbasierter Fehler bleibt. Direkte Flächencrops verschlechtern die
korrekten Bestätigungen stärker. Lokalisierungsgewinne aus #52 übertragen sich
also nicht automatisch auf die OCR und das Gesamtergebnis.

I01–I04 erzeugen in allen acht Varianten null plausible Meldungen. Das sind
vier zusätzliche negative Fenster, kein Nachweis für alle Hintergründe.
I05/409 gelingt in allen acht Varianten, ohne nachgewiesenen Zusatzgewinn.
Die zweite Runde ist eine nachträgliche Entwicklungsentscheidung, kein
unberührter unabhängiger Test; keine Schwellenwerte wurden nachoptimiert.

## Nachprüfbare Beispiele

Zeitangaben sind globale **Mediensekunden** gemäß Eingabemanifest, keine
ungeprüft synchronisierten offiziellen Zieluhrzeiten. Varianten-Track-IDs sind
nur innerhalb ihres eigenen Laufs gültig.

| Fall | Quelle / Track | Befund |
|---|---|---|
| 212 → 2121 | D03 / T8, 2282,039; bekannt 2282,201 | v3 bestätigt falsche zusätzliche Ziffer trotz sichtbar 212; Gate/exakt/eindeutig behält 212 und verhindert 2121. |
| 324 → 4 | D02 / T37, 1401,792 | Auch Gate/exakt/eindeutig bestätigt 4 falsch. Zwei exakte OCR-Teilablesungen sind noch keine vollständige BIB. |
| 322 → 222 | D02 / T8, 1397,543 | Gate/v3 erzeugt neue falsche 222; Flächengate allein löst die Konkurrenz nicht. |
| 13 → 3 / Verlust13 | D01 / T3, 107,779 | Direkte Crop-OCR bestätigt teils 3; Gate/exakt/eindeutig bestätigt die sichtbare 13 überhaupt nicht. |
| Kennzeichenhintergrund | D05 / T4, 5449,032 | v3 meldet 1 am roten Zuschauer ohne BIB; Flächengates verhindern diese Meldung in der gemeinsamen Spur. Nur die Bild-/Regionsprüfung begründet Nicht-BIB, nicht die Teilnehmerliste. |
| BIER-KOENIG-Aufdruck | D06 / T3, 5603,513 bzw. 5604,532 | v3 und Softgate/Anker bestätigen 0 falsch; ein gelernter Flächenvorschlag ist kein Herkunftsnachweis. |
| 114 → 14 | D06 / T9, 5606,775 | v3 bestätigt zunächst falsche Teilzahl, später 114. Das frühere falsche Ereignis bleibt ein Fehler. |
| 201 → 01 | D03 / T7, 2283,535 | Direkte Crop-Varianten können 01 bestätigen. Gedruckte BIBs haben keine führenden Nullen; 01 ist kein korrektes Ergebnis. |
| Echte1 | D08 / T3, 117,772 und 118,282 | Visuell lesbare Papier1. Alle acht Varianten unbestätigt; alle fünf Baseline-OCR-Versuche liefern leere Evidenz. Fehler vor Aggregation belegt, Trennung Textdetektor/Zeichenleser nicht untersucht. |
| Kleine/gefaltete BIB | D07 und spätere 322-Ansichten | Reale Verdeckung/Faltung sichtbar. Numerische Identität der schwarzen gefalteten D07-BIB nicht verlässlich etabliert; keine erfundene richtige/falsche Meldungszählung. |

Die früheren historischen Fehler 3221 und 07 werden in diesem kurzen neuen
Referenzlauf nicht zwingend reproduziert; daraus folgt **keine nachgewiesene
Behebung**. Vollständige alte PR-50-Gegenbefunde bleiben maßgeblich.

## Personenzuordnung und Trackintegrität

Ein neuer, räumlich richtiger Quellframe kann zu einem zeitlich gemischten
Track gehören. Gemeinsame Spur D02/T1: zunächst vorn 303 bei 1391,017,
dann hinten 312 bei 1391,289. OCR liegt dort tatsächlich auf 312 innerhalb
der zu diesem Zeitpunkt passenden Box. **Kein belegter räumlicher Fehlhalter
in diesem Bild**, aber v3 kann frühere Evidenz einer anderen Person zur
Bestätigung nutzen. Meldung 312 bleibt deshalb unklar, kein sauberer Treffer.
D02/T6, D06/T3 und D07/T20 zeigen ebenfalls Identitätswechsel im Phasenreview.
Quellphasen mit richtigem Zahlenwert dürfen nicht zum Beweis eines stabilen
Personentracks oder korrekten Durchlaufereignisses erweitert werden.

Noch deutlicher im nativen Softgate-Lauf: D02/T9 liest 328 an der Läuferin
bei 1396,762. Bei 1397,679 gehört dieselbe ID bereits einem Zuschauer in
türkiser Jacke; **erst 1399,787 wird 328 plausibel ausgegeben**. Die Zahl
passt zum alten Quellbild, die aktuelle Personenzuordnung ist unsicher.
In der nativen Baseline wechseln T9 und T14 erst nach ihrer passenden
Bestätigung zur anderen Person; spätere Projektionen bleiben ebenfalls riskant.
Eindeutiger geometrischer Halter und exakte Zahlenkonkurrenz erkennen solche
zeitlichen Identitätswechsel nicht zuverlässig. #43 bleibt wesentlich.

## Tatsächlich getakteter Offline-Livestream und Ressourcen

Je Variante D02/D05/D08 mit nativer Quellrate, jeweils 353 Bilder/12 s;
unveränderte LatestFrame/LiveService/main/Worker-/Ticker-Pfade. Ryzen 5 8500GE,
6 Kerne /12 logische CPUs, CPU-Inferenz, sechs effektive Torch-/OpenCV-Threads.
Gesamter Prozess mit Personendetektor/OCR/Runner, Monitoring/API aus;
lokale Datei zeitgetaktet, kein RTSP-/Netztest. Ein Lauf je Variante, keine
statistische Laufzeitserie. Leere Kontexte und Abbruch wartender Arbeit am
Clipende sind Teil des Versuchs, keine Dauerlaufgarantie.

| Variante | Numerisch passende Quellmeldungen | Davon Identität vor Ausgabe gewechselt | Analysierte Bilder /1059 | Prozess-CPU, s | Peak-Prozess-RSS, MiB | Prozess+Kinder, maximal abgetastet MiB |
|---|---:|---:|---:|---:|---:|---:|
| v3 | 5 | 0 im geprüften Ausgabezeitpunkt | 114 | 370,8 | 1065 | 1275 |
| Gate/exakt/eindeutig | 1 | 0 beobachtet | 95 | 412,1 | 1186 | 1370 |
| Softgate/Anker/exakt/eindeutig | 3 | 1 | 93 | 414,1 | 1181 | 1353 |

Alle neun Quellzahlen visuell nachgeprüft; Baseline5 bedeutet 316,300,328,322,14.
Gate nur300; Softgate300,328,14, mit obigem Identitätsvorbehalt für328.
In diesen kurzen nativen Clips **keine falsche Quellzahl in der Baseline**,
daher dort kein Falschmeldungsgewinn belegt. Sparse Ansichten beweisen keine
lückenlos sichere Identität aller übrigen Meldungen.

Prozess-CPU steigt um etwa 11–12 %, Peak-RSS um etwa 116–121 MiB;
analysierte Bilder sinken um 17–18 %. Gemeinsame-Spur-Extraktorkosten des
harten Gates liegen ungefähr bei Faktor 2,1. Weniger tatsächliche OCR-Arbeit
und weniger analysierte Bilder unter Konkurrenz erklären, warum die native
CPU-Zunahme nicht ebenfalls Faktor 2 ist. Decoder-Kinder benötigen zusätzlich
rund 9,1–9,3 CPU-s; nicht heimlich in die Prozesswerte eingerechnet.

In D02: erledigte Jobs 110 →45/48; wegen Clipende übersprungene 18 →53/56.
95%-Quantil erledigter Job-Wartezeit 3,40 →8,63/8,26 s, Dienstzeit
0,213 →0,387/0,356 s. Auch D05/D08 bekommen längere Warteschlangen.
Native Verfügbarkeit derselben noch erhaltenen richtigen Zahl verschiebt sich
gegenüber der Baseline: 300 um +0,99/+1,09 s, Softgate328 um +3,94 s,
Softgate14 um +3,37 s. Das sind Vergleichszeiten dieser kurzen Läufe,
keine allgemeine Stream-Latenz; am EOF kann die Wissensuhr einfrieren.
LatestFrame ersetzt ältere Frames absichtlich; diese Zähler sind kein
Nachweis von Kamerabildausfällen oder Pipeline-Abstürzen.

Vollständige Werte/Meldungen und Grenzen:
[`native-summary.json`](../review/linda_combined_results/20261026/native-summary.json).

## Entscheidung und verbleibende Nachweise

1. **Keine produktive Umstellung.** Runner bleibt bevorzugter Flächenkandidat;
   hartes Gate/exakte Konkurrenz/Eindeutigkeit ist höchstens ein weiter zu
   prüfender Offline-/beaufsichtigter Schattenkandidat. Weniger Falschmeldungen
   bei Verlust13 und schlechterem nativen Durchsatz ist keine Gesamtfreigabe.
2. **#43: zeitliche Identität zusätzlich zur räumlichen Halterwahl prüfen.**
   Bildlich belegte Trackwechsel und verspätete Meldungen sind entscheidende
   noch offene Qualitätsprobleme. Keine neue Pipeline/Segmentierungsabhängigkeit
   eingeführt oder als Lösung vorentschieden.
3. **#41 bleibt offen:** exakte Bestätigung verhindert hier2121, bestätigt
   aber4 aus324. Kurzsichtbarkeit und konkurrierende Hypothesen weiter gemeinsam
   bewerten; höhere Schwellen allein liefern keinen belegten Ausweg.
4. **#42/#45:** besserer Flächendetektor genügt nicht; direkte Crop-OCR ist hier
   schlechter, echte1 erreicht bereits keine OCR-Evidenz. Crop-/Aufnahmezeit-
   Ursachen benötigen gezielte Nachweise, kein unbegründeter Modelltausch.
5. Vor einem Praxiskandidaten fehlt ein ausreichend großer unabhängig
   ausgewählter positiver Satz samt kontinuierlicher Personen-/BIB-Referenz,
   echte Ein-/Zweisteller und ein wiederholter längerer Konkurrenztest.
   Die aktuelle Fallauswahl bleibt diagnostisch und entwicklungsnah.

## Reproduktion, Sicherung und Fehlversuche

Werkzeuge ausschließlich `review/linda_combined_*.py`, konservierter
PR-50-Regelquellstand `29c3c97e…` in `review/linda_pr50_rules.py`.
Vor-Inferenz-Commits `ac6fc5d`/`3511b4d`, Runde2 `158b37d`, native Prüfung
`86e63c6`; ausgeführte Treiber-/Komponentenhashes in jedem Laufmanifest.
Aktuelle Replay-Erweiterung ändert keine ursprünglichen Inferenzoutputs.
Runner-Checkpoint und konkrete Testlizenz aus
[#52](LINDA_DETECTOR_COMPARISON_20261026.md) unverändert; nur privater isolierter
Versuch, keine Gewichtsweitergabe. OCR- und Personengewichte, Paketversionen,
Quellhashes, Aufrufe und genaue Archivabgrenzung im Versuchsmanifest.

Kleine Ergebnisse/Urteile/CSV in Git, Rohläufe, vollständiger Query-Cache mit
exakten ausgeführten JPEGs, Tracking-Spuren und visuelle Prüfbelege im
[LFS-Manifest](../artifacts/linda-combined-pipeline-20261026.manifest.json).
Reproduktion der Entscheidungsstufe aus gespeicherten OCR-Ausgaben und
Dienstzeiten benötigt keine Modelle oder Originalvideos. Befehle und
Wiederherstellungsnachweise werden in der
[Reproduktionsanleitung](../review/linda_combined_results/20261026/REPRODUCTION.md)
geführt. **Gesamte neue Untersuchung nur teilweise extern reproduzierbar:**
komplette erneute Personendetektion/Decodierung benötigt weiterhin die nur
lokalen Originalvideos bzw. Vollframe-Bank; #53 bleibt offen. Das neue Archiv
ist kein vollständiges Quellvideo-Backup.

Erhaltene Fehlversuche: erste gerundete Tracking-Spur vor OCR durch neue
Vollpräzisionsspur ergänzt; nativer Erststart ohne vorhandenes `psutil`
abgebrochen, anschließend vorhandenes isoliertes Analyse-venv verwendet,
keine Installation. Eine erste Auswertedatei zählte nur das hier nicht
existierende Job-Outcome `completed`; Rohdaten unverändert, korrigierte
Zählung verwendet `executed`/`no_hit`, Erstdatei als Parserfehler erhalten.
34 passende Unit-Tests und der bestehende Localizer-Integrationstest bestehen.
Der erste Integrationstest scheiterte am noch nicht materialisierten
LFS-Gewichtszeiger (`header too large`); nach lokalem `git lfs checkout` aus
dem vorhandenen Cache besteht er ebenfalls, ohne Download oder Codeänderung.
Erster Fehlschlag und erfolgreicher Folgelauf bleiben dokumentiert.

### Tatsächlich geprüfter externer Restore

Das neue Archiv wurde vollständig von GitHub LFS in einen getrennten Ordner
zurückgeladen: **34.326.596 Bytes**, SHA-256
`5dba478de8fbeabae82d360f9d96068389abd38ae8cb5888d0fc9a24db063fc1`.
Alle **5.495 Mitglieder** gegen ihre Dateihashes geprüft. Aus diesem Restore
alle acht Entscheidungsreplays ausgeführt: sämtliche **139 Meldungstupel**
(Episode, Track, BIB, Medienzeit, Wissenszeit) stimmen mit den ursprünglichen
Ausgaben überein. Keine erneute Modellinferenz behauptet.
[Download-Receipt](../review/linda_combined_results/20261026/external-download-receipt.json),
[Restore-/Replay-Receipt](../review/linda_combined_results/20261026/external-restore-replay-receipt.json),
[ausgeführtes Prüfskript](../review/linda_combined_results/20261026/external-restore-command.py).
Die ursprüngliche CSV mit CRLF bleibt im Archiv; Git-Ansicht und neuer Export
verwenden LF ohne Änderung der Zahlen/Urteile. Die Untersuchung bleibt wegen
der separaten Originalvideo-Voraussetzung insgesamt teilweise gesichert.
