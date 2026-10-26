# Relevanz und OCR-Last v1

Primärer Ort für die Frage, für welche Personen gelesen werden soll. Der Livedienst liest heute jede Person,
die groß genug ist. Grundlage sind die Daten aus [E1_V1.md](E1_V1.md); Scheduler und Überlast:
[OVERLOAD_V1.md](OVERLOAD_V1.md), Architektur: [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand 2026-10-04:**
- **Gemessen:** Teil A auf E1 (Abschnitt [Messung](#messung-teil-a-gemessen)), dazu Plan-Schritte 1 bis 3
  (Abschnitt [Ergebnisse](#ergebnisse-plan-schritte-1-bis-3)).
- **Entschieden:** Eingeteilt wird nach „hat Startnummer / hat keine“, nicht nach Athlet und Nicht-Athlet
  (Abschnitt [Entscheidung](#entscheidung-bib-statt-rolle)).
- **Geplant:** die nächsten Messungen (Abschnitt [Plan](#plan)).
- **Nicht implementiert:** Am Livedienst ist nichts geändert.

**Zeitbezug:** Diese Aussagen und der Plan beschreiben den Stand vom
2026-10-04. Später wurde im lokalen Livetest v2 eine räumliche/zeitliche
Auswahl geprüft; keine zuverlässige Klassifikation „hat keine BIB“.
Die Ergebnisse zu Localizer-Vorfilter und Fehlversuchspausen bleiben
erhalten. Aktuelle Einordnung, einschließlich Grenzen der früheren
Materialdeutung: [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md) und
[E1_V1.md](E1_V1.md#einordnung-nach-livetest-v2-2026-10-06).

**Aktuelles Zielbild:** [RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md) ist
der verbindliche Ort für Relevanz-, Bildsicherungs- und Abnahmeanforderungen.
Dieser Bericht bewahrt die historischen Versuche und ihre Entscheidungen;
ein fehlender BIB-Hinweis rechtfertigt weiterhin keinen endgültigen Ausschluss.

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

## Ergebnisse Plan-Schritte 1 bis 3

**1. `feasibility_v1` als Vorfilter: ungeeignet (gemessen 2026-10-02).**
- Gleiche 100 E1-Basismomente (Seed 20261002), Zielhardware M75q Gen 5, 6 Torch-Threads.
- Localizer: Median 0,210 s je Bild (p90 0,216 s). V7: Median 0,042 s (p90 0,064 s). Der Localizer ist etwa
  **5× teurer** als das Lesen, das er einsparen soll.
- Zusammen mit dem Recall von 67 % ist er als Vorfilter vor V7 damit erledigt.

**2. „Lesen als Prüfung“: keine Variante ohne Verlust (Simulation auf E1, Entwicklungsmaterial).**
- Regel: Nach k ausgeführten V7-Aufträgen ohne Nummer pausiert ein Track C Sekunden. Seine wartenden Aufträge
  entfallen, danach bekommt er einen neuen Versuch. Eine gelesene Nummer beendet die Regel für den Track.
- v1, jeder Fehlversuch zählt:

| Regel | richtig im Bild | falsch | Aufträge | Warteschlange `active1`, letztes Drittel |
|---|---|---|---|---|
| keine Regel | 27/75 | 4 | 5 415 | 37,5 |
| k=1, 2 s | 22/75 | 2 | 2 759 | 1,0 |
| k=2, 2 s | 22/75 | 4 | 3 673 | 1,6 |
| k=3, 2 s (beste) | 23/75 | 2 | 4 206 | 2,1 |
| k=3, 10 s | 15/75 | 1 | 2 997 | 1,1 |
| Orakel „BIB gesehen“ | 28/75 | 3 | 1 585 | 1,2 |

  Jede Variante kostet 4 bis 17 richtige Bestätigungen. Längere Pausen sparen mehr und verlieren mehr.
- v2, ein Fehlversuch zählt erst ab 400 px Personenhöhe. Prüft die Vermutung, dass v1 Tracks pausiert, solange
  die Person für eine lesbare BIB noch zu klein ist:
  - Die Verluste bleiben, beste Variante wieder k=3, 2 s: 23/75, 3 falsch.
  - Die Einsparung verschwindet: 5 316 statt 5 415 Aufträge, Warteschlange 20,7.
- Einordnung (*gedeutet*):
  - Die Vermutung aus v1 trifft nicht zu. Verloren gehen Tracks, die schon groß im Bild sind und deren Nummer
    erst bei späteren Versuchen lesbar wird, etwa wegen Drehung, Verdeckung oder Bewegungsunschärfe.
  - Die Einsparung in v1 kam fast nur von kleinen Personen. Die 400-px-Grenze stammt von Erdmannsdorf; bei
    Rollski (Annotationsschwelle 250 px) ist sie grob.
  - Ein „BIB gesehen“-Signal allein aus fehlgeschlagenen Leseversuchen reicht nicht. Es braucht ein eigenes,
    billiges Signal, oder die Priorität sinkt nur, statt Aufträge zu streichen.

**3. Stichprobe unter der Annotationsschwelle: abgeschlossen (188 Bilder, 2026-10-04).**
- Nur die BIB-Frage zählt. Hochgerechnet je Band mit Gewicht Band-Tracks / Stichprobe.

| Ort | Tracks unter der Schwelle (geschätzt) | davon mit sichtbarer BIB | Basismomente dieser Tracks mit BIB |
|---|---|---|---|
| Erdmannsdorf (400 px) | 261 | 45 (17 %), 7 unklar | 26 % |
| Rollski (250 px) | 304 | 142 (47 %) | 31 % |

- Auffällig: Bei Rollski `frauenziel` zeigen 16 von 20 Personen im kleinsten Band (90–150 px) eine BIB.
- Einordnung (*gedeutet*):
  - Unter der Schwelle gehen bei Erdmannsdorf etwa drei Viertel, bei Rollski etwa zwei Drittel der Basismomente
    an Personen ohne sichtbare BIB. Ein „BIB gesehen“-Signal hätte dort also viel einzusparen.
  - Ein reiner Größenfilter ist keine Lösung: Bei Rollski würde er viele kleine Personen mit BIB verwerfen.
  - „BIB sichtbar“ heißt nicht „lesbar“. Bei dieser Größe und Bildqualität ist ein großer Teil dieser BIBs
    vermutlich nicht lesbar.

## Plan

**1. Laufzeit von `feasibility_v1` auf der Zielhardware.** Erledigt, siehe [Ergebnisse](#ergebnisse-plan-schritte-1-bis-3).
- Frage: Kommt der BIB-Localizer als Vorfilter überhaupt in Frage?
- Messung: etwa 100 E1-Ausschnitte.
- Bekannt dazu ([BIB_BASELINE_V1.md](BIB_BASELINE_V1.md), [TRACK_DECISION_V1.md](TRACK_DECISION_V1.md)):
  Recall lesbarer Ziel-BIBs nur 67 %, als zusätzliche Stützung (F3) ohne Nutzen.
- Annahme, nicht gemessen: Als RT-DETRv2 kostet er etwa so viel wie die Personenerkennung und damit mehr als
  das Lesen mit V7.

**2. „Lesen als Prüfung“, Simulation auf E1 (Entwicklungsmaterial).** Erledigt (v1, v2), siehe
[Ergebnisse](#ergebnisse-plan-schritte-1-bis-3).
- Idee: Der erste V7-Auftrag eines Tracks ist zugleich der BIB-Test. Ziffern im Rumpfbereich setzen
  „BIB gesehen“. Bleiben mehrere Versuche ohne Ziffern, sinkt die Priorität des Tracks für eine Weile,
  mit späterem erneutem Versuch.
- Wenige Regelvarianten auf den vorhandenen E1-Vorhersagen, ohne neue Modellläufe.
- Gemessen: richtig, falsch, Aufträge, Warteschlange. Vergleich mit dem Orakel (28/75 bei 1 585 Aufträgen).

**3. Rollen-Stichprobe abschließen.** Erledigt, siehe [Ergebnisse](#ergebnisse-plan-schritte-1-bis-3).
- Satz `e1_roles`: 188 Bilder unter der Annotationsschwelle, blind nach Größe und Zufall.
- Ausgewertet wird nur die BIB-Frage (sichtbar / nein / unklar), hochgerechnet auf die Population.

**4. Danach.**
- Schritt 2 hat keine verlustfreie Regel ergeben. Offen ist, ob eine reine Priorisierung (Aufträge nach hinten
  statt streichen) oder ein billiges Signal (z. B. aus dem Personendetektor) trägt.
- Eine Regel, die sich bewährt, kommt mit der Regel gegen Teillesungen aus [E1_V1.md](E1_V1.md)
  in einen vorab festgelegten Folgeversuch.
- Getestet wird auf neuem Material, möglichst direkt von einer Kamera mit hoher Bildqualität (Issue
  [#4](https://github.com/richtertoralf/race-vision/issues/4)).

## Ablage

Messdaten und Skripte liegen im E1-Archiv `artifacts/experiment-e1-v2.tar.zst` (`relevance/`, `tools/relevance.py`,
`tools/make_role_sample.py`, `tools/localizer_timing.py`, `tools/probe_sim.py`, `tools/probe_sim_v2.py`,
`tools/role_sample_eval.py`, Prüfsummen in `relevance/SHA256SUMS`). Wiederherstellen siehe
[E1_V1.md](E1_V1.md) und [DEVELOPMENT.md](DEVELOPMENT.md).
