# End-to-End-Lauf Crosslauf v1: Late Binding über eine ganze Szene

Primärer Ort für den ersten vollständigen Offline-Lauf der BIB-Kette über eine
reale Aufnahme: Tracking → Abfrageplanung → Extraktion → Zuordnung →
Track-Evidenz, mit maschinenlesbarer Ausgabe je Track. Architektur und
Verträge: [BIB_EVIDENCE.md](BIB_EVIDENCE.md).

**Stand:** Design und Auswertung festgelegt am 2026-09-24, **bevor** der
Volllauf ausgewertet wurde (Commit `a00c29f`); ein Pilot über 40–130 s diente
nur der Prüfung der Kette und der Planungsregel. Lauf und Auswertung am
2026-09-24; Ergebnisse unten.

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

## Ergebnisse (2026-09-24)

Laufdaten: `artifacts/e2e-crosslauf-0931-v1.tar.zst` (Git LFS, mit Manifest;
Tracking-Rohdaten, Anfragen, alle Versuche, Ereignisse, Track-Ansichten v1 und
v2). Direkt lesbar: `review/e2e_runs/crosslauf_0931_v1/bib_tracks.doctr.json`
(v2) und `bib_tracks.doctr.v1.json`, Auswertungen `report.doctr*.json`. Die
Track-Ansicht im Archiv hat noch das ältere Format ohne Versuchsverlauf und
Momentaufnahmen (siehe [Kontrolle am Video](#kontrolle-am-video)); maßgeblich
ist die Datei im Repository, die Rohdaten im Archiv sind unverändert.
Rechenzeit auf der Entwicklungs-VM (CPU): Tracking 5,8 h, docTR 2,4 h für
4 708 Anfragen.

### Tracking (gemessen)

947 Tracks über 57,5 min; Dauer im Median 4,5 s, 90. Perzentil 22 s. **135
Läufer-Tracks** nach der Definition oben: Median 12,9 s, 90. Perzentil
28,6 s, 22 länger als 20 s. Sie beginnen typischerweise bei 37 px
Personenhöhe (weit hinten) und enden bei etwa 530 px. Alle 135 sind
`confirmed`, 108 mit Rolle `athlete`, 27 `unknown`. 15 Fragment-Kandidaten
betreffen Läufer-Tracks.

### Late Binding über die ganze Szene (gemessen, Regeln v2)

| Läufer-Tracks (135) | Wert |
|---|---|
| mit Anfragen / mit Evidenz / mit Zahlenlesung | 135 / 118 / 86 |
| Status am Ende: `plausible` / `unresolved` / `no_reading` | **67** / 19 / 49 |
| `first_seen` → erste Zahlenlesung | Median **9,0 s** (10–90 %: 3,5–15,6 s) |
| `first_seen` → erste plausible Nummer (Wissenszeit) | Median **11,5 s** (6,4–18,0 s) |
| Lage der ersten Lesung im Track | Median bei **75 %** der Trackdauer; 60 von 86 im letzten Drittel |
| plausible Nummer bekannt vor Trackende | Median 0,5 s vorher; bei 25 von 67 erst **nach** dem Trackende |
| erste Lesung → plausibel | Median 0,6 s |
| Tracks mit konkurrierenden vollständigen Nummern | 24 |

**Late Binding ist der Normalfall:** Die Nummer entsteht fast immer im
letzten Viertel des Tracks, kurz bevor die Person die Kamera erreicht.

**Time Machine – Anteil der Trackzeit, für den eine plausible Nummer
nutzbar ist**, bei Consumer-Verzögerung *D* (Wissen nutzbar, wenn
`known_at ≤ m + D`; 67 plausible Läufer-Tracks):

| *D* | 0 s | 2 s | 5 s | 10 s | 15 s | 20 s | 30 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| mittlere Abdeckung | 8 % | 23 % | 50 % | 82 % | 96 % | 98 % | 99 % |
| Tracks voll abgedeckt | 0 | 0 | 3 | 21 | 54 | 63 | 66 |

Beispiel (aus `report.doctr.json`): Track 392 ist von 748,8 s bis 794,5 s
sichtbar (46 s). Die Nummer 548 wird bei Medienzeit 792,8 s zuerst gelesen und
ist mit Wissenszeit 795,4 s plausibel – nach dem Trackende. Die Abfrage
„Medienzeit 749,8 s“ liefert mit Wissensstand 794,9 s `548, unresolved`, mit
Wissensstand 795,4 s `548, plausible`, beide Male `projected: true`: Die
Nummer gilt für den frühen Zeitpunkt nur über die Track-Identität.

### Zuordnungsgründe aller Zahlenlesungen (gemessen)

| Grund | v1 | v2 |
|---|---:|---:|
| `query_person` | 336 | 407 |
| `other_person` (Nachbar) | 2 | 2 |
| `static_text` | 58 | 14 |
| `no_person` | 65 | 38 |

### Manuelle Kontrolle (Sichtung durch Claude)

40 Läufer-Tracks, gezogen nach dem v1-Status (Seed 20260924); je Track alle
angefragten Bilder mit Evidenz angesehen. Keine menschliche Wahrheit;
einzelne Nummern im Nahbild eindeutig, entfernte nicht.

| Stichprobe | Befund |
|---|---|
| 15 × `plausible` (v1) | **15 korrekt** (224, 213, 214, 504, 524, 553, 534, 502, 517, 521, 500, 535, 124, 105, 101) – kein falscher Track, keine Nachbar-BIB |
| 10 × `unresolved` (v1) | 2 × Aggregationsregel (211, 217 gut gelesen, von einer Lesung mit Zusatzziffer verdrängt), 2 × Zuordnung verwirft echte BIB (548, 128), 2 × konkurrierende Fehllesungen trotz richtiger Lesung (219, 505), 1 × Teilnummer (BIB klein auf der Hose), 1 × Trikotaufdruck („NEW YORK 92“), 1 × kein Läufer (Helfer), 1 × keine BIB sichtbar |
| 15 × ohne Lesung (v1) | 9 × BIB nie lesbar (seitlich, auf der Hose verdeckt, zu klein), 4 × kein Läufer (sitzende Helfer, Zuschauer), 1 × OCR versagt bei sichtbarer BIB, 1 × Fragment (Nahbild nach dem Ziel) |

Mit den Regeln v2 werden 4 der 10 `unresolved` korrekt `plausible` (211, 217,
548, 128); 1 Track ohne Lesung erhält eine falsche Hintergrundzahl („11“), aber
nur `unresolved`. Unter allen 40 Stichproben-Tracks gibt es in v1 und v2
**keine plausible falsche Nummer**.

Nicht beobachtet: Identitätswechsel innerhalb eines Läufer-Tracks und eine
Nummer am falschen Track. Beobachtet: ein Fragment mit derselben Nummer an
beiden Stücken (Tracks 58 und 67, 204, direkt aneinander anschließend).

### Änderungen am Regelwerk durch den Lauf

Nach der v1-Auswertung, am selben Lauf entwickelt (kein unabhängiger Test):

1. **Zuordnung v2:** Körperbereich statt Torso (x 5–95 %, y 15–100 % der
   Personenbox). Gemessen: Die eigene Nummer lag in 30 verworfenen Lesungen
   bei 71–97 % der Boxhöhe – Nahbilder mit unten angeschnittener Box,
   Nummern auf der Hose.
2. **Fester Bildtext v2:** gleicher Text **und** gleiche Stelle. Mit fester
   Kamera laufen alle Athleten über dieselbe Stelle; die Position allein
   verwarf echte Nummern (535, 514, 500 …), während wirklich feste Texte
   („100“, „11“, Anhängerbeschriftung) denselben Text tragen.
3. **Aggregation v2:** Teilnummer nur, wenn die längere Nummer mindestens so
   oft gelesen wurde. v1 ließ eine einzige Lesung mit Zusatzziffer („4211“)
   eine zehnmal gelesene Nummer („211“) schlucken.

Wirkung auf die 135 Läufer-Tracks: `plausible` 60 → 67, `no_reading` 55 → 49,
`unresolved` 20 → 19; neu sind kurze Hintergrundzahlen als `unresolved`.
Aggregation v3 (siehe [Zieleinläufe](#zieleinläufe-fachliche-population-und-ursachen-2026-09-24))
macht einen weiteren Track plausibel (68). Die Tabellen oben zeigen den
Stand v2.

### Kontrolle am Video

`/e2e` im Review-Server zeigte den Lauf über dem Originalvideo (Ansicht mit [#86](https://github.com/richtertoralf/race-vision/issues/86) entfernt, zuletzt in `6d12ef9`), mit
Wissensstand als Endstand, zu festem *k* oder für einen verzögerten Consumer
([review/README.md](../review/README.md)). Die Ansicht deckte zwei Lücken im
Ausgabevertrag auf, die im Vertrag geschlossen wurden, nicht in der
Oberfläche: Die Track-Ansicht enthielt nur die **Anzahl** der Versuche, nicht
ihren Verlauf, und ihre Zeitleiste nur Führung und Status – für „was war bei
*k* bekannt“ brauchte man den Aggregationscode. Jetzt stehen Versuchsverlauf
und vollständige Momentaufnahmen in `bib_tracks.json`; die Ergebnisse sind
unverändert.

### Austauschbarkeit (geprüft)

Auf dem Pilot wurde docTR ohne Codeänderung durch `feasibility_v1` ersetzt:
Zuordnung, Track-Evidenz und Ausgabe laufen unverändert, dasselbe Schema, der
`Producer` wechselt. Da `feasibility_v1` nur Regionen liefert, erhält kein
Track eine Nummer – die Stufen verlangen Lesungen, nicht ein bestimmtes
Verfahren.

## Zieleinläufe: fachliche Population und Ursachen (2026-09-24)

Nach Sichtung im Viewer (`/e2e`) durch den Nutzer: Viele Tracks liegen
außerhalb des Zielkanals, und bei echten Zieleinläufen scheitert die Nummer
meist aus nachvollziehbaren Gründen. Beides wurde am vorhandenen Lauf
geprüft, ohne neue Inferenz.

**Szene statt Filter.** `review/scenes/crosslauf-finish-live.json` beschreibt
den Kamerastandort: Zone `zielkanal` (Bahn zwischen Bordstein und Absperrung)
und Linie `ziellinie` (Höhe der Mastfüße des Zielbogens), abgelesen am Bild,
nicht vermessen. `racevision/scene.py` leitet daraus je Track
Zonenereignisse ab (Zone betreten/verlassen, Linie gequert mit Richtung,
Medienzeit interpoliert). Sie werden wie BIB-Evidenz an den Track gehängt
(`scene_events` in `bib_tracks.json`); kein Track wird verworfen, und er
behält seine ganze Historie. Die Population eines Consumers ist dann eine
Abfrage, keine Vorverarbeitung.

**Funnel** (`review/e2e_funnel.py`, `funnel.doctr.json`; Stufe 4 und 5 aus der
Sichtung aller Zieleinläufe ohne plausible Nummer in
`sighting_finishers.json`, Sichtung durch Claude):

| Stufe | Tracks |
|---|---:|
| Person-Tracks | 947 |
| im Zielkanal | 265 |
| **Ziellinie in Laufrichtung gequert** | **111** |
| davon Teilnehmer | 107 |
| BIB in mindestens einem Bild vollständig lesbar | 81 |
| mit Zahlenlesung | 75 |
| richtige vollständige Nummer mindestens einmal gelesen | 73 (90 % von 81) |
| plausible Track-Nummer | **65** (80 % von 81, 61 % von 107) |

*Korrigiert nach dem Dichte-Versuch* ([DENSE_QUERIES_V1.md](DENSE_QUERIES_V1.md)):
Die erste Sichtung hatte drei Tracks falsch eingeordnet – 152 (230) und 853
(127) waren in Bildern lesbar, die die Basisplanung nicht angefragt hatte;
bei 684 war die einzige Lesung (344) falsch, die Bilder zeigen 544. Vorher:
79 / 74 statt 81 / 73. Die Änderungen stehen in
`sighting_finishers.json` unter `corrections`.

Die 110 der 111 Querer erfüllen auch die frühere Läufer-Definition; die
Unterscheidung ändert die Zahlen also weniger als erwartet (58 % statt 50 %
plausibel), macht aber die Ursachen sichtbar.

**Ursachen bei den 46 Zieleinläufen ohne plausible Nummer** (Sichtung aller,
Regeln v3):

| Ursache | Tracks |
|---|---:|
| keine BIB vorne sichtbar (nicht vorne getragen, verdeckt, verkehrt herum) | 12 |
| BIB seitlich, klein oder nur kurz sichtbar, nie vollständig lesbar | 9 |
| lesbar, genau **eine** richtige vollständige Lesung (Regel verlangt zwei Bilder) | 6 |
| lesbar, OCR liest falsch (219 → 218/210, 102 → „RO2“, 104 → „1104“, 544 → „344“ …) | 7 |
| lesbar, aber von der Planung nicht in einem lesbaren Bild angefragt | 2 |
| kein Teilnehmer (Kinder, Begleitung, Helferin im Kanal) | 4 |
| nur Teilziffern in einzelnen Bildern, ganze Nummer unsicher | 2 |
| Fragment (Track endet vor der Kamera) | 2 |
| vollständige Lesung plus Teillesung, die auch zu einer Fehllesung passt (505 + „05“, 605) | 1 |
| Trikotaufdruck („NEW YORK 92“) | 1 |

**Teilziffern über die Zeit** (Beobachtung des Nutzers, geprüft): Das Muster
existiert, erklärt aber nur **3 bis 5** der 46 Fälle (2 × nur Teilziffern,
2 × vollständig plus Teil, dazu einzelne unsichere). Die Zeichenlage innerhalb
der Startnummer liefert docTR nicht; seine Teillesungen sind zusammenhängende
Teilstücke (513 → „13“, 505 → „05“). Den häufigeren Fall – eine vollständige
Lesung plus eine passende Teillesung – deckt jetzt **Aggregation v3** ab:
Eine Teillesung, die zu genau einer vollständigen Nummer passt, zählt als
weiteres Bild dieser Nummer. Wirkung: Track 645 (513) wird plausibel; Track
203 bleibt zu Recht ungeklärt, weil „05“ auch zur Fehllesung 605 passt.
Keine weitere Statusänderung im ganzen Lauf.

**Der größere Hebel ist die Zahl der Beweise.** Bei 7 lesbaren BIBs gab es
genau eine Lesung, weil die Nummer nur 1–1,5 s groß genug war und die
Planung höchstens alle 0,5 s fragt. Dichtere Anfragen im Nahbereich des
Zielkanals würden hier mehr bringen als eine räumliche Zeichen-
Zusammensetzung (*Hypothese*, braucht neue Inferenz).

**Zeit relativ zur Ziellinie** (65 plausible Zieleinläufe, Wissenszeit mit
2 s angenommener Latenz): erste Lesung im Median 3,3 s nach der Zielquerung,
plausible Nummer 4,0 s danach (10–90 %: 3,0–6,2 s). Bekannt innerhalb von
5 s nach der Zielquerung: 49, von 10 s: 63, von 60 s: alle 65 (ein Läufer
ging nach dem Ziel 40 s langsam zur Kamera).

## Deutung

- **Der Track trägt als Anker.** Über 67 Läufer mit plausibler Nummer ist
  die spät gewonnene Nummer an den bereits bestehenden Track gebunden und für
  dessen gesamte Anwesenheit abfragbar; in der Stichprobe ohne falsche
  Bindung. Ohne Verzögerung sieht ein Consumer die Nummer praktisch nie
  während des Laufs (8 % der Trackzeit); mit 15–20 s Verzögerung fast immer.
- **Größte Verluste:** (1) BIB im angefragten Material nicht lesbar – seitlich
  oder auf der Hose getragen, verdeckt, zu klein; (2) Nicht-Läufer im
  Läufer-Kriterium; (3) OCR-Fehllesungen trotz lesbarer BIB. Die Zuordnung
  war in v1 ein messbarer Verlust und ist mit v2 nachrangig; Tracking-
  Fragmente und Nachbar-BIBs spielen in dieser Szene kaum eine Rolle (Läufer
  kommen einzeln).
- **Die Stufentrennung hat sich bewährt:** Die drei Fehler, die der Lauf
  aufdeckte, lagen je in genau einer Stufe (Zuordnung zweimal, Aggregation
  einmal) und wurden dort behoben, ohne Extraktion oder Tracking zu
  berühren; die Neuberechnung brauchte keine neue Extraktion.
- **Grenzen:** eine Szene mit meist einzeln einlaufenden Athleten; Gruppen,
  Überholungen und Überdeckungen sind kaum vertreten. Die v2-Regeln sind am
  selben Lauf entwickelt. Die Läufer-Definition enthält Nicht-Läufer. Keine
  Startliste, keine menschliche Nummernwahrheit.
