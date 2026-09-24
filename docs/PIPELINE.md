# Pipeline-Verträge

Dieses Dokument trennt den implementierten Offline-Pfad M1–M3 vom geplanten
Beobachtungsvertrag. Die begrenzte Architekturprüfung weiter unten betrifft nur
diesen Vertrag, keine allgemeine Architekturbewertung. Algorithmische Basis:
`7963fef`; Quell- und Ergebnis-Metadaten wurden am 2026-09-21 für das
eingegrenzte Issue #2 ergänzt.

**Stand:** implementiert sind Personendetektion, Tracking, Lifecycle,
Rolleneinschätzung und M3-Kandidatenauswahl mit Original-Crop-Export. Ein
erster BIB-Localizer existiert als Offline-Werkzeug außerhalb der Pipeline
([BIB_LOCALIZATION.md](BIB_LOCALIZATION.md)). Die Bausteine der
BIB-Verarbeitung sind als Komponenten implementiert und werden **offline**
genutzt: Ergebnistypen und Adapter der Extraktion, Zuordnung, Track-Evidenz
mit Wissensstand und Time-Machine-Abfrage, Szenenereignisse, gesicherte
Momente und Scheduler ([BIB_EVIDENCE.md](BIB_EVIDENCE.md); Einsatz über eine
ganze Aufnahme: [E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md)). Seit Live
Pipeline v1 ruft der Livedienst (`racevision/live.py`) `TrackingPipeline`
und diese Bausteine für eine RTSP-Quelle dauerhaft auf und gibt Ereignisse
und Zustand über eine REST-API aus ([LIVE.md](LIVE.md), [API.md](API.md)).
`TrackingPipeline` selbst bleibt ohne BIB-Bezug; die BIB-Kette hängt der
Aufrufer an.

## Verantwortung der Ausgabe

Race Vision beschreibt Bildbeobachtungen mit Medienzeit, Position und
numerischen Werten. Consumer entscheiden, ob ein Ergebnis für ihren Zweck
ausreicht – einschließlich Startlistenabgleich, Deutung von Zieleinlauf oder
Platzierung, Grafik, Anzeigedauer und Produktionstiming. In den geplanten
BIB-Stufen darf Race Vision Erkennungsevidenz aggregieren und Kandidaten
ordnen; es erklärt eine BIB aber nicht für bestätigt, zuverlässig, stark/schwach
oder für einen bestimmten Consumer verwendbar.

Der bestehende Lifecycle `provisional` / `confirmed` beschreibt technische
Tracking-Evidenz. Er bleibt gültig, ebenso interne Rollen- und
Kandidatenfilter, die Rechenaufwand verteilen. Keiner davon ist eine
BIB-Bestätigung oder eine verbindliche externe Annahmeregel. Der geplante
öffentliche Vertrag wählt consumer-relevante Beobachtungen aus; er ist kein
Export aller internen Debugzustände. Review-Artefakte und Telemetrie bleiben
getrennt.

## Datenfluss

`racevision` liest Videobilder mit ihren Quellzeitstempeln. Die Detektion
erzeugt Personenboxen, das Tracking ordnet Detektionen einem Track zu, und der
Lifecycle führt den Zustand `provisional` oder `confirmed`. Die Pipeline
erzeugt native `Observation`-Werte mit Track-ID, Medienzeit in Sekunden,
Bounding Box, Personen-Detektionsscore und einem gemeinsamen `FrameContext`.
Die Rolleneinschätzung nutzt Track-Evidenz und kann `athlete`, `spectator`,
`official` oder `unknown` liefern.

`TrackingPipeline.run()` liefert während der Verarbeitung
`(Frame, list[Observation])`, auch für Beobachtungen im Zustand `provisional`.
Eine `TrackSummary` entsteht, wenn ein aufgezeichneter Track endet oder die
Eingabe zu Ende ist. Die CLI schreibt Beobachtungen während des Laufs, aber
`ObservationWriter` leert den Puffer nicht nach jedem Datensatz; alle
Zusammenfassungen schreibt die CLI erst nach dem Lauf. Keiner dieser Wege ist
ein Live-Publisher für BIBs; das ist der Livedienst ([LIVE.md](LIVE.md)), der
dieselbe Pipeline mit `retain_history=False` nutzt (keine wachsende
Zeitleiste im Dauerbetrieb).

Das M3-Kommando liest diese Beobachtungs- und Zusammenfassungsdateien. Seine
wiederverwendbaren Funktionen brauchen weder eine Zusammenfassung noch einen
`finalize()`-Aufruf:

```text
Beobachtungsfolge + expliziter Zustand/Rolle
    → profile_observations()
    → Kandidaten-Vorauswahl und Scores
    → collect_candidate_crops()
    → reduce_available_candidates()
    → künftige Localization / Recognition
```

`profile_observations()` ist eine Berechnung über einen chronologischen
Track-Verlauf. Sie schließt keinen Track, verändert die Eingabebeobachtungen
nicht, liest kein Video und schreibt keine Datei. Ihre Standardauswahl ist die
Produktions-Policy in `BibConfig`. Evaluationscode kann eine eigene
Auswahlentscheidung übergeben, ohne Labels in die Produktions-Policy zu
bringen.

`assess_record()` bewertet die aktuell in einem Pipeline-Record vorhandene
Evidenz und gibt die Einschätzung zurück. Es entfernt den Record nicht, leert
keine Crops und behauptet nicht, der Track sei abgeschlossen.
`TrackingPipeline.finalize()` behält das bisherige Freigabe- und
Aufräumverhalten und ruft diese Berechnung beim Aufbau derselben
Zusammenfassung auf.

## Kandidatenstufen und Zuständigkeiten

Die Kandidatenauswahl hat bewusst getrennte Zuständigkeiten:

1. Die Track-Auswahl wendet Lifecycle- und Rollen-Policy an; das Ergebnis steht
   in `TrackProfile.track_selected`.
2. Die Bildvorauswahl bewertet Geometrie, Größe, Detektions-Konfidenz und
   Bildrand; die Pixelverarbeitung ergänzt später die Schärfe. Die
   Rolleneinschätzung nutzt Bewegungsevidenz getrennt davon.
3. Der Pixelzugriff ordnet angefragte Quell-PTS den Originalbildern zu und
   behält den Crop-Ursprung als `FrameCandidate.crop_bbox` im Speicher und im
   JSON.
4. Die Kandidatenreduktion wählt die begrenzte Menge anhand der Scores und
   zeitlicher Auswahlregeln, nachdem die Schärfe gemessen ist.
5. Das Schreiben der Dateien ist ein Adapter in `racevision.m3a.CropWriter`;
   er ist nicht Teil der Kandidatenberechnung.

`racevision.bib` besitzt Auswahl-, Bewertungs- und Reduktionsregeln;
`racevision.bib_pixels` die Pixelbeschaffung und die Reduktion der verfügbaren
Menge. Der Aufrufer besitzt den Bild-Iterator und dessen Lebensdauer. Der
Kommandoadapter `m3a.harvest_crops` besitzt den FFmpeg-Leser und behält das
bestehende Offline-Fenster und die Rollen der Ausgabedateien bei. Keine
Komponente nimmt an, ein Track sei beendet, nur weil eine angefragte
Kandidatenmenge verfügbar ist.

Der Pixel-Helfer meldet fehlende Quellbilder ausdrücklich und kopiert
Crop-Arrays, bevor der Quell-Iterator weiterläuft. Weitere Aufbewahrung ist
Sache des Aufrufers; der Helfer bietet keinen Live-Bildpuffer und plant keine
künftigen Anfragen.

## Kern- und Evaluationsdaten

Das Kern-`TrackProfile` enthält Produktionsfelder und `track_selected`. Der
Offline-Adapter `racevision.bib_offline` ergänzt `human_role`,
`production_selected` und `selection_source` für Evaluations-JSON.
Review-Labels bleiben außerhalb der Produktionsberechnung. Es gibt einen
Serialisierungsweg mit den aktuellen Metadatenfeldern und keinen
Legacy-Ausgabemodus.

Ground Truth darf festlegen, welche Kohorte ein Evaluationslauf misst. Das ist
eine Eingabe der Evaluation, keine Produktionsabhängigkeit. Das
Produktionsprofil wird unabhängig berechnet und kann mit einer über Labels
gewählten Kohorte verglichen werden. Review- und Evaluationswerkzeuge bleiben
außerhalb des Produktionsläufers.

## Zeit und Identität

### Implementierte Medienzeit

[`video.py`](../racevision/video.py) nutzt FFmpeg mit `-copyts`, `showinfo`
und `-fps_mode passthrough`. Es liest `pts_time` in `Frame.timestamp`: eine
Gleitkommazahl in **Sekunden** der Quellmedienzeit, keine ganzzahligen
PTS-Ticks, keine UTC und nicht `frame / fps`. Dekodiert wird jedes Quellbild;
die Detection Cadence (Standard 10 Hz) wählt anhand dieser Zeit aus, welche
Bilder ausgewertet werden, die übrigen werden verworfen. `Frame.dt` ist der
Abstand zwischen ausgewählten Bildern. Ist ein gelesener Zeitstempel nicht
endlich, schätzt der vorhandene Rückfall ihn aus konfiguriertem Start und
mittlerer Bildrate. `timestamp_origin` kennzeichnet das als `estimated`,
gelesene Quellzeit als `source_pts`; vom Aufrufer erzeugte Bilder stehen
standardmäßig auf `unspecified`. Nicht endliche Zeiten werden an der Grenze zur
Bildreferenz abgewiesen. Geschätzte Zeit verspricht keine exakte
Quellzuordnung. Die Quellzeit hat die Genauigkeit der `showinfo`-Ausgabe, nicht
beliebige Genauigkeit der zugrunde liegenden PTS-Ticks.

Die Cadence ist eine konfigurierte Abtastrate, kein gemessener Durchsatz;
gemessene Verarbeitungsgeschwindigkeiten stehen in
[BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md).

| Vorhandenes Feld | Bedeutung / Erhalt |
| --- | --- |
| `Frame.index` → `Observation.frame` → `FrameCandidate.frame` | Index des ausgewerteten Bildes, beginnend bei null in diesem Leselauf. Dient auch der Zuordnung zum Debugvideo; keine globale Quellbildnummer. |
| `Frame.source_index` | Zähler der dekodierten Bilder dieses Lese-/Seek-Laufs, einschließlich der durch die Cadence übersprungenen. Erhalten in `frame_context.source_index`; bei vom Aufrufer erzeugten Bildern ggf. unbekannt (`null`). |
| `timestamp` in Beobachtungen und M3-Kandidaten | Quellmedienzeit in Sekunden; der bisherige JSON-Wert auf oberster Ebene bleibt auf 3 Nachkommastellen gerundet. `frame_context.timestamp` behält getrennt die ungerundete gelesene Zeit. Ganzzahlige PTS und Zeitbasis werden nicht behalten. |
| `FrameContext` | `source` (`source_id`, `run_id`), `timestamp`, `timestamp_origin`, `frame`, `source_index`, `width`, `height`. Eine unveränderliche Referenz je ausgewertetem Bild, geteilt von dessen Beobachtungen und über M3- und Dateigrenzen kopiert. |
| `tracking_first_seen` | Früheste vom Tracker vergebene Medienzeit, weitergegeben an Records, Zusammenfassungen und M3-Profile; getrennt von der Beobachtungsspanne. |
| `TrackSummary.first_seen`, `last_seen`, `duration` | Zeiten bzw. Spanne der aufgezeichneten Personenbeobachtungen; siehe die drei Anfänge unten. |
| `confirmed_at` | Medienzeit, zu der die technische Lifecycle-Regel erfüllt wurde. Weder BIB-Zeit noch Ausgabezeit. |
| `PipelineStats` | aggregierte Laufzeitmessungen; kein Ausgabezeitstempel je Beobachtung, keine End-to-End-Latenz. |

[`bib_pixels.py`](../racevision/bib_pixels.py) ordnet angefragte Zeiten den
Quellbildern mit 2 ms Toleranz zu. Das trägt das bestehende Offline-Replay,
garantiert aber keine exakte, global eindeutige Bildidentität.
`crop_timestamp` und `crop_timestamp_origin` behalten die tatsächlich
zugeordnete Bildzeit und ihre Herkunft; der Kandidat behält seine
ursprüngliche Beobachtungsreferenz. Der Offline-Leser kann lokale Bildzähler
nach einem Seek neu beginnen. Die gleichmäßige Abspieluhr des Debugvideos ist
eine eigene Zeitachse; siehe
[Ground-Truth-Review](GROUND_TRUTH_REVIEW.md#zwei-zeitachsen).

Jede `TrackingPipeline` gehört zu genau einer Quelle und einem Lauf:
Tracker-IDs, Records, Zeitachse, Zusammenfassungen und Crop-Aufbewahrung sind
instanzlokal. `SourceContext` lebt an der Grenze zwischen Leser und Pipeline
und in den Bildreferenzen der Ergebnisse, nicht in jedem Detektor-, Kalman-
oder Lifecycle-Objekt. Ein übergebener Kontext muss konsistent bleiben; die
Pipeline weist widersprüchliche Quelle/Lauf oder Bildmaße vor der Verarbeitung
eines Batches ab. Sie kann die Identität aus eingehenden Bildern übernehmen
oder vom Aufrufer erzeugte Bilder mit explizitem Pipeline-Kontext annehmen.
Ein Lauf ohne Identität kann nach Beginn der Verarbeitung nicht neu gebunden
werden. Direkte Aufrufer von Berechnungen dürfen die Identität weglassen;
`null` heißt unbekannt, nie eine erzeugte globale Identität.

Die CLI setzt Quell-ID (Standard: absoluter Eingabepfad) und Lauf-ID
(Standard: neue UUID); beide lassen sich explizit setzen. Wer IDs selbst
vergibt, verantwortet ihre Eindeutigkeit. M3-Profile tragen `source_context`;
Dateileser weisen gemischte Quellen/Läufe und doppelte Track-IDs in
Zusammenfassungen ab, bevor nach lokaler Track-ID gruppiert wird.
Pixel-Batches weisen gemischte Profile und ausdrücklich widersprüchliche
Bildidentitäten ab. Bei einem Replay-Iterator ohne Identität muss der Aufrufer
das richtige Originalvideo liefern; weder Pfadnamen noch passende Zeitstempel
prüfen den Dateiinhalt. M3s `--video` ist ein solches vom Aufrufer gewähltes
Replay. Bildmaße werden vor dem Ausschneiden gegen die Kandidatenreferenzen
geprüft.

Tests mit verschränkten Quellen prüfen unabhängige Ergebnisse bei gleichen
lokalen Track-IDs und verschiedenen Medienzeit-Ursprüngen. Der gemeinsame
Kalman-Helfer hält feste Matrizen, keine Quellhistorie; Thread-Einstellungen
der Modelle sind Prozessressourcen, kein Track-Zustand. Nebenläufigkeit
mehrerer Worker oder Modelle ist damit nicht implementiert.

M3-Dateimetadaten liefern zusätzlich Szene und Videopfad. Kein Feld hält die
Ausgabe-Uhrzeit fest oder bildet Quell-PTS auf UTC ab. Medienzeit von einer
künftigen UTC-Ausgabezeit abzuziehen ergäbe keine Latenz: Dafür braucht es
eine Uhrenzuordnung für die Latenz von Quelle bis Ausgabe oder eine
Ingest-/Verarbeitungsuhr für die Verarbeitungsdauer. Die Time Machine eines
Consumers muss dieselbe Medienzeit-Domäne und denselben Quell-/Laufkontext
verwenden.

### Drei verschiedene Anfänge

1. **Aufgezeichneter Trackbeginn:** [`Track.activate()`](../racevision/tracking/bytetrack.py)
   setzt `Track.first_seen` aus der ersten diesem Track zugeordneten Detektion.
   Reaktivierung behält ihn bei. Das ist die früheste vom Tracking
   aufgezeichnete Anwesenheit, kein Nachweis des ersten physischen Erscheinens
   in nicht abgetastetem oder nicht erkanntem Video.
2. **Erste ausgegebene Personenbeobachtung:** Der Tracker gibt nur aktivierte
   Tracks aus, zusätzlich gefiltert nach Mindestboxfläche. Neue Tracks nach
   dem ersten Update haben zunächst `is_activated=False`; ihre erste Detektion
   kann vor ihrer ersten Ausgabe liegen.
   [`TrackingPipeline._record()`](../racevision/pipeline.py) beginnt einen
   `TrackRecord` erst mit einer ausgegebenen Beobachtung.
   [`motion_features()`](../racevision/summary.py) nutzt `record.times[0]` für
   `first_seen` der Zusammenfassung, nicht `Track.first_seen`. M3-Profile
   beginnen ebenso mit der ersten übergebenen Beobachtung. Die Ausgabe-Uhrzeit
   selbst wird nicht aufgezeichnet.
3. **Erste BIB-Beobachtung:** nicht implementiert. Das erste geeignete Bild,
   der erste ausgewählte Crop und `confirmed_at` sind keine BIB-Beobachtungen.

Die Pipeline führt `Track.first_seen` als `tracking_first_seen` durch
`TrackRecord`, `TrackSummary` und M3-Profile, ohne es bei Reaktivierung
zurückzusetzen. `first_seen` und `duration` beschreiben weiterhin die
ausgegebenen Personenbeobachtungen. Records und Zusammenfassungen behalten
`first_frame_context` und `last_frame_context` dieser Beobachtungen, nicht das
frühere Aktivierungsbild. Tracks, die der Tracker nie ausgegeben hat, haben
weiterhin keinen Beobachtungsrecord. Tests decken einen nach dem ersten Bild
entstandenen und einen vorübergehend verlorenen und wiedergefundenen Track ab;
keine Tracking-Regel und kein öffentliches Schema wurden dafür geändert.

`last_seen` ist derzeit die letzte durch eine Detektion gestützte
Beobachtung, nicht der spätere Timeout- oder Abschlusszeitpunkt. Eine
Zusammenfassung kann schließen, weil der Eingabeabschnitt endet; daraus folgt
nicht, dass die Person das Bild verlassen hat.

## Räumliche und numerische Daten: implementierte Felder

[`Detection.bbox`](../racevision/detection.py) liegt in Pixeln des
Originalbildes, `(x1, y1, x2, y2)`. Die Pipeline gibt das Kalman-gefilterte
`tlbr` des Tracks im selben Koordinatensystem aus, keine separate rohe
Detektorbox. Personenbeobachtungen und M3-Kandidaten-JSON runden Boxen auf
0,1 px. `bbox_start`/`bbox_end` der Zusammenfassung behalten die Endpunkte;
`motion.image_position` ist ein aggregierter normierter Mittelpunkt, keine
aktuelle Personenbox.

`FrameCandidate.crop_bbox` hält den tatsächlich zugeschnittenen Crop samt
Kontext fest, sodass ein späterer Localizer Crop-relative Koordinaten ins
Quellbild zurückrechnen kann. Kandidaten-JSON enthält `crop_bbox`,
`crop_size`, den ursprünglichen `frame_context` und die tatsächliche
Crop-Medienzeit. Vor der Pixelbeschaffung sind Crop-Grenzen und -Zeit `null`.
In der Pipeline gibt es noch keine BIB-Boxen oder -Polygone.
`frame_context.width`/`height` behalten die Originalbildmaße in einzelnen
Beobachtungen und Kandidaten; es wird nicht skaliert oder normiert.

| Vorhandener Zahlenwert | Tatsächliche Bedeutung |
| --- | --- |
| `Detection.confidence`, `Observation.confidence`, Kandidaten-`confidence` | Personen-Detektionsscore, übernommen über den zuletzt zugeordneten `Track.score`; keine Athleten- oder BIB-Konfidenz. |
| `confidence` der Zusammenfassung | höchster Personen-Detektionsscore über die aufgezeichneten Beobachtungen; kein Erkennungsaggregat. |
| `confirmation_evidence` | technische Tracking-Zähler, Kontinuität, Dauer, mittlere/maximale Detektionsscores. Die Historie kann vor den ausgegebenen Beobachtungen beginnen. |
| `role_score`, `role_candidates`, numerische `reliability`, Bewegungs-/Bildevidenz | Werte der Rolleneinschätzung einschließlich getrennter visueller Rohscores; keine kalibrierte Teilnehmeridentität oder Rennzugehörigkeit. |
| Kandidaten-`geometry_score`, `quality_score`, `sharpness`, `score`, `sharp_quality` | Messwerte der Bildauswahl. Das JSON enthält diese Teilwerte sowie `confidence` und Geometrie. Der M3-Score kombiniert Größe, Qualität und relative Schärfe. |

`bib_detection_score`, `bib_recognition_score` oder `bib_aggregate_score` gibt
es in der Pipeline noch nicht. Vorhandene Zahlenwerte behalten Bedeutung und
Feldnamen in den Offline-Artefakten. Die künftige öffentliche Grenze muss ihre
Bedeutung eindeutig benennen und verschiedene Modellscores getrennt halten;
ein nicht verfügbarer Wert darf nicht erfunden oder durch einen fremden
M3-Score ersetzt werden. Interne Diagnosewerte müssen nicht alle öffentliche
Felder werden.

## Rolleneinschätzung und interne Auswahl

Die Rolleneinschätzung ist Evidenz über einen Track, kein unumkehrbares
BIB-Gate. Ein Track kann eingeschätzt werden, bevor er ein brauchbares
BIB-Bild hat. Im bestehenden Läufer läuft die Einschätzung beim Abschluss;
`assess_record()` akzeptiert auch einen unvollständigen Record. `BibConfig`
steht standardmäßig auf `confirmed_only=True` und `roles=(athlete,)`. Ein
Standard-M3-Profil schließt deshalb einen Track mit Rolle `unknown` aus, auch
wenn seine Geometrie passt; in der Standardkonfiguration wirkt die Rolle für M3
also faktisch als Filter. Wie viele relevante Tracks das im Holdout kostet,
steht in [HOLDOUT_V1.md](HOLDOUT_V1.md). Vorhandene Konfiguration
(`roles=()`, `confirmed_only=False`) oder eine explizite Auswahlentscheidung
kann diese Policy erweitern; dafür ist keine Änderung der Heuristik nötig.

Die Offline-Wege planen keine wiederholten Einschätzungen oder
Erkennungsversuche für einen aktiven Track. Im Livedienst plant `BibFlow`
Leseversuche für aktive Tracks nach der Sicherungsregel aus
[BIB_EVIDENCE.md](BIB_EVIDENCE.md#umsetzung-offline-code-pfad); die
Rolleneinschätzung läuft weiterhin erst am Trackende.

## Zielansichten aus einer Beobachtungshistorie – geplant

Das sind fachliche Anforderungen, keine implementierten Modelle, Endpunktnamen
oder ein eingefrorenes JSON-Schema. Die vorhandenen Grenzen von Beobachtung,
Record und Zusammenfassung erweitern, statt unabhängige Erkennungspipelines
zu bauen.

| Ansicht | Geforderte Semantik | Vorhandener Ansatzpunkt |
| --- | --- | --- |
| Live-Beobachtungen | Quelle/Lauf, Track und Bild-/Medienzeitreferenz; aktuelle Personenposition; verfügbare BIB-Region, erkannter Text und getrennte numerische Modellscores. Verfügbare Erkennungsergebnisse vor Trackende ausgeben, ohne auf eine Aggregatschwelle zu warten. | Live v1: Ereignisse `track_started`, `bib_reading` (Region, Nummer, Score, Verfahren) mit `media_time` und `known_at` ([API.md](API.md)). `Observation` selbst trägt weiterhin nur Personen. |
| Aktueller Track-Zustand | aufgezeichneter Anwesenheitsbeginn, letzte beobachtete Position und ihre Zeit, aktuelle geordnete BIB-Kandidaten und Aggregate, Beobachtungszahlen und der verwendete Historienstand. Verfügbar, solange der Track aktiv ist. | Live v1: `/api/v1/tracks/{id}` mit Kandidaten, Stütze, Zeitleiste der Wissensstände. `TrackRecord` trägt keinen BIB-Zustand. |
| Abgeschlossener Track / Anwesenheitszusammenfassung | erste/letzte Anwesenheit und Dauer, Aggregation über dieselben BIB-Beobachtungen, deren Anzahl, erste/letzte BIB-Medienzeit und beste Beobachtung mit ihren ursprünglichen räumlichen und numerischen Daten. Abschluss muss von letzter Sichtbarkeit unterscheidbar sein. | Live v1: `track_ended` (Stand zum Trackende) und `tracks_final.jsonl` (Endstand nach Late Binding). `TrackSummary` fasst weiterhin nur Personen-, Bewegungs- und Rollenhistorie zusammen. |

Ein Track ohne BIB-Ergebnis hat trotzdem Anwesenheit. Fehlende Erkennung darf
nicht als Beweis gelten, dass keine BIB getragen wird. Live-Beobachtungen
bedienen Consumer ohne oder mit kurzer Time-Machine-Verzögerung;
abgeschlossene Zusammenfassungen bedienen zusätzlich Consumer mit 60, 120
Sekunden oder mehr Verzögerung. Die Verfügbarkeit einer Zusammenfassung darf
nie Voraussetzung für Live-Ausgabe sein.

Liefert die Recognition alternative Texte, bleiben die Alternativen und ihre
Scores erhalten. `TrackProfile.candidates` sind heute **Bildkandidaten** und
`role_candidates` **Rollen**; keines davon ist eine Liste von
OCR-Hypothesen. Der künftige Vertrag muss sie unterscheiden. Numerische
Aggregation darf Nummernkandidaten ordnen und eine beste Beobachtung mit
dokumentierter Methode bestimmen; sie klärt keine Startlistenidentität,
erklärt keine Nummer für sicher und legt keine Annahmeschwellen für Consumer
fest. Vor vorhandener Recognition-Ausgabe wird keine Aggregationsformel und
keine kalibrierte Wahrscheinlichkeit behauptet. Messfragen zur Zahl und Wahl
der Bilder je Track: Issue [#5](https://github.com/richtertoralf/race-vision/issues/5).

Intern bleiben Originalpixel-Koordinaten. Für einen unabhängigen Consumer kann
eine Projektion an der Grenze normierte `x, y, w, h` liefern, mit Bildbreite
`W` und -höhe `H`: `(x1/W, y1/H, (x2-x1)/W, (y2-y1)/H)`. Die gewählte
öffentliche Darstellung, ihr Ursprung und die Bildmaße müssen explizit sein.
BIB-Koordinaten aus dem Crop zuerst ins Gesamtbild umrechnen. Polygone nur
aufnehmen, wenn die Localization sie tatsächlich liefert; ein Person-Crop ist
keine erkannte BIB-Region.

Quell-/Laufidentität und die Einheit Mediensekunden gibt es an den nativen und
Dateigrenzen bereits. Die künftige öffentliche Ausgabe braucht zusätzlich eine
Ausgabezeit. Ganzzahlige PTS samt Zeitbasis zu behalten ist eine Option, falls
der spätere Ingest sie braucht – keine vorhandene Funktion und kein Grund, den
sekundenbasierten Tracker zu ersetzen. Genauigkeit, Gültigkeit der
Zeitstempel und Bildidentität müssen festgelegt sein, bevor eine exakte
Time-Machine-Zuordnung versprochen wird.

## Grenze zur Telemetrie

Fachliche Ergebnisse (etwa eine BIB-Beobachtung oder ein beendeter Track)
sollen von Betriebstelemetrie (Kandidat gewählt, Verarbeitungsrückstand,
Überlast, Worker-Zustand) getrennt bleiben. Beide sind derzeit gewöhnliche
Rückgabewerte bzw. Zähler; es gibt keinen Event-Bus. Künftige Publisher
können fachliche Ergebnisse adaptieren, ohne dass der Kern von REST, SSE,
Redis oder einem anderen Transport abhängt.

## Begrenzte Architekturprüfung

Der Status beschreibt die Unterstützung des geforderten Vertrags auf dieser
Basis; ein Erweiterungspunkt zählt nicht als implementierte BIB-Funktion.

| # | Anforderung | Status | Beleg / verbleibende Grenze |
| --- | --- | --- | --- |
| 1 | Athleten-Tracking und BIB-Erkennung getrennt | Bereits unterstützt | Tracking kennt keine Erkennung; Extraktion, Zuordnung und Track-Evidenz sind eigene Komponenten und hängen nur über Track-Schlüssel und Medienzeit am Track. [`pipeline.py`](../racevision/pipeline.py), [`bib_evidence.py`](../racevision/bib_evidence.py), [`bib_track.py`](../racevision/bib_track.py). |
| 2 | Track beginnt vor der ersten BIB-Erkennung | Bereits unterstützt | Tracking hat keine BIB-Abhängigkeit. Anwesenheit besteht ohne Nummer; `tracking_first_seen` hält den internen Beginn getrennt vom Beobachtungsbeginn fest. [`tracking/bytetrack.py`](../racevision/tracking/bytetrack.py), [`summary.py`](../racevision/summary.py). |
| 3 | Live-BIB-Beobachtungen vor Trackende ausgeben | Bereits unterstützt (Live v1) | Der Livedienst sichert, teilt ein, liest und gibt Lesungen und Zustandsänderungen als Ereignisse aus, sobald sie bekannt sind – vor oder nach dem Trackende. Auf der Entwicklungs-CPU oft erst nach dem Trackende ([LIVE.md](LIVE.md#erster-livebetrieb-2026-09-24)). [`live.py`](../racevision/live.py), [`bib_flow.py`](../racevision/bib_flow.py), [`live_state.py`](../racevision/live_state.py). |
| 4 | Personen- und BIB-Positionen erhalten | Teilweise unterstützt | Personenboxen, Crop-Ursprung, Originalbildmaße und BIB-Regionen im Gesamtbild (`BibEvidence`) sind vorhanden; eine öffentliche Projektion nicht. [`observation.py`](../racevision/observation.py), [`bib_evidence.py`](../racevision/bib_evidence.py). |
| 5 | Mehrere BIB-Beobachtungen eines Tracks aggregieren | Teilweise unterstützt | `Aggregation` berechnet Nummernkandidaten, Stütze und Status je Track zu jeder Wissenszeit; genutzt offline, nicht aus der Pipeline. [`bib_track.py`](../racevision/bib_track.py). |
| 6 | Live-Beobachtung und abgeschlossene Zusammenfassung teilen Daten | Teilweise unterstützt | Personenbeobachtungen speisen denselben `TrackRecord` wie die Zusammenfassung. Der BIB-Zustand ist eine reine Funktion der angehängten Evidenz (jeder Wissensstand rekonstruierbar); in `TrackRecord`/`TrackSummary` ist er noch nicht eingebunden. [`pipeline.py`](../racevision/pipeline.py), [`bib_track.py`](../racevision/bib_track.py). |
| 7 | Keine unnötige Consumer-, Produktions-, GFX- oder Rennlogik | Bereits unterstützt | Der Kern verarbeitet Bilder und trifft technische Auswahl, ohne Startlisten, Ergebnisklassen oder Grafikplanung. Debugdarstellung und Review/Evaluation sind getrennte Nutzungen. [`pipeline.py`](../racevision/pipeline.py), [`bib_offline.py`](../racevision/bib_offline.py), [`draw.py`](../racevision/draw.py). |
| 8 | Zahlenwerte ohne qualitative Ersetzung erhalten | Teilweise unterstützt | Detektions-, Rollen- und M3-Werte bleiben numerisch und getrennt; BIB-Scores stehen je Verfahren mit `Producer`, Aggregate mit Stütze. Technische Lifecycle- und Rollenlabels bestehen daneben; in der Pipeline gibt es noch keine BIB-Werte. [`observation.py`](../racevision/observation.py), [`bib_evidence.py`](../racevision/bib_evidence.py), [`bib_track.py`](../racevision/bib_track.py). |
| 9 | Eindeutige Zuordnung zu Medienzeit und Bild | Teilweise unterstützt | Quelle/Lauf, ungerundete Mediensekunden, Analyse-/Decoder-Indizes, Bildmaße und Zeitherkunft bleiben erhalten. Rohe PTS/Zeitbasis, Ausgabezeit und exakte Replay-Zuordnung liegen außerhalb der Implementierung. [`video.py`](../racevision/video.py), [`observation.py`](../racevision/observation.py), [`bib_pixels.py`](../racevision/bib_pixels.py). |
| 10 | Architektur erlaubt spätere API-/Event-Ausgabe | Bereits unterstützt | Der Kern liefert Daten ohne Transportabhängigkeit; REST-API v1 mit Ereignis-Cursor ist ein Adapter darüber ([API.md](API.md)). [`pipeline.py`](../racevision/pipeline.py), [`live_state.py`](../racevision/live_state.py), [`live_api.py`](../racevision/live_api.py). |

## Konkrete Lücken und kleinste nächste Schritte

Die vorhandenen Modulgrenzen tragen das Zielbild. Diese begrenzte Prüfung
ergibt keinen Bedarf für ein neues Framework, eine Neuordnung der
Verzeichnisse oder den Ersatz von Tracking oder M3.

| Priorität | Lücke | Kleinste nächste Aufgabe und betroffene Module |
| --- | --- | --- |
| erledigt (2026-09-23) | Keine Ergebnistypen für Localization/Recognition. | `racevision/bib_evidence.py` (`BibQuery`, `BibAttempt`, `BibEvidence`, `Producer`) mit Geometrie im Gesamtbild, Bildreferenz, getrennten Verfahrensscores und leerem Ergebnis als technischem Ausgang; Adapter `racevision/bib_localizer.py`. Zuordnung und Track-Evidenz folgen ([BIB_EVIDENCE.md](BIB_EVIDENCE.md)). |
| erledigt, Live v1 (2026-09-24) | Kein Extraktor im laufenden Pfad. | Der Livedienst ruft docTR (`racevision/doctr_reader.py`, optional) über `BibFlow` auf gesicherten Ausschnitten auf; `TrackingPipeline` bleibt ohne Extraktor. `feasibility_v1` ist im Livepfad nicht angebunden. |
| erledigt, Live v1 (2026-09-24) | Der Offline-Pfad mit Abschluss/Replay kann keine Live-BIB-Ergebnisse liefern. | `racevision/live.py`: RTSP-Eingang, gesicherte Ausschnitte (JPEG) statt Replay, ein Worker, Ereignisse und Zustand über REST; `TrackingPipeline(retain_history=False)` ([LIVE.md](LIVE.md)). |
| erledigt offline (2026-09-24) | Keine gemeinsame BIB-Historie für Live-, aktuelle und abgeschlossene Ansicht. | Anhängende Evidenz je Track mit Wissenszeit, `TrackBibState` zu jeder Wissenszeit, Track-Ansicht `racevision.bib_tracks/1` mit Zeitleiste und Versuchsverlauf ([BIB_EVIDENCE.md](BIB_EVIDENCE.md#ausgabe-eines-laufs)). Offen: Einbindung in Record- und Summary-Grenzen der Pipeline. |
| teilweise erledigt, Live v1 | Keine öffentliche API, kein Event-Transport, keine Ausgabezeit, kein Live-Ingest. | REST-API v1 mit Ereignis-Cursor, `recorded_at` (UTC) und RTSP-Eingang sind implementiert ([API.md](API.md)). Offen: Uhrzuordnung Medienzeit ↔ Wettkampf-/LPE-Zeit (heute nur ein Empfangsanker je Lauf), mehrere Quellen und Worker, bewegte Kameras (Issue [#1](https://github.com/richtertoralf/race-vision/issues/1)). |

## Verhältnis zu GitHub-Issue #2

Das eingegrenzte [#2 – Architecture Baseline / Pipeline Contracts](https://github.com/richtertoralf/race-vision/issues/2)
ist umgesetzt und geschlossen. Seine ältere, breitere Formulierung war nicht
die Umsetzungsvorgabe. Der akzeptierte Umfang:

- vorhandene Berechnungsgrenzen (`assess_record`, `profile_observations`,
  Pixel-Helfer) wiederverwenden und Evaluation getrennt halten,
- minimale Quell-/Lauf-/Bildreferenzen durch Beobachtungen, Records,
  Zusammenfassungen, M3-Adapter und Crops führen, bestehende Zeit- und
  Score-Bedeutungen erhalten,
- den aufgezeichneten Trackingbeginn unabhängig von der ersten
  Personenausgabe erhalten und die künftige BIB-Beobachtungszeit getrennt
  halten,
- technische Lifecycle- und Auswahlsemantik in den Quelltexten klarstellen,
  ohne Detektion, Tracking, Rollen oder M3-Policy zu ändern,
- Quellisolation, aktive Berechnungen, Bild-/Zeit-/Crop-Herkunft und
  unverändertes Algorithmusverhalten mit gezielten Verträgen und
  Regressionsfixtures prüfen.

Localization-/OCR-Ergebnistypen gehören zu ihren tatsächlichen Stufen;
BIB-Aggregation und -Zustand, zeitnahe Live-Planung, öffentliche API und
Publisher, Ausgabezeit und Live-Ingest bleiben spätere Aufgaben.

## Bestehende Algorithmusreferenzen

M3-Schwellen, Scoreformel, Reihenfolge, Crop-Geometrie und Zuordnung über
Quell-PTS bleiben die Basis. Maßgeblich sind Implementierung und
[M3-Dokumentation](BIB_CANDIDATES.md); dieses Dokument benennt die Grenzen,
ohne jede Heuristik zu wiederholen. Rollenmerkmale und Lifecycle stehen in
[TRACK_LIFECYCLE.md](TRACK_LIFECYCLE.md).

## Verifikation

Die Regressionsfixture `racevision/fixtures/contracts.json` friert
M3-Berechnungswerte, Kandidatenreihenfolge, Pixel-Hashes und
Pipeline-Beobachtungen ein. Die Tests vergleichen diese Werte ohne die
nachträglich ergänzten Metadatenfelder; diese Projektion gibt es nur in den
Tests, nicht in der Serialisierung. `racevision.test_contracts` prüft
zusätzlich, dass aktive Beobachtungen profiliert werden können und die
Einschätzung einen aktiven Record nicht verbraucht. Die übrigen Suiten decken
Tracking, variable Zeitschritte/Cadence, Lifecycle, Rollen, M3-Geometrie und
-Pixel sowie die Trennung der Evaluation ab. `racevision.test_context` ergänzt
verschränkte Quellen/Läufe, Prüfung vor dem Batch, tatsächlichen
Trackingbeginn gegenüber erster Ausgabe, Identitätsvergabe der CLI, aktive
Profile, Rundreisen über Datei/M3/Crop, eine echte FFmpeg-Cadence-/Seek-Probe
und explizite Tests des Zeitstempel-Rückfalls.

Es sind funktionale Regressionstests, keine Genauigkeits- oder
Latenzmessungen. Befehle: [DEVELOPMENT.md](DEVELOPMENT.md#tests).
