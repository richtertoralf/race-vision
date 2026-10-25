# Fremdkomponenten und Lizenzen

## Auswahlgrundsatz seit 2026-10-25

Aktueller Einsatz: privates Repository, Eigenbetrieb auf eigenen Computern/VMs,
möglicher kommerzieller Sportveranstaltungsbetrieb, derzeit keine Weitergabe.
Eine spätere Veröffentlichung bleibt möglich. Technische Eignung und belegte
Erkennungsqualität haben Priorität. MIT/BSD/Apache werden bevorzugt, GPL,
LGPL, AGPL und eigene Modelllizenzen aber nicht pauschal ausgeschlossen.

Jedes konkrete Artefakt wird eingeordnet: (1) ohne wesentliche zusätzliche
Einschränkungen nutzbar, (2) unter benannten Bedingungen nutzbar, (3) nur für
bereits lizenzierte Experimente bei offenen weiteren Fragen oder (4) Rechte
ungeklärt / konkreter Einsatz ausgeschlossen. Code, Gewichte, Trainingsdaten
und wesentliche Abhängigkeiten sind getrennt zu betrachten.

Kommerzielle Nutzung allein erzwingt bei GPL/AGPL keine kostenpflichtige
Lizenz. Bei Weitergabe sind die jeweiligen Quellcode-/Lizenzpflichten zu
prüfen; bei relevanten modifizierten AGPL-Versionen zusätzlich §13 für
Netzwerknutzer. Ein privates Repository hebt diese Pflichten nicht auf.
Non-Commercial-Modellklauseln können dagegen auch Eigenbetrieb bei bezahlten
Veranstaltungen betreffen. Neue Modelle und schwere Abhängigkeiten werden
weiterhin erst nach begründeter Komponentenentscheidung übernommen.

Die [Linda-Recherche](docs/BIB_OPEN_SOURCE_20261025.md) enthält die
szenariobezogene Gegenüberstellung, Primärquellen und offenen Fragen. Diese
Regel ersetzt die frühere pauschale Copyleft-Ausschlussregel; sie ist keine
rückwirkende Freigabe ungeprüfter Gewichte oder Daten.

Geprüft am 2026-09-20 (M1), erneut geprüft am 2026-09-20 für M2 und für M3a.
Am 2026-09-23 nachgetragen: BIB-Localizer `feasibility_v1` und der
Textdetektor des Localization-Smoke-Tests – beide wurden verwendet, bevor sie
hier eingetragen waren. Am 2026-09-24 für Live Pipeline v1 geprüft: docTR als
optionaler Leser samt mitgezogener Pakete und `PyYAML`.

---

## Bisher nicht eingebundene Kandidaten

| Komponente | Lizenz / Stand | Einordnung |
|---|---|---|
| Ultralytics / Ultralytics YOLO | AGPL-3.0 oder alternative Enterprise-Lizenz | Technisch zulässiger Recherchekandidat. Konkrete Code-/Gewichtskette und Pflichten bei Eigenbetrieb, Netzwerkzugriff und späterer Weitergabe prüfen; keine pauschale Aussage zur Offenlegung des Gesamtsystems. |
| `supervision`, `boxmot` und ähnliche Sammelpakete | Je Revision / Abhängigkeit prüfen | Derzeit nicht benötigt; eine transitive Detektorabhängigkeit muss separat bewertet werden. |
| `yolox` im ByteTrack-Repository | Apache-2.0 | Wird nicht benötigt, vorhandener Personendetektor ist RT-DETRv2. |

Eine neue Komponente wird erst eingebunden, wenn Nutzen, konkrete Rechte und
Betriebskosten nachvollziehbar sind. Gedeckte isolierte Experimente sind nach
dieser Prüfung möglich, auch bei Copyleft.

---

## Detektor

**RT-DETRv2, ResNet-18 (`rtdetr_v2_r18vd`)**

| | |
|---|---|
| Modellarchitektur | RT-DETRv2 (Lv et al., 2024, arXiv:2407.17140), Weiterentwicklung von RT-DETR (arXiv:2304.08069) |
| Referenzimplementierung | <https://github.com/lyuwenyu/RT-DETR> — **Apache-2.0** |
| Verwendete Implementierung | `transformers`, Klasse `RTDetrV2ForObjectDetection` — <https://github.com/huggingface/transformers> — **Apache-2.0** |
| Gewichte | <https://huggingface.co/PekingU/rtdetr_v2_r18vd> — **Apache-2.0** (laut Model Card und Repository-Metadaten) |
| Revision | fest auf `5650961749fa93567c0d46fc7f43ea4f9e914107` (Stand 2025-02-06, `model.safetensors` sha256 `d18309d0d7ea5704…`, 78 MB), `DEFAULT_REVISION` in `racevision/detection.py`. Mit dieser Revision liefen alle Messungen und Tests; ohne Festlegung lüde jede Neuinstallation den dann aktuellen Stand von `main`. Nur für das Standardmodell; ein anderes Modell über `--model` lädt dessen `main`. |
| Herausgeber der Gewichte | `PekingU`, die Organisation der RT-DETR-Autoren |
| Trainingsdaten | COCO 2017, 80 Klassen. Genutzt wird ausschließlich Klasse 0, `person`. |
| Alternative | `PekingU/rtdetr_v2_r34vd`, ebenfalls Apache-2.0, über `--model` wählbar |

Zu COCO: der Datensatz selbst steht unter CC BY 4.0 und enthält Bilder mit
eigenen Rechten. Die daraus trainierten und unter Apache-2.0 veröffentlichten
Gewichte werden hier als Binärartefakt unter der vom Herausgeber angegebenen
Lizenz verwendet. Das ist die branchenübliche Praxis und entspricht der
ausdrücklichen Lizenzangabe des Herausgebers.

---

## Rollenklassifikation (visuell)

**SigLIP 2, Base, Patch 16, 224 px (`siglip2-base-patch16-224`)**

| | |
|---|---|
| Verfahren | SigLIP 2 (Tschannen et al., 2025, arXiv:2502.14786), aufbauend auf SigLIP (arXiv:2303.15343) |
| Referenzimplementierung | <https://github.com/google-research/big_vision> — **Apache-2.0** |
| Verwendete Implementierung | `transformers`, geladen über `AutoModel` (`SiglipModel`) — <https://github.com/huggingface/transformers> — **Apache-2.0** |
| Gewichte | <https://huggingface.co/google/siglip2-base-patch16-224> — **Apache-2.0** (Angabe im YAML-Kopf der Model Card *und* in den Repository-Metadaten der Hub-API) |
| Herausgeber der Gewichte | `google` |
| Größe | 1,5 GB `model.safetensors`, rund 1,1 GB Arbeitsspeicher im Betrieb |
| Verwendung | Zero-Shot: wenige Personenausschnitte je Track gegen Textbeschreibungen der Rollen. Kein eigenes Training, kein Fine-Tuning. |

Die Lizenzangabe wurde an beiden Stellen geprüft:

```bash
curl -s https://huggingface.co/api/models/google/siglip2-base-patch16-224 \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["cardData"]["license"])'
curl -sL https://huggingface.co/google/siglip2-base-patch16-224/raw/main/README.md | head -3
```

Beide melden `apache-2.0`.

Der Tokenizer ist der Gemma-Tokenizer, der als `tokenizer.json` im selben
Repository unter derselben Lizenz liegt und über das bereits vorhandene Paket
`tokenizers` (Apache-2.0) geladen wird. **Keine** zusätzliche Abhängigkeit,
insbesondere kein `sentencepiece`.

### Geprüfte und verworfene Alternativen

| Komponente | Lizenz | Bewertung |
|---|---|---|
| OpenAI CLIP (`openai/clip-vit-*`) | MIT (Code und Gewichte) | Wäre zulässig. SigLIP 2 ist neuer, im Zero-Shot deutlich stärker und ebenfalls Apache-2.0 — deshalb SigLIP 2. |
| OpenCLIP mit LAION-Gewichten | MIT bzw. CC-BY-4.0 je Gewicht | Lizenz je Prüfpunkt unterschiedlich, teils uneindeutig. Nicht verwendet. |
| Ultralytics-Klassifikatoren (YOLO-cls) | AGPL-3.0 | Historisch nicht gewählt; heute bei technischer Eignung szenariobezogen zu prüfen, siehe Auswahlgrundsatz. |
| Pose- oder ReID-Modelle für die Rollentrennung | Modellabhängig | Gehören nicht zu M2; Rechte konkreter Gewichte statt ganzer Modellklassen prüfen. |

---

## BIB-Localizer (`feasibility_v1`)

| | |
|---|---|
| Ausgangsmodell | `PekingU/rtdetr_v2_r18vd`, dieselben Apache-2.0-Gewichte wie der Detektor oben |
| Verwendete Implementierung | `transformers`, `RTDetrV2ForObjectDetection` – **Apache-2.0** |
| Eigenes Training | Feinjustierung auf eigenen BIB-Box-Annotationen ([docs/BIB_DATASET.md](docs/BIB_DATASET.md)); Gewichte unter `review/bib_runs/feasibility_v1/best/` (Git LFS) |
| Status | Machbarkeitsmodell, offline; nicht Teil der Pipeline |

Die Modelllizenz ist unproblematisch. **Offen** ist die Frage nach den
Rechten am Trainingsmaterial: Die Crops stammen aus eigenen Aufnahmen und aus
einem öffentlich verfügbaren YouTube-Video (Herbstcross Sayda). Das ist nicht
Gegenstand dieser Lizenzprüfung und vor einer kommerziellen Verwendung des
Modells zu klären. Die Holdout-Videos werden nur zur Evaluation verwendet.

---

## docTR (Smoke-Test, OCR-Versuch, Leser im Livedienst)

| | |
|---|---|
| Paket | `python-doctr` 1.1.0 – **Apache-2.0** (Paketmetadaten und `LICENSE` im Repository <https://github.com/mindee/doctr>) |
| Modelle | Field Baseline 0.1.3: `db_mobilenet_v3_large` @384 + `parseq`; historischer Livedienst/OCR-Versuch: `db_resnet50` + `parseq` |
| Gewichte | vom Herausgeber Mindee über `doctr-static.mindee.com` bereitgestellt, von docTR beim ersten Gebrauch geladen |
| Verwendung | optionale Abhängigkeit `requirements-ocr.txt`; Leser `racevision/doctr_reader.py` im Livedienst (`bib.extractor: doctr`), experimentell |

**Offen:** Für die vortrainierten Gewichte gibt es keine eigene
Lizenzangabe; das Repository erklärt „Distributed under the Apache 2.0
License“. Welche Daten zum Training dienten und ob die Gewichte ausdrücklich
unter Apache-2.0 stehen, ist nicht geprüft. Vor einem kommerziellen Einsatz
beim Herausgeber klären; bis dahin gilt docTR hier als experimenteller Leser.

Mitgezogene Pakete von docTR: `torchvision` 0.27.1+cpu (BSD-3-Clause), `opencv-python`
(Apache-2.0), `shapely` (BSD-3-Clause), `pypdfium2` (Apache-2.0/BSD-3-Clause),
`rapidfuzz` (MIT), `langdetect` (MIT/Apache-2.0), `h5py` (BSD-3-Clause),
`anyascii` (ISC), `validators` (MIT), `pyclipper` (MIT), `onnx` (Apache-2.0),
`protobuf` (BSD-3-Clause), `ml_dtypes` (Apache-2.0). Das Rad von
`opencv-python` bringt FFmpeg-Bibliotheken (LGPL-2.1+) und Qt5 (LGPL-3.0) als
gemeinsame Bibliotheken mit; sie werden dynamisch geladen und unverändert
verwendet – Weak Copyleft ohne Wirkung auf den Race-Vision-Code, wie bei
ffmpeg unten.

---

## Tracker

**ByteTrack**

| | |
|---|---|
| Verfahren | ByteTrack (Zhang et al., 2021, arXiv:2110.06864) |
| Referenzimplementierung | <https://github.com/ifzhang/ByteTrack> — **MIT** |
| Verwendete Implementierung | eigener Nachbau in `racevision/tracking/` |

Der Tracker ist hier eigenständig ausgeschrieben statt eingebunden. Gründe:

* das Original-Repository bringt YOLOX, `cython_bbox` und eine Trainingsumgebung
  mit, von denen nichts gebraucht wird,
* der eigentliche Algorithmus ist klein und soll nachvollziehbar bleiben,
* die Schwellenwerte müssen für dieses Material ohnehin nachjustiert werden.

Das zugrundeliegende Kalman-Filter-Modell stammt aus derselben Linie
(SORT → DeepSORT → ByteTrack), ebenfalls MIT.

---

## Laufzeitabhängigkeiten

| Paket | Version | Lizenz |
|---|---|---|
| `torch` (CPU-Build) | 2.12.1+cpu | BSD-3-Clause |
| `transformers` | 5.17.0 | Apache-2.0 |
| `numpy` | 2.5.3 | BSD-3-Clause |
| `scipy` | 1.18.1 | BSD-3-Clause |
| `pillow` | 12.3.0 | MIT-CMU |
| `PyYAML` | 6.0.3 | MIT (`race-vision.yml`; zuvor schon mittelbar über `transformers` installiert) |

M2 hat **keine** neue Laufzeitabhängigkeit gebracht. Die visuelle
Rollenklassifikation läuft über dasselbe `transformers`/`torch`, das der
Detektor schon benutzt.

**M3a (BIB-Eignung und Kandidatenframes) ebenfalls nicht.** Diese Stufe liest
die Ausgabe eines abgeschlossenen M2.1-Laufs, holt die Originalframes über das
ohnehin vorhandene `ffmpeg` und schneidet mit `numpy` aus. Geschrieben wird mit
`pillow`, die Übersichtsseite ist statisches HTML ohne Bibliothek. Kein neues
Modell, keine neuen Gewichte, kein neues Paket — und damit auch nichts neu zu
prüfen.

Für die BIB-Lokalisierung und eine spätere Zifferlesung gilt das nicht: dort
kommen Modelle und Gewichte hinzu. Deren Lizenz wird **vor** der ersten
Verwendung geprüft und hier eingetragen. Gedeckte isolierte Experimente sind nach Prüfung möglich;
die experimentelle Kennzeichnung ersetzt keine Nutzungsrechte. Für `feasibility_v1` und den docTR-Smoke-Test
ist das nachträglich geschehen (siehe oben).

Mitgezogene Abhängigkeiten dieser Pakete sind MIT, BSD, ISC, Apache-2.0 oder
PSF — mit zwei Ausnahmen:

| Paket | Lizenz | Bewertung |
|---|---|---|
| `certifi` | MPL-2.0 | Weak Copyleft auf **Dateiebene**. Betrifft nur geänderte Dateien des Pakets selbst, nicht den übrigen Code. Wird unverändert verwendet. Unkritisch für den kommerziellen Einsatz. |
| `tqdm` | MPL-2.0 AND MIT | Wie oben. Reine Fortschrittsanzeige, wird unverändert verwendet. |

Beide sind mittelbare Abhängigkeiten von `huggingface_hub` und nur für das
einmalige Herunterladen der Gewichte nötig.

Die Tabelle beschreibt den historischen Paketstand; sie ist keine
Ausschlussregel für künftige GPL-/AGPL-Komponenten. Der separat aufgerufene
FFmpeg-Build und native Bibliotheken sind gesondert zu prüfen (siehe unten).

---

## ffmpeg

Dekodierung und Kodierung laufen über die **externen Programme** `ffmpeg` und
`ffprobe`, die über eine Pipe angesprochen werden.

Das ist eine bewusste Entscheidung: `ffmpeg` wird je nach Build unter LGPL-2.1
oder GPL-2.0 ausgeliefert, und `libx264` ist GPL. Als eigenständiger Prozess,
der über die Kommandozeile aufgerufen wird, entsteht keine Verknüpfung mit dem
Code von `race-vision` und damit keine Copyleft-Wirkung auf dieses Projekt.

Aus demselben Grund wird `opencv-python` **nicht** verwendet: dessen Wheels
enthalten mitgelieferte FFmpeg-Bibliotheken, die in den eigenen Prozess geladen
werden. OpenCV selbst ist zwar Apache-2.0, die Verteilungsfrage wäre aber
zusätzlich zu klären. Für Dekodieren, Kodieren und Zeichnen genügen `ffmpeg` als
Programm und `pillow`.

Wer das ausgegebene Debugvideo weitergeben will, sollte den H.264-Encoder des
eigenen `ffmpeg`-Builds prüfen. Für ein internes Entwicklungsartefakt spielt das
keine Rolle.

---

## Prüfvorgehen

1. Repository-Lizenz der Referenzimplementierung gelesen (`LICENSE` im Repo).
2. Lizenz der konkret eingebundenen Implementierung gelesen.
3. Lizenzangabe der Modellgewichte auf der Model Card und in den
   Repository-Metadaten geprüft.
4. Lizenzangaben aller installierten Pakete maschinell ausgelesen und einzeln
   bewertet.

Die installierten Lizenzangaben lassen sich jederzeit nachsehen:

```bash
.venv/bin/python - <<'PY'
from importlib.metadata import metadata, distributions
for name in sorted({d.metadata["Name"] for d in distributions() if d.metadata["Name"]}):
    m = metadata(name)
    print(f"{name:22s} {m['Version']:12s} {m.get('License-Expression') or m.get('License') or ''}")
PY
```
