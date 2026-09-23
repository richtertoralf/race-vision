# Holdout v1 – Befunde, Verlustrechnung und Review-Methode

Stand 2026-09-23. Dieses Dokument wertet den ersten unveränderten
Holdout-Lauf `review/holdout_runs/holdout_v1` aus und beschreibt die
nachgelagerte Review-Studie `holdout_v1_review`. Der Lauf, seine Config und
seine Predictions bleiben unverändert; alles Neue liegt unter
`review/holdout_reviews/`.

**Es gibt für diesen Lauf keine Ground Truth.** Alle Zahlen zählen Tracks oder
Crops, keine realen Personen, und sind keine Precision-/Recall-Werte.

## Was gelaufen ist

| | |
|---|---|
| Quellen | Erdmannsdorf (Crosslauf-Zieleinlauf, YouTube, 1280×720, AV1), Rollski Oederan Kontrollpunkt (YouTube 2022, 1920×1080, H.264); Identität und Prüfsummen in `artifacts/holdout-v1-sources.json` |
| Segmente | 13, vor der Inferenz rein visuell gewählt (`review/holdout_intervals_v1.json`) |
| Personen/Tracking | `python -m racevision`, Standardparameter, also **`--roles motion`** (Rollen nur aus Bewegung) |
| Kandidaten | `racevision.m3a` Standard: `confirmed` + Rolle `athlete` + Einzelbild ≥ 18 % und ≥ 120 px, kein Seitenrand, plausibles Seitenverhältnis, Detection ≥ 0.35 |
| BIB | `feasibility_v1/best`, Schwelle 0.10, 1366 Crops |

## Verlustkette (Population, gemessen)

Die Schichten sind **faktorisiert**: Die M3-Bildregel wird für jeden Track
rollen- und lifecycle-unabhängig neu angewandt (`review/holdout_review_sample.py`).
Für bestätigte `athlete`-Tracks reproduziert das `bib_eligible` des Laufs
exakt (506/506). Damit enthält `role_blocked` nur Tracks, die *allein* an der
Rolle scheitern, `lifecycle_blocked` nur solche, die *allein* am Lifecycle
scheitern.

| Schicht | Erdmannsdorf | Rollski |
|---|---:|---:|
| alle Tracks | 990 | 1663 |
| `reference` – erreicht den Localizer | 287 | 62 |
| `role_blocked` – geeignet, bestätigt, Rolle ≠ `athlete` | 223 | 250 |
| `lifecycle_blocked` – geeignet, nie bestätigt | 53 | 27 |
| `geometry_blocked` – bestätigt, kein geeignetes Bild | 302 | 832 |
| `provisional_other` – nie bestätigt, kein geeignetes Bild | 125 | 492 |

Eine frühere, sequentielle Schichtung („max. Höhe ≥ 18 %“) hatte den
Lifecycle-Verlust in Erdmannsdorf fast doppelt so hoch ausgewiesen (95): Viele
dieser Tracks haben kein einziges M3-taugliches Bild (Seitenrand,
Seitenverhältnis).

## Verifizierte Befunde

1. **`official`/`spectator` sind im Bewegungsmodus konstruktionsbedingt
   unmöglich.** `roles.assess()` teilt die Bystander-Masse ohne Bildevidenz
   exakt hälftig; der Vorsprung zwischen beiden ist 0 < `min_margin` (0.10),
   also wird jede Nicht-Athlet-Einschätzung `unknown`.
2. **Der Holdout lief mit einer anderen Rollenkonfiguration als die
   Entwicklung.** Die M2.1-Läufe (Quelle der BIB-Trainingsdaten) enthalten
   SigLIP-2-Evidenz; alle Holdout-Tracks haben keine.
3. **Das Bewegungsmodell passt nicht zu stehenden Athleten** (Rollski-
   Kontrollstelle). Visuell: `unknown`-Tracks mit lesbaren Nummern, Offizielle
   als `athlete`.
4. **Nie bestätigte große Tracks sind überwiegend Randerscheinungen.**
   Erdmannsdorf: 62 von 95 berühren den Bildrand, 64 leben < 0,5 s; sie
   scheitern fast immer am Dauer-Weg (< 0,8 s) ohne drei starke Detections.
   Typisch sind Personen, die dicht an der Kamera vorbeigehen. Ob darunter
   Athleten mit sichtbarer BIB sind, misst `lifecycle_blocked`.
5. **Das BIB-Training ist nicht belastbar ausgewählt.** 40 Epochen, konstante
   Lernrate ohne Scheduler, eingefrorener Backbone, 168 Bilder (21 ohne BIB).
   Der Checkpoint wurde nach `val_loss` gewählt; die mitgeloggte Kennzahl
   „Recall bei Schwelle 0.5“ ist in allen Epochen 0 und damit wertlos, weil
   kein Score 0.5 erreicht. Die absoluten Scores (Holdout 0.10–0.242) sagen
   deshalb nichts über eine spätere Schwelle.
6. **Die Evaluationssplits sind zu klein für Modellvergleiche.** Val/Test
   haben je 36 Bilder mit 35/36 Boxen; das 95-%-Intervall eines Recalls von
   0.8 ist dort etwa ±0.13. Unterschiede zwischen Varianten unterhalb von
   ~15 Prozentpunkten sind damit nicht messbar.
7. **Localizer-Fehlerklassen** (Sichtung, nicht quantifiziert):
   Einblendungen, Logos, Helm/Knie/Hände, Reflexstreifen, BIB der
   Nachbarperson am Crop-Rand, Mehrfachboxen; dazu verpasste, gut lesbare
   Rollski-Westen.
8. **Zwei „Negativsegmente“ sind keine**; festgehalten in
   `review/holdout_reviews/holdout_v1_segment_notes.json`.
9. **Auflösung.** Training nur 1280×720, Rollski 1920×1080; 18 % sind 130 bzw.
   194 px. Innerhalb einer Quelle sind Prozent und Pixel proportional; über
   zwei Quellen ist Auflösung mit Sportart, BIB-Typ, Kamera und Codec
   vermengt. Ob Pixel oder Prozent das bessere Maß ist, lässt sich mit diesem
   Holdout **nicht** empirisch entscheiden – nur physikalisch argumentieren:
   Der Localizer skaliert jeden Crop auf 640×640; relevant ist die Pixelzahl
   auf der BIB im Originalbild.

## Weitere Befunde

* **Crops werden ohne Padding auf 640×640 gestreckt** (typisch 5,8×
  horizontal, 2,5× vertikal), in Training und Inferenz gleich. Das Problem ist
  weniger die Streckung selbst als ihre Varianz: Die BIB-Form hängt von der
  Personenbreite ab (Stöcke, Arme, Nahaufnahmen). Padding ist eine Hypothese,
  kein belegter Gewinn.
* **Horizontal Flip** ist für Lokalisierung unkritisch, für Recognition nicht.
* **Die Trainingsdaten stammen nur aus Tracks, die das Gate passiert haben.**
* **`qualitative/`** ist nicht repräsentativ (erste 24 Pfade, ein Segment);
  **`summary.json`** mischt Boxen und Crops.
* **Doku (inzwischen behoben):** `docs/PIPELINE.md` sagte „Localization …
  not implemented“, `feasibility_v1` war nicht dokumentiert. Beides steht
  jetzt in [PIPELINE.md](PIPELINE.md) und [BIB_LOCALIZATION.md](BIB_LOCALIZATION.md).

## `holdout_v1_review`

### Was er misst

Population: Tracks der 13 Segmente, die der Tracker ausgegeben hat, je Quelle
getrennt. Zwei Fragen:

1. **Gate:** Anteil „Athlet mit sichtbarer BIB“ in `reference`,
   `role_blocked` und `lifecycle_blocked`, hochgerechnet auf die Schicht.
2. **Größe:** Größenleiter *derselben* Person (je ein Bild bei 10–12, 12–15
   und 15–18 % Bildhöhe), nur für Athleten, deren BIB im besten Bild
   mindestens sichtbar war. Ausgewertet nach Pixelhöhe, je Quelle.

Nicht gemessen: Personen, die nie ein Track werden (Detektor), Tracks ohne
geeignetes Bild (nur gezählt), Fragmentierung, Qualität des Localizers.
Letztere gehört in BIB-Boxen auf Holdout-Crops (`/annotate`), weil diese für
jedes künftige Modell wiederverwendbar sind.

### Stichprobe

Je Quelle 25 `reference`, 25 `role_blocked`, 12 `lifecycle_blocked`, einfache
Zufallsstichprobe je Schicht (Seed im Manifest), insgesamt 124 Tracks. Je
Track bis zu fünf M3-taugliche Bilder: vier zeitlich verteilte, das größte immer
dabei, plus bis zu drei Leiterbilder. Das Manifest hält Prüfsummen des Laufs
und der Quellvideos sowie den Code-Stand fest; die Bildausschnitte sind daraus
reproduzierbar.

Verblindung: Schicht, Rolle, Lifecycle, Segment und Track-ID werden nicht
angezeigt, die Reihenfolge ist gemischt.

### Urteilsregeln

* **Person:** *Athlet/in* = trägt Wettkampfkleidung/BIB oder ist erkennbar im
  Rennen bzw. an Start/Ziel als Teilnehmer. Helfer, Offizielle, Zuschauer,
  Kamerapersonal = *kein/e Athlet/in*. *Boxfehler*, wenn die grüne Box nicht
  im Wesentlichen eine Person umfasst.
* **Startnummer** (bestes gezeigtes Bild, nur die Person in der Box):
  *lesbar* = alle Ziffern sicher; *sichtbar* = BIB-Fläche eindeutig zu sehen,
  Ziffern nicht sicher (auch teilweise verdeckt); *keine BIB zu sehen*. Grund
  optional: Rücken/Seite, verdeckt, Vorderseite ohne BIB, zu klein/unscharf.
* **Leiter:** dieselben drei Stufen je Bild. Im Zweifel die niedrigere Stufe.
* Im Zweifel hilft der Link zur Videostelle.

„Localization sinnvoll“ wird abgeleitet (lesbar oder sichtbar), nicht gefragt.

### Statistik

Innerhalb einer Schicht: Anteil mit 95-%-Wilson-Intervall. Hochrechnung:
Anteil × Schichtgröße, Intervall ebenso skaliert (ohne
Endlichkeitskorrektur, also eher zu breit; vollständig erhobene Schichten sind
markiert). Schichten werden nie ungewichtet gepoolt; Quellen werden getrennt
berichtet. Die Leiter hat Bilder als Einheit, mehrere je Track – die Zahl der
Tracks steht daneben. Bei 25 je Schicht ist ein Anteil auf etwa ±19
Prozentpunkte bestimmt; das reicht für die Frage „vernachlässigbar oder
wesentlich“, nicht für Feinvergleiche.

## Ergebnisse `holdout_v1_review` (Sichtung 2026-09-23)

Vollständiger Report: `review/holdout_reviews/holdout_v1_review/report.md`.
„Relevant“ = Athlet mit mindestens sichtbarer BIB. Tracks, keine Personen.

| Quelle | Schicht | N | relevant | Tracks gesch. (95 %) |
|---|---|---:|---|---|
| Erdmannsdorf | `reference` | 287 | 17/25 (68 %) | 195 (139–238) |
| Erdmannsdorf | `role_blocked` | 223 | 2/25 (8 %) | 18 (5–56) |
| Erdmannsdorf | `lifecycle_blocked` | 53 | 0/12 | 0 (0–13) |
| Rollski | `reference` | 62 | 12/25 (48 %) | 30 (19–41) |
| Rollski | `role_blocked` | 250 | 8/25 (32 %) | 80 (43–129) |
| Rollski | `lifecycle_blocked` | 27 | 0/12 | 0 (0–7) |

* **Rolle (Bewegungsmodus):** In Erdmannsdorf verliert das Gate wenig
  (Punktschätzung rund 8 % der relevanten geeigneten Tracks). Bei Rollski
  verliert es mehr relevante Tracks, als es durchlässt: rund 73 % (grob
  51–87 %). Gemessen ist das Gate *ohne* Bildmodell.
* **Lifecycle:** 0 von 24 nie bestätigten, geometrisch geeigneten Tracks
  sind relevant. Kein wesentlicher Verlust.
* **Präzision des Gates:** Von den Tracks, die heute den Localizer erreichen,
  sind 80 % (Erdmannsdorf) bzw. 68 % (Rollski) Athleten, relevant 68 % bzw.
  48 %.
* **Lesbarkeit:** Bei Rollski ist die BIB häufig sichtbar, aber nicht lesbar
  (`reference` 12 sichtbar, 7 lesbar); in Erdmannsdorf sind fast alle
  sichtbaren BIBs lesbar.
* **Größenleiter:** nur 12 von 97 Bildern in 4 Tracks beantwortet und bewusst
  abgebrochen – sie misst bei Rollski nicht die Größe (nächster Abschnitt).
  Die Größenfrage bleibt offen.

### Befund aus der Sichtung: BIB-Sichtbarkeit ist zeitlich spärlich

Bei Rollski und Skilanglauf ist die BIB derselben Person innerhalb weniger
Sekunden oft nur auf wenigen Bildern erkennbar – Arme, Stöcke und die
Körperdrehung im Schritt verdecken sie immer wieder, auch bei 5 ausgewerteten
Bildern je Sekunde. Die beantworteten Leitern zeigen das direkt: Track 490
ist bei 126 px sichtbar, bei 154 px nicht zu sehen, bei 187 px lesbar; Track
428 bei 117 px sichtbar, bei 159 px lesbar, bei 194 px wieder nur sichtbar.

Folgen:

* **Ein Bild je Größenband misst den Moment, nicht die Größe.** Eine
  Größenschwelle lässt sich für diese Sportarten nur aus dem *besten* Bild
  eines Größenbereichs bestimmen, also aus vielen Bildern je Band.
* **Die Bildauswahl wird wichtiger als die Größenschwelle.** M3 wählt je
  Track vier zeitlich verteilte Bilder nach Größe, Schärfe und Detection –
  ohne Rücksicht darauf, ob die BIB gerade frei ist. Bei spärlicher
  Sichtbarkeit verfehlt das leicht genau die wenigen brauchbaren Momente.
  Das betrifft den Localizer-Recall pro Track unmittelbar.
* **Für den Live-Betrieb** heißt das: viele Versuche je Track in dichter
  zeitlicher Folge und Aggregation über den Track, statt weniger
  ausgewählter Bilder. Wie dicht, ist eine Messfrage (die Detektion tastet
  mit konfigurierten 10 Hz ab; der tatsächliche Durchsatz auf der
  Entwicklungs-VM liegt weit darunter, siehe `docs/BASELINE_MEASUREMENTS.md`).

### Beobachtungsgelegenheiten der relevanten Tracks

Erzeugt mit `review/holdout_opportunities.py` aus den unveränderten
Rohbeobachtungen, nur für die in der Sichtung als relevant beurteilten
Tracks (Athlet mit mindestens sichtbarer BIB). „M3-tauglich“ heißt: Das Bild
besteht die unveränderte M3-Bildregel (≥ 18 % und ≥ 120 px, kein Seitenrand,
Seitenverhältnis, Detection ≥ 0.35), ohne Rollen- und Lifecycle-Filter.

| Median (Q1–Q3) | Erdmannsdorf, Crosslauf (19 Tracks) | Rollski, Skating (20 Tracks) |
|---|---|---|
| Trackdauer | 15,0 s (9,5–23,7) | 9,4 s (4,9–16,5) |
| Beobachtungen (10 Hz) | 150 (84–236) | 92 (46–162) |
| davon M3-tauglich | 65 (52–81) | 11 (7–16) |
| taugliches Zeitfenster | 6,8 s (5,4–9,2) | 1,3 s (0,7–3,0) |
| Quellbilder im Fenster (30 fps) | 204 (162–276) | 39 (22–90) |
| von M3 gewählte Crops | 4 | 4, bzw. 0 bei den 8 an der Rolle blockierten |

* **M3 nutzt einen kleinen Teil.** In Erdmannsdorf 4 von typischerweise 65
  tauglichen Beobachtungen, bei Rollski 4 von 11 – ohne Rücksicht darauf, ob
  die BIB im gewählten Moment frei ist.
* **Crosslauf und Rollski unterscheiden sich stark.** Die Rollski-Athleten
  sind zwar im Mittel 9 s im Bild, aber nur kurz groß genug. Das taugliche
  Fenster ist vor allem durch die 18-%-Grenze begrenzt.
* **Eine feste Mindesttrackdauer von 3 s wird durch die Daten nicht
  gestützt.** Bei Rollski wäre das taugliche Fenster in 15 von 20 relevanten
  Tracks kürzer, in 7 sogar unter 1 s; 3 relevante Tracks sind insgesamt
  kürzer als 3 s. In Erdmannsdorf wären es 3 von 19 Fenstern.

Grenzen dieser Aussagen: „Zeitfenster“ reicht von der ersten bis zur letzten
tauglichen Beobachtung und kann Lücken enthalten. Beobachtungen gibt es nur im
10-Hz-Takt der Detektion; die Zahl der Quellbilder ist eine Obergrenze, keine
Zahl verfügbarer Boxen. Es sind 39 Tracks aus zwei Quellen, Tracks sind keine
Personen, und ob die BIB in einer tauglichen Beobachtung tatsächlich frei ist,
ist nicht gemessen. Genau das untersucht die temporale BIB-Studie
([#5](https://github.com/richtertoralf/race-vision/issues/5)). Laufzeiten
der Stufen: `docs/BASELINE_MEASUREMENTS.md`.

**Arbeitshypothese, nicht beschlossen:** Ein Track sollte vermutlich nicht
wegen einer Mindestdauer verworfen werden. Entscheidend könnte die Zahl
brauchbarer Beobachtungsgelegenheiten sein. Ein 1,2-s-Track mit drei guten
BIB-Sichtfenstern kann wertvoller sein als ein 10-s-Track, in dem die
Startnummer nie frei ist. Ziel von Race Vision sind zuverlässige,
zeitgestempelte BIB-Beobachtungen, nicht möglichst lange Personen-Tracks.

Abweichung vom Protokoll, offen dokumentiert: Das eingefrorene Instrument
verlangte die BIB-Frage auch bei Nicht-Athleten und behandelte Tracks mit
offener Leiter als unvollständig; nach dieser Regel wären nur 19 Urteile
auswertbar gewesen. Die Rohurteile wurden unverändert committet, erst danach
die Regel geändert: BIB nur bei Athleten oder unklarer Person, Leiter
getrennt ausgewiesen. Die Relevanzdefinition bleibt dieselbe (Nicht-Athleten
sind nie relevant). Ein Track (Person offen) ist nicht auswertbar.

## Eingefrorener Stand und Wiederherstellung

Das Messinstrument wurde **vor der ersten manuellen Annotation** eingefroren.
Maßgeblich sind die Prüfsummen in den Manifesten, nicht dieses Dokument.

| Was | Wo | Nachweis |
|---|---|---|
| Harness, der `holdout_v1` erzeugt hat | `review/bib_holdout_run.py`, `review/holdout_intervals_v1.json` | Git, Datei vor Laufstart zuletzt geändert |
| Laufdaten `holdout_v1` (Rohbeobachtungen, Track-Zusammenfassungen, M3-Crops, Predictions, Log) | `artifacts/holdout-v1-run.tar.zst` (Git LFS) | `artifacts/holdout-v1-run.manifest.json`: SHA-256 und Größe des Archivs und jeder Datei |
| Quellvideos | nur lokal unter `holdout-videos/`, nicht versioniert | `artifacts/holdout-v1-sources.json`: YouTube-ID, Format, Auflösung, Größe, SHA-256; zusätzlich `video_sha256` im Review-Manifest |
| Review-Code | Git | `code.commit` im Review-Manifest, `code.uncommitted` leer |
| Stichprobe | `review/holdout_reviews/holdout_v1_review/manifest.json` | Seed, angeforderte und tatsächliche Größen, Schichtgrößen, Prüfsummen der Laufdateien, Tool-Versionen |
| Gezeigte Bilder | `artifacts/holdout-v1-review-frames.tar.zst` (Git LFS) | SHA-256 je Bild im Review-Manifest und im Archiv-Manifest |
| Urteile | `review/holdout_reviews/holdout_v1_review/judgements.json` | entsteht erst mit der Sichtung |

Die Quellvideos (zusammen gut 3 GB) sind bewusst nicht in LFS: Sie werden für
Auswertung und Nachweis nicht gebraucht, weil Laufdaten und gezeigte Bilder
selbst archiviert sind. Ein erneuter Download von YouTube ist nicht
zwingend bytegleich; ob eine Kopie die verwendete ist, zeigt ihr SHA-256.

Wiederherstellen und prüfen (im Repository-Wurzelverzeichnis):

```bash
git lfs pull --include "artifacts/holdout-v1-*.tar.zst"
zstd -dc artifacts/holdout-v1-run.tar.zst | tar -x
zstd -dc artifacts/holdout-v1-review-frames.tar.zst | tar -x
python3 review/archive_artifacts.py check artifacts/holdout-v1-run.manifest.json --tree
python3 review/holdout_review.py verify            # mit --videos auch die Quellvideos
```

Die Stichprobe ist deterministisch: `holdout_review_sample.py` mit demselben
Lauf, Seed und Code erzeugt dieselben 124 Tracks, dieselben Bildzeitpunkte und
– bei gleichen Versionen von FFmpeg und Pillow – bytegleiche Bilder.

## Empfohlene Reihenfolge

1. ~~Review~~ – erledigt, Ergebnisse oben.
2. **BIB-Boxen auf Holdout-Crops** als echter Holdout-Testsatz für jedes
   künftige Modell, getrennt nach Quelle.
3. **Ohne neuen Detektionslauf:** den bestehenden Localizer auch auf die
   Schichten `role_blocked` und `lifecycle_blocked` anwenden (M3-Harvest aus
   den vorhandenen Rohdaten mit `--roles alle --include-provisional`). Das zeigt, ob der Localizer
   selbst Athleten von Nicht-Athleten trennt – die eigentliche Frage hinter dem
   Rollen-Gate.
4. **Temporale BIB-Studie**
   ([#5](https://github.com/richtertoralf/race-vision/issues/5)): wie viele und
   welche Beobachtungsgelegenheiten ein Track braucht, gemessen mit den
   vorhandenen Review-Urteilen und 10-Hz-Beobachtungen, ohne neue Detektion.
   Der Aufbau ist eine Hypothese und wird nach Abschluss dieses Reviews
   nachgeschärft.
5. Erst danach Architektur (Rolle als Evidenz/Priorität statt Gate),
   Größenkriterium und ein kontrolliertes Trainingsexperiment.
