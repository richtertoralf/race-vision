# BIB-Eignung und Kandidatenframes (M3a)

> Groß genug für einen Leseversuch ist noch keine gelesene Startnummer.

Dieses Dokument beschreibt M3: die interne Auswahl von Tracks und wenigen
Originalframes, in deren spätere Startnummernerkennung Rechenaufwand investiert
werden soll. Das ist keine Aussage über die Verwendbarkeit einer BIB für
einen Consumer.

Es wird **keine Startnummer gelesen und keine lokalisiert.** Localization und
Recognition/OCR sind nachgelagerte Stufen und in der Pipeline noch nicht
implementiert; zum Stand der Lokalisierung siehe
[BIB_LOCALIZATION.md](BIB_LOCALIZATION.md).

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
zu entziffern. Ein `athlete`-Track kann beispielsweise nur eine 60 px hohe
Person am Bildrand zeigen und damit an den aktuellen M3-Auswahlregeln scheitern.

`bib_eligible` beschreibt die aktuelle Auswahlpolicy:

> Der Track wurde ausgewählt und hat nach den konfigurierten Regeln genügend
> geometrisch geeignete Bilder für einen Leseversuch.

Es ist kein BIB-Ergebnis. Die Rollenzuordnung bleibt davon unberührt;
`bib_eligible` überschreibt nichts und löscht nichts. Eine negative Auswahl
belegt nicht, dass keine BIB sichtbar oder lesbar ist.

---

## Der Produktionspfad kennt keinen Menschen

Im Livebetrieb steht niemand daneben und bestätigt Tracks. Deshalb darf **kein
produktiver Pfad** von `human_role` oder von `track_ground_truth.json`
abhängen. Die bestehende Standardpolicy ist:

```text
confirmed track → automatische Athlete-Einstufung → BIB-Eignung
→ Kandidatenframes

geplant: Kandidatenframes → BIB-Lokalisierung → OCR → Beobachtung
```

`confirmed_only=True` und `roles=(athlete,)` sind die aktuellen Vorgaben in
`BibConfig`. Andere Rollen lassen sich über die Konfiguration berücksichtigen
(`roles=()` betrachtet alle Rollen); `confirmed_only=False` hebt den
Lifecycle-Filter auf. Diese Möglichkeiten bestehen bereits. Sie trennen die
interne Auswahl von einer Bestätigung von Athleten oder Nummern.

Der bestehende Offline-Lauf verwendet die Rolle aus der Track-Summary. Die
Kernfunktion `profile_observations()` akzeptiert dagegen laufende
Beobachtungsfolgen und einen expliziten Zustand/eine Rolle. Eine automatische
inkrementelle Ausführung existiert noch nicht. Technische Auswahlfilter dürfen
Rechenaufwand steuern, aber keine Consumer-Schwelle wie „gültige BIB“ festlegen.

Ein M3-Lauf funktioniert ohne jede Ground-Truth-Datei vollständig. Die
menschlichen Labels gehören ausschließlich in einen separaten Evaluationslauf:

| | ohne Ground Truth | mit Ground Truth |
|---|---|---|
| Auswahl der Tracks | Produktionspolicy aus Lifecycle/Rolle | **unverändert** |
| Kandidatenframes | aus den ausgewählten Tracks | **unverändert** |
| zusätzlich | – | Bewertete Kohorte anhand menschlicher Labels |

Im Legacy-Evaluationsformat sagt `production_selected`, ob der Produktionspfad
ihn gewählt hätte. Das wird unabhängig vom menschlichen Urteil berechnet. Die
Labels dürfen die bewertete Kohorte bestimmen; sie verändern nicht die
Produktionsberechnung.

---

## Was diese Ground Truth abdeckt — und was nicht

Der wichtigste Satz zum Verständnis aller folgenden Zahlen:

> Die menschlichen Label sind Ground Truth für **bestätigte Zielläufe**, nicht
> für sämtliche Athleten im Video.

Gesichtet wurde entlang der Ziellinie. Wer dort durchläuft, wurde beurteilt.
Wer im Hintergrund joggt, sich warmläuft, eine Runde vorher vorbeikommt oder am
Bildrand vorbeizieht, wurde in aller Regel **nicht** beurteilt — auch dann
nicht, wenn er ein Athlet ist.

Daraus folgt unmittelbar, was sich rechnen lässt:

| | rechenbar? | warum |
|---|---|---|
| **Recall** der Athlete-Einstufung | **ja** | Von den bestätigten Zielläufen ist bekannt, dass es Athleten sind. Wie viele davon hat die Heuristik `athlete` genannt? |
| **Precision** | **nein** | Ein automatisch als `athlete` eingestufter Track ohne menschliches Urteil ist **kein** False Positive. Er ist ein Track, den niemand angesehen hat. Der Nenner fehlt. |
| belegte Fehlklassifikationen | ja, als Zahl | `human_role == not_athlete` bei automatisch `athlete`. Belegte Fehler — aber keine Precision. |
| fehlende Tracks | ja | `missing_athletes` aus der Sichtung: Zielläufe ganz ohne Track. Das wäre ein Fehler der Erkennung oder des Trackings, nicht der Rolle. |

Ein automatisch erkannter Athlet ohne menschliches Urteil wird deshalb **nie**
als Fehler gezählt. Er landet in der Explorationsgruppe. Ihn als False Positive
zu werten würde die Heuristik für Personen bestrafen, die gar nicht geprüft
wurden — und die Zahl würde umso schlechter, je mehr echte Athleten außerhalb
des Ziels im Bild sind.

```bash
python3 -m racevision.evaluate \
  --labels    debug/m3a-labels/<lauf>.labels.json \
  --summaries $RV/debug/<lauf>.tracks.jsonl
```

Das Werkzeug trennt dabei drei Fehlerarten, die sich sonst gegenseitig die
Zahlen färben:

* **Rolle verfehlt** — Track `confirmed`, aber automatisch nicht `athlete`.
  Das ist der Recall-Verlust.
* **Bestätigung verfehlt** — der Zielläufer hat einen Track, der aber nur
  `provisional` blieb. Ein Fehler der M2.1-Bestätigung, nicht der Rolle.
* **Track fehlt ganz** — ein Fehler der Erkennung oder des Trackings.

---

## Ein menschliches Urteil ist ein Track-Label

Wenn jemand einen Track als `athlete` markiert, heißt das: *diese verfolgte
Person ist ein Athlet* — für den **ganzen** Track.

Es heißt ausdrücklich **nicht**:

* dass genau dieses Bild für eine Startnummer geeignet wäre,
* dass die gespeicherte Box die beste BIB-Position ist,
* dass die Nummer zu diesem Zeitpunkt gelesen werden soll.

Geklickt wird irgendwann, während die Spur stabil sichtbar ist. Der Track läuft
davor und danach oft noch Sekunden weiter, und die besten Bilder liegen fast
immer später:

```text
t =  8,0 s    80 px
t = 10,0 s   130 px
t = 12,3 s   190 px   ← hier hat der Mensch bestätigt
t = 13,5 s   260 px
t = 15,0 s   470 px   ← hier liegt der brauchbare Bereich
```

Zeitpunkt, Bildnummer und Box eines Urteils sind deshalb **Identitätsanker und
Provenienz** — die Antwort auf „welchen Track hat der Mensch bewertet?" — und
niemals ein Kandidat. `bib.py` bekommt den Anker gar nicht erst zu sehen; ein
Test prüft nach, dass das Wort dort nicht einmal vorkommt.

Gesucht wird im **ganzen Track**, nicht in einem Fenster um den Anker.

---

## Zwei Datensätze, nie in einer Kennzahl

Nicht alle Videos und nicht alle Tracks sind gesichtet. Beides wird deshalb
getrennt geführt, und jeder Ausgabesatz trägt seine Herkunft in
`selection_source`:

| `selection_source` | Bedingung | Bedeutung |
|---|---|---|
| `human_ground_truth` | `confirmed` + `human_role == athlete` | Referenz. Maßgeblich für jede Qualitätsaussage. |
| `automatic_athlete` | `confirmed` + automatisch `athlete` + **nicht** gesichtet | Exploration. Zusätzliche Beispiele, keine Ground Truth. |
| *(keiner)* | `human_role` ist `not_athlete` oder `unclear` | Ausgeschlossen. |

`not_athlete` sticht die Heuristik: ein automatisches `athlete`, das ein Mensch
verworfen hat, fällt aus der BIB-Entwicklung heraus. `unclear` ist weder ein Ja
noch ein Nein und geht in **keine** Quote ein.

**Nicht bewertet ist keine Aussage.** Ein Track ohne Urteil wird nicht
ausgeschlossen — er landet in der Exploration. In der Ausgabe steht
`"human_role": null`, niemals ein ersatzweise angenommenes `not_athlete`.

Die beiden Gruppen werden nie zu einer Zahl addiert. „93 Referenz-Tracks, davon
88 bib_eligible" und „36 Explorationstracks, davon 3 bib_eligible" sind zwei
Aussagen; „129 von 124" wäre eine Behauptung über Tracks, die niemand
angesehen hat.

---

## Migration: M2-Urteile auf M2.1 heben

Ein Teil der Sichtung fand an M2-Debugvideos statt. Diese Läufe sind älter als
der Lebenszyklus und tragen kein Feld `state`; die Bedingung
`state == confirmed` lässt sich dort gar nicht prüfen. Die Urteile selbst sind
trotzdem gültig — sie gelten einer Person, nicht einem Dateiformat.

M2.1 hat am Detektor, an der Duplikatprüfung und am Tracker nichts geändert,
nur den Lebenszyklus ergänzt. Dieselbe Szene liefert deshalb dieselben
Erkennungen, Zahl für Zahl — nur die Track-Kennungen können anders vergeben
sein. Genau dafür speichert M2.2 den Anker.

`$RV` steht in den Beispielen für den Checkout, in dem Läufe, Videos und die
Track-Ground-Truth liegen (ein lokaler Pfad, kein fester Ort).

```bash
python3 -m racevision.migrate \
  --ground-truth $RV/review/track_ground_truth.json \
  --target-run   debug/m2.1-A-crosslauf-sport.mp4 \
  --observations $RV/debug/m2.1-A-crosslauf-sport.jsonl \
  --summaries    $RV/debug/m2.1-A-crosslauf-sport.tracks.jsonl \
  --from         debug/m2-A-crosslauf-sport.mp4 \
  --out          debug/m3a-labels/m2.1-A-crosslauf-sport.labels.json
```

Übertragen wird nur bei **vollständiger Eindeutigkeit**:

1. zum Ankerzeitpunkt gibt es im Ziel-Lauf überhaupt eine Beobachtung,
2. genau **eine** davon hat innerhalb von **0,15 px** dieselbe Box,
3. der Ziel-Track ist `confirmed`,
4. kein zweites Urteil beansprucht denselben Ziel-Track,
5. ein bereits vorhandenes Urteil widerspricht nicht.

Fällt eine Bedingung aus, wird **nicht** migriert, sondern als `unresolved`
gemeldet. Keine Nächster-Nachbar-Suche, keine großzügige IoU, keine Vermutung
über ähnliche Kennungen. Auch eine Dublette — derselbe Track trägt das Urteil
schon — wird protokolliert statt still übersprungen: eine verschwundene
Bewertung ist das Letzte, was man in einem Ground-Truth-Werkzeug haben will.

Übertragen wird das **Track-Label**. Aus „M2 Track 17 ist ein Athlet" wird
„M2.1 Track 22 ist ein Athlet" — für den ganzen Track 22. Der alte
Bewertungszeitpunkt wird **nicht** zum BIB-Zeitpunkt.

### Provenienz

Nicht so tun, als hätte der Mensch den M2.1-Track erneut gesichtet. Jedes Label
trägt seine Herkunft:

```json
{
  "track_id": 522,
  "human_role": "athlete",
  "label_origin": "migrated_from_m2",
  "source_review_video": "debug/m2-D-crosslauf-dicht.mp4",
  "source_track_id": 7,
  "target_run": "debug/m2.1-full-crosslauf-braunsdorf.mp4",
  "match_method": "source_time+bbox_exact",
  "match_tolerance_px": 0.15,
  "review_anchor_t": 919.351,
  "review_anchor_frame": 9154,
  "review_anchor_bbox": [512.7, 205.4, 605.1, 447.9]
}
```

`review_anchor_*` ist Nachweis der Identität, **kein** BIB-Kandidat.

Geschrieben wird eine eigene Datei im M3a-Arbeitsbaum. Die
Ground-Truth-Datei wird nur gelesen, und ihr SHA-256 steht vor und nach dem
Lauf in der Provenienz; ändert sie sich zwischendurch, wird das Ergebnis
verworfen.

---

## Warum `source_video` in einigen Sitzungen falsch ist

Drei Sitzungen nennen als Quelle ein Debugvideo statt der Aufnahme:
`debug/m2-B` und `debug/m2-C` nennen `debug/rollski-1200s.mp4`,
`debug/m2.1-F` nennt `debug/dicht-fps10.mp4` — obwohl F zum Sayda-Video
gehört.

Ursache ist `Library.guess_source` im Sichtungswerkzeug. Der Vorschlag zählt,
wie viele Wortbestandteile des Debugvideonamens im Pfad eines Kandidaten
vorkommen, und hatte zwei Fehler:

1. **Andere Debugvideos wurden nur dann ausgeschlossen, wenn eine
   `.tracks.jsonl` daneben lag.** Ältere Läufe aus M1 und den ersten
   M2-Versuchen haben nur die Beobachtungen (`.jsonl`) geschrieben —
   `debug/rollski-1200s.mp4` und `debug/dicht-fps10.mp4` galten deshalb als
   mögliche Quelle.
2. **Bei Gleichstand gewann die Verzeichnisreihenfolge.** „m2-B-rollski-sport"
   trifft mit dem Wort `rollski` sowohl `debug/rollski-1200s.mp4` als auch die
   echte Aufnahme — je ein Treffer. Weil `debug` alphabetisch vor `rollski`
   kommt, gewann das Debugvideo.

Der Vorschlag wird in der Oberfläche in das Quellenfeld übernommen und mit dem
ersten Urteil gespeichert. So wurde aus einer Vermutung eine Angabe.

Behoben: ein Video gilt als Ausgabe, sobald **irgendeine** gleichnamige
Trackdatei daneben liegt, und bei Gleichstand wird gar nichts vorgeschlagen —
ein leeres Feld fällt auf, ein falsches nicht.

**Die vorhandenen Bewertungen sind davon nicht betroffen.** Die Zuordnung läuft
über Debugvideo, Track-Kennung, Zeitpunkt und Box; alle 104 Urteile wurden
gegen genau ihren Lauf geprüft und stimmen. M3a bestimmt das Quellvideo
ausdrücklich über `--video` und meldet eine Abweichung, statt dem vermerkten
Wert zu folgen. Kein bestehendes Urteil wird umgeschrieben.

---

## Für eine Messung: den Stand einfrieren

Die Ground-Truth-Datei ist **live** — sie ändert sich, während im
Review-Player gesichtet wird. Für eine Messreihe, deren Zahlen zueinander
passen sollen, wird sie deshalb einmal kopiert und danach nur noch die Kopie
benutzt:

```bash
cp $RV/review/track_ground_truth.json \
   debug/m3a-groundtruth-snapshot.json
# ab hier: --ground-truth debug/m3a-groundtruth-snapshot.json
```

Ohne das bekommt jeder Lauf einen anderen Stand, und die Zahlen lassen sich
nicht mehr nebeneinanderlegen. Jede Labeldatei schreibt den SHA-256 mit, den
sie tatsächlich gelesen hat — daran fällt so etwas auf. `racevision.migrate`
prüft die Prüfsumme zusätzlich vor und nach dem Lauf und verwirft das
Ergebnis, wenn sich die Datei zwischendurch geändert hat.

---

## Wo die Ground Truth liegt

Gesichtet wird im Review-Player des Checkouts, in dem die Läufe liegen
(`$RV` in den Beispielen):

```text
$RV/review/track_ground_truth.json
```

Dort liegt die Wahrheit. Läuft M3a in einem getrennten Arbeitsbaum, liest es
die Datei ausschließlich und schreibt seine Ergebnisse nur in den eigenen
Arbeitsbaum. Eine Kopie im M3a-Arbeitsbaum wäre nicht aktuell.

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

M3 führt weder Detektor, Tracker noch Rollenmodell erneut aus. Es liest die
Ausgabe eines M2.1-Laufs, berechnet daraus die M3-Profile und holt sich die
Originalframes aus dem Quellvideo.

Das ist Absicht: M3a bewegt sich auf genau den Tracks, die M2.1 gemeldet hat,
damit ein Unterschied im Ergebnis auch wirklich M3a zuzuschreiben ist.

Der Produktionspfad, ohne jede Ground Truth:

```bash
RV=/pfad/zum/checkout          # Beispiel: Checkout mit Läufen, Videos, Ground Truth

.venv/bin/python -m racevision.m3a \
  --scene        m2.1-F-sayda-dicht \
  --observations $RV/debug/m2.1-F-sayda-dicht.jsonl \
  --summaries    $RV/debug/m2.1-F-sayda-dicht.tracks.jsonl \
  --video        "$RV/youtube/53. Herbstcross-Lauf Sayda 2026 …mp4" \
  --out          debug/m3a-candidates
```

Mit Evaluationsschicht — dieselbe Auswahl, zusätzlich Referenzgruppe und
Vergleich:

```bash
.venv/bin/python -m racevision.m3a … \
  --labels debug/m3a-labels/m2.1-F-sayda-dicht.labels.json
```

`--ground-truth` liest stattdessen eine Sitzung direkt aus der M2.2-Datei
(ohne migrierte Label). `--only reference` bzw. `--only exploration`
verarbeitet nur eine der beiden Gruppen.

Die Größenleiter der bestätigten Athleten, von klein nach groß:

```bash
.venv/bin/python -m racevision.m3a … \
  --labels debug/m3a-labels/<szene>.labels.json --only reference \
  --out debug/m3a-leiter \
  --min-height-ratio 0.04 --min-height-px 30 --ladder
```

### Zwei Durchgänge

1. **Ohne Video.** Größenprofile, `bib_eligible`, Vorauswahl der Zeitpunkte.
   Bruchteile einer Sekunde.
2. **Mit Video.** Das Quellvideo wird einmal durchdekodiert — nur über das
   Fenster, in dem tatsächlich Zeitpunkte gebraucht werden. Ausschnitt
   schneiden, Schärfe messen, endgültig auswählen.

Die Schärfe braucht die Pixel, die Größe nicht. Deshalb diese Reihenfolge:
dekodiert wird nur, was die Geometrie schon überstanden hat.

Die wiederverwendbaren Profil- und Pixelberechnungen benötigen keinen
abgeschlossenen Track. Der bestehende Offline-Adapter verarbeitet weiterhin
den vollständigen Lauf und gibt die bisherigen Dateien aus; ein späterer
inkrementeller Aufrufer kann eine bereits verfügbare Kandidatenmenge früher
weitergeben.

Eine erneute Berechnung mit längerer Historie kann die Auswahl und die
relative Schärfebewertung ändern. Ein zeitlich gefilterter Ausschnitt aus dem
fertigen M3-Ergebnis belegt daher nicht, welche Kandidaten ein damaliger
Live-Lauf gewählt hätte. Für den geplanten Live-Pfad braucht es einen Aufrufer,
der nur die bis dahin verfügbaren Bilder verarbeitet und die benötigten
Originalpixel begrenzt vorhält. Eine bereits erzeugte BIB-Beobachtung soll
dann unmittelbar weitergegeben werden können, unabhängig vom Track-Ende.

---

## Ausgabe

```text
debug/m3a-labels/
└── <lauf>.labels.json               menschliche Label mit Provenienz
debug/m3a-candidates/
├── index.html                       Startseite über alle Szenen
└── <szene>/
    ├── index.html                   Größenleiter, Tracks einzeln, Verworfene
    ├── tracks.jsonl                 eine Zeile Kopf, dann eine Zeile je Track
    └── track-0047/
        ├── 01_t00134.554.jpg        Originalausschnitt, unskaliert
        └── …
```

Dies ist das bestehende Offline-/Evaluationsformat, kein öffentlicher
BIB-Datenvertrag. `candidates` enthält Bildkandidaten; alternative gelesene
Nummern gibt es noch nicht. Personenboxen stehen als `(x1, y1, x2, y2)` in
Originalpixeln in den Kandidaten, `confidence` ist der Person-Detection-Score,
`score` die M3-Auswahlbewertung und `sharpness` ein Schärfemaß. Keiner dieser
Werte ist BIB-Detection-, Recognition- oder Aggregate-Score.

`FrameCandidate.crop_bbox` und das gleichnamige JSON-Feld enthalten den
tatsächlichen Zuschnitt in Originalpixeln mit Kontext und Randbegrenzung. Eine
spätere Localization kann damit ihre Box oder ein tatsächlich erkanntes
Polygon auf das Originalbild zurückrechnen. Weder Personenbox noch Crop ist
bereits eine BIB-Position.

`frame_context` erhält Source-/Run-ID, Bildabmessungen, Analyse-/Decoderindex
und ungerundete Medienzeit samt Herkunft der ursprünglichen Observation.
Beim Replay können die lokalen Bildzähler abweichen; `crop_timestamp` und
`crop_timestamp_origin` beschreiben deshalb separat das tatsächlich verwendete
Bild. Die bestehende Zuordnungstoleranz bleibt 2 ms.
`geometry_score`, `quality_score` und `sharp_quality` werden neben den
bisherigen Auswahlwerten ebenfalls numerisch serialisiert. Das sind
M3-Messwerte, keine BIB-Erkennungswerte. Profile tragen `source_context` und
`tracking_first_seen`; unbekannter Kontext wird nicht erfunden. Details und
der geplante öffentliche Vertrag stehen in [PIPELINE.md](PIPELINE.md).

Je Track stehen in `tracks.jsonl` unter anderem:

```json
{
  "track_id": 47,
  "state": "confirmed",
  "role": "athlete",
  "human_role": "athlete",
  "human_reviewed": true,
  "production_selected": true,
  "selection_source": "human_ground_truth",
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
viele Sekunden nach der ersten gelieferten Personenbeobachtung die Person eine
brauchbare Größe erreicht —
also wie viel Zeit für einen Leseversuch bleibt, bevor sie wieder weg ist.

Dieser Profilbeginn ist nicht zwingend der separat erhaltene
`tracking_first_seen` und keinesfalls der Zeitpunkt einer gelesenen BIB. Die drei Zeitpunkte sind in
[Track Lifecycle](TRACK_LIFECYCLE.md#trackbeginn-erste-personenbeobachtung-und-erste-bib-beobachtung)
getrennt beschrieben.

Die Seite zeigt die Ausschnitte in **Originalgröße**. Nichts wird
hochgerechnet; eine vergrößerte Ansicht würde genau die Frage verfälschen, um
die es geht.

Ansehen, ohne etwas zu installieren:

```bash
python3 -m http.server 8771 --bind 0.0.0.0 -d debug/m3a-candidates
```

Die Debugdaten gehören **nicht ins Repository**; `debug/` ist in `.gitignore`.

---

## Drei Aussagen, die nicht dasselbe sind

```text
Athlet                 Rollenbewertung aus dem Bild (oder separates Review-Label)
BIB-eligible           die interne Policy hat geeignete Bilder ausgewaehlt
BIB sichtbar           auf dem Ausschnitt ist tatsaechlich eine Nummer zu sehen
```

Die dritte Aussage macht M3a **noch nicht**. Sie gehört zur BIB-Lokalisierung.

Ein technisch bestätigter Track mit Rolle `athlete` und großer Box kann
trotzdem keine sichtbare Nummer zeigen: die Nummer sitzt auf der anderen
Körperseite, ist gefaltet, verdeckt,
verdreht — oder er trägt gar keine. Das ist ein **gültiger Fall** und kein
Fehler der Personenerkennung. Im vorliegenden Crosslauf-Material kommt beides
vor: Brustnummern, Hüftnummern und Läufer ganz ohne Nummer.

Die automatische Rolle bestätigt keine Wettkampfteilnahme, Wertung oder
Finisher-Eigenschaft. Menschliche Ziellauf-Labels in den historischen
Auswertungen beschreiben ausschließlich den dort gesichteten Scope.

## Was hier ausdrücklich nicht steht

* keine erkannte Startnummer,
* keine lokalisierte Startnummer,
* keine Aussage darüber, ob die Person überhaupt eine trägt.

Es gibt in der Ausgabe kein Feld, das so etwas behaupten könnte — die Tests
prüfen das ausdrücklich nach.

## Bekannte Grenzen

* **Die Referenz ist nach oben verzerrt.** Im Debugvideo erkennt man einen
  Athleten als solchen, wenn er groß ist. Von 85 bestätigten Athleten der
  sechs Szenen erreichen 75 mehr als die halbe Bildhöhe. Für die untere Grenze
  der Lesbarkeit trägt die Referenz deshalb wenig bei — die Größenleiter hilft,
  weil sie *dieselben* Athleten in ihren frühen, kleinen Momenten zeigt.
* **Das Entwicklungsmaterial ist 720p.** Erste 1080p-Quellen liegen im
  Holdout vor; dort bedeuten 18 % rund 194 statt 130 Pixel. Auswertung in
  [HOLDOUT_V1.md](HOLDOUT_V1.md).
* **Die Schwellen sind nicht gemessen.** `18 %` und `120 px` sind Startwerte
  und Argumente der Kommandozeile, keine Konstanten. Was die Rolle, die Größe
  und die Auswahl von vier Bildern je Track im Holdout kosten, steht in
  [HOLDOUT_V1.md](HOLDOUT_V1.md).
