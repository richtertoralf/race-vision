# Installation und Betrieb

Primärer Ort für Installation, Upgrade, Deinstallation, die
Betreiberkonfiguration `race-vision.yml`, das Verhältnis zu MediaMTX und LPE
sowie das Kommando `race-vision`. Was der Dienst tut, steht in
[LIVE.md](LIVE.md), die API in [API.md](API.md). Für die Entwicklung im
Checkout gilt [DEVELOPMENT.md](DEVELOPMENT.md).

**Historischer Erstbetrieb (2026-09-27):** `install.sh`, `upgrade.sh` und `uninstall.sh`
sind implementiert und in einem Staging-Präfix automatisch getestet.
Zielplattform ist Ubuntu 26.04 LTS mit Python 3.14. Die Installation mit
`sudo` ist dort erfolgreich getestet (Version 0.1.1), `race-vision check`
gegen eine aktive RTSP-Quelle ebenso. Der **dauerhafte Livebetrieb ist nicht
validiert:** Unter Last wuchs die Auftragswarteschlange; der Dienst wurde
gestoppt und deaktiviert (siehe [Geprüft](#geprüft)).

## Field-Baseline: eine Quelle beobachten

Version 0.1.3 ist die Field Baseline für betreute Live-Beobachtung,
Monitoring, Datensammlung, API-Konsum und spätere Auswertung. Der normale
Leser ist FastDoctrSpotter (V7 MobileNet@384 + PARSeq, Rumpfcrop).
Detektion, Tracking, v3, CapturePolicy und Scheduler bleiben unverändert;
P2-/FinishWindow-Varianten werden nicht übernommen.
`plausible` ist keine sichere Teilnehmeridentität. Ungeprüfte automatische
Ergebnisentscheidungen und Korrekturen von Zeitnehmerdaten sind nicht
freigegeben. Der akzeptierte Fehler 107 → 507 und Messwerte stehen in
[Field Baseline 0.1.3](FIELD_BASELINE_0_1_3.md); Einsatzgrenzen in der
[Capability Matrix](RACE_VISION_CAPABILITY_MATRIX.md).

Die Betreiberdatei bleibt `/etc/race-vision/race-vision.yml`; im Checkout
ist `config/race-vision.yml` die Vorlage. Folgende Ergänzung ist optional:

```yaml
profile: finish
profiles:
  start:
    source_url: rtsp://127.0.0.1:8554/start-live
    monitor_url: rtsp://127.0.0.1:8554/start-racevision
  course01:
    source_url: rtsp://127.0.0.1:8554/course01-live
    monitor_url: rtsp://127.0.0.1:8554/course01-racevision
  finish:
    source_url: rtsp://127.0.0.1:8554/finish-live
    monitor_url: rtsp://127.0.0.1:8554/finish-racevision
monitoring:
  enabled: true
  details: false
  background_opacity: 0.55
  font_size: 16
```

Lokale Beispieladressen, keine Produkteigenschaft. Ein Profil überschreibt
nur `source.id` (Profilname), `source.url` und `monitoring.publish_url`.
Ohne `monitor_url` wird das Ziel wie bisher aus der Quelle abgeleitet.
Andere Einstellungen bleiben gemeinsam und unverändert. Das sind
**Streamprofile**, keine kameratypabhängigen Erkennungsprofile. Eine vorhandene
`scene.file` muss weiterhin zur ausgewählten Kamera passen; Profile wählen
keine neue Linien-/Zonengeometrie aus. Es wird genau
eine Quelle analysiert; keine automatische Umschaltung oder Parallelverarbeitung.

`profile: ""` beziehungsweise ein fehlendes Profil erhält den bisherigen
`source`-/`monitoring`-Mechanismus. `--profile` überschreibt die Dateiauswahl:

```bash
./race-vision check --config config/race-vision.yml --profile finish --config-only
./race-vision run --config config/race-vision.yml --profile finish
```

Für den installierten systemd-Dienst genügt die Dateiauswahl `profile: finish`
mit `monitoring.enabled: true`; dessen vorhandener `ExecStart` braucht keine
Änderung. Nach Installation dieser Codeversion und Prüfung der Betreiberdatei:

```bash
sudo race-vision check
sudo systemctl start race-vision
sudo systemctl stop race-vision
```

Für eine geänderte laufende Konfiguration ist ein Neustart erforderlich.
SIGINT/SIGTERM beenden den Lauf; RTSP-Reconnect und neue Run-ID bleiben wie
bisher. Versionsnummer stammt aus `VERSION`, Commit/Branch/Dirty-Flag aus
Git beziehungsweise dem installierten `BUILD`. Ein Dirty-Flag weist lokale
Änderungen aus; dieser Arbeitsstand ist kein neues Release.

Status/API: `http://127.0.0.1:8780/api/v1/status`, Tracks unter `/api/v1/tracks`,
Nummern unter `/api/v1/bibs`, Änderungen über `/api/v1/events?since=<cursor>`.
Vertrag und weitere Endpunkte: [API](API.md). Der Monitoring-Stream wird an
die wirksame `monitor_url` publiziert. MediaMTX muss diesen Pfad zulassen;
WebRTC/HLS werden dort bereitgestellt. Der integrierte Browsermonitor am
API-Server ist unter `http://127.0.0.1:8780/monitor` erreichbar und benötigt
keinen zusätzlichen MediaMTX-Player; Einrichtung und Historiengrenzen stehen
im [Livebetrieb](LIVE.md#browseransicht-am-livedienst).
Beispiel bei entsprechendem MediaMTX-WebRTC-Port:
`http://127.0.0.1:8889/finish-racevision/`.

Race Vision startet/stoppt **keinen Recorder**, steuert weder LPE noch
MediaMTX, schreibt keine Produktionsergebnisse zurück und sendet keine BIB
aktiv an Consumer. Rohstreamaufzeichnung bleibt bei LPE/MediaMTX.
Die bestehenden JSONL-Analyse-/Diagnosedaten unter `storage.dir` bleiben
unverändert; sie sind keine Videoaufzeichnung. Es werden keine neuen
Video-/Crop-Recorder ergänzt.

Bei einem Upgrade bleibt die vorhandene Betreiberdatei unverändert.
Installations- und Dienstzustand eines konkreten Rechners sind gesondert
zu prüfen; die Release-Version allein bestätigt keine Boot-Bereitschaft.

## Voraussetzungen

| | |
|---|---|
| System | Ubuntu 26.04 LTS, amd64 (getestet); andere Ubuntu-Versionen mit Warnung, andere Distributionen nicht |
| Python | das System-`python3`, **3.12 bis 3.14** (getestet: 3.14); `install.sh` und `upgrade.sh` prüfen das vor jeder Änderung, siehe [Python-Pakete](#python-pakete-und-versionswahl) |
| Pakete | installiert `install.sh`: `python3`, `python3-venv`, `ffmpeg`, `git`, `curl`, `fonts-dejavu-core`, `ca-certificates`, `libgl1` (`libGL.so.1` für `opencv-python`, das docTR verlangt) |
| Netz beim Installieren | PyPI, `download.pytorch.org` (torch CPU), Hugging Face (RT-DETRv2), `doctr-static.mindee.com` (docTR-Gewichte) |
| Speicher | rund 1,6 GB Python-Umgebung, einige 100 MB Modelle, 1,5 GB RAM im Betrieb |
| MediaMTX | **nicht** auf diesem Rechner nötig. Die MediaMTX-Instanz der Quelle bzw. des Monitoring-Ziels braucht mindestens **1.21.0** – dieselbe Mindestversion wie LPE und mediamtx-monitor |
| Redis | nicht verwendet |

## Python-Pakete und Versionswahl

Die Versionen stehen nur in `requirements.txt` und `requirements-ocr.txt`.
`install.sh` und `upgrade.sh` installieren `torch` und `torchvision` mit
genau diesen Pins aus dem CPU-Index `download.pytorch.org/whl/cpu`, danach
den Rest von PyPI; eine zweite Versionsangabe in den Skripten gibt es nicht.

**Python 3.12 bis 3.14.** Die Untergrenze setzen `numpy` 2.5.3 und `scipy`
1.18.1 (`Requires-Python >=3.12`), die Obergrenze die neueste Python-Version,
für die es CPU-Räder von `torch`/`torchvision` gibt. Alle übrigen Pakete mit
nativem Code haben Räder für `cp314` oder `abi3` (Stand 2026-09-27). Liegt
`python3` außerhalb, brechen `install.sh` und `upgrade.sh` vor jeder Änderung
mit einer Meldung ab, statt erst beim Download von `torch` zu scheitern.

**torch 2.12.1 + torchvision 0.27.1** (bis 2026-09-27: 2.8.0 + 0.23.0).
Die frühere Version war der Stand der Entwicklungs-VM (Ubuntu 24.04,
Python 3.12), nicht technisch begründet: Code, Tests und Dokumentation hängen
an keiner Eigenschaft von torch 2.8; Race Vision nutzt weder `torch.compile`
noch `torch.jit`. Für torch 2.8.0 gibt es keine Räder für Python 3.14 (nur
bis `cp313`), deshalb schlug die Installation auf Ubuntu 26.04 fehl. Warum
2.12.1:

| Version | Python 3.14 laut PyTorch | Bewertung |
|---|---|---|
| 2.9.0, 2.9.1 | „preview“ | nicht für den Betrieb |
| 2.10.0 | vollständig unterstützt | kein Fehlerbehebungsrelease |
| 2.11.0 | unterstützt | kein Fehlerbehebungsrelease |
| **2.12.1** | unterstützt | **gewählt:** neueste Linie mit Fehlerbehebungsrelease, 3.14 seit vier Linien unterstützt |
| 2.13.0, 2.14.0 | unterstützt | erste Releases einer Linie, 2.14.0 erst drei Wochen alt |

`torchvision` verlangt jeweils genau eine `torch`-Version (0.27.1 →
`torch==2.12.1`). docTR 1.1.0 verlangt `torch>=2.0,<3` und
`torchvision>=0.15`; `transformers` 5.17.0 `torch>=2.5`.

Messungen in [BASELINE_MEASUREMENTS.md](BASELINE_MEASUREMENTS.md) und
[LIVE_TEST_V1.md](LIVE_TEST_V1.md) stammen noch von torch 2.8.0 und sind
mit 2.12.1 nicht wiederholt; was mit 2.12.1 geprüft ist, steht unter
[Geprüft](#geprüft).

## Pfade

| Pfad | Inhalt | Eigentümer, Rechte | beim Upgrade | bei Deinstallation |
|---|---|---|---|---|
| `/opt/race-vision` | Programm (`racevision/` ohne Tests), `race-vision`, `upgrade.sh`, `uninstall.sh`, `tools/install-lib.sh`, `VERSION`, `BUILD` (Commit, Branch, Quelle, Zeit), `.venv`, Vorlagen `config/`, `systemd/` | `root:root`, 0755 | ersetzt (mit Rollback) | entfernt |
| `/etc/race-vision/race-vision.yml` | Betreiberkonfiguration | `root:racevision`, Verzeichnis 0750, Datei 0640 | **nie verändert** | bleibt; `--purge` entfernt |
| `/etc/race-vision/.managed-by-race-vision` | Marker: das Verzeichnis gehört Race Vision | `root:racevision`, 0640 | bleibt | wie oben |
| `/var/lib/race-vision` (`storage.dir`) | `runs/<run_id>/` (Laufdaten), `workbench/` (Erfassungsbereiche und Testläufe der Weboberfläche), `videos/` (Standard-Videoverzeichnis), `cache/huggingface`, `cache/doctr` (Modelle) | `racevision:racevision`, 0750 | bleibt | bleibt; `--purge` entfernt `/var/lib/race-vision`, ein abweichendes `storage.dir` nicht |
| `/etc/systemd/system/race-vision.service` | Dienst, läuft als `racevision`, `WorkingDirectory=/opt/race-vision`, `HF_HOME`/`DOCTR_CACHE_DIR` auf `/var/lib/race-vision/cache`, `Restart=on-failure`, aber nicht bei Exit-Code 2 (ungültige Konfiguration) | `root:root`, 0644 | ersetzt | entfernt |
| `/usr/local/bin/race-vision` | symbolischer Verweis auf `/opt/race-vision/race-vision` | – | bleibt | entfernt |
| Dienstkonto `racevision` | Systemkonto ohne Anmeldung, Heimat `/var/lib/race-vision` | – | bleibt | bleibt; `--purge` entfernt |
| Logs | Journal: `journalctl -u race-vision` (alle 30 s eine Telemetrie-Kurzzeile) | – | – | – |

Weil `/etc/race-vision` nur für `root` und `racevision` lesbar ist, braucht
`race-vision check` mit der installierten Konfiguration `sudo`.

## Installieren und in Betrieb nehmen

Der normale Weg auf einem eigenen Race-Vision-Rechner:

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/richtertoralf/race-vision.git
cd race-vision
sudo ./install.sh

sudo editor /etc/race-vision/race-vision.yml   # 1. Quelle, Monitoring-Ziel eintragen
sudo race-vision check                         # 2. prüfen (wie nginx -t)
sudo systemctl enable --now race-vision        # 3. einmal aktivieren und starten
systemctl status race-vision                   # läuft der Dienst?
journalctl -u race-vision -f                   # Protokoll mitlesen

curl http://127.0.0.1:8780/api/v1/status       # antwortet die API?
```

Installieren → Konfiguration anpassen → prüfen → Dienst **einmal**
aktivieren. `enable --now` startet ihn sofort und von da an bei jedem
Systemstart. Der Installer erinnert am Ende mit einem hervorgehobenen
`WICHTIG`-Block daran, dass Dienst und Autostart noch nicht aktiviert sind.
Er zeigt den Aktivierungsbefehl und die Kontrolle mit `race-vision --status`;
danach werden `Dienst: active (running)` und `Autostart: enabled` erwartet.
Nach jeder späteren Änderung an `race-vision.yml`:

```bash
sudo race-vision check && sudo systemctl restart race-vision
```

Race Vision liest die Datei nur beim Start; eine Dateiwache oder einen
automatischen Neustart beim Speichern gibt es bewusst nicht.
`GIT_LFS_SKIP_SMUDGE=1` spart rund 3,6 GB Versuchsdaten aus Git LFS, die der
Dienst nicht braucht. Das Repository ist privat: `git clone` braucht
GitHub-Zugangsdaten.

Der Weg über die Entwicklungsumgebung (`.venv`, `./race-vision run --config …`
im Checkout) ist Entwicklungs- und Versuchsbetrieb, siehe
[DEVELOPMENT.md](DEVELOPMENT.md) und [LIVE_TEST_V1.md](LIVE_TEST_V1.md).

`install.sh` bricht ab, wenn schon eine Installation da ist („Ziel existiert
bereits“) – dafür gibt es das Upgrade. Eine vorhandene
`/etc/race-vision` mit Marker (etwa nach einer Deinstallation ohne `--purge`)
wird übernommen, nicht überschrieben. Der Dienst wird **nicht** gestartet:
Erst muss die Quelle eingetragen sein. Die Modellgewichte lädt `install.sh`
vorab als Dienstkonto nach `/var/lib/race-vision/cache`; scheitert das, lädt
der Dienst sie beim ersten Start.

## Upgrade

```bash
sudo race-vision --upgrade                        # Branch der Installation (BUILD) von GitHub
sudo race-vision --upgrade --source ~/race-vision # aus einem Checkout (auch ein Branch)
```

`race-vision --upgrade` ruft `/opt/race-vision/upgrade.sh` auf – dieselbe
Logik wie ein direkter Aufruf, keine zweite Implementierung. Ablauf:

1. Quelle holen (GitHub ohne Git-LFS-Daten, oder `--source`). Von GitHub kommt
   der Branch aus `BUILD`, ohne Angabe `main` mit Hinweis; ein stiller Wechsel
   auf `main` findet nicht statt, ein anderer Branch kommt über `--source`.
   Git nutzt vorhandene Zugangsdaten von root und fragt am Terminal nach
   Benutzername und Personal Access Token; ohne Terminal oder ohne Zugang
   bricht das Upgrade ohne Änderung mit Hinweis ab. Gespeichert wird nichts.
   `BUILD` vermerkt die Quelle (`github <branch>` oder
   `upgrade.sh --source <pfad>`). Version und
   Git-Commit vergleichen: Nur gleiche Version und gleicher bekannter,
   unveränderter Commit → „Bereits aktuell“. Ein anderer Commit wird auch
   bei gleicher Version installiert. Der Branchname ist Herkunftsinformation,
   keine zusätzliche Versionsnummer. Neue `BUILD`-Dateien speichern den
   vollständigen Commit; alte Kurz-Commits werden weiterhin erkannt. Bei
   unbekannter Herkunft oder lokalen Änderungen wird neu installiert.
   Ein Remote-Downgrade der Versionsnummer wird weiterhin verweigert.
2. System-Python prüfen (wie bei der Installation), dann die neue Laufzeit
   neben der alten bauen (`/opt/race-vision.upgrade-…`). Sind
   `requirements.txt` und `requirements-ocr.txt` unverändert und gehört die
   vorhandene Python-Umgebung zur selben Python-Version wie das System, wird
   sie kopiert, sonst neu gebaut (etwa nach einem Ubuntu-Release-Upgrade).
3. Neue Laufzeit prüfen: Import (auch docTR – fehlt das Systempaket `libgl1`,
   das `upgrade.sh` nicht installiert, bricht das Upgrade hier mit Hinweis ab)
   und die **vorhandene** `race-vision.yml` mit dem neuen Code. Versteht die neue Version die Konfiguration nicht, bricht
   das Upgrade vor dem Austausch ab und nennt den Fehler; die Datei wird nie
   still umgeschrieben. Die neue Vorlage liegt zum Vergleich unter
   `/opt/race-vision/config/race-vision.yml`.
4. Dienstzustand merken, Dienst stoppen, Verzeichnisse tauschen, Unit
   aktualisieren, Zustand wiederherstellen. Lief der Dienst, muss seine API
   binnen 90 s antworten (abgefragt an `api.listen`, bei `0.0.0.0` an
   `127.0.0.1`; ist die API aus, genügt ein aktiver Dienst).
5. Scheitert Schritt 4, wird die alte Laufzeit samt Unit und Dienstzustand
   zurückgestellt und geprüft. Gelingt das nicht, meldet das Upgrade
   „ROLLBACK FEHLGESCHLAGEN“ mit den offenen Punkten (Exit 1).

Die Upgrade-Logik der **neuen** Version kopiert ihre eigenen Dateien
(`tools/install-lib.sh`), damit neue Bestandteile nicht verloren gehen.

## Deinstallieren

```bash
sudo race-vision --uninstall                  # Programm, Dienst, Kommando
sudo race-vision --uninstall --purge          # zusätzlich Konfiguration, Laufdaten, Dienstkonto
```

Ohne `--purge` bleiben Konfiguration, Laufdaten und Dienstkonto erhalten. `--purge`
fragt nach; ohne Terminal ist `--yes` nötig. Nach einer Deinstallation ohne
`--purge` fehlt das installierte Programm; spätere Löschung dann im Checkout mit
`sudo ./uninstall.sh --purge`.

MediaMTX, mediamtx-monitor, LPE und fremde Dateien werden nie angefasst.

## Kommando `race-vision`

| Aufruf | Wirkung |
|---|---|
| `race-vision --version` | installierte Version und Herkunft, z. B. `race-vision 0.1.0 (commit 3273425, branch main, install.sh 2026-…)`; im Checkout `(checkout, commit …)` |
| `race-vision --upgrade [--source PFAD]` | Upgrade wie oben |
| `race-vision --uninstall [--purge [--yes]]` | Deinstallation wie oben |
| `race-vision --status [--config PFAD]` | rein lesende Dienst-, Quellen- und Browserübersicht mit automatisch ermittelten IPv4-Adressen; auch `race-vision status` |
| `race-vision check [--config PFAD] [--config-only]` | Konfigurationstest, siehe [unten](#konfiguration-prüfen) |
| `race-vision run [--config PFAD]` | den Dienst im Vordergrund starten (so ruft ihn systemd auf); ungültige Konfiguration → Exit-Code 2 |

### Status auf einem headless Server

```bash
race-vision --status
# Im Checkout, auch vor Installation dieser CLI-Erweiterung:
./race-vision --status
```

Die Ausgabe gliedert sich in Installation/Dienst, Kamera/Analyse,
wirksame Konfiguration und Browseransichten. Sie liest systemd, die vorhandene
Status-API und bei ausreichenden Rechten die Betreiberdatei. Sie lädt keine
Modelle, probiert keinen Kamerastream und startet oder verändert keinen Dienst.
Ein fehlendes `course-live` wird als `WAITING_FOR_SOURCE` ausgegeben; der
Statusbefehl funktioniert dabei ohne Kamera. Autostart (`enabled`/`disabled`)
und aktueller Dienstzustand (`active`/`inactive`/`failed`) stehen getrennt.

Vorhandene Browserseiten werden anhand lauschender Ports und tatsächlicher
HTTP-Antworten ermittelt. `ip -j -4 address show up` liefert aktive
IPv4-Adressen einschließlich mehrerer LAN-Schnittstellen und VPN, `ss -H -ltn`
die aktuellen Bind-Adressen. Loopback, Link-Local, heruntergefahrene Interfaces
und erkennbare interne Container-Bridges werden nicht als Netzadressen beworben.
Die Review-Anwendung wird zusätzlich über ihren Prozessaufruf erkannt, auch mit
anderem `--host`/`--port`. Ein fremder Webserver auf Port 8770 gilt nicht als Review.
Fehlen Netzwerkdaten oder lässt sich eine Adresse nicht per HTTP prüfen, werden
keine scheinbar erreichbaren Netz-URLs erfunden.

Beispieladressen aus Dokumentationsnetzen, keine Produkteinstellung:

```text
Browseransichten
  Dashboard: nicht implementiert (Status/Telemetrie im Live-Monitor)
  Status/API: aktiv
    http://192.0.2.10:8780/api/v1/status  [eth0]
    http://198.51.100.10:8780/api/v1/status  [wg0]
  Live-Monitor: aktiv
    http://192.0.2.10:8780/monitor  [eth0]
    http://198.51.100.10:8780/monitor  [wg0]
    Browserseite bleibt aktiv; Livebild und RTSP-Publish sind deaktiviert.
  Review: nicht gestartet
```

Bindet ein Dienst ausschließlich an Loopback, steht ausdrücklich **nur
Loopback; vom entfernten Browser nicht erreichbar** vor seiner lokalen
Diagnose-URL. Bei Bindung an genau eine Server-IP erscheint nur diese Adresse;
bei `0.0.0.0` werden die geprüften passenden Serveradressen ausgegeben. Die
Prüfung erfolgt vom Server aus: Firewall und LAN-/VPN-Zugang des Browserrechners
müssen den Zugriff ebenfalls erlauben. Für einen gestoppten Dienst oder eine
nicht vorhandene Route wird keine anklickbare Netz-URL angezeigt.

Tatsächliche Routen: Live-Monitor `/monitor` (Alias `/`), Testlauf-Vergleich
`/testlauf`, Status-API
`/api/v1/status`; beim separat laufenden Review-Server Videosichtung `/`,
Annotation `/annotate`, Holdout-Review `/holdout-review`.
Ein separates Dashboard ist nicht implementiert. Review gehört nicht zur
installierten Analyselaufzeit und läuft unabhängig davon. Der Befehl meldet
`aktiv`, `deaktiviert`, `nicht gestartet`, `nicht erreichbar` und
`nicht implementiert` entsprechend dem feststellbaren Zustand.

Die laufende API ist maßgeblich für Profil, Quelle und Einstellungen;
Dateiänderungen seit dem Dienststart werden nicht als aktive Werte ausgegeben.
Der aktive `--config`-Pfad kommt aus Prozess/systemd bzw. API.
`--status --config PFAD` dient als Fallback für Dateicheck und Discovery, wenn
kein aktiver Pfad gemeldet wird. Zugangsdaten in ausgegebenen URLs werden
maskiert. Ist die Betreiberdatei für den Aufrufer nicht lesbar, steht dort
`nicht geprüft`; die API- und Browserabfrage funktioniert trotzdem ohne sudo.
Ein `OK` beim Dateicheck bezeichnet nur YAML/Schema und ersetzt weder
`race-vision check` noch eine Netzwerk-/Modellprüfung.

BIB-Lesungen und plausible Track-Nummern sind getrennte Zähler über die noch
gehaltenen Tracks des aktuellen Laufs. Sie sind kein Wettkampf-Gesamtzähler
und keine verifizierten Teilnehmeridentitäten. Alte Telemetrie eines
getrennten Laufs wird nicht als aktuelle Geschwindigkeit ausgegeben.
Bei älteren laufenden APIs werden fehlende Felder als nicht gemeldet
gekennzeichnet; BIB-Zähler können aus der vorhandenen Track-API kommen.
Rückgabe (ADR-002): 0 = kein technischer Fehler, auch bei gestopptem Dienst oder
fehlender Kameraquelle; 1 = Dienst fehlgeschlagen, aktiver Dienst ohne Antwort der
aktivierten API oder Unit fehlt; 2 = lesbare, aber ungültige Konfiguration oder
falscher Aufruf. Ohne Leserecht auf die Konfiguration gibt es nur einen Hinweis.
Der Kopf nennt Commit, Branch und Herkunft aus `BUILD`.

## Konfiguration prüfen

`sudo race-vision check` ist der Konfigurationstest für Betreiber, ähnlich
`nginx -t`. Er zeigt die **effektive Konfiguration** (Datei plus
Standardwerte, Passwörter in URLs als `***`) und prüft sie. Er ändert,
startet oder stoppt den Dienst nie.

```text
Race Vision configuration check

Configuration:
  /etc/race-vision/race-vision.yml

Effective configuration (defaults applied, secrets masked):

  source:
    id: finish01
    url: rtsp://10.77.0.20:8554/finish-live
    rtsp_transport: tcp
    mediamtx_api: http://10.77.0.20:9997
  analysis:
    device: cpu
    threads: 0
    max_rate_hz: 10
  …

Checks:
  Configuration syntax     OK
  Configuration schema     OK
  Monitoring               OK    enabled -> rtsp://10.77.0.20:8554/finish-racevision (auto from source.url), 10 fps, width 960
  Model/device             OK    cpu, torch 2.12.1+cpu
  Extractor                OK    doctr v1.1.0
  Scene                    OK    none (no line crossings, no near zone)
  Configuration file       OK    readable by racevision
  Storage permissions      OK    /var/lib/race-vision writable by racevision
  ffmpeg                   OK    /usr/bin/ffmpeg
  RTSP source              OK    rtsp://10.77.0.20:8554/finish-live: 1280x720, 25.00 fps
  MediaMTX (source)        OK    v1.21.0 via http://10.77.0.20:9997 (minimum 1.21.0)
  Monitoring target        OK    rtsp://10.77.0.20:8554/finish-racevision: RTSP server answers (200)
  MediaMTX (monitoring)    OK    v1.21.0 via http://10.77.0.20:9997 (minimum 1.21.0)
  API                      INFO  http://127.0.0.1:8780/api/v1/status: service running

Configuration is valid.

To apply:
  sudo systemctl restart race-vision
```

(Adressen im Beispiel sind erfunden.) Bei einem Fehler:

```text
Configuration check FAILED

ERROR analysis.device:
  cuda requested, but CUDA is not available: the installed torch 2.12.1+cpu is a CPU build (the installer installs CPU torch). Use analysis.device: cpu.

Service was not changed.
```

| Prüfung | OK | WARN | FAIL |
|---|---|---|---|
| Syntax, Schema | YAML lesbar, alle Schlüssel bekannt und gültig | – | Zeile/Spalte bzw. der Schlüssel (`ERROR analysis.device:` …) |
| Monitoring | immer: die tatsächlich verwendete Ziel-URL, bei `auto` mit Herkunft – auch ausgeschaltet („enabling publishes to …“) | – | über Schema: Ziel = Quelle, oder `auto` ohne Pfad in `source.url` |
| Model/device | `cpu`, oder `cuda` mit nutzbarem CUDA | – | `cuda` ohne CUDA – die Installation ist CPU-only |
| Extractor | docTR importierbar oder `none` | – | `doctr` ohne docTR |
| Scene | lesbar, Nahzone vorhanden, für `racevision` lesbar | – | sonst |
| Configuration file, Storage | für das Dienstkonto `racevision` lesbar bzw. schreibbar (im Checkout ohne Konto: für den Aufrufer) | Laufdatenverzeichnis fehlt | nicht lesbar/schreibbar |
| ffmpeg | vorhanden | – | fehlt |
| RTSP source | ffprobe liest den Stream | RTSP-Server antwortet, Stream (noch) nicht da – vor einer Veranstaltung normal | kein RTSP-Server erreichbar |
| Monitoring target | RTSP-Server antwortet auf `OPTIONS` (auch 401: Zugangsdaten aus der URL gelten beim Publizieren) | – | nicht erreichbar, oder Port offen ohne RTSP-Antwort |
| MediaMTX | Version ≥ 1.21.0 über `*.mediamtx_api` oder lokales Programm | API nicht erreichbar oder verweigert | Version zu alt |
| API | – | – | nur Auskunft, ob der Dienst läuft |

Die Ziele werden mit einer RTSP-`OPTIONS`-Anfrage geprüft, nicht nur mit
einer TCP-Verbindung: Manche Netze nehmen jede TCP-Verbindung an. Es
werden keine Medien gelesen oder publiziert (die Quelle liest ffprobe kurz an).

`--config-only` prüft nur Datei, Schema, Standardwerte, lokale Dateien und
Rechte, Gerät, Leser und ffmpeg, **ohne** Netzwerk – etwa wenn der
MediaMTX-Server vor der Veranstaltung noch nicht läuft.

Rückgabe: 0 = gültig (Warnungen erlaubt), 1 = mindestens ein `FAIL`.

**Dienst und ungültige Konfiguration.** Findet `race-vision run` eine
ungültige Konfiguration oder ein unbrauchbares `analysis.device`, endet es
mit Exit-Code 2. Die Unit startet dann **nicht** neu
(`RestartPreventExitStatus=2`): `systemctl status race-vision` zeigt
`failed`, das Journal die Meldung. Nach der Korrektur:
`sudo race-vision check && sudo systemctl restart race-vision`.
Laufzeitfehler (Modell nicht ladbar, Absturz) enden anders und werden nach
5 s neu gestartet; eine fehlende Quelle beendet den Dienst gar nicht, er
verbindet sich selbst neu.

**Nur CPU.** Der Installer installiert torch als CPU-Build; der vorgesehene
Betrieb ist `analysis.device: cpu`. `cuda` besteht die Prüfung nur, wenn
tatsächlich ein CUDA-fähiges torch und eine GPU vorhanden sind – das richtet
der Installer nicht ein.

## Verhalten der Skripte und was davon geprüft ist

| Aufruf | Verhalten | Geprüft |
|---|---|---|
| `sudo ./install.sh` | nur als root, nur aus einem Git-Checkout (auch Worktree), nur Ubuntu (andere Version: Warnung); bricht **vor** jeder Änderung ab, wenn `python3` außerhalb 3.12–3.14 liegt; bricht ab, wenn `/opt/race-vision`, das Kommando oder die Unit schon existieren oder `/etc/race-vision` ohne Marker existiert; apt-Pakete; Dienstkonto; Konfiguration nur anlegen, wenn sie fehlt; Programm kopieren, venv bauen, Import und Konfiguration prüfen; Modelle vorab laden (Fehler nur Warnung); Kommando und Unit, `daemon-reload`, **kein** Start; bei Abbruch werden die in diesem Lauf angelegten Pfade entfernt (Dienstkonto und apt-Pakete bleiben) | Staging (Test), auch Abbruch beim venv-Bau und falsches Python; venv-Bau real ohne root |
| `race-vision --version` | Version aus `VERSION`, Herkunft aus `BUILD` (installiert) bzw. Git (Checkout); braucht keine venv | real (Checkout), Staging (installiert) |
| `sudo race-vision --upgrade [--source PFAD]` | siehe [Upgrade](#upgrade) | Staging: Upgrade, gleiche Version, Fehler nach Austausch mit Rollback, unlesbare Konfiguration, falsches Python; venv-Wiederverwendung und Neubau bei anderer Python-Version real ohne root |
| `sudo /opt/race-vision/uninstall.sh [--purge]` | Dienst stoppen und deaktivieren, Unit, Kommando, `/opt/race-vision` entfernen; mit `--purge` auch Konfiguration (nur mit Marker), Laufdaten, Konto | Staging |
| `race-vision check` | siehe [Konfiguration prüfen](#konfiguration-prüfen) | real gegen MediaMTX 1.21.0 (OK, fehlender Stream, nicht-RTSP-Port, geschlossener Port, Netz, das jede TCP-Verbindung annimmt), Fehlerfälle als Tests |
| `race-vision run` | Dienst im Vordergrund; Beenden mit SIGTERM/SIGINT | real (Livetests) |

Nicht geprüft: die Teile, die root oder systemd brauchen – apt,
Dienstkonto, `chown`, `daemon-reload`, `systemctl enable/start/stop`,
Modell-Vorabladen als `racevision`, die API-Prüfung nach einem Upgrade eines
laufenden Dienstes. Der Staging-Test ersetzt sie durch Protokollzeilen.

## Konfiguration

Die Unterabschnitte folgen der Reihenfolge Überblick, Speicherorte,
Einstellungen, Prioritäten, Einrichtung und Änderung, Wirksamkeit, Geheimnisse
und Berechtigungen, Installation/Aktualisierung/Entfernen, Prüfung.

### Überblick

| Was | Wo | Geändert von | Gültigkeit |
|---|---|---|---|
| Betreiberkonfiguration | `/etc/race-vision/race-vision.yml` | Betreiber im Editor | dauerhaft je Installation; Streamprofile wählen die Kamera |
| Erfassungsbereiche | `storage.dir/workbench/` | Weboberfläche `/monitor` | je Quelle, bis zur nächsten Änderung |
| MediaMTX-Pfade | `mediamtx.yml` der MediaMTX-Instanz | MediaMTX-Betreiber; Race Vision schreibt dort nichts ([MediaMTX](#mediamtx)) | – |

Race Vision hat keinen gemeinsamen Laufzeitzustand in Redis.

### Speicherorte

Programm, Betreiberkonfiguration, Laufdaten und Dienst mit Rechten und
Verhalten bei Upgrade und Deinstallation: [Pfade](#pfade). Zusätzlich gilt:

- `/opt/race-vision/config/race-vision.yml` ist die Vorlage der installierten
  Version, nur zum Vergleich; sie wird nicht gelesen.
- `storage.dir/workbench/` enthält die in der Weboberfläche gespeicherten
  Erfassungsbereiche: `active.json` (zuletzt aktive Regeln), `configs/`
  (benannte Vorlagen), `source-configs/` (Regeln je Quelle),
  `config-versions/` (unveränderliche, benutzte Fassungen) und Testläufe
  ([Erfassungsbereiche](CAPTURE_REGIONS.md)).
- Eine Szenendatei (`scene.file`) liegt dort, wo der Betreiber sie ablegt,
  etwa unter `/etc/race-vision/scenes/`.

### race-vision.yml

Die Vorlage [`config/race-vision.yml`](../config/race-vision.yml) ist
kommentiert. Unbekannte Schlüssel und falsche Typen sind Fehler: Der Dienst
startet dann nicht, `race-vision check` nennt den Schlüssel. Diese Tabelle ist
die vollständige Liste; Beispiele in anderen Dokumenten verweisen hierher.

| Schlüssel | Standard | Pflicht | Bedeutung |
|---|---|---|---|
| `profile` | leer | | gewähltes Streamprofil aus `profiles`; leer: `source` und `monitoring` gelten direkt ([Field-Baseline](#field-baseline-eine-quelle-beobachten)) |
| `profiles.<name>.source_url`, `profiles.<name>.monitor_url` | – | `source_url` je Profil | RTSP-URLs je Kamera; ein gewähltes Profil ersetzt `source.id` (Profilname), `source.url` und `monitoring.publish_url`; ohne `monitor_url` gilt `auto`. Profilname wie `source.id` |
| `source.id` | – | ja | stabile Kennung der Quelle in API und Ereignissen (`A-Z a-z 0-9 . _ -`, höchstens 64 Zeichen, erstes Zeichen Buchstabe oder Ziffer) |
| `source.url` | – | ja | RTSP-URL (`rtsp://` oder `rtsps://`, Benutzer und Passwort in der URL werden in Ausgaben als `***` gezeigt) |
| `source.rtsp_transport` | `tcp` | | `tcp` oder `udp` |
| `source.mediamtx_api` | leer | | MediaMTX-API der Quelle (z. B. `http://10.0.0.20:9997`), nur für die Versionsprüfung |
| `analysis.device` | `cpu` | | `cpu` oder `cuda` |
| `analysis.threads` | `0` | | CPU-Threads der Modelle, 0 = automatisch |
| `analysis.max_rate_hz` | `10` | | Obergrenze der Analyserate (größer 0, höchstens 60); tatsächlich wird das neueste Bild analysiert, sobald die Detektion frei ist |
| `scene.file` | leer | | Szene (Zonen, Linien) als JSON, z. B. `/etc/race-vision/scenes/finish01.json` (absoluter Pfad) |
| `scene.near_zone` | leer | | Zone der Szene für Reserve-Momente (Nahbereich); nur mit `scene.file` |
| `bib.extractor` | `doctr` | | `doctr` (experimenteller Leser) oder `none` (nur Tracks) |
| `telemetry.consumer_delays_s` | `[15, 60]` | | Consumer-Verzögerungen für die Fristreserve (positive Sekunden); die **längste** ist zugleich die Verfallszeit wartender Leseaufträge (`skipped: stale`, [LIVE.md](LIVE.md#scheduler-und-moment-vorrat-im-livepfad)) |
| `monitoring.enabled` | `false` | | Monitoring-Stream ein – im Normalfall die **einzige** Änderung zum Einschalten |
| `monitoring.publish_url` | `auto` | | `auto`: derselbe Server und Benutzer wie `source.url`, Pfad abgeleitet (`finish-live` → `finish-racevision`, `start-live` → `start-racevision`, sonst `-racevision` angehängt). Eine eigene RTSP-URL ersetzt die Ableitung. Ziel = Quelle ist ein Fehler. Ein leerer Wert (Dateien aus 0.1.0) gilt wie `auto` |
| `monitoring.fps` | `10` | | Ausgabebildrate, größer 0 bis 30 |
| `monitoring.width` | `960` | | Ausgabebreite in Pixeln, 160–3840 |
| `monitoring.details` | `false` | | `true`: ausführliche vorhandene Evidenz und Telemetrie im Bild |
| `monitoring.background_opacity` | `0.55` | | Deckkraft der Texthintergründe, 0 (durchsichtig) bis 1 (deckend) |
| `monitoring.font_size` | `16` | | Textgröße, 12–28 Pixel |
| `monitoring.mediamtx_api` | leer | | MediaMTX-API des Ziels, nur für die Versionsprüfung; bei `auto` ohne Angabe die von `source.mediamtx_api` |
| `api.enabled`, `api.listen`, `api.port` | `true`, `0.0.0.0`, `8780` | | REST-API und Weboberfläche; Port 1–65535 |
| `storage.dir` | `/var/lib/race-vision` | | Laufdaten und Erfassungsbereiche; absoluter Pfad (`./…` nur in der Entwicklung) |
| `logging.level` | `info` | | `debug`, `info`, `warning`, `error` |
| `workbench.video_root` | `storage.dir/videos` | | Videoverzeichnis der Weboberfläche für Dateiquellen; in der Vorlage nicht enthalten |
| `workbench.additional_video_roots` | leer | | weitere Videoverzeichnisse, höchstens 16 absolute Pfade; in der Vorlage nicht enthalten |

**Bewusst nicht konfigurierbar** (interne, gemessene Vorgaben, siehe
[LIVE.md](LIVE.md) und [BIB_EVIDENCE.md](BIB_EVIDENCE.md)):
Detektor, Tracking-Schwellen, Sicherungsregel (`CapturePolicy`), Größe des
Reserve-Vorrats, Scheduler-Regeln (Reihenfolge nach Aussicht, 2 wartende
Aufträge je Track, `max_pending`; die Verfallszeit folgt aus
`telemetry.consumer_delays_s`),
Zuordnungs- und Aggregationsregeln, Haltezeiten im Speicher. Sie gehören zur
fachlichen Logik; ändern sie sich, dann mit Messung und im Code.

**Gehört nicht in race-vision.yml:** MediaMTX-Pfade, -Benutzer, -Ports,
-Aufnahme (in die `mediamtx.yml` der jeweiligen Instanz), Startlisten,
Produktionsentscheidungen (Consumer), Firewall.

### Typische Aufstellungen

**A – alles auf einem Rechner** (MediaMTX, LPE, Race Vision):

```yaml
source:
  id: finish01
  url: rtsp://127.0.0.1:8554/finish-live
  mediamtx_api: http://127.0.0.1:9997
monitoring:
  enabled: true          # publish_url: auto -> rtsp://127.0.0.1:8554/finish-racevision
```

**B – getrennt** (Kamera → MediaMTX A → Race Vision im lokalen Netz;
LPE in der Cloud mit MediaMTX B; Monitoring zurück auf MediaMTX A):

```yaml
source:
  id: finish01
  url: rtsp://10.77.0.20:8554/finish-live
  mediamtx_api: http://10.77.0.20:9997
monitoring:
  enabled: true          # auto -> rtsp://10.77.0.20:8554/finish-racevision
api:
  listen: 0.0.0.0        # LPE holt Daten über http://<race-vision>:8780/api/v1/…
```

**C – Monitoring auf einen entfernten MediaMTX** (Quelle lokal, Monitoring
für die Regie auf dem Cloud-MediaMTX):

```yaml
source:
  id: finish01
  url: rtsp://127.0.0.1:8554/finish-live
  mediamtx_api: http://127.0.0.1:9997
monitoring:
  enabled: true
  publish_url: rtsp://racevision:GEHEIM@mediamtx.example.org:8554/racevision-finish01
  mediamtx_api: https://mediamtx.example.org:9997
```

Benutzer und Passwort für das Publizieren stehen in der URL (MediaMTX
`authInternalUsers` des Ziels); API und Logs zeigen sie als `***`. Bei
`auto` publiziert Race Vision mit dem Benutzer aus `source.url`; darf dieser
nur lesen, eine eigene `publish_url` mit einem Benutzer mit `publish`-Recht
eintragen. RTSPS
(`rtsps://`) ist erlaubt, aber nicht getestet.

Race Vision liest `finish-live` nur als weiterer Leser; LPE-Hooks und
-Aufnahme an diesem Pfad bleiben unberührt. Einen Teststream nie auf einen
Produktionspfad wie `finish-live` publizieren – dort hängen LPE-Hooks und
Aufnahme.

### Prioritäten

| Was | Reihenfolge (das Erste gilt) |
|---|---|
| Konfigurationsdatei | `--config PFAD`, dann Umgebungsvariable `RACE_VISION_CONFIG`, dann `/etc/race-vision/race-vision.yml` |
| Streamprofil | `--profile NAME`, dann `profile:` in der Datei; ohne Profil gelten `source` und `monitoring` direkt |
| Quelle und Monitoring-Ziel | ein gewähltes Profil vor `source.id`, `source.url` und `monitoring.publish_url` der Datei |
| einzelne Werte | Wert in der Datei, sonst Standard der Tabelle oben |
| Erfassungsbereiche | zuletzt in der Weboberfläche aktivierte Regeln (`active.json`), sonst neutrale Standardregeln |

Der installierte Dienst startet mit `--config /etc/race-vision/race-vision.yml`
und ohne `--profile`; für ihn gilt also `profile:` in der Datei.
Eine in der Weboberfläche gewählte andere Quelle gilt nur bis zum nächsten
Dienststart; danach analysiert der Dienst wieder `source.url`.

### Einrichtung und Änderung

| Weg | Ändert |
|---|---|
| Editor: `sudo editor /etc/race-vision/race-vision.yml` | alle Schlüssel der Tabelle oben |
| Weboberfläche `/monitor` | Erfassungsbereiche (anlegen, als Vorlage speichern, aktivieren) und vorübergehend die Quelle; nicht die `race-vision.yml` ([Erfassungsbereiche](CAPTURE_REGIONS.md)) |

Ablauf nach einer Änderung der Datei:

```bash
sudo race-vision check
sudo systemctl restart race-vision
```

Doppelte Schlüssel in der YAML-Datei meldet die Prüfung heute nicht; es gilt
der zuletzt genannte Wert. Eine verständliche Ablehnung ist geplant (#37).

### Wirksamkeit

| Änderung | Wirkt |
|---|---|
| `race-vision.yml`, Profilwahl | nach `sudo systemctl restart race-vision`; der Dienst liest die Datei nur beim Start, es gibt keine Dateiwache |
| Erfassungsbereiche in der Weboberfläche | sofort beim Fortsetzen der Erfassung; bleiben über Neustarts erhalten |
| Quellwahl in der Weboberfläche | sofort, bis zum nächsten Dienststart |
| MediaMTX-Pfadvorlage | Sache des MediaMTX-Betreibers |

### Geheimnisse und Berechtigungen

Geheim können nur Zugangsdaten in RTSP-URLs sein: `source.url`,
`profiles.<name>.source_url` und `.monitor_url`, `monitoring.publish_url`.
Prüfung, API und Journal zeigen Passwörter in URLs und URL-Parameter wie
`token` oder `password` als `***`; die Prüfung maskiert zusätzlich Werte von
Schlüsseln, deren Name `pass`, `secret`, `token` oder `key` enthält.
`/etc/race-vision` ist `root:racevision` (Verzeichnis 0750, Datei 0640); die
Prüfung meldet, ob das Dienstkonto die Datei lesen und `storage.dir`
beschreiben kann.

Bekannte Grenze: Die API auf `api.listen:api.port` hat keine Anmeldung. Neben
den lesenden Endpunkten unter `/api/v1/` schreiben die Bedienerendpunkte unter
`/api/v1/capture/` der Weboberfläche Erfassungsbereiche und wechseln die
Quelle ([API](API.md)). Den Port nur in vertrauenswürdigen Netzen oder über
VPN/Proxy öffnen ([Ports und Netz](#ports-und-netz)).

### Installation, Aktualisierung, Entfernen

| Vorgang | Wirkung auf die Konfiguration |
|---|---|
| `sudo ./install.sh` | legt `/etc/race-vision/race-vision.yml` aus der Vorlage und den Eigentumsmarker nur an, wenn das Verzeichnis fehlt; ein vorhandenes Verzeichnis mit Marker wird übernommen, eines ohne Marker führt zum Abbruch |
| `sudo race-vision --upgrade` | Datei und Laufdaten bleiben unverändert; die neue Version prüft die vorhandene Datei vor dem Austausch und bricht ab, wenn sie nicht passt; die neue Vorlage liegt zum Vergleich unter `/opt/race-vision/config/race-vision.yml` ([Upgrade](#upgrade)) |
| `sudo race-vision --uninstall` | Konfiguration, Laufdaten und Dienstkonto bleiben |
| `sudo race-vision --uninstall --purge` | entfernt nach Rückfrage `/etc/race-vision` (nur mit Marker), `/var/lib/race-vision` und das Dienstkonto ([Deinstallieren](#deinstallieren)) |

Welche Schlüssel eine neue Vorlage hinzufügt, nennt das Upgrade nicht; dafür
die installierte Vorlage mit der Betreiberdatei vergleichen. Konkrete Hinweise
nach einem Upgrade sind geplant (#37).

### Prüfung

`sudo race-vision check` zeigt die vollständige wirksame Konfiguration und
prüft sie, `--config-only` ohne Netzwerk; Rückgabe 0 gültig, 1 Fehler, 2
falscher Aufruf. Ein Dienststart mit ungültiger Konfiguration endet mit
Exit-Code 2 ohne automatischen Neustart. Einzelheiten:
[Konfiguration prüfen](#konfiguration-prüfen). Die Prüfung nennt heute nicht,
ob Pfad und Profil aus Parameter, Umgebungsvariable oder Datei stammen;
geplant (#37).

## MediaMTX

- **Nur prüfen, nie verwalten.** MediaMTX und mediamtx-monitor sind
  gemeinsame Infrastruktur (ADR-001 in `richter-production-architecture`).
  Race Vision installiert, aktualisiert, startet und konfiguriert sie nicht.
- **Warum 1.21.0.** Race Vision selbst nutzt von MediaMTX nur Lesen und
  Publizieren per RTSP und für die Prüfung `/v3/info`; dafür wäre technisch
  auch eine ältere Version denkbar – geprüft ist nur 1.21.0. Die Mindestversion
  ist eine **Verbund-Konvention**: LPE (braucht `runOnAvailable` und
  `forward`) und mediamtx-monitor verlangen 1.21.0, und Race Vision soll auf
  derselben Instanz laufen können, ohne eine abweichende Anforderung
  einzuführen.
- **Version.** Mindestens 1.21.0. `race-vision check` prüft über
  `source.mediamtx_api` bzw. `monitoring.mediamtx_api` (`/v3/info`) – das
  funktioniert auch für entfernte Instanzen –, sonst bei einer lokalen Quelle
  das Programm `/usr/local/bin/mediamtx`. Bei einer entfernten Quelle ohne
  API-Angabe bleibt die Version ungeprüft (Meldung `INFO`). Erlaubt die
  MediaMTX-Instanz ihre API nur lokalen Clients (`authInternalUsers`, Aktion
  `api` nur für `127.0.0.1`), meldet `check` für einen entfernten
  Race-Vision-Rechner `WARN … refused` – kein Fehler, nur keine
  Versionsprüfung.
- **Kein Schreiben in die `mediamtx.yml`.** LPE fügt eigene Pfade über einen
  markierten, verwalteten Block ein, weil es Hooks (`runOnAvailable`)
  braucht. Race Vision braucht keine: Der Monitoring-Stream wird auf einen
  Pfad publiziert, den MediaMTX über `all_others` (`source: publisher`)
  annimmt. Braucht eine Instanz dafür einen eigenen Eintrag, liegt eine
  Vorlage in [`config/mediamtx-monitoring-path.yml`](../config/mediamtx-monitoring-path.yml);
  eintragen ist Sache des MediaMTX-Betreibers. So entsteht keine Annahme,
  dass LPE und Race Vision dieselbe `mediamtx.yml` besitzen.

## Verhältnis zu LPE

Race Vision und LPE koppeln sich ausschließlich über die REST-API
([API.md](API.md)): LPE fragt ab, wie bei anderen Datenquellen (RACE RESULT,
WinLaufen). Kein gemeinsamer Redis, keine gemeinsamen Dateien, keine
gemeinsame MediaMTX-Instanz nötig.

Übernommene Konventionen – für Upgrade-, Deinstallations- und Versionsweg
war gfx-engineV2 das Vorbild im selben Projektverbund:

| Thema | LPE | gfx-engineV2 | Race Vision |
|---|---|---|---|
| Programm | `/opt/live-production-engine` | `/opt/gfx-engine` | `/opt/race-vision` |
| Konfiguration | `/opt/…/config/production.yml`, `runtime.env` | `/etc/gfx-engine/*.yaml` + Marker | `/etc/race-vision/race-vision.yml` + Marker |
| Zustand | `/var/lib/live-production-engine` | Redis | `/var/lib/race-vision` |
| Logs | Journal | `/var/log/gfx-engine`, logrotate | Journal |
| Dienstkonto | `liveproduction` | `gfxengine` | `racevision` |
| Update | `lpectl --upgrade` (Checkout vorspulen, `deploy.sh`, Rollback) | `upgrade.sh`, `gfx-engine --upgrade`, Staging + Rollback | `upgrade.sh`, `race-vision --upgrade`, Staging + Rollback |
| Deinstallation | – (`deploy.sh --reset` setzt neu auf) | `uninstall.sh` | `uninstall.sh` (`--purge`) |
| Version | `VERSION`, `lpectl --version` | `VERSION`, `--version` | `VERSION` + `BUILD`, `--version` |
| MediaMTX | prüft lokal ≥ 1.21.0, schreibt verwalteten Block | – | prüft lokal oder über API ≥ 1.21.0, schreibt nichts |
| Redis | Pflicht | Pflicht | keins |

Begründete Abweichungen: kein Pflicht-MediaMTX auf demselben Rechner (die
Quelle darf entfernt sein), kein Schreiben in die `mediamtx.yml` (siehe
oben), Laufdaten statt Redis (Race Vision hat keinen geteilten
Laufzeitzustand), `BUILD` zusätzlich zu `VERSION` (auch ein Branch-Stand ist
eindeutig erkennbar).

## Ports und Netz

| Richtung | Port | Zweck |
|---|---|---|
| eingehend | TCP 8780 (`api.port`) | REST-API; nur in vertrauenswürdigen Netzen oder über VPN/Proxy öffnen – keine Anmeldung |
| ausgehend | RTSP der Quelle (meist TCP 8554) | Videoeingang |
| ausgehend | RTSP des Monitoring-Ziels | Monitoring-Stream |
| ausgehend | HTTP der MediaMTX-API (meist 9997) | nur `race-vision check` |

## Geprüft

**2026-09-27, Zielplattform** (Lenovo M75q Gen 5, Ubuntu 26.04.1 LTS, amd64,
Python 3.14.4, torch 2.12.1+cpu, torchvision 0.27.1+cpu, docTR 1.1.0):

| Prüfung | Ergebnis |
|---|---|
| `racevision/test_install.py`: `install.sh` → `--version` → zweite Installation → Upgrade (Konfiguration geändert) → gleiche Version → Upgrade mit Fehler nach dem Austausch → Upgrade mit unlesbarer Konfiguration → Deinstallation → Neuinstallation → `--purge`; außerdem: Python 3.11/3.15 bricht Installation und Upgrade vor jeder Änderung ab, Abbruch beim venv-Bau entfernt die angelegten Pfade, torch-Pins stimmen mit der Umgebung überein – alles in einem Staging-Präfix ohne root, apt, Benutzer, systemd und pip | bestanden |
| `rv_build_venv` real ohne root (nur `chown` ersetzt): Neubau, Wiederverwendung, Neubau bei anderer Python-Version der alten Umgebung, Abbruch bei pip-Fehler | bestanden; Neubau 26 s mit pip-Cache |
| Kerntests ([DEVELOPMENT.md](DEVELOPMENT.md#tests)) | 256 Tests: 254 bestanden, **2 nicht bestanden** (umgebungsbedingt, siehe [DEVELOPMENT.md](DEVELOPMENT.md#tests)): `test_bib_evidence` … `test_boxes_are_in_frame_coordinates_with_provenance` ERROR (Checkpoint nur Git-LFS-Zeiger), `test_live_check` … `test_valid_file_shows_effective_config_and_passes` FAIL (Dienstkonto `racevision` vorhanden) |
| Review-Tests | 243 Tests in 11 Skripten, alle bestanden |
| Upgrade 0.1.0 → 0.1.1 im Staging-Präfix: Installation aus Commit `3cf12b0` (alte Skripte), dann das **installierte alte** `upgrade.sh --source` mit dem neuen Stand; danach erneut | `Upgrade erfolgreich: 0.1.0 -> 0.1.1`, neue Pins in `/opt`; zweiter Lauf `Bereits aktuell: 0.1.1` |
| docTR-Importprüfung vor dem Austausch mit nachgebildetem fehlendem `libGL.so.1` | Abbruch mit Hinweis auf `libgl1`; mit echtem docTR bestanden |
| CPU-Inferenz über dieselben Einstiege wie der Dienst (`default_tracking`, `build_extractor("doctr")`) auf COCO-val2017-Bildern: RT-DETRv2 in der gepinnten Revision, docTR `db_resnet50` + `parseq` auf einer eingesetzten Startnummer, `torchvision.ops.nms`; Offline-Pipeline mit ByteTrack und SigLIP 2 über ein kurzes Video | bestanden: Personen 0,95/0,92/0,90, Startnummer „347“ und „Startnummer 1052“ gelesen, 2 stabile Tracks, Rolle `athlete`; Detektion 0,19 s/Bild, docTR 1,2 s/Ausschnitt |
| `sudo ./install.sh` real mit Ubuntu 26.04.1, Python 3.14.4 (Stand 0.1.0 plus diese Korrektur; Dienstkonto bestand aus einem abgebrochenen Lauf): Python-Prüfung vor apt, apt mit `libgl1`, venv-Bau, Modell-Vorabladen als `racevision`, Kommando, Unit, `daemon-reload`; MediaMTX 1.21.1 nur gelesen | bestanden; Dienst wie vorgesehen nicht aktiviert |
| installierte Laufzeit: `race-vision --version`, Unit (`User=racevision`, Caches unter `/var/lib/race-vision/cache`), `/opt/race-vision/.venv` mit Python 3.14.4, torch 2.12.1+cpu, torchvision 0.27.1+cpu, `pip check`, derselbe Inferenztest wie oben, `race-vision check --config-only` mit der Vorlage | bestanden |
| `sudo race-vision check` mit eingetragener, aktiver RTSP-Quelle (Betreiber) | bestanden |
| Dienststart gegen diese Quelle (Betreiber) | Stream gelesen, API antwortete |
| Monitoring mit der Vorlage und nur `enabled: true` (aus dem Checkout, nicht als installierter Dienst): `check` zeigt `rtsp://127.0.0.1:8554/finish-racevision (auto from source.url)`, Ziel antwortet; Status-API mit aufgelöster URL; Stream aktiv in MediaMTX und im MediaMTX Monitor; Last gemessen | bestanden, siehe [LIVE.md](LIVE.md#monitoring-stream) – Monitoring kostet ≈ 0,08 Kerne, die Überlast besteht auch ohne |
| **dauerhafter Livebetrieb unter Last** | **nicht validiert** – die Auftragswarteschlange wuchs; Dienst gestoppt und für den Systemstart deaktiviert. Analyse ist ein eigener Folgeauftrag |
| echtes Upgrade mit `sudo` und laufendem Dienst (Gesundheitsprüfung, Rollback) | **offen** – nur im Staging-Präfix geprüft |
| `feasibility_v1`-Test (`test_bib_evidence`) und Vergleich mit den torch-2.8-Messungen | **offen** – braucht Git-LFS-Daten, die auf dem Zielrechner fehlen |
| ohne `libgl1`: `import doctr` | scheitert (`libGL.so.1: cannot open shared object file`) – deshalb installiert `install.sh` jetzt `libgl1` |

**2026-09-24, Entwicklungs-VM** (Ubuntu 24.04, Python 3.12, torch 2.8.0+cpu):

| Prüfung | Ergebnis |
|---|---|
| Staging-Test wie oben (ohne die Python- und Abbruchfälle) | bestanden |
| Python-Umgebung frisch aus `requirements.txt` + `requirements-ocr.txt` (torch CPU 2.8.0, torchvision 0.23.0, docTR 1.1.0), `pip check` | bestanden, 60 s mit pip-Cache, 1,6 GB |
| Dienst mit dieser Umgebung und leeren Modell-Caches (`HF_HOME`, `DOCTR_CACHE_DIR` wie in der Unit) gegen einen RTSP-Stream | Modelle geladen, Lauf und API wie erwartet |
| `race-vision check` gegen den lokalen MediaMTX 1.21.0 | alle Punkte `OK` |
| `install.sh`/`upgrade.sh` mit `sudo`, systemd-Unit, Dienstkonto, Modell-Vorabladen, Gesundheitsprüfung nach dem Upgrade | **nicht ausgeführt** – auf der Entwicklungs-VM ohne interaktives `sudo`; vor dem ersten Einsatz nachholen |
