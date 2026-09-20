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
