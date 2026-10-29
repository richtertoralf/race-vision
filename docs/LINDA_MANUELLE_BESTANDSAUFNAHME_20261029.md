# Linda: Entwicklungsstand und manuelle Abnahme vom 28.10.2026

**Bestandsaufnahme abgeschlossen, Stand 29.10.2026, 08:14 UTC.** Die vorhandene
Lösung weiter stabilisieren; kein Anlass zum Neubau oder Modellwechsel.
Positive Betreiberbeobachtungen passen zu gespeicherten Lesungen und Bildern.
Daneben sind konkrete Teilnummernfehler belegt. Keine globale Erkennungsquote.
In der Bestandsaufnahme keine Funktions-/Konfigurationsänderung, Dienststeuerung
oder PR-Merges; zehn gezielte Originalbilder, keine neue Inferenz/Testkampagne.
Der anschließende ausdrücklich beauftragte Abschluss veröffentlicht ausschließlich
Dokumentation und technische Nachweise über einen geprüften PR.

## 1. GitHub, Checkout und laufender Dienst

- **GitHub `main` und Checkout:** `82f876c57524ee13413131ef2aecc9df90b3de6d`,
  lokal Branch `feat/capture-regions-replay`. Zu Beginn sauber/vollständig gepusht.
  Die anschließende Dokumentationskonsolidierung übernimmt Bericht, Verweise und
  ausgewählte technische Nachweise; keine funktionalen Änderungen.
- **Port8781:** PID972396, seit28.10.19:47:55 UTC, Arbeitsverzeichnis
  `/home/tori/race-vision-regions`. Laufmetadaten nennen **d37d9a1** als beim
  Start ermittelten Stand. Anwendungscode/Requirements sind gegenüber82f876c
  unverändert; spätere Commits enthalten Dokumentation/Nachweise. Checkout und
  geladene Dienstversion sind damit ausdrücklich unterschieden.
- **Abschluss-Sitzung der Bestandsaufnahme:** Testmodus, letzte Quelle10:00/Medienzeit601,677 s,
  Run `20261028T210023-c409b5`, nicht verbunden/Erfassung inaktiv. Der Betreiber
  änderte während der Untersuchung Sitzungen; keine Steuerbefehle durch Codex.
  Produktivprozess PID524730 aus `/opt/race-vision` unverändert.
- GET **`/monitor`200**, `/capture` und `/capture/`404. Interne APIs erhalten.
  [#58](https://github.com/richtertoralf/race-vision/pull/58) und
  [#62](https://github.com/richtertoralf/race-vision/pull/62) gemergt, ebenso
  #47/#49/#51/#52/#54/#55. Experimentelle PRs **#36/#50/#57 offen**.
  #59–#61 technisch abgeschlossen; **#48 für Betreiberabnahme offen**.

Vorhandene Regression:371 Tests mit einem anschließend behobenen Rechte-Fixture-
Fehler; danach13 betroffene,22 Monitor-/Sitzungs-,2 finale Browser- und22
Post-Merge-Prüfungen bestanden. Layout/Filter bei1920×1080 und1366×768 geprüft.
Jetzt zusätzlich **23 vorhandene Unit-Tests bestanden**, ohne Videoinferenz.
Keine erneute Vollsuite. Manuelle Lesbarkeit/Bedienergonomie sind trotz dieser
technischen Prüfungen noch nicht ausreichend abgenommen; eine physische RTSP-
Kamera wurde in dieser Bestandsaufnahme nicht erneut praktisch getestet.

## 2. Sechs Themen: Befund und Einordnung

| Thema | Tatsächlicher Stand und Empfehlung |
|---|---|
| **1 Bereich bearbeiten** | Backend und bestehender Pause/Resume-Weg implementiert/getestet. **Kleine neue GUI-Anforderung:** direkt sichtbares „Bereich bearbeiten“ ruft KI-Pause auf, „Übernehmen & Erfassung fortsetzen“ vorhandenes Resume. Empfang bleibt erhalten; neue Konfigurationsversion/neuer Evidenzabschnitt, alte Daten bleiben. Vorlagenspeichern ist schon heute nicht nötig. Datei/RTSP gleicher Weg. Bewusst pausierte Videowiedergabe bleibt unabhängig pausiert. |
| **2 Boxbeschriftung** | **Darstellungsdefizit bestätigt:** Browser-SVG mit ca.13 Bildschirm-Pixeln, gleicher Schriftgröße für BIB/ID, langen Statustexten, ohne flächigen Hintergrund oder vollständige Randbegrenzung. Serverrenderer hat entsprechende Optionen, diese steuern aber nicht das SVG. Kleine Änderung im vorhandenen `draw()` genügt; BIB priorisieren, ID kleiner, Kontrast und Randbegrenzung. |
| **3 BIB-Filter** | **Implementiert und automatisiert geprüft.** Standard Erkannt+Relevanz; eine Karte pro Run/Track, spätere Lesungen/Statuswechsel aktualisieren sie. Plausibel verlangt Modellstatus; Alle enthält bewusst Tracks ohne Nummer. Roh-OCR, zugerechnete numerische Lesung und plausible BIB bleiben getrennt. Fehlende historische Relevanz kann auch gelesene BIBs ausblenden; Checkbox ausschalten zur Diagnose. Keine Datenlöschung. |
| **4 Teilnummern-Aggregation** | **Belegter fachlicher v3-Fehler**, keine nachgewiesene neue GUI-Regression. Details unten; gezielt in #41 stabilisieren. |
| **5 Drei Wissensstufen** | Ohne Vorwissen bereits vorhanden. Nummernbereich ist **optionale neue Anforderung**, Startliste gemäß Architektur beim Consumer. Jetzt nichts implementiert: abschließendes Verbot neuer Funktionen hat Vorrang vor zwischenzeitlicher Freigabe von Stufe1/2. |
| **6 Adaptive OCR-Dichte** | Basis-/Nachfassplanung und Wiederprüfung plausibler Tracks vorhanden. **Optionale spätere Optimierung**, keine pauschale Frequenzerhöhung. Erst #41 klären, dann ggf. begrenzte Kapazitätsnutzung (#5/#45/#46). |

„Erkannt“ bezeichnet mindestens eine zugerechnete Zahlenlesung, nicht jede rohe
OCR-Hypothese. Unter bestehender Schwelle oder ohne zulässige Zuordnung wird sie
keine Track-Lesung. `unresolved` bleibt vorläufig; bei Gleichstand ist „Nummer
gelesen“ ohne eindeutigen Führer möglich. Aktuelle Modellentscheidung und
abweichende letzte OCR-Lesung werden getrennt gezeigt. Kein `BIB —` für Tracks
ohne Lesung in der Standardliste. Historie und Export bleiben verfügbar.

## 3. Konkrete Zahlenkonflikte und positive Befunde

**Medienzeit → Wissenszeit**, keine Wanduhr. Alle15 ausgewählten Status-/Führungs-
zustände wurden mit unveränderter v3 aus gespeicherten Lesungen reproduziert.
Innerhalb dieser einzelnen Fälle kein protokollierter Identitätsreset; dieselbe
Tracknummer in verschiedenen Runs ist ausdrücklich keine gemeinsame Identität.

| Fall und eindeutiger Kontext | Rekonstruktion |
|---|---|
| **318→18**, Run`20261028T183739-249acc`,T156 | 318 bei1442,187→1442,799 **plausibel**, unterstützt durch frühere18. Weitere18 macht um1443,411 den Führer18 vorläufig, dritte18 um1444,057 **plausibel**. Original zeigt318, später Teilverdeckung. |
| Angeblich **321→3221** | Nicht in dieser Form nachgewiesen. Gefundener Fall Run`20261028T183935-d1c4f7`,T6: **322 vorläufig** bei1419,109→1419,585, dann **3221 plausibel** bei1419,721→1420,298. Original zeigt322. Betreiberangabe321 bleibt unbestätigt. |
| **320→20**, Run`20261028T183935-d1c4f7`,T156 | Zuerst20, danach ältere Reserve-Lesung120; **120 wird plausibel**. 320 bei1476,958→1477,570 führt **nur vorläufig**. Zweite20 bei1478,182→1478,657 macht20 plausibel, passend zum Screenshot1479,10. Original zeigt320; späterer OCR-Ausschnitt enthält nur20. Arm als alleinige Ursache aus zwei Bildern nicht bewiesen. |

**Mechanismus:** Scores pro Zahl, mindestens zwei Bildzeitpunkte und doppelte
Stütze gegenüber Konkurrenten. Teilfolgen liefern einer längeren Zahl Scores
**und** Bestätigungsbilder, solange diese mindestens so viele eigene Bildlesungen
hat. Bei mehr kurzen Lesungen entfällt die Teilbeziehung, sie konkurrieren wieder
selbstständig. Bei320 reichen≈1,999 für20 knapp gegen≈0,9987 für320. Kein Schutz
durch frühere Plausibilität, aber auch keine bloße Bevorzugung der neuesten OCR.
Die GUI zeigt tatsächliche Modellzustände. Markierte Regionen liegen auf den
jeweiligen BIBs; kein Hinweis auf Personenwechsel in den gesichteten Momenten,
jedoch keine lückenlose physische Identitätsannotation.

**„Ziffern nie entfernen“/„längste Zahl gewinnt“ wäre keine sichere Lösung:**
Falsche120/3221 würden festgeschrieben. Echte7/20 und Korrekturen müssen möglich
bleiben. Nächste enge Prüfung: Eigenstütze vollständiger Zahlen, Teilkompatibilität
und Konkurrenz getrennt behandeln. Zeichenweises Ergänzen ist **nicht gebaut**;
vorhanden sind Wortregionen, keine Zeichenboxen. Dies ist bereits in
`BIB_EVIDENCE.md` dokumentiert. PR#50 nicht ungeprüft übernehmen: dessen exakter
Versuch reduzierte in der gezielten Entwicklungsstichprobe falsche Befunde24→4,
verlor aber richtige23→13. Keine repräsentativen Quoten.

**Positiv:** BIB7 ist bereits bildlich belegt: Run`20261028T095819-e18bec`,T19,
Lesungen242,987/243,259 s; plausible Bestätigung bekannt ab244,031 s. Run`20261028T182900-a45e55`
protokolliert wiederholte55/60/53 fürT6/T58/T61, passend zur Betreibersichtung.
Run`20261028T200600-890b51`: T107 liest207 sechsmal; T112 zunächst7, danach227
zweimal. Originalbilder484,411/484,955 s bestätigen207/227 an den passenden
Personen. Gelungene Korrektur/Ergänzung erhalten. **Relevanter Track ohne BIB ist
kein OCR-Fehler ohne Beleg lesbarer Bildmomente.** Andere fehlende BIBs wurden
hier nicht pauschal als unsichtbar oder als Fehler annotiert.

**Zusätzlicher positiver Korrekturverlauf 109 → 409:** Betreiber sieht tatsächlich
409. Im passenden Run `20261028T205556-0d92c9`, T3, Video10:00, war109 ab
Wissenszeit477,613 plausibel. Erste409-Lesung bei479,381→479,687; ab480,231 wird
109 vorläufig. Bei480,469→480,536 übernimmt409 die Führung, bleibt aber bis zum
letzten protokollierten Stand481,794 **vorläufig** (fünf409-Lesungen). Die sichtbare
409 ist Betreiberbefund, hier nicht erneut visuell freigegeben. Ein benachbarter
Run `20261028T205545-72d5c7`, T1, enthält ebenfalls409-Lesungen, behält aber109 als
vorläufigen Führer: Runs nicht vermischen. Das Beispiel zeigt, warum echte
Korrekturen möglich bleiben müssen; keine nachträgliche plausible409 erfinden.

**T26/1:** Run`c2e3ad0fff7b4e30ac92e9d73e04e673`,500,386→500,964 s,
Score0,6103, bleibt `unresolved`. Region[2,1;488,6;7,7;494,2] Pixel liegt auf
winziger Bodenstruktur am linken Bildrand neben dem Bein einer schwarz
gekleideten Person mit Schirm: **kein Kennzeichen, keine sichtbare BIB1**.
`query_person` folgt dem Regionzentrum innerhalb ihrer groben Körperbox, nicht
einem BIB-Objektnachweis. Statischer Textfilter benötigt dieselbe Zeichenfolge an
gleicher Position bei drei anderen Query-Tracks; vorher **null** solche Treffer.
Genaue Ursache der als1 interpretierten Pixelstruktur unklar. Fall zu#42/#43,
kein generelles Verbot einstelliger BIBs.

**Quellenkorrektur:** Die09:00-Datei liegt tatsächlich unter
`/var/lib/mediamtx/recordings/course-live/2026-10-25_09-00-17-131900.mp4`, nicht im
angegebenen Linda-Verzeichnis unter `/home/tori/`. Runs referenzieren diesen
vorhandenen Pfad. Keine Datei verschoben/kopiert.

## 4. Vorwissen und Ressourcen: Grenzen einer kleinen Weiterentwicklung

Nummernbereich später allenfalls als **separate versionierte Kompatibilität**
an unveränderten Kandidaten:300–399 passt nicht zu20;1–350 erlaubt1/2/3 Stellen.
Keine Ziffern erfinden oder Bereichstreffer zur visuellen Bestätigung machen.
Startlisten-/Teilnehmerauflösung bleibt gemäß `PIPELINE.md`/`BIB_EVIDENCE.md`
**beim Consumer**; auch erwartete Ziffernlänge ist kein Zugehörigkeitsbeweis.

| Ausgewählte Tracks | Verschiedene ausgeführte OCR-Momente | Beobachtete Medienspanne | Aufträge/s über diese Spanne |
|---|---:|---:|---:|
| T156/318; T156/320 (getrennte Runs oben) | 13;13 | 9,822;10,265 s | 1,32;1,27 |
| T58/60;T61/53 (182900) | 21;15 | 14,140;12,780 s | 1,49;1,17 |
| T107/207;T112/227 (200600) | 12;11 | 11,352;9,993 s | 1,06;1,10 |
| T26/1 (c2e3…) | 6 | 2,685 s | 2,23 |

Keine gleichmäßigen Frequenzen/Erfolgsquoten; Spannen enthalten auch Zeiten vor
hinreichender Größe/Relevanz. Planung: Basis≥0,5 s, Höhe≥90 Pixel, Positions-/
Größenänderung≥10 % oder10-s-Keepalive; Nahreserven ab150 Pixel, Nachfassen±1 s.
**Basis-OCR läuft nach plausibler BIB weiter.** Nachfass-Stopp bleibt intern bis
Identitätsreset auch nach späterem`unresolved`: konkrete begrenzte Folgefrage
für#41/#45. Ein Worker, live Auswahl nach Eignung, zwei wartende Basisjobs/Track,
begrenzte Queue/Alter; keine automatische Auslastungsregel für zusätzliche Bilder.

Vorhandene konfigurierte Runs183935/200600/c2e3…: **2.679/244/267 OCR-Aufträge**,
**7.647/310/342 vermiedene Basisgelegenheiten**, Queue-Maxima9/6/2. Ausgeführte
Aufträge lagen sämtlich bei dokumentierter Relevanz`relevant` oder`unclear`,
keiner bei eindeutig`irrelevant`. Prozess-CPU-Mittel≈555/768/688 %, p95≈914/1.084/
1.051 % (100 %=ein logischer Kern); Host-p95≈78/92/90 %. Stichproben bei
fortschreitender Analyse, keine integrierte CPU-Zeit; Pausen/Übergänge begrenzen
die Aussage. Analyse-FPS-Median≈3,69/3,49/3,59; OCR-Wartezeit-p95≈0,204/0,306/
0,238 s. Zeitweise Reserven, aber deutliche Lastspitzen.

Diese Runs haben **keinen vergleichbaren ungefilterten Partner**. Der frühere
51-Minuten-Vergleich mit−90,15 % OCR/−14,69 % CPU betrifft andere Quelle/Regeln,
inklusive Verlusten508/551; nicht auf diese Sitzungen übertragen.

## Richtungsbefunde: dokumentiert, Ursache weiterhin offen (#63)

Betreiberbeobachtung im10:00-Video um391–394 s: gegen die Sollrichtung laufende
Personen wechseln kurz die Relevanz (T5/T9 bzw. nach neuem Abschnitt T2/T6).
Diese IDs sind ohne Run nicht eindeutig; die genaue Zuordnung bleibt offen.

Die zusätzlichen T1-Zeitpunkte sind dagegen in Run `20261028T205312-12974a`
gespeichert, Regelversion `7d27b60e4d4b7d5ecfb6f0aef49668e229c64e41f6c612e9ea2867a8a3e68f12`:

| Medienzeit | Winkel zum Sollpfeil, aus gespeicherter Geschwindigkeit | Zustand |
|---|---:|---|
| 409,7034 s | 75,8798° | mismatch / irrelevant |
| 410,791044 s | 59,5246° | match / relevant |
| 411,8787 s | 60,5173° | mismatch / irrelevant |

Aktive Toleranz nach Manifest tatsächlich60°. Die Winkel erklären die dokumentierten
Schwellenwechsel; **sie beweisen nicht, wodurch die Bewegungsschätzung schwankt**.
Boxunterkante/Fußpunkt als Ursache bleibt Hypothese. Die Berechnung und Bedeutung
von±60° stehen am primären Ort [Regelvertrag](CAPTURE_REGIONS.md#regelvertrag-implementierter-kern).
Als Nächstes in#63 kurze vorhandene Box-/Fußpunktfolge und Overlayzeitbezug prüfen;
keine neue Richtungslogik aus drei Prüfpunkten ableiten. Seitliche Skatingbewegungen
müssen bei jeder späteren Glättung/Toleranzbewertung erhalten bleiben.

## 5. Priorisierte Empfehlung

1. **Vor nächster Bedienabnahme:** kleine GUI-Korrekturen für Bereichbearbeitung
   und lesbare Labels in#48; Filter beibehalten, fehlende historische Relevanz
   verständlich darstellen. Keine neue Erfassungsschicht.
2. **Fachliche Stabilisierung:** diese Run-/Track-Fälle in#41 als Regressionen
   verwenden; korrekte kurze Nummern und echte Korrekturen gegenprüfen. Bestehende
   Fehlerstudien nutzen, weder PR#50 blind übernehmen noch groß neu entwickeln.
3. **Gezielte Ursachenklärung:** T26 in#42/#43; vorhandenes **#63** zur instabilen
   Richtung berücksichtigen. Anderes10:00-Video, drei gespeicherte Prüfpunkte ergänzt; Ursache
   weiterhin nicht bewiesen. Keine doppelten Issues angelegt.
4. **Danach optional:** Nummernbereich und begrenztes Nachfassen bei Konflikten/
   freier Kapazität untersuchen. Mehr Lesungen können sonst falsche Teilnummern
   noch stärker bestätigen. Keine pauschale OCR-Frequenzsteigerung.

[Detailbefunde und Nachweise](../review/manual_linda_status/20261028/README.md).
Technische Befunde und ausgewählte numerische Reproduktionsdaten werden mit der
Dokumentationskonsolidierung versioniert. Private Bilder, vollständige Rohereignisse
und Originalvideos bleiben lokal; genaue Sicherungsgrenzen und Prüfsummen stehen
im Nachweisverzeichnis. Frühere Sicherungen bleiben unverändert.


## Ergänzung zur Dokumentationskonsolidierung, 29.10.2026

Die historische Bestandsaufnahme wurde um409 und drei Richtungsprüfpunkte ergänzt,
ohne neue Inferenz. Korrektur: Die letzte Sitzung08:14 UTC referenzierte bereits
**10:00**, nicht09:00; Run-ID und Originalstatus waren korrekt gespeichert.
Der frühere lokale Text bleibt im Nachweisordner erhalten. Verbindlicher Einstieg
für Folgearbeiten: [Entwicklungsstand](ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme).
