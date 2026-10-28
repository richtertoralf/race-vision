# Einheitliche Datei-/RTSP-GUI und Erfassungsabschnitte

2026-10-27. Lokale Implementierung auf `feat/capture-regions-replay`, Ausgangs-HEAD
`57a923f1fed16437cc7cb57307d5d646b905db3b` plus bereits vorhandene Linda- und
Overlay-Arbeiten. Grundlage: bestätigtes
[Konzept](../../unified_gui_review/20261027/REVIEW.md). Kein neuer Commit/Push,
keine Produktivfreigabe, keine Änderung an Erkennungsmodellen oder BIB-Regeln.

## Umsetzung

- Capture ist die gemeinsame Oberfläche; `/monitor` und `/` sind am vollständigen
  Dienst kompatible Einstiege. Vorhandenes Monitor-JS liefert Status, Ressourcen,
  Konfiguration, Historie und Export unter demselben Bild.
- `StreamSource`/`FrameReader` empfangen eine Quelle. `LatestFrame.peek()` liefert
  eine begrenzte Bildreferenz für Vorschau, während `take()` der Verarbeitung
  gehört. Dateien werden nach Medienzeit abgespielt; Originale bleiben unverändert.
- Derselbe `LiveService`, ByteTrack, CapturePolicy, MomentStore, Scheduler,
  Attributor und OCR verarbeiten interaktive Dateien und RTSP. A/B bleibt ein
  optionaler, serieller Vergleichsauftrag auf denselben Modellen.
- Erfassungspause trennt den Decoder nicht. Bereits laufende Inferenz darf noch
  zurückkehren, wird aber durch Abschnittsgenerationen von neuer Beobachtung
  ausgeschlossen. Verworfene OCR und wartende Jobs bleiben mit Grund dokumentiert.
- Fortsetzung beginnt mit neuen Tracks, Momenten und Evidenzen. `run_id` bezeichnet
  den Erfassungsabschnitt; `connection_id` die Verbindung. Modus, Quelle, Regeln
  und Konfigurationshash stehen im Run-Manifest. Benutzte Konfigurationsversionen
  werden nicht überschrieben. Speichern einer Vorlage aktiviert nichts.
- Testdaten bleiben aus öffentlichen Runs/Tracks/BIBs/Ereignissen/Lookup und
  externem Monitorbild ausgeschlossen. Die Bedieneransicht liest ausdrücklich
  getrennte Diagnoseendpunkte. Das ersetzt keine API-Authentisierung.
- Die GUI zeigt Analysebild und dazugehörige Boxen gemeinsam mit Bildrückstand.
  Während Erfassungspause zeigt sie neueste Decoderbilder ohne alte Boxen.
  Historische A/B-Daten werden nicht mit den interaktiven Tracks vermischt.
- Quellen haben getrennte Vorlagen. Medienpause und Seek sind unabhängig von
  Erfassungspause. Seek beginnt eine neue Evidenzphase; ursprüngliche PTS und
  relative Dateiposition bleiben getrennt.

## Automatisierte Nachweise

**79 Tests bestanden**, einschließlich Chromium (51,427 s), siehe
`acceptance-tests.txt`. Zehn gezielte Grenzfallprüfungen bestanden zusätzlich
(17,990 s; `boundary-final.txt`). Nach einer abschließenden Begrenzung der
Dateinavigation auf gültige Positionen wurden beide GUI-Suiten erneut geprüft
(`browser-final.txt`).

Reproduktionsaufruf (vorhandene Umgebung, keine neue Installation):

```sh
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
.venv/bin/python -m unittest racevision.test_live racevision.test_live_monitor \
  racevision.test_workbench racevision.test_unified_session \
  racevision.test_capture_regions racevision.test_moments -q
```

Die Tests verwenden echten FFmpeg-Dateidecoder, echte Tracking-/BIB-Komponenten
und deterministische Detektor-/OCR-Eingaben. Die Chromium-Nachweise prüfen
sichtbare BIB `7`, Trackbox, aktive Bearbeitungssperre, fortlaufende Pausenvorschau,
Polygonänderung, neue Abschnittsidentität, Dateisprung, Testfilter, URL-Einstiege
und schmale Browserfenster. Frühere Monitor- und A/B-Regressionen bleiben erhalten.
Weitere Grenzfälle: verspätete OCR nach Pause, ungültige Regeln, Quellenwechsel,
Medienpause, Dateiende ohne Wiederholung, versetzte Original-PTS und unveränderte
Konfigurationsversion bei Wiederverwendung. Protokolle `*tests*.txt` und
`regression*.txt` enthalten auch fehlgeschlagene Zwischenstände.

## Echte Bilddaten und RTSP-Transport

Unveränderte Linda-Zielaufnahme:
`/home/tori/race-vision-linda-videos/finish-live/2026-10-25_08-25-45-616480.mp4`,
1.861.355.624 Bytes, SHA-256
`7192c88f0c54fcc0d74159c05b72d00338414bcbd3de2e2175353d73739dcbf9`.
Prüfsumme stimmt mit dem früheren Inventar überein: `source-verification.json`.
Keine Videokopie, kein Zusammenfügen, keine Umkodierung.

Ein isolierter Dienst auf `127.0.0.1:8782` verwendete vorhandenes RT-DETRv2 R18
und FastDoctrSpotter auf CPU mit zwei Threads und maximal vier Analysebildern/s.
Konfiguration: `isolated.yml`. Zusätzlich vorhandenes MediaMTX-Binary mit separatem
Port `18554`, `mediamtx.yml`; `publisher-command.json` dokumentiert die zeitgetreue
FFmpeg-Streamcopy ab +1800 s. Der vorhandene MediaMTX und Produktivdienst wurden
nicht geändert. **Keine aktuell sendende physische Kamera verfügbar**: Dies ist
realer RTSP-Transport aus einer Originalaufnahme, kein neuer Feldtest.

```sh
PLAYWRIGHT_MODULE=/home/tori/.local/share/race-vision-browser/node_modules/@playwright/test \
node review/test_unified_real.cjs http://127.0.0.1:8782 /neuer/nachweisordner
```

`real-3/evidence.json` und sechs Screenshots belegen:

| Prüfung | Originaldatei | RTSP mit Originalbildern |
|---|---|---|
| Automatische Boxen/Track-IDs ohne A/B | 10 Labels im geprüften Bild | 1 Label im späteren Bild |
| Pause: Medienzeit läuft, Analysezähler bleibt stehen | bestanden | bestanden |
| Pause/Fortsetzen behält Verbindungs-ID | bestanden | bestanden |
| Fortsetzen: neuer Run und neuer Regelhash | bestanden | bestanden |
| Boxen erscheinen automatisch nach Fortsetzen | bestanden | bestanden |
| Test-Tracks/Ereignisse nicht in Consumer-Abfragen | bestanden | bestanden |

Die abschließende Wiederholung mit dem aktuellen Backend ist unter
`real-final/evidence.json` und `real-final/*.png` erhalten: ebenfalls vollständig
erfolgreich, 11 Personenlabels im Datei-Bild und 10 im RTSP-Bild. Diese Zahlen
beziehen sich auf unterschiedliche Bildmomente.

Bilder wurden zusätzlich visuell geprüft. **Keine echte BIB-Lesung in diesen
kurzen Testabschnitten**; sichtbare BIB-Texte sind separat im deterministischen
Browsertest nachgewiesen. Die Personenanzahlen sind keine Qualitätsquote.

Momentaufnahmen in `real-3` (nicht der gesamten Tests): Prozess-RSS ca. 833 MiB (Datei) bzw. 872 MiB
(RTSP), Prozess-CPU 93 % bzw. 9 % bei 100 % pro Kern. Diese kurzzeitigen Werte
beinhalten unterschiedliche Arbeitsphasen; sie sind **kein vergleichbarer
Performancebenchmark**, keine Kapazitätszusage und enthalten keine Decoder-
Kindprozesse. Screenshots zeigen etwa 0,6–0,7 s Bildrückstand in den geprüften
Momenten. Keine Aussage zu dauerhaft erreichbarer Vorschau- oder OCR-Frequenz.

## Fehler, verworfene Ansätze und Grenzen

- Kein Browserdecoder parallel zur interaktiven Analyse: während aktiver
  Erfassung stammen Bild und Boxen vom vorhandenen Serverdecoder/Analysepfad.
  Native Dateiwiedergabe bleibt für bloße Vorschau und gespeicherte A/B-Ergebnisse.
- `real-1`: alter Decoder-Slot konnte während Quellenwechsel ein Bild der
  vorherigen Quelle anbieten; behoben durch Sperre alter/geschlossener Slots und
  automatische Aufnahme einer noch verbindenden Quelle in die GUI.
- `real-2`: Test begann vor HTTP-Bereitschaft (`ECONNREFUSED`), kein Modellfehler;
  Bereitschaft wird nun ausdrücklich abgewartet. `real-3` bestanden.
- MediaMTX-Erststart kollidierte wegen standardmäßig aktivem MoQ auf Port 8892.
  MoQ im isolierten Versuch ausgeschaltet, fremder Dienst unangetastet.
- Browser-Polygonprüfungen mussten auf das dekodierte Bild warten und es vor
  Koordinatenklicks ins Fenster scrollen. Fehlerprotokolle bleiben erhalten.
- Dateiende-Test wartete zunächst mit numerischem Vergleich auf `None` während
  Seek. Test korrigiert; zwischenzeitlich fehlende Medienzeit ist gültiger Zustand.
- Keine neue Modellpipeline, kein zusätzliches Framework, keine Datenbank.
  Bestehende OCR-/Zuordnungsfehler bleiben fachlich unverändert.
- Vorschau benötigt Decoderleistung und JPEG/HTTP-Bandbreite. Browser polling ist
  begrenzt und nicht als Vollbildraten-Streaming gedacht. Quellenfehler dürfen
  die Vorschau unterbrechen; Erfassungspause allein tut das nicht.
- Kein langfristiger Ausfall-/Lasttest und kein physischer Kameraschwenk im Feld.
  Die Tests belegen den Bedien- und Identitätsvertrag, keine Erkennungsverbesserung.

## Sicherung und Wiederherstellung

`before-source.tar.gz` erhält den Stand vor dieser Erweiterung.
`source-snapshot.tar.gz` und `source-manifest.json` identifizieren den lokalen
Implementierungsstand. Run-Manifeste, Rohereignisse, Jobs, OCR-Versuche und
Telemetrie stehen unter `isolated-data/runs/`; `artifacts.sha256` prüft die
abgelegten Nachweise. Vorhandene Originaldatei, Modelle und Python-Umgebung
bleiben externe Voraussetzungen, referenziert in `environment.json`.

Alle neuen Nachweise sind **lokal gesichert**, noch nicht auf GitHub oder extern
wiederhergestellt. Das entspricht der aktuellen Anweisung ohne gesonderten
Veröffentlichungsauftrag. Frühere Berichte, Experimente und Originalvideos
wurden nicht gelöscht oder verändert. Das lokale Live-Arbeitsprotokoll ist
zusätzlich vorhanden und ersetzt diese reproduzierbaren Nachweise nicht.

## Bereitstellung und Abschluss

Nur der Entwicklungsdienst auf Port **8781** wurde nach erfolgreichen Tests und
Idle-Prüfung neu gestartet, weiterhin mit `--paused`. Konfigurationsdatei,
gespeicherte aktive Bereiche und alle zehn bisherigen A/B-Laufverzeichnisse
blieben erhalten (`development-before.json`, `development-activation.json`).
Produktivprozess auf Port **8780** blieb mit unverändertem Startzeitpunkt aktiv.

Abnahme über `http://192.168.95.144:8781`: gemeinsame Einstiege, Diagnoseanzeige,
Auswahl und echte Standbildvorschau der Linda-Zielkamera im Browser erfolgreich,
keine aktive Erfassung gestartet, keine gespeicherte Konfiguration verändert
(`development-browser.json`, `development-browser.txt`, Screenshot).
Isolierter Prüfdienst, Test-MediaMTX und Publisher anschließend beendet
(`test-cleanup.json`). Die Entwicklungs-GUI bleibt ohne automatische
Produktivaktivierung für die manuelle Quellauswahl bereit.
