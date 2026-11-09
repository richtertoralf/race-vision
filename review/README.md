# review – Sichtungs- und Annotationswerkzeug

Kleine lokale Webanwendung für die Entwicklung von Race Vision: Testvideos
sichten, Ergebnisse von Läufen ansehen und menschliche Urteile erfassen.

Das Werkzeug gehört bewusst **nicht** zum Erkennungskern. Es führt selbst keine
Erkennung aus, sondern liest vorhandene Laufergebnisse und speichert
menschliche Urteile getrennt davon. Diese Urteile sind Entwicklungs- und
Evaluationsmaterial, keine Eingabe der Pipeline.

Begriffe wie Abschnitt, Testlauf, Urteil und Sichtung sind in
[CAPTURE_REGIONS.md](../docs/CAPTURE_REGIONS.md#begriffe-in-monitor-und-review)
festgelegt.

| Seite | Zweck | Primärer Ort der Details |
|---|---|---|
| `/` Videosichtung | Videos bewerten und markieren; bei vorhandenen Laufdaten zusätzlich Track Review | dieses Dokument, [GROUND_TRUTH_REVIEW.md](../docs/GROUND_TRUTH_REVIEW.md) |
| `/annotate` | Urteilsseite, Modus BIB-Box-Annotation: BIB-Boxen auf Crops einer Arbeitsliste zeichnen | [BIB_DATASET.md](../docs/BIB_DATASET.md) |
| `/holdout-review` | Urteilsseite, Modus Holdout-Review: verblindete Fragen zu einer Holdout-Stichprobe | [HOLDOUT_V1.md](../docs/HOLDOUT_V1.md) |

`/annotate` und `/holdout-review` sind eine Seite (`judge.html`, Rahmen
`judge.js`): Liste, Position, Fortschritt, Blättern, „nächstes offenes“,
Sprung („Direkt zu“: Nummer oder Schlüssel), Bemerkung und ←/→ sind
gemeinsam; das Modusskript (`annotate.js` beziehungsweise `holdout_review.js`)
zeigt und speichert ein Element. Datenformate und API sind je Modus unverändert.

**Gemeinsame Dateien:** `racevision/static/common.js` (Elementzugriff,
Elementbau, JSON-Anfragen, Zeitformat, Tastenschutz) und
`racevision/static/race-vision.css` (ein Stylesheet mit gemeinsamen Farbwerten;
Elementregeln je Seite über `body.monitor` beziehungsweise `body.review`) sind
die einzigen Kopien für Live-Monitor und Review-Seiten. Der Review-Server
liefert sie unter `/static/` aus dem installierten Paket aus. Kein Framework,
kein Build-Schritt. Videoauslieferung mit Byte-Ranges, ffprobe und Standbilder liegen
für beide Server in `racevision/media.py` (nur Standardbibliothek; der
Review-Server lädt die Datei direkt, ohne das Modellpaket zu importieren).

**Live-Monitor:** Der Link in der Videosichtung öffnet den vorhandenen
Livedienst auf demselben Rechner am Standardport 8780 (`/monitor`). Bei
abweichendem API-Port die Adresse direkt öffnen. Er zeigt tatsächlich
analysierte Bilder und BIB-Ereignisse aus der Live-API; der Review-Server
bleibt für Offline-Daten zuständig. Einrichtung und Grenzen stehen im
[Livebetrieb](../docs/LIVE.md#browseransicht-am-livedienst).

---

## Start

```bash
python3 review/server.py
```

Danach im Browser öffnen:

```text
http://127.0.0.1:8770            auf dieser Maschine
http://<adresse-des-rechners>:8770   aus dem internen Netz
```

Der Server lauscht standardmäßig auf `0.0.0.0` und ist damit ohne weitere
Schalter auch von anderen Rechnern im internen Netz erreichbar. Beim Start gibt
er beide Adressen aus, die Netzadresse wird dabei automatisch ermittelt. Eine
bestimmte Rechneradresse ist ein Merkmal der jeweiligen Entwicklungsumgebung,
nicht der Anwendung.

Beenden mit `Strg+C`.

Es werden keine externen Abhängigkeiten benötigt, nur Python 3 aus der
Standardinstallation. `ffprobe` wird optional genutzt, um in der Liste die
Laufzeit der Videos anzuzeigen; fehlt es, funktioniert alles Übrige weiterhin.

### Sicherheitshinweis

Das Werkzeug besitzt **keine Authentifizierung**. Wer die Adresse erreicht, kann
alle Videos ansehen und die Bewertungen ändern. Es ist deshalb ausschließlich
für vertrauenswürdige interne Netze gedacht und gehört nicht ins offene
Internet.

Soll der Zugriff auf diese Maschine beschränkt bleiben:

```bash
python3 review/server.py --host 127.0.0.1
```

### Optionen

| Option | Bedeutung | Standard |
|---|---|---|
| `--port` | Port des Webservers | `8770` |
| `--host` | Adresse, auf der gelauscht wird | `0.0.0.0` |
| `--root` | Verzeichnis, das nach Videos durchsucht wird | Repository-Wurzel |
| `--reviews` | Datei für die Bewertungen | `review/reviews.json` |
| `--ground-truth` | Datei für die menschliche Track-Bewertung | `review/track_ground_truth.json` |
| `--m3a` | Verzeichnis mit den M3a-Crops der ursprünglichen BIB-Box-Arbeitsliste | `debug/m3a-candidates` |
| `--holdout-review` | Verzeichnis einer Holdout-Stichprobe mit `manifest.json` | `review/holdout_reviews/holdout_v1_review` |

Die Dateien für BIB-Box-Annotation (`review/annotation_worklist.json`,
`review/bib_box_ground_truth.json`) liegen fest neben `--reviews`.

---

## Videos werden automatisch gefunden

Der Server durchsucht bei jedem Laden der Seite die Repository-Wurzel rekursiv
nach Dateien mit den Endungen `.mp4`, `.mov`, `.mkv`, `.webm` und `.m4v`.

Es gibt keine fest hinterlegte Dateiliste. Neue Aufnahmen erscheinen, sobald sie
im Repository liegen — über die Schaltfläche **Neu einlesen** ohne Neustart des
Servers.

Die Gruppierung in der Seitenleiste folgt der realen Verzeichnisstruktur: das
oberste Verzeichnis unterhalb der Wurzel bildet die Gruppe, also derzeit
`crosslauf` und `rollski`. Sportarten sind nirgends fest codiert.

Übersprungen werden `.git`, `review`, `node_modules`, `__pycache__` sowie alle
versteckten Verzeichnisse.

Die Videodateien werden **nicht kopiert und nicht umgewandelt**. Sie werden
direkt von ihrem Platz im Repository ausgeliefert.

---

## Wo die Bewertungen gespeichert werden

Alles landet in einer lesbaren JSON-Datei:

```text
review/reviews.json
```

Aufbau:

```json
{
  "version": 1,
  "videos": {
    "rollski/finish-live/2026-09-13_08-38-04-673392.mp4": {
      "status": "geeignet",
      "note": "Frontal, Startnummern sehr gut lesbar",
      "updated_at": "2026-09-19T22:56:50+02:00",
      "marks": [
        { "t": 154.2, "note": "BIB 107 frontal", "created_at": "…" },
        { "t": 534.0, "note": "BIB 106 groß im Bild", "created_at": "…" }
      ]
    }
  }
}
```

Mögliche Werte für `status`:

```text
ungeprueft
geeignet
ungeeignet
```

Der Wert wird ohne Umlaut gespeichert, damit sich die Datei bequem mit `grep`,
`jq` und Shell-Werkzeugen weiterverarbeiten lässt. In der Oberfläche steht
weiterhin „Ungeprüft“.

Zwei Eigenschaften der Datei sind beabsichtigt:

* Sie enthält **nur bewertetes Material**. Ein Video ohne Eintrag gilt als
  ungeprüft; wird eine Bewertung vollständig zurückgenommen, verschwindet der
  Eintrag wieder.
* Sie wird atomar geschrieben (erst in eine temporäre Datei, dann umbenannt), ein
  Absturz kann die bisherigen Bewertungen also nicht beschädigen.

Die Datei ist zum Einchecken gedacht — sie ist das eigentliche Ergebnis der
Sichtungsarbeit. Nicht eingecheckt wird `review/.durations.json`, ein reiner
Zwischenspeicher für die per `ffprobe` ermittelten Laufzeiten.

---

## Track Review

Liegen zu einem Video Trackdaten vor — also eine `.jsonl` und eine
`.tracks.jsonl` neben einem `debug/*.mp4` —, erscheint zusätzlich der Bereich
**Track Review**. Dort lässt sich festhalten, was ein *Mensch* sieht: ob eine
verfolgte Person ein Sportler ist, ob die Spur kaputt ist, und ob irgendwo ein
Sportler ganz ohne Track läuft.

Die automatischen Dateien werden dabei **nur gelesen**. Die menschlichen
Urteile landen getrennt in `review/track_ground_truth.json`.

Was nicht bewertet wurde, ist kein Fehler: eine Sichtung darf jederzeit
abgebrochen werden, und unbewertete Tracks gehen in keine Quote ein.

Einzelheiten: [`../docs/GROUND_TRUTH_REVIEW.md`](../docs/GROUND_TRUTH_REVIEW.md).

Der Bereich bringt **keine** zusätzlichen Tastenkürzel mit — es bleibt bei den
vier unten genannten.

---

## Entfernte Experimentansichten

Mit [#86](https://github.com/richtertoralf/race-vision/issues/86) wurden
Oberflächen abgeschlossener Experimente entfernt; zuletzt enthalten in
`6d12ef9`. Ergebnisse, Daten und Berichte bleiben erhalten:

| Ansicht | Grund | Ergebnisse |
|---|---|---|
| M3a-Eignung in der Videosichtung (`bibresults.py`) | beruhte auf „es gibt noch keine BIB-Erkennung“; durch Live-Lesungen und Monitor überholt | [BIB_CANDIDATES.md](../docs/BIB_CANDIDATES.md) |
| Localization-Smoke-Ansicht und `/api/localization` | Smoke-Test abgeschlossen | [BIB_LOCALIZATION.md](../docs/BIB_LOCALIZATION.md); Urteile in `review/localization_ground_truth.json` unverändert |
| `/e2e` (`e2e_view.py`) | Offline-Viewer des E2E-Crosslaufs; Live-Läufe zeigt der Monitor | [E2E_CROSSLAUF_V1.md](../docs/E2E_CROSSLAUF_V1.md); Laufdaten unter `review/e2e_runs/` und `artifacts/` |
| `ski_ocr.html`, `ski_ocr_regions.html` | Skilanglauf-OCR-Versuch abgeschlossen | [SKI_START_TEST_V1.md](../docs/SKI_START_TEST_V1.md); Betreiberurteile im Archiv |

Wiederherstellen bei Bedarf, etwa `git show 6d12ef9:review/static/e2e.js`.

Welche Ergebnisse der Kern liefert und was Consumer entscheiden, steht in
[`../docs/PIPELINE.md`](../docs/PIPELINE.md#verantwortung-der-ausgabe). Review
bleibt Abnehmer von Entwicklungsartefakten und ist keine öffentliche Live-API;
Debugzustände und menschliche Labels gehören nicht in den Beobachtungsvertrag.

---

## BIB-Box-Annotation

Modus der Urteilsseite unter `/annotate`. Sie zeigt die Bilder aus
`review/annotation_worklist.json` nacheinander; Boxen werden direkt im Bild
gezogen, verschoben und in der Größe verändert. Der Zustand eines Bildes ist
`boxes`, `no_bib_visible` oder `unclear`; gespeichert wird in
`review/bib_box_ground_truth.json`. Automatische Detektorregionen werden
bewusst nicht angezeigt. Direktlink: `/annotate?key=<szene>/<crop>`.

Weitere Annotationssätze unter `review/annotation_sets/<name>/` öffnet
`/annotate?set=<name>`. Der aktuelle Satz steht im Kopf und in der
Fortschrittszeile; die Leiste über der Statuszeile zeigt alle Sätze mit
„fertig/gesamt“ und Fortschrittsbalken (✓ und grün, wenn vollständig), ein
Klick wechselt den Satz. Verlangt ein
Satz ein Schema, blendet die Seite die Zielperson gestrichelt ein und fragt je
Box „Zielperson“ oder „andere Person“ sowie bei der Zielperson „lesbar“ oder
„nicht lesbar“ (Ankreuzfelder unter jeder Box), bei lesbarer Ziel-BIB auf
Wunsch des Satzes auch die Nummer (Eingabefeld, Enter speichert). „nächstes
offenes Bild“ springt zu unannotierten oder unvollständigen Bildern, „Direkt
zu einem Bild“ nimmt auch die Bildnummer. In Sätzen werden Szene, Quelle und
Track nicht angezeigt (Verblindung). Damit die Seite ohne Scrollen
auskommt, passt sich die Bildgröße dem Fenster an, der Bedienbereich ist
zweispaltig (links Bildzustand, Einordnung und Navigation, rechts die Boxen),
und Anleitung samt Satzbeschreibung sowie Direktsprung und Sonderfälle sind
eingeklappt; die Ankreuzfelder je Box stehen als Knopfreihe
nebeneinander. Jede Box trägt im Bild und in der Liste dieselbe Nummer, farbig
nach Zuordnung (grün Zielperson, blau andere Person, gelb noch offen); ein
Klick auf den Listeneintrag wählt die Box aus. Alle Auswahlknöpfe haben Tastenkürzel (siehe
[Tastaturkürzel](#tastaturkürzel)).

Annotationsregeln, Arbeitsliste und die Aufbereitung zum Datensatz:
[BIB_DATASET.md](../docs/BIB_DATASET.md).

---

## Holdout-Review

Modus der Urteilsseite unter `/holdout-review`, unabhängig von der Videosichtung. Er
dient der Verlustrechnung eines Holdout-Laufs: Wie viele geometrisch geeignete
Tracks, die an der Rolle oder am Lifecycle scheitern, sind Athleten mit
sichtbarer Startnummer – und ab welcher Größe ist die Startnummer derselben
Person noch zu sehen? Befunde, Methode und Urteilsregeln:
[`docs/HOLDOUT_V1.md`](../docs/HOLDOUT_V1.md).

```bash
# einmalig: geschichtete Stichprobe ziehen (liest holdout_v1 nur)
.venv/bin/python review/holdout_review_sample.py
# nach der Sichtung: Auswertung schreiben
python3 review/holdout_review.py report
# jederzeit: Bilder, Laufdaten (und mit --videos Quellvideos) gegen das Manifest prüfen
python3 review/holdout_review.py verify
```

Zwei reine Messwerkzeuge gehören dazu: `review/holdout_opportunities.py`
zählt die Beobachtungsgelegenheiten der als relevant beurteilten Tracks
(Ergebnis in `docs/HOLDOUT_V1.md`), `review/benchmark_stages.py` misst die
Kosten der Pipeline-Stufen auf der aktuellen Maschine (Ergebnis in
`docs/BASELINE_MEASUREMENTS.md`). Beide brauchen `.venv`.

* Jeder Track fällt in genau eine Schicht; die M3-Bildregel wird dafür rollen-
  und lifecycle-unabhängig neu angewandt. Je Quelle und Schicht wird eine
  reproduzierbare Zufallsstichprobe gezogen (`--seed`, `--size`).
* Beurteilt wird je Track: Person und Startnummer anhand von bis zu fünf
  unskalierten Originalausschnitten, bei sichtbarer BIB zusätzlich eine
  Größenleiter derselben Person. Schicht, automatische Rolle, Segment und
  Track-ID werden **nicht** angezeigt. Für unklare Fälle gibt es einen Link
  zur Videostelle.
* Ablage in `review/holdout_reviews/<review>/`: `manifest.json` (Stichprobe,
  Schichtgrößen, Prüfsummen von Lauf und Videos, Code-Stand),
  `judgements.json` (Urteile), `report.json`/`report.md` (Auswertung),
  `frames/` (aus Manifest und Video reproduzierbar). Der Lauf selbst wird nie
  verändert. Liegen Urteile vor, verweigert das Stichprobenskript ein erneutes
  Ziehen.
* Tastatur: nur ←/→ (Track zurück/vor), alles andere per Klick.

Beobachtete Segmenteigenschaften, die der ursprünglichen Config
widersprechen, stehen getrennt in
`review/holdout_reviews/holdout_v1_segment_notes.json`.

## Tastaturkürzel

Die Videosichtung hat bewusst nur vier:

| Taste | Wirkung |
|---|---|
| `Leertaste` | Wiedergabe starten oder anhalten |
| `←` / `→` | 5 Sekunden zurück / vor |
| `M` | Zeitmarke an der aktuellen Position setzen |

Alles Übrige — Status, Abspielgeschwindigkeit, Videoauswahl, Vollbild — läuft
über die sichtbaren Bedienelemente der Oberfläche beziehungsweise über die
normalen Controls des HTML5-Videoplayers. Die Timeline lässt sich also weiterhin
mit der Maus bedienen.

Solange der Cursor in einem Text- oder Eingabefeld steht, greifen die vier
Kürzel nicht; dort verhält sich der Browser wie gewohnt. Ebenso wirken sie
nicht in Verbindung mit `Strg`, `Alt`, `Shift` oder der Meta-Taste.

Am unteren Rand der Oberfläche steht der Hinweis dauerhaft als kleine Zeile:

```text
Leertaste: Play/Pause · ←/→: ±5 s · M: Zeitmarke
```

Die eigenständigen Seiten haben nur Navigation und das Nötigste, jeweils
unten auf der Seite angegeben: `/holdout-review` ←/→ (Track zurück/vor).
Alles andere läuft über
sichtbare Bedienelemente.

Ausnahme ist `/annotate`: Für schnelles Annotieren großer Sätze lassen sich
alle Auswahlknöpfe auch per Taste bedienen. Die Taste steht auf jedem Knopf,
die Zeile unten auf der Seite nennt die Kürzel passend zur Bildart.

| Taste | Wirkung |
|---|---|
| `←` / `→` | Bild zurück / vor |
| `Leertaste` | nächstes offenes Bild |
| `N` / `U` | kein BIB sichtbar / unklar (verwirft gezeichnete Boxen nach Rückfrage) |
| `A` / `K` / `?` | Zielperson: Athlet/in / kein Athlet / unklar (nur in Sätzen, nach Box oder „kein BIB“) |
| `Z` / `O` | Box gehört zur Zielperson / zu einer anderen Person |
| `L` / `X` | Ziel-BIB lesbar (springt ins Nummernfeld; Enter speichert) / nicht lesbar |
| `Entf` | ausgewählte Box löschen |
| `G` / `V` / `U` | Vergleichsbild: gleiche Person / verschiedene Personen / unklar |

`Z`, `O`, `L` und `X` wirken auf die ausgewählte Box – nach dem Zeichnen ist
das die neue Box – oder, wenn keine ausgewählt ist, auf die einzige Box. Wie
überall greifen die Kürzel nicht in Eingabefeldern; `Shift` ist nur für `?`
erlaubt.

Beim Sichten einer Stunde Material ist die **Sichtungsgeschwindigkeit** das
nützlichste Werkzeug. Die Schaltflächen `1×`, `2×`, `4×` und `8×` stehen direkt
unter dem Player, der aktive Wert ist hervorgehoben: lange Aufnahmen mit `4×`
oder `8×` durchlaufen lassen, bei einer interessanten Stelle zurück auf `1×`
und mit `M` markieren.

---

## Technische Hinweise

### Range Requests

Der Server beantwortet `Range`-Anfragen (`206 Partial Content`, inklusive der
Suffix-Form `bytes=-N` und offener Bereiche `bytes=1000-`) und meldet
`Accept-Ranges: bytes`. Ohne das könnte der Browser in stundenlangen Aufnahmen
nicht springen.

### Fragmentiertes MP4

Die vorhandenen Aufnahmen sind fragmentierte MP4-Dateien, wie sie beim
Mitschnitt eines Streams entstehen: rund 2000 `moof`/`mdat`-Fragmente und kein
`sidx`-Index. Die Gesamtlaufzeit steht aber korrekt im `mvhd`-Atom, und ein
Sprung ans Ende der 1,8-GB-Datei dauert über HTTP etwa eine Sekunde. Seeking
funktioniert damit ohne Umwandlung.

Sollte sich ein Browser bei einer künftigen Aufnahme dennoch schwertun, hilft ein
verlustfreies Remuxen — ohne neu zu kodieren:

```bash
ffmpeg -i eingabe.mp4 -c copy -movflags +faststart ausgabe.mp4
```

Das ist bewusst **nicht** automatisiert: es würde die Videos verdoppeln, und
bisher ist es nicht nötig.

---

## Tests

Befehle für alle Testsuiten stehen in
[DEVELOPMENT.md](../docs/DEVELOPMENT.md#tests); bis auf `test_annotation.py`
(braucht `.venv` wegen NumPy) laufen sie mit dem System-Python. Die
Server-Tests starten einen echten Server auf einem freien Port und brauchen
weder Netzwerkzugang noch die realen Videos.

| Datei | deckt ab |
|---|---|
| `test_server.py` | Videosuche, Bewertungen und Zeitmarken samt Persistenz, Auslieferung der Videos mit Range Requests, Annotationssätze, Schutz gegen Pfadausbrüche |
| `test_ground_truth.py` | Ablage und Auswertung der Track-Urteile – einschließlich der Regel, dass unbewertete Tracks und nicht gesichtete Zeitbereiche in keine Quote eingehen, und der Invariante, dass jeder im Debugbild gezeichnete Track für dieses Bild abrufbar ist |
| `test_localization_review.py` | Population der effektiven Athleten für `localize_smoke.py` |
| `test_annotation.py` | Auswahl der Arbeitsliste (Seed, Ausgleich der Sportarten, Deduplizierung), Ablage und Validierung der BIB-Boxen, Schema mit Zielperson, Lesbarkeit und Nummer |
| `test_holdout_bib_gt.py` | Dev/Test-Zuordnung und zufällige Bildwahl für `holdout-v1-bibs` und die dev-Erweiterung `holdout-v1-bibs-dev2` |
| `test_holdout_bib_eval.py` | Evaluation gegen `holdout-v1-bibs`: Zuordnung Zielperson/andere Person/Fehltreffer, Arbeitspunkt bei festem Fehltreffer-Budget, Torsozone |
| `test_track_decision.py` | Track-Entscheidung aus OCR-Lesungen: Kandidatenfilter (Torso der Personenbox, fester Bildtext, Localizer-Stützung), Zusammenführung, Konflikte |
| `test_temporal_bib.py` | Auswertung der temporalen BIB-Studie: Trefferdefinition, Strategien, Treffer-Folgen |
| `test_holdout_review.py` | Schichtzuordnung, reproduzierbare Stichprobe, Bild- und Leiterauswahl, Validierung und Ablage der Urteile, Auswertung (nur auswertbare Urteile, Wilson-Intervalle), Prüfung gegen das Manifest, Serverrouten mit Verblindung |
