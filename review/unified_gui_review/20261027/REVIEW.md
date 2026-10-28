# Einheitliche GUI: Konsistenzprüfung und kleines Umsetzungskonzept

2026-10-27. **Vorschlag, nicht implementiert und keine Produktivfreigabe.**
Geprüft am lokalen GUI-Zweig `feat/capture-regions-replay`, HEAD `57a923f`
plus Linda-Integration und Overlay-Korrektur. Keine neue Inferenz, kein Neustart,
keine Änderung des laufenden Betreiber-Replays oder seiner Konfiguration.

## Urteil

Die gemeinsame Bedienung ist fachlich konsistent und auf der vorhandenen
Anwendung aufbaubar. „Gleichwertige Quellen“ sollte gleiche Fachregeln und
Bediensemantik bedeuten, nicht identischen Transport oder identische Zeitsteuerung.
Die neue Pause ist eine funktionale Erweiterung der Verarbeitung, kein bloßes
Zusammenführen zweier HTML-Seiten. Folgende Präzisierungen sind erforderlich.

## 1. Mediensteuerung und Erfassung getrennt benennen

| Bedienzustand | Bildempfang / Vorschau | Neue KI-Arbeit | Neue Beobachtungsfreigabe |
|---|---|---|---|
| Erfassen, Produktivmodus | läuft | aktiv | nur freigegebener Produktivlauf |
| Erfassen, Testmodus | läuft | aktiv | keine Produktivfreigabe |
| Erfassung pausiert / Regeln bearbeiten | läuft | keine neuen Detektions-, Tracking- oder OCR-Aufträge | gesperrt |
| Lokale Videowiedergabe pausiert | Standbild bewusst angehalten | keine wiederholte Analyse desselben Bildmoments; vorhandene Aufträge gemäß Laufzustand | bestimmt durch Erfassungs-/Betriebsmodus |

„Erfassung pausieren“ darf niemals heimlich „Video pausieren“ bedeuten. Umgekehrt
ist Play/Pause des Dateiplayers keine implizite Freigabe produktiver Beobachtungen.
Während einer vollständigen KI-Pause fehlen aktuelle Personen-/BIB-Overlays.
Alte Boxen müssen ausgeblendet oder ausdrücklich historisch auf einem Standbild
gezeigt werden; sie dürfen nicht auf das weiterlaufende Bild gelegt werden.
Die Kontrolle der Erkennung bei der Einrichtung erfolgt im Testmodus vor/nach
der Bearbeitungspause. Eine gleichzeitig pausierte und weiterarbeitende KI
wäre ein Widerspruch.

## 2. Pause benötigt eine definierte Grenze für laufende OCR

Keine neuen Aufträge ab Annahme der Pause. Ein bereits gestarteter Modellaufruf
muss technisch eventuell noch zurückkehren; sein Ergebnis darf nach bestätigter
Pause keine neue BIB-Meldung veröffentlichen. Noch offene Arbeit wird mit Grund
archiviert/abgeschlossen, nicht in die nächste Erfassungsphase übernommen.
Pause wird serverseitig bestätigt. Bereits an Consumer ausgelieferte frühere
Beobachtungen können damit nicht rückwirkend zurückgerufen werden.

Pause ist eine dokumentierte Erfassungslücke, kein Erkennungsversagen und keine
unbegrenzte Bildwarteschlange. Im Livebetrieb verstrichene Bilder werden ohne
separat vorhandene Aufzeichnung nicht nachträglich ausgewertet. Bei Dateien
kann der Bediener den Abschnitt später in einem neuen Test wiederholen.

## 3. Neue Erfassungsphase bei Fortsetzung, Verbindung darf bleiben

Fortsetzen validiert die bearbeiteten Regeln, friert ihre Version ein und beginnt
mit leeren Tracks, Momenten, Scheduler- und BIB-Evidenzen. Geometrie-/Richtungs-
historien ebenfalls zurücksetzen. Alte Ergebnisse bleiben unter ihrer bisherigen
Identität und Konfiguration erhalten. Bei ungültigem Polygon bleibt die Erfassung
pausiert; das Bild läuft weiter.

Empfohlen: bestehende `run_id` bezeichnet künftig einen **Erfassungsabschnitt**,
nicht zwingend eine neue RTSP-Verbindung. Gleiche Verbindung kann mehrere Runs
tragen; `(run_id, track_id)` bleibt eindeutig. Das ist eine ausdrücklich zu
dokumentierende Änderung des bisherigen API-Vertrags (der Run derzeit mit einer
Verbindung gleichsetzt), kein stilles Zurücksetzen von Tracknummern im selben Run.
Roh-PTS und Quellidentität bleiben nachvollziehbar. Quellewechsel, Dateisprung
während aktiver Erfassung und Wechsel Test/Produktiv beginnen ebenso eine neue
Phase; ein Sprung in der bloßen Ergebnisansicht tut das nicht.

## 4. Testmodus muss Ausgaben tatsächlich trennen

Ein GUI-Hinweis „Test“ genügt nicht. Test- und Produktivläufe bekommen unveränderliche
Betriebsmodi. Die GUI darf beide getrennt betrachten; produktive Consumer dürfen
Testbeobachtungen weder aktuell noch später über Historie/Lookup abrufen.
Dies betrifft nicht nur `/bibs`, sondern auch BIB-Felder in `/tracks`, Ereignisse
und gegebenenfalls extern publizierte Monitorvideos. Ein Wechsel in Produktiv
veröffentlicht keine früheren Testdaten nachträglich.

Bestehender Offline-Replay ist bereits getrennt von `LiveState`. Liveanalyse hat
aber derzeit keine entsprechende Produktivfreigabe: die Consumer pollen die
allgemeinen Zustands-/Ereignisendpunkte. Die Ausgangssituation muss vor einer
Umsetzung berücksichtigt werden. Keine neue Datenbank nötig; vorhandene Runs,
Manifeste und Endpunkte gezielt um Laufmodus/Publikationsgrenzen ergänzen.

## 5. Dateien und optionaler A/B-Vergleich

Im derzeitigen Code sind Browserwiedergabe und serverseitiger Offline-FrameReader
unabhängige Uhren. Einfach dieselben Knöpfe darüberzulegen würde die gewünschte
Semantik nicht herstellen. Für interaktiven Dateibetrieb müssen Erfassungsposition,
Bildzeit und Laufkonfiguration eindeutig zusammengehören. Während der Erfassungspause
läuft die Dateivorschau weiter; Fortsetzung beginnt am dann gewählten Medienzeitpunkt.
Keine Übernahme von Trackevidenz über Sprünge oder Kamerakonfigurationswechsel.

A/B bleibt ein klar bezeichneter **Vergleichsauftrag**: eingefrorener Abschnitt,
identische Quelldaten, A ohne Bereichsbeschränkung und B mit eingefrorenen Regeln,
serielle Nutzung derselben vorhandenen Modelle/Komponenten. Polygonänderungen
während dieses Auftrags dürfen ihn nicht nachträglich verändern. Beim Fortsetzen
mit anderen Regeln entsteht ein neuer Abschnitt/Auftrag; keine Vermischung der
Konfigurationen in einem vermeintlich vergleichbaren A/B-Paar. UI darf diesen
Unterschied zeigen, ohne separate Anwendung oder zweite Inferenz zu bauen.

## 6. Konfiguration je Quelle

Benannte Geometrievorlagen bestehen bereits, aber ohne feste Quellenbindung und
mit überschreibbaren Namen. Aktive/benutzte Run-Manifeste enthalten Snapshots.
Empfohlen: Vorlagen einer stabilen Quell-ID zuordnen; Dateien über tatsächlichen
Pfad/Identität zuordnen, Wiederverwendung einer Kamera-Vorlage ausdrücklich anbieten.
Nicht automatisch eine Geometrie auf eine andere Kameraperspektive übertragen.

Drei Zustände sichtbar unterscheiden: gespeicherte Vorlage, bearbeiteter Entwurf,
im aktuellen Run wirksamer Snapshot. Speichern allein aktiviert nichts.
„Erfassung fortsetzen“ ist die explizite Übernahme des Entwurfs für den neuen
Erfassungsabschnitt. Das gemeinsame Verhalten gilt auch ohne Regeländerung.

## Kleinstes plausibles Konzept

Capture bleibt die gemeinsame Hauptseite. Bestehende Status-/Ressourcenanzeigen,
Konfigurationsanzeige, BIB-Historie, Navigation und Export aus dem Monitor werden
in dieselbe Oberfläche übernommen; bestehende Backend-/Darstellungsfunktionen
weiterverwenden. Beide JS-Dateien besitzen derzeit globale DOM-IDs wie `frame`/
`metrics`; unverändert beide Skripte einzubinden reicht deshalb nicht.

Oben: Quelle, Test/Produktiv, Erfassung starten/pausieren/fortsetzen und klarer
Zustand. Mitte: ein Videobild mit Overlay und bestehendem Bereichseditor. Darunter:
Historie/Diagnose; bei Dateien zusätzlich Mediensteuerung und Vergleichsauftrag.
`/monitor` und `/capture/` können als kompatible Einstiege/Ansichten derselben
Oberfläche bestehen bleiben, ohne Funktionen oder alte Links zu verlieren.

Decoder/Quellverbindung von der Erfassungslaufzeit entkoppeln, vorhandene Objekte
weiterverwenden. Browser-Vorschau aus aktuellen dekodierten Frames auch bei
pausierter KI beliefern; keine zweite Modellpipeline. `LatestFrame.take()` ist
derzeit konsumierend: zwei konkurrierende Leser für Vorschau und Analyse wären
falsch. Eine begrenzte aktuelle Bildreferenz/-kopie am vorhandenen Decoder ist
möglich. Vorhandenes JPEG/HTTP verwenden, Vorschauaktualisierung und Kosten messen;
keine unbewiesene Zusage einer bestimmten Live-Vorschau-fps.

Die Vorschau darf nicht allein vom optionalen RTSP-Monitorpublisher oder einem
Analysedurchlauf abhängen. Quellenfehler bleiben als technische Ausnahme möglich;
die Pause selbst darf keinen Reconnect auslösen.

## Konkrete Codebefunde

- `racevision/workbench.py`, `post('pause')`/`post('activate')`: schließen
  `service.slot`; aktuelle Pause trennt Quelle, keine Bearbeitungspause.
- `racevision/live.py`, `_source_loop`: pausiert vor Quellenverbindung;
  `run_once`: erzeugt Pipeline/Flow/RunFiles pro Verbindung.
- `live.py`: `raw_frame` und Monitorbilder werden aus dem Analysepfad gefüttert;
  `_worker` übernimmt auch nach Beginn eines Modellaufrufs dessen Resultat.
- `racevision/stream.py`: separater Decoderthread und LatestFrame vorhanden;
  fachlicher Run/Quellkontext derzeit an Verbindung gekoppelt.
- `workbench.py`, `_run`: vorhandene Komponenten, eigener sequenzieller
  Offline-Zeitfortschritt; keine interaktive Bearbeitungspause vorhanden.
- `racevision/live_api.py`: Consumer lesen `LiveState`, keine Testmodus-Sperre.
- `docs/API.md`: Run-/Track-/Zeitvertrag muss bei der Erweiterung nachgeführt werden.
- `static/monitor.js` und `capture.js`: vorhandene Anzeigen, zwei eigenständige
  DOM-Bindungen; Bild/Overlays nicht blind gleichzeitig auf denselben Frame legen.

## Abnahme vor Einsatz

1. Livebild-Zeit läuft während Erfassungspause weiter; keine neue Detektion/OCR/
   Consumer-BIB, kein durch Pause verursachter RTSP-Reconnect.
2. Verzögerte OCR nach Pause kann keine neue Beobachtung freigeben; kein alter
   Track-/BIB-Zustand nach Fortsetzung, richtige Regelversion im neuen Run.
3. Testdaten bleiben aus sämtlichen Produktivansichten ausgeschlossen; Test→
   Produktiv gibt keine Historie nachträglich frei.
4. Lokale Datei: Medienpause, Erfassungspause, Seek und Ende getrennt geprüft;
   Bild-/Analysezeit und Snapshot konsistent, A/B reproduzierbar.
5. Quellen-/Moduswechsel, ungültige Konfiguration und Verbindungsfehler geprüft;
   keine falsche historische Overlayzuordnung.
6. Bisherige GUI-/API-/Monitor-/Replay-Tests erhalten, Quellen- und Dateibetrieb
   zusätzlich nachgewiesen. Speicher/Queue begrenzt, Vorschau ohne zweite Inferenz.

Fazit: Ziel beibehalten, die obigen Semantiken vor Umsetzung als überprüfbaren
Vertrag festhalten. Insbesondere Run-Lebenszyklus und Consumer-Freigabe sind
mehr als eine Layoutänderung. Keine neue Architekturplattform erforderlich.
