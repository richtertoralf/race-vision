# BIB-Box-Annotation und Datensatz

## Teilweise lesbare Nummern

Das Nummernfeld akzeptiert `?` für genau eine unbekannte Ziffer: `?49`,
`4?9` oder `49?`. Bei teilweise lesbarer Ziel-BIB „lesbar“ wählen und
die bekannte Ziffernfolge mit Platzhalter eintragen. Mindestens eine
bekannte Ziffer je Alternative ist erforderlich; vollständig unlesbare
BIB bleiben „nicht lesbar“. Bekannte Alternativen können weiterhin mit
`/` getrennt werden. Eine gespeicherte Teilnummer ist eine vollständige
Annotation der Unsicherheit, keine eindeutig bestätigte Startnummer.
In der Live-v2-Auswertung dürfen Teilnummern keinen exakten richtigen
Treffer bestätigen; sie werden getrennt als teilweise lesbar behandelt.

Primärer Ort für die menschliche BIB-Box-Annotation und den daraus erzeugten
Trainings- und Evaluationsdatensatz: Arbeitsliste, Annotationsregeln,
Validierung, Deduplizierung, Split, COCO-Export und Archiv. Training und
Evaluation des Localizers stehen in [BIB_LOCALIZATION.md](BIB_LOCALIZATION.md).

**Stand:** implementiert und abgeschlossen für `bib-dataset-v1`. Die Pipeline
selbst liest diesen Datensatz nicht; er ist Entwicklungs- und
Evaluationsmaterial.

## Ablauf

```text
M3a-Crops vorhandener Läufe
  → review/annotation_worklist.py      Arbeitsliste (review/annotation_worklist.json)
  → /annotate im Review-Server         menschliche Boxen (review/bib_box_ground_truth.json)
  → review/bib_dataset.py              Validierung, Deduplizierung, Split, COCO
  → review/bib_coco/{train,val,test}.json und review/annotation_split_v1.json
  → artifacts/bib-dataset-v1.tar.zst   Bilder als Archiv mit Prüfsummen-Manifest
```

Arbeitsliste und Annotationsdatei sind das unveränderte Protokoll der
manuellen Arbeit. `bib_dataset.py` liest beide nur und erzeugt ausschließlich
abgeleitete Dateien.

## Arbeitsliste

`review/annotation_worklist.py` wählt aus bereits vorhandenen M3a-Läufen
(`--m3a`, Seed `20260921`, Zielgröße 250, höchstens 2 Bilder je Track) und
erkennt oder dekodiert nichts neu. Zwei Pools:

- `m3a_candidate`: reguläre M3-Kandidaten `bib_eligible`er Tracks,
- `localization_smoke`: zusätzliche Bilder desselben Tracks aus dem
  Localization-Smoke-Test ([BIB_LOCALIZATION.md](BIB_LOCALIZATION.md)),
  nur für mehr zeitliche Vielfalt innerhalb weniger Tracks.

Die vorhandenen M3a-Läufe stammen aus der Zeit vor `SourceContext`; deshalb
bleiben `source_id`/`run_id` in der Arbeitsliste `null`, statt sie zu
erfinden. `crop_bbox` wird über `racevision.bib.crop_box` aus der
Rohbeobachtung neu berechnet. Jeder Eintrag trägt das reale Quellvideo, weil
mehrere Szenen aus demselben Video stammen.

## Annotation (`/annotate`)

Die Seite `/annotate` des Review-Servers zeigt die Arbeitsliste Bild für Bild
(Bedienung: [review/README.md](../review/README.md)). Direktlink:
`/annotate?key=<szene>/<crop>`.

Klasse `bib`: die sichtbare, nummerntragende Startnummernfläche – keine
einzelnen Ziffern, kein Sponsorentext, nicht pauschal das ganze Trikot. Boxen
sind achsenparallel, in unskalierten Crop-Pixelkoordinaten, dieselbe
Konvention wie `crop_bbox`.

| Zustand | Bedeutung |
|---|---|
| `boxes` | mindestens eine Box gesetzt |
| `no_bib_visible` | keine BIB sichtbar; keine Boxen erlaubt |
| `unclear` | nicht sicher zu entscheiden; keine Boxen erlaubt |
| kein Eintrag | noch nicht annotiert – nicht dasselbe wie `no_bib_visible` |

Annotiert wird **jede** sichtbare BIB im Crop, auch die einer Nachbarperson.
Das Feld `target_track` an einer Box existierte im Datenmodell, die Oberfläche
bot es für `bib-dataset-v1` aber nicht an; es ist nur bei 2 von 238 Boxen
gesetzt. Dieser Datensatz enthält also keine verlässliche Zuordnung
BIB → Person. Automatische Detektorregionen werden auf der Seite bewusst nicht
angezeigt, damit sie die Annotation nicht beeinflussen.

## Annotationssätze und Schema

Neben der ursprünglichen Arbeitsliste kann es weitere **Annotationssätze**
geben: `review/annotation_sets/<name>/worklist.json`, die Urteile daneben in
`ground_truth.json`, geöffnet über `/annotate?set=<name>`. Eine Arbeitsliste
kann ein Schema verlangen:

| Schemafeld | Wirkung |
|---|---|
| `require_owner` | jede Box braucht `target_track`: `true` = BIB der Zielperson, `false` = BIB einer anderen Person |
| `require_readability` | jede Box der Zielperson braucht `readable`: alle Ziffern sicher lesbar (`true`) oder nicht (`false`) |
| `require_number` | jede lesbare Box der Zielperson braucht `number`: die Startnummer als Ziffern; ist eine Ziffer unsicher, Alternativen mit `/` (z. B. `81/87`) |

**Zielperson** ist die Person in der Tracker-Box, um die der Crop geschnitten
ist; die Oberfläche blendet diese Box gestrichelt ein. Zusätzlich kann ein
Bild als `box_error` markiert werden, wenn die Tracker-Box nicht im
Wesentlichen eine Person umfasst. Ein Bild ist erst **vollständig**, wenn
alle vom Schema verlangten Angaben gesetzt sind; die Fortschrittsanzeige zählt
unvollständige Bilder getrennt. Ein **Vergleichsbild** (Eintrag ohne
`person_in_crop` in einem Satz mit `require_owner`) ist nur vollständig, wenn
die Bemerkung eine Entscheidung enthält („gleich“/„selbe“, „verschieden“ oder
„unklar“); darauf gezeichnete Boxen sind dafür weder nötig noch ausreichend.
Der Server berechnet `complete` beim Laden der Arbeitsliste neu, sodass auch
vor dieser Regel gespeicherte Einträge richtig angezeigt werden; in
`ground_truth.json` wird der Wert erst beim nächsten Speichern des Bildes
aktualisiert. Ohne Schema verhält sich die ursprüngliche Liste unverändert.

Regeln für Sätze mit Schema:

- jede BIB einzeichnen, deren Nummernfläche wenigstens teilweise im Crop zu
  sehen ist; die Box umfasst den sichtbaren Teil,
- `kein BIB sichtbar` nur, wenn im ganzen Crop keine BIB zu sehen ist –
  auch keine einer anderen Person,
- `unclear`, wenn nicht zu entscheiden ist, ob eine Fläche eine BIB ist.

## Validierung

`bib_dataset.py` meldet alle gefundenen Fehler und bricht ab, sobald einer
davon vorliegt:

- Bild der Arbeitsliste nicht annotiert, oder Annotation ohne
  Arbeitslisteneintrag,
- unbekannter Zustand; `boxes` ohne Box oder Box bei anderem Zustand,
- Bilddatei fehlt; Box ohne Fläche oder außerhalb der **tatsächlichen**
  Bildmaße (aus der Datei gelesen, nicht aus Metadaten).

## Deduplizierung und Track-Gruppen

Benannte Szenen und der zugehörige Volllauf („full“) desselben Videos erzeugen
unabhängige Track-Kennungen für denselben realen Moment. Deshalb:

- **SHA-256 je Bild**: bytegleiche Crops werden zu einer Gruppe.
- **Kanonische Auflösung**: Die benannte Szene bleibt, die „full“-Seite fällt
  weg und wird als `merged_duplicates` vermerkt (dieselbe Regel wie in der
  Arbeitsliste).
- **Track-Gruppen**: Steuert die weggefallene Seite weitere, nicht duplizierte
  Bilder bei, bleiben diese im Datensatz, ihr Track wird für den Split aber mit
  dem Track der behaltenen Seite verschmolzen.

## Split

Ganze Track-Gruppen werden reproduzierbar (Seed `20260921`) auf train/val/test
verteilt; jeder Split enthält positive und `no_bib_visible`-Bilder. Geprüft
wird, dass kein Hash-Duplikat und kein Track über mehrere Splits verteilt ist.

**Grenze:** Gruppiert wird nach Track, nicht nach Quellvideo oder
Veranstaltung. Alle drei Quellen kommen in train, val und test vor. Der
Testsatz misst Generalisierung innerhalb dieser Quellen, nicht auf neuen
Quellen; dafür gibt es Holdout-Tests ([HOLDOUT_V1.md](HOLDOUT_V1.md)).
Zeitlich benachbarte, aber nicht bytegleiche Bilder derselben Person aus
verschiedenen Szenen desselben Videos werden nur erkannt, soweit sie über
bytegleiche Duplikate verbunden sind.

## COCO-Export

`review/bib_coco/{train,val,test}.json`, eine Kategorie `bib` (`id` 1; das
Training bildet sie auf Label 0 ab). `bbox` im COCO-Format `[x, y, w, h]` in
Crop-Pixeln, `file_name` = `<szene>/<crop>` relativ zum M3a-Verzeichnis.
Provenienz je Bild: `scene`, `track_id`, `timestamp`, `frame`, `video`,
`sport`, `crop_pool`, gegebenenfalls `merged_duplicates`.

## Aktuelle Zahlen (`bib-dataset-v1`)

| | Bilder | davon ohne BIB | Boxen |
|---|---:|---:|---:|
| train | 168 | 21 | 161 |
| val | 36 | 5 | 35 |
| test | 36 | 4 | 36 |
| gesamt | 240 | 30 | 232 |

Annotiert wurden 243 Bilder (213 `boxes`, 30 `no_bib_visible`, 0 `unclear`);
drei bytegleiche Paare wurden kanonisch aufgelöst. Quellen: Crosslauf
Bräunsdorf, Rollski Oederan (Live-Aufnahmen), Herbstcross Sayda (YouTube),
alle 1280×720.

## `holdout-v1-bibs`

Annotationssatz für die Bewertung auf den Holdout-Quellen
([BIB_EVALUATION.md](BIB_EVALUATION.md)); gezogen mit
`review/holdout_bib_gt_sample.py`, **ohne jede Modellausgabe**, damit er
für den Vergleich künftiger Modelle nicht zugunsten oder zulasten von
`feasibility_v1` verzerrt ist.

- **Population:** alle Tracks von `holdout_v1`, die mindestens ein Bild nach
  der unveränderten M3-Bildregel haben (Schichten `reference`,
  `role_blocked`, `lifecycle_blocked`), oder mindestens ein Bild mit
  10–18 % Personenhöhe unter derselben Regel ohne Größenuntergrenze
  (`small_only`).
- **Schichtung:** Quelle × dev/test (Segmentgruppen) × Pipeline-Schicht;
  einfache Zufallsstichprobe je Zelle, Seed im Manifest. Je Zelle test:
  24/24/6/16 Tracks, dev: 12/12/4/10 (`reference`/`role_blocked`/
  `lifecycle_blocked`/`small_only`), soweit vorhanden.
- **Bilder je Track:** zufällig, zwei je Track – bei geometrisch geeigneten
  Tracks eines ≥ 18 % und, falls vorhanden, eines mit 10–18 % (sonst ein
  zweites ≥ 18 % mit mindestens 0,5 s Abstand); bei `small_only` zwei mit
  10–18 %. So gibt es Größenvergleiche innerhalb derselben Person.
- **Crops:** Geometrie wie M3 (`racevision.bib.crop_box`), unskaliert.
- **Verblindung:** Die Oberfläche zeigt weder Quelle, Segment, Split, Schicht
  noch Rolle; die Reihenfolge ist über alles gemischt.
- **Ablage:** `worklist.json` (Stichprobe, Populationsgrößen, Herkunft mit
  Prüfsummen, Code-Stand, Seed), Crops als Archiv
  `artifacts/holdout-v1-bibs-crops.tar.zst`, Urteile in `ground_truth.json`.
- **Ablauf der Annotation:** Im ersten Durchgang (2026-09-23) zeigte der
  Knopf „kein BIB sichtbar“ keine sichtbare Rückmeldung. Bilder ohne BIB
  blieben deshalb leer; bei der Annotation wurde danach bestätigt:
  leer = kein BIB sichtbar. Diese 258 Bilder wurden als `no_bib_visible`
  nachgetragen; jeder Eintrag trägt einen Vermerk in `note`. Zuordnung und
  Lesbarkeit der Boxen fehlten im ersten Durchgang und werden in einem
  zweiten Durchgang ergänzt.

## `holdout-v1-bibs-dev2`

Erweiterung des dev-Teils von `holdout-v1-bibs`, gezogen mit
`review/holdout_bib_gt_dev2_sample.py`, Design eingefroren vor dem Ziehen und
vor jedem Urteil.

- **Warum:** dev enthielt 45 Ziel-BIBs, davon 18 lesbar – zu wenig für eine
  Modellwahl, die Unterschiede unter etwa 20 Prozentpunkten erkennen soll
  ([BIB_BASELINE_V1.md](BIB_BASELINE_V1.md)). Zusätzlich wird die Nummer
  erfasst, damit auch das Lesen messbar ist ([OCR_PROBE_V1.md](OCR_PROBE_V1.md)).
- **Population und Regeln:** wie `holdout-v1-bibs`, nur dev-Segmente, ohne
  Modellausgabe, gleiche Bildregel, Crop-Geometrie und Verblindung.
- **Neue Tracks:** einfache Zufallsstichprobe je Zelle ohne die bereits in
  `holdout-v1-bibs` enthaltenen Tracks; je Quelle bis zu 40 `reference`,
  45 `role_blocked`, 20 `small_only` Tracks (soweit vorhanden), zwei Bilder
  je Track wie bisher. `lifecycle_blocked` wird nicht erweitert.
- **Rollski `reference`:** auf dev bereits vollständig gezogen (12 von 12);
  stattdessen zwei weitere zufällige Bilder je Track, mindestens 0,5 s von
  jedem bereits verwendeten Bild desselben Tracks entfernt (`extra_frame`).
- **Auswertung:** dev-Kennzahlen werden über `holdout-v1-bibs` dev und
  `holdout-v1-bibs-dev2` gemeinsam berichtet, Bootstrap über Tracks (ein Track
  kann in beiden Sätzen vorkommen). test bleibt unverändert.
- **Schema:** Zielperson/andere Person, Lesbarkeit und Nummer.

## Archiv und Reproduzierbarkeit

`artifacts/bib-dataset-v1.tar.zst` (Git LFS) enthält genau die 240 Bilder;
`artifacts/bib-dataset-v1.manifest.json` nennt SHA-256 und Split je Bild.
Damit bleibt der Datensatz auch ohne die ursprünglichen M3a-Arbeitsbäume
prüfbar. Die Quellvideos des Datensatzes liegen in Git LFS.

Wiederherstellen in die gemeinsame Datenablage, die `bib_train.py`,
`bib_eval.py` und `bib_dataset.py` ohne `--image-root`/`--m3a` verwenden
(`$RACE_VISION_DATA`, Standard `~/race-vision-data`):

```bash
git lfs pull --include artifacts/bib-dataset-v1.tar.zst
mkdir ~/race-vision-data/bib-dataset-v1
zstd -dc artifacts/bib-dataset-v1.tar.zst | tar -x -C ~/race-vision-data/bib-dataset-v1
```

`bib_train.py` und `bib_eval.py` laufen damit vollständig. `bib_dataset.py`
bricht in der Validierung ab: Die drei in der Arbeitsliste verbliebenen
byte-gleichen `m2.1-full-rollski-oederan`-Duplikate sind nicht im Archiv. Ein
Neuaufbau des Datensatzes braucht den vollständigen M3a-Lauf, ebenso
`annotation_worklist.py` und `localize_smoke.py` (dort `--m3a` ausdrücklich angeben).
