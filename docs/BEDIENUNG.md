# Race Vision bedienen

Kurzanleitung für Administrator und Bediener. Ausführlich:
[Installation und Betrieb](INSTALLATION.md), [Monitor](CAPTURE_REGIONS.md),
[Feldtest Mittweida](FELDTEST_MITTWEIDA_20261107.md).

Race Vision analysiert **eine** Kameraquelle und zeigt Personen und gelesene
Startnummern im Browser. Es zeichnet **kein Video auf** und steuert weder
Kamera noch MediaMTX. Eine als „plausibel“ gemeldete Nummer ist ein
Modellergebnis, kein Nachweis der Identität.

## Ersteinrichtung (Administrator)

1. Installieren auf dem Race-Vision-Rechner (Ubuntu, Python 3.14):

   ```bash
   GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/richtertoralf/race-vision.git
   cd race-vision && sudo ./install.sh
   ```

2. Kameraprofil eintragen in `/etc/race-vision/race-vision.yml`. Ein Profil
   nennt die RTSP-Quelle und das Monitoring-Ziel, zum Beispiel:

   ```yaml
   profile: finish
   profiles:
     finish:
       source_url: rtsp://127.0.0.1:8554/finish-live
   monitoring:
     enabled: false        # Monitoring-Stream kostet CPU; der Browser genügt
   ```

   Profile wählen nur die Quelle. Erfassungsbereich und Laufrichtung gehören
   zur Kameraaufstellung und werden im Monitor gesetzt, nicht in der Datei.
3. Prüfen und Dienst dauerhaft starten:

   ```bash
   sudo race-vision check
   sudo systemctl enable --now race-vision
   race-vision --status
   ```

   Der Status zeigt Dienst, Autostart, Quelle und die Browseradressen im
   LAN oder VPN. Nach jeder Änderung an der Datei:
   `sudo race-vision check && sudo systemctl restart race-vision`.
4. Netz: Der Dienst lauscht ohne Anmeldung auf TCP 8780. Nur im
   vertrauenswürdigen Netz oder VPN erreichbar machen; sonst `api.listen`
   auf `127.0.0.1` setzen.

## Rohvideo aufzeichnen (Administrator)

Für einen späteren Vergleich muss das Quellvideo getrennt aufgezeichnet
werden. Race Vision macht das nicht. Zwei Wege: MediaMTX `record` auf dem
Quellpfad oder ein eigener Mitschnitt:

```bash
ffmpeg -rtsp_transport tcp -i rtsp://127.0.0.1:8554/finish-live -c copy \
  -f segment -segment_time 600 mittweida_%03d.mkv
```

Startzeit und Zeitbasis des Videos notieren.

## Am Wettkampftag (Bediener)

Browser öffnen: `http://<Race-Vision-Rechner>:8780/monitor`. Links wird von
oben nach unten eingerichtet, rechts erscheinen die Beobachtungen.

### Quelle öffnen und einrichten

1. **Videoquelle:** „RTSP-Kamera“ wählen, Feld leer lassen (konfigurierte
   Kamera aus dem Profil), **Quelle öffnen**. Das Standbild zeigt, ob
   Ausschnitt und Höhe stimmen; Startnummern müssen frontal lesbar sein.
2. **Erfassungsbereich (optional):** **Polygon zeichnen**, Punkte über die
   Zielgerade vor der Linie setzen, **Polygon abschließen**. Ohne Polygon
   gilt das ganze Bild.
3. **Bewegungsrichtung (optional):** Richtungsprüfung verwenden und den
   blauen Pfeil in Laufrichtung ziehen. Die Toleranz von ±60° bezieht sich
   auf diesen Pfeil.
4. **Betriebsmodus:** **Test – keine API-Ausgabe**, solange kein anderes
   System die Daten abruft. **Live/Produktiv – API-Freigabe** nur bewusst
   wählen; dann sind neue Beobachtungen über die API abrufbar.
5. **Erfassung starten.** Die Kopfzeile zeigt den Modus, Boxen und Nummern
   erscheinen im Bild. Die Zeile unter dem Bild nennt den Abschnitt
   (Run-ID); für das Protokoll notieren.

Jede neu geöffnete Quelle beginnt neutral: ganzes Bild, alle Richtungen.
Alte Vorlagen werden nie automatisch geladen.

### Beobachten

- Im Bild: gelbe Box vorläufig, blaue Box bestätigt verfolgt; Nummer groß
  mit **✓** für plausibel, **?** für vorläufig.
- Rechts **Aktuelle BIBs**, Filter **Erkannt** (Standard), **Plausibel**,
  **Alle**; „Nur relevante Personen“ blendet Beobachtungen außerhalb des
  Bereichs aus.
- Unter dem Bild: Analysebilder pro Sekunde, Rückstand, wartende
  OCR-Aufträge, CPU und RAM. Wachsender Rückstand heißt Überlast.
- **BIB am Original prüfen:** Nummer rechts anklicken; der Dialog zeigt die
  OCR-Lesungen mit Bildzeit und Score.

### Bereich während des Laufs ändern

Oben **Bereich bearbeiten** wählen. Die Erfassung pausiert, das Bild läuft
weiter. Polygon oder Pfeil anpassen, dann **Übernehmen & Erfassung
fortsetzen**. Es beginnt ein neuer Abschnitt; die bisherigen Daten bleiben.

### Auffällige Fälle dokumentieren

Je Lauf im Protokoll notieren: Run-ID, Startzeit, Besonderheiten (Sonne,
Pulk, Verdeckung), falsche oder fehlende Nummern mit Uhrzeit. Halbstündlich
`race-vision --status` in eine Datei sichern. Bei Störung
`journalctl -u race-vision`.

### Beenden

Nach dem letzten Lauf in der Quellansicht **Quelle schließen**. Der Dienst
darf weiterlaufen. Die Rohvideoaufzeichnung getrennt stoppen.

## Daten sichern (Administrator)

Laufdaten liegen je Run unter `/var/lib/race-vision/runs/<run_id>/`
(`events.jsonl`, `tracks_final.jsonl`, `telemetry.jsonl` und weitere). Runs,
Videos, Statusdateien und Journal mit `sha256sum` sichern. Der Knopf
**Diagnose & Historie** bietet zusätzlich einen JSON-Export der im Browser
empfangenen Meldungen. Eine automatische Löschung gibt es nicht.

## Wiederanlauf nach einem Neustart

Der Dienst startet automatisch und wartet auf die Quelle („Warte auf
Stream“). Im Monitor die Quelle erneut öffnen, Bereich und Richtung setzen
und die Erfassung starten; frühere Runs bleiben unter `runs/` erhalten.
Tracking-IDs gelten nur innerhalb eines Runs.
