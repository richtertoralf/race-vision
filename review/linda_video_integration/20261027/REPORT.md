# Linda-Originalvideos: Integration und Bedienprüfung

Stand: 2026-10-27, implementiert und lokal getestet. Kein neuer Erkennungsansatz,
kein Qualitätsbenchmark. Keine Veröffentlichung auf GitHub beauftragt.

## Entwicklungsbasis und Entscheidung

Maßgeblich ist `/home/tori/race-vision-regions`, Branch
`feat/capture-regions-replay`, Basis `57a923f1fed16437cc7cb57307d5d646b905db3b`.
PR #62 ist offen und basiert weiterhin auf `docs/recognition-targets` (PR #58).
Die vorhandenen Issues #48/#59–#61 bleiben Bezugspunkt, wurden nicht verändert.
`/home/tori/race-vision` steht auf dem älteren `d3752a0` mit fremden lokalen
Änderungen und wurde nicht als GUI-Codebasis benutzt. Seine vorhandene `.venv`
und Modellcaches werden wiederverwendet. `race-vision-region-workbench` enthält
Entwicklungskonfiguration, Serverlog und persistente Laufdaten, keinen zweiten
GUI-Zweig. AGENTS.md, Experimentrichtlinie und bestehende Bedien-/Testnachweise
wurden vor Umsetzung gelesen.

Vorhanden: Dateiauswahl aus freigegebenen Wurzeln, JPEG-Vorschau, Polygoneditor,
Speichern/Laden, echte serielle Replay-Pipeline und Vergleich. Ergänzt wurden
native Wiedergabe/Range-Endpunkt, Navigation, Quellenfreigabe und Metadaten/
Segmentstatus. Keine neue Anwendung, Pipeline, Abhängigkeit oder Modelländerung.
Die MP4-Dauer wird als Zeitspanne behandelt; der bisherige pauschale PTS-Abzug
bleibt nur für den vorhandenen Matroska-Sonderfall. Original-PTS bleiben erhalten.

Lokal läuft die pausierte Entwicklungsinstanz auf
<http://192.168.95.144:8781/capture/>. Primäre Videoablage ist jetzt das
Linda-Verzeichnis; bisherige explizite Ablagen bleiben auswählbar. Nur diese
Entwicklungskonfiguration wurde angepasst, keine produktive Konfiguration.

## Bestand und Lesbarkeit

Originalwurzel: `/home/tori/race-vision-linda-videos/`.
37 MP4, zusammen **13.847.498.587 Bytes**. Keine Suche nach Ersatzkopien nötig.

| Gruppe | Dateien | Summe Containerdauer (min) | Verwendbare Videos |
|---|---:|---:|---:|
| start-live | 3 | 99,76 | 3 |
| course-live | 5 | 123,57 | 5 |
| finish-live | 6 | 127,04 | 6 |
| master-program | 23 | 123,32 | 20 |

Summierte Dateidauern sind keine lückenlose Veranstaltungsdauer. Unterschiedliche
Anfänge der Kameras werden nicht als Fehler behandelt. Alle Videospur-Header
nennen H.264 und 1280×720; alle Dateien enthalten AAC-Stereo. Nichtleere Spuren
haben mittlere Raten von etwa 26,99–30,01 Bildern/s. Einzelwerte, Dateinamen,
Zeitursprünge und Spurdauern stehen im Inventar. Kein Umbenennen, Zusammenfügen,
Kopieren oder Umkodieren der Originalvideos.

Drei kurze Programmsegmente besitzen lediglich einen leeren H.264-Header,
**keine Videopakete**; Ton ist vorhanden:

- `2026-10-25_10-05-51-207651.mp4` (16,960 s)
- `2026-10-25_10-06-10-194318.mp4` (18,475 s)
- `2026-10-25_10-06-30-695651.mp4` (16,576 s)

Die GUI sperrt deren Replay und kennzeichnet sie verständlich. Weitere
17 Programmsegmente haben über eine Sekunde Container-/Tonüberhang gegenüber
dem Ende der Videospur. Das wird als mögliche Bildlücke/Tonüberhang gewarnt,
nicht als abschließende Vollständigkeitsprüfung ausgegeben. Ein Bild aus jeder
der vier Gruppen wurde erfolgreich dekodiert (`readability.json`, vier JPEGs).
Eine vollständige Dekodierprüfung aller 7,89 summierten Stunden fand nicht statt.

`hashed-inventory/inventory.json` enthält vollständige ffprobe-Ausgaben,
SHA-256 aller Originaldateien und unveränderte Größe/mtime während der Prüfung.
Das ist eine lokale Identitätsprüfung, kein externer Restore-Nachweis. Der erste
Rohstand `inventory.json`/CSV bleibt ebenfalls erhalten; dort bedeutet die
Spurklassifikation nur deklarierter Header, die nachfolgende Paketprüfung steht
in `readability.json` und die aktuelle UI-Einordnung in `gui-metadata.json`.

## Durchgeführte Tests

- 59 gezielte Python-/Chromium-Regressionstests erfolgreich, siehe
  `regression-corrected.txt`: Workbench, Bereiche, Live und Monitor.
- Neue HTTP-Prüfungen: volle Antwort, HEAD, begrenzter/offener/Suffix-Range,
  416 für ungültige Bereiche, Directory-Traversal/Symlink-Sperre, unveränderte
  Originalbytes. Neue Metadatenprüfungen: Audio-only, beschädigte Datei,
  leere deklarierte Videospur und Cache-Invalidierung.
- Echte Datei `finish-live/2026-10-25_08-25-45-616480.mp4`, Position +1800 s:
  native H.264-Wiedergabe mit tatsächlich dekodierten Browserframes, Pause,
  Seek, ungefähre Bildschritte vor/zurück, Polygon zeichnen, Punkt bewegen,
  Konfiguration speichern und Überlagerung bei 1500×1050 sowie 620×950.
- Wechsel zur Streckenkamera, anschließend zum Audiosegment und zurück:
  Browserquelle freigegeben, Audio-only-Replay gesperrt, Bereiche erhalten.
- Echter A/B-Replay aus der GUI, je 2 s bei 4 Analysebildern/s. Ergebnisse und
  Vergleich geladen. Zusätzliche Prüfung wartet ausdrücklich auf das fertige
  Ergebnisbild und die Trackrechtecke (`result-overlay/`).

Erfolgreiche Gesamtabnahme: `browser-4/evidence.json`, Screenshots und Log.
Die nachträgliche Overlay-Prüfung verwendet dieselben Läufe, keine erneute
Inferenz. Dabei wurde auch die sichtbare Tracküberlagerung überprüft.

## Reale Replay-Funktionsprobe, keine Qualitätsbewertung

Referenzlauf: `eee1ebdc718b4530b9a893e8b7997737`.
Konfigurierter Lauf: `abbe040698274312966c7032c6d2a650`.
Beide verwenden identische Quellbytes, unveränderte Modelle und Analyseparameter.
Der Bereich umfasst absichtlich die rechte Vordergrundfläche der Szene;
er ist ein Funktionsnachweis, keine fachlich optimierte Ziellinienkonfiguration.

| Kennzahl | Referenz | Konfiguriert |
|---|---:|---:|
| Analysebilder | 8 | 8 |
| Personen-Tracks | 11 | 11 |
| OCR-Aufträge ausgeführt | 14 | 5 |
| Basisaufträge vermieden | 0 | 9 |
| Laufzeit (s) | 2,568 | 2,129 |
| Prozess-CPU-Zeit (s) | 13,749 | 11,085 |
| RAM inkl. Kinder, Stichprobenmaximum (MiB) | 1052,3 | 1054,9 |
| Bestätigte BIB-Meldungen | 0 | 0 |

Drei Tracks wurden innerhalb, neun außerhalb beobachtet; ein Track kann im
Verlauf zu beiden Mengen gehören. Der Unterschied in OCR-Aufträgen belegt die
Verwendung der Auswahlregeln. Keine Aussagen über richtige/verlorene BIBs,
Recall, Feldqualität oder Echtzeitkapazität: keine unabhängigen Annotationen,
kurze Funktionsprobe, Vordergrund vor allem wartende Personen. Kein Nachweis
einer RAM-Einsparung; Laufzeiten sind Einzelmessungen ohne kontrollierten
Performancevergleich. Die normalen Replay-Metriken enthalten Queue-, Stufen-
und Verzögerungsdaten; Originalberichte und frühere Versuche bleiben unverändert.

## Fehler und verworfene Ansätze

Erster Shellaufruf `python` fehlgeschlagen, korrekt ist die vorhandene `.venv`
oder `python3`. Ein Testaufruf verwendete nicht vorhandene Modulnamen
`test_live_api`/`test_live_config`: zwei Importfehler, anschließend korrekter
Aufruf mit 59 erfolgreichen Tests. Beide Protokolle bleiben erhalten.

Browserprüfungen 1–3 brachen nach den erfolgreichen GUI-Schritten bei der
Laufabnahme ab. Isolierte Ursache: die installierte Playwright-Version behandelt
bei `waitForFunction` ein async-Predicate bereits als erfolgreiches Promise.
Die Minimalprobe `async () => false` löste nach 32 ms aus, statt zu warten.
Deshalb fragte der Test zu früh fertige Manifeste ab. Explizit abgewartete
API-Abfragen auf die eindeutige Bereichs-ID und beide completed-Läufe beheben
das im Testwerkzeug. Keine Änderung der Erkennung deshalb. Alle acht realen
A/B-Läufe dieser vier Prüfungen und die fehlgeschlagenen Browsernachweise bleiben
erhalten. Eine vorherige Screenshot-Aufnahme wartete nur auf die Metriktabelle;
die separate Overlay-Prüfung ergänzt den Nachweis des fertig geladenen Bilds.

Verworfen: vollständige Videokopien, Zusammenfügen von Programmsegmenten und
serverseitiges Dauertranscoding. Native H.264-Wiedergabe wurde nachgewiesen;
eine solche zusätzliche Verarbeitung ist für diese Originale unnötig.
Keine neuen Modelle, keine automatischen Korrektheitsurteile.

## Reproduktion und Sicherungsstatus

Bedienung: [CAPTURE_REGIONS.md](../../../docs/CAPTURE_REGIONS.md).
Neue Ausgabeordner verwenden, bestehende Nachweise nicht überschreiben.

```bash
.venv/bin/python review/inventory_local_videos.py \
  /home/tori/race-vision-linda-videos /neuer/ausgabeordner --sha256
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
  .venv/bin/python -m unittest racevision.test_workbench \
  racevision.test_capture_regions racevision.test_live racevision.test_live_monitor -q
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
  node review/test_linda_video_gui.cjs http://192.168.95.144:8781 \
  /home/tori/race-vision-linda-videos /neuer/browser-ausgabeordner
```

Die GUI-Prüfung legt Konfigurationen und zwei echte Replay-Läufe an; vorher
Leerlauf sicherstellen. Keine Live-Aktivierung. Modelle und Gewichte sind die
vorhandenen RT-DETR-/docTR-Komponenten der Entwicklungsinstanz.

`code-manifest.json`, `source-snapshot.tar.gz`, `development.yml` und
`environment.txt` identifizieren den lokalen Implementierungsstand. Kleine
Replay-Rohdaten liegen zusätzlich unter `replay-runs/`; ihre ursprüngliche
Ablage bleibt `/home/tori/race-vision-region-workbench/data/workbench/runs/`.
Prüfsummen in `checksums.json` sichern die lokalen Nachweise. Keine Videos im
Quellsnapshot. Keine unabhängige externe Sicherung dieses neuen Stands;
GitHub-Veröffentlichung wurde ausdrücklich nicht beauftragt. Bekannte
Archivierungslücken aus #53 werden durch diesen lokalen Test nicht geschlossen.
