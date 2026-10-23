# review – Sichtungs- und Annotationswerkzeug

Kleine lokale Webanwendung für die Entwicklung von Race Vision: Testvideos
sichten, Ergebnisse von Läufen ansehen und menschliche Urteile erfassen.

Das Werkzeug gehört bewusst **nicht** zum Erkennungskern. Es führt selbst keine
Erkennung aus, sondern liest vorhandene Laufergebnisse und speichert
menschliche Urteile getrennt davon. Diese Urteile sind Entwicklungs- und
Evaluationsmaterial, keine Eingabe der Pipeline.

| Seite | Zweck | Primärer Ort der Details |
|---|---|---|
| `/` Videosichtung | Videos bewerten und markieren; bei vorhandenen Laufdaten zusätzlich Track Review, M3a-Kandidaten und Localization-Smoke-Ansicht | dieses Dokument, [GROUND_TRUTH_REVIEW.md](../docs/GROUND_TRUTH_REVIEW.md), [BIB_CANDIDATES.md](../docs/BIB_CANDIDATES.md), [BIB_LOCALIZATION.md](../docs/BIB_LOCALIZATION.md) |
| `/annotate` | BIB-Boxen auf M3-Crops einer Arbeitsliste zeichnen | [BIB_DATASET.md](../docs/BIB_DATASET.md) |
| `/holdout-review` | verblindeter Review einer Holdout-Stichprobe | [HOLDOUT_V1.md](../docs/HOLDOUT_V1.md) |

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
| `--m3a` | Verzeichnis mit der M3a-Ausgabe | `debug/m3a-candidates` |
| `--holdout-review` | Verzeichnis einer Holdout-Stichprobe mit `manifest.json` | `review/holdout_reviews/holdout_v1_review` |

Die Dateien für BIB-Box-Annotation (`review/annotation_worklist.json`,
`review/bib_box_ground_truth.json`) und Localization-Urteile
(`review/localization_ground_truth.json`) liegen fest neben `--reviews`.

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

## BIB-Kandidaten (M3a)

> Eine Eignung ist keine gelesene Startnummer.

Liegt zu einem Lauf eine M3a-Ausgabe vor, zeigt die Oberfläche zusätzlich an,
welche Tracks race-vision für einen späteren Leseversuch ausgewählt hat.

**Einordnung dieser Ansicht.** Die M3a-Kandidatenansicht zeigt keine gelesene
Startnummer und keine OCR-Sicherheit. Was hier steht, ist die *Eignung*: war die Person
groß und vollständig genug im Bild, und wie brauchbar ist der gewählte
Ausschnitt (Größe × Qualität × Schärfe). Der Wert heißt deshalb überall
**M3a-Score** und nirgends BIB-Confidence. Einzelheiten:
[`../docs/BIB_CANDIDATES.md`](../docs/BIB_CANDIDATES.md).

### Wo die Ausgabe gefunden wird

Erwartet wird der Aufbau, den `python3 -m racevision.m3a` schreibt:

```text
<verzeichnis>/<szene>/tracks.jsonl
```

Die Szene ist der Dateiname des Debugvideos ohne Endung — zu
`debug/m2.1-A-crosslauf-sport.mp4` gehört also
`<verzeichnis>/m2.1-A-crosslauf-sport/tracks.jsonl`.

Das Verzeichnis wird **ausdrücklich angegeben**; gesucht wird nirgendwo sonst,
insbesondere nicht in Nachbarverzeichnissen. Liegt der M3a-Lauf in einem
anderen Checkout:

```bash
python3 review/server.py --m3a /pfad/zum/anderen/checkout/debug/m3a-candidates
```

Fehlt das Verzeichnis, fehlt der ganze Bereich. Das ist kein Fehler, sondern
der Normalfall, solange kein M3a-Lauf vorliegt. Die Datei wird **nur gelesen**.

### Zeitlich gefilterte Sicht auf Offline-Kandidaten

`tracks.jsonl` beschreibt den **fertigen** Track — vier Kandidaten, der beste
mit einem M3a-Score von 91 %. Beim Ansehen des Videos zeigt der Server daraus
nur Kandidaten, deren Quellzeit bis zum angezeigten Bild erreicht ist:

```text
Bild 118   t = 62,2 s   BIB-Kandidat: noch keiner · 10-20%
Bild 131   t = 63,4 s   BIB-Kandidat · M3a-Score 19 %            · Bild 1/4 · 20-30%
Bild 145   t = 64,8 s   BIB-Kandidat · M3a-Score 43 %            · Bild 2/4 · 30-50%
Bild 162   t = 66,6 s   BIB-Kandidat · M3a-Score 91 %            · Bild 3/4 · >50%
```

Bei Sekunde 63,4 sind die 91 % **nicht** zu sehen. Der Wert ist eine
Auswahlbewertung, keine Erkennungssicherheit. Diese Ansicht ist kein Nachweis
einer Live-Ausgabe: Kandidatenauswahl und relative Schärfebewertung stammen
aus dem fertigen Offline-Lauf und können spätere Bilder berücksichtigen.
Ein echter inkrementeller Lauf müsste die Auswahl mit der jeweils verfügbaren
Historie berechnen. Weder Ausgabezeit noch Live-Latenz werden hier gemessen.

Aus demselben Grund erscheint auch das Endurteil eines Tracks — *kein
BIB-Kandidat* samt Grund — erst, wenn der Track vorbei ist. Vorher wäre es eine
Behauptung über Bilder, die noch kommen.

Gefiltert wird im Server (`bibresults.at_time`), damit diese Regel an einer
Stelle steht und geprüft werden kann. Die Oberfläche stellt nur dar.

### Zwei Stellen in der Oberfläche

* **Am Track**, als zusätzliche Zeile unter der vorhandenen Trackzeile in
  „Tracks an dieser Stelle". Kennung, Rolle, Boxhöhe und menschliches Urteil
  bleiben unverändert darüber stehen; die Eignung kommt darunter.
* **Unterhalb des Videos**, im read-only Feld **BIB-Kandidaten**: je Track eine
  Zeile mit dem bisherigen Verlauf.

  ```text
  Track 6    BIB-Kandidat · M3a-Score 19 % → 43 % → 91 % · Bild 3/4 · >50%
  Track 35   kein BIB-Kandidat · 20-30% · Track nicht bestaetigt
  ```

Das Feld hat **keine Bedienelemente**: kein Klick, kein Sprung, keine neue
Navigation und keine zusätzlichen Tastenkürzel. Es bleibt bei den vier unten
genannten.

### Platz für die echte Erkennung

Jeder aufbereitete M3a-Datensatz führt ein Feld `recognition`. Es ist heute
immer `null`, weil nichts es füllt. Die bisherigen Platzhalterbegriffe
`track_id`, `source_pts`, `bib` und `evidence` in `bibresults.py` sind keine
implementierte OCR-Schnittstelle und kein festgelegtes öffentliches Schema.
Diese Platzhalter gehören nur zur M3a-Ansicht. Tatsächliche gespeicherte
BIB-Läufe zeigt `/e2e`; aktuelle Lesungen, technische Plausibilität und
Korrekturen zeigt der oben verlinkte Live-Monitor aus der bestehenden REST-API.

Welche Ergebnisse der Kern künftig liefert und was Consumer entscheiden,
steht in [`../docs/PIPELINE.md`](../docs/PIPELINE.md#verantwortung-der-ausgabe).
Review bleibt Abnehmer von Entwicklungsartefakten und ist keine öffentliche
Live-API; Debugzustände und menschliche Labels gehören nicht in den geplanten
Beobachtungsvertrag.

Damit eine gelesene Nummer nicht versehentlich als Eignung erscheint, wird eine
Zeile mit solchen Feldern beim Einlesen übergangen statt umgedeutet.

---

## Localization-Smoke-Ansicht

Liegt neben einem M3a-Lauf eine `localization_smoke.jsonl` (geschrieben von
`review/localize_smoke.py`), zeigt die Videosichtung im Feld **BIB
Localization** die gefundenen Regionen und nimmt ein menschliches Urteil
(`found`, `not_found`, `not_visible`, `unclear`) je Track auf. Die Urteile
landen getrennt in `review/localization_ground_truth.json` (angelegt beim
ersten Urteil). Hintergrund:
[BIB_LOCALIZATION.md](../docs/BIB_LOCALIZATION.md).

---

## BIB-Box-Annotation

Eigene Seite unter `/annotate`. Sie zeigt die Bilder aus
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

Eigene Seite unter `/holdout-review`, unabhängig von der Videosichtung. Sie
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

## BIB-Lauf kontrollieren (`/e2e`)

`/e2e` spielt das Originalvideo eines gespeicherten End-to-End-Laufs
([E2E_CROSSLAUF_V1.md](../docs/E2E_CROSSLAUF_V1.md)) ab und zeigt darüber, was
der Lauf zu diesem Bild weiß. Es läuft **keine Inferenz**; Grundlage sind nur
die Dateien unter `review/e2e_runs/<lauf>/` (`raw/observations.jsonl`,
`events.<extractor>.jsonl`, `bib_tracks.<extractor>.json`). Fehlen sie, meldet
die Seite das; die Rohdaten liegen dann im Archiv unter `artifacts/`.

- **Personenboxen** in der Farbe des Trackstatus (plausibel, ungeklärt, ohne
  Lesung, nie gefragt) mit Track-ID und Nummer; Klick auf eine Person wählt
  den Track.
- **Evidenz** der Versuche nahe der aktuellen Medienzeit: zugeordnete
  Lesungen (grün, an eine andere Person blau mit Ziel-Track) und, zuschaltbar,
  verworfene Roh-OCR mit Grund (fester Bildtext, auf keiner Person,
  mehrdeutig).
- **Wissensstand:** Endstand nach dem Lauf, ein fester Zeitpunkt *k* oder ein
  verzögerter Consumer (*k* = Medienzeit + Verzögerung). Evidenz, die zu *k*
  noch unbekannt war, ist gestrichelt; der Trackzustand wird „so bekannt bei
  *k*“ gezeigt. So erscheint etwa ein Track am Anfang ohne Nummer und mit
  späterem *k* rückwirkend mit seiner Nummer.
- **Szene** (falls der Lauf eine hat): Zonen und Linien eingezeichnet, etwa
  Zielkanal und Ziellinie; Filter „Zieleinläufe“ und Sprung zur Linienquerung.
- **Trackliste** mit Filter (plausibel, ungeklärt, ohne Lesung) und Suche nach
  Track-ID oder Nummer; **Trackdetails** mit Sprüngen zu Anfang, erster
  Lesung, erster plausibler Nummer und Ende, einer Zeitleiste (Sichtbarkeit,
  Versuche, Lesungen, plausibel ab, jetzt, *k*), den Wechseln des
  Wissensstands (Klick setzt *k*) und allen Lesungen (Klick springt).

Die Überlagerung folgt der Präsentationszeit des angezeigten Bildes
(`requestVideoFrameCallback`), also derselben Medienzeit wie der Lauf.
Direktlink: `/e2e?run=<lauf>&extractor=doctr&track=<id>&t=<sekunden>`.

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
unten auf der Seite angegeben: `/holdout-review` ←/→ (Track zurück/vor), `/e2e`
Leertaste (Wiedergabe) und ←/→ (ein Bild zurück/vor). Alles andere läuft über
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
| `test_bib_candidates.py` | Anzeige der M3a-Eignung: kein Feld behauptet eine Startnummer, zu einem Zeitpunkt ist nur Feststehendes sichtbar, fehlende M3a-Ausgabe ist kein Fehler |
| `test_localization_review.py` | Population der effektiven Athleten, Ablage und Auswertung der Localization-Urteile |
| `test_annotation.py` | Auswahl der Arbeitsliste (Seed, Ausgleich der Sportarten, Deduplizierung), Ablage und Validierung der BIB-Boxen, Schema mit Zielperson, Lesbarkeit und Nummer |
| `test_e2e_view.py` | Ansicht eines End-to-End-Laufs: Wissensstand zu einer Wissenszeit allein aus der Track-Ansicht, Evidenz mit Zuordnung je Bild, Schutz gegen Pfadausbrüche |
| `test_holdout_bib_gt.py` | Dev/Test-Zuordnung und zufällige Bildwahl für `holdout-v1-bibs` und die dev-Erweiterung `holdout-v1-bibs-dev2` |
| `test_holdout_bib_eval.py` | Evaluation gegen `holdout-v1-bibs`: Zuordnung Zielperson/andere Person/Fehltreffer, Arbeitspunkt bei festem Fehltreffer-Budget, Torsozone |
| `test_track_decision.py` | Track-Entscheidung aus OCR-Lesungen: Kandidatenfilter (Torso der Personenbox, fester Bildtext, Localizer-Stützung), Zusammenführung, Konflikte |
| `test_temporal_bib.py` | Auswertung der temporalen BIB-Studie: Trefferdefinition, Strategien, Treffer-Folgen |
| `test_holdout_review.py` | Schichtzuordnung, reproduzierbare Stichprobe, Bild- und Leiterauswahl, Validierung und Ablage der Urteile, Auswertung (nur auswertbare Urteile, Wilson-Intervalle), Prüfung gegen das Manifest, Serverrouten mit Verblindung |

### Einzelbild-Prüfung der Skilanglauf-OCR

Die zusätzliche statische Seite `/static/ski_ocr.html?set=<name>` vergleicht ein Einzelbild mit seiner historischen OCR-Rohlesung, ohne Track-Aggregation. Zuerst sichtbare Nummer beurteilen, anschließend Rohtext aufdecken. Bewertungen werden im Browser gespeichert und als JSON exportiert, nicht automatisch auf dem Server. Bilder und `data.json` müssen als lokaler Prüfsatz unter `static/ski_ocr_sets/<name>/` vorliegen; solche generierten Daten gehören nicht in Git. Auswahl, Provenienz und Einschränkungen des aktuellen Versuchs stehen in [SKI_START_TEST_V1.md](../docs/SKI_START_TEST_V1.md).

Die ergänzende Seite `/static/ski_ocr_regions.html?set=<name>&case=case_003` zeigt gespeicherte Offline-Textregionen nebeneinander. Orange = ausgewählte Ziffernregion, Blau = andere Ziffernregion, Grau = sonstiger Text; keine Richtigkeitsfarben. Daten müssen unter dem Satz in `regions/comparison.json` mit den entsprechenden Bildern liegen.

Nach Wiederherstellung des Skilanglaufarchivs kann der Prüfsatz aus
`experiments/ski-start/archive_data/raw_ocr_review/ski_raw_20261006_01/served_data/`
nach `review/static/ski_ocr_sets/ski_raw_20261006_01/` kopiert werden. Für den
Regionsvergleich zusätzlich den archivierten Ordner `region_overlays/` als
`regions/` darunter kopieren. Betreiberurteile liegen im Archiv getrennt in
`operator_reviews.json`; Browserurteile werden dadurch nicht automatisch importiert.
