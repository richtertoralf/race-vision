# Track Lifecycle

> Eine Erkennung ist noch keine Beobachtung.

Dieses Dokument beschreibt, wie `race-vision` zwischen einer Spur, die der
Tracker gerade führt, und einer Beobachtung unterscheidet, auf die ein
nachgelagertes System etwas bauen darf.

Umgesetzt in [`racevision/tracking/lifecycle.py`](../racevision/tracking/lifecycle.py).

---

## Warum überhaupt

Die Auswertung von M2 über 16 Minuten reales Material ergab:

```text
679 Tracks gesamt
274 davon unter 3 Sekunden
```

Ein großer Teil dieser kurzen Tracks sind keine Menschen, sondern
Detektionsartefakte: eine teilverdeckte Person im Hintergrund, ein Stück
Absperrband, ein Schatten am Fahrzeug. Sie entstehen, leben zwei bis vier
Bilder und verschwinden wieder.

Das ist für den Tracker kein Problem — er soll sofort arbeiten und nichts
wegwerfen. Es ist ein Problem für alles, was *danach* kommt. Wenn später ein
Ereignis „Person X hat Linie A passiert" entsteht, darf dahinter kein
Detektionsartefakt stehen.

Die naheliegende Lösung wäre, kurze Tracks zu löschen. Das wäre aus zwei
Gründen falsch:

1. Für die Entwicklung sind gerade diese Tracks interessant. Wer sie löscht,
   sieht nicht mehr, wo der Detektor schwächelt.
2. Kurz heißt nicht unecht — dazu gleich mehr.

Deshalb wird nicht gelöscht, sondern **unterschieden**.

---

## Die Zustände

```text
                    Erkennung
                        │
                        ▼
                 ┌─────────────┐
                 │ provisional │  ◄── jeder neue Track beginnt hier
                 └──────┬──────┘
                        │  genug Evidenz
                        ▼
                 ┌─────────────┐
                 │  confirmed  │  ◄── einseitig: kein Weg zurück
                 └─────────────┘
```

| Zustand | Bedeutung |
|---|---|
| `provisional` | Der Tracker führt die Spur. Ob ein Mensch dahintersteht, ist offen. |
| `confirmed` | Genug Evidenz. Eine Beobachtung, auf die man etwas bauen darf. |

Der Übergang ist **einseitig**. Ein bestätigter Track wird nie wieder
vorläufig. Sonst verlöre eine Person, die kurz hinter einem Pfosten
verschwindet oder deren Confidence im Pulk einbricht, plötzlich ihren
Stellenwert — und ein nachgelagertes System müsste mit Beobachtungen rechnen,
die sich rückwirkend zurücknehmen.

### Verhältnis zu ByteTracks eigenem Zustand

ByteTrack hat einen eigenen Automaten: `NEW`, `TRACKED`, `LOST`, `REMOVED`
(in `racevision/tracking/bytetrack.py`, Attribut `Track.state`). Der beantwortet
eine **andere** Frage, nämlich ob die Spur im nächsten Schritt noch zugeordnet
werden darf.

Die beiden sind bewusst getrennt:

| | ByteTrack `state` | Lifecycle |
|---|---|---|
| Frage | Darf die Spur weiter zugeordnet werden? | Steht dahinter ein Mensch? |
| Werte | `NEW`, `TRACKED`, `LOST`, `REMOVED` | `provisional`, `confirmed` |
| Zugriff | `track.state` | `track.lifecycle`, `track.lifecycle_name` |
| Richtung | hin und zurück | nur vorwärts |

Am Zuordnungsverfahren selbst wurde nichts geändert. Der Lifecycle hängt sich
an die vorhandenen Übergänge (`activate`, `update`, `reactivate`) an und
beeinflusst die Zuordnung nicht.

Es gibt darüber hinaus bewusst **keine** eigenen Zustände `lost` oder
`finished`. `LOST` ist eine Frage der Zuordnung und gehört zu ByteTrack; das
Ende eines Tracks ist dadurch erkennbar, dass er eine Zusammenfassung bekommt.
Zwei Wahrheiten über dasselbe zu führen, hätte nur Gelegenheit geschaffen, dass
sie auseinanderlaufen.

---

## Warum keine Mindestdauer

Die naheliegende Regel wäre:

```python
if duration >= 3.0:
    confirmed = True
```

Sie ist in **beide** Richtungen falsch.

**Zu streng.** Ein Sportler kann spät ins Bild kommen, schnell durch eine Ecke
laufen oder halb verdeckt sein. Drei Sekunden hat er dann nie — und trotzdem
ist er eindeutig da, weil er fünfmal hintereinander mit 90 % erkannt wurde. Ihn
zu verwerfen hieße, genau die Sportler zu verlieren, auf die es ankommt.

**Zu lasch.** Eine teilverdeckte Person im Hintergrund erzeugt über vier
Sekunden hinweg immer wieder schwache Boxen. Die Dauer reicht, der Inhalt
nicht.

Dauer ist also *ein* Merkmal von mehreren, nicht das Kriterium.

---

## Die Bestätigungsregel

Eine Grundbedingung, danach zwei alternative Wege.

```text
Grundbedingung        detections   >= 3
                      continuity   >= 0,6
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
   Weg 1: Dauer                Weg 2: Sicherheit
   duration   >= 0,8 s         starke Erkennungen >= 3
   mean_conf  >= 0,50          (jeweils conf >= 0,85)
              │                           │
              └─────────────┬─────────────┘
                            ▼
                        confirmed
```

### Die Größen im Einzelnen

| Größe | Bedeutung |
|---|---|
| `detections` | Wie oft der Track tatsächlich einer Erkennung zugeordnet wurde. |
| `continuity` | `detections / opportunities` — Treffer je Gelegenheit. `opportunities` sind die Aktualisierungen seit dem ersten Auftreten. |
| `duration` | Reale Zeit zwischen erster und letzter Zuordnung, in Sekunden. |
| `mean_confidence` | Mittlere Detection-Confidence über alle Zuordnungen. |
| `strong` | Zahl der Zuordnungen mit Confidence ≥ `strong_confidence`. |

`continuity` ist der Grund, warum die Regel nicht an der Analysefrequenz hängt:
sie zählt keine Bilder, sondern setzt Treffer ins Verhältnis zu Versuchen. Bei
5 Hz und bei 20 Hz kommt für dieselbe Szene derselbe Wert heraus.

### Warum diese Kombination

* **`detections >= 3`** — zwei Beobachtungen sind eine Linie durch zwei Punkte.
  Sie belegen keine Kontinuität, und eine einzelne Fehldetektion, die zufällig
  zweimal am selben Fleck auftritt, soll keine Beobachtung erzeugen.
* **`continuity >= 0,6`** — eine Spur, die nur in jeder dritten Aktualisierung
  eine Erkennung bekommt, ist keine stabile Person, sondern ein Flackern.
* **Weg 1** ist der Normalfall: der Track hält eine Weile *und* ist dabei
  einigermaßen sicher erkannt. Beides zusammen, sonst greift die „zu lasch"-
  Kritik von oben.
* **Weg 2** rettet den kurzen, eindeutigen Track. Wer dreimal hintereinander
  mit 85 % erkannt wird, ist da — auch wenn er nach einer halben Sekunde wieder
  aus dem Bild ist.

### Einstellbar

Alle Schwellen sitzen in `ConfirmationConfig` und liegen an der Kommandozeile:

| Schalter | Feld | Vorgabe |
|---|---|---|
| `--confirm-detections` | `min_detections` | `3` |
| `--confirm-continuity` | `min_continuity` | `0.6` |
| `--confirm-duration` | `min_duration` | `0.8` |
| `--confirm-confidence` | `min_confidence` | `0.50` |
| `--confirm-strong-detections` | `strong_detections` | `3` |
| `--confirm-strong-confidence` | `strong_confidence` | `0.85` |

### Begründung statt Flagge

`confirmation_reason()` liefert nicht `True`/`False`, sondern den Namen des
Weges: `"duration"` oder `"confidence"`. Der steht anschließend in der
Track-Zusammenfassung unter `confirmed_by`. Damit lässt sich in der Auswertung
nachlesen, *warum* eine Spur als Beobachtung gilt — und ob ein Weg in der
Praxis zu großzügig ist.

---

## Zeitliche Semantik

Der Lifecycle erbt die Zeitbasis aus M2 vollständig:

* `duration` ist reale Zeit in Sekunden, aus den echten Videozeitstempeln (PTS),
  nicht `Anzahl Bilder / fps`.
* `confirmed_at` ist der Zeitstempel der Zuordnung, die die Bestätigung
  ausgelöst hat.
* `continuity` ist ein Verhältnis und damit unabhängig von der Analysefrequenz.
* Schwankende Abstände zwischen zwei Aktualisierungen ändern am Ergebnis
  nichts; getestet mit 5, 10 und 20 Hz sowie mit unregelmäßigen Abständen
  zwischen 33 und 200 ms.

Kein Schwellenwert der Regel zählt Bilder.

---

## Verhalten beim Track-Ende

Ein Track endet, wenn der Tracker ihn aufgibt — nach `--track-buffer-seconds`
ohne Zuordnung, beim Auflösen eines Duplikats oder am Ende des Abschnitts.

Dann gilt:

* Es entsteht **immer** eine Track-Zusammenfassung, auch für vorläufige Tracks.
* Der Zustand im Moment des Endes ist der Endzustand. Ein Track, der nie
  bestätigt wurde, endet als `provisional` und ist in der Ausgabe als solcher
  erkennbar.
* Es wird **nichts gelöscht**. Die Trennung ist fachlicher Natur, kein
  Aufräumen.

---

## Zusammenspiel mit der Rollenklassifikation

Die Rollen aus M2 — `athlete`, `official`, `spectator`, `unknown` — bleiben
unverändert. Der Lifecycle steuert nur, *wie viel Aufwand* getrieben wird:

| | vorläufiger Track | bestätigter Track |
|---|---|---|
| Bewegungsmerkmale | ja | ja |
| Rolleneinschätzung aus Bewegung | ja | ja |
| Personenausschnitte sammeln | **nein** | ja |
| SigLIP-2-Bewertung | **nein** | ja |
| fachlich belastbar | nein | ja |

Vorläufige Tracks bekommen also weiterhin eine vollständige Zusammenfassung
samt Bewegungsmerkmalen und einer Rolleneinschätzung — nur eben ohne
Bildevidenz. In der Praxis landen sie fast alle bei `unknown`, weil die
Verlässlichkeit bei drei Beobachtungen ohnehin gering ist.

Der gesparte Rechenaufwand ist ein Nebeneffekt, nicht der Zweck. Der Zweck ist,
dass eine Geisterspur keine Rollenaussage erzeugt, die wie ein Ergebnis
aussieht.

---

## Ausgabe

### Track-Zusammenfassung (`*.tracks.jsonl`)

```json
{
  "track_id": 47,
  "class": "person",
  "state": "confirmed",
  "confirmed_at": 128.31,
  "confirmed_by": "confidence",
  "confirmation_evidence": {
    "detections": 100,
    "strong_detections": 71,
    "mean_confidence": 0.8123,
    "max_confidence": 0.9641,
    "continuity": 1.0,
    "duration": 10.78
  },
  "first_seen": 127.55,
  "…": "…",
  "role": "athlete",
  "role_candidates": {"athlete": 0.94, "official": 0.02, "spectator": 0.03, "unknown": 0.0}
}
```

Bei einem nie bestätigten Track:

```json
{
  "track_id": 103,
  "class": "person",
  "state": "provisional",
  "confirmed_at": null,
  "confirmed_by": null,
  "confirmation_evidence": {"detections": 3, "strong_detections": 0, "…": "…"},
  "role": "unknown"
}
```

Die drei Felder stehen bewusst weit vorn: `state` entscheidet, ob die Zeile eine
Beobachtung ist oder eine Notiz.

Nur bestätigte Tracks filtern:

```bash
jq -c 'select(.state == "confirmed")' debug/lauf.tracks.jsonl
```

### Beobachtungen (`*.jsonl`)

Jede Beobachtungszeile trägt den Zustand **zu diesem Zeitpunkt**:

```json
{"timestamp": 127.55, "track_id": 47, "class": "person", "confidence": 0.81,
 "bbox": [812.4, 254.3, 867.4, 455.8], "frame": 431, "state": "provisional"}
```

Damit lässt sich nachlesen, ab wann eine Spur als Beobachtung galt — nicht nur,
wie sie am Ende eingestuft wurde.

### Debugvideo

```text
ID 17            P 103
person 96 %      person 61 %
athlete 82 %     unknown
```

`P` statt `ID` markiert einen Track, der **nie** bestätigt wurde. Gezeigt wird
der Endzustand, nicht der Zustand im jeweiligen Bild: beim Ansehen lautet die
Frage „war diese Spur je eine Beobachtung?", und die lässt sich nur am fertigen
Track beantworten.

Ein Zeichen genügt. Das Bild ist ohnehin voll.

---

## Spätere Bedeutung: Observation Events

Es gibt noch **keine** Schnittstelle nach außen — keine Live Production Engine,
keine Ereignisse, kein RTSP. M2.1 bereitet nur die Semantik vor:

```text
confirmed    → darf später ein Observation Event erzeugen
provisional  → bleibt interne Beobachtung
```

Wenn diese Schnittstelle kommt, ist die Regel damit schon entschieden und muss
nicht nachträglich in eine gewachsene Ausgabe hineingelegt werden.
`TrackingPipeline.confirmed_summaries()` ist die Stelle, an der sie ansetzt.

---

## Bekannte Grenzen

1. **Die Schwellen sind an diesem Material gewählt**, zwei Veranstaltungen mit
   frontaler Kamera bei 10 Hz. Eine andere Kameraposition oder ein deutlich
   anderer Detektor kann andere Werte verlangen. Sie sind deshalb einstellbar
   und nicht im Code verstreut.

2. **Bestätigung ist keine Aussage über Richtigkeit.** Ein Track kann bestätigt
   sein und trotzdem zwei Personen umfassen, wenn die Zuordnung einmal
   danebengegriffen hat. Der Lifecycle prüft Stabilität, nicht Identität.

3. **Der frühe Teil eines Tracks bleibt unbewertet.** Ausschnitte werden erst
   ab der Bestätigung gesammelt, also typischerweise ab der dritten
   Beobachtung. Für die Rollenklassifikation ist das unerheblich — dort zählen
   große, späte Ausschnitte —, für eine spätere Startnummernerkennung wäre es
   zu prüfen.

4. **Eine einzelne, sehr sichere Erkennung genügt nie.** Das ist Absicht, aber
   es heißt auch: eine Person, die genau einmal im Bild ist, wird nie eine
   Beobachtung. Bei 10 Hz ist das eine Zehntelsekunde; das Risiko ist gering,
   aber es besteht.

5. **Der Lifecycle räumt die Geisterspuren nicht weg**, er kennzeichnet sie
   nur. Wer sie im Debugvideo nicht sehen will, muss sie beim Zeichnen
   ausblenden — dafür gibt es bewusst keinen Schalter, weil sie beim Entwickeln
   gebraucht werden.
