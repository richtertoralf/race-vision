# Relevanz und OCR-Last v1

Primärer Ort für die Frage, für welche Personen gelesen werden soll. Der Livedienst liest heute jede Person,
die groß genug ist. Grundlage sind die Daten aus [E1_V1.md](E1_V1.md); Scheduler und Überlast:
[OVERLOAD_V1.md](OVERLOAD_V1.md), Architektur: [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand 2026-10-02:**
- **Gemessen:** Teil A auf E1 (Abschnitt [Messung](#messung-teil-a-gemessen)).
- **Entschieden:** Eingeteilt wird nach „hat Startnummer / hat keine“, nicht nach Athlet und Nicht-Athlet
  (Abschnitt [Entscheidung](#entscheidung-bib-statt-rolle)).
- **Geplant:** die nächsten Messungen (Abschnitt [Plan](#plan)).
- **Nicht implementiert:** Am Livedienst ist nichts geändert.

## Frage

Ein großer Teil der Leseaufträge geht an Personen, die keine Startnummer liefern. In der dichten Szene `active1`
reicht die Lesekapazität der Zielhardware deshalb selbst mit dem schnellen Leser V7 (0,12 s je Auftrag) nicht.
Wie viel würde es bringen, nur relevante Personen zu lesen, und woran erkennt man sie rechtzeitig?

## Messung Teil A (gemessen)

Grundlage:
- dieselbe Wiedergabe wie in der E1-Auswertung: Live-Scheduler 0.1.2, live-skalierte Lesezeiten, 0.1.2 mit
  Regel `v3` und V7 mit Regel `exact2`
- Gruppen aus der eingefrorenen E1-Ground-Truth
- „nicht annotiert“ heißt unter der Annotationsschwelle (Erdmannsdorf 400 px, Rollski 250 px)
- „Orakel“ = ein perfekter Filter, der nicht relevante Personen gar nicht erst liest. Er nutzt die
  Annotation und ist eine Obergrenze, kein umsetzbares Verfahren.

| | 0.1.2 (2,70 s) | V7 (0,12 s) |
|---|---|---|
| ausgeführte Aufträge: Athlet mit lesbarer BIB / kein Athlet / nicht annotiert | 131 / 175 / 129 | 987 / 757 / 2 689 |
| Aufträge für lesbare Athleten, die erst nach Verlassen des Bildes starten | 95 von 131 | 130 von 987 |
| wartende Aufträge anderer Personen beim Start eines solchen Auftrags (Median) | 51 | 3 |
| richtig bestätigt im Bild (von 75) / Personen mit falscher Bestätigung | 1 / 1 | 27 / 4 |

Orakel für V7 + `exact2`. Die Warteschlange zählt die wartenden Aufträge beim Start jedes Auftrags:

| Filter | richtig im Bild | falsch | Leseaufträge | Warteschlange `active1`, letztes Drittel |
|---|---|---|---|---|
| alle Personen | 27/75 | 4 | 5 496 | 37,5 |
| nur Athleten (nach Rollenannotation) | 28/75 | 3 | 2 013 | 1,6 |
| nur Personen mit gesehener BIB | 28/75 | 3 | 1 585 | 1,2 |

Einordnung (*gedeutet*):
- **0.1.2:** Der Engpass ist die Lesezeit, nicht die Auswahl der Personen. Selbst ein perfekter Filter hebt
  die rechtzeitigen Bestätigungen nur von 1 auf 2.
- **Erkennung mit V7:** Ein perfekter Filter bringt höchstens +1 richtig und −1 falsch. Die späten Aufträge
  bleiben auch mit Orakel. Vermutlich ist die BIB oft erst am Ende der Sichtzeit groß genug.
- **Kapazität mit V7:** Hier wirkt der Filter. Die Warteschlange in `active1` bleibt stabil, die Zahl der
  Aufträge sinkt auf etwa ein Drittel. Eine Relevanzbewertung macht V7 auf der Zielhardware tragfähig, ohne
  die Erkennung zu verbessern.
- **Materialqualität:** Das bisherige Material hat eine schlechte Bildqualität. Erdmannsdorf stammt aus einem
  YouTube-Video mit 720p und etwa 1 Mbit/s, hochskaliert; Rollski aus einem YouTube-Video mit 1080p und etwa
  2 Mbit/s. Erkennungsraten sind deshalb Untergrenzen und dürfen nicht überbewertet werden. Die
  Kapazitätsaussagen hängen davon nicht ab.

## Entscheidung: BIB statt Rolle

Entschieden vom Betreiber am 2026-10-02, nach der Annotation eines Teils der Rollen-Stichprobe:

- **Warum nicht nach Rolle:** Ob jemand Athlet ist, hängt vom Kontext ab und ist eine Sackgasse.
  - Ein Sportler, der als Zuschauer anfeuert, ist kein Athlet.
  - Ein Sportler mit Startnummer am Streckenrand ist einer.
  - Ein Skiroller-Läufer ohne Startnummer auf der Strecke ist einer.
  - Offizielle und Zuschauer, die über die Strecke gehen, sind keine.
- **Stattdessen:** Maßgeblich ist nur **hat Startnummer / hat keine Startnummer**. Für ein
  Startnummernsystem ist das das eigentliche Kriterium. Ein Athlet ohne Startnummer liefert nichts zum Lesen.
- **Gestützt durch:**
  - das Orakel oben: gleiche Erkennung wie der Rollenfilter bei rund 20 % weniger Aufträgen
  - den Holdout-Befund, dass der Bewegungs-Rollenfilter bei Rollski etwa 73 % der relevanten Tracks verliert
    ([HOLDOUT_V1.md](HOLDOUT_V1.md))

**Bedingungen für die Umsetzung (Zielbild, nicht implementiert):**
1. **Zustand je Track:** „BIB gesehen / noch keine gesehen / unklar“. „Keine Startnummer“ heißt nur „bisher
   keine gesehen“, denn die BIB kann später sichtbar werden. Der Zustand senkt die Priorität und sortiert nicht
   endgültig aus. Rolle und BIB sind Evidenz, kein unumkehrbares Gate ([PIPELINE.md](PIPELINE.md)).
2. **Signal vor dem Lesen:** Im Orakel stammt „hat BIB“ aus der Annotation. Live braucht es ein Signal, das
   billiger ist als das Lesen selbst (siehe Plan).
3. **Zuordnung bleibt eigene Stufe:** Fremde Nummern im Ausschnitt und Einblendungen erledigt die Zuordnung
   ([BIB_EVIDENCE.md](BIB_EVIDENCE.md)), nicht die Einteilung.
4. **Rennen ist eine eigene Frage:** Ob eine Beobachtung zum Rennen gehört (Zieleinlauf, Strecke), entscheiden
   Zonen und Linien (`line_crossed`), nicht die Rolle.

Die Rollenbewertung (`racevision/roles.py`) wird im Livedienst nicht genutzt; es ist nichts zurückzubauen.

## Plan

**1. Laufzeit von `feasibility_v1` auf der Zielhardware.**
- Frage: Kommt der BIB-Localizer als Vorfilter überhaupt in Frage?
- Messung: etwa 100 E1-Ausschnitte.
- Bekannt dazu ([BIB_BASELINE_V1.md](BIB_BASELINE_V1.md), [TRACK_DECISION_V1.md](TRACK_DECISION_V1.md)):
  Recall lesbarer Ziel-BIBs nur 67 %, als zusätzliche Stützung (F3) ohne Nutzen.
- Annahme, nicht gemessen: Als RT-DETRv2 kostet er etwa so viel wie die Personenerkennung und damit mehr als
  das Lesen mit V7.

**2. „Lesen als Prüfung“, Simulation auf E1 (Entwicklungsmaterial).**
- Idee: Der erste V7-Auftrag eines Tracks ist zugleich der BIB-Test. Ziffern im Rumpfbereich setzen
  „BIB gesehen“. Bleiben mehrere Versuche ohne Ziffern, sinkt die Priorität des Tracks für eine Weile,
  mit späterem erneutem Versuch.
- Wenige Regelvarianten auf den vorhandenen E1-Vorhersagen, ohne neue Modellläufe.
- Gemessen: richtig, falsch, Aufträge, Warteschlange. Vergleich mit dem Orakel (28/75 bei 1 585 Aufträgen).

**3. Rollen-Stichprobe abschließen.**
- Satz `e1_roles`: 188 Bilder unter der Annotationsschwelle, blind nach Größe und Zufall.
- Ausgewertet wird nur die BIB-Frage (sichtbar / nein / unklar), hochgerechnet auf die Population.
- Zwischenstand nach 144 Bildern: Erdmannsdorf zeigt 7 von 83 eine BIB, Rollski 29 von 61. Bei Rollski
  würde ein Größenfilter viele kleine Personen mit BIB verwerfen.

**4. Danach.**
- Eine Regel, die sich in Schritt 2 bewährt, kommt mit der Regel gegen Teillesungen aus [E1_V1.md](E1_V1.md)
  in einen vorab festgelegten Folgeversuch.
- Getestet wird auf neuem Material, möglichst direkt von einer Kamera mit hoher Bildqualität (Issue
  [#4](https://github.com/richtertoralf/race-vision/issues/4)).

## Ablage

Messdaten und Skripte liegen im E1-Arbeitsordner (`relevance/`, `tools/relevance.py`,
`tools/make_role_sample.py`, Prüfsummen in `relevance/SHA256SUMS`). Nach Abschluss der Stichprobe kommen sie als
neue Fassung des E1-Archivs nach `artifacts/` ([DEVELOPMENT.md](DEVELOPMENT.md)).
