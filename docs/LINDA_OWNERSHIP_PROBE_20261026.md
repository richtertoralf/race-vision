# Linda: erste isolierte Personenzuordnungsprüfung

Untersuchung zu [#43](https://github.com/richtertoralf/race-vision/issues/43),
veröffentlicht in [PR #55](https://github.com/richtertoralf/race-vision/pull/55),
anschließend an den [Detektorvergleich](LINDA_DETECTOR_COMPARISON_20261026.md).
[Vorabplan](LINDA_OWNERSHIP_PROTOCOL_20261026.md),
[Referenz](../review/linda_ownership_results/20261026/reference.json),
[Resultate](../review/linda_ownership_results/20261026/summary.json),
[Einzelfälle](../review/linda_ownership_results/20261026/details.json).
Keine produktive Funktion, Konfiguration oder Gewichtsauswahl verändert.

## Ergebnis

Eine konservative Behandlung mehrerer Personenhalter verhindert in dieser
Offline-Rekonstruktion eine visuell überprüfte falsche Zuordnung: V050,
BIB 312 des hinteren Kindes wird vom bisherigen Vordergrundkriterium dem
vorderen Kind zugeordnet. Die einfache Eindeutigkeitsregel hält diesen Fall
zurück, löst aber die zwei Kennzeichenzuordnungen nicht.

Zusätzliche Flächenunterstützung aus dem unveränderten gespeicherten Runner-
RGB-Lauf weist alle neun von dieser Rekonstruktion angenommenen Nicht-BIB-
Regionen zurück. Sie verliert zugleich eine vorher korrekt zugeordnete echte
Papierfläche (E06, stark gefaltet/verdeckt). Damit gibt es einen konkreten
Nutzen, aber **keine ausreichend belegte sichere Produktivregel**. #43 bleibt
offen. Insbesondere ist ein falscher BIB-Detektorvorschlag innerhalb nur einer
Personenbox weiterhin ein möglicher Durchlass beider einfachen Kriterien;
ein Regressionstest hält diese Grenze ausdrücklich fest.

## Versuchsstand und Grenzen

27 Regionen auf 26 Frames, vorab festgelegt:

- 21 alte Fälle mit tatsächlichen historischen OCR-Regionen: 12 Papier-BIBs
  und 9 Nicht-BIB-Quellen. Ihre alten Lesungen bleiben unverändert.
- 5 zusätzliche manuell abgegrenzte Papierflächen E06/E07/E12/E18/E20 sowie
  die getrennte aufgedruckte Hosen-69 aus E20. Diese sechs sind **keine**
  erfolgreichen OCR-Ereignisse; sie prüfen nur Objekt-/Zuordnungsgeometrie.
- Bei 20 Regionen ist die physische Zugehörigkeit in der Assistenzreferenz
  festgelegt: 17 Papierflächen und die Hosen-69 an der jeweiligen Person,
  2 Kennzeichen ohne physischen Personenbesitzer. Bei sieben alten anderen
  Nicht-BIB-Regionen fehlt eine eigenständige physische Eigentumsannotation;
  sie zählen nur für die Nicht-BIB-Zurückweisung, nicht als bewiesene falsche
  Personenzuordnung.

Die vollständige historische Personenmenge/Tracker-Situation ist nicht in
den alten Linda-Fällen archiviert. Deshalb wurde der **bestehende**
`PekingU/rtdetr_v2_r18vd` (gepinnte Revision, Score 0,25, 640 px, CPU/2 Threads)
mit ausschließlich lokalem Cache auf denselben Frames neu ausgeführt:
`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`. Keine neuen Personengewichte und
kein neuer Detektortyp. Synthetische IDs gelten nur innerhalb eines Frames.
Die nächste Detektion zur vorgegebenen Query-Personenbox wird bei IoU ≥0,5
als deren Kandidat zugeordnet; alle 27 Proben erfüllen das Kriterium.

Das ist eine **neue Offline-Rekonstruktion, kein Nachweis der damaligen
Track-Zuordnung**. Insbesondere darf V050 nicht rückwirkend als sicherer
historischer Trackingfehler ausgegeben werden. Neun volle Frame-Overlays der
entscheidenden Beispiele wurden visuell geprüft; übrige Referenzen stammen
aus den vorherigen Assistenzsichtungen, keine unabhängige Doppelannotation.
Keine repräsentative Gesamtquote, kein OCR-/Nummernbenchmark und keine
Zeitverlaufs-/ReID-Qualitätsmessung.

## Unverändert vorab festgelegte Varianten

1. **Baseline:** bestehender `TorsoAttributor`, Mitte der Region in Torsozone,
   größter unterer Boxrand als Vordergrundkriterium; je Probe frischer Zustand.
   Historische Static-Text-Historie wird nicht erfunden.
2. **Eindeutig:** nur dann annehmen, wenn genau eine Torso-Person möglich ist.
3. **Objektbeleg:** Baseline plus mindestens 50 % der Evidenzregion durch einen
   gespeicherten Runner-RGB-BIB-Vorschlag im größeren Crop überdeckt; Score
   unverändert 0,25. Kein neues Modell ausgeführt, keine Schwelle angepasst.
4. **Kombination:** Objektbeleg und eindeutiger Torsohalter.

Die Referenz-Papierflächen werden nicht zum Erzeugen der Runner-Vorschläge
verwendet. Die zusätzliche manuelle Regionslage ist jedoch eine Oracle-
Voraussetzung für diese sechs Proben und wird getrennt berichtet. Es findet
kein automatisches Lernen aus den Modellvorschlägen statt.

## Quantitative Gegenüberstellung

Bedingt auf die kleine Assistenzreferenz, **keine vollständigen BIB-Meldungen**:

| Variante | Papierregionen angenommen /17 | Davon richtige Person /17 | Nicht-BIB-Regionen angenommen /10 | Falsche physische Personenzuordnung /20 beurteilbare Regionen | Nicht zugeordnet /27 |
|---|---:|---:|---:|---:|---:|
| Baseline | 17 | 16 | 9 | 3 | 1 |
| Eindeutiger Halter | 16 | 16 | 9 | 2 | 2 |
| Objektbeleg | 15 | 15 | 0 | 0 | 12 |
| Kombination | 15 | 15 | 0 | 0 | 12 |

Unter den **historischen OCR-Regionen allein** sind es 11 richtige Papier-
zuordnungen und 8 angenommene Nicht-BIB-Regionen bei der Baseline gegenüber
11 und 0 mit Objektbeleg. Die Baseline ordnet eine weitere Papierregion
falsch zu (V050). Unter den fünf zusätzlichen Papierflächen sinken richtige
Zuordnungen durch das Flächenkriterium von 5 auf 4; die zusätzliche Hosen-69
wird dabei zurückgehalten. Die Kombination bringt hier gegenüber Objektbeleg
keinen weiteren Gewinn. Das beweist nicht, dass Eindeutigkeit generell unnötig
oder ein Objektbeleg allgemein ausreichend wäre.

Ein zurückgehaltener Fall ist Unsicherheit bzw. fehlender Objektbeleg, keine
korrigierte Lesung. Null Fehlzuordnungen nach Filter in dieser Auswahl bedeutet
nicht null Fehler im vollständigen Video oder bei fremden Veranstaltungen.

## Visuell geprüfte Beispiele

| Beleg | Nachvollziehbarer Befund |
|---|---|
| V050, 1392,306 s, historischer Query T1031 | Neu detektierte Person 6 passt zum hinteren Kind mit Papier-BIB 312. Person 0 ist das vordere Kind. Beide Torsozonen enthalten die OCR-Region; Baseline wählt 0, Eindeutigkeitsregel setzt unsicher. Die IDs sind neue Frame-IDs. |
| V041, 175,094 s, T241 | Kennzeichen hinter angeschnittener Person; genau ein möglicher Torsohalter (4). Eindeutigkeit allein akzeptiert weiter falsch. Größerer Runner-Crop stützt die Region nicht. |
| V049, 5450,083 s, T3696 | Kennzeichen hinter rotem Zuschauer; genau ein Halter (5). Ebenfalls nur durch fehlenden Objektbeleg zurückgehalten. Im engen Crop schlägt Runner das Kennzeichen selbst als BIB vor (#52). |
| E06 | Sehr schmale gefaltete Papierfläche am vorderen schwarzen Läufer. Geometrie ordnet richtig zu, Runner stützt sie nicht; echter Verlust durch Objektfilter. Numerische Identität unbekannt. |
| E07 / E12 | Benachbarte Läufer bzw. Kind mit Begleiter im Bild; vorgegebene sichtbare Papierregion jeweils dem passenden neu detektierten Körper zugeordnet. Keine Garantie für alle Überlappungen. |
| E18 | Papier-BIB an Shorts/oberem Bein des Läufers; alle vier Varianten erhalten sie. Keine reine Brustpflicht eingeführt. |
| E20 / Hosen-69 | Beide Regionen gehören körperlich zum selben Läufer. Die Papierfläche bleibt angenommen, die gedruckte 69 wird durch fehlenden Objektbeleg zurückgehalten. Physische Zugehörigkeit allein unterscheidet sie nicht. |

V050 enthält zusätzlich die Detektionen 24/25/27 als überlappende Mehrfachboxen
des hinteren Athleten. Auch ohne diese Mehrfachboxen konkurrieren die zwei
verschiedenen Kinder. Es wurde keine nachträgliche Deduplizierungsregel auf
diesen Fall angepasst; im echten Tracking können IDs/Boxen anders ausfallen.

## Kosten, Sicherung und weitere Entscheidung

Die kombinierte reine Regelprüfung benötigt hier ungefähr **4,7 µs Wandzeit**
und **8,9 µs Prozess-CPU-Zeit** je Aufruf (Median, 200 Wiederholungen pro Probe).
Diese isolierte Messung enthält den unveränderten geometrischen Attributor
und alle vier Resultatvarianten; kein Live-Durchsatzversprechen.
Die vorhandene Personendetektion benötigt im separaten Lauf median 319 ms
pro vollständigem Frame; ganzer Prozess maximal 685 MiB RSS. Runner-Inferenz
wurde aus #52 wiederverwendet, nicht gleichzeitig geladen. Ein gemeinsamer
Spitzen-RAM-Bedarf der produktiven Pipeline wurde deshalb nicht gemessen.

19 Tests bestanden: vier neue Untersuchungsregressionen und 15 bestehende
Attributions-/Tracktests. Der erste Lauf brach beim ersten neuen manuellen
Beleg wegen eines ungültigen Analyse-`claim` ab. Fehlprotokoll erhalten; die
21 vorher erzeugten Overlays sind bytegleich zu den vollständigen Ausgaben.
Korrigiert wurde der Analysevertrag auf vorhandenes `text`, keine Auswahl-,
Schwellen- oder Entscheidungsregel. Der vollständige Inferenzstand ist
`364430f137d8885a5a1bff10fac38734352e690d`, zusätzlich Skripthash im Manifest.

[Archiv](../artifacts/linda-ownership-probe-20261026.manifest.json): exakte
26 Frame-Bytes, Referenz, neue Personenboxen, gespeicherte Runner-Ausgaben,
Entscheidungen, Visualisierungen, Modell-/Codehashes und Fehlprotokoll.
Das 26,8-MB-Paket wurde frisch von GitHub geladen, mit passendem Archivhash
und **75/75 Dateihashes** wiederhergestellt. Der Entscheidungs-Replay aus diesem
Restore reproduziert alle 27 Einzelentscheidungen und sämtliche Summen exakt
([Nachweis](../review/linda_ownership_results/20261026/restored-replay-verification.json)).
Die Modellgewichte bleiben außerhalb des Pakets. Nach Wiederherstellung
kann `linda_ownership_probe.py --saved-person-frames ... --frame-root ...`
die Entscheidungen aus den erhaltenen Boxen ohne erneute neurale Inferenz
reproduzieren; ein kompletter Neuaufbau aller Bibliotheken ist damit nicht
behauptet. Originalvideos und große Quellen bleiben gemäß #53 unverändert.

Für eine produktive Entscheidung fehlen zusätzliche unabhängig geprüfte
Überlappungen und echte Rücken-BIBs sowie ein vollständiger kausaler Track-
vergleich mit Kostenbudget. Die einfache Eindeutigkeitsbehandlung ist ein
begründeter weiterer Offline-Kandidat. Ein verbindlicher harter Objektfilter
würde schon hier eine echte, korrekt zugeordnete Papierfläche verlieren.
Pose/Segmentierung oder andere neue schwere Komponenten wurden weder geladen
noch als unvermeidliche Lösung festgelegt. Produktive v3/Personenlogik bleibt
unverändert; #41, #42 und #43 werden mit diesen Befunden weiter gemeinsam bewertet.
