# Bisherige Bewertungen und Untersuchungen

Aus der README übernommene, datierte Zusammenfassungen früherer Versionen,
Bewertungen und Untersuchungen. Sie gelten für ihren jeweiligen Zeitpunkt;
die aktuelle Gesamtbewertung steht in [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md).

## Versionsstände

**Weiterentwicklung nach Linda (29.10.2026):** Die gemeinsame GUI unter
`/monitor` verarbeitet Live- und Dateiquellen mit Erfassungsbereichen, Pause/
Fortsetzung und BIB-Filtern. Technischer Abschluss ist keine Qualitätsfreigabe.
Einstieg für Folgearbeiten: [Entwicklungsstand und nächste Schritte](ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme),
[manuelle Befunde](LINDA_MANUELLE_BESTANDSAUFNAHME_20261029.md),
[Tests und Schutz laufender Dienste](DEVELOPMENT.md#bestehende-entwicklungs--und-produktivdienste).
[Neuer Linux-Rechner: konkrete Einrichtung](DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg).
Kleine Stabilisierungsschritte, keine neue Pipeline.

**0.1.4 – Live-Monitor und Betriebsstatus:** Der vorhandene Livedienst bietet
unter `/monitor` eine kompakte Browseransicht mit analysiertem Bild,
BIB-Historie und nachvollziehbaren Korrekturen, Auslastung und wirksamer
Streamkonfiguration. `race-vision --status` zeigt Dienstzustand und geprüfte
Browser-URLs über die passenden LAN-/VPN-Adressen. Der Monitor ist bereits
beim Modellstart und ohne Videoquelle erreichbar; Wiederanlauf und die
Erinnerung an den manuellen Autostart-Schritt sind getestet. Keine Änderung
der Erkennungsmodelle oder der fachlichen BIB-Regeln.
Einrichtung und Grenzen: [Livebetrieb](LIVE.md#browseransicht-am-livedienst)
und [Betriebsstatus](INSTALLATION.md#status-auf-einem-headless-server).

**0.1.3 Field Baseline:** freigegeben für betreute Live-Beobachtung,
Monitoring, Datensammlung, API-Konsum und spätere Auswertung. Der normale
Livepfad verwendet jetzt den schnellen V7-basierten Leser; Tracking,
CapturePolicy, Scheduler und v3 bleiben unverändert. `plausible` ist technische
Aggregation, **keine Wahrheitsgarantie**. Keine Freigabe für ungeprüfte
Teilnehmeridentität, Ergebnisentscheidung oder automatische Korrektur von
Zeitnehmerdaten. Der belegte kurzzeitige Fehler 107 → 507 bleibt bewusst
akzeptiert und dokumentiert: [Field Baseline 0.1.3](FIELD_BASELINE_0_1_3.md).

## Historische Bewertung vom 2026-10-06

**Technisch tragfähiger CPU-Livebetrieb, Qualität noch nicht ausreichend
für verlässliche automatische Nummernausgabe.** Im lokalen Livetest v2
liefen Detektion und schneller V7-Leser auf dem Lenovo M75q Gen 5 gemeinsam
mit rund 4,1 Analysebildern/s. Zielzone und begrenztes Lesefenster verhindern
den früheren Dauerstau. Falsche Teillesungen und ausgelassene brauchbare
Bilder an der Linie bleiben die wichtigsten offenen Probleme.

Die drei ausgewerteten Wiederholungszyklen liefern bis Trackende +15 s
34/46, 30/46 und 37/46 richtige Nummern. Das sind 46 eindeutig annotierte,
dreistellige Nummern auf derselben Videoquelle, kein globaler Qualitätswert.
Nicht sichtbare BIB zählen nicht als fehlgeschlagene Erkennung.
`plausible` bestätigt eine Modellregel, nicht die Richtigkeit der Nummer.
Details, falsche Ausgaben und Grenzen: [Livetest v2](LIVE_TEST_V2.md).

**Arbeitsabschluss 2026-10-06:** Auch der anschließende
[Skilanglauf-Leibchenversuch](SKI_START_TEST_V1.md) ist beendet und
archiviert. Wegen Sprüngen und Standbildern wird dessen Material ausschließlich
für OCR-Einzelbildbefunde verwendet, nicht zur Bewertung von Tracks oder
Zuordnung. Werbung, unvollständige Textregionen und falsche Ziffern bleiben
relevante Befunde; die getesteten Auswahlregeln sind keine Produktionslösung.

**Biathlonversuch abgeschlossen, 2026-10-07:** Der
[Programmstream](BIATHLON_LIVE_V1.md) wurde 3:30 h auf dieser CPU geprüft.
Die [vollständige Forensik, Abschnitt K](BIATHLON_FORENSIK_P2_20261006.md)
trennt Start-Überlastung, Schießstand-Detektion/Relevanz und Zielverluste vor OCR.
10.254 technische Tracks und 93 jemals plausible Tracks sind kein Athleten-Recall;
Helfer-Fehlalarme und unreine Identitäten sind belegt. Menschliche Referenz fehlt.
Alle OCR-Eingaben und Laufdaten sind inventarisiert; die native Kopie endet
etwa 16½ min vor Run-Ende. [Sicherungs-/Speicherplan](SPEICHERPLAN_20261007.md).
Keine neue Engineänderung oder weiterer Test aus dieser Analyse. Auf Basis
des bisherigen Skilanglaufvideos werden keine weiteren Verbesserungen vorgenommen.
Alle Testprozesse dieses Skilanglaufversuchs sind beendet. Review-Werkzeuge
und bisherige Untersuchungen bleiben verfügbar; Varianten unter `review/`
sind Versuchswerkzeuge, kein Release. Installierter Dienst unverändert,
Hardwaretausch kein Bestandteil der Lösung.

Die [Gesamtbewertung mit Untersuchungsregister](ENTWICKLUNGSSTAND.md)
ordnet sämtliche bisherigen Studien, Messmodi, Zwischenstände, Archive und
offenen Nachweise ein. Frühere Offline- und simulierte Ergebnisse bleiben
als historische Befunde erhalten; sie sind keine direkten Live-Vergleiche.

## Implementierung und historische Untersuchungen

- **Offline-Analyse** eines Videos: Detektion, Tracking, Lifecycle, Rollen,
  Ausgabe von Beobachtungen und Track-Zusammenfassungen als JSONL,
  Debugvideo.
- **M3-Kandidatenauswahl** mit Export unskalierter Crops aus den
  Originalbildern.
- **Review-Anwendung** zum Sichten von Videos und Tracks, für menschliche
  Track-Urteile, zur BIB-Box-Annotation (`/annotate`) und für
  Holdout-Reviews.
- **BIB-Datensatz:** Für die Entwicklung der BIB-Lokalisierung steht ein
  vollständig annotierter und validierter BIB-Box-Datensatz mit
  reproduzierbarem Train/Validation/Test-Split und COCO-Export zur Verfügung.
- **Erster BIB-Localizer** (`feasibility_v1`) als Machbarkeitsnachweis,
  evaluiert auf dem Testsplit und auf einem Holdout mit neuen Quellen.
- **End-to-End-Lauf** über eine ganze Crosslauf-Szene (57,5 min): Von 81
  Zieleinläufen mit lesbarer Startnummer haben 65 am Ende eine plausible
  Track-Nummer, ohne plausible falsche Nummer; bekannt im Median 4 s nach der
  Ziellinie ([docs/E2E_CROSSLAUF_V1.md](E2E_CROSSLAUF_V1.md)).
  Gezieltes rückwirkendes Nachfassen hebt das im Offline-Code-Pfad (mit einem als
  4-mal schneller angenommenen Leser) auf 73 richtige bei 2 falschen
  ([docs/DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md),
  [docs/BIB_EVIDENCE.md](BIB_EVIDENCE.md#umsetzung-offline-code-pfad)).
  Ansicht der Läufe damals in der Review-Anwendung unter `/e2e` (Ansicht mit [#86](https://github.com/richtertoralf/race-vision/issues/86) entfernt, zuletzt in `6d12ef9`).
- **Live Pipeline v1:** eine RTSP-Quelle dauerhaft, REST-API mit
  Ereignis-Cursor und Time Machine, Telemetrie, Monitoring-Stream nach
  MediaMTX, Installation als Dienst (`install.sh`, `race-vision --upgrade`).
  Erster Livebetrieb mit einem eingespielten Crosslauf-Stream: funktioniert
  Ende-zu-Ende, auf der Entwicklungs-CPU aber nur rund 1 analysiertes Bild/s
  (Detektion und docTR teilen sich die Kerne) und ein Leserückstand bis
  160 s; live 21 statt offline 41 erkannte Zieleinläufe im selben Abschnitt,
  bei gleichmäßigen 2 Hz wären es 37 ([docs/LIVE_TEST_V1.md](LIVE_TEST_V1.md)).
- **E1 (vorab festgelegter Test, 2026-10-02):** Ein schnellerer docTR-Leser
  mit strengerer Bestätigung (V7 + `exact2`) bestätigt live-skaliert 27 von 75
  lesbaren Personen rechtzeitig (0.1.2: 1), aber 4 Personen falsch (0.1.2: 1).
  Ergebnis: verworfen; der Livedienst bleibt bei 0.1.2
  ([docs/E1_V1.md](E1_V1.md)).
- **Zielhardware:** Lenovo ThinkCentre M75q Gen 5 (AMD Ryzen 5 8500GE,
  CPU-Inferenz; vorhandene Radeon-iGPU wird nicht genutzt); der Dienst ist
  dort installiert, E1 lief dort. Ältere Messungen
  (u. a. Livetest v1) stammen von einer Entwicklungs-VM.
- **Nach E1 noch offen gewesen:** gemeinsamer Echtzeitnachweis des schnellen
  Lesers und der Detektion auf der Zielhardware. Livetest v2 hat diesen
  technischen Nachweis erbracht; echte Kamera, geringe Fehlerrate und
  Generalisierung sind weiterhin offen. Die damaligen Folgefragen bleiben
  in [docs/E1_V1.md](E1_V1.md#offen) dokumentiert.
- **Lokaler Livetest v2 (2026-10-05, Branch `test/live-v2`):** Detektion und
  V7 liefen auf der Ziel-CPU gemeinsam mit rund 4,1 Analysebildern/s.
  Zielzone und begrenztes Lesefenster machen die Verarbeitung technisch
  tragfähig; die aktuelle Bestätigung liefert in der eingefrorenen Stichprobe
  noch zu viele falsche plausible Nummern. Kein Produktionsnachweis und kein
  vollständiger Vergleich gegen unverändertes 0.1.2
  ([docs/LIVE_TEST_V2.md](LIVE_TEST_V2.md)).

Startlistenabgleich, Integration in Produktionssysteme.
