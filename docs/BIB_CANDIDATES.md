# BIB-Eignung und Kandidatenframes (M3a)

> Groß genug für einen Leseversuch ist noch keine gelesene Startnummer.

Dieses Dokument beschreibt die erste Hälfte von M3a: die Entscheidung, **welche
bestätigten Tracks überhaupt für eine Startnummernerkennung taugen**, und die
Auswahl der wenigen Originalframes, die ein späterer Leseversuch bekommt.

Es wird **keine Startnummer gelesen und keine lokalisiert.** Das gehört zur
zweiten Hälfte von M3a beziehungsweise zu M3b.

Umgesetzt in [`racevision/bib.py`](../racevision/bib.py), aufgerufen über
[`racevision/m3a.py`](../racevision/m3a.py).

---

## Warum eine eigene Stufe

M2.1 sagt drei Dinge über eine Spur:

```text
da ist eine Person          Detektor
sie ist durchs Bild gelaufen Tracker
wahrscheinlich ein Sportler  Rolle
```

Keine dieser Aussagen sagt, ob auf dem Bild genug Pixel liegen, um eine Nummer
zu entziffern. Eine Person 60 px hoch am Bildrand ist ein völlig korrekter
`athlete`-Track — und für eine Startnummer wertlos.

`bib_eligible` sagt genau das und **nichts anderes**:

> Die Person ist im Originalbild groß und vollständig genug, dass ein
> Leseversuch sinnvoll wäre.

Es ist kein Ergebnis, es ist eine Vorbedingung. Die Rollenzuordnung bleibt
davon unberührt; `bib_eligible` überschreibt nichts und löscht nichts.

---

## Wer ausgewählt wird: der Mensch, nicht die Heuristik

Seit M2.2 gibt es menschlich bestätigte Athleten. **Sie sind die
Entwicklungsbasis für M3a.** Die automatische Rollenklassifikation
(`athlete` / `official` / `spectator` / `unknown`) spielt für die Auswahl
keine Rolle mehr — sie wird nur noch mitgeschrieben.

Der Grund ist einfach: sonst erschiene jeder Fehler der Rollenheuristik später
als BIB-Fehler. Die beiden Fehlerquellen werden hier bewusst getrennt.

Ein Track ist für M3a relevant, wenn **beides** gilt:

```text
track.state == "confirmed"          technischer Lebenszyklus (M2.1)
ground_truth.human_role == "athlete"  menschliches Urteil (M2.2)
```

Das ist nicht dasselbe und wird nie ineinander umgerechnet. Der Lebenszyklus
ist eine Aussage über die *Spur*, die menschliche Rolle eine über die *Person*.

| automatisch | menschlich | M3a |
|---|---|---|
| `athlete` | `athlete` | verwenden |
| `unknown` | `athlete` | **verwenden** |
| `spectator` | `athlete` | **verwenden** |
| `athlete` | `not_athlete` | nicht verwenden |
| `athlete` | *nicht bewertet* | **nicht verwenden** |
| beliebig | `unclear` | nicht verwenden |

### Nicht bewertet ist keine Aussage

Videos dürfen teilweise gesichtet sein; das ist kein Fehler. Ein Track ohne
menschliches Urteil wird ignoriert — und zwar **nicht**, weil die Person kein
Sportler wäre, sondern weil niemand hingesehen hat. In der Ausgabe steht
deshalb `"human_role": null` und niemals ein ersatzweise angenommenes
`not_athlete`.

### Die Zuordnung wird geprüft, nicht angenommen

Track-Kennungen sind zwischen Läufen nicht stabil. Genau deshalb speichert
M2.2 zu jedem Urteil zusätzlich Zeitpunkt, Bildnummer und Box.

M3a nutzt das: zu jedem bewerteten Track wird nachgesehen, ob die gespeicherte
Box zur Box desselben Tracks zum selben Zeitpunkt in **dieser** Lauf-Ausgabe
passt. Stimmt etwas nicht, bricht das Werkzeug ab, statt zurechtzubiegen:

```text
Fehler: Die Bewertungen aus 'debug/…' gehoeren nicht zu dieser Lauf-Ausgabe.
M3a ordnet nichts zurecht -- pruefe, ob --observations wirklich der Lauf ist,
an dem gesichtet wurde.
```

Damit gilt eine Track-Kennung **nur innerhalb genau des Laufs, an dem
gesichtet wurde**. Eine Kennung aus einer anderen Sitzung auf einen neu
erzeugten Lauf zu übertragen wäre geraten — und geraten wird hier nicht.

### Die Datei wird nur gelesen

Die Sichtung findet im Review-Player des **Original-Checkouts** statt, und dort
liegt auch die Wahrheit:

```text
/home/tori/race-vision/review/track_ground_truth.json
```

M3a liest diese Datei ausschließlich und schreibt nie hinein. Seine eigenen
Ergebnisse landen unter `debug/` im M3a-Arbeitsbaum.

---

## Zwei Größenmaße, nicht eins

| Maß | Was es sagt |
|---|---|
| `person_height_px` | Boxhöhe im Originalbild. Entscheidet über die Lesbarkeit. |
| `person_height_ratio` | Dieselbe Höhe geteilt durch die Bildhöhe der Quelle. Bleibt über Auflösungen vergleichbar. |

Beide werden gebraucht, und zwar aus entgegengesetzten Gründen.

**Nur Pixel** wäre falsch, weil dieselbe Person in derselben Entfernung in
1080p anderthalbmal so viele Pixel hat wie in 720p. Eine Pixelschwelle würde
1080p-Material für „näher" halten, obwohl sich nichts geändert hat als die
Aufnahme.

**Nur das Verhältnis** wäre ebenfalls falsch, weil es behaupten würde, eine
720p-Aufnahme sei so lesbar wie eine 4K-Aufnahme derselben Szene. Das
Verhältnis beschreibt den Bildausschnitt, nicht die Auflösung.

Deshalb gelten beide Schranken gleichzeitig. Das vorhandene Testmaterial ist
durchweg 720p; der Unterschied wird also erst sichtbar, wenn anderes Material
dazukommt — und genau dafür steht das Verhältnis schon jetzt in den Daten.

### Analysebins

```text
<5%   5-10%   10-20%   20-30%   30-50%   >50%
```

Das sind **Beobachtungsbereiche, keine Entscheidungsschwellen**. Sie machen die
Verteilung sichtbar; welche Grenze am Ende gilt, ist eine andere Frage, und sie
wird an echten Ausschnitten entschieden und nicht an einer runden Zahl.

---

## Der Ausschnitt kommt aus dem Originalframe

```text
Originalvideo (z. B. 1280x720)
      │
      ├── Detector-Eingang 640x640 ──► Boxen in 640er-Koordinaten
      │                                        │
      │                       zurückgerechnet auf die Originalgröße
      │                                        │
      ▼                                        ▼
Originalframe  ──────────────── Crop ──────────┘
```

Die Rückrechnung passiert bereits in `detection.py`: `_postprocess` skaliert
die normierten Boxen mit `width`/`height` des **Eingangsbildes**, nicht mit der
Modellkantenlänge. Was in der Beobachtungsdatei steht, ist deshalb schon in
Originalkoordinaten.

M3a schneidet daraus einen Bildausschnitt und **skaliert ihn nie**. Kein
Resize, kein Padding, kein quadratischer Zuschnitt — anders als bei der
Rollenklassifikation, die einen Modelleingang fester Kantenlänge bedienen muss.
Hier gibt es keinen Modelleingang. Es gibt die Frage, wie viele echte Pixel auf
einer Startnummer liegen, und jede Skalierung würde diese Frage unbeantwortbar
machen.

Um die Box herum kommen 8 % Kontext dazu, damit die Nummer nicht genau an der
Schnittkante endet.

---

## Wann ein einzelnes Bild taugt

Geprüft wird in dieser Reihenfolge; der **erste** zutreffende Grund wird
protokolliert, damit sich auszählen lässt, woran es tatsächlich liegt.

| Prüfung | Grund |
|---|---|
| `person_height_ratio` unter der Schranke | `zu klein im Bild` |
| `person_height_px` unter der Schranke | `zu wenige Pixel` |
| Box zu schmal | `zu schmal` |
| Box berührt den **linken oder rechten** Bildrand | `seitlich angeschnitten` |
| Höhe/Breite außerhalb 1,2 … 6,0 | `unplausibles Seitenverhältnis` |
| Detection-Confidence zu niedrig | `Detection zu unsicher` |

### Warum der Rand unterschiedlich zählt

Ein Rand ist nicht wie der andere:

* **Links und rechts** fehlt ein Teil des Oberkörpers — und dort sitzt die
  Nummer. Das schließt aus.
* **Oben** fehlt der Kopf, **unten** fehlen die Beine. Beides stört eine
  Brustnummer kaum. Bei einer nahen Person ist der Kontakt zum unteren Rand
  sogar der Normalfall, nicht die Ausnahme.

Deshalb ist der seitliche Rand ein Ausschluss und der obere und untere nur eine
Abwertung. Eine Regel „Box berührt den Bildrand, also weg" hätte genau die
größten und damit besten Bilder weggeworfen.

---

## Wie die Kandidaten ausgewählt werden

Ein Track mit 130 Beobachtungen liefert nicht 130 brauchbare Bilder, sondern
dreimal dasselbe aus 130 Blickwinkeln. Gesucht sind drei bis fünf.

**Das Fenster ist nicht der Track.** Verteilt wird über die Zeit, in der die
Person groß genug *war* — nicht über die ganze Trackdauer. Sonst gingen bei
einem Läufer, der von 60 px auf 500 px heranläuft, zwei von vier Plätzen an
Bilder, auf denen er noch 60 px hoch war.

Innerhalb dieses Fensters:

1. Das Fenster wird in so viele gleich lange Abschnitte geteilt, wie Kandidaten
   gewünscht sind.
2. Aus jedem Abschnitt kommt das bestbewertete Bild.
3. Bleiben Plätze frei, werden sie nach Bewertung aufgefüllt — aber nur mit
   Bildern, die weit genug von den schon gewählten entfernt liegen.

Punkt 3 ist der Grund, warum am Ende nicht fünf fast gleiche Bilder aus
derselben halben Sekunde nebeneinanderstehen.

### Die Bewertung

Bewusst einfach und in zwei Teile zerlegt:

```text
Bewertung = Größe × Qualität × Schärfe

Größe    : Boxhöhe, gedeckelt (ab etwa 400 px bringt mehr nichts)
Qualität : Confidence × Form (Höhe/Breite) × Bildrand
Schärfe  : Varianz des Laplace-Operators, relativ zum besten Bild desselben Tracks
```

Die Trennung von Größe und Qualität hat einen konkreten Grund: für die
Größenleiter (siehe unten) zählt nur die Qualität, sonst säße jede Sprosse am
oberen Rand ihres Größenbereichs und die Leiter hätte keine Stufen.

**Die Schärfe wird innerhalb des Tracks verglichen, nicht gegen einen festen
Wert.** Die Laplace-Varianz hängt nicht nur von der Schärfe ab, sondern auch
von Ausschnittgröße und Bildinhalt — ein großer Ausschnitt mit unruhigem
Hintergrund kommt auf höhere Werte als ein kleiner vor glattem Asphalt. Ein
absoluter Schwellenwert wäre auf anderem Material schlicht falsch. Innerhalb
eines Tracks ist der Vergleich dagegen fair: dieselbe Person, dieselbe Kamera,
ähnlicher Hintergrund.

Und mehr wird auch nicht gebraucht. Die Schärfe soll unter mehreren brauchbaren
Bildern das beste heraussuchen, nicht über die Eignung entscheiden.
Bewegungsunschärfe ist bei Sportlern die Regel; sie darf ein Bild abwerten,
aber nicht ausschließen. Deshalb kommt auch das unschärfste Bild nicht unter
die Hälfte seiner Bewertung.

---

## Zwei Betriebsarten

### Regelbetrieb

Drei bis fünf zeitlich verteilte Bilder je geeignetem Track. Das ist, was ein
späterer Leseversuch bekäme.

### Größenleiter (`--ladder`)

Je Größenbereich **ein** Bild **derselben** Person, klein zuerst. Das ist
Untersuchungsmaterial, kein Betrieb: daran lässt sich ablesen, wo die
Lesbarkeit kippt, ohne dass zwei verschiedene Personen, zwei Trikots und zwei
Nummerngrößen die Frage verwaschen.

---

## Aufruf

M3a **rechnet nichts neu.** Es liest die Ausgabe eines abgeschlossenen
M2.1-Laufs und holt sich die Originalframes aus dem Quellvideo. Weder Detektor
noch Tracker noch Rollenmodell laufen dabei.

Das ist Absicht: M3a bewegt sich auf genau den Tracks, die M2.1 gemeldet hat,
damit ein Unterschied im Ergebnis auch wirklich M3a zuzuschreiben ist.

```bash
RV=/home/tori/race-vision      # Original-Checkout: Läufe, Videos, Ground Truth

.venv/bin/python -m racevision.m3a \
  --scene        m2.1-F-sayda-dicht \
  --observations $RV/debug/m2.1-F-sayda-dicht.jsonl \
  --summaries    $RV/debug/m2.1-F-sayda-dicht.tracks.jsonl \
  --video        "$RV/youtube/53. Herbstcross-Lauf Sayda 2026 …mp4" \
  --ground-truth $RV/review/track_ground_truth.json \
  --out          debug/m3a-groundtruth
```

`--ground-truth-session` benennt das Debugvideo der Sichtungssitzung;
ohne Angabe wird `debug/<szene>.mp4` genommen. `--human-role` ändert, welche
Urteile zählen (Standard `athlete`).

Die Größenleiter derselben Athleten, von klein nach groß:

```bash
.venv/bin/python -m racevision.m3a … \
  --ground-truth $RV/review/track_ground_truth.json \
  --out debug/m3a-gt-leiter \
  --min-height-ratio 0.04 --min-height-px 30 --ladder
```

Ohne `--ground-truth` entscheidet die automatische Rolle (`--roles`). Das
taugt zum Erkunden, **nicht** als Entwicklungsbasis.

### Zwei Durchgänge

1. **Ohne Video.** Größenprofile, `bib_eligible`, Vorauswahl der Zeitpunkte.
   Bruchteile einer Sekunde.
2. **Mit Video.** Das Quellvideo wird einmal durchdekodiert — nur über das
   Fenster, in dem tatsächlich Zeitpunkte gebraucht werden. Ausschnitt
   schneiden, Schärfe messen, endgültig auswählen.

Die Schärfe braucht die Pixel, die Größe nicht. Deshalb diese Reihenfolge:
dekodiert wird nur, was die Geometrie schon überstanden hat.

Ein Track wird abgeschlossen, sobald sein letzter vorausgewählter Zeitpunkt
vorbeigelaufen ist; seine Ausschnitte sind danach wieder frei. Ohne das läge
am Ende der ganze Lauf im Speicher.

---

## Ausgabe

```text
debug/m3a-candidates/
├── index.html                       Startseite über alle Szenen
└── <szene>/
    ├── index.html                   Größenleiter, Tracks einzeln, Verworfene
    ├── tracks.jsonl                 eine Zeile Kopf, dann eine Zeile je Track
    └── track-0047/
        ├── 01_t00134.554.jpg        Originalausschnitt, unskaliert
        └── …
```

Je Track stehen in `tracks.jsonl` unter anderem:

```json
{
  "track_id": 47,
  "state": "confirmed",
  "role": "athlete",
  "human_role": null,
  "first_seen": 127.548,
  "duration": 10.822,
  "number_of_detections": 100,
  "max_person_height_px": 574.2,
  "max_person_height_ratio": 0.7975,
  "median_person_height_ratio": 0.1326,
  "max_size_bin": ">50%",
  "size_bins": {"<5%": 9, "5-10%": 32, "10-20%": 15,
                "20-30%": 9, "30-50%": 9, ">50%": 26},
  "size_bin_first_reached_after": {"<5%": 0.0, "5-10%": 1.475, "10-20%": 4.707,
                                   "20-30%": 6.207, "30-50%": 7.006, ">50%": 8.04},
  "usable_frames": 43,
  "usable_span": 4.515,
  "reject_reasons": {"zu klein im Bild": 53, "seitlich angeschnitten": 4},
  "bib_eligible": true,
  "bib_reason": "geeignet",
  "candidates": [ … ]
}
```

Das ist ein echter Datensatz, und er zeigt das Muster dieses Materials: Track
47 ist 10,8 s lang und 100-mal erkannt worden, aber erst nach **7,0 Sekunden**
füllt die Person ein Drittel der Bildhöhe. Von den 100 Beobachtungen sind 43
brauchbar, verteilt über ein Fenster von 4,5 s. Der Median über den ganzen
Track liegt bei 13 % — der Maximalwert von 80 % beschreibt die letzten
Sekunden, nicht den Track.

`size_bin_first_reached_after` ist deshalb der praktisch interessante Wert: wie
viele Sekunden nach Trackbeginn die Person eine brauchbare Größe erreicht —
also wie viel Zeit für einen Leseversuch bleibt, bevor sie wieder weg ist.

Die Seite zeigt die Ausschnitte in **Originalgröße**. Nichts wird
hochgerechnet; eine vergrößerte Ansicht würde genau die Frage verfälschen, um
die es geht.

Ansehen, ohne etwas zu installieren:

```bash
python3 -m http.server 8771 --bind 0.0.0.0 -d debug/m3a-candidates
```

Die Debugdaten gehören **nicht ins Repository**; `debug/` ist in `.gitignore`.

---

## Was hier ausdrücklich nicht steht

* keine erkannte Startnummer,
* keine lokalisierte Startnummer,
* keine Aussage darüber, ob die Person überhaupt eine trägt.

Es gibt in der Ausgabe kein Feld, das so etwas behaupten könnte — die Tests
prüfen das ausdrücklich nach.
