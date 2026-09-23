# Track Lifecycle

> Track-Bestätigung ist ein technischer Zustand, keine BIB-Bestätigung.

Dieses Dokument beschreibt den bestehenden technischen Lifecycle einer Spur.
`provisional` und `confirmed` kennzeichnen die gesammelte Tracking-Evidenz;
beide Zustände kommen bereits in Personenbeobachtungen vor. `confirmed`
bestätigt weder einen Athleten noch eine Startnummer und entscheidet nicht,
ob ein Consumer eine Beobachtung verwenden darf. Der geplante fachliche
Datenvertrag ist im [Pipeline-Leitfaden](PIPELINE.md) beschrieben.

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

Der Lifecycle sammelt deshalb Evidenz über die Stabilität einer Spur. Diese
kann die interne Weiterverarbeitung steuern, etwa den Aufwand für das
Bildmodell. Ob die verfügbaren Beobachtungen für eine nachgelagerte Anwendung
ausreichen, entscheidet deren Consumer anhand der Daten und numerischen Werte.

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
| `provisional` | Der Tracker führt die Spur; die technische Bestätigungsregel ist noch nicht erfüllt. |
| `confirmed` | Die technische Bestätigungsregel wurde erfüllt. Keine Garantie für Identität, Rolle oder BIB-Richtigkeit. |

Der Übergang ist **einseitig**. Ein technisch bestätigter Track wird nie wieder
vorläufig. Eine kurze Verdeckung oder niedrigere Detection-Scores nehmen das
Erfüllen der Regel nicht zurück. Das ist keine Zusage über die Richtigkeit
einer späteren BIB-Erkennung.

### Verhältnis zu ByteTracks eigenem Zustand

ByteTrack hat einen eigenen Automaten: `NEW`, `TRACKED`, `LOST`, `REMOVED`
(in `racevision/tracking/bytetrack.py`, Attribut `Track.state`). Der beantwortet
eine **andere** Frage, nämlich ob die Spur im nächsten Schritt noch zugeordnet
werden darf.

Die beiden sind bewusst getrennt:

| | ByteTrack `state` | Lifecycle |
|---|---|---|
| Frage | Darf die Spur weiter zugeordnet werden? | Ist die technische Bestätigungsregel erfüllt? |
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
   Weg 1: Dauer                Weg 2: Detection-Scores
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
  zweimal am selben Fleck auftritt, soll die technische Bestätigungsregel
  noch nicht erfüllen. Eine vorläufige Beobachtung kann trotzdem entstehen.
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
nachlesen, *warum* eine Spur technisch bestätigt wurde — und ob ein Weg in der
Praxis zu großzügig ist.

---

## Zeitliche Semantik

Der Lifecycle erbt die Zeitbasis aus M2 vollständig:

* `duration` ist Medienzeit in Sekunden, aus den Videozeitstempeln (PTS),
  nicht `Anzahl Bilder / fps`.
* `confirmed_at` ist der Zeitstempel der Zuordnung, die die Bestätigung
  ausgelöst hat.
* `continuity` ist ein Verhältnis und damit unabhängig von der Analysefrequenz.
* Schwankende Abstände zwischen zwei Aktualisierungen ändern am Ergebnis
  nichts; getestet mit 5, 10 und 20 Hz sowie mit unregelmäßigen Abständen
  zwischen 33 und 200 ms.

Kein Schwellenwert der Regel zählt Bilder.

### Trackbeginn, erste Personenbeobachtung und erste BIB-Beobachtung

Diese drei Zeitpunkte dürfen nicht gleichgesetzt werden:

| Zeitpunkt | Tatsächlicher Repository-Stand |
|---|---|
| Beginn des Tracks im Tracking | `Track.activate()` setzt `Track.first_seen` auf die erste diesem Track zugeordnete Detection. Das ist die erste erfasste Sichtbarkeit dieser Spur, nicht zwingend das physische Erscheinen der Person im Video. |
| Erste ausgegebene Personenbeobachtung | `ByteTracker.update()` gibt nur aktivierte Tracks aus, zusätzlich gefiltert nach Mindestboxfläche. Ein später im Lauf neuer Track wird zunächst noch nicht ausgegeben. `TrackRecord` beginnt erst mit der ersten ausgegebenen Observation; daraus entstehen das heutige Summary-`first_seen` und die M3-Zeitspanne. |
| Erste BIB-Beobachtung | Noch nicht vorhanden, weil Localization und Recognition in der Pipeline fehlen. Weder `confirmed_at` noch die erste M3-Eignung ersetzt diesen Zeitpunkt. |

ByteTracks `is_activated` ist dabei nicht dasselbe wie Lifecycle `confirmed`:
eine ausgegebene Spur kann weiterhin `provisional` sein. Der tatsächliche
Trackingbeginn kann deshalb vor dem heutigen Summary-`first_seen` liegen.
Auch die Dauer in `confirmation_evidence` kann von der Observation-Dauer
abweichen, weil sie früher zu zählen beginnt.

**Implementiert:** `Track.first_seen` wird als `tracking_first_seen` in den
`TrackRecord`, die `TrackSummary` und das M3-Profil weitergegeben. Reaktivierung
setzt diesen Beginn nicht zurück. `first_seen` und `duration` behalten ihre
Bedeutung als Beginn und Spanne ausgegebener Personenbeobachtungen.
`first_frame_context` und `last_frame_context` referenzieren deren erstes und
letztes Bild einschließlich Source/Run und ungerundeter Medienzeit, nicht das
Aktivierungsbild. Eine erste BIB-Beobachtung bleibt eine spätere Ergänzung.
Die Tests decken später entstandene und vorübergehend verlorene Tracks ab.

---

## Verhalten beim Track-Ende

Ein Track endet, wenn der Tracker ihn aufgibt — nach `--track-buffer-seconds`
ohne Zuordnung, beim Auflösen eines Duplikats oder am Ende des Abschnitts.

Dann gilt:

* Für jeden Track mit einem nichtleeren `TrackRecord` entsteht eine
  Zusammenfassung, auch für vorläufige Tracks. Eine nie ausgegebene Spur ohne
  Personenbeobachtung hat keinen solchen Record.
* Der Zustand im Moment des Endes ist der Endzustand. Ein Track, der nie
  bestätigt wurde, endet als `provisional` und ist in der Ausgabe als solcher
  erkennbar.
* Vorhandene Beobachtungen bleiben in der Offline-Ausgabe. Der aktive Record
  wird beim Abschluss entfernt und seine Rollen-Crops werden freigegeben.

`last_seen` der Summary ist die letzte gespeicherte Personenbeobachtung, nicht
die spätere Timeout-Zeit. Ein Abschluss am Abschnittsende bedeutet nicht, dass
die Person das Bild verlassen hat. Der CLI schreibt die Zusammenfassungen
erst nach dem gesamten Lauf; Personenbeobachtungen schreibt er bereits
währenddessen, mit gepuffertem Datei-I/O.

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
| Technische Bestätigungsregel erfüllt | nein | ja |

Vorläufige Tracks bekommen also weiterhin eine vollständige Zusammenfassung
samt Bewegungsmerkmalen und einer Rolleneinschätzung — nur eben ohne
Bildevidenz. In der Praxis landen sie fast alle bei `unknown`, weil die
Verlässlichkeit bei drei Beobachtungen ohnehin gering ist.

Diese interne Policy begrenzt die visuelle Weiterverarbeitung. Sie ist weder
eine BIB-Erkennungsschwelle noch eine Consumer-Freigabe. Auch die automatische
Rolle ist eine Bildeinschätzung und keine bestätigte Wettkampfteilnahme.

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

`state`, `confirmed_at` und `confirmed_by` beschreiben den technischen
Lifecycle. Beide Zustände sind Daten; keiner erklärt eine BIB für gültig.

Beispiel für eine gezielte technische Auswertung bestätigter Tracks, keine
Vorgabe für externe Verwendbarkeit:

```bash
jq -c 'select(.state == "confirmed")' debug/lauf.tracks.jsonl
```

### Beobachtungen (`*.jsonl`)

Jede Beobachtungszeile trägt den Zustand **zu diesem Zeitpunkt**:

```json
{"timestamp": 127.55, "track_id": 47, "class": "person", "confidence": 0.81,
 "bbox": [812.4, 254.3, 867.4, 455.8], "frame": 431, "state": "provisional"}
```

Damit lässt sich nachlesen, ab wann die technische Bestätigungsregel erfüllt
war — nicht nur, wie die Spur am Ende eingestuft wurde.

### Debugvideo

```text
ID 17            P 103
person 96 %      person 61 %
athlete 82 %     unknown
```

`P` statt `ID` markiert einen Track, der **nie** bestätigt wurde. Gezeigt wird
der Endzustand, nicht der Zustand im jeweiligen Bild: beim Ansehen lautet die
Frage „wurde diese Spur jemals technisch bestätigt?“. Diese Offline-Darstellung
ist kein zeitgetreuer Live-State; dafür tragen die Observations ihren Zustand
zum jeweiligen Bildzeitpunkt.

Ein Zeichen genügt. Das Bild ist ohnehin voll.

---

## Spätere Bedeutung: Observation Events

Es gibt noch keinen produktiven Live-/Event-Publisher. Die bestehenden
JSONL-Ausgaben enthalten auch `provisional`-Beobachtungen und entsprechende
Zusammenfassungen.

**Geplanter Vertrag:** Verfügbare BIB-Beobachtungen werden vor Track-Ende
bereitgestellt. Lifecycle- und Rollenfilter dürfen zuvor interne Verarbeitung
steuern; `confirmed` ist aber keine verbindliche Voraussetzung dafür, dass ein
Consumer eine ausgegebene Observation verwenden darf. Numerische Werte,
Medienzeit und Position bleiben maßgeblich für dessen eigene Entscheidung.

`TrackingPipeline.confirmed_summaries()` bleibt ein optionaler technischer
Filter. Sein Docstring benennt ausdrücklich, dass er keine externe
Ausgaberegel festlegt.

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

4. **Eine einzelne Detection genügt nie für Lifecycle `confirmed`.** Ob sie
   bereits eine `provisional`-Observation erzeugt, hängt von ByteTracks
   Aktivierung und Ausgabefiltern ab; im ersten Update ist das möglich.

5. **Der Lifecycle räumt die Geisterspuren nicht weg**, er kennzeichnet sie
   nur. Wer sie im Debugvideo nicht sehen will, muss sie beim Zeichnen
   ausblenden — dafür gibt es bewusst keinen Schalter, weil sie beim Entwickeln
   gebraucht werden.
