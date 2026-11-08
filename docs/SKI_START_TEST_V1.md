# Skilanglauf-Starttest v1 – Livebetrieb und große Leibchen

## Vorab festgelegt, 2026-10-06 vor dem ersten Inferenzlauf

Auf Betreiberauftrag: etwa 30 Minuten Kinderskilanglauf, Einzelstarts
ungefähr alle 30 Sekunden, Aufstellung bis 90 Sekunden. Die ursprüngliche
Kameraübertragung enthält Ruckler und mehrere Sekunden lange Standbilder.
Das ist kein kontinuierlicher Bewegungsfilm. Keine erfundenen Nummern und
keine vom Modell vorgeschlagenen Annotationen. Ausgangsstand: `main`
`0e7764c`; eigener lokaler Branch `test/ski-start-v1`. Installierter Dienst
und `/opt/race-vision` bleiben unverändert. Kein automatischer Push/Merge.

Quelle: bereits laufender OBS-Stream am lokalen MediaMTX `finish-live`.
Gesichtet: feste Kameraperspektive, große Leibchen, eingeblendete
Startnummern-/Namenstafel. Gemessen: 1280×720, angekündigte Streamrate 50 fps.
OBS-Datei nicht vorliegend; Loop und exakte Dauer noch nicht bestätigt.
Die Stream-Copy-Aufnahme begann vor der Testvorbereitung, ohne Inferenz.
Lokales Datenbeispiel: `/home/tori/race-vision-ski-start-20261006/`.

### Variante und Reihenfolge

Ein primärer Live-Lauf **S_A1**: RT-DETRv2 R18 bei 640, sechs CPU-Threads,
V7 (`db_mobilenet_v3_large@384 + parseq`, gleicher Rumpfausschnitt wie v2),
Aggregation v3 unverändert. Ein Worker. Startzonen-Auswahl statt der für
Zieleinlauf ungeeigneten Finish-Querungspflicht. Keine Rollenfilterung,
kein Localizer-Vorfilter und keine Pause nach erfolgloser OCR.

Zuerst 70 Minuten Live-Datensammlung ab erster Quelleverbindung, maximal
75 Minuten Wanduhr ab Prozessstart. Das bietet bei einer etwa 30-minütigen
Schleife ausreichend Überdeckung; es behauptet keine verifizierten Zyklen.
Bei einmaliger Wiedergabe nur den tatsächlich gesammelten Abschnitt werten.
Warmlauf 30 s ausschließen, angeschnittene Personen getrennt. Wiederholungen
nur nach Bildabgleich, niemals aus angenommenen 30-s-Startabständen ableiten.
Reconnects/run_id-Wechsel gesondert halten. PTS-Sprünge protokollieren.

Sekundär: **exact2 auf denselben gespeicherten Lesungen** kausal nachrechnen.
Das ist eine Regel-Gegenprobe, kein zweiter unabhängiger Live-/Lastlauf.
Keine adaptive Auswahl nachträglich in S_A1 hineinmischen. Rest des Videos
bleibt für einen späteren vorab geplanten Vergleich reserviert.

### Geometrie und Auswahl

Referenzbild wird vor OCR-Auswertung gespeichert. Start-/Aufstellungszone
für den **Rumpfpunkt** (Boxmitte x, y=45 % der Personenhöhe): normiert
x=0,22–0,57, y=0,20–0,75. Personenhöhe mindestens 20 % des Bildes,
Boxbreite positiv. Keine anatomische Kopf-/Fußsichtbarkeit behaupten.
Alle Personen bleiben beim Tracking und bei der Zuordnung vorhanden.

Virtuelle **Abgangsreferenz**, keine nachgewiesene offizielle Startlinie:
vertikal bei x=0,59 der Bildbreite, y=0,20–0,99. Bestehende Querungslogik
mit Boxunterkante. Eine Querung beweist weder ein Startsignal noch eine
anatomische Fußquerung; der wahre Start benötigt menschliche Referenz.
OCR beginnt ohne Querung bereits in der Aufstellung.

Je Track höchstens 15 ausgewählte und gestartete Aufträge, mindestens
0,5 s Abstand. Erste drei Versuche, sobald ausreichend verschiedene Bilder
verfügbar sind; danach mindestens 7 s Abstand. Das verteilt das Restbudget
über bis zu etwa 90 s. Auswahl hängt nicht vom OCR-Erfolg ab. Kein
Nachfass-/Reservepfad. Bei Track-Bruch neues Budget; dadurch mögliche
Mehrarbeit pro realer Person separat prüfen, nicht als 15-Personenlimit ausgeben.

Einblendungszone normiert x=0,20–0,81, y=0,79–0,94 wird **nur für OCR und
Annotation** neutral maskiert. Personendetektion/Tracking sehen den
unveränderten Stream. Zusätzlich OCR-Regionen mit Überlappung der Zone
abweisen. Maskierte körperliche BIB-Anteile sind verlorene Bildinformation,
kein Beleg für BIB-Abwesenheit. Die eingeblendete Nummer darf weder als
BIB-Evidenz noch als Annotationstranskript verwendet werden.

### Standbilder und Evidenz

Pro Analysebild wird eine 64×36-Grausignatur des Bildes ohne die
Einblendungszone gebildet. Als gleich/nahezu gleich gilt gegenüber dem
letzten inhaltlich unterschiedlichen Bild: mittlere absolute Differenz
≤0,25 Graustufen und maximale Differenz ≤2 Graustufen. Gleiche Bilder
lösen **keinen** neuen OCR-Auftrag aus. Nach mehr als 1,5 s werden solche
Folgen zusätzlich als wiederholte/statische Bildintervalle markiert.
Das erkennt nicht jede Störung und unterscheidet einen natürlichen völlig
ruhigen Moment nicht zuverlässig von einem technischen Freeze.

Zusätzlich pro Track normalisierte Rumpfsignatur 32×48, ausgeblendete
Einblendungs-Pixel neutral. Ein Bild wird für OCR nur verwendet, wenn es
sich von allen bis zu 15 bereits ausgewählten Rumpfbildern um im Mittel
mehr als 1,5 Graustufen unterscheidet. So können identische Ansichten
auch bei bewegtem Hintergrund nicht mehrfach bestätigen. Kleine echte
Änderungen können dadurch verworfen werden: Auswahlfehler separat prüfen.
Kein nachträgliches Entfernen falscher Lesungen aus den Rohdaten.

### Aufzeichnung und Annotation

API im 1-s-Takt: vollständiger Ereigniscursor, Status, Telemetrie, Trackliste,
geänderte Trackdetails, CPU je Prozess und RSS. Zusätzlich originale
Laufdateien, Analysegeometrie, Bildsignaturen, Auswahl-/Freezeprotokoll,
Zeitpunkte und verwendete Bildausschnitte. Kein manuell erzeugtes Ground
Truth aus den Modelllesungen. Monitoring eigener Pfad/API-Port.

Blinder Satz: zunächst bis zu 20 geometrische Abgangs-Trackkandidaten nach
Warmlauf, je Kandidat bis zu drei zeitlich verteilte maskierte Ansichten.
Auswahl nur aus Geometrie/Zeit, niemals OCR oder Rolle. Kandidaten sind
keine garantierten 20 verschiedenen Sportler; Doppeltracks/Offizielle
menschlich beurteilen. Zusätzlich zeitlich frühe/mittlere/späte Ansichten
lokal sichern. Vor Auswertung Betreiberannotation einfrieren. Bei weniger
Kandidaten tatsächlich verfügbare Anzahl melden, keine stillen Ersatzfälle.

### Messgrößen und Entscheidungsregel

Technisch: Analyse-fps, Abstände >1,5 s, CPU/RSS, Queue-Tracks/-Jobs,
ältestes Bild, age_at_start_s, OCR-Zeit, Aufträge je Track, wiederholte
Bildintervalle und verworfene Duplikate. Inhalts-Freeze von fehlenden
Analysebildern trennen; eingefrorene Bildzeit ist keine aktive Bewegung.

Mit eingefrorener GT: richtige/falsche plausible Nummern je geometrisch
zugeordnetem lesbaren Kandidaten; alle zeitweiligen falschen Ausgaben zählen.
Nummer vor geometrischem Abgang und +15/+60 s, erste/letzte richtige Ausgabe,
Verschlechterung eines richtigen Leaders, Track-Brüche und ID-Wechsel.
Ohne manuell annotiertes Startsignal nur Abgangsproxy ausweisen, keine
angebliche Vorstartzeit. Unlesbar/unklar/fehlende sichtbare BIB separat.
Konfidenzwerte sind keine kalibrierte Richtigkeitswahrscheinlichkeit.

Technische Brauchbarkeit: mindestens 2 Hz nach Warmlauf, höchstens 1 %
Abstände >1,5 s, kein wachsender Dauerstau, kein beobachteter Threadausfall.
20 Kandidaten sind eine Entwicklungsprüfung, kein belastbarer globaler
Qualitätsnachweis. Kein Go für automatischen Produktionsbetrieb allein aus
dieser Stichprobe. Verbesserungen erst nach gezieltem Vergleich behaupten.
Hypothese: große Leibchen erleichtern das Lesen; frühe verteilte Versuche
helfen vor dem Start. Weder Hypothese gilt vor der Betreiberannotation
als gemessen. Negative Befunde und Standbildverluste erhalten.

Status und datierte Nachträge werden unten ergänzt; der Vorabplan bleibt erhalten.

## Nachtrag vor Neustart – 2026-10-06 15:39 UTC

S_A1 ist technisch ungültig: Der Testadapter übergab JPEG-Daten positional an `image_ref` statt `pixels`; der Leser erhielt dadurch schwarze Ersatzbilder. Alle bisherigen Leerlesungen sind kein Qualitätsbefund. Korrektur mit explizitem `pixels=`, durch Bildübergabetest abgesichert; 37 Tests bestanden. S_A1_fixed startet mit unveränderten fachlichen Regeln und getrenntem Speicher. Originaldaten bleiben erhalten.

## Einschränkung nach Betreiberbeobachtung – 2026-10-06T15:45:11.331903+00:00

**Gesichtet (Betreiber):** Die Sprünge im Quellvideo verhindern eine saubere Track-Kontinuität und Zuordnung. Die BIB-Erkennung sieht dagegen gut aus. Letzteres ist ein qualitativer Eindruck, keine gemessene Erkennungsrate.

**Abgeleitet:** Dieser Lauf eignet sich nur zur explorativen Beobachtung des Lesers auf großen Skilanglauf-Leibchen. Track-Stabilität, Zuordnung über Sprünge, personenbezogene Gesamtquoten und Crossing-Zeiten sind damit nicht belastbar bewertbar. Der ursprüngliche Vorabplan bleibt nachvollziehbar; seine personenbezogene Qualitätsauswertung wird für dieses Material nicht als gültiger Nachweis verfolgt. Keine umfangreiche Tracking-Annotation und keine großen Engine-Anpassungen daraus ableiten. Für belastbare Folgeversuche zusammenhängendes Material verwenden; OCR-Einzelprüfungen allenfalls in separat identifizierten kontinuierlichen Abschnitten.

**Geprüft:** Die bisherigen neuen Änderungen liegen ausschließlich in lokalen Testskripten und dieser Dokumentation; die Tracking-/OCR-Engine wurde für diesen Versuch nicht geändert. Der korrigierte Testadapter betrifft die Bildübergabe, nicht eine Anpassung an Videosprünge. Die laufende Beobachtung wird durch diese Einschränkung nicht automatisch beendet.

## OCR-Zwischenbericht – 2026-10-06 16:18 UTC

Auf Betreiberauftrag läuft die Sammlung weiter, ausschließlich zur Untersuchung des Lesers auf typischen Skilanglauf-Leibchen. Interessante, nachvollziehbar belegte OCR-Erkenntnisse dürfen übernommen werden; die Engine wird nicht an die Videosprünge angepasst. Personenidentität, Track-Stabilität, BIB-Zuordnung über Sprünge und Crossing werden aus diesem Material nicht bewertet. Dies ersetzt für die weitere Bewertung die personenbezogenen Kriterien des ursprünglichen Vorabplans.

**Gemessen, kumulativ im korrigierten Lauf:** 1.477 OCR-Aufträge; 474 Antworten mit mindestens einer Textregion; 282 Antworten mit mindestens einer reinen Ziffernhypothese (1–5 Stellen). Insgesamt 322 solche Hypothesen. Median Leser-Rechenzeit 0,141 s; zum Messzeitpunkt Analyse 3,6 Bilder/s und keine wartenden Aufträge. Quelle seit rund 38,5 Minuten Medienzeit im korrigierten Lauf. Die ersten 30 s sind in diesen Betriebszählern enthalten; dies ist keine bereinigte Qualitätsauswertung.

**Grenzen:** OCR-Aufträge sind weder unabhängige Sportler noch ausschließlich lesbare BIBs. Textregionen können Schrift auf Kleidung enthalten; reine Ziffernhypothesen sind noch keine richtigen Startnummern. Aus 282/1.477 lässt sich keine Erkennungsrate ableiten. Wiederholungen des Quellvideos und Standbilder können die Zähler beeinflussen; Loop-Grenzen sind weiterhin unbestätigt. Kein Qualitätsnachweis ohne unabhängige menschliche Prüfung der betreffenden Ausschnitte.

**Abgeleitet:** Der Leser verarbeitet nach der Bildübergabekorrektur tatsächlich Text und Ziffern. Zum Messzeitpunkt ist keine Warteschlange die erkennbare Ursache ausbleibender Lesungen. **Hypothese:** Die großen Leibchen sind für diesen Leser brauchbares Material; der positive Betreiberbefund unterstützt eine gezielte spätere OCR-Prüfung, belegt aber noch keine Genauigkeit.

Technische OCR-Schnappschüsse werden lokal alle drei Minuten in `ocr_snapshots.jsonl` geschrieben, separat von unveränderten Rohdaten und Betreiberbeobachtungen. Noch kein Abschlussbericht und noch keine fachliche OCR-Regel aus diesem Lauf in die Engine übernommen.

## OCR-Zwischenbericht – 2026-10-06 18:16 UTC

**Gemessen:** Der korrigierte Lauf verarbeitet rund 157 Minuten Medienzeit; 6.047 OCR-Aufträge, davon 2.101 mit Textregionen und 1.286 mit mindestens einer reinen Ziffernhypothese. Median Leser-Rechenzeit weiterhin 0,142 s. Aktuelle Analyse 3,5–3,6 Bilder/s; bei der Statusabfrage keine wartenden Aufträge, kein Quellen-Reconnect und kein Monitor-Neustart. Diese Werte sind Betriebszähler, keine Genauigkeit oder Anzahl unabhängiger BIBs.

**Betriebsabweichung:** Die ursprünglich vorgesehenen 70 Minuten sind überschritten; auf den Folgeauftrag, den Test weiterlaufen zu lassen, blieb die Verarbeitung aktiv. Der periodische OCR-Berichterstatter beendete sich nach Erreichen seines ursprünglichen Zeitlimits gegen 16:51 UTC. API-/Rohdatenaufzeichnung und Liveverarbeitung liefen weiter. Um 18:16 UTC wurde der Messstand aktualisiert und der periodische Berichterstatter für die restliche Prozesslaufzeit wieder gestartet. Frühere Schnappschüsse bleiben erhalten; ihre Aktualität ist am Zeitstempel zu erkennen.

**Bewertung:** Der Leser liefert auch im längeren Betrieb Ziffernhypothesen bei stabiler medianer Bearbeitungszeit. Eine belastbare OCR-Genauigkeit ist weiter nicht ermittelt; Wiederholungen, Logos und Teillesungen sind ohne unabhängige Ausschnittprüfung nicht unterscheidbar. Keine Track-Bewertung, keine neue fachliche Engine-Regel übernommen. Der Bericht bleibt ein Zwischenbericht; Loop-Grenzen sind unbestätigt.

## Gegenbefund – 2026-10-06 18:19 UTC

**Gesichtet (Betreiber):** Falsche angezeigte BIBs und fehlende Nummern trotz sehr deutlicher Sichtbarkeit. Der frühere positive Gesamteindruck ist damit eingeschränkt; eine gute OCR-Qualität darf nicht behauptet werden.

**Gemessen:** Im zuletzt geprüften Abschnitt von etwa 120 s: 162 OCR-Versuche, davon 60 mit Textregionen. In den letzten 400 Auswahlprotokollen: 3.183 Entscheidungen `outside_or_small`, 120 `track_read_budget`, 791 `cadence`, 487 `duplicate_scene`, 162 `selected`, 1 `duplicate_person_view`. Dies sind Entscheidungen pro Analysebild und Person, keine unabhängigen Personen. Mindestens zwei darin enthaltene Tracks haben 15 ausgewählte Versuche erreicht. Ein gespeichertes `bib_plausible`-Ereignis basiert auf einem Evidenzzeitraum von 9564,772 bis 9565,432 s, also nur 0,660 s. Dieses Ereignis ist damit nicht als falsch nachgewiesen, zeigt aber die mögliche kurze Stützdauer.

**Geprüft am Code:** Der Testadapter lässt nach 15 ausgewählten Versuchen keine weiteren zu; die ersten drei können ab 0,5 s Abstand erfolgen, spätere ab 7 s. Auswahl hängt von einer statischen Rumpfzone und Mindest-Personenhöhe ab. Regel v3 zählt standardmäßig unterschiedliche Medienzeitpunkte ohne zusätzliche Mindestseparation. `plausible` und ein hoher OCR-Score sind keine Garantie einer richtigen BIB. Der Bildübergabefehler des ersten Laufs ist korrigiert; im aktuellen Lauf kommen echte Text- und Ziffernhypothesen an.

**Abgeleitet:** Fehlende Anzeigen können auch durch die Testauswahl und ein bereits erschöpftes Budget entstehen. Falsche Anzeigen dürfen nicht pauschal den Videosprüngen zugeschrieben werden. Für konkrete Fälle müssen Bild, rohe OCR-Hypothese, Zuordnung und Aggregation getrennt geprüft werden. Die Zuordnungs-/Trackingqualität wird weiterhin nicht anhand dieses Materials bewertet. Noch keine automatische Verschärfung oder neue Engine-Regel ohne Fallnachweis und Vergleich; hohe OCR-Scores allein sind keine ausreichende Schutzregel.

## Rohlesungs-Review bereit – 2026-10-06

Implementiert als zusätzliche statische Seite im bestehenden Review-Server (Ansicht mit [#86](https://github.com/richtertoralf/race-vision/issues/86) entfernt, zuletzt in `6d12ef9`): `review/static/ski_ocr.html?set=ski_raw_20261006_01` (URL unter `/static/`). Lokales Beispiel: `http://192.168.95.145:8772/static/ski_ocr.html?set=ski_raw_20261006_01`.

60 gezielt ausgewählte Einzelbilder: 24 Versuche mit Ziffernhypothese, 12 mit sonstigem Text und 24 ohne Textregion. Auswahl reproduzierbar mit Seed 20261006, Personenhöhe mindestens 200 Pixel, Medienzeit nach 30 s Warmlauf; keine vom Agenten erzeugte Ground Truth. Nicht repräsentativ und kein Nenner für eine globale Erkennungsrate. Track-ID dient nur als Provenienz, nicht als Personenidentität.

Zu jedem Versuch existiert ein separat gespeichertes Referenz-JPEG exakt desselben Frames. Daraus wird der tatsächliche, im OCR-Ergebnis dokumentierte Rumpfausschnitt geometrisch rekonstruiert. Diese JPEG-Pixel sind nicht byteidentisch mit der damaligen OCR-Eingabe; die historische Rohlesung wird unverändert angezeigt, nicht neu berechnet. Broadcast-Einblendungen bleiben ausgeblendet. Prüfung aller 60 Zeit-/Track-Verknüpfungen, Rohtexte und Crop-Grenzen bestanden; HTML, Daten und Bild über HTTP mit Status 200 geprüft. Kein interaktiver Browser-Test verfügbar.

Ablauf: sichtbare BIB und Lesbarkeit eingeben, dann Rohlesung aufdecken und als korrekt/falsch/übersehen/nicht beurteilbar markieren. Teilnummern mit `?` möglich. Urteile liegen ausschließlich im lokalen Browserspeicher und können als JSON heruntergeladen werden; keine automatische Serverablage. Sichtbare Modelltexte machen diese Nachprüfung nach dem Aufdecken zu keiner vollständig blinden Ground-Truth-Erhebung. Originaldaten und Manifest liegen zusätzlich lokal außerhalb des Repositorys unter `raw_ocr_review/ski_raw_20261006_01`. Generierte Bilder/Daten werden nicht mit dem Code eingecheckt. Tracking und OCR-Verarbeitung wurden durch dieses Tool nicht geändert.

## Menschlich geprüfte OCR-Einzelbilder – Export 2026-10-06 18:38 UTC

**Gemessen gegen Betreiberurteile:** Alle 60 Bilder wurden beurteilt. 26 sind laut Notiz „kein Sportler“, 30 enthalten eine vollständig lesbare BIB, vier sind als teilweise lesbar markiert. Leere Sichtbarkeitsfelder in vier Nicht-Sportler-Fällen werden nicht nachträglich als „keine BIB“ ergänzt. Die Notiz „kein Sportler“ ist eine Rollenbeurteilung, kein Agentenurteil über BIB-Abwesenheit. Die drei wiederkehrenden Kampfrichter stammen aus der zusätzlichen Betreiberbeobachtung; ihre Identitäten wurden nicht automatisch zusammengeführt.

| Einzelbildbefund bei 30 vollständig lesbaren BIBs | Anzahl |
|---|---:|
| Richtige Nummer in mindestens einer Rohhypothese mit Score ≥0,5 | 18 |
| Ziffernhypothesen vorhanden, aber keine exakt richtige Nummer | 4 |
| Keine Ziffernhypothese mit Score ≥0,5 | 8 |

In drei der 18 Fälle mit richtiger Nummer gibt es zusätzlich andere Ziffernhypothesen (case_018, case_035, case_049). „Richtige Nummer vorhanden“ bedeutet daher nicht „ausschließlich korrekt gelesen“, keine bestätigte Ausgabe und keine korrekte Track-Zuordnung. Bei den 26 als Nicht-Sportler markierten Bildern gibt es keine reine Ziffernhypothese mit Score ≥0,5. Dies beweist keine allgemeine Freiheit von Fehlalarmen.

Konkrete Rohabweichungen gegenüber den Betreiberangaben: case_003 `104 → 04` (Score 0,9996), case_014 `334 → 1334` (0,9062), case_023 `112 → 1127` (0,8362), case_041 `241 → 41` (0,9996). Keine verwertbaren Ziffern bei case_002, case_009, case_031, case_045, case_047, case_048, case_056 und case_057. Teilfälle case_037, case_053, case_055 und case_059 gehen nicht in den exakten Vergleich ein; insbesondere bleibt „246 oder 240“ unsicher, obwohl im Nummernfeld `246` steht.

**Gesichtet:** Im rekonstruierten Rumpfausschnitt von case_002 ist die vom Betreiber markierte Nummer im Ausschnitt enthalten. Damit ist hier das vollständige Wegschneiden der BIB keine Erklärung der leeren Ziffernlesung. Dies ist kein bytegenauer Replay-Nachweis der historischen Eingabe.

**Abgeleitet:** Es gibt echte Schwächen bereits bei den OCR-Rohhypothesen einzelner Bilder. Die Annahme, alle falschen oder fehlenden Anzeigen seien ausschließlich durch Track-Wechsel verursacht, ist damit widerlegt. Videosprünge können die spätere Aggregation zusätzlich verfälschen; diese wird hier nicht bewertet. Ein hoher OCR-Score schützt nicht vor Ziffernverlust oder zusätzlichen Ziffern. 18/30 = 60 % beschreibt nur diese bewusst nach OCR-Ergebnis geschichtete Stichprobe, keine repräsentative OCR-Genauigkeit. Wiederkehrende Kampfrichter und mehrfach vorkommende BIBs machen die Bilder außerdem nicht zu unabhängigen Personen.

**Folgearbeit:** Auf diesem eingefrorenen Bildsatz Reader-Auflösung und Textdetektions-/Erkennungsschritt gezielt offline vergleichen; keine Tracking-Regel ändern. Für bytegenaue zukünftige Untersuchungen die tatsächlich an den Leser übergebenen Ausschnitte separat sichern. Kampfrichter-Auswahl nur anhand einer nachvollziehbaren kamerabezogenen Lesezone prüfen; lange Standzeit allein darf beim Einzelstart bis 90 s wartende Sportler nicht ausschließen. Kein Localizer-Vorfilter, keine pauschale Mindestziffernzahl und keine reine Score-Verschärfung ohne Vergleich. Bisher kein neuer fachlicher Fix übernommen.

Betreiberexport aus der Nachricht mit allen 60 Urteilen, Zeitstempeln, Leerfeldern und Aufdeckungszuständen transkribiert in `operator_reviews.json`, Prüfsumme separat gespeichert. Nur case_001 war laut Export aufgedeckt; die übrigen sichtbaren Nummern wurden laut Toolzustand vor Aufdeckung beurteilt. Leere `verdict`-Felder bleiben unverändert; automatische Einzelbildvergleichskategorien liegen ausschließlich in `evaluation.json`. Bewertung ist weder Track-Ground-Truth noch eine neue vom Agenten erzeugte Ground Truth.

## Klarstellung zur BIB 104 – Betreiber-Rückmeldung

Die vom Betreiber zitierte Rohlesung (`>`, `4intia`, `104` mit Score 0,9999, `4`, `Laffer,`) gehört zu **case_035** und ist bereits als „richtige Nummer enthalten, zusätzlich andere Ziffernhypothese“ ausgewertet. Sie ist kein Beispiel einer ausgelassenen führenden Ziffer. **case_003** ist ein anderes Einzelbild (Medienzeit 2484,852 s statt 6034,912 s) mit Betreiberannotation `104` und historischer Rohlesung `04`. Beide Fälle dürfen weder verwechselt noch über dieselbe sichtbare Nummer zu einer Person oder Track-Sequenz zusammengeführt werden. Die gezielte Stichprobenzählung bleibt unverändert; die frühere verkürzte Kommunikation „104 → 04“ ohne Fallnummer war missverständlich. Aus der korrekten Lesung in case_035 folgt keine bestätigte spätere Ausgabe oder zeitliche Beziehung zu case_003.

## Vorab festgelegt: Offlinevergleich nach Einzelbildprüfung

Vergleich der eingefrorenen 60 rekonstruierten Rumpfausschnitte mit unverändertem DB-MobileNet/parseq bei Textdetektoreingang 384 und 640. Keine neue Annotation, keine Track-Aggregation. Primär: exakt richtige Nummer vorhanden, falsche zusätzliche Ziffern, fehlende Ziffern bei den 30 vollständig lesbaren Fällen; Nicht-Sportler-Ziffern separat, vier Teilfälle ausgeschlossen. Dieselbe Overlay-Ausschlussregel; zwei CPU-Threads, weil der Liveversuch weiterläuft. Offlinezeiten unter gleichzeitiger Livebelastung sind kein Live-Kapazitätsnachweis. Höhere Auflösung nur als Kandidat weiterverfolgen, wenn korrekte Lesungen zunehmen, ohne bisher korrekte Bilder oder Nicht-Sportler-Ausgaben zu verschlechtern. Keine unmittelbare Engine-Übernahme allein aufgrund dieser nach OCR-Ausgang geschichteten Entwicklungsstichprobe. Historische Rohlesungen und neues Replay getrennt halten; zunächst Reproduzierbarkeit bei 384 prüfen.

## Ergebnis Offlinevergleich 384 / 640 – 2026-10-06

**Gemessen auf denselben rekonstruierten Bildern, je zwei CPU-Threads bei parallel laufendem Livetest:**

| Messgröße | 384 | 640 |
|---|---:|---:|
| Vollständig lesbare, menschlich markierte Einzelbilder | 30 | 30 |
| Richtige Nummer in Rohhypothesen enthalten | 17 | 19 |
| Ziffern vorhanden, keine exakt richtige Nummer | 6 | 3 |
| Keine verwertbaren Ziffern | 7 | 8 |
| Richtige Nummer plus weitere Ziffern | 2 | 2 |
| Nicht-Sportler-Bilder mit Ziffernhypothesen | 1 | 2 |
| Median OCR-Laufzeit pro Bild | 0,166 s | 0,468 s |

Vier Verbesserungen: case_003 `04 → 104`, case_014 `1334 → 334`, case_023 `1127 → 112`, case_056 keine Ziffern → `158`. Zwei Verschlechterungen: case_029 `331 → 31`, case_034 `426` → keine Ziffern. Damit erfüllt 640 die vorab festgelegte Bedingung ohne Verschlechterungen nicht; keine automatische Übernahme. Medianzeit etwa 2,8-fach, keine Aussage über alleinige Sechs-Thread-Livekapazität.

**Reproduzierbarkeitsgrenze:** Historischer Lauf hatte 18 richtige Nummern, Replay bei 384 nur 17. Bei vier Bildern unterscheiden sich die Ziffernhypothesen: case_007 historisch `157`, Replay `151`; case_035 zusätzliche `4` nur historisch; case_042 historisch keine Ziffern, Replay `11`; case_045 historisch keine verwertbaren Ziffern, Replay `77`. Rekonstruierte Referenz-JPEGs sind nicht exakt die historischen Eingabepixel; dies ist keine nachgewiesene zufällige Modellinstabilität. Varianten sind untereinander auf identischen rekonstruierten Bildern verglichen, dürfen aber nicht mit dem historischen Lauf zu einer einzigen Messung vermischt werden.

**Abgeleitet:** Textdetektor-Auflösung beeinflusst die Rohlesung erheblich. Bei case_003 erweitert sich die gefundene Ziffernregion von normalisiert x=0,333–0,565 auf x=0,276–0,578; die höhere Auflösung liefert `104`. Das ist ein Hinweis auf unvollständige Textlokalisierung bei 384, noch kein isolierter Beweis, welcher Anteil allein Lokalisierung oder Erkennung ist. Höhere Auflösung korrigiert konkrete Fälle, ist insgesamt aber kein hinreichender Fix: mehr Nicht-Sportler-Ziffern, neue Verluste und höhere Rechenkosten.

**Nächster gezielter Schritt:** Tatsächliche OCR-Eingabepixel bei neuen Versuchen bytegenau sichern. Danach Textlokalisierung und Erkennung an den dokumentierten Fehlerfällen getrennt vergleichen, etwa identische erkannte Textregionen mit dokumentiertem Rand, ohne Modellvorhersagen zur Ground Truth zu machen. Keine Änderung des Trackers, keine globalen Score- oder Mindestziffernregeln aus diesem Versuch. Ergebnisse, Geometrien, Bild-/Code-Prüfsummen und gepaarte Gewinne/Verluste liegen getrennt in `offline_ocr_384_640_01/`. Keine neue Annotation nötig für den ausgeführten Vergleich. Livekonfiguration unverändert.

## Vorab festgelegt: Auswahl vorhandener Textregionen

Zunächst ohne neue Inferenz prüfen, ob die bereits gespeicherten OCR-Regionen Werbung und kleine Zahlen ausschließen können. Für beide Offlineauflösungen: reine Ziffern mit Score ≥0,5; Regionsbreite 20–95 % der Personenbreite, Höhe 2,5–25 % der Personenhöhe; Regionszentrum im Körper zwischen 15 und 65 % Höhe sowie 5 und 95 % Breite. Pro Bild höchstens die Region mit größter relativer Höhe behalten, bei Gleichstand größerer Score. Alle Maße relativ zur ursprünglichen Personenbox. Diese Entwicklungsheuristik ist keine BIB-Flächenlokalisierung und wird nicht live übernommen. Prüfen: erhaltene richtige Nummern, verworfene richtige Nummern, Nicht-Sportler-Ziffern und zusätzliche Zahlen. Gleiche 60 eingefrorene Einzelbilder, keine Rollenfilterung anhand menschlicher Urteile. Keine neue Ground Truth. Keine wiederholte Anpassung von Schwellen nach Ergebnis.

## Ergebnis: Geometrische Auswahl von Ziffernregionen

**Gemessen, vorab festgelegte Schwellen unverändert:** Die Auswahl auf vorhandenen OCR-Textregionen behält beim 384-Replay alle 17 vorher enthaltenen richtigen Nummern und beim 640-Replay alle 19. Es bleiben jeweils 3 bzw. 2 vollständig lesbare Bilder mit einer gewählten falschen Ziffernfolge. Bei den menschlich als Nicht-Sportler markierten Bildern sinken Ausgaben von 1 auf 0 bzw. von 2 auf 0. Pro Bild höchstens eine ausgewählte Ziffernregion; zusätzliche Zahlen werden dadurch nicht parallel ausgegeben. Diese 60 Bilder sind gezielt ausgewähltes Entwicklungsmaterial, keine unabhängige Validierung oder allgemeine Fehlalarmquote.

**Abgeleitet:** Regionsgröße und -position relativ zur Person sind ein günstiger Kandidat zur Auswahl unter bereits detektierten Textregionen. Sponsorwörter werden als nichtnumerischer Text verworfen; Textgeometrie kann kleine Vereinszahlen ausschließen. Das Verfahren findet selbst weder Leibchenfläche noch Nummernfeld, kann große Werbezahlen nicht zuverlässig unterscheiden und kann verlorene Ziffern nicht zurückholen. Ein Rekonstruktionsbild mit Nicht-Sportler-Ziffern ist kein Beleg für falsche grüne Liveausgabe. Kein Localizer-Vorfilter, keine OCR-Pause und kein Rollenfilter implementiert.

Der frühere `feasibility_v1`-Localizer bleibt als Live-Vorfilter verworfen: historische Kosten rund 0,210 s bei 67 % Recall gegenüber V7 0,042 s im damaligen Vergleich (RELEVANCE_V1.md). Diese frühere Kapazitätsmessung ist nicht mit den neuen Offlinezeiten unter Parallelbelastung gleichzusetzen. Ein neuer BIB-Flächendetektor braucht gesonderten Nachweis, insbesondere gegen Werbezahlen.

120 gespeicherte Variantenergebnisse auf Verknüpfung und Erhaltung ausschließlich vorhandener Hypothesen geprüft; `git diff --check` bestanden. Keine neue Inferenz für die Regionsauswahl, keine Änderung der Livekonfiguration. Die nächste Validierung muss die markierten BIB-/Nummernregionen mit der Auswahl überlagern und die Regel auf zusätzlichen bereits beurteilten bzw. gezielt gegengeprüften Bildern testen. Ein einzelner Entwicklungssatz rechtfertigt noch keine Engine-Übernahme. Ergebnis und Manifest lokal in `offline_ocr_region_selection_01/`.

## Abschluss der ersten OCR-Einzelbild-Untersuchung

Die erste Untersuchung samt 60 Betreiberurteilen, historischem Rohlesungsvergleich, Offlineauflösungsvergleich und geometrischer Auswahl ist abgeschlossen. Der Live-Dauerlauf selbst läuft weiter. Keine Bewertung von Track-Stabilität, Zuordnung über Videosprünge, Crossing oder repräsentativer Erkennungsrate. Die geometrische Auswahl ist ein Entwicklungsbefund; unabhängige Validierung auf zusätzlichen Bildern wurde noch nicht ausgeführt und wird nicht als erledigt dargestellt.

**Implementiert:** `/static/ski_ocr_regions.html?set=ski_raw_20261006_01` im bestehenden Review-Server (Ansicht mit [#86](https://github.com/richtertoralf/race-vision/issues/86) entfernt, zuletzt in `6d12ef9`) zeigt alle 60 Bilder mit den gespeicherten Offline-Textregionen für 384 und 640. Fallnummer direkt wählbar, etwa `&case=case_003`. Orange bedeutet ausgewählte Ziffernregion, Blau andere Ziffernregion, Grau anderer Text; keine Farbe bedeutet bestätigte Richtigkeit. Keine Track-Aggregation, keine neue Inferenz für die Darstellung und keine Änderung bestehender menschlicher Urteile. Link im ursprünglichen OCR-Prüftool ergänzt; der Vergleich zeigt Modellvorhersagen und ist deshalb keine blinde Annotation.

**Gesichtet, case_003:** Bei 384 beginnt die gewählte Ziffernregion innerhalb der sichtbaren `1` und umfasst `04`; bei 640 umfasst die Region `104`. Zusammen mit den dokumentierten Rohlesungen ist unvollständige Textlokalisierung in diesem rekonstruierten Bild konkret sichtbar. Sponsor- und Hosentext werden separat lokalisiert. Dies ist keine Ground Truth für alle BIB-Flächen und kein bytegenauer Nachweis der historischen Eingabe, deren Rohlesung ebenfalls `04` war.

**Verifiziert:** 120 Overlays aus gespeicherten Regionskoordinaten erstellt; Vergleichsdaten enthalten 60 Fälle. HTML, JSON und alle 120 PNG-Dateien über den vorhandenen HTTP-Server erfolgreich abgerufen. Beide Overlays von case_003 visuell geprüft. Kein automatisierter interaktiver Browser-Test verfügbar. `git diff --check` bestanden. Zusätzliche Prüfbilder nicht menschlich annotiert, kein Trainingslauf, keine Engine-Übernahme, kein Push/Merge.

**Empfehlung:** Nicht pauschal auf 640 umstellen, nicht den verworfenen Localizer als Live-Vorfilter zurückbringen. Relative Regionsgeometrie als günstigen Kandidaten beibehalten, aber getrennt auf weiterem Material mit Werbezahlen validieren. Für gezielte Verbesserung zunächst tatsächliche OCR-Eingabepixel und Textboxen sichern; anschließend Lokalisierung und Erkennung getrennt prüfen. Fehlende oder unlesbare BIBs bleiben keine Fehler, solange das Bild keine lesbare Nummer bietet. Große Sponsor-/Vereinszahlen können durch eine reine Geometrieregel weiterhin falsch als BIB ausgewählt werden.

Prüfarchiv der abgeschlossenen OCR-Einzelbild-Untersuchung: `artifacts/ski-ocr-review-20261006-01.tar.gz` mit Manifest und Prüfsummendatei. Enthält Betreiberurteile, Bildsatz, beide Offlineauswertungen, Overlays, verwendete Skripte und Bericht. Es ist ausdrücklich kein Archiv des weiterlaufenden vollständigen Streamtests; dessen Rohdaten bleiben außerhalb des Repositorys erhalten.

## Abschluss des gesamten Versuchs – 2026-10-06 20:00 UTC

**Betreiberentscheidung:** Skilanglaufversuch beenden, alle Ergebnisse sichern und auf GitHub übernehmen. Race Vision wird auf Basis dieses Materials nicht weiter verbessert; weitere Entwicklung wartet auf neues, besseres Videomaterial. Frühere Pläne und datierte Zwischenstände bleiben unverändert nachvollziehbar, sind aber kein aktiver Weiterentwicklungsauftrag mehr.

**Tatsächlich beendet:** Eigener Checkout-Inferenzprozess, zugehöriger API-/Ressourcenrecorder, periodischer OCR-Berichterstatter und eigene FFmpeg-Quellaufzeichnung. SIGTERM/SIGINT kontrolliert, kein hartes Kill. MediaMTX, OBS und bestehende Review-Server bleiben verfügbar. Installierter Dienst und `/opt/race-vision` wurden nicht verändert oder gestartet. Der veröffentlichte Skilanglauf-Monitor und API-Port 8784 liefern nach Ende des Testprozesses kein Livebild mehr; gespeicherte Review-Bilder bleiben erreichbar.

### Abschließende technische Messung

Korrigierter Lauf `20261006T153950-73cfe1` von 15:39:50 bis 20:00:00 UTC, etwa 4 h 20 min Medienzeit. Nach 30 s Warmlauf 56.918 Analysebilder, im Zeitmittel 3,653 Bilder/s. Keine Analysebildlücke >1,5 s, größte Lücke 1,12 s. Solche Lücken sind Abstände analysierter Frames, kein Nachweis einer ununterbrochenen Quellbewegung.

10.061 OCR-Versuche insgesamt, 3.549 mit Textregionen, 2.180 mit mindestens einer reinen Ziffernhypothese, 2.435 Ziffernhypothesen insgesamt. Betriebszähler enthalten Warmlauf und Wiederholungen; keine Erkennungsrate. Median Leserzeit 0,141 s. Nach Warmlauf maximal fünf wartende Aufträge bzw. fünf wartende Tracks; am Ende kein Rückstau. Median CPU des Inferenz-Hauptprozesses 589 % (etwa 5,9 logische CPU-Kerne); RSS nach Warmlauf zunächst 1.016.524.800 Bytes, zuletzt 1.077.280.768 Bytes, Maximum 1.242.509.312 Bytes. Rohmessung pro Prozess bleibt erhalten. Offlineproben liefen zeitweise parallel als eigene Prozesse; ihre Rechenlast ist kein unabhängiger Standalone-Livevergleich.

**Datenintegrität gemessen:** 21.071 Storage-Ereignisse und exakt 21.071 eindeutige API-Ereignisse einschließlich `run_ended`, keine fehlenden Ereignisse, keine Cursor-Gaps/Resets. Die letzten Ereignisse wurden aus `api_shutdown.jsonl` mit erfasst. Der Cursorrecorder speicherte 13 API-Fehler insgesamt, ausschließlich im Start-/Abschlussbereich; keine im stabilen Lauf nach Warmlauf und vor Abschluss. Sein letzter Status meldet „Connection refused“, weil der API-Prozess bereits beendet war; dies wird nicht gelöscht oder als Messverlust verschwiegen. Rohstatus und finale Integritätsprüfung sind getrennt archiviert.

### Fachliches Ergebnis und Grenzen

Die erste Einzelbilduntersuchung ist im vorigen Abschnitt abgeschlossen. Die Rohlesung kann trotz deutlich sichtbarer BIB Ziffern verlieren oder hinzufügen; Werbung wird als Text mitgelesen. Konkreter Textlokalisierungsbefund bei case_003 ist sichtbar überlagert. Häufige Teilablesungen und Track-Wechsel können spätere Ausgaben zusätzlich verfälschen, werden mit diesem sprunghaften Material aber nicht bewertet. Bewegungs-/Kleider-Reidentifikation, allgemeine Track-Qualität, Crossing-Genauigkeit und kalibrierte Wahrscheinlichkeiten sind nicht nachgewiesen.

Kein allgemeines „Race Vision funktioniert / funktioniert nicht“ aus diesem Video. Auf der vorhandenen CPU funktioniert die Verarbeitung technisch ohne Dauerstau; zuverlässige automatische BIB-Ausgabe ist weiterhin nicht nachgewiesen. Die günstige Regionsauswahl ist nur ein Entwicklungsbefund, kein Ersatz für eine zuverlässig erkannte Startnummernfläche. Keine Übernahme der 640-Variante oder Geometrieregel, keine neue Localizer-/Tracking-/OCR-Engine-Änderung, kein Training. Verbesserungen wurden lokal geprüft und dokumentiert, nicht in den installierten Dienst eingebaut.

Nicht ausgeführt: unabhängige Validierung der Regionsauswahl auf neuem Material, bytegenaue Wiederholung der historischen OCR-Eingaben, Track-Ground-Truth, belastbare offizielle Startzeitprüfung, Exact2-Neuauswertung und nachträglicher Vollbildvideo-Render des Skilanglaufversuchs. Die ursprüngliche 70-Minuten-Grenze wurde auf Folgeauftrag überschritten; die Dokumentation der Berichterstatter-Unterbrechung bleibt erhalten. Loop-Grenzen und exakte Loop-Länge wurden nicht nachgewiesen. Der fehlerhafte erste Lauf S_A1 bleibt ausdrücklich ungültig.

### Sicherung und Wiederherstellung

`artifacts/ski-start-20261006.tar.zst` sichert vollständige API-/Storage-Daten beider Läufe einschließlich des ungültigen Vorlaufs, Konfigurationen, Auswahl-/Bildsignaturen, Review-Bilder, Betreiberurteile und Provenienz, Offlinevergleiche, Overlays, Betriebsstatus und Code-/Dokumentationssnapshot. Einzeldateiprüfsummen, Umfang und Archivhash stehen in `artifacts/ski-start-20261006.manifest.json`. Wiederherstellung: `zstd -dc artifacts/ski-start-20261006.tar.zst | tar -x`. Keine Rohdaten nachträglich bereinigt.

Zusätzlich bleibt das unveränderte frühere `artifacts/ski-ocr-review-20261006-01.tar.gz` mit damaligem Untersuchungsstand erhalten. Native MKV-Aufzeichnungen liegen außerhalb des Repositorys; `artifacts/ski-start-20261006-sources.json` listet alle 139 abgeschlossenen Segmente mit Größe und SHA-256. Diese Quellvideobytes werden nicht auf GitHub mitgesichert und müssen für eine externe Wiederherstellung separat kopiert werden. Damit bleiben sowohl Ergebnisse als auch die zugehörige Quellenidentität gesichert, ohne lokalen und entfernten Sicherungsumfang zu verwechseln.

**Abschlussprüfungen:** 80 Tests bestanden (`test_ski_start`, `test_live`, `test_monitor`, `test_live_v2_finalize`, `test_bib_track`, `test_server`). Bestehende Server-Tests melden `ResourceWarning` beim Aufräumen erwarteter HTTP-Fehlerantworten; kein Testfehler. Interaktive Browserautomatisierung wurde nicht ausgeführt. Archivprüfung liest alle Mitglieder erneut und vergleicht Größe und SHA-256 mit dem Manifest.

**Archiv abschließend geprüft:** 7304 Dateien, 250872630 komprimierte Bytes. Archiv-SHA-256: `4a013ac27cfb659ef5f081ca820d272bb7d22563b4d517e82db6b527aff6b923`. Alle Mitglieder erneut aus dem Archiv gelesen und gegen ihre Dateiprüfsummen geprüft; keine Abweichung. Der Code-/Doku-Snapshot entspricht dem Stand bei Archivierung; diese spätere Prüfbestätigung und die abschließende GitHub-Übernahme werden außerhalb des unveränderten Archivs dokumentiert.
