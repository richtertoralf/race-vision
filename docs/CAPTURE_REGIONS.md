# Erfassungsbereiche und Video-Replay

Umsetzung von #48; ersetzt drei feste Einsatzprofile. Zielstellung:
[RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md). Diese Erweiterung verbessert
nicht automatisch OCR oder die physische Trackidentität (#41–#43).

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

## Bedienbare Anwendung (Implementierungsstand 2026-10-26)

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
der freigegebenen Videoablagen. Auf diesem Entwicklungsrechner liegen Linda-
Originale unter `/var/lib/mediamtx/recordings/course-live/`, Datum 2026-10-25.
Streamnamen sind keine Erkennungsprofile; vorhandene `finish-live`-/`start-live`-
Ordner können genauso ausgewählt werden. Originalvideos werden ausschließlich gelesen.

Die bestehende API hat keine Anmeldung und gehört ins vertrauenswürdige Netz.
Schreibzugriffe benötigen JSON und weisen fremde Browser-Origins ab. Pfade,
Symlinks und gespeicherte Namen werden auf die freigegebenen Wurzeln begrenzt;
es gibt keine beliebige Datei-Schreibschnittstelle. Kein Upload-/Cloud-Dienst.

## API und Datenhaltung

Unter `/api/v1/capture/`:

- GET `status`, `files?path=…`, `info?path=…`, `frame.jpg?path=…&time=…`,
  `live.jpg`, `config?name=…`, `runs`, `result?id=…`, `sample?id=…&time=…`,
  `compare?a=…&b=…`.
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
