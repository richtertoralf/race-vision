# Erfassungsbereiche und Video-Replay

Umsetzung von #48; ersetzt drei feste Einsatzprofile. Zielstellung:
[RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md). Diese Erweiterung verbessert
nicht automatisch OCR oder die physische Trackidentität (#41–#43).

## Monitor: Bedienablauf für den Wettkampfbetrieb

**GUI-Endpunkt für die Erfassung: `/monitor`.** Der Testlauf-Vergleich hat
eine eigene Seite `/testlauf` mit demselben Bild- und Bereichseditor.
`/capture` und alte Capture-Assets bleiben entfernt. Die internen APIs und die Erkennungskomponenten werden weiterverwendet.

Links wird von oben nach unten eingerichtet: **Videoquelle → Erfassungsbereich
(optional) → Bewegungsrichtung (optional) → Betriebsmodus → Erfassung starten**.
Moduswahl und Start/Fortsetzen stehen fest **links unten**. Quellenliste und
Einstellungen scrollen darüber separat. Auf1920×1080 und1366×768 bleibt das
Videobild sichtbar, ohne Scrollen der Hauptseite.

Jede neu geöffnete Datei/RTSP-Quelle beginnt mit neutralen Regeln: **gesamtes
Bild, alle Richtungen**. Vorhandene quellbezogene Einstellungen und Vorlagen
werden erhalten, aber niemals automatisch geladen. Eine bestehende laufende
Sitzung beim Neuladen des Browsers wird dagegen mit ihren wirksamen Regeln angezeigt.

**Richtungsprüfung verwenden** funktioniert auch ohne gezeichnetes Polygon:
Pfeilenden im Bild ziehen. Intern verwendet das vorhandene Regelwerk dazu eine
Fläche über das gesamte Bild. Bei mehreren Polygonen gilt die Richtungswahl für
den ausgewählten Bereich. Der blaue Pfeil ist die Sollrichtung; die voreingestellte
Toleranz von±60° bezieht sich darauf, nicht auf Erdboden oder reale Geschwindigkeit.
Der Richtungsalgorithmus wird dadurch nicht verändert.

Technische Parameter und die manuelle Vorlagenverwaltung stehen ausschließlich
unter **Erweiterte Einstellungen**. Vorlagen können dort ausdrücklich gespeichert,
geladen oder gelöscht werden. Im normalen Ablauf ist kein Name und kein Speichern
notwendig. Start und Übernehmen/Fortsetzen schreiben den bestehenden persistenten
Konfigurationssnapshot mit Versionshash; jeder Run enthält Quelle, Run-ID,
Erstellungszeit und tatsächlich verwendete Regeln. Identische Regeln dürfen
identische Versionshashes haben; Runs bleiben getrennt und eindeutig.

Die obere Betriebsanzeige unterscheidet:

- **TESTBETRIEB – keine API-Ausgabe:** Beobachtungen nur in der Bedieneransicht.
- **LIVE / PRODUKTIV – API-Freigabe aktiv:** neue Produktivbeobachtungen über die
  Consumer-API abrufbar. Das ist kein Nachweis, dass ein Consumer sie empfangen hat.
- **ERFASSUNG PAUSIERT – keine neuen Beobachtungen:** Vorschau bleibt unabhängig.
- **QUELLE BEREIT – Erfassung noch nicht gestartet** bzw. **QUELLE GETRENNT**.

**Bereich bearbeiten** oben pausiert die KI nach Bestätigung durch den Server;
**Übernehmen & Erfassung fortsetzen** unten links verwendet den Entwurf und beginnt
mit neuer Track-/BIB-Evidenz. Medienpause und Videoposition bleiben unabhängig.
Fehler beim Fortsetzen lassen den Entwurf und die sichere Pause bestehen.

**Neu einrichten** ist die sekundäre Aktion links unten: Bei laufender Erfassung
wird vor dem Beenden gefragt. Der bisherige Abschnitt wird geordnet beendet,
seine Ergebnisse und Konfigurationsstände bleiben erhalten. Polygon, Pfeil und
Sonderregeln werden neutral, Modus wird Test. Verbindung und aktuelle Position
bleiben erhalten; die Quelle wird nicht neu geöffnet oder auf0 gespult.
**Quelle ändern** dagegen führt über Schließen/Öffnen zu einer anderen Quelle.

Ohne Quelle werden keine alten Polygone/Pfeile angezeigt. Im Testlauf-Vergleich
(`/testlauf`) steht der Editor auf einem ausgewählten Video zur Verfügung.
Vorlagenlöschung entfernt nur die benannte Vorlage, nicht aktive oder historische
Regeln. Frühere Befunde und Korrekturen bleiben in den datierten Prüfberichten erhalten.

Für einen ersten Dateitest:

1. Links **Videodatei** wählen, Kameragruppe und Aufnahme anklicken.
2. **Quelle öffnen**. Bei **Quelle bereit** bei Bedarf **Polygon zeichnen**, Punkte
   im Bild setzen und **Polygon abschließen**. Ohne Bereich gilt das ganze Bild.
3. Optional **Richtungspfeil verwenden**. Tempo, Stillstand und Passagelinie
   stehen unter **Weitere Bewegungsregeln**, Punktoperationen unter **Punkte
   bearbeiten / Bereich löschen**. Vorlagen stehen optional unter **Erweiterte Einstellungen**.
4. **Test – keine API-Ausgabe** belassen und **Erfassung starten**. Personen-/BIB-
   Overlays erscheinen automatisch, ohne A/B-Auftrag. Die Kopfleiste zeigt Test
   oder Produktivbetrieb; rechts stehen aktuelle Beobachtungen aus diesem Abschnitt.
5. Für eine Kamerakorrektur oben **Bereich bearbeiten** wählen. Erst nach bestätigter
   KI-Pause wird der Editor freigegeben. Polygon/Richtung bearbeiten, dann
   **Übernehmen & Erfassung fortsetzen**. Verbindung bleibt bestehen, Tracks und
   Evidenzen beginnen in einem neuen Abschnitt. Eine Vorlage muss nicht zusätzlich
   gespeichert werden. **Erfassung pausieren** bleibt auch ohne direkten
   Bearbeitungswunsch verfügbar. Speichern einer Vorlage aktiviert nichts.

Während Pause/Fortsetzen bestätigt wird, sind widersprechende Erfassungsaktionen
gesperrt. Bei abgelehnter Pause bleibt der Editor gesperrt; bei abgelehntem
Fortsetzen bleiben Pause und Entwurf erhalten. Ein angefangenes Polygon zuerst
abschließen. Test-/Produktivmodus wird bei der Bearbeitung nicht automatisch geändert.

**Beschriftung im Bild:** Eine vorhandene führende BIB erscheint mit 22 Bildschirm-
Pixeln auf dunkler Kontrastfläche, die Track-ID mit 13 Pixeln. **✓** bezeichnet
`plausible` nach unveränderter Modellregel, **?** einen vorläufigen Kandidaten;
beides ist kein unabhängiger Richtigkeitsnachweis. Ohne führende BIB steht nur die
Track-ID. Relevanzfarben bleiben erhalten. Labels werden an den Bildrändern
verschoben; nur bei einer extrem schmalen Bildfläche zusätzlich verkleinert.
Das gilt auch für gespeicherte A/B-Overlays. Keine Änderung an OCR oder Aggregation.

Nachweis dieser Bedienkorrektur vom 29.10.2026:
[Issue48-Prüfbericht](../review/monitor_issue48/20261029/REPORT.md).

RTSP verwendet dieselben Schritte. Eine leere RTSP-Adresse nutzt die konfigurierte
Kamera. Zum Quellenwechsel links die Quelldetails aufklappen und **Quelle schließen**;
anschließend eine neue Quelle wählen/öffnen. Die Änderung eines Textfeldes darf
beim Fortsetzen keine unbeabsichtigte Neuverbindung auslösen.

**Videosteuerung:** Bei Dateien stehen **Video pausieren/fortsetzen** und der
Positionsregler unter dem Bild. **Bildschritte und genaue Position** enthält
Einzelbildschritte, genaue Zeit und Standbildauswahl. Medienpause ist unabhängig
von Erfassungspause. Ein Dateisprung beginnt eine neue Evidenzphase, behält aber
Originalmedienzeit und gewünschte Medienpause. Bild und Boxen stammen bei aktiver
Erfassung aus demselben Analysebild; der Rückstand zur Quellzeit ist sichtbar.
Keine Zusage einer Vollbildrate oder einer höheren OCR-Qualität.

**Diagnose & Historie:** Der gleichnamige Knopf öffnet ausführliche Konfiguration,
Ressourcen, OCR-Telemetrie, vollständige verfügbare Historie, Pagination und
JSON-Export im Dialog. Rechte Kurzansicht und vollständige Historie verwenden
denselben Ereignispuffer; vorhandene Trackdetails ergänzen auch Personen ohne
OCR-Lesung. Historie im Browser/Dienst bleibt begrenzt; die dauerhaften Dateien
liegen weiterhin unter `runs/`.

**BIB-Liste filtern:** Standard ist **Erkannt** mit aktivierter Checkbox
**Nur relevante Personen**. **Erkannt** enthält mindestens einmal gelesene
Nummern, einschließlich vorläufiger Ergebnisse; **Plausibel** nur den aktuell
von der bestehenden Modellregel als `plausible` bezeichneten BIB-Zustand.
**Alle** enthält auch Tracks ohne Lesung. Für alle vorhandenen Trackkarten
zusätzlich **Nur relevante Personen** deaktivieren. Filter ändern ausschließlich
die Anzeige, niemals API-Daten, OCR oder BIB-Entscheidungen.

Pro Track des aktuellen bzw. letzten Abschnitts erscheint eine Karte, neueste
Erkennungs-/Statusänderungen oben. Eine neue OCR-Lesung ersetzt keinen bereits
vorhandenen Modellentscheid; bei abweichender Nummer steht sie zusätzlich als
**Letzte OCR-Lesung**. Ein zurückgenommener Plausibilitätsstatus verschwindet aus
**Plausibel**. Nach einem Identitätsreset gehören frühere Lesungen nur noch zur
Historie. Zunächst werden 30 passende Karten angezeigt; **Weitere 30 anzeigen**
öffnet weitere, ohne die Hauptseite zu verlängern. Vollständige verfügbare
Ereignisse bleiben unabhängig von den Filtern in **Diagnose & Historie** und im
JSON-Export erhalten.

**Zeitbezug der Relevanz:** Der Filter verwendet eine dokumentierte
Capture-Entscheidung für denselben Bildzeitpunkt wie die angezeigte BIB-Evidenz
(Millisekundenpräzision der Ereignis-API). Bei Tracks ohne Lesung gilt deren
angezeigter Capture-Zeitpunkt. Spätere Positionsänderungen schreiben frühere
Beobachtungen nicht um. Die vorhandene API liefert keine vollständige historische
Relevanzfolge in BIB-Ereignissen: nach spätem Öffnen/Neuladen des Browsers oder
bei nicht abgefragten Bildmomenten kann dieser Nachweis fehlen. Dann steht
**Relevanz nicht dokumentiert**, ohne Schätzung anhand des heutigen Bereichs.
Ohne aktivierte Bereiche gilt die dokumentierte Regel „gesamtes Bild relevant“;
die GUI verwendet sie erst, wenn die vorhandenen Laufmetadaten die gespeicherte
Konfigurationsversion und Quelle dem betreffenden Abschnitt zuordnen. Ein noch alter Run in einer Fortsetzen-Antwort
genügt dafür nicht.
Unklare, irrelevante und nicht dokumentierte Beobachtungen werden mit aktiver
Checkbox ausgeblendet; der Zähler weist unklare/fehlende Angaben aus. Zum Prüfen
Checkbox ausschalten. Der Export enthält ergänzend die abgefragten Trackdetails
und die im Browser beobachteten zeitbezogenen Relevanzangaben (maximal 100.000).

**BIB am Original prüfen:** Rechts die BIB anklicken. Der Prüfdialog zeigt die
ursprünglichen OCR-Lesungen mit Bildzeit und Score sowie davon getrennt den beim
Öffnen bekannten BIB-Status und verfügbare Bestätigungszeitpunkte. Im Auswahlfeld
zwischen früheren/späteren Lesungen desselben Tracks wechseln. **Zurück zur
Erfassung** schließt den Dialog; die laufende Erfassung wird dadurch weder
pausiert noch angesprungen. Für einen neueren Status die aktualisierte Karte
erneut öffnen.

Das Bild stammt aus einem bereits empfangenen Analysepaket oder wird bei Dateien
über den bestehenden Standbildzugriff aus dem Original geladen. Orange markiert
die protokollierte OCR-Fläche; eine grüne Personenbox erscheint nur, wenn sie
für genau dieses Analysebild verfügbar ist. Fehlende historische Personenboxen
werden ausdrücklich benannt und nicht aus aktuellen Positionen rekonstruiert.
Datei-Seek ist nicht garantiert bildgenau. Bei RTSP ohne erhaltenes Analysebild
ist ein historischer Blick ohne Originalaufzeichnung nicht möglich; die Anzeige
meldet dies. Der Browser hält maximal 32 empfangene Analysebilder beziehungsweise
16 MiB Base64-Daten; dies ist keine dauerhafte Videoaufzeichnung.

**Testlauf-Vergleich:** Oben über **Testlauf-Vergleich** die eigene Seite
`/testlauf` öffnen. Das Bild bleibt mittig, Auftrag und Ergebniswerkzeuge
erscheinen rechts; Diagnose, Betriebsmodus und Erfassungssteuerung fehlen dort. Datei,
Beginn, Dauer (zunächst 10–30 s) und Variante wählen; **Testlauf starten** führt
A/B seriell mit denselben Modellen aus und beendet dazu die interaktive Quelle.
Läufe auswählen, **A ansehen** bzw. **A/B vergleichen** verwenden. Gespeicherte
Boxen sind zeitgebunden an den gewählten Lauf. Sichturteile und Ergebnisexport
bleiben verfügbar. **Zur Erfassung** führt zurück zu `/monitor`; eine noch
verbundene Quelle zeigt dort ihr aktuelles Bild. Historische Ergebnisse werden
nie als aktuelle Tracks ausgegeben. „Plausibel“ ist weiterhin kein Sichtbeweis.

**Betriebsmodus und Persistenz:** Quellöffnung startet als pausierte Testerfassung.
Erst die bewusste Wahl **Live/Produktiv – API-Freigabe** und Start/Fortsetzen gibt
Beobachtungen dieses neuen Abschnitts frei. Alte Testdaten bleiben Testdaten.
Abschnittsmanifeste enthalten Modus, Quelle, Verbindungs-ID, Regelsnapshot und
SHA-256-Regelversion. Benutzte Fassungen unter `workbench/config-versions/` bleiben
unverändert, `source-configs/` enthält die Vorlage je Quelle. Benannte Vorlagen
bleiben austauschbar. Der API-Port besitzt weiterhin keine Authentisierung und
gehört in ein vertrauenswürdiges Netz.

Implementierung und Nachweise der Vereinfachung:
[GUI-Arbeitsablauf](../review/gui_workflow/20261028/REPORT.md).

## Begriffe in Monitor und Review

Diese Wörter stehen in Monitor, Review-Anwendung, Dokumentation und Tests für
genau eine Sache:

| Begriff | Bedeutung | technisch |
|---|---|---|
| Quelle | RTSP-Kamera oder Videodatei, die eine Instanz gerade liest | `source` |
| Abschnitt | zusammenhängende Erfassung einer Quelle mit festen Regeln; endet mit Quelle schließen, Bereich bearbeiten oder Verbindungsende | eine `run_id`, Ordner `runs/<run_id>/` |
| Testlauf | Offline-Auswertung eines Videoausschnitts im Testlauf-Vergleich (Variante A, B oder beide) | Ordner `workbench/runs/<id>/` |
| Bereich | Erfassungsbereich im Bild; seine Form ist ein Polygon, optional mit Richtungspfeil | `capture_regions.areas` |
| Bild | ein analysiertes Videobild beziehungsweise ein Crop in der Urteilsseite | `frame`, `media_time` |
| Track | eine verfolgte Person innerhalb eines Abschnitts | `track_id` |
| Urteil | menschliche Einschätzung, getrennt von Messdaten gespeichert: Prüfurteil einer BIB-Meldung, Track-Urteil, Box-Annotation, Holdout-Antwort | `reviews.jsonl`, `track_ground_truth.json`, `ground_truth.json`, `judgements.json` |
| Sichtung | das Durchsehen von Videos oder Elementen, um Urteile zu erfassen | Review-Anwendung |

„Run“ bleibt nur als technischer Feldname (`run_id`); in Texten heißt es
Abschnitt. „Bewertung“ wird für menschliche Urteile nicht mehr verwendet.

## Regelvertrag (implementierter Kern)

Konfiguration Version 1 enthält mehrere `areas`. Geometrie ist normiert auf
0..1 (x/Bildbreite, y/Bildhöhe); Personenreferenz ist wie in `scene.py` der
Fußpunkt ihrer Box. Aktive Bereiche sind ODER-verknüpft. Kein aktiver Bereich
bedeutet uneingeschränkte Auswahl. Richtung, Geschwindigkeitsintervall und
Stillstand sind optional; die Passagelinie ist niemals Lesevoraussetzung.

Bildgeschwindigkeit ist Bildhöhen/s: horizontaler Pixelweg wird ebenfalls durch
die Bildhöhe geteilt. Keine km/h oder Perspektivkalibrierung. Defaultfenster
1 s, mindestens drei Beobachtungen über 0,3 s; vorher ist Bewegung unklar und
bleibt zur Erfassung zugelassen. Richtungstoleranz standardmäßig 60 Grad,
Stillstand höchstens 0,02 Bildhöhen/s. Weglänge statt Nettoabstand verhindert,
dass Hin-und-her-Bewegung fälschlich als Stillstand gilt. Unklare Richtung bei
sehr kleiner Nettobewegung verhindert ein willkürliches Richtungsgate.

**Bedeutung der Richtungstoleranz:** `angle_tolerance=60` bedeutet maximal
60° Abweichung auf jeder Seite des eingezeichneten Sollpfeils, insgesamt einen
120°-Sektor im Bild. 0° ist gleichgerichtet, 90° quer, 180° entgegengesetzt.
Es ist keine Kameraneigung oder Perspektivkorrektur. `RegionEvaluator.evaluate`
verwendet den Boxfußpunkt `(Mitte x, untere y-Kante)`, normiert auf Bildbreite/-höhe.
Der Nettovektor reicht vom ältesten gehaltenen zum aktuellen Punkt des Fensters;
das Fenster hält auch den unmittelbar vor seiner Grenze liegenden Messpunkt.
Horizontal wird für den Winkel mit `Bildbreite/Bildhöhe` korrigiert. Berechnung:
`acos(dot(v, soll) / (norm(v) * norm(soll))) <= angle_tolerance`.
Pfadgeschwindigkeit für Tempo/Stillstand und Nettovektor für Richtung sind getrennt.
Bei weniger als drei Punkten/zu kurzer Beobachtung oder Nettogeschwindigkeit
≤0,01 Bildhöhen/s bleibt die Richtung unklar, nicht endgültig ausgeschlossen.

Bei mehreren Bereichen genügt ein relevanter Bereich (ODER). Die SVG-Farbe und
der Bewegungsstrahl werden nominell aus derselben `decision` des Analysepakets
gezeichnet. Ein beobachteter Widerspruch muss mit Run, Medienzeit und aktiver
Konfigurationsversion geprüft werden. Boxschwankungen können den Fußpunkt
verändern; ob sie den Linda-Fall verursachen, ist in[#63](https://github.com/richtertoralf/race-vision/issues/63)
noch offen. ±60° kann auch eine stark seitliche Bildbewegung zulassen. Bei
späteren Änderungen seitliche Skatingbewegungen berücksichtigen, keine ungeprüfte
Verschärfung. [Gespeicherte Linda-Prüfpunkte](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md#richtungsbefunde-dokumentiert-ursache-weiterhin-offen-63).

BibFlow bewertet jede Beobachtung neu. Eindeutige Irrelevanz vermeidet Bild-/
Basisaufträge; `avoided_base` zählt sonst durch CapturePolicy geplante Basisjobs,
nicht spekulative Nachfass-OCR. Alle Personenboxen bleiben für Attribution
vorhanden; unzulässige Empfänger werden erst nach Zuordnung abgewiesen.
Neue Regeln entfernen keine Konkurrenzbox und erleichtern dadurch keine
falsche Zuordnung zur verbleibenden Person.

Lücken über 1 s, rückläufige Zeit oder große Positionssprünge beginnen eine
neue Evidenzphase, verwerfen alte Reserven und wartende Aufträge. Bereits
laufende alte OCR darf anschließend keine neue Phase beschreiben. Diese
konservative Kontinuitätsprüfung kann richtige Evidenz verlieren und erkennt
keinen unauffälligen Identitätstausch eng überlappender Personen. Sie ersetzt
nicht #43. Ohne aktive Auswahl bleibt die bisherige Baseline unverändert.

## Nachweise des ersten Implementierungsschritts

`python -m unittest racevision.test_capture_regions racevision.test_moments
racevision.test_live -q`: 45 Tests bestanden, 2026-10-26. Keine Qualitäts- oder
CPU-Aussage aus diesen Tests. GUI, Liveanbindung und Replay sind beim ersten
Commit noch in Bearbeitung; spätere Abschnitte dokumentieren deren Abnahme.

## Historischer Implementierungsstand 2026-10-26

Die damaligen Schaltflächen „Live fortsetzen“ und „Für Livebetrieb aktivieren“
wurden am 27.10. durch die gemeinsame Erfassungssteuerung oben ersetzt. Der
folgende Abschnitt dokumentiert den vorherigen Stand und seine Tests.

`/capture` und `/capture/` gehören zum vorhandenen HTTP-Server; der Monitor
verlinkt den Editor. Polygone einzeichnen und abschließen, Punkte ziehen,
einfügen/entfernen, ganze Flächen verschieben/löschen/deaktivieren. Pfeil- und
Linienendpunkte ziehen; Richtungstoleranz, Tempo und Stillstand numerisch
anpassen. Pfeilzug setzt bei aktivem Tempointervall dessen Grenzen auf ±50 %
der Pfeillänge pro Sekunde in Bildhöhen. Das ist eine Bedienkonvention, keine
physikalische Geschwindigkeitsmessung. Stillstandsmodus deaktiviert widersprechende
Richtungs-/Temporegeln. Normierte Geometrie bleibt bei anderer Fenstergröße erhalten.

Konfigurationen mit Namen speichern und erneut laden; **Speichern aktiviert
keine Live-Regel**. „Für Livebetrieb aktivieren“ speichert die aktive Fassung
und beginnt einen neuen Live-Lauf, damit Regelversionen/Identitäten nicht
vermischt werden. Kein aktiver Bereich bedeutet ungefilterte Auswahl.

Video wählen, Standbildzeit einstellen, Bereiche bearbeiten, Beginn und Dauer
(maximal 3600 s je Auftrag) wählen und Test starten. „A/B“ führt beide Varianten
seriell aus. Ein Replay beendet zuerst die Livequelle und wartet auf Decoder/
OCR-Abschluss; Live bleibt anschließend bis „Live fortsetzen“ pausiert.
Abbruch wartet auf die laufende Inferenz, beendet weitere Arbeit und markiert
den Lauf als abgebrochen. Nach einem Prozessneustart werden unvollständige
Läufe als unterbrochen ausgewiesen. Keine parallele zweite Erkennungspipeline.

Ergebnisse aus gespeicherten Läufen laden, über den Zeitregler ein Originalbild
mit Bereichen, Tracks, Bewegungsvektoren und BIB-Stand ansehen. A und B wählen
und vergleichen. Meldungen mit Prüfername und Sichtbeleg als korrekt, falsch
oder unklar beurteilen. Für eine korrekt geprüfte Referenzmeldung kann ein
explizites **Vergleichsurteil** „verloren/erhalten/unklar“ gespeichert werden;
dies verlangt visuellen Abgleich derselben Person, nicht nur Nummerngleichheit.
Frühere Urteile bleiben erhalten. Revidierte Referenzurteile ändern die aktuelle
Verlustzählung. JSON-Download enthält Ergebnisse beziehungsweise Vergleich.

## Lokale Einrichtung, keine Änderung produktiver Konfiguration

Bestehende Installation und Modelle verwenden. Beispielergänzung zur eigenen
Entwicklungskonfiguration (Pfade und Adresse an den Rechner anpassen):

```yaml
api:
  listen: 0.0.0.0
  port: 8781
storage:
  dir: /home/tori/race-vision-region-workbench/data
workbench:
  video_root: /home/tori
  additional_video_roots:
    - /var/lib/mediamtx/recordings
```

```bash
race-vision run --paused --config /pfad/zur/entwicklung.yml
```

`--paused` startet die Oberfläche und vorhandenen Modelle, ohne den Live-Stream
zu verbinden. Standardmäßig sind nur Videos unter `storage.dir/videos` sichtbar;
weitere Wurzeln müssen explizit konfiguriert werden. Die GUI zeigt eine Auswahl
der freigegebenen Videoablagen. Lokal auf dem Entwicklungsrechner sind seit
2026-10-27 die 37 übertragenen Linda-Originaldateien die erste Ablage; seit
2026-10-30 unter `~/race-vision-data/linda/videos/` (zuvor
`/home/tori/race-vision-linda-videos/`, siehe
[lokale Datenablage](DEVELOPMENT.md#lokaler-entwicklungsrechner-arbeitskopien-daten-und-dienst)). Die vier Ordner
`start-live`, `course-live`, `finish-live`, `master-program` werden mit ihrer
Bedeutung beschriftet. Die ältere separate Streckenablage unter
`/var/lib/mediamtx/recordings/course-live/` bleibt erhalten; sie ist nicht
dieser vollständige LPE-Bestand. Streamnamen sind keine Erkennungsprofile.
Originalvideos werden ausschließlich gelesen.

Die bestehende API hat keine Anmeldung und gehört ins vertrauenswürdige Netz.
Schreibzugriffe benötigen JSON und weisen fremde Browser-Origins ab. Pfade,
Symlinks und gespeicherte Namen werden auf die freigegebenen Wurzeln begrenzt;
es gibt keine beliebige Datei-Schreibschnittstelle. Kein Upload-/Cloud-Dienst.

## API und Datenhaltung

Unter `/api/v1/capture/`:

- GET `status`, `files?path=…`, `info?path=…`, `frame.jpg?path=…&time=…`,
  `live.jpg`, `config?name=…`, `runs`, `result?id=…`, `sample?id=…&time=…`,
  `compare?a=…&b=…`.
- GET/HEAD `video?path=…`: unveränderte Originaldatei, Byte-Range/206 zum
  direkten Abspielen und Springen; ungültige Bereiche liefern 416.
- POST `config` (`name`, `config`), `activate` (`config`), `pause`, `resume`,
  `start` (`path`, `config`, `mode=reference|configured|pair`, `start`, `duration`),
  `cancel`, `review` und `review_loss` (Prüfer, Sichtbeleg und Urteil erforderlich).

Unter `storage.dir/workbench`: `configs/*.json`, `active.json` und je Testlauf
`runs/<UUID>/manifest.json`, `result.json`, `samples.jsonl`, `attempts.jsonl`,
`jobs.jsonl`, `telemetry.jsonl`, gegebenenfalls `reviews.jsonl`/`loss_reviews.jsonl`.
Neue Läufe erhalten neue IDs; Einstellungen/Video-SHA-256, Zeitraum, Codehashes,
Analyseparameter und Quell-PTS-Ursprung werden eingefroren. Ergebnisse werden
atomar aktualisiert; Urteile append-only ergänzt. Veränderte Quelldateien machen
einen Lauf ungültig. Diese lokale Ablage ersetzt keine externe Sicherung nach
[EXPERIMENT_POLICY.md](EXPERIMENT_POLICY.md). Keine automatische große Übertragung.

Live nutzt denselben Regelkern und protokolliert Entscheidungen in
`capture.jsonl`, BIB-/Linien-/Identitätsereignisse in den vorhandenen Events.
Alte Datenformate behalten ihre Felder; Trackansichten ergänzen `capture`.
Die produktive Regel v3 und die vorhandenen Modelle bleiben unverändert.

## Vergleichsmaßstab und Grenzen

A führt dieselben Detektor-/Tracker-/OCR-/v3-Komponenten ohne Bereichsregeln aus;
B aktiviert die gespeicherte Auswahl. Beide erhalten dieselben nativen Bilder
mit derselben Cadence, jedoch jeweils eine frische Tracking-/Evidenzinstanz.
Das ist ein **sequenzieller Offlinevergleich**, keine Wiederholung des damaligen
Linda-Live-Schedulers oder eines Echtzeit-Laststoßes. Queue-Wartezeiten, reale
Wall-Zeiten bis OCR, Auftragsausgänge und verbleibende Arbeit werden gemessen;
Medien-`known_at` bezeichnet hier die Offline-Verarbeitungsreihenfolge.
Die zusätzliche tatsächliche Verfügbarkeit steht in `available_wall_s`.

CPU-Zeiten beziehen sich auf den Dienstprozess samt Threads, zusätzlich werden
beendete Kindprozesse erfasst. CPU-Prozent: 100 % entspricht einem logischen
Kern. RSS-Höchstwerte sind Stichproben, einschließlich separat ausgewiesener
Prozessbaum-Summe (z.B. ffmpeg), keine garantierten absoluten Speicherpeaks.
API-/Vorschauzugriffe und weitere Last beeinflussen Laufzeit; keine isolierte
Modellbenchmark-Aussage. Prozess-/Stufenzeiten nicht unbesehen summieren.

„Relevant/irrelevant/unklar“ sowie „innen/außen“ zählen Tracks, die den Zustand
mindestens einmal hatten; Kategorien können sich im Verlauf überschneiden.
Die vermeidbaren Basisaufträge sind eine lokale Zählung vor OCR, keine Anzahl
korrekter eingesparter Erkennungen. Ein nummern-/zeitähnliches Gegenstück binnen
±2 s ist nur eine Vergleichshilfe, kein Identitäts- oder Richtigkeitsbeweis.
Ohne visuelle Referenz keine Genauigkeit oder Recall. Unbekannte Fehler,
Nicht-BIB-Zahlen und unerkannte Trackwechsel bleiben in #41–#43 offen.

Bediener wählen die fachlichen Linda-/Erdmannsdorf-/Oederan-Vergleiche selbst.
Die Implementierungsprüfung ersetzt diese noch ausstehenden Feldvergleiche
nicht und behauptet keine höhere Erkennungsqualität.

## Verifikation und nachvollziehbare Grenzen

[Prüfbericht und Artefakte](../review/capture_workbench_results/20261026/REPORT.md)
enthalten Browserbilder, Testausgaben einschließlich Fehlschlägen, Modell-Smoke-
Befunde und Reproduktionswege. Issues #59/#60/#61, Implementierung PR #62;
Grundlage ist der korrigierte Zielstand aus PR #58. Das laufende Arbeitsprotokoll
ist auf Betreiberwunsch ausschließlich lokal und kein GitHub-Livedokument.


## Direkte Originalvideowiedergabe (lokaler Entwicklungsstand 2026-10-27)

Videoablage und Aufnahmegruppe wählen, dann eine Datei anklicken. Die Liste zeigt
Auflösung, Dauer, Codec und Segmentwarnungen. Ein erstes Standbild erscheint im
vorhandenen Editor. **Wiedergabe** startet das native Browservideo, **Pause**
hält es an; die Zeitleiste springt innerhalb derselben Datei. Eingabe einer
Sekunde und **Standbild laden** bleibt als gezielte JPEG-Vorschau verfügbar.
**Zeit als Testbeginn** übernimmt die gezeigte Position in den Replay-Auftrag.
Bildschritte sind ±1/mittlere Bildrate, bei variabler Bildrate ausdrücklich
keine Garantie des unmittelbar benachbarten Quellframes. Zeichnen/Ziehen im
Editor pausiert das Video; normierte Bereiche bleiben beim Quellenwechsel
zur bewussten Wiederverwendung erhalten. Speichern aktiviert keine Live-Regel.

Der Browser erhält die Originalbytes in begrenzten Blöcken über denselben
HTTP-Server; kein vollständiges Einlesen in RAM, keine Videokopie und kein
serverseitiger Dauertranscoder. Beim Quellenwechsel, Wechsel zu Live-/Ergebnis-
standbildern oder Schließen der Seite wird der Browserplayer angehalten und
seine Quelle freigegeben. Ein ausdrücklich gestarteter Replay-Auftrag bleibt
als gespeicherter Auftrag bestehen; **Test abbrechen** beendet ihn kontrolliert.

Leere/videolose Segmente erscheinen als **Nur Ton / keine Videobilder** und
können keinen Replay starten. Auch eine deklarierte H.264-Spur kann leer sein:
bei fehlender mittlerer Bildrate wird die Zahl der Videopakete geprüft.
Beschädigte/unlesbare Dateien erhalten einen Fehlerstatus. Überhang der
Ton-/Containerdauer gegenüber der Videospur wird als Warnung angezeigt;
das ist kein vollständiger Nachweis sämtlicher innerer Bildlücken. Es werden
keine Segmente zusammengefügt oder gemeinsame Kamera-Startzeiten angenommen.

Browserunterstützung des Originalcodecs bleibt erforderlich. Bei einem
Wiedergabefehler zeigt die GUI einen Hinweis auf Datei/Codec/Segment und die
vorhandene Standbildmöglichkeit; es startet keine automatische Umkodierung.
`info` enthält `status`, `warning`, `video_codec`, Audioangaben, FPS und getrennte
Container-/Videodauern. Der begrenzte Metadaten-Cache wird über Pfad, Größe und
Änderungszeit invalidiert. Bildanforderungen ohne verfügbares Videobild liefern
eine erklärende Fehlermeldung.

Nachweise und Grenzen: [Linda-Integrationsprüfung](../review/linda_video_integration/20261027/REPORT.md).
Die Änderungen dieses Schritts sind auf ausdrücklichen Auftrag **nur lokal**;
keine GitHub-Veröffentlichung, keine Modell- oder Produktivkonfigurationsänderung.


## Wiedergabe-Overlays (Korrektur vom 2026-10-27)

Die native Videowiedergabe fragt vorhandene `sample`-Daten des ausgewählten
Laufs ab und zeichnet Personenboxen, Track-IDs, Bewegungsvektoren und gespeicherte
BIBs im bestehenden SVG-Editor. Vorläufige und plausible BIBs sind beschriftet.
Es werden keine Modelle geladen und keine neue Inferenz oder zweite Pipeline
für die Anzeige gestartet. Die Auswahl berücksichtigt Dateipfad und Dateigröße;
sie ersetzt keinen erneuten kryptografischen Identitätsnachweis veränderter
Quelldateien. Die Testoriginale bleiben unverändert.

Zeitbasis ist Videozeit plus gespeicherter `source_start`. Die Anzeige verwendet
das nächste vorhandene Analysebild, ohne Boxen zu interpolieren. Maximale
Zeitabweichung: eine Analyseperiode, höchstens 0,5 s. Außerhalb des Laufintervalls,
bei größeren Datenlücken oder noch ungeladenem Videobild werden Boxen entfernt.
Lauf-ID und Analysebildzeit bleiben sichtbar. BIBs stammen aus dem damaligen
Trackzustand, nicht aus einer nachträglich über den gesamten Track verteilten
Endentscheidung. Verspätete Antworten dürfen nicht auf eine andere Datei,
einen anderen Lauf oder eine andere Position angewendet werden.

Höchstens eine Overlay-Abfrage gleichzeitig, maximal fünf pro Sekunde und
nicht häufiger als die Analyserate. Ein pausiertes abgeschlossenes Analysebild
wird wiederverwendet. Der vorhandene Endpunkt liest die JSONL-Datei; bei großen
Läufen kann das die Anzeige verzögern. Fehlende rechtzeitige Daten werden als
Lücke dargestellt. Kein Kapazitätsnachweis für beliebig große Archive.

Ursache, Tests und Grenzen: [Overlay-Korrektur](../review/capture_overlay_fix/20261027/REPORT.md).
