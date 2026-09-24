# End-to-End-Lauf Crosslauf v1: Late Binding über eine ganze Szene

Primärer Ort für den ersten vollständigen Offline-Lauf der BIB-Kette über eine
reale Aufnahme: Tracking → Abfrageplanung → Extraktion → Zuordnung →
Track-Evidenz, mit maschinenlesbarer Ausgabe je Track. Architektur und
Verträge: [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand:** Design und Auswertung festgelegt am 2026-09-24, **bevor** der
Volllauf ausgewertet wurde; ein Pilot über 40–130 s diente nur der Prüfung
der Kette und der Planungsregel. Ergebnisse folgen unten.

## Frage

Kann Race Vision für eine ganze reale Szene viele zunächst anonyme
Läufer-Tracks aufbauen, über ihre Sichtdauer verfolgen, später gewonnene
BIB-Evidenz dem richtigen Track zuordnen und dieses Wissen auf frühere
Medienzeiten desselben Tracks beziehen – ohne dass ein Track früh eine Nummer
braucht?

## Material

`crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4` (Bräunsdorf,
Zieleinlauf), 57,5 min, 1280×720, 15 fps, etwa 0,5 Mbit/s. Die Läufer kommen
aus der Tiefe auf die Kamera zu; die Startnummer wird meist erst kurz vor der
Kamera groß genug. Ein Aktivitätsscan (alle 5 s ein Bild) zeigt über die ganze
Stunde Personen; es gibt kein klar abgegrenztes Rennfenster, daher wird die
ganze Aufnahme verarbeitet. Eine Startliste liegt nicht vor. Das Video
stammt aus einer Entwicklungsquelle (`feasibility_v1` wurde mit Crops daraus
trainiert); für docTR ist es neu.

## Ablauf

`review/e2e_bib_run.py` in getrennten, einzeln wiederholbaren Schritten;
Ausgaben unter `review/e2e_runs/crosslauf_0931_v1/`.

| Schritt | Umsetzung |
|---|---|
| Tracking | unveränderte Pipeline (`python -m racevision`, Standardwerte, 10 Hz), ganze Aufnahme |
| Planung | jeder Track, höchstens alle 0,5 s, solange die Person ≥ 90 px hoch ist; hat sich die Personenbox um weniger als 10 % (Mittelpunkt oder Höhe, relativ zur Höhe) verändert, erst wieder nach 10 s. **Kein Rollen- oder Lifecycle-Filter.** |
| Extraktion | docTR (`db_resnet50` + `parseq`) über `review/doctr_extractor.py` |
| Wissenszeit | Offline-Wiedergabe: `known_at` = Medienzeit des Bildes + 2,0 s angenommene Verarbeitungszeit |
| Zuordnung | `TorsoAttributor` v1: Torsobereich (15–85 % × 15–70 % der Personenbox) gegen alle Personen des Bildes, vorderste Person, Mehrdeutigkeit bleibt offen; fester Bildtext kausal (≥ 3 andere Tracks an gleicher Bildstelle) |
| Track-Evidenz | `Aggregation` v1: Lesungen ab Score 0,5, Summe je Nummer, eindeutige Teilnummern stützen die längere, „plausibel“ bei ≥ 2 Bildern und ≥ 2-facher Stütze gegenüber der besten Konkurrenz |

Die Planungsregel „nur bei veränderter Ansicht“ wurde am Pilot begründet: Eine
stehende Person verbrauchte dort 154 von 297 Anfragen; mit der Regel sind es
15, und keine einzige Zahlenlesung des Pilots geht verloren.

## Auswertung (festgelegt vor dem Volllauf)

Es gibt keine vollständige Ground Truth. Gemessen wird, was die Daten
selbst hergeben; die Richtigkeit wird an einer Stichprobe manuell geprüft
und so benannt.

**Beschreibend (gemessen):**
- Zahl der Tracks, Dauer (Median, 90. Perzentil, Maximum).
- **Läufer-Tracks**, operativ und ohne Rolle: größte Personenhöhe ≥ 180 px
  **und** die Höhe wächst im Track mindestens auf das Doppelte (die Person
  kommt auf die Kamera zu). Diese Definition ist eine Näherung und wird so
  benannt.
- Anteil der Tracks und Läufer-Tracks mit Anfragen, mit Evidenz, mit
  Zahlenlesung, mit Status `plausible` bzw. `unresolved`.
- Zeitlicher Abstand `first_seen` → erste Zahlenlesung und `first_seen` →
  erstes `plausible`, absolut und relativ zur Trackdauer; Anteil, bei dem die
  erste Lesung im letzten Drittel des Tracks liegt.
- Konkurrierende Hypothesen: Tracks mit mehr als einer vollständigen Nummer.
- Zuordnungsgründe aller Zahlenlesungen (`query_person`, `other_person`,
  `static_text`, `no_person`, `ambiguous`).
- **Fragment-Kandidaten:** Ein Track beginnt höchstens 1,5 s nach dem Ende
  eines anderen, seine Startbox ist höchstens doppelt so groß bzw. halb so
  groß wie dessen Endbox und nicht weiter als die kleinere Personenhöhe
  entfernt (präzisiert vor der Auswertung, nach einem Fehler im Pilot).
- **Nummer doppelt:** dieselbe führende Nummer bei mehreren Tracks.

**Manuelle Kontrolle (Sichtung durch Claude, keine menschliche Wahrheit):**
Zufallsstichprobe (Seed 20260924) von Läufer-Tracks, geschichtet nach
Status: bis zu 15 `plausible`, 10 `unresolved`, 15 ohne Lesung. Je Track
werden alle angefragten Bilder mit eingezeichneter Evidenz angesehen und
genau eine Klasse vergeben:

| Klasse | Bedeutung |
|---|---|
| korrekt | führende Nummer stimmt, gehört zu dieser Person |
| nie lesbar | in keinem angefragten Bild ist die Nummer für einen Menschen lesbar |
| OCR versagt | lesbar, aber nichts oder nur Unzusammenhängendes gelesen |
| Teilnummer | nur ein Teil der Nummer gelesen |
| falsche Nummer | eine andere Nummer gelesen (Fehllesung) |
| Nachbar-BIB | Nummer einer anderen Person übernommen |
| falscher Track | richtige Nummer, aber einem anderen Track zugeordnet |
| Einblendung | fester Bildtext als Nummer gelesen |
| Fragment | Track ist nur ein Stück des Laufs; Nummer liegt in einem anderen Stück |
| ID-Wechsel | Track enthält mehrere Personen |
| kein Läufer | Track ist trotz Kriterium kein Läufer |

Mehrfachursachen: die für das Ergebnis entscheidende Klasse zählt, weitere
werden notiert. Die Stichprobe erlaubt Anteile mit breiten Intervallen, keine
Genauigkeit für alle Athleten.

**Time Machine:** Für ausgewählte Tracks wird `lookup` zu einer frühen
Medienzeit mit zwei Wissenszeiten gestellt (vor und nach der ersten
plausiblen Nummer) und das Ergebnis gezeigt.

## Ergebnisse

Folgen nach dem Lauf.
