# Biathlon-Programmstream: Liveversuch v1

Publikationshinweis 2026-10-07: historischer Untersuchungsbericht, kein
Bestandteil der 0.1.3-Erkennungslogik. Die darin genannten großen Laufarchive
und privaten Quellen bleiben separat lokal gesichert; sie sind keine
Installationsvoraussetzung und werden mit der Field Baseline nicht hochgeladen.


Primärer Ort für den neuen Versuch auf dem vorhandenen Lenovo M75q Gen 5
(Ryzen 5 8500GE, CPU). Vorgeschichte und abgeschlossener Skilanglaufversuch:
[SKI_START_TEST_V1.md](SKI_START_TEST_V1.md). Das neue Material hebt den
Entwicklungsabschluss auf Basis des alten Skilanglaufvideos nicht rückwirkend auf.

## Vorab festgelegt – vor erster Inferenz am 2026-10-06

**Betreiberangaben:** Drei statische Kameras Start / Biathlonschießstand / Ziel,
nacheinander mit Bildumschnitten in einem Programmstream; Loop ungefähr
03:26 Stunden. Wetter entwickelt sich von Nebel zu Sonne. Große Nummern
vorn/hinten, kleine Wiederholungen seitlich und am Bein. Grafikoverlays mit
Nummern und Namen sind keine Körper-BIB und keine automatisch gültige Wahrheit.

**Gemessen am Eingang:** MediaMTX-Pfad `finish-live`, H264, 1920×1080, 50 fps.
**Gesichtet:** Zunächst Startkamera, Nebel, Veranstaltungstitel links oben,
Verbandslogo rechts oben und Wasserzeichen rechts unten. Zentrale Begrüßungstafel
war zunächst vorhanden, verschwand danach. Andere Grafiklayouts noch nicht gesichtet.

### P0: sicherer technischer Einstieg

- Eigener lokaler Branch `test/biathlon-live-v1`, eigene API und Storage.
  Kein installierter Dienst, kein `/opt/race-vision`, kein sudo.
- RT-DETRv2 r18@640, CPU sechs Torch-Threads; maximal 10 Analysebilder/s,
  tatsächlich verfügbare Rate messen. Ein OCR-Worker.
- Schneller Textdetektor DB-MobileNet@384 plus parseq. Zwei getrennte
  Originalausschnitte relativ zur Person: Rumpf (x 5–95 %, y 12–68 %) und
  unterer Körper (x 5–95 %, y 55–97 %). Damit keine Festlegung nur auf Brust.
  Beide Bereiche sind Suchräume, keine nachgewiesenen BIB-Flächen.
- Reine Ziffern mit Score ≥0,5, Geometrie relativ zur Personenbox:
  Breite 5–95 %, Höhe 1,5–25 %, Zentrum im Körper x 5–95 %, y 12–97 %.
  Kandidaten können Werbung sein. Pro Bereich größte Ziffernregion auswählen;
  bei gleicher Nummer pro Bild nur eine Evidenz behalten. Verschiedene
  Körperpositionen im selben Bild sind keine unabhängigen Zeitbeobachtungen.
- Technische Plausibilität: exact3, drei vollständige identische Lesungen
  mindestens 0,75 s auseinander, mindestens doppelte Anzahl gegenüber
  gleichlangen Konkurrenten. Teilnummern werden nicht zu Vollnummern erfunden.
  Lange Nummern nicht pauschal bevorzugen; ein- und zweistellige BIBs bleiben gültig.
  `plausible` ist keine bestätigte Wahrheit und kein kalibrierter Score.
- Auswahl ohne Rollenfilter und ohne pauschales Alterslimit für wartende
  Sportler: Personen mindestens 12 % der Bildhöhe, maximal zwei wartende
  Aufträge je Track, höchstens zwölf ausgewählte Aufträge in 20 s,
  Mindestabstand 0,6 s. Echte wiederholte Standbilder erzeugen keine neuen
  Aufträge. Keine Lesepause nach Fehlversuchen und kein Localizer-Vorfilter.
- Kameraumschnittprüfung aus niedrig aufgelösten, maskierten Bildkacheln,
  Vergleich unmittelbar aufeinanderfolgender Analysebilder. Großflächige
  abrupte Änderungen schließen alle bisherigen Tracks; neue Tracks erhalten
  neue IDs innerhalb desselben kontinuierlichen Runs. Wartende alte Jobs
  werden storniert, bereits laufende Ergebnisse nicht an neue Tracks angehängt.
  Erkennung ist eine zu prüfende Heuristik, keine Garantie gegen alle Schnitte.
  Identität wird nicht über Kameras hinweg allein aus Position/BIB behauptet.
  Semantischer Kameraname bleibt unbekannt, bis die Szene gesichtet wurde.
- Grafikmasken zunächst konservativ: Titellogos oben, gesamtes unteres
  Band ab 78 % Bildhöhe. Möglicherweise dort verdeckte Beinnummern bleiben
  unlesbar; nach Sichtung echter Grafiklayouts die Maske präzisieren.
  Mittige Tafeln und unbekannte Overlays sind eine offene Grenze. Jede
  Maskenrevision wird mit Datum/Gründen und Version dokumentiert.
- Masken nur für OCR/Blindreview; Monitoring und Personendetektion zeigen
  das Original. Jede tatsächlich an OCR übergebene Region verlustfrei als PNG
  speichern, mit Hash, Herkunft, Medien-/Wissenszeit, Rohtext und Auswahlgrund.

### Anpassungs- und Entscheidungsregel

Erst technische Funktionsfähigkeit prüfen: echte Bildübergabe, leserunabhängige
Geometrie, keine Nummernübernahme bei erkannten Schnitten, API-Cursor ohne Lücke,
Monitoring publiziert. Bei Warteschlangenalter >3 s über 30 s oder Analyse <2 Hz
über 60 s Anpassung vornehmen und vorher datierten Nachtrag anlegen. Varianten
getrennt speichern; keine veränderten Ergebnisse rückwirkend vermischen.
Masken-/Kameraprofile dürfen nach geometrischer Sichtung aktualisiert werden;
Modelle und Qualitätsregeln bleiben je Variante nachvollziehbar festgelegt.

Kein sofortiger Ausbau auf 640: früherer Offlinevergleich zeigte Gewinne,
Verluste und etwa 2,8-fache Readerzeit. Kein Wiedereinbau von feasibility_v1
als Vorfilter. Keine definitive Einstufung „hat keine BIB“ aus Leerlesungen.

### Aufzeichnung, Laufzeit und Bewertung

Originalstream nach Möglichkeit native kopieren, höchstens 03:30 h ab
Aufzeichnungsbeginn. Inferenz bis mindestens 03:30 h Medienzeit nach Start,
mit harter Obergrenze 03:40 h Wandzeit je Variante. Anfangs angeschnittener
Loop nicht als vollständiger Zyklus behaupten; 03:26 h ist vorläufige
Betreiberlänge, erst mit Signaturen verifizieren. Kein festes Startintervall
und keine künstlich erzeugte Ground Truth.

API-Ereignisse per Cursor, Status/Telemetrie/Tracks/Ressourcen sekündlich,
alle Storage-Dateien und genau verwendete OCR-Bilder. Lokaler freier Platz
beim Start etwa 16,8 GiB: unter 3 GiB zunächst eigene Quellaufzeichnung
schließen, unter 2 GiB eigenen Test sauber beenden. Keine alten Daten löschen.

Befunde je Kamerasegment sowie Nebel-/Sonnenabschnitt getrennt. Technische
Durchsatz-/Lücken-/Queuewerte, rohe Ziffernhypothesen und Körperpositionen
messen; keine globale Erkennungsrate ohne menschliche Referenz. Namens-/BIB-
Overlays könnten anderen Personen gelten und sind höchstens gesonderte
Plausibilitätsreferenz nach manueller Prüfung, niemals Körper-OCR-Erfolg.
Bei qualitativ geeigneten Fällen kleine blinde Einzelbildauswahl vorbereiten;
Wahrheit nur vom Betreiber. Keine automatische Ground Truth.

Statusdatei und technische Fortschrittsberichte mindestens alle drei Minuten.
Während Einrichtung regelmäßig Zwischenberichte, bei Fehlern sofort.

## Stand

**Gemessen, 2026-10-06 20:37 UTC:** P0 und P1 technisch beendet, P2 läuft.
Quelle verbunden, Monitoring publiziert und MediaMTX meldet beide Pfade bereit.
P2 zunächst etwa 2,1–2,2 Analysebilder/s, jüngster Status 1,9 Bilder/s;
Warteschlangenalter zuletzt 2,68 s. Noch keine eingefrorene Ground Truth,
kein validierter OCR-Qualitätswert und kein verifizierter vollständiger Loop.

Lokale Testadressen (Beispiele dieses Rechners, keine Produkteigenschaft):

- Monitoring: <http://192.168.95.145:8889/racevision-biathlon-monitor/>
- Nummern: <http://192.168.95.145:8785/api/v1/bibs>
- Status: <http://192.168.95.145:8785/api/v1/status>

Lokale Laufdaten liegen in `/home/tori/race-vision-biathlon-20261006`, getrennt
nach P0/P1/P2. `status.json` und `progress.md` werden unabhängig von dieser
Dokumentation aktualisiert. Der geerbte Analysebild-Datensatz trägt technisch
weiter das Runner-Feld `variant: v7-v3`; maßgeblich für diesen Versuch sind
Variantenverzeichnis, Provenienz und `status.experiment.variant`.
Vorabplan bleibt erhalten; spätere Anpassungen unten datiert dokumentieren.

## Anpassung P1 – 2026-10-06 vor Neustart

**Gesichtet:** Schießstandkamera mit großer halbtransparenter Startliste mittig, ungefähr x 19,5–80,5 %, y 20–66,5 %. P0-Randmasken schließen diese Grafik nicht aus. Startlisten-Seitenwechsel hat außerdem einen Abschnittsreset ausgelöst; nicht jeder bisherige Reset ist ein echter Kameraumschnitt. Noch keine validierte Qualitätsauswertung.

**Vorab für P1:** Zusätzlich zur Maske v1 die beobachtete mittige Tabelle nur bei scharfen, abdunkelnden Panelkanten an beiden Seiten und oben maskieren. Keine OCR auf Grafiktext zur Aktivierung und keine Übernahme angezeigter Nummern. Eine konservative Panelmaske umfasst x 19–81 %, y 19–68 %. Masken werden zum Sicherungszeitpunkt des Bildes ermittelt und mit dem Moment gespeichert; wartende Jobs benutzen ihren damaligen Maskenstand. Nach JPEG-Dekodierung werden die tatsächlichen OCR-Arrays als verlustfreie PNGs gesichert.

Schnittvergleich maskiert die Vereinigung der alten und neuen Grafikbereiche in beiden Bildern. Nur hinreichend unmaskierte Hintergrundkacheln zählen; Grafikwechsel sollen keine künstlichen Schnitte auslösen. Synthetische Panel-/Schnittfälle getestet; unbekannte Layouts und große reale Objektwechsel bleiben offene Risiken.

**Zusätzliche Korrektur für Schießstand:** Bei liegender Person mit Breite >1,2-facher Höhe statt stehender Rumpf-/Beinaufteilung einen vollständigen Körperbereich lesen. Eignung: Höhe mindestens 4 % Bildhöhe und mindestens eines der relativen Maße (Höhe/Bildhöhe oder Breite/Bildbreite) ≥12 %. Keine Behauptung anatomisch erkannter Körperteile. Prüftests schließen liegende Boxen ein. P0- und P1-Daten bleiben getrennt; kein Erfolg durch Körper-BIB-Ground-Truth nachgewiesen. P1 ist Overlay-/Haltungsanpassung, kein isolierter Vergleich nur eines Parameters.

P0-API/Monitoring wurden bereits bestätigt; an diesen Adressen startet P1 nach sauberem Stop. Native Quellaufzeichnung läuft dabei weiter. P1-Code und Konfiguration werden vor Start als Snapshot mit SHA-256 gesichert. Der Vorabplan und alle P0-Dateien bleiben erhalten.

## Anpassung P2 – vor Neustart am 2026-10-06

**Gemessen:** P1 zeigt trotz leerer und dünn besetzter Bereiche etwa 1,6–1,7 Analysebilder/s und vorübergehend deutlich zu alte wartende Bilder. Zusätzlich zeitweise Offline-Threadprobe; dieser Abschnitt ist dadurch mit anderer Last überlagert. Kein gemessener OCR-Qualitätsvergleich zwischen P0/P1.

**Offlineprobe, gesondert unter Parallelbelastung:** Derselbe native Kameraframe, derselbe Personendetektor, je drei Messungen nach Warmlauf. Zweiter Durchgang Median bei 6 / 4 / 3 Threads: 1,731 / 0,773 / 0,817 s; jeweils 13 vorhergesagte Personen. Das ist kein Standalone-Livebenchmark oder menschlicher Recall. Kleinere Threadzahl verändert die Modellarchitektur nicht. Erster Durchgang hatte einen JSON-Ausgabefehler nach Timing; stdout-Zeiten und Fehler bleiben separat erhalten, Probe danach mit korrekter Array-Serialisierung wiederholt.

**Vorab P2:** Vier konfigurierte CPU-Torch-Threads für beide parallel arbeitenden Stufen, keine feste Kern-Affinität. Zwei Körperbereiche und Masken v2 bleiben erhalten. Warteschlange maximal 16 Jobs, höchstens zwei je Track, FIFO statt Vorrang nach Bildgröße; Jobs älter als 3 s beim Start verwerfen. Ziel ist aktuelle Evidenz statt verspäteter kleiner Aufträge; verworfene Momente bleiben als Job-Outcomes und Auswahlprotokoll sichtbar. Kein Versprechen, dass dabei keine brauchbare BIB verloren geht. Änderungen zusammen als Überlast-/Aktualitätsvariante, kein isolierter Threadvergleich. P2 erst mit realer FPS/Queue prüfen; andernfalls weiter datiert anpassen.

Der wiederverwendete Live-v2-Runner erhält einen expliziten Schalter für konfigurierte Threadzahlen. Ohne Schalter bleibt sein bisheriges Sechs-Thread-Kriterium erhalten. Biathlon setzt ihn ausdrücklich; keine Änderung der produktiven LiveService- oder Tracker-Implementierung. Vor P2-Start bestanden 62 relevante Tests, einschließlich Stale-Regel und Erhalt des Maskenstands des gespeicherten Moments.

## Zwischenbefund Schießstand – 2026-10-06 21:24 UTC

**Betreiberbeobachtung:** Schnell fahrende Sportler verlieren Tracks; erkennbare
Nummern überwiegend beim Aufenthalt auf nahen Bahnen. Keine annotierte
Zuordnungsprüfung, keine belegte harte Grenze Bahn 6.

**Gemessen:** P2 zuletzt etwa 1,7–2,1 Analysebilder/s. Im ausgewerteten
Schießstandabschnitt ab Medienzeit 2560 s wurden 249 verschiedene Track-IDs
beobachtet; 49 davon innerhalb dieses Ausschnitts weniger als 2 s. Das sind
keine 249 nachgewiesenen unterschiedlichen Menschen oder validierten ID-Wechsel.
Auswahlentscheidungen: 1008 ausgewählt, 6810 `small_person`, 1334
`window_budget`, 289 `cadence`, 198 `pending_limit`. Wiederholte Entscheidungen
pro Person/Bild, keine personenbezogene Fehlerquote. Letzter erkannter Schnitt
bei 2442,596 s; spätere Wechsel in diesem Ausschnitt sind daher nicht durch
protokollierte Schnittresets erklärt.

**Codebefund:** Kein Bahnnummernfilter. Größenfilter mindestens 4 % Bildhöhe
und eines der relativen Boxmaße mindestens 12 % des jeweiligen Bildmaßes.
Entferntere Bahnen können dadurch von OCR ausgeschlossen werden. ByteTrack
ordnet geometrisch mit Kalman-Vorhersage und IoU zu, ohne Aussehens- oder
BIB-Reidentifikation; verlorene Tracks bleiben standardmäßig 1,5 s verfügbar.
OCR-Auswahl höchstens zwölf Aufträge in 20 s, Mindestabstand 0,6 s; dies ist
kein 10-Hz-Leser. Das 10-fps-Konfigurationsmaximum wird real nicht erreicht.

**Abgeleitet:** Niedrige Analysefrequenz, große Bewegung zwischen Bildern,
Verdeckungen und Haltungswechsel sind plausible Ursachen für Trackabbrüche.
Entfernung/Größenfilter und begrenztes Lesebudget erklären zusätzlich fehlende
Nummern; aus der Beobachtung folgt keine erwiesene Mindestanforderung 10 Hz.

**Folgeprüfung:** Native, kontinuierliche Ankunft-/Abfahrtsequenz sichern,
Geometrie und ID-Wechsel zeitlich prüfen; anschließend schnellere geometrische
Zwischenbildverfolgung und gezielte OCR-Momente als getrennte Variante testen.
Häufigere OCR allein repariert keine Track-Zuordnung. Keine pauschale
Lockerung von IoU oder Übernahme alter Nummern bei unsicherer Zuordnung.


## Forensische Zwischenanalyse – 2026-10-06

Die [P2-Forensik](BIATHLON_FORENSIK_P2_20261006.md) untersucht den eingefrorenen
69-Minuten-Stand sowie gesondert Schießstandabschnitt 23. Sie trennt drei
Kameras, technische Tracks von realen Personen, Filter-/Queueverluste und
Identitätsvermischung. Die ergänzende Detektorprüfung zeigt frühe Verluste
bei liegenden Athleten und OCR-Aufwand auf Hintergrundpersonen. Keine
Implementierung oder Änderung des laufenden Tests im Rahmen dieser Analyse.
