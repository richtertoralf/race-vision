# review – Sichtungswerkzeug für Testvideos

Kleine lokale Webanwendung, um die aufgezeichneten Testvideos zu sichten und als
Testmaterial für `race-vision` zu bewerten.

Das Werkzeug gehört bewusst **nicht** zum Erkennungskern. Es enthält keine
Startnummernerkennung, keine Sportlererkennung und keine Videoanalyse. Es hilft
ausschließlich dabei, geeignetes reales Ausgangsmaterial zu finden.

---

## Start

```bash
python3 review/server.py
```

Danach im Browser öffnen:

```text
http://10.77.0.108:8770     aus dem internen Netz
http://127.0.0.1:8770       auf dieser Maschine
```

Der Server lauscht standardmäßig auf `0.0.0.0` und ist damit ohne weitere
Schalter auch von anderen Rechnern im internen Netz erreichbar. Beim Start gibt
er beide Adressen aus, die Netzadresse wird dabei automatisch ermittelt.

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

**Was das nicht ist.** BIB Localization und BIB Recognition gibt es noch nicht.
Es gibt keine erkannte Startnummer, keine Erkennungssicherheit und nichts, was
sich in eine umrechnen ließe. Was hier steht, ist die *Eignung*: war die Person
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
python3 review/server.py --m3a /home/tori/race-vision-m3a/debug/m3a-candidates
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
Eine spätere Anzeige echter BIB-Ergebnisse braucht einen eigenen Adapter für
deren fachlichen Datenvertrag.

**Geplante Verantwortung des Kerns:** BIB-Beobachtungen mit Medienzeit,
Personen-/BIB-Position und getrennten numerischen Erkennungswerten; später
numerische Aggregation derselben Beobachtungen für laufende und abgeschlossene
Tracks. Vorhandene alternative Nummernkandidaten sollen erhalten bleiben.

**Verantwortung der Consumer:** ob eine Nummer für ihren Zweck ausreichend
sicher oder verwendbar ist, Startlistenabgleich sowie Renn-, GFX- und
Produktionsentscheidungen. Dafür legt Race Vision keine verbindlichen
Evidenzschwellen oder endgültige Bestätigung fest. Der interne Lifecycle
`confirmed` und die M3-Auswahl steuern technische Verarbeitung, keine
Consumer-Freigabe.

Review bleibt Abnehmer von Entwicklungsartefakten und ist keine öffentliche
Live-API. Debugzustände und menschliche Labels müssen nicht in den geplanten
Beobachtungsvertrag gelangen. Details:
[`../docs/PIPELINE.md`](../docs/PIPELINE.md). Auch die Docstrings in
`bibresults.py` beschreiben künftige BIB-Ergebnisse ohne Consumer-Freigabe;
dadurch entsteht noch keine implementierte Localization oder Recognition.

Damit eine gelesene Nummer nicht versehentlich als Eignung erscheint, wird eine
Zeile mit solchen Feldern beim Einlesen übergangen statt umgedeutet.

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

## Tastaturkürzel

Bewusst nur vier:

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

```bash
python3 review/test_server.py
python3 review/test_ground_truth.py
python3 review/test_bib_candidates.py
python3 review/test_holdout_review.py
```

Die 20 Tests in `test_server.py` decken die Videosuche, die Bewertungen samt Persistenz über einen
Neustart, die Zeitmarken sowie die Auslieferung der Videos inklusive Range
Requests und Schutz gegen Pfadausbrüche ab. Sie laufen gegen einen echten Server
auf einem freien Port und brauchen weder Netzwerkzugang noch die realen Videos.

Die 77 Tests in `test_ground_truth.py` decken die Ablage der menschlichen
Urteile, das Wiederfinden nach einem Neustart, das Ändern einer Bewertung, die
Zuordnung aktiver Tracks zum Videozeitpunkt und vor allem die Auswertung ab —
einschließlich der Regel, dass unbewertete Tracks und nicht gesichtete
Zeitbereiche in keine Quote eingehen. Dazu die Invariante, dass jeder im
Debugbild gezeichnete Track für genau dieses Bild auch abrufbar ist —
unabhängig davon, ob er bestätigt wurde oder wie kurz er lebte.

Die 48 Tests in `test_bib_candidates.py` decken die Anzeige der M3a-Eignung ab.
Drei Regeln stehen im Mittelpunkt, weil sie am leichtesten verlorengehen: dass
kein Feld eine Startnummer oder eine Erkennungssicherheit behauptet, dass zu
einem Videozeitpunkt nur zu sehen ist, was bis dahin feststand, und dass eine
fehlende M3a-Ausgabe der Normalfall ist und kein Fehler. Dieselbe Serverprüfung
läuft zweimal — einmal mit und einmal ohne M3a-Ausgabe —, und beide Male wird
nachgeprüft, dass die vorhandenen Antworten von `/api/tracks` und
`/api/tracks/frame` unverändert bleiben und sich weiterhin bewerten lässt.

Die 18 Tests in `test_holdout_review.py` decken die Schichtzuordnung, die
reproduzierbare Stichprobe, Bild- und Leiterauswahl, die Validierung und Ablage
der Urteile (einschließlich abhängiger Fragen), die Auswertung (nur
vollständige Urteile, Wilson-Intervalle, Vollerhebung), die Prüfung gegen das
Manifest sowie die Serverrouten ab — mit Verblindung und Schutz gegen
Pfadausbrüche.
