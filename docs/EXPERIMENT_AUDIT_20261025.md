# Sicherungsaudit der Untersuchungen, 2026-10-25

Beauftragter Umfang: vorhandenes `main`, besonders offene PRs
[#36](https://github.com/richtertoralf/race-vision/pull/36),
[#50](https://github.com/richtertoralf/race-vision/pull/50) und
[#51](https://github.com/richtertoralf/race-vision/pull/51).
Aufgabe/Folgemaßnahmen: [#53](https://github.com/richtertoralf/race-vision/issues/53).
Der begonnene Modellvergleich [#52](https://github.com/richtertoralf/race-vision/pull/52)
ist ausdrücklich **laufend**, kein abgeschlossenes Experiment.

Das bestehende [Untersuchungsregister](ENTWICKLUNGSSTAND.md#untersuchungsregister)
bleibt der zentrale Einstieg. Die [Richtlinie](EXPERIMENT_POLICY.md) ist der
einzige primäre Ort der verbindlichen Sicherungsregeln. Hier stehen datierte
Nachweise und Lücken, keine zweite Regelordnung.

## Prüfstand und Nachweisstufen

Ausgangspunkt `main`: `5e5cdca1dad048b23564d22fba641dd09f532dce`.
PR #36: `2a66cd70b723c0b57b65f49b0ce8e270b209e5e2`;
#50: `29c3c97e3c5e4e9d9408f50612b60b19fdfa98ad`;
#51: `28c45177da32419e29c3b81450c4f506fb3e85db`;
laufender #52: `593c61b` (vollständige Identität im Snapshot).
Das GitHub-Repository ist beim Audit privat. Keine Originaldaten gelöscht,
keine Entwicklungsbranches entfernt, keine produktive Konfiguration oder
Erkennungsfunktion verändert.

Die Nachweise unterscheiden ausdrücklich:

| Stufe | Tatsächlich belegt |
|---|---|
| Git-Datei / LFS-Zeiger | Inhalt/Adresse versioniert; noch kein Nutzdaten-Restore |
| Lokaler SHA-256 | Lokale Bytes passen; kein unabhängiger Backup |
| GitHub-Range-Probe | Aktueller Zugriff auf Anfang/Größenangabe; kein Vollhash des Downloads |
| Frischer Voll-Download + SHA-256 | Vollständige extern geladene Objektbytes passen |
| Restore + Mitgliedshashes | Archiv lesbar; deklarierte wiederhergestellte Dateien passen |
| Historisches Receipt | Damaliger Umfang/Prüfung belegt; nicht als heutiger neuer Restore ausgegeben |

## Bereits in main und bisher nur in PRs

In `main` lagen bereits Berichte/Code und LFS-Identitäten für M1–M3,
Holdout/Review, BIB-Datensatz/Localizer, temporale Studie, OCR-/Track-Versuche,
E2E/Nachfassen, Live-v1, Überlast, E0/E1/Relevanz, Live-v2, Ski und Biathlon-
Forensik. Das Register enthält die primären Berichte und Datenverweise.
Die Existenz dieser Dokumentation bedeutete nicht, dass alle Quellvideos
extern gesichert oder sämtliche Inferenzläufe reproduzierbar sind.

| Stand vor diesem Sicherungs-PR | Dauerhafter Abschlussstand dieses PRs |
|---|---|
| #36: zusätzliche Annotationen, Code, sechs LFS-Objekte und Restore-Receipt nur am offenen PR | Historische Sicherungsdokumentation, Manifeste/Receipt und vorhandene LFS-Identitäten auch für main erhalten; Code/Annotationen zusätzlich im unveränderten Quellsnapshot. Keine Übernahme der experimentellen Live-/Biathlon-Funktionen. |
| #50: beide bewerteten Regelversuche, Gegenbefunde, Code und kleine Ergebnisdateien nur am Draft | Berichte und Ergebnis-JSONs für main erhalten; exakter Code als Snapshot statt Runtime-Änderung. Linda-Eingaben und Bildbelege separat gesichert. |
| #51: erste Flächenprüfung, 21 Annotationen, Rohvorschläge nur am PR; tatsächliche Bildinputs lokal | Bericht, Annotationen und Resultate für main; existierendes Rohvorschlagsarchiv bleibt unverändert. Exakte 21 Bildinputpaare im neuen Referenzpaket. Quellcode als Snapshot. |
| #52: gerade begonnener externer Modellvergleich | Draft sichert Protokoll, Auswahl, Werkzeugentwurf und Lizenz-/Artefaktmetadaten; kein erfundenes Messergebnis. Neuer Bildpool/Gewichte/venv bleiben lokal, noch keine vollständige Worklist/Annotation. |

Die drei bewerteten Linda-Regel-/Flächenberichte erhalten beim Übertragen
eine Herkunftsnotiz. Ihre ursprünglichen Bytes sind zusätzlich im Quellsnapshot
und an den exakten PR-Commits erhalten. Die Fehlbefunde bleiben bestehen:
keine untersuchte Zahlenregel löst die Konflikte ohne Regressionen; der
vorhandene Localizer verpasst BIBs und schlägt Nicht-BIB-Flächen vor.

## Vollständig geprüfte Sicherungen – jeweils mit begrenztem Umfang

Die [erste LFS-Prüfung](../artifacts/experiment-audit-20261025/initial-lfs-receipt.json)
erfasst 25 eindeutige Objekte mit 6.600.494.338 Bytes über die fünf geprüften
Git-Stände. Alle waren über GitHub erreichbar. 19 lokale Cacheobjekte waren
vorhanden und hashgleich. Sechs kleinere Archive wurden **frisch** in einen
separaten Ordner geladen und als Ganzes gehasht; die übrigen 19 zunächst nur
per Range-Probe geprüft. Kontrollierter Lesetransfer dabei 10.260.456 Bytes.

Die sechs Downloads wurden anschließend in getrennte Verzeichnisse
wiederhergestellt. [Ergebnis](../artifacts/experiment-audit-20261025/initial-restore-checks.json):

| Archiv / Nachweisumfang | Deklarierte Dateien mit passendem SHA-256 |
|---|---:|
| `bib-dataset-v1`: deklarierte Bilddaten | 240 / 240 |
| `temporal-bib-v1-run`: gespeicherte Versuchsausgabe | 5 / 5 |
| `e2e-crosslauf-0931-dense-v1`: gespeicherter Strategievergleich | 5 / 5 |
| `e2e-crosslauf-0931-v1`: gespeicherter E2E-Versuch | 11 / 11 |
| `field-v7-regression-20261007`: ausgewählter Fehlerbeleg | 110 / 110 |
| `linda-surface-probe-20261025-initial`: Rohvorschläge | 1 / 1 |

Das sichert diese Datensätze/Auswertungsinputs. Ein frischer vollständiger
Inferenzlauf aus sämtlichen Originalvideos folgt daraus nicht.

Für die sechs historischen LFS-Objekte aus #36 liegt zusätzlich ein
[vollständiger damaliger externer Restore-Nachweis](../artifacts/historical-github-lfs-20261007.receipt.json)
vor: 2.220.308.345 Bytes, geprüft am 07.10.2026 aus einem frischen HTTPS-Clone
mit leerem separatem LFS-Speicher gegen lokale Originale und Git-Zeiger.
Die heutigen Objektidentitäten stimmen damit überein; die zwei großen
Bündel wurden im kontrollierten Audit nicht erneut vollständig übertragen.
Die Daten bleiben über ihre ursprünglichen Identitäten referenziert.

## Kleine Sicherungslücken geschlossen

Drei neue unveränderliche Pakete, zusammen rund 19 MB komprimiert:

- [Quellsnapshots](../artifacts/experiment-code-snapshots-20261025.manifest.json):
  1297 Dateien aus den exakten Git-Bäumen #36/#50/#51/#52, einschließlich
  Programme, Konfiguration, Tests, Berichte und kleiner Ergebnisdateien.
  **LFS-Dateien sind dort Zeiger, keine Nutzdaten.** Git-Modi und Blob-/
  Dateihashes stehen in `SNAPSHOT_GIT_TREE.json`, Revisionen in
  `source-commits.json`. Kein experimenteller Code wird aktiv importiert.
- [Linda-Daten](../artifacts/linda-reference-data-20261025.manifest.json):
  55 Dateien; unverändertes Run-/Konfigurationsarchiv, Browserexport,
  Auswertungsskripte, Teilnehmer-/Zeitabgleiche, Label-/Fallreferenzen,
  Logs/Videoidentitäten und ursprünglicher Bericht. Alle 810 ursprünglichen
  Analysedateien wurden vor dem Kopieren gegen ihr Originalmanifest geprüft.
- [Linda-Bildreferenzen](../artifacts/linda-reference-images-20261025.manifest.json):
  103 Dateien; 80 ursprüngliche Personencrops, alle 21 vollständigen
  Frame-JPEGs der Flächenreferenz und der spätere T1082-Beleg. Die
  [Auswahl](../artifacts/linda-reference-20261025.selection.json) nennt die
  enthaltenen Originalbilder ausdrücklich. Die übrigen Diagnosebilder und
  die zwölf gesamten Linda-Videos sind nicht Bestandteil dieser Auswahl.

Alle drei Pakete wurden anschließend vollständig und frisch aus GitHub
zurückgeladen: **19.023.558 Bytes**, alle drei Archiv-SHA-256 passend.
[Download-Receipt](../artifacts/experiment-audit-20261025/new-packages-lfs-receipt.json)
und [Restore](../artifacts/experiment-audit-20261025/new-packages-restore-checks.json)
belegen **1455 / 1455** deklarierte Dateien mit passenden Hashes.
Die bereits vorhandenen großen historischen Payloads wurden nicht erneut
hochgeladen: ihre schon bestätigten LFS-Identitäten werden zusätzlich in
main referenziert.

Aus diesem Wiederherstellungsordner wurden zwei konkrete Reproduktionen
ausgeführt, getrennt von den ursprünglichen Arbeitskopien:

- [PR50-Replay](../artifacts/experiment-audit-20261025/restored-linda-replay-verification.json):
  archivierter Quellstand, frisch geladene Run-/Fall-/Labeldateien; Ereignis-
  und Meldungszahlen **aller fünf Regeln**, feste visuelle Prüfzustände und
  Verzögerungsvergleiche stimmen mit dem bewerteten Original überein.
- [PR51-Flächenprobe](../artifacts/experiment-audit-20261025/restored-linda-surface-verification.json):
  archivierter Quellstand, frisch geladene identische Bildinputs/Annotationen;
  alle Qualitätszählwerte der vier Methoden-/Cropkombinationen stimmen.
  Der verwendete Checkpoint wurde aus der hashgleichen lokalen Kopie
  eingesetzt; sein vollständiger 80-MB-Remote-Download wurde nicht wiederholt.

Beide Prüfungen nutzten die vorhandene Python-Umgebung; ein Neuaufbau sämtlicher
Abhängigkeiten aus einer leeren Umgebung ist damit nicht behauptet. Laufzeiten
sind neue Messungen und müssen nicht identisch sein. Die neu erzeugten
Prüfprotokolle bleiben vom ursprünglichen Versuch getrennt.

## Nur teilweise gesichert / fehlende Voraussetzungen

Die [aktuelle lokale Quellprüfung](../artifacts/experiment-audit-20261025/local-source-inventory.json)
hashte die dokumentierten Dateien; lokale Größen-/Hashgleichheit ist kein
Nachweis einer zweiten Kopie:

| Quelle | Geprüfter dokumentierter Umfang | Befund |
|---|---:|---|
| Holdout v1 | 2 Videos, 3.111.658.620 Bytes | An dokumentierten Pfaden nicht vorhanden; Dateinamensuche unter `/home/tori` ebenfalls ohne Treffer. Nicht gleichsetzen mit anderen LFS-Formaten derselben YouTube-Veranstaltungen. Keine endgültige globale Verlustbehauptung. |
| E0/E1 | 4 Videos, 2.296.241.769 Bytes | Alle lokal vorhanden und hashgleich; keine unabhängige Nutzdatenkopie nachgewiesen. |
| Ski | 139 Segmente, 8.319.829.642 Bytes | Alle lokal vorhanden und hashgleich; rohe Bilder/Laufdaten im Archiv ersetzen diese Videos nicht. |
| Biathlon | 53 Segmente, 9.453.114.464 Bytes | Alle lokal vorhanden und hashgleich; nur 5 davon im nachweislich extern gesicherten historischen Videobündel. |
| Live-v2 | 94 Dateien, 14.160.167.211 Bytes | Dokumentierte native Segmente/Modellgewichte lokal vorhanden und hashgleich. Ein ausgewähltes natives Segment in #36 gesichert; kein Nachweis für die komplette Quelle. Weitere lokale Aufnahmen außerhalb dieses Referenzmanifests bleiben unverändert. |
| Linda | 12 Videos, 3.492.790.141 Bytes | Alle lokal vorhanden und hashgleich; kein eigener externer Video-Backup nachgewiesen. Die ausgewählten Einzelbilder ersetzen kein vollständiges Video. |

Die bereits unter `crosslauf/`, `rollski/` und `youtube/` getrackten drei
Entwicklungs-MP4s sind dagegen LFS-Objekte mit heute bestätigtem Remotezugriff;
sie werden nicht pauschal als nur lokal geführt. Ihr heutiger vollständiger
Downloadhash ist noch nicht neu geprüft. Ebenso ist der getrackte Localizer-
Checkpoint lokal hashgleich und remote erreichbar, aber kein neuer vollständiger
80-MB-Download im begrenzten Audit.

Weitere Grenzen bleiben ausdrücklich erhalten:

- Der ursprüngliche OBS-Quellfilm von Live-v2 war schon beim Versuch nicht
  verfügbar. Neue Streamaufnahmen wären keine bytegleichen Ersatzoriginale.
- Biathlon P2: ungefähr 987 Sekunden nativer Nachlauf fehlen laut damaligem
  Receipt. Archivierung kann nicht aufgezeichnete Bilder nicht zurückbringen.
- Einzelne frühe Berichte binden den Code über innere Lauf-/Review-Manifeste
  oder die Git-Historie statt einen vollständigen Umgebungslock. Nicht alle
  historischen Inferenzumgebungen wurden aus einer leeren Umgebung neu gebaut.
- #50 ist ein kausaler Replay gespeicherter Lesungen; anderer OCR-Scheduler
  ist nicht simuliert. #51 sind ausgewählte, durch Agenten gesichtete Bilder,
  keine unabhängige Erkennungs-/Personenreferenz. Sicherung ändert diese Grenzen nicht.

## Konkrete Folgemaßnahmen, ohne große Übertragung ausgeführt

1. **Priorität 1:** zwei fehlende Holdout-Originale anhand SHA-256 auf weiteren
   Datenträgern/Backups suchen. Ein erneuter YouTube-Download ist nur dann
   Originalersatz, wenn Format, Bytes und Hash passen; sonst neue Datenversion.
2. **Priorität 1:** zwölf Linda-Videos (3,493 GB) plus verbleibende ursprüngliche
   Bildbelege unabhängig sichern. Danach Vollhash und ausgewählte Video-/
   Crop-Reproduktion aus der externen Kopie. Die jetzige Bildauswahl bleibt erhalten.
3. **Priorität 1:** übrige Biathlon-/Ski-/Live-v2-/E0/E1-Quellen auf geeignetes
   unabhängiges Ziel kopieren. Umfang/Überschneidungen vor Transfer anhand
   Quellinventar bestimmen, keine Summierung überlappender Ordner. Größen
   und SHA am Ziel prüfen, Receipt versionieren. Kein pauschaler Vollupload.
4. **Priorität 2:** restliche große LFS-Payloads in einem geplanten begrenzten
   Restore-Auftrag vollständig zurückladen und hashen. Aktuelle Range-Proben
   und historische Receipts bleiben separate Nachweise.
5. **Priorität 2:** bei neuer Inferenz Paket-/Modellversionen und vollständige
   Testeingaben vor Abschluss einfrieren. #52 erst nach Annotation und tatsächlichen
   Messungen als bewerteten Vergleich aufnehmen; seine Vorbereitung ist bereits gesichert.

Keine Bereinigungs-/Löschfreigabe. Die offenen Erkennungs-Issues #41/#43
werden durch diese Sicherung nicht geschlossen. Produktive v3 bleibt unverändert.

## Abgebrochener automatischer LFS-Nachlauf

Beim ersten Versuch eines Quellsnapshots löste `git archive` unerwartet LFS-
Smudge aus. Der Vorgang wurde beim begonnenen großen P2-Payload abgebrochen.
Zwei vorher fehlende Cacheobjekte (28.509.104 und 21.951.744 Bytes) lagen
danach vollständig vor; ein temporäres P2-Fragment mit 64.022.891 Bytes blieb
erhalten. Dessen vorheriger Teilstand war nicht erfasst, daher wird keine
exakte Gesamttransfermenge erfunden. Das Fragment ist **kein** Backup.
Der [separate Vorfallnachweis](../artifacts/experiment-audit-20261025/smudge-incident.json)
trennt dies vom kontrollierten Downloadbudget. Die endgültigen Quellsnapshots
wurden aus rohen `git cat-file`-Blobs erzeugt, ohne weitere LFS-Nachladung.

## Wiederherstellung und Prüfprogramme

```bash
# Kleine Datenpakete bewusst wählen; kein pauschales git lfs pull nötig.
# Für einen neuen reinen Code-/Doku-Clone vorab GIT_LFS_SKIP_SMUDGE=1 setzen.
git lfs pull --include 'artifacts/experiment-code-snapshots-20261025.tar.zst,artifacts/linda-reference-data-20261025.tar.zst,artifacts/linda-reference-images-20261025.tar.zst'
python3 review/archive_artifacts.py check artifacts/experiment-code-snapshots-20261025.manifest.json
python3 review/archive_artifacts.py check artifacts/linda-reference-data-20261025.manifest.json
python3 review/archive_artifacts.py check artifacts/linda-reference-images-20261025.manifest.json
```

In einen **neuen separaten Ordner** entpacken, nicht über einen Arbeitsbaum.
Die Tar-Pfade liegen unter `experiments/source-snapshots-20261025/` und
`experiments/linda-reference-20261025/`. Die Linda-Replays aus dem restaurierten
PR50-Quellstand verwenden das restaurierte Runarchiv, `videofaelle.json` und
`visuelle-pruefung.json`. Für die restaurierte PR51-Probe kommen die erhaltenen
Bild-JPEGs und der separat hashgeprüfte Localizer-Checkpoint hinzu.

`review/experiment_storage_audit.py` prüft LFS-Zeiger und begrenzte frische
HTTP-Downloads; `experiment_archive_restore.py` entpackt diese separat und
prüft Mitgliedshashes; `experiment_source_inventory.py` liest ausschließlich
die dokumentierten lokalen Quellen. Es gibt keinen Scheduler, Hintergrunddienst,
neue Datenbank oder Archivierungsplattform. Drei synthetische Tests sichern
Zeigerformat und Objekt-Deduplizierung; reale Hash-/Restore-Nachweise sind die
maßgebliche Datenprüfung.
