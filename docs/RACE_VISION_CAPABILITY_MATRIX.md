# Race Vision – Capability Matrix / Operating Envelope

Stand: **2026-10-07**, Checkout `test/biathlon-live-v1`. Dokumentarische
Auswertung vorhandener Untersuchungen; keine Implementierung,
Konfigurationsänderung und kein neuer Versuch.

**Zielanforderungen ab 2026-10-26:**
[RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md). Die historische Matrix
beschreibt nachgewiesene Fähigkeiten; sie belegt weder die neue Drei-Lesungen-
Rate noch 10:1-Last oder eine bestimmte Mehrpersonen-Kapazität.

## Freigabeergänzung 0.1.3 (2026-10-07)

Field Baseline 0.1.3 übernimmt ausschließlich V7-Leser und Rumpfcrop in den
normalen Livepfad; keine sportspezifischen Versuchsflows. Freigegeben für
betreute Beobachtung, Monitoring, Datensammlung, API-Konsum und spätere
Auswertung. Keine ungeprüfte automatische Identitäts-/Ergebnisentscheidung
oder Korrektur von Zeitnehmerdaten. Die historische Matrix wird dadurch
nicht pauschal GREEN. Ein kurzer Vergleich belegt bessere Laufzeit,
aber keine globale Qualität: [Field Baseline](FIELD_BASELINE_0_1_3.md).
`plausible` bleibt technische Aggregation; der vorübergehende Fehler
107 statt 507 ist für diesen Beobachtungsbetrieb ausdrücklich akzeptiert.

## Executive Summary

**Am besten belegt ist die unterstützte Beobachtung eines Crosslauf-Zieleinlaufs
mit gut sichtbaren Nummern, definierter Zielzone und dem schnellen V7-Leser.**
Detektion und OCR liefen gemeinsam auf dem Lenovo M75q Gen 5 mit Ryzen 5
8500GE und CPU-Inferenz stabil bei etwa 4,1 Analysebildern/s. Im menschlich
annotierten Ausschnitt wurden je Variante 30–37 von 46 lesbaren Nummern
bis Trackende +15 s richtig plausibel. Bei den erfolgreichen Fällen lag die
Wissenszeit median etwa 0,8 s nach der geometrischen Linienquerung.

Das ist eine **YELLOW-Fähigkeit für eine Produktion mit menschlicher Prüfung**,
noch keine GREEN-Fähigkeit für ungeprüfte automatische Identifikation.
Die drei Varianten hatten 2–5 Personen mit falscher plausibler Nummer;
die Fehlanteile unter den eindeutig überprüfbaren ausgegebenen Paaren
betrugen 6,3–12,8 %. Teilweise lesbare Referenzen zeigen zusätzliche
Widersprüche. Der Versuch belegt die Leistungsfähigkeit dieser Hardware,
aber nicht eine beliebig zuverlässige Ausgabe.

**Einzelstarts sind ein sinnvoller nächster Einsatzbereich, bisher jedoch nicht
als zuverlässiger Gesamtprozess nachgewiesen.** Das Ski-Material mit
30-s-Startabstand belegt brauchbare Einzelbildlesungen großer Leibchen.
Sprünge und Standbilder schließen einen belastbaren Nachweis stabiler
Identität oder Erkennung vor dem Start aus. Doppelstarts und eine Kapazität
von vier, acht oder zehn gleichzeitig relevanten Athleten sind nicht belegt.

Der vollständige Biathlonlauf zeigt **unterschiedliche Grenzen je Ansicht**:
Start: verworfene ausgewählte Bilder und Queue-Überlast;
Schießstand: fehlende/ungeeignete Athletenboxen und Helfer als OCR-Ziele;
Ziel: viele kurze oder größenbedingt ungeeignete Tracks, trotz häufig leerer
OCR-Queue. Liegend schießende Athleten sind im untersuchten Aufbau aktuell
nicht zuverlässig unterstützt. Für **stehendes Schießen** fehlt eine
getrennte, menschlich geprüfte Auswertung.

**Keine sportliche Ende-zu-Ende-Klasse erreicht hier GREEN für unbeaufsichtigte
Nummernausgabe.** GREEN ist der begrenzte technische Nachweis gemeinsamer
CPU-Verarbeitung und beobachtbarer Ergebnisse im Crosslauf-Rezept.
Das bedeutet weder, dass die Hardware ungeeignet ist, noch, dass jeder
Einsatzfall unbrauchbar wäre.

## Bewertungsmaßstab und Geltungsbereich

| Einstufung | Bedeutung in diesem Dokument |
|---|---|
| GREEN | Im angegebenen Umfang praktisch brauchbar und ausreichend belegt. |
| YELLOW | Unter ausdrücklich genannten Randbedingungen brauchbar; verbleibende Fehler erfordern Prüfung. |
| ORANGE | Experimentell, mit beobachteten relevanten Einschränkungen. |
| RED | Für den beschriebenen Zweck aktuell nicht zuverlässig unterstützt; konkrete Gegenbelege vorhanden. |
| GREY | Die vorhandene Evidenz reicht für diesen Einsatzfall nicht aus. |

Die Matrix beurteilt **Person → richtige Personenzuordnung → richtige plausible
BIB**. Eine einzelne richtige Rohlesung genügt dafür nicht. Ein GREY-Feld
ist keine Feststellung technischen Versagens. GREEN/YELLOW für Monitoring
ist kein Freibrief für automatische Namensgrafiken, Ergebnisse oder Zeitnahme.

Aussagen werden als **gemessen** (gespeicherte Daten/Labels), **gesichtet**
(visuelle Prüfung), **abgeleitet** (Einordnung dieser Befunde) oder
**Hypothese** bezeichnet. Ratings und Produktgrenzen sind abgeleitet.
Eine experimentelle Auswahl ist kein zufälliger repräsentativer Stichprobenzug.
Wiederholte Videoloops liefern keine neuen unabhängigen Athleten.

### Welche Implementierung wurde tatsächlich geprüft?

| Profil | Vorhandene Variante und Bedeutung |
|---|---|
| Basis 0.1.2 | Historischer langsamer Leser; E0/E1 vergleichen ihn überwiegend durch Wiedergabe mit angenommenen Lesezeiten. Keine Übertragung der V7-Livewerte auf diese Basis. |
| C1 Crosslauf Live-v2 | RT-DETRv2 R18 @640, V7 `db_mobilenet_v3_large@384` + PARSeq, Rumpfausschnitt, v3 beziehungsweise exact2; Zielzone, Linienquerung und begrenztes Lesefenster. Echte gemeinsame CPU-Inferenz. |
| S1 Ski-Start | Schneller V7-Rumpfleser, Startzone und eigenes Versuchslimit/-intervall; diskontinuierliche Quelle. Nur Einzelbild-OCR wird fachlich bewertet. |
| B1 Biathlon P2 | Schneller Leser, Rumpf-/untere Regionen, Schnitt-/Segmentbehandlung, exact3; andere Auswahl- und Queue-Regeln als C1. Vollständiger Programmstream. |

Diese Profile sind vorhandene **Versuchsrezepte im Checkout**, keine Zusage,
dass der installierte Dienst oder eine generische Standardkonfiguration
bereits dieselben Eigenschaften besitzt. Ergebnisse verschiedener Profile
werden nicht zu einem fiktiven gemeinsamen Produktstand vermischt.

### Begriffe und Nenner

- Ein technischer Track ist keine reale Person und kein Wettkampfteilnehmer.
- Track-`confirmed` bedeutet technische Spuraktivierung, keine bestätigte BIB.
- BIB-`plausible` bedeutet Erfüllung einer Aggregationsregel, keine Wahrheit.
- Ein `candidate`/eine Ziffernlesung kann Werbung, eine Teilnummer oder eine
  Nachbarperson betreffen. OCR-Score ist keine kalibrierte Richtigkeitswahrscheinlichkeit.
- Dauerhaft verdeckte oder nicht sichtbare BIB sind kein OCR-Fehler. Sie dürfen
  nicht als lesbare Referenzen im Recall-Nenner stehen.
- Nicht gelesen bedeutet nicht „keine BIB vorhanden“.
- Zeit bis Wissen ist für einen wartenden Starter kein Ersatz für „vor dem
  tatsächlichen Start bekannt“. Offizielle Start-/Zielereignisse fehlen als Referenz.

## Belege und Qualität der Referenzen

| ID | Untersuchung | Verfügbare Beispiele / Ergebnis | Aussagegrenze |
|---|---|---|---|
| E0 | [E0 innerhalb E1](E1_V1.md) | 10 min Erdmannsdorf; 96 menschlich eingeordnete Personen, davon 47 lesbar. V7/v3 34/47 richtig im Bild, 5 falsch; exact2 31/47, 1 falsch. | Nicht blind; Wiederverwendung/Entwicklungsmaterial; Wiedergabe mit angenommenen OCR-Zeiten, kein gemeinsamer Live-Nachweis. |
| E1 | [E1](E1_V1.md) | Blinde eingefrorene Referenz: 258 Personen, 75 lesbar, 29 unlesbar, 145 ohne BIB, 9 unklar. V7/v3 30/75 richtig im Bild, 8 falsch; exact2 27/75, 4 falsch. | Vorabkriterien nicht erreicht. Nur 4 lesbare Personen aus Rollski-Start/-Ziel. Keine Gruppen-/Technik-Stratifizierung; angenommene Servicezeiten. |
| H1 | [Holdout](HOLDOUT_V1.md), [OCR](OCR_PROBE_V1.md), [Trackentscheidung](TRACK_DECISION_V1.md) | Menschliche BIB-Annotationen; OCR-Entwicklungsvergleich 65 lesbare Ziele: schwerer Leser 41/65 vollständig richtig, Cross 17/21, Rollski 24/44. Trackregel F2/S1: 30 richtig, 2 falsch, 10 offen bei 42 prüfbaren Tracks; zusätzlich 4 falsche Ausgaben ohne BIB. | Andere Leser/Offline-Modi, Entwicklungsdaten, kein Nachweis des heutigen CPU-Live-Rezepts. Panelzahl ist keine Athletenzahl. |
| H2 | [Temporale Studie](TEMPORAL_BIB_V1.md), [BIB-Evaluation](BIB_EVALUATION.md) | 19 relevante Cross- und 20 Rollski-Skating-Tracks; brauchbare M3-Fenster median 6,8 s versus 1,3 s. 15/20 Ski-Fenster unter 3 s, 7 unter 1 s. | Geometrische/Selektionsfenster, keine direkte Messung der BIB-Sichtbarkeit. Klassische Technik fehlt. |
| X1 | [Früherer Crosslauf E2E](E2E_CROSSLAUF_V1.md) | 57,5 min; 107 als Teilnehmer gesichtete Querungen, 81 als vollständig lesbar gesichtet, 65 richtige plausible Nummern nach Korrekturen. | Agentensichtung statt unabhängiger menschlicher BIB-Ground-Truth; Offline-Analyse mit 10 Hz und angenommener Wissensverzögerung +2 s. Kein belastbarer Live-Recall. |
| X2 | [Dichte Abfragen](DENSE_QUERIES_V1.md) | Dieselbe Crossquelle: Basis 65 richtig/0 falsch, dichtere Varianten bis 75 richtig, aber 3–8 falsch bei höherem OCR-Aufwand. | Entwicklungsvergleich/Simulation, nicht unabhängige Sportfallvalidierung. Mehr Frequenz allein reicht nicht. |
| L1 | [Live-v1](LIVE_TEST_V1.md), [Überlast](OVERLOAD_V1.md), [Relevanz](RELEVANCE_V1.md) | Frühere schwere OCR erzeugte echten Dauerstau; Relevanzstudien zeigen viel Aufwand auf zu kleinen/nicht relevanten Personen. Localizer-Vorfilter und Lesepausen nach Fehlversuchen waren nachteilig. | Teilweise andere Hardware, Versionen und simulierte schnelle Leser. Alte Überlast ist kein allgemeiner Beweis gegen V7. |
| C1 | [Live-v2](LIVE_TEST_V2.md) | Drei echte CPU-Livevarianten, insgesamt ca. 6 h 38 min. Blinde 60-Personen-Referenz, 46 eindeutig lesbare dreistellige BIB. 30–37/46 richtig bis +15 s, 2–5 falsche Personen. | Wiederholte Quelle; auf geometrisch gefundenen Querungen ausgewählter Review, keine Referenz für alle übersehenen Athleten. Keine belastbare 1-/2-stellige oder Gruppen-Unterauswertung. |
| S1 | [Ski-Start 06.10.](SKI_START_TEST_V1.md) | Gültiger Lauf ca. 4 h 20 min; 60 bewusst ausgewählte Rohlesungsfälle: 30 lesbar, 26 Nichtathleten, 4 teilweise lesbar. Historisch richtige Nummer in Roh-OCR 18/30; 4 falsche Ziffernlesungen, 8 ohne Ziffern. | Diskontinuierlicher Stream, wiederkehrende Kampfrichter und OCR-stratifizierte Auswahl. Kein globaler OCR-Recall und keine Trackbewertung. |
| B1 | [Biathlon P2, vollständiger Lauf K](BIATHLON_FORENSIK_P2_20261006.md) | 3 h 30 min, 10.254 technische Tracks; 93 jemals plausible Tracks, 88 final plausible, 61 verschiedene finale Nummernstrings. Vollständige Logs und OCR-Eingaben gesichert. | Keine vollständige menschliche Athleten-/BIB-Ground-Truth. Diese Zahlen sind kein Recall bei etwa 80 Teilnehmern. Native Videokopie fehlt für die letzten ca. 16½ min. |

Ein eigenständiger formal ausgewerteter Versuch **E2** wurde im vorhandenen
Untersuchungsregister und den bekannten Experimentablagen nicht gefunden.
**E2E Crosslauf** ist vorhanden und oben berücksichtigt; die Namen sind nicht
als dieselbe Untersuchung zu behandeln.

### Nachprüfung der vorhandenen Rohdaten

**Gemessen:** Die vier referenzierten Dateien der eingefrorenen C1-Ground-Truth
(`worklist`, `classification`, `ground_truth`, `annotation_index`) stimmen
weiter mit den gespeicherten SHA-256 überein. Die E1-Dateien
`confirmed_v1.json`, `cases_v1.json` und `report_v1.txt` stimmen zwischen
Repository und externer Experimentablage überein. S1-Reviewexport und
Auswertung enthalten die oben genannten 30/26/4 Fälle. Keine Labels wurden
verändert oder durch Modelllesungen ergänzt.

Bei historischen Reviewsets bedeuten UI-Fertigstellungsflags nicht immer
„fachlich unbenutzt“: Im Rollenreview stehen 188 Datensätze, aber nur 110
`complete`-Flags. Bei Holdout-Reviews existieren nutzbare Antworten trotz
nicht gesetztem Gesamtflag. Hier werden die dokumentierten, jeweils
aufgabenspezifischen Auswertungen verwendet; nicht pauschal sämtliche
UI-Datensätze als vollständig annotierte neue Referenz gezählt.

Bekannte externe Primärablagen:

- `/home/tori/race-vision-e0/` und `/home/tori/race-vision-e1/`;
  eingefrorene E1-Referenz zusätzlich unter `experiments/e1/ground_truth/`.
- `/home/tori/race-vision-live-v2/ground_truth_frozen_20261005T170939Z/`
  und `/home/tori/race-vision-live-v2/final_20261006/`.
- `/home/tori/race-vision-ski-start-20261006/raw_ocr_review/ski_raw_20261006_01/`.
- `/home/tori/race-vision-biathlon-20261006/final_snapshot_20261007/derived/`;
  finaler Archivnachweis unter `artifacts/biathlon-p2-final-20261007.*`.

Die vorhandenen Sicherungen und Zwischenstände bleiben erhalten. Dieses
Dokument ersetzt weder deren Rohdaten noch deren datierte Berichte.

## Capability Matrix

Alle Einstufungen in den folgenden Tabellen sind **abgeleitet**. Angegebene
Zähler stammen aus den referenzierten Untersuchungen; sie sind keine neu
erhobenen Sportfall-Teilnehmerzahlen. Wo ein Fall nicht separat annotiert
ist, wird genau diese Unsicherheit genannt.

### Laufsport

| Einsatzfall | Status | Stützende Evidenz / vorhandene Metrik | Randbedingungen und verbleibende Unsicherheit |
|---|---|---|---|
| Einzelner Läufer am Ziel | **YELLOW** | C1: 46 lesbare Referenzen, 30–37 richtige bis +15 s, 2–5 falsche Personen; X1 gesichtete überwiegend einzelne Einläufe. | C1-Zielrezept, gut sichtbare frontale BIB, menschliche Prüfung. Kein separat gezählter reiner Einzel-Funnel; keine ungeprüfte automatische Ausgabe. |
| Zwei Läufer | **GREY** | Crossquellen enthalten Mehrpersonenszenen, aber keine als genau zwei relevante Athleten ausgewertete Referenz. | Aus Einzelbeispielen keine verlässliche Doppel-Kapazität ableitbar; Nachbarzuordnung/Verdeckung möglich. |
| Kleine Gruppe | **GREY** | E1/C1 enthalten unterschiedliche Bildbelegungen, aber keine belastbare Gruppengröße zu ihren Qualitätswerten. | Kein belegtes Maximum von 4–8. Für betreute Beobachtung versuchbar, Qualität als Gruppenfall nicht nachgewiesen. |
| Dichter Zieleinlauf / Pulk | **ORANGE** | E1 active1: V7/v3 22/59 lesbare Referenzen richtig im Bild, exact2 20/59; relevante Queue-/Zuordnungsverluste. L1/X2 belegen Dichte-/Mehrabfrageprobleme. | E1-Wiedergabe, keine heutige C1-Pulk-Ground-Truth. Kein belegter Schwellwert „ab zehn“. |
| Massenstart | **GREY** | Keine eigenständige menschlich validierte Crosslauf-Massenstartauswertung gefunden. | Ein Zieleinlauf oder eine dichte Bildszene ist kein Nachweis für Massenstart. |

### Skilanglauf

| Einsatzfall | Status | Stützende Evidenz / vorhandene Metrik | Randbedingungen und verbleibende Unsicherheit |
|---|---|---|---|
| Klassische Technik | **GREY** | H2 benennt fehlendes klassisches Vergleichsmaterial. S1 ist nicht nach Technik annotiert. | Keine belastbare Überlegenheit gegenüber Skating; Startaufstellung allein klassifiziert die Lauftechnik nicht. |
| Freie Technik / Skating | **ORANGE** | H1/H2: Rollski-Skating, u. a. 24/44 vollständige Rohlesungen beim schweren Offline-Leser; 20 Tracks mit kurzen Auswahlfenstern. | Rollski als Annäherung, kein gleichwertiger Schneetest; kein gepaarter Vergleich zur klassischen Technik. |
| Einzelstart | **ORANGE** | S1: Betreiberangabe ca. 30-s-Abstand, bis ca. 90 s Warteposition; 18/30 lesbare Rohfälle mit richtiger Nummer. | Gute Leibchen-OCR möglich. Schnitte/Standbilder, unreine IDs und selektiver Review verhindern Nachweis „Nummer vor Start richtig zugeordnet“. |
| Doppelstart | **GREY** | Kein separat geprüfter Doppelstart-Funnel. | Weder S1-Einzelstart noch Rollski-Startfeld belegen diesen Fall. |
| Kleine Startgruppe | **GREY** | Rollski-Startbeispiele vorhanden, keine Gruppen-Größenlabels und Erfolgsquoten. | Keine belegte Grenze 4/8; Verdeckung, Rollenfilter und Trackreinheit offen. |
| Größere Startgruppe / Massenstart | **ORANGE** | Rollski-Start/Trackreview zeigen Rollenverluste und einen gesichteten Personenwechsel 112/113 innerhalb einer ID. E1 frauenstart: 0/3 lesbare Referenzen richtig im Bild. | Entwicklungs-/Proxy-Material; nicht quantifizierter echter Schnee-Massenstart. Keine allgemeine Grenze >10. |
| Ziel | **ORANGE** | E1 frauenziel 0/1 lesbare Referenz; H1 zeigt grundsätzlich lesbare Rollski-BIB; B1 Ziel enthält Rollski-/Biathlonbewegung mit vielen kurzen Tracks. | Sehr kleine direkte E1-Referenz, kein belastbarer Schnee-Ski-Zieltest. Seiten-/Beinnummern sind Chancen, noch keine geprüfte Rettungsquote. |

### Biathlon

| Einsatzfall | Status | Stützende Evidenz / vorhandene Metrik | Randbedingungen und verbleibende Unsicherheit |
|---|---|---|---|
| Einzelstart | **GREY** | B1 enthält Startansichten und erfolgreiche Lesungen; Einzelstarter nicht separat mit tatsächlichem Startzeitpunkt annotiert. | Kein Test von 20/30/60-s-Abständen als isoliertem Betrieb. Lange Wartezeit kann helfen, beweist aber keine Identitätsreinheit. |
| Doppelstart | **GREY** | Keine abgegrenzte Doppelstartreferenz. | Gemeinsamer dichter Startbereich ist kein Doppelstartnachweis. |
| Kleine Startgruppe | **GREY** | B1-Startdaten ohne relevante Athletenanzahl pro Frame. | Keine Belastbarkeitsgrenze 4–8; Helfer und Wiederholungs-IDs enthalten. |
| Dichter Startbereich | **ORANGE** | B1 Start: 1.153 technische Tracks, 923 mit eigenem Attempt, 245 mit Lesung, 25 jemals plausible; 4.492 max-pending-Drops. | Tatsächlicher Ressourcen-/Auswahlverlust belegt, aber kein Athleten-Recall. Trackmix und Verdeckungen erschweren sichere Zuordnung. |
| Schießstand stehend | **GREY** | B1 enthält aufrechte Personen; keine menschlich getrennte Population stehend schießender Athleten. | Aufrechte Helfertracks sind kein Nachweis für stehendes Schießen. Technisch günstiger denkbar, aber Hypothese. |
| Schießstand liegend | **RED** | B1 Abschnitt 23: vier gezielt geprüfte native Frames; große liegende Athleten fehlen in Tracks oder haben Teilboxen. Einzelner kompletter Körper score 0,431, stärkere Teilbox 0,629. | Personendetektion, Aktivierung und Körperregionen scheitern bereits vor OCR. Nicht jede liegende Person wird verfehlt; kein globaler Detektor-Recall aus vier Frames. |
| Ziel | **ORANGE** | B1 Ziel: 1.872 technische Tracks, 789 mit Attempt, 202 mit Lesung, 16 jemals plausible; 40,7 % Tracks unter 2 s. Visuell belegte Helfer-Fehlalarme. | Schnelle Durchläufe, kleine/kurze Boxen und no-hit; Queue oft leer. Kein menschlich geprüfter vollständiger Athleten-Funnel. |

### Perspektive, Haltung und Umfeld

| Situation | Status | Beleg | Konkrete Grenze |
|---|---|---|---|
| Frontal, gute BIB-Sicht | **YELLOW** | C1 Crosslauf, H1 und einzelne S1-Leibchen. | Menschliche Prüfung, ausreichende Region und mehrere unabhängige richtige Lesungen; keine frontal annotierte Gesamtquote. |
| Seitlich | **ORANGE** | H1/H2, X1 und B1: kurze/kleine/teilverdeckte BIB-Fenster; regionale Lesungen teilweise möglich. | Kleine Seitennummern und Armverdeckung; kein eigener Seiten-Recall. |
| Rücken | **ORANGE** | B1 besitzt mehrere Nummernpositionen und entsprechende OCR-Regionen. | Rückennummern technisch erreichbar, aber keine getrennte menschliche Rückenreferenz. Implementierte Region ist keine Erfolgsmessung. |
| Gebückt | **ORANGE** | Rollski-Skating H2 und B1 liefern wechselnde Geometrie/Teilboxen. | Keine sauber getrennte Haltungsklasse; Körperregion kann BIB verfehlen. |
| Liegend | **RED** | B1 Abschnitt 23, belegte Detektions-/Aktivierungs- und Teilboxprobleme. | Gilt für die getestete Biathlonproduktion, kein universeller Beweis gegen jede horizontale Person. |
| Teilweise verdeckte BIB | **ORANGE** | C1: z. B. 164→64, 530→30; S1 104→04 mit OCR-Score 0,9996. | Wiederholte Teilnummer kann die richtige Vollnummer verdrängen. Kein Mindestziffernfilter zulässig, weil echte kurze BIB existieren. |
| Mehrere überlappende Personen | **ORANGE** | H1/X2 Nachbarlesungen; B1 mindestens vier visuell belegte unreine IDs. | Box-/Cropzuordnung und IoU-Tracking sichern reale Identität nicht zuverlässig. Keine globale Switchrate bekannt. |
| Statische Helfer/Trainer im Bild | **ORANGE** | S1-Review 26 Nichtathleten; B1 drei gesichtete Helfertracks verbrauchten 45,0 s OCR in Abschnitt 23, zwei Ziel-Helfertracks wurden BIB 1 plausibel. | Helfer korrekt als Personen zu tracken ist sinnvoll; ihre zuverlässige automatische OCR-Ausgrenzung ist derzeit **RED**. `unknown` ist keine Athletenbestätigung. |

### Bereits belegte technische Fähigkeiten

| Fähigkeit | Status im begrenzten Umfang | Nachweis und Grenze |
|---|---|---|
| Gemeinsame CPU-Detektion und schneller Leser, C1 | **GREEN** | Ca. 6 h 38 min, ca. 4,1 Analyse-fps, keine Bildlücken >1,5 s; kein Hardwarewechsel erforderlich. Kein Qualitäts- oder Dichteversprechen. |
| Track-ID, Kandidat, Regelstatus und Debugdaten beobachtbar machen | **GREEN** | Bestehende API, Live-Monitor und gespeicherte Laufdaten in C1/S1/B1. Anzeige stabiler IDs garantiert keine reale Identität. |
| Rohlesungen zur menschlichen Einzelbildprüfung bereitstellen | **GREEN** | S1: 60 überprüfte Fälle mit Crop und OCR-Rohdaten; keine vollautomatische Entscheidung zugesagt. |
| Kamerübergreifende Athletenidentität | **RED** | B1 `camera_reidentification=false`; Segmentwechsel und gleiche Nummerstrings ersetzen keine Camera-ReID. |
| Offizielle Start-/Zielzeitnahme aus Füßen | **GREY** | C1 geometrische Querung aus Personenbox-Unterkante; keine offizielle Ereignis-/Fußpunktreferenz. Nicht als validierte Zeitnahme anbieten. |

## Messbare Randbedingungen statt erfundener Grenzwerte

| Dimension | C1 Crosslauf | S1 Ski-Start | B1 Biathlon |
|---|---|---|---|
| Gleichzeitig reale Athleten | Nicht als Gruppengröße annotiert. Maximal drei wartende Track-IDs **ist keine** Athletengrenze. | Einzelstarts laut Betreiber; Wartende/Helfer zusätzlich. Keine vollständige Athletenbelegungszählung. | Nicht annotiert. Technische aktive Tracks enthalten Helfer, Splits und Teilboxen. |
| Trackdauer | Kein belastbarer sportfallspezifischer typischer Wert aus der 60-Personen-Referenz. Historischer H2-Cross-Median 15,0 s ist ein anderer Versuch. | Wartezeit bis ca. 90 s laut Betreiber; Trackdauer wegen Sprüngen nicht sportlich interpretierbar. | Technisch median Start 6,18 s, Schießstand 6,42 s, Ziel 2,74 s; nicht Dauer realer Athleten. |
| Personen-/BIB-Größe | Review-Ansichten: Personenhöhe 239–403 px bei 720p, median 289 px. Beschreibender Stichprobenbereich, kein Mindestmaß. Keine daraus abgeleitete BIB-Größenschwelle. | Reviewauswahl u. a. Personenhöhe mindestens 200 px; Onlinezone ab 20 % Bildhöhe. Große Leibchen, keine vollständig vermessene relative BIB-Größe. | Größeneligibilität: Höhe ≥4 % und max(Höhe/Bildhöhe, Breite/Bildbreite) ≥12 %. Das misst Personbox, nicht BIB-Lesbarkeit. |
| BIB-Position | Überwiegend gut sichtbare Rumpfnummer; eindeutige Referenzen dreistellig. | Große Leibchen, Werbung im Rumpfausschnitt; Teilziffern möglich. | Vorder-/Rückennummer, kleine Seiten-/Beinnummern laut Material; keine Positionsquoten. |
| Perspektive/Distanz | Statische Zielansicht; physische Kameradistanz unbekannt. | Startansicht, Sprünge und Standbilder; Distanz unbekannt. | Wechselnde Ausschnitte von drei Orten, Nah-/Fernansichten; keine metrische Kamerakalibrierung. |
| Analyse-fps | 4,113–4,155; Quellvideo 50 fps. | Mittel 3,653 im gültigen Lauf. | Gesamtmittel 2,026; Median Start/Schießen 1,8, Ziel 2,3. Quelle 50 fps. |
| OCR-Servicezeit | Median 0,137–0,145 s. | Median 0,141 s. | Median Start 0,245 s, Schießen 0,288 s, Ziel 0,263 s. Andere Regionen/Last als C1. |
| Auswahl/Lesefenster | Zielbereich −3/+2 s, gepufferte Bilder; nach beobachteter Querung aktiviert. Limit 15, tatsächlich median 9, maximal 11 Attempts; 0,333-s-Auswahlintervall bei 4,1 fps ergibt nicht automatisch 3 Hz. | Erste drei Versuche mit 0,5-s-Abstand, danach 7 s, Limit 15 je Track; Freeze-Wiederholungen berücksichtigt. | Bis 12 ausgewählte Bilder/20 s, 0,6-s-Abstand; zwei pending je Track, global 16; stale nach 3 s. Kein identisches Zielrezept für alle Orte. |
| Queue und Lücken | Median Bildalter bei OCR ca. 1,5 s, Maximum ca. 7,6 s; keine analyselosen Lücken >1,5 s. | Maximal fünf wartende Tracks/Jobs, am Ende kein Backlog; keine Lücke >1,5 s. | Median pending Start/Schießen/Ziel 13/2/0; Queue am Ziel in 64,1 % der Telemetrie leer. Keine Analyse-Lücke >1,5 s, aber schnelle Bewegungsphasen zwischen Analysebildern können fehlen. |

**Abgeleitet:** Gute Analyse-Kontinuität und niedrige Queue-Latenz beweisen
nicht, dass der beste lesbare Moment gewählt wurde. Eine 50-fps-Quelle wird
nicht mit 50 Hz detektiert. Fehlende BIB bei schneller Passage kann vor der
OCR entstehen, ohne dass die Queue jemals überlastet ist.

### E1 nach Quellabschnitt: Unterschiede sind real, Kapazitätsgrenzen nicht

**Abgeleitet aus den gespeicherten E1-Falldaten**, Modus Wiedergabe mit
angenommenen Servicezeiten; kein neuer Lauf:

| Abschnitt | Referenzpersonen / lesbar | V7/v3 richtig im Bild / falsche Personen | V7/exact2 richtig im Bild / falsche Personen |
|---|---:|---:|---:|
| active4, Erdmannsdorf | 24 / 8 | 5/8 / 3 | 5/8 / 2 |
| active5, Erdmannsdorf | 6 / 4 | 3/4 / 1 | 2/4 / 0 |
| active1, Erdmannsdorf | 161 / 59 | 22/59 / 4 | 20/59 / 2 |
| frauenstart, Rollski | 48 / 3 | 0/3 / 0 | 0/3 / 0 |
| frauenziel, Rollski | 19 / 1 | 0/1 / 0 | 0/1 / 0 |

Sechs Referenzpersonen im gesamten Abschnitt bedeuten nicht sechs gleichzeitig
relevante Athleten. Die schwächeren Abschnitte widerlegen eine pauschale
Aussage „Crosslauf funktioniert immer sehr gut“, liefern aber keine
Sportlerzahl, oberhalb derer das aktuelle System zwingend versagt.

### Vollständiger Biathlon-Funnel nach Ort

**Gemessen, vollständige 3 h 30 min**, nicht die frühere 69-min-Stichprobe:

| Ort | Technische Tracks | Mit eigenem Attempt | Mit Lesung | Jemals / final plausible | no_attempt | no_reading | unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Start | 1.153 | 923 | 245 | 25 / 25 | 229 | 679 | 220 |
| Schießstand | 7.187 | 2.273 | 494 | 52 / 48 | 4.914 | 1.779 | 446 |
| Ziel | 1.872 | 789 | 202 | 16 / 15 | 1.083 | 587 | 187 |

Weitere 42 Tracks liegen in nicht eindeutig zugeordneten Abschnitten.
Start hat tatsächlich 230 Tracks ohne **eigenen** Attempt: Ein solcher
Track erhielt eine zugeordnete Nachbarlesung und zählt daher nicht zum
finalen `no_attempt`. Die Finalzustände und „jemals“ sind unterschiedliche
Zeitpunkte; die Spalten dürfen nicht zu einem identischen Partitionierungsfunnel
addiert werden. Einen unabhängigen BIB-`confirmed`-Zähler gibt es nicht.

**Gemessen:** Start wählte 10.292 Bilder, führte 5.129 Attempts aus und
verlor u. a. 4.492 durch `max_pending` sowie 556 durch stale. Schießstand
wählte 23.415 bei 20.997 Attempts, Ziel 7.582 bei 6.968 Attempts.
Viele Schießstand-/Zieltracks hatten bereits kein geeignetes ausgewähltes Bild:
4.751 Schießstandtracks und 1.027 Zieltracks waren durchgehend größenineligible.
Das sind technische Boxen, keine gesicherten Athletenmisses.

**Gesichtet:** Vier belegte unreine IDs, darunter Helfer→Athlet und
unterschiedlich gekleidete Athleten, schließen eine naive Interpretation
„eine ID = ein Athlet“ aus. Wiederholte unterschiedliche Nummern allein
beweisen keinen Switch. Hintergrundhelfer als langlebige Tracks erklären
OCR-Aufwand ohne BIB, aber nicht alle fehlenden Athleten.

**Abgeleitet:** Weder Einzelkamera-Recall noch deduplizierter Drei-Kamera-Recall
ist ohne Personen-/BIB-Referenz berechenbar. 61 unterschiedliche finale
Strings können falsche Nummern oder Mehrfachidentitäten enthalten. Ein
Athlet kann später anderswo erkannt werden; dessen Rettungsquote ist hier
nicht gemessen. Camera-ReID könnte zusätzliche Zuordnung liefern, würde
aber die vorgelagerten Detektions-/Lesefehler nicht automatisch beheben.

## Prüfung der Arbeitshypothesen A–I

| Hypothese | Urteil | Begründung |
|---|---|---|
| A: Crosslauf mit einzelnen/wenigen Läufern funktioniert sehr gut | **TEILWEISE** | C1 belegt brauchbare schnelle Ergebnisse unter günstigen Zielbedingungen. 65,2–80,4 % richtige bis +15 s und relevante falsche Ausgaben rechtfertigen „sehr gut“ als allgemeine automatische Qualität nicht; wenige Läufer nicht separat gezählt. |
| B: Klassisch ist für Personendetektion günstiger als Skating | **NICHT GENÜGEND DATEN** | Keine vergleichbaren klassisch/Skating-Detektionslabels. Andere Quellen, BIB und Kamera würden einen Vergleich verzerren. |
| C: Einzel-/Doppelstart ist bereits produktiv | **NICHT GENÜGEND DATEN** | S1 stützt Rohlesefähigkeit beim Einzelstart, aber nicht durchgängige richtige Identität vor Start. Doppelstarts fehlen. |
| D: Kleine Gruppen bis 4–8 funktionieren ausreichend | **NICHT GENÜGEND DATEN** | Keine Qualitätsauswertung nach gleichzeitig relevanten Athleten. Technische Queue-/Trackzahlen sind kein Ersatz. |
| E: Größere Massenstarts/>10 sind durch Last, Tracking, Verdeckung problematisch | **TEILWEISE** | Dichte Startszene B1 zeigt echte Queue-Verluste und unreine IDs; H1 zeigt Verdeckung/Zuordnung. „>10“ und alle Massenstarts sind nicht als Schwelle geprüft. |
| F: Biathlon-Einzelstart bei 20/30/60 s könnte gut funktionieren | **NICHT GENÜGEND DATEN** | Plausible Entwicklungshypothese; solche isolierten Abstände mit Startreferenz wurden nicht ausgewertet. |
| G: Liegendes Biathlonschießen wird nicht ausreichend unterstützt | **BESTÄTIGT** | Gezielte Schießstandsichtung belegt fehlende/partielle Athletenboxen und Aktivierungsverluste vor OCR. Aussage gilt für den getesteten Aufbau, nicht als globale Prozentzahl. |
| H: Stehendes Schießen wesentlich besser; separat bewerten | **NICHT GENÜGEND DATEN** | Getrennte Bewertung ist erforderlich. Aufrechte Helfer dürfen nicht als stehende Schützen dienen; ein tatsächlicher Qualitätsvergleich fehlt. |
| I: Skating schlechter als klassisch wegen Körpergeometrie | **NICHT GENÜGEND DATEN** | Skating hat belegte kurze Gelegenheiten und wechselnde Geometrie, aber keine vergleichbare klassische Kontrollgruppe. |

## Empfohlene derzeitige Produktgrenzen

### Heute bereits einsetzbar

**Abgeleitet:** Als Assistenzsystem für einen fachkundigen Beobachter:
Personenboxen und technische IDs verfolgen, mögliche BIB mit Regelstatus
anzeigen, Rohlesungen/Crops prüfen und die Verarbeitung nachträglich
nachvollziehen. Der am besten belegte sportliche Rahmen ist der Crosslauf
mit dem vorhandenen C1-Zielrezept und gut sichtbaren Rumpfnummern.
Eine geprüfte Beobachtung kann ein Consumer nutzen; die ungeprüfte Modellregel
sollte keine automatische Identitäts-/Ergebnisentscheidung ersetzen.

### Mit Einschränkungen einsetzbar

Crosslauf-Ziel: statische geeignete Perspektive, sichtbare ausreichend große
Person/BIB, definierte relevante Zone, mehrfaches Lesen, nachvollziehbare
Nummernevidenz und menschliche Kontrolle. Kein numerisches Maximum
simultaner Athleten wird zugesagt. Die getestete 60-Personen-Referenz
enthält ausschließlich 46 eindeutige **dreistellige** Nummern; daraus folgt
keine gleich gute Qualität bei echten ein-/zweistelligen Nummern.

Ski-Leibchen: bestehendes Einzelbild-Review und beobachtender Versuchsbetrieb
sind nützlich. Für eine produktive Einzelstart-Zusage fehlen ein kontinuierlicher
Startablauf und die Zuordnung „richtige Nummer vor diesem Start“.
Das vorhandene sprunghafte Material wird dafür nicht weiter optimiert.

### Noch nicht versprechen

- Vollautomatisch richtige Nummer für jeden sichtbaren Athleten oder eine
  dokumentierte niedrige Fehlalarmrate über eine vollständige Produktion.
- Einzel-/Doppelstarts als bereits zuverlässig validiertes Gesamtprodukt.
- Eine garantierte Kapazität von 4, 8 oder >10 Athleten.
- Zuverlässige Athletenauswahl unter stationären Helfern, dichte
  überlappende Startfelder oder liegende Schützen im heutigen Aufbau.
- Nachgewiesene Überlegenheit klassischer Technik oder stehenden Schießens.
- Kamerübergreifende Identität oder deduplizierten Drei-Kamera-Recall.
- Offizielle Fuß-/Start-/Zielzeitnahme; Boxunterkante ist ein geometrischer
  Ersatz und keine validierte Fußmessung.

### Nice to have / abhängig vom gewählten Produktumfang

**Abgeleitet:** Echte Camera-ReID, dynamische Kameras und eine spezielle
Liegendpersonen-Pipeline müssen einen betreuten Crosslauf-Zielbetrieb nicht
blockieren. Liegendschießen ist für eine vollständige Biathlon-Zusage dagegen
keine seltene Nebensache, sondern eine notwendige eigene Fähigkeit.
Massenstartoptimierung kann nach einem brauchbaren Einzel-/kleinen
Startprodukt folgen. Dauerhaft unsichtbare BIB müssen sauber als Grenze
kommuniziert werden; sie rechtfertigen keine unbegrenzten OCR-Versuche.

## Drei nächste Entwicklungsprioritäten

Noch **nicht implementieren**. Reihenfolge nach Aussicht auf einen praktisch
nutzbaren Einsatzbereich, nicht nach Größe eines technischen Defekts.

### 1. Verlässlichere Vollnummerentscheidung in gut lesbaren Zielbildern

**Ziel:** C1-Crosslauf von YELLOW zu einer belastbareren automatischen
Beobachtung entwickeln. Regionenzuordnung, Teilnummernkonflikte und Werbung
sind hier der entscheidende Qualitätsengpass. Mehrfaches Lesen muss
unabhängige Evidenz zur selben vollständigen BIB liefern; häufige „04“
dürfen eine echte „104“ nicht allein wegen Häufigkeit verdrängen.

Betroffene vorhandene Bereiche: OCR-Regionen, Zuordnung und BIB-Evidenz/
Aggregation. Kein pauschaler Mindestziffernfilter; echte kurze Nummern
bleiben gültig. Den bereits verworfenen Localizer-Vorfilter oder
Fehlversuchs-Cooldown nicht als ungeprüfte Lösung wieder einführen.

Erfolgsnachweis: weniger falsche plausible Personen/Nummern bei mindestens
gehaltener richtiger In-Bild-/+15-s-Abdeckung, getrennt für vollständige,
teilweise und echte kurze BIB. Die vorhandenen 46 C1-Referenzen sind
Entwicklungsbeleg, für eine GREEN-Zusage ist eine unabhängige Bestätigung
nötig. Hohe OCR-Scores allein genügen nicht.

### 2. Die vorhandene Zielzone zuverlässiger mit lesbaren Bildern versorgen

**Ziel:** Im bereits brauchbaren Crosslaufbereich die ausgelassenen
Gelegenheiten nutzen, ohne eine neue allgemeine Trackingarchitektur zu bauen.
C1 hatte trotz lesbarer BIB je Variante 2–4 Personen ohne eigenen Attempt;
weitere hatten nur eine richtige Lesung. Die Auswahl nutzt nicht automatisch
alle nominalen drei Versuche/s.

Betroffene vorhandene Bereiche: CapturePolicy, Linien-/Zonenaktivierung,
Momentwahl und Zulassung. Boxunterkanten, verkürzte Boxen und übersprungene
Querungskorridore sind konkrete Ursachen. Mehr Abfragen müssen Priorität 1
respektieren, weil X2 belegt: Frequenz allein erhöht auch Fehlalarme.

Erfolgsnachweis: weniger lesbare Referenzen ohne Attempt, mehr unabhängige
richtige Lesungen in derselben relevanten Passage; unveränderte oder bessere
Fehlrate, Latenz und Queue-Stabilität auf derselben CPU. Kein blindes
10-Hz-Versprechen aus einer 50-fps-Quelle.

### 3. Einen kontinuierlichen Startbetrieb als eigenes Profil absichern

**Ziel:** Den wirtschaftlich naheliegenden Einzelstart erschließen, bevor
Massenstart oder komplette Drei-Kamera-Identität versprochen werden.
Wartende Athleten benötigen länger verteilte Chancen und reine Identitäten;
stationäre Helfer dürfen den Aufwand nicht dominieren. Das C1-Zielprofil
und die B1-Start-FIFO sind dafür nicht automatisch geeignet.

Betroffene vorhandene Bereiche: kameratypbezogene Relevanz/Capture und
Scheduler-Zulassung sowie Identitätsprüfung der bestehenden Tracks.
Verworfene Jobs dürfen das Versuchskontingent nicht wie ausgeführte
Lesungen verbrauchen. Langsames Stehen oder Rolle `unknown` darf weder
„kein Athlet“ noch „sicher Athlet“ bedeuten.

Erfolgsnachweis: bei einem kontinuierlichen Einzelstart werden richtige BIB
vor dem tatsächlichen Start derselben Person bekannt; faire ausgeführte
Chancen je lesbarem Athleten, dokumentierte Helferlast und keine
Personenwechsel innerhalb der geprüften Identitäten. Kontinuierliches
Material mit menschlichen Personen-/BIB-/Startreferenzen fehlt derzeit;
S1 wird dafür ausdrücklich nicht als Ersatz verwendet. Doppel-/Gruppenstart
bleibt anschließend eine getrennte Erweiterung.

## Noch nicht ausreichend getestete Bereiche

Für spätere belastbare Grenzen fehlen vor allem:

- Unabhängige Einzel-/Doppelstartreferenzen mit tatsächlichen Startzeiten
  und der realen Personenzuordnung, bei kontinuierlicher Quelle.
- Gleichzeitig **relevante Athleten** pro Bild und Qualitätsauswertung nach
  Gruppengröße; technische aktive oder wartende IDs reichen nicht.
- Klassisch/Skating unter vergleichbarer Kamera, BIB, Abstand und Bildqualität.
- Stehend/prone gelabelte Schießstandpersonen einschließlich nicht
  detektierter Athleten, Helferrollen und OCR-Aufwand je Rolle.
- Perspektiv-/Nummernpositionslabels, relative echte BIB-Größen und
  Bewegungs-/Verdeckungsanteile; keine erfundene 90-%-Verdeckung.
- Eine vollständige menschliche Identitäts-/BIB-Referenz über alle drei
  Kameras, wenn kombinierter Recall tatsächlich zum Produktumfang gehört.
- Ein vollständiger falsche-Ausgaben-Nenner einschließlich Nichtathleten
  und Personen ohne sichtbare BIB außerhalb der ausgewählten Reviews.

Die vorhandenen Untersuchungen beantworten bereits: **Die Zielhardware kann
nützliche Live-Erkennung leisten.** Sie beantworten noch nicht eine allgemeine
Produktkapazität oder zuverlässige automatische Identifikation für alle
Sportarten und Kameratypen. Die ausgewiesenen Grenzen sind deshalb Teil
heutiger Einsatzplanung und kein Auftrag zu einer sofortigen Implementierung.
