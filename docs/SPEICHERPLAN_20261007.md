# Speicherforensik und Bereinigungsplan — 2026-10-07

Publikationshinweis 2026-10-07: historischer Untersuchungsbericht, kein
Bestandteil der 0.1.3-Erkennungslogik. Die darin genannten großen Laufarchive
und privaten Quellen bleiben separat lokal gesichert; sie sind keine
Installationsvoraussetzung und werden mit der Field Baseline nicht hochgeladen.


**Nur untersucht; nichts gelöscht.** Zugehöriger abgeschlossener Referenzlauf:
[Biathlon P2, vollständige Forensik Abschnitt K](BIATHLON_FORENSIK_P2_20261006.md#k-abschlussauswertung-des-vollständigen-p2-runs--2026-10-07-utc).
Lokale Pfade sind Beispiele dieses Rechners, keine Produkteigenschaften.
Die exakten Ausgaben, Einzeldateigrößen und verifizierten Kandidatenlisten liegen
unter `/home/tori/race-vision-biathlon-20261006/final_snapshot_20261007/derived/`
in `storage_audit.json`, `old_archive_verification.json`,
`cleanup_candidates.json` und `lfs_incomplete_audit.json`.

## Dateisystembefund

**Gemessen, vor Erstellung des Abschlussarchivs:**

```text
$ df -h
/dev/mapper/ubuntu--vg-ubuntu--lv  98G  91G  2.5–2.6G  98% /
tmpfs                           7.2G 2.9G  4.4G      40% /tmp
/dev/nvme0n1p2                  2.0G  97M  1.7G       6% /boot
/dev/nvme0n1p1                  1.1G 6.4M  1.1G       1% /boot/efi

$ df -i
/ (ext4) 6553600 Inodes, 312794 benutzt, 6240806 frei, 5%
/tmp     1048576 Inodes, 13575 benutzt, 1035001 frei, 2%
```

Kein Inodeengpass. `/tmp` ist RAM/tmpfs: seine Bereinigung gewinnt **keinen**
freien Platz auf `/`. Andere lokale Arbeitsdateisysteme/NAS/externe Platte
sind nicht eingehängt; die Bootpartitionen sind kein sinnvoller Archivplatz.
Nicht lesbare private Systemlog-/tmp-Unterordner sind in den stderr-Ausgaben
vermerkt; kein sudo verwendet, keine Vollständigkeit für fremde private Logs
behauptet. HOME-Größen sind mit `du -x` erfasst, keine Überquerung von Mounts.

**Gemessen:** SSD 512.110.190.592 Byte = 476,9 GiB; LVM-Partition
508.833.038.336 Byte = 473,9 GiB. Das sichtbare Root-LV hat nur
107.374.182.400 Byte = 100 GiB (ext4 nutzbare `df`-Anzeige ~98 GiB).
**Abgeleitet, noch unbestätigt:** Es könnte viel unzugeteilter VG-Platz geben.
`vgs --readonly` scheitert ohne Root an `/dev/mapper/control`; daraus folgt
keine bestätigte VG-Free-Zahl und kein nachgewiesener Defekt des Kerneltreibers.
Vor späterer Größenänderung müsste ein Administrator `pvs/vgs/lvs` prüfen.
Die SSD ist physisch nicht offensichtlich zu klein; zunächst ist das kleine
zugeteilte Root-Dateisystem das Problem. Keine LVM-/Dateisystemänderung erfolgt.

## Größen, Kategorien und Empfehlungen

Größen gerundet in GiB, Verzeichniswerte aus `du` (belegte Blöcke), ausdrücklich
geprüfte Löschkandidaten aus Dateibytes. Übergeordnete und Unterordner **nicht
addieren**. Kategorien: A unbedingt behalten; B nach verifiziertem Archiv
entbehrliche Originalkopie; C reproduzierbares Zwischenprodukt; D eindeutig
veraltetes Temporärprodukt; E unklar, nicht löschen.

| Pfad | Größe | Inhalt | aktueller Referenzlauf? | sicher löschbar? | Empfehlung / Kategorie |
|---|---:|---|---|---|---|
| `/home/tori/race-vision-biathlon-20261006` | 14,19 | P0/P1/P2, Aufnahmen, Forensik, neue Ableitung; ohne Abschlussarchiv im Repo | ja | nein | A; vollständigen Kontext behalten |
| `…/recordings` | 8,80 | 53 native H264-MKVs | ja | nein | A; SHA vollständig, aber keine zweite Nutzdatenkopie; extern sichern |
| `…/P2` | 5,01 | API, Storage, Code, Logs | ja | zunächst nein | A; im neuen Nicht-MKV-Archiv gesichert, aktuellen Referenzordner nicht als erste Bereinigung wählen |
| `…/P2/api` | 3,69 | wiederholte API-Snapshots; allein `api_tracks.jsonl` 3,49 GiB | ja | nur nach gesonderter Freigabe | A jetzt; später B nach Archiv-/Wiederherstellungsprüfung, Daten nicht einzigartig, aber wichtige Referenz |
| `…/P2/storage/ocr_inputs` | 0,99 | alle exakten OCR-Eingabe-PNGs | ja | nein | A; im finalen Archiv enthalten, für Diagnose relevant |
| `…/P2/storage/scene_views` | 0,025 | gespeicherte Szenenbilder | ja | nein | A; Detektor-/Kamerabelege |
| `…/forensic_20261006` | 0,193 | 69-min-Snapshot und Abschnitt-23-Diagnostik | ja, früherer Stand | nein empfohlen | A; alte Beweise nicht überschreiben; altes und neues Archiv sichern |
| `/home/tori/race-vision-live-v2` | 43,39 | frühere Crosslaufversuche | nein | nicht pauschal | A/B/C je Untergruppe |
| `…/recordings` und `…/comparison_recordings` | etwa 21 + 11,7 | native Crosslaufquellen | nein | nein ohne externen Backup | A; alte Archive enthalten nur Quellenmanifest, keine MKVs |
| alte Crosslauf-Raw-/API-Originale, einzeln in Kandidatenliste | 4,44 | byteidentische, bereits archivierte Laufdaten inkl. Zyklus-API | nein | B, nur die geprüften Dateien | keine GT, Berichte, Modelle, Quellen oder veränderten Logs mit entfernen |
| `/home/tori/race-vision-ski-start-20261006` | 11,25 | abgeschlossener Ski-Test | nein | nicht pauschal | native Quelle und menschlichen Review behalten |
| `…/recordings` | etwa 7,8 | native Ski-Quelle | nein | nein ohne externen Backup | A; nicht im Ski-Rawarchiv enthalten |
| `…/S_A1` / `…/S_A1_fixed`, geprüfte Originaldateien | etwa 3,47 | API, Rohlesungen, Eingaben, Logs | nein | B, nur exakte Liste | Review und geänderte status.json ausgenommen |
| `…/rendered_20261006` | etwa 5,9 | neun Videos, ASS, Part-MP4s, Manifeste | nein | getrennt behandeln | Ergebnisvideos behalten oder extern exportieren; ASS/Manifest behalten |
| neun Unterordner der Video-Partdateien | 0,658 | Teile für fertig zusammengefügte Videos | nein | C | regenerierbar aus gesicherten Originalquellen und Renderparametern; nach Freigabe entbehrlich |
| neun fertige `…/rendered_20261006/*.mp4` | 4,812 | exportierte Beobachtungsvideos | nein | bedingt C/B | erst extern verifiziert kopieren; alternativ längere Neu-Renderzeit akzeptieren, keine kleinen Manifeste/ASS mit entfernen |
| `/home/tori/race-vision` | 5,25 vor neuem Archiv | Repo, Git-LFS, venv, Artefakte, Experimente | teilweise | nicht pauschal | Repo und Archive A |
| `race-vision/.git/lfs` | 2,65 | LFS-Objekte und abgebrochene Transfers | historische Daten | nicht pauschal | keine blinde Git-/LFS-Bereinigung |
| `.git/lfs/incomplete/56895…` | 0,776 | alter unvollständiger Rollski-MP4-Download, 02.10.14:53 UTC | nein | D, nach letzter Besitzer-/Quellenprüfung | verliert Downloadfortschritt; kein vollständiges Video, keine Referenzlaufdaten |
| `.git/lfs/incomplete/82df45…` | 0,728 | alter unvollständiger YouTube-MP4-Download, gleiche Zeit | nein | D, gleiche Bedingung | volle OIDs und Prüfergebnis in lfs_incomplete_audit; Quellwiederverfügbarkeit nicht geprüft |
| `race-vision/.git/lfs/objects` | 1,15 | vollständige lokale LFS-Objekte | teilweise | nicht pauschal | E/A; auch ältere benötigte Quellen, einzelne Objekte nur mit Remote-/Restore-Nachweis |
| `race-vision/.venv` | etwa 1,6 | funktionierende Inferenzumgebung | ja, zur Reproduktion | nicht empfohlen | C theoretisch, praktisch behalten |
| `race-vision/artifacts` | 0,66 vor neuem Archiv | gesicherte frühere Ergebnisse | teilweise | nein | A, keine Archive löschen, um Originalduplikate zu behalten |
| `/home/tori/race-vision-e1` | 2,08 | frühe Experimente, zwei Videos zusammen etwa 1,79 GiB | nein | nicht pauschal | A/E; E1-Archive schließen Videos ausdrücklich aus |
| `/home/tori/race-vision-e0` | 0,35 | frühere Vergleichsdaten | nein | ungeprüft | E; kein großer verifizierter Löschposten |
| `/home/tori/.cache` | 0,44 | Paket-/Modellcache | möglicherweise | ungeprüft | E; keine aktiven Modellgewichte blind entfernen |
| `/home/tori/.codex` / `.local` | 1,47 / 0,91 | Sitzungen / Programme und Daten | teilweise | nein pauschal | E; keine Untersuchungs-/Betriebshistorie blind entfernen |
| `/var/log` | 0,85 | Systemlogs, Journal ~0,637 GiB | eventuell | nicht jetzt | A/E; Lauf-/Störungsbezug sichern, später autorisierte Retention |
| `/tmp` | 2,81 | fast alles alte Toolausgaben unter claude-1000 | teils unklar | nicht ungeprüft | E; nur RAM frei, kein Beitrag zum Root-Plattenziel |

Die beiden großen LFS-Transfers stammen nicht aus diesem Biathlonlauf.
Kein laufender Git-LFS-Transfer gefunden; `lsof` wird separat protokolliert
(eingeschränkte Sicht auf fremde Prozess-Namespaces beachten). Die Dateien
werden nicht als vollwertige Videobackups behandelt. Vor Entfernen sollte
geklärt sein, ob der bisherige Downloadfortschritt noch gebraucht wird.

## Verifizierte Archive und konkrete Bereinigungsstufen

**Gemessen:** Beide älteren Archive erneut vollständig dekomprimiert und
alle Tar-Dateieinträge gegen das Manifest gehasht, ohne sie zu extrahieren:

| Archiv | vollständige geprüfte Einträge | Archiv-SHA-256 | exakt identische Originalbytes insgesamt |
|---|---:|---|---:|
| `artifacts/live-test-v2-20261006.tar.zst` | 480/480 | `b4acaf7884c49a4afe935fa8e7c22cfe5791a574b655db09177a9c7979a23d7e` | 4,489 GiB |
| `artifacts/ski-start-20261006.tar.zst` | 7304/7304 | `4a013ac27cfb659ef5f081ca820d272bb7d22563b4d517e82db6b527aff6b923` | 3,485 GiB |

Die konservative Kandidatenliste schließt Ground Truth, menschlichen Review,
Berichte, Quellen-/Rendermanifeste, Diagnosebilder und veränderte Dateien aus.
Insbesondere sind `live-v2/review_shared_60.log` und `ski-start/status.json`
**nicht** byteidentisch zum Archiv; keine Aufnahme in die Löschliste.
Deshalb sind **7,911 GiB**, nicht die gesamten 7,974 GiB verifizierten Dateien,
als alte entbehrliche Rohdatenkopien vorgeschlagen. Die Liste enthält jeden
konkreten Pfad, Bytezahl und Archivpfad. Vor einer späteren freigegebenen
Bereinigung erneut SHA prüfen, weil andere Prozesse Dateien ändern könnten.

**Noch nichts ausgeführt.** Reihenfolge nach gesonderter Freigabe:

1. Archive/Manifeste auf unabhängigen Datenträger kopieren und dort SHA und
   Stichproben-Restore prüfen. Originale des aktuellen Referenzlaufs behalten.
2. Nur alte byteidentische Raw-Duplikate aus `cleanup_candidates.json`
   entfernen: **7,911 GiB** Gewinn; kein Verlust an aufgezeichneten Inhalten,
   Wiederherstellung aus verifiziertem Archiv nötig. Kein pauschales `rm -rf`.
3. Render-Partdateien aus separater Liste entfernen: **0,658 GiB** Gewinn;
   endgültige MP4s/ASS/Manifest bleiben. Zusammen **8,569 GiB**.
4. Nach Besitzer-/Fortsetzungsprüfung die zwei alten unvollständigen
   LFS-Transfers: zusätzlich **1,504 GiB**, zusammen etwa **10,073 GiB**.
   Verlust nur der bisher heruntergeladenen Teilstücke, aber Remoteverfügbarkeit
   wurde nicht bestätigt; daher ausdrücklich bedingte Stufe.
5. Falls weiter nötig, die neun fertigen MP4s zuerst extern verifiziert
   sichern, dann deren lokale Kopien: zusätzlich **4,812 GiB**,
   gesamter möglicher Gewinn **14,885 GiB**. Ohne externe Sicherung wäre eine
   Neuberechnung erforderlich, Export-/Renderhistorie und Quellen müssen bleiben.

Nach dem neuen vollständigen Nicht-MKV-Archiv bleiben voraussichtlich rund
1,3–1,4 GiB frei (exakter Abschlusswert im finalen Sicherungsmanifest).
Damit liefern Stufen 2/3 etwa **9,9 GiB frei**, mit 4 etwa **11,4 GiB**;
mit gesicherten Videoexporten in 5 etwa **16,2 GiB**. Das erreicht die
untere 15-GiB-Marke, aber **nicht verlässlich 20 GiB**. Keine vorschnelle
Beseitigung aktueller Referenzlaufdaten nötig, um diese Größen zu erreichen.
Keine Summierung übergeordneter Ordner und ihrer Unterordner.

## Empfohlener Arbeitsraum vor dem nächsten Experiment

**Bevorzugter späterer Systemschritt:** bestätigten freien LVM-Platz nutzen,
Root-LV/Dateisystem beispielsweise auf 200 GiB erweitern. Das ist keine bessere
Inferenzhardware, sondern Nutzung der vorhandenen SSD. Erst echte VG-Free-
Werte und Backup prüfen, dann gesondert autorisieren; hier nicht durchgeführt.
Wenn kein freier LVM-Platz existiert: externe SSD/HDD oder NAS für native
Videosegmente und vollständige Archive; weder `/tmp` noch `/boot` dafür nutzen.

**Aus diesem Run abgeleitet:** 3,5 h natives Video etwa 8,8 GiB, OCR-PNGs
etwa 1 GiB, wiederholte unkomprimierte API-Tracklisten etwa 3,5 GiB. Ein
15–20-GiB-Arbeitsraum ist für eine weitere volle Aufnahme sehr knapp,
besonders mit Zwischenkopien/Rendern. Besser ≥30 GiB frei pro parallel
aufgezeichnetem Langversuch oder sofortige verifizierte externe Ablage.
Die gewachsene Datenmenge ist nicht nur Video: redundante API-Vollzustände
sind ein eigener großer Posten. Nach einem freigegebenen Folgeauftrag könnten
komprimierte JSONL-Blöcke, differenzielle Trackzustände sowie geplante
Rotation/Retention die redundante Speicherung reduzieren. Keine Protokoll-
oder Aufbewahrungsregel wurde für diesen Referenzlauf nachträglich geändert.

Vor einem neuen Run: Native Recorder **vor** Inferenz starten und **nach**
Inferenz-Shutdown beenden, genug Reserve/Retention vorab festlegen, final
Eventcursor/PNG-Referenzen/SHA prüfen und unabhängig sichern. Diese Regeln
sind ein Vorschlag für den nächsten Test, kein gestarteter Test.
