# Ground-Truth-Review für Tracks

> Was race-vision glaubt, und was ein Mensch sieht, sind zwei verschiedene
> Datensätze. Sie werden nie vermischt.

Dieses Dokument beschreibt, wie menschliche Bewertungen von Tracks erfasst,
gespeichert und ausgewertet werden.

Umgesetzt in [`review/groundtruth.py`](../review/groundtruth.py), bedient über
den vorhandenen Sichtungsplayer unter [`review/`](../review/).

Andere menschliche Urteile haben eigene primäre Orte: BIB-Boxen auf Crops in
[BIB_DATASET.md](BIB_DATASET.md), Urteile zum Localization-Smoke-Test in
[BIB_LOCALIZATION.md](BIB_LOCALIZATION.md), der verblindete Holdout-Review in
[HOLDOUT_V1.md](HOLDOUT_V1.md).

---

## Zweck

Nach M2.1 gibt es automatische Aussagen: eine Rolle je Track, einen Score,
einen Lebenszyklus. Was fehlt, ist der Maßstab. Solange niemand hingesehen hat,
ist `athlete 0,94` nur eine Zahl — sie sagt nichts darüber, ob dort wirklich ein
Sportler war.

Ground Truth schließt diese Lücke. Damit lässt sich anschließend beantworten:

* Wie oft liegt die Rollenklassifikation richtig?
* Welche Sportler werden übersehen?
* Wo ist nicht die Rolle falsch, sondern die Spur kaputt?
* Wo fehlt ein Track vollständig, obwohl ein Sportler im Bild ist?

Ohne diese Grundlage wäre jedes Nachjustieren der Schwellenwerte ein Raten.

---

## Warum automatische Ergebnisse nie überschrieben werden

Die Dateien `debug/*.jsonl` und `debug/*.tracks.jsonl` sind das **Messergebnis
eines Laufs**. Sie werden ausschließlich gelesen.

Würde ein menschliches Urteil dort hineingeschrieben, ginge die Information
verloren, die eigentlich gebraucht wird: *was hat der Algorithmus ausgegeben?*
Man könnte nach einer Korrektur nicht mehr sagen, ob eine Verbesserung vom
neuen Code kam oder davon, dass jemand die alten Zahlen überschrieben hat.

Die menschlichen Urteile liegen deshalb in einer eigenen Datei:

```text
review/track_ground_truth.json
```

Ein Test stellt sicher, dass ein Urteil die automatischen Dateien byteweise
unverändert lässt.

---

## Die wichtigste Regel: nicht bewertet ist kein Fehler

Eine Sichtung darf jederzeit abgebrochen werden. Ein Video darf zu drei Prozent
gesichtet sein. Daraus folgt:

| Zustand | Bedeutung |
|---|---|
| Track **bewertet** | geht in die Auswertung ein |
| Track **nicht bewertet** | weder richtig noch falsch — zählt als *nicht bewertet* |
| Zeitbereich **nicht gesichtet** | erzeugt keine verpassten Athleten |

Insbesondere gilt:

* Ein Track, den niemand bewertet hat, ist **kein** false negative und **kein**
  verpasster Athlet.
* Ein nicht gesichteter Abschnitt ist **kein** Fehler des Systems und **keine**
  unvollständige Ground Truth mit Fehlerstatus.
* `Athlete fehlt` zählt **nur**, wo ein Mensch ausdrücklich hingesehen und es
  vermerkt hat.
* Es gibt **keine Warnung**, weil eine Sichtung unvollständig ist.
  Unvollständig ist der Normalfall.

In der Oberfläche steht „noch nicht beurteilt“ deshalb gedämpft und nicht in
einer Warnfarbe. Es ist eine Feststellung, kein Mangel.

---

## Labeldefinitionen

### Person

Drei Werte, bewusst grob:

| Label | Bedeutung |
|---|---|
| `athlete` | Diese Person nimmt am Wettkampf teil. race-vision sollte sie als Sportler behandeln. |
| `not_athlete` | Diese Person ist für race-vision **kein** Sportler. |
| `unclear` | Aus dem Bildmaterial lässt es sich nicht sicher entscheiden. |

**Warum nicht feiner?** Zwischen Kampfrichter, Helfer, Zeitnehmer und Zuschauer
zu unterscheiden, hilft der Ground Truth nicht: alle vier sind „kein Sportler“,
und die Grenze zwischen ihnen ist auf einem 200 px hohen Ausschnitt ohnehin
Auslegungssache. Die automatische Klassifikation unterscheidet sie weiterhin —
die Ground Truth misst nur, was zählt.

**Auch richtig erkannte Athleten werden markiert.** Sonst entstünde eine Datei,
die nur Fehler enthält, und daraus ließe sich keine Precision rechnen.

`unclear` ist ein vollwertiges Ergebnis. Wer sich nicht sicher ist, soll es
sagen; erfundene Sicherheit wäre schlimmer als eine Lücke.

### Trackfehler

Ein **getrenntes Feld**, keine vierte Rolle. Eine Person kann richtig als
Sportler eingestuft und die Spur trotzdem kaputt sein — beides gleichzeitig
festzuhalten ist der ganze Sinn der Trennung.

| Wert | Bedeutung |
|---|---|
| `id_switch` | Die Kennung wechselt sichtbar auf eine andere Person. |
| `merged` | Zwei Personen werden als ein Track geführt. |
| `split` | Derselbe Sportler wird unnötig auf mehrere Tracks aufgeteilt. |
| `wrong_box` | Die Box gehört zeitweise eindeutig zu einer anderen Person. |
| `other` | Etwas anderes ist offensichtlich falsch. |
| *leer* | kein Trackfehler |

Trackfehler werden **separat ausgewiesen** und verändern Precision und Recall
nicht. Sie messen das Tracking, nicht die Rollenklassifikation.

### Athlete fehlt

Eine eigene Fehlerklasse: im Bild ist eindeutig ein Sportler zu sehen, für den
**kein sinnvoll auswählbarer Track existiert**.

Gespeichert werden Videozeitpunkt, wenn verfügbar der Quellzeitstempel, eine
optionale Notiz und eine optionale Bildposition.

Das ist nicht dasselbe wie eine falsche Rolle: hier hat nicht die Einschätzung
versagt, sondern Erkennung oder Tracking. Die beiden zu vermischen würde
verdecken, woran zu arbeiten ist — deshalb geht `Athlete fehlt` **nicht** in
den Recall ein, sondern wird eigens gezählt.

---

## Datenformat

```json
{
  "version": 1,
  "sessions": {
    "debug/m2.1-A-crosslauf-sport.mp4": {
      "source_video": "crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4",
      "coverage": "partial",
      "reviewed_ranges": [{ "from": 74.0, "to": 95.0 }],
      "updated_at": "2026-09-20T13:38:22+02:00",
      "tracks": {
        "51": {
          "track_id": 51,
          "t": 134.255,
          "frame": 820,
          "bbox": [1240.8, 267.4, 1292.4, 390.3],
          "automatic_role": "athlete",
          "automatic_role_score": 0.532,
          "track_state": "confirmed",
          "human_role": "not_athlete",
          "track_error": null,
          "note": "steht hinter der Absperrung, schaut zu",
          "created_at": "…",
          "updated_at": "…"
        }
      },
      "missing_athletes": [
        {
          "t": 93.3,
          "source_t": 146.235,
          "x": 0.47,
          "y": 0.4,
          "note": "Läufer in der Ferne auf der Bahn, kein Track vorhanden",
          "created_at": "…"
        }
      ]
    }
  }
}
```

### Warum nicht nur die Track-ID

Track-Kennungen sind **nicht stabil über Algorithmus-Versionen**. Ändert sich
etwas am Tracker, wird aus ID 47 womöglich ID 51 — und jedes Urteil zeigte auf
die falsche Person.

Gespeichert werden deshalb zusätzlich:

* `source_video` — welche Aufnahme,
* `t` — der Zeitstempel **im Quellvideo**,
* `bbox` — die Box zum Zeitpunkt der Bewertung.

Damit lässt sich ein Urteil später über Zeit und Ort wiederfinden, auch wenn
die Kennung eine andere ist. Die ID bleibt der bequeme Schlüssel, sie ist aber
nicht die Identität.

Die automatische Aussage (`automatic_role`, `automatic_role_score`,
`track_state`) wird **mitgeschrieben**, nicht nachgeschlagen: sonst änderte
sich die Auswertung alter Urteile, sobald ein neuer Lauf die Trackdatei
ersetzt.

### Eine Bewertung je Track

Ein Track wird **einmal** bewertet, nicht Bild für Bild. Eine zweite Bewertung
desselben Tracks ersetzt die erste. Schlüssel ist die Track-Kennung innerhalb
der Sitzung, und bereits bewertete Tracks sind in der Oberfläche als solche
gekennzeichnet.

---

## Zwei Zeitachsen

Das Debugvideo hat **ein Bild je ausgewertetem Bild** und läuft mit der
Detection Cadence, typischerweise 10 fps. Der Zeitstempel in den Beobachtungen
ist dagegen die Position in der **Quellaufnahme**.

Bei einer Quelle mit schwankender Bildrate laufen beide auseinander: Sekunde 78
im Debugvideo kann Sekunde 130 in der Aufnahme sein.

Verbindendes Element ist deshalb immer die **Bildnummer**:

```text
frame = round(Abspielposition × fps des Debugvideos)
```

Nur darüber passen Video und Beobachtungen zusammen. Die Zeitstempel tun es
nicht.

### Warum die Bildnummer und nicht die Zeit

Nachgemessen am Volllauf `m2.1-full-crosslauf-braunsdorf`: das Debugvideo hat
33 353 Bilder bei exakt 10 fps, die Beobachtungsdatei reicht bis Bildnummer
33 352. Beide Achsen decken sich also bildgenau, während die Quellzeit
auseinanderläuft — Debugsekunde 114,4 ist Quellsekunde 122,3, weil die Quelle
streckenweise nur 15 fps liefert und der 10-Hz-Takt sie nicht trifft.

Ein Abgleich über 1 201 aufeinanderfolgende Bilder ergab **null Abweichungen**
zwischen dem, was im Debugbild gezeichnet ist, und dem, was der Server für
dieses Bild liefert.

---

## Bedienung

Der Bereich **Track Review** erscheint im vorhandenen Player automatisch, sobald
zu einem Video Trackdaten vorliegen — also für `debug/*.mp4`, neben denen eine
`.jsonl` und eine `.tracks.jsonl` liegen. Für alle anderen Videos bleibt er
unsichtbar.

1. **Quellvideo** prüfen. Es wird aus dem Dateinamen geraten und lässt sich
   überschreiben.
2. Video laufen lassen. Unter *Tracks an dieser Stelle* stehen die Tracks, die
   im gerade sichtbaren Bild aktiv sind — mit Kennung, automatischer Rolle,
   Score, Lebenszyklus (`ID` bestätigt, `P` vorläufig), Boxhöhe und dem
   Vermerk, ob schon bewertet wurde.
3. Track anklicken. Keine Eingabe einer Kennung — sie steht in den Daten.
   Unter *Alle Tracks des Laufs* steht zusätzlich jeder Track des Videos; ein
   Klick springt in die Mitte seiner Lebensdauer und wählt ihn aus. Das ist
   nötig, weil ein kurzlebiger Track nicht durch Anhalten zu treffen ist: eine
   Spur über drei Bilder ist drei Zehntelsekunden lang zu sehen, und gerade
   solche Spuren sind interessant — im Volllauf Bräunsdorf ist `P 41` ein
   deutlich erkennbarer Läufer mit Startnummer, den der Lebenszyklus nie
   bestätigt hat.
4. **Athlet**, **kein Athlet** oder **unklar** wählen. Bei Bedarf zusätzlich
   einen **Trackfehler** und eine Notiz.
5. Sieht man einen Sportler ohne brauchbaren Track: **An dieser Stelle melden**.
6. Über **Bereich beginnt hier** / **bis hier merken** lassen sich die
   tatsächlich gesichteten Zeitbereiche festhalten.
7. **Sichtung: teilweise / vollständig** setzt den Abdeckungsgrad.

Die Auswertung darunter aktualisiert sich mit jeder Bewertung.

Bewusst **ohne neue Tastenkürzel**: der Player hat weiterhin nur die vier aus
M1 (Leertaste, ←/→, `M`), alles Übrige ist sichtbar und anklickbar.

---

## Auswertungslogik

| automatisch | menschlich | zählt als |
|---|---|---|
| `athlete` | `athlete` | true positive |
| `athlete` | `not_athlete` | false positive |
| nicht `athlete` | `athlete` | verpasster Athlet |
| nicht `athlete` | `not_athlete` | richtig verworfen |
| beliebig | `unclear` | **gar nicht** |

Dazu getrennt:

* **Trackfehler** — je Art gezählt, ohne Einfluss auf Precision und Recall.
* **Athlete fehlt** — eigene Zahl, ebenfalls ohne Einfluss auf den Recall.
* **nicht bewertet** — eine Zahl, kein Fehler.

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + verpasste Athleten)
```

Beide **ausschließlich über manuell bewertete Tracks**. Gibt es nichts zu
rechnen, steht dort `–` und nicht `0 %` — eine Null wäre eine Falschaussage.

Es gibt **keine gemeinsame Kennzahl über mehrere Videos**. Benchmark- und
Stressmaterial gehören nicht in denselben Topf, und ein zu zehn Prozent
gesichtetes Video sagt etwas anderes als ein vollständig gesichtetes. Die
Auswertung unter `/api/ground-truth/report` weist deshalb je Video getrennt aus.

---

## Vollständig oder teilweise gesichtet

Ground Truth darf in einem Evaluationslauf festlegen, welche Tracks zur
bewerteten Kohorte gehören. Das ist eine Eigenschaft der Messung. Der
produktive Detector-, Tracking- und M3-Pfad verwendet diese Labels nicht; ein
Label kann dort weder einen Track auswählen noch eine Kandidatenentscheidung
ändern. Deshalb sind Kohortenwahl und Produktionsabhängigkeit getrennt zu
berichten.

| `coverage` | Bedeutung |
|---|---|
| `partial` | Vorgabe. Es wurde ein Teil gesichtet; über den Rest wird nichts behauptet. |
| `complete` | Das Video wurde vollständig durchgesehen; nicht bewertete Tracks waren bewusst nicht bewertungswürdig. |

Zusätzlich lassen sich die tatsächlich gesichteten Zeitbereiche vermerken.
Überlappende Bereiche werden zusammengelegt.

Der Abdeckungsgrad **verrechnet nichts**. Er steht im Bericht, damit sich eine
Zahl richtig einordnen lässt — `Recall 100 %` bei elf von 89 bewerteten Tracks
heißt etwas anderes als bei 89 von 89.

---

## Benchmark- gegen Stressmaterial

Die Videos sind nicht gleichwertig und werden nicht gemeinsam ausgewertet.

**A) Benchmark — statische Zielkamera**

Bräunsdorf (Crosslauf), Oederan (Rollski), Herbstcross Sayda. Feste Kamera,
frontale Zielansicht. Hier ist stabile Erkennung die Erwartung, und ein
vollständiges Ground-Truth-Review ist sinnvoll.

**B) Exploration und Stress — Produktionsmaterial**

Massenstartrennen aus echten Fernsehproduktionen unter `youtube/`: wechselnde
Kameras, Schwenks, Zooms, harte Schnitte, dichte Gruppen.

Hier wird in dieser Stufe **keine** durchgehend gute Erkennung erwartet.
Gesichtet werden nur einzelne zusammenhängende Szenen von ein bis fünf Minuten,
mit der Frage: gibt es überhaupt verwertbare Abschnitte?

Besonders zu vermerken sind dort drei Dinge, weil sie die Bewegungsmerkmale
direkt betreffen:

* **Zoom** — die Rollenlogik wertet wachsende Boxhöhe als Hinweis auf einen
  sich nähernden Sportler. Zoomt die Kamera, wächst das ganze Bild. Was dabei
  entsteht, sieht für die Merkmale aus wie eine Annäherung.
* **Schwenk** — verschiebt alle Boxen gleichzeitig und verfälscht Weg,
  Geradlinigkeit und Geschwindigkeit.
* **Schnitt** — der Bildinhalt wechselt vollständig, Tracks können den Schnitt
  überleben und danach auf einer anderen Person sitzen.

Solche Beobachtungen gehören in die Notiz des jeweiligen Tracks oder in die
Videonotiz. Eine Kompensation der Kamerabewegung ist **nicht** Teil dieser
Stufe.

---

## Grenzen der Aussagekraft

1. **Die Ground Truth ist eine Meinung.** Ob die Person am Zeitnahmetisch ein
   Helfer oder ein Zuschauer ist, entscheidet ein Mensch nach Augenschein.
   Zwei Personen können zu verschiedenen Ergebnissen kommen; für `athlete`
   gegen `not_athlete` ist die Streuung klein, für Grenzfälle nicht.

2. **Bewertet wird, was auffällt.** Wer ein Video durchsieht, bewertet eher die
   großen, auffälligen Tracks. Eine Precision über elf bewertete Tracks ist
   deshalb nicht dieselbe Größe wie eine über alle 89.

3. **Die Auswahl ist nicht zufällig.** Solange nicht vollständig gesichtet
   wird, ist jede Quote eine Aussage über die gesichteten Tracks, nicht über
   den Lauf.

4. **Track-IDs ändern sich.** Zeitstempel und Box sind mitgespeichert. Eine
   Rückzuordnung auf die Kennungen eines neuen Laufs gibt es nur als eigenes
   Werkzeug mit strenger Eindeutigkeitsprüfung (`racevision.migrate`, siehe
   [BIB_CANDIDATES.md](BIB_CANDIDATES.md#migration-m2-urteile-auf-m21-heben));
   der Review selbst ordnet nicht automatisch um.

5. **`Athlete fehlt` ist nicht vollständig.** Es zählt nur, was jemand gesehen
   und vermerkt hat — nie alles, was das System übersehen hat.

6. **Ein Urteil ist ein Personenlabel, keine Aussage über den Lebenszyklus.**
   `P 41 → Athlet` heißt „diese verfolgte Person ist ein Sportler", nicht
   „provisional war falsch". Beides wird getrennt ausgewertet: aus denselben
   Daten lassen sich Erkennung, Bestätigung und Rollenklassifikation einzeln
   messen.

Deshalb: **keine gemeinsame Gesamtquote behaupten**, solange die Datenbasis
unvollständig ist.

---

## Wie die Daten später verwendet werden

Die Ground Truth ist die Voraussetzung dafür, überhaupt etwas verbessern zu
dürfen. Konkret:

* **Schwellenwerte prüfen statt raten.** Die Bestätigungsregel aus M2.1 und die
  Rollenschwellen lassen sich gegen die bewerteten Tracks nachrechnen: was
  ändert sich an Precision und Recall, wenn eine Schwelle verschoben wird?
* **Prompts prüfen.** Die `official`-Prompts mussten in M2 zweimal überarbeitet
  werden, beurteilt an 21 von Hand angesehenen Ausschnitten. Mit einer
  wachsenden Ground Truth wird daraus eine Messung.
* **Fehlerklassen trennen.** Erst die getrennte Zählung von Rollenfehlern,
  Trackfehlern und fehlenden Tracks zeigt, wo der Aufwand hingehört — am
  Detektor, am Tracker oder an der Rollenlogik.
* **Regressionen bemerken.** Nach einer Änderung lässt sich derselbe Abschnitt
  erneut auswerten und mit dem vorigen Stand vergleichen.

Keine dieser Auswertungen darf automatisch Parameter verändern. Sie liefern die
Zahlen; entschieden wird davon getrennt.
