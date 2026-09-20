# race-vision

`race-vision` ist ein eigenständiges Modul zur visuellen Erkennung von Sportlern und deren Startnummern in laufenden Videostreams.

Das Projekt soll aus einem Videostream ableiten können, **welcher Sportler mit welcher Startnummer zu welchem Zeitpunkt im Bild erkannt wurde**.

`race-vision` ist dabei bewusst kein Wettkampf-, Ergebnis- oder Produktionssystem. Es stellt ausschließlich Beobachtungen aus dem Videobild bereit, die von anderen Anwendungen weiterverarbeitet werden können.

---

## Ziel des Projekts

Das grundlegende Ziel lautet:

> **Videostream rein – erkannte Startnummern mit Zeitpunkt und Erkennungswahrscheinlichkeit raus.**

Das System soll laufende Videostreams analysieren und erkennen:

* ob sich Sportler mit sichtbarer Startnummer im Bild befinden,
* welche Startnummer wahrscheinlich erkannt wurde,
* mit welcher Sicherheit diese Startnummer erkannt wurde,
* zu welchem Zeitpunkt die Beobachtung erfolgt ist,
* wo sich der erkannte Sportler innerhalb des Bildes befindet.

Eine vollständige Erkennung aller Sportler ist ausdrücklich nicht erforderlich.

Auch eine teilweise Erkennung kann bereits wertvoll sein.

Wenn beispielsweise von zehn vorbeilaufenden Sportlern sechs zuverlässig erkannt werden, stehen für diese sechs Sportler zusätzliche Informationen zur Verfügung, die anschließend von anderen Systemen genutzt werden können.

---

# Grundidee

`race-vision` arbeitet als unabhängiger visueller Sensor.

Das Modul kennt keine Bedeutung einer Startnummer.

Es meldet beispielsweise lediglich:

> Startnummer 128 wurde zu Zeitpunkt X mit hoher Wahrscheinlichkeit erkannt.

Andere Systeme können daraus später ableiten:

* welcher Teilnehmer diese Startnummer trägt,
* welche Altersklasse startet,
* welcher Sportler gerade führt,
* welcher Teilnehmer an einer bestimmten Kameraposition vorbeigekommen ist,
* welche Grafik eingeblendet werden soll,
* welche Kamera für eine Produktion interessant sein könnte.

Diese Interpretation ist ausdrücklich **nicht Aufgabe von `race-vision`**.

---

# Eigenständiges Projekt

`race-vision` wird als eigenständiges Projekt entwickelt.

Es darf nicht von der Live Production Engine, der GFX Engine oder einer bestimmten Zeitnahme-Software abhängig sein.

Das Modul soll vollständig eigenständig verwendet werden können.

Beispielsweise:

```text
Videostream
     ↓
 race-vision
     ↓
erkannte Startnummern
```

Eine spätere Integration kann unter anderem erfolgen mit:

* Live Production Engine
* GFX Engine
* RaceResult
* WinLaufen
* eigenen Wettkampf- oder Analyseprogrammen
* Monitoring- oder Logging-Systemen

Diese Systeme bleiben jedoch außerhalb von `race-vision`.

---

# Kernaufgabe

Die zentrale Aufgabe des Projekts ist bewusst klein gehalten.

`race-vision` soll:

1. einen laufenden Videostream beobachten,
2. Sportler im Bild erkennen,
3. sichtbare Startnummern erkennen,
4. erkannte Startnummern einem beobachteten Sportler zuordnen,
5. die Beobachtung über einen kurzen Zeitraum stabilisieren,
6. Zeitpunkt, Startnummer und Erkennungswahrscheinlichkeit melden.

Dabei soll das System auch dann funktionieren, wenn keinerlei zusätzliche Wettkampfdaten vorhanden sind.

---

# Startnummernerkennung ohne Startliste

Eine Startliste ist **keine Voraussetzung** für den Betrieb.

Das System soll beispielsweise auch bei einem unbekannten Wettbewerb unmittelbar eingesetzt werden können:

```text
Kamera
  ↓
race-vision
  ↓
BIB 128 – hohe Wahrscheinlichkeit
BIB 371 – mittlere Wahrscheinlichkeit
BIB 52 – hohe Wahrscheinlichkeit
```

Die Erkennung basiert zunächst ausschließlich auf dem Videobild.

Dadurch bleibt das System unabhängig von Veranstaltungssoftware und Datenquellen.

---

# Optionale spätere Plausibilisierung

Zusätzliche Systeme dürfen die Ergebnisse später verbessern.

Beispielsweise kann ein anderes Modul wissen, dass bei einem Wettbewerb nur folgende Startnummern vergeben wurden:

```text
126
128
129
131
371
```

Dieses System kann eine erkannte Startnummer anschließend gegen die vorhandene Startliste prüfen.

Eine solche Plausibilisierung gehört jedoch **nicht zum Kern von `race-vision`**.

Die Aufgabe von `race-vision` endet bei der visuellen Beobachtung.

---

# Beobachtungen statt Entscheidungen

`race-vision` trifft keine Entscheidungen über das Wettkampfgeschehen.

Eine Meldung kann sinngemäß lauten:

> Sportler mit Startnummer 128 wurde um 14:32:17 erkannt.
> Wahrscheinlichkeit der Erkennung: 91 %.

Nicht:

> Startnummer 128 führt den Wettbewerb.

Nicht:

> Max Mustermann befindet sich auf Platz 1.

Nicht:

> Jetzt sollte die Grafik von Max Mustermann eingeblendet werden.

Diese Schlussfolgerungen gehören in andere Systeme.

---

# Sportler verfolgen

Ein Sportler soll während seiner Bewegung durch das Kamerabild als dieselbe beobachtete Person erkannt werden können.

Damit kann die Startnummer über mehrere aufeinanderfolgende Beobachtungen stabilisiert werden.

Beispielsweise:

```text
Sportler erscheint im Bild
        ↓
Startnummer teilweise sichtbar
        ↓
Startnummer besser sichtbar
        ↓
Startnummer kurz verdeckt
        ↓
Sportler verlässt das Bild
```

Das System soll daraus möglichst eine zusammenhängende Beobachtung erzeugen und nicht jeden einzelnen Bildmoment als neuen Sportler behandeln.

---

# Erkennungswahrscheinlichkeit

Jede erkannte Startnummer soll mit einer Erkennungswahrscheinlichkeit beziehungsweise Confidence ausgegeben werden.

Beispielsweise:

```text
BIB 128
Confidence 93 %
```

Damit kann ein nachgelagertes System selbst entscheiden, wie mit der Information umgegangen wird.

Beispielsweise könnte ein anderes System:

* nur sehr sichere Erkennungen verwenden,
* mehrere Beobachtungen miteinander vergleichen,
* eine Startliste zur Plausibilisierung verwenden,
* unsichere Erkennungen ignorieren.

`race-vision` selbst entscheidet nicht, welche Erkennungswahrscheinlichkeit für einen bestimmten Anwendungsfall ausreichend ist.

---

# Zeitpunkt der Beobachtung

Jede relevante Beobachtung muss einem Zeitpunkt zugeordnet werden können.

Damit soll später nachvollziehbar sein:

> Zu welchem Zeitpunkt befand sich Startnummer 128 an dieser Kameraposition?

Diese Zeitinformation ist ein zentraler Bestandteil des Projekts.

Sie ermöglicht spätere Anwendungen wie:

* Streckenbeobachtung,
* Zuordnung verschiedener Kamerapositionen,
* Wettkampfanalyse,
* automatische Grafiken,
* Produktionsentscheidungen,
* Ereignisprotokolle.

---

# Virtuelle Linien

Das Projekt soll darauf vorbereitet sein, innerhalb eines Kamerabildes virtuelle Linien definieren zu können.

Beispiel:

```text
            virtuelle Linie
                   │
                   │
─────────────── Strecke ───────────────
            Läufer →
```

Wenn ein erkannter Sportler diese Linie passiert, kann ein Ereignis erzeugt werden.

Sinngemäß:

> Startnummer 128 hat virtuelle Linie A zum Zeitpunkt X passiert.

Damit entsteht neben der allgemeinen Beobachtung eines Sportlers eine wesentlich genauere Positionsinformation.

---

# Keine Bedeutung der virtuellen Linie

`race-vision` kennt nicht die sportliche Bedeutung einer virtuellen Linie.

Die Linie kann später beispielsweise verwendet werden als:

* Startlinie,
* Ziellinie,
* Zwischenpunkt,
* Kameraposition,
* Streckenabschnitt,
* Übergabepunkt,
* Messpunkt.

Für `race-vision` bleibt sie lediglich:

> virtuelle Linie A

Die Interpretation übernimmt ein anderes System.

---

# Debug- und Testdarstellung

Für Entwicklung, Tests und Kontrolle soll eine visuelle Darstellung möglich sein.

Dabei können erkannte Sportler im Videobild markiert werden.

Beispielsweise:

```text
┌───────────────────────────┐
│                           │
│      ┌─────────────┐      │
│      │ BIB 128     │      │
│      │ 93 %        │      │
│      └─────────────┘      │
│                           │
│                │          │
│                │ Linie A  │
│                │          │
└───────────────────────────┘
```

Diese Darstellung dient hauptsächlich der Überprüfung der Erkennungsqualität.

Sie ist nicht die eigentliche Ausgabe des Systems.

---

# Was `race-vision` wird

`race-vision` wird ein:

* eigenständiger visueller Sensor für Sportveranstaltungen,
* Startnummernerkennungssystem für Videostreams,
* Beobachtungssystem für Sportler innerhalb eines Kamerabildes,
* zeitbezogenes Ereignissystem,
* optionales Eingangssystem für andere Produktions- oder Wettkampfsysteme.

Der Fokus liegt auf:

> **sehen, erkennen und melden**

nicht auf:

> **interpretieren, entscheiden und steuern**

---

# Was `race-vision` ausdrücklich nicht wird

`race-vision` ist keine vollständige Wettkampfsoftware.

Folgende Aufgaben gehören ausdrücklich nicht zum Projekt:

* Teilnehmerverwaltung
* Startlistenverwaltung
* Ergebnisberechnung
* Zeitnahme
* Platzierungsberechnung
* Altersklassenberechnung
* Ermittlung von Führenden
* RaceResult-Logik
* WinLaufen-Logik
* Livestream-Regie
* automatische Kamerasteuerung
* Grafiksteuerung
* Overlay-Erzeugung für Zuschauer
* Program-Management
* Live Production Engine
* GFX Engine
* Ergebnispräsentation

Diese Funktionen können `race-vision` später verwenden, gehören aber nicht in dieses Projekt.

---

# Verhältnis zur Live Production Engine

`race-vision` ist unabhängig von der Live Production Engine.

Eine spätere Verbindung kann beispielsweise so aussehen:

```text
                    ┌───────────────┐
Video ─────────────►│  race-vision  │
                    └───────┬───────┘
                            │
                            │ Beobachtungen
                            ▼
                  Live Production Engine
```

Die Live Production Engine kann die Beobachtungen anschließend in ihren eigenen Kontext einordnen.

Beispielsweise könnte sie später erkennen:

> Auf `course-2-live` wurde gerade Startnummer 128 erkannt.

Was daraus folgt, entscheidet ausschließlich die Live Production Engine beziehungsweise deren Program Manager.

---

# Verhältnis zur GFX Engine

Auch die GFX Engine kann die Beobachtungen später nutzen.

Beispielsweise:

```text
race-vision
     ↓
BIB 128 erkannt
     ↓
Teilnehmerdaten
     ↓
Max Mustermann
SC Beispiel
M40
     ↓
GFX Engine
```

Die Zuordnung von Startnummer zu Name, Verein oder Klasse gehört jedoch nicht zu `race-vision`.

---

# Projektprinzipien

## 1. Kleine Verantwortung

Das Projekt beantwortet im Kern nur die Frage:

> Welche Startnummer sehe ich wann und wo?

---

## 2. Unabhängigkeit

Keine andere Anwendung darf für den grundlegenden Betrieb erforderlich sein.

---

## 3. Beobachtung statt Interpretation

Das System liefert Fakten beziehungsweise Wahrscheinlichkeiten aus dem Videobild.

Die Bedeutung dieser Beobachtungen entsteht außerhalb des Projekts.

---

## 4. Unvollständige Erkennung ist akzeptabel

Das System muss nicht jeden Sportler erkennen.

Eine zuverlässig erkannte Teilmenge ist wertvoller als eine vermeintlich vollständige, aber unzuverlässige Erkennung.

---

## 5. Unsicherheit sichtbar machen

Erkennungen werden nicht als absolute Wahrheit behandelt.

Die Wahrscheinlichkeit einer Erkennung ist Bestandteil des Ergebnisses.

---

## 6. Erweiterbar, aber nicht überladen

Das Projekt soll spätere Erweiterungen ermöglichen, ohne bereits heute Funktionen anderer Systeme zu übernehmen.

---

# Erste Projektstufe

Die erste nutzbare Version soll ausschließlich zeigen, dass die Grundidee zuverlässig funktioniert.

Sie soll:

* einen laufenden Videostream beobachten,
* Sportler erkennen,
* Startnummern lesen,
* erkannte Sportler während ihrer Bewegung verfolgen,
* Startnummern über mehrere Beobachtungen stabilisieren,
* Zeitpunkt und Wahrscheinlichkeit ausgeben,
* optional erkannte Sportler im Testbild markieren.

Keine Wettkampflogik.

Keine Startlisten.

Keine Ergebnisdaten.

Keine Integration mit anderen Systemen als Voraussetzung.

---

# Zweite Projektstufe

Nach erfolgreicher Grundfunktion kann die Erkennung um virtuelle Linien ergänzt werden.

Damit kann zusätzlich gemeldet werden:

> Startnummer X hat Position Y zum Zeitpunkt Z passiert.

Diese Information bleibt ebenfalls vollständig neutral und enthält keine Interpretation des Wettkampfgeschehens.

---

# Spätere Erweiterungen

Mögliche spätere Erweiterungen können sein:

* mehrere virtuelle Linien oder Bereiche,
* parallele Kamerastreams,
* bessere Wiedererkennung eines Sportlers,
* externe Plausibilisierung erkannter Startnummern,
* Kombination mehrerer Beobachtungen,
* standardisierte Ereignisschnittstellen,
* Integration in Live Production Engine oder GFX Engine.

Diese Erweiterungen dürfen das zentrale Prinzip nicht verändern:

> `race-vision` erkennt das Geschehen im Videobild. Andere Systeme entscheiden, was dieses Geschehen bedeutet.

---

# Beispiel

Ein Sportler läuft durch das Bild.

`race-vision` erkennt:

```text
Sportler erkannt

Startnummer:
128

Erkennungswahrscheinlichkeit:
92 %

Zeitpunkt:
14:32:17.420

Position:
Kamerabild / Track

Virtuelle Linie A:
14:32:18.050 passiert
```

Damit endet die Aufgabe von `race-vision`.

Ob Startnummer 128:

* Max Mustermann ist,
* in der M40 startet,
* gerade führt,
* eingeblendet werden soll,
* von einer anderen Kamera gezeigt werden soll,

ist Aufgabe anderer Systeme.

---

# Vision

Langfristig kann `race-vision` zu einem allgemeinen visuellen Sensor für Sportproduktionen werden.

Die grundlegende Idee bleibt dabei sehr einfach:

> Eine Kamera zeigt nicht nur Bilder.
> `race-vision` macht daraus beobachtbare Ereignisse.

Für den ersten Entwicklungsschritt konzentriert sich das Projekt ausschließlich auf die zuverlässige Erkennung von Sportlern und deren Startnummern in laufenden Videostreams.

---



# Anhang: Beobachtung über einen Zeitraum

## Der Track ist die Ausgabeeinheit

Eine einzelne Bildauswertung liefert eine unsichere Lesung. Ein über mehrere Sekunden verfolgter Sportler liefert viele.

Während ein Sportler durch das Bild läuft, ändern sich Distanz, Blickwinkel, Faltenwurf und Bewegungsphase. Darin liegen meist einige gut lesbare Bilder, auch wenn der überwiegende Teil der Frames unbrauchbar ist.

Die Ausgabe von `race-vision` bezieht sich daher auf einen beobachteten Sportler und nicht auf einen Bildmoment:

```text
Beobachtung #47
Erste Sichtung:   14:32:14.120
Letzte Sichtung:  14:32:19.480
Verwertete Bilder: 8 von 134
Kandidaten:       128 (0.91), 126 (0.06), 129 (0.03)
```

Die Identität der beobachteten Person innerhalb des Tracks gilt als sicher, die zugeordnete Startnummer bleibt eine Wahrscheinlichkeit.

## Bildauswahl statt Bildmenge

Die meisten Bilder eines Tracks sind für die Startnummernerkennung wertlos – verdeckt, zu stark verkürzt, unscharf oder zu klein. Alle Bilder durch die Erkennung zu schicken kostet Rechenzeit und erzeugt vor allem zusätzliche Fehllesungen.

Stattdessen wird pro Track vorgefiltert. Bewertet werden:

* Größe der erkannten Startnummernfläche,
* Seitenverhältnis als Maß für die perspektivische Verkürzung,
* lokale Schärfe.

Nur die besten Bilder eines Tracks gehen in die eigentliche Zeichenerkennung. Die Bewegungsunschärfe schwankt dabei innerhalb eines Laufzyklus, sodass sich auch bei bewegten Sportlern einzelne scharfe Momente finden lassen.

## Abhängigkeit vom Blickwinkel

Der Blickwinkel entscheidet stärker über die Erkennbarkeit als die Auflösung.

Eine Startnummer zeigt nach vorn. Eine Kamera am Streckenrand sieht sie daher nur so lange brauchbar, wie der Sportler schräg von vorn heranläuft. Sobald er seitlich auf Höhe der Kamera ist, ist die Nummer stark verkürzt oder verdeckt.

Das verwertbare Zeitfenster liegt damit in der Anlaufphase, typischerweise in den letzten Sekunden vor dem Vorbeilaufen. Der Track läuft darüber hinaus weiter, um die Zuordnung zusammenzuhalten und Mehrfachzählungen zu vermeiden.

Ein normaler Produktionsstream reicht dafür aus. Auch bei 720p, 25 fps und unter 1 Mbit/s sind Startnummern lesbar, solange der Winkel stimmt und die Ziffernhöhe etwa 25 bis 30 Pixel erreicht. Eine zusätzliche Erkennungskamera ist nicht vorgesehen – `race-vision` arbeitet mit dem Bild, das ohnehin produziert wird.

## Bewegte Kamera

Ein Produktionsstream wird geschwenkt und gezoomt. Übliche Tracking-Verfahren verknüpfen Erkennungen über die Überlappung zwischen aufeinanderfolgenden Bildern und verlieren den Track, sobald sich das gesamte Bild verschiebt.

Das Tracking muss daher die globale Bildbewegung schätzen und herausrechnen, bevor Erkennungen einander zugeordnet werden.

Daraus folgt außerdem: eine im Bild definierte Linie bezeichnet bei bewegter Kamera keinen festen Punkt der Strecke mehr. Linienereignisse sind nur gültig, solange die Kamera ruht. Das System erkennt diesen Zustand selbst und meldet andernfalls keine Linienpassagen.

## Kandidatenliste statt Einzelwert

Jede Beobachtung gibt mehrere Startnummern-Kandidaten mit ihrer jeweiligen Wahrscheinlichkeit aus.

Das ist die Information, die ein nachgelagertes System für eine Plausibilisierung gegen eine Startliste benötigt: wenn 128 im Wettbewerb gar nicht vergeben wurde, 126 jedoch schon, ermöglicht erst die Kandidatenliste diese Korrektur. `race-vision` trifft diese Entscheidung weiterhin nicht – es verschweigt lediglich die Alternativen nicht.

Mehrere übereinstimmende Lesungen aus ähnlichen Bildern sind dabei weniger wert als wenige Lesungen aus deutlich verschiedenen Blickwinkeln und Distanzen. Ein systematischer Lesefehler, etwa durch eine Falte im Stoff, wiederholt sich über viele aufeinanderfolgende Bilder hinweg identisch.

Bei zwei annähernd gleich starken Kandidaten liegt häufig kein unsicheres Leseergebnis vor, sondern ein zerrissener Track, in dem sich Lesungen zweier Personen vermischt haben. Solche Fälle werden als unsicher gekennzeichnet statt aufgelöst.

## Erwartete Erkennungsrate

Die Erkennungsrate bezieht sich auf einzelne Kamerapassagen, nicht auf Sportler.

Bei freier Sicht und günstigem Winkel ist eine hohe Trefferquote erreichbar. Im Pulk werden kameranahe Sportler erkannt und verdeckte verloren; über mehrere Runden gleicht sich das teilweise aus, weil sich die Positionen ändern.

Eine Fehlzuordnung wiegt dabei schwerer als eine fehlende Erkennung: eine falsche Startnummer führt zu einer falschen Reaktion im nachgelagerten System, eine fehlende Startnummer zu gar keiner. Die Auslegung erfolgt entsprechend zugunsten der Genauigkeit.

---

# Anhang: Frontale Kameraposition

## Ausgangsbeobachtung

Steht die Kamera in der Streckenachse, laufen die Sportler über mehrere Sekunden auf sie zu. Ein Sportler durchquert das Bild dabei vom fernen Hintergrund bis in den bildfüllenden Nahbereich.

Bei 25 Bildern pro Sekunde und etwa fünf Sekunden Durchlaufzeit stehen damit rund 125 Bilder desselben Sportlers zur Verfügung.

## Die Bilder sind nicht gleichwertig

Ein Track entwickelt sich über seine Lebensdauer von unlesbar zu lesbar. Frühe Bilder zeigen den Sportler zu klein, späte Bilder zeigen ihn groß und frontal.

Daraus folgt eine klare Arbeitsteilung:

* **Detektion und Tracking** laufen über das gesamte Bild und über die gesamte Annäherung,
* **Startnummernerkennung** erfolgt erst im Nahbereich und nur auf wenigen ausgewählten Bildern pro Track.

Die frühen Bilder dienen also der Kontinuität, die späten der Erkennung. Das senkt zugleich die Rechenlast erheblich, da die aufwendige Zeichenerkennung nur wenige Male pro Sportler ausgeführt wird.

## Verdeckung im Pulk

Bei frontaler Kameraposition staffelt sich ein Pulk in der Tiefe. Ein verdeckter Sportler bleibt selten dauerhaft verdeckt, weil sich die Gruppe beim Näherkommen perspektivisch auseinanderzieht und die Seitwärtsbewegung der Skating-Technik die Positionen fortlaufend verschiebt.

Verdeckung verzögert damit die Erkennung, statt sie zu verhindern.

Auch hintere Positionen im Feld erreichen den Nahbereich, nur einige Sekunden später. Die Lesbarkeit einer Startnummer hängt daher vom Zeitpunkt ab, nicht von der Platzierung.

## Die eigentliche Herausforderung ist das Tracking

Da die Erkennung am Ende eines Tracks stattfindet, hängt alles daran, dass ein Sportler über die gesamte Annäherung hinweg als dieselbe beobachtete Person geführt wird.

Erschwerend wirken dabei:

* die Boxgröße ändert sich um ein Vielfaches,
* Sportler kreuzen einander und wechseln ihre relative Position,
* zwischenzeitliche Verdeckung unterbricht die Sichtbarkeit.

Eine einmal sicher gelesene Startnummer kann anschließend selbst zur Wiedererkennung genutzt werden, wenn ein Track abreißt. Zusätzliche personenbezogene Merkmale sind dafür nicht erforderlich.

## Linienpassagen als Nebenprodukt

Sobald Sportler zuverlässig verfolgt werden, lässt sich ohne zusätzlichen Aufwand feststellen, wann ein Track einen definierten Bildbereich durchquert.

Die Messlinie wird dabei als schmales **Band** definiert, nicht als einzelne Bildzeile. Bei frontaler Annäherung wandert die Position eines Sportlers zwischen zwei Bildern weit, sodass eine exakte Linie übersprungen werden könnte. Der Durchgangszeitpunkt wird innerhalb des Bandes aus der Trackbewegung interpoliert.

## Zeitpunkt und Identität entstehen getrennt

Die Linienpassage liegt zeitlich häufig vor der endgültigen Startnummernerkennung, da beide im Nahbereich stattfinden.

Beide Angaben werden deshalb getrennt behandelt:

1. Die Passage wird sofort festgehalten und an die Track-Kennung gebunden.
2. Die Startnummer wird nachgereicht, sobald der Track abgeschlossen ist, und rückwirkend derselben Kennung zugeordnet.

Die Ausgabe kennt damit zwei Reifegrade:

```text
vorläufig   Track #47 hat Band A passiert um 14:32:18.050
endgültig   Track #47 = BIB 204 (0.93), 206 (0.04)
```

Nachgelagerte Systeme können mit dem vorläufigen Stand bereits arbeiten und die Zuordnung später korrigieren. Für Protokolle und Auswertungen ist ausschließlich der endgültige Stand maßgeblich.

## Testfall

Als Referenz dient eine aufgezeichnete Sequenz mit frontaler Kameraposition und einer heranlaufenden Gruppe.

Gemessen wird dabei zuerst die Trackstabilität, also ob jeder Sportler durchgehend als ein einziger Track geführt wird, und erst danach die Erkennungsrate der Startnummern.

---

# Testmaterial sichten

Im Repository liegen aufgezeichnete Videos aus realen Wettkämpfen. Nicht jede
Aufnahme eignet sich als Testmaterial: manche zeigen nur den Aufbau, andere gar
keinen Sport.

Für die Auswahl gibt es ein eigenständiges Werkzeug unter `review/`:

```bash
python3 review/server.py
```

```text
http://10.77.0.108:8770     aus dem internen Netz
http://127.0.0.1:8770       auf dieser Maschine
```

Damit lassen sich die vorhandenen Videos sichten, als `geeignet` oder
`ungeeignet` bewerten, mit einer Notiz versehen und an interessanten Stellen mit
anklickbaren Zeitmarken versehen. Die Bewertungen liegen lesbar in
`review/reviews.json`.

Das Werkzeug gehört nicht zum Erkennungskern. Es enthält keine
Startnummernerkennung und keine Videoanalyse, sondern hilft nur dabei, gutes
Ausgangsmaterial zu finden.

Einzelheiten: [`review/README.md`](review/README.md)

---

# Personen erkennen und verfolgen

Erste Entwicklungsstufe des Erkennungskerns. Sie beantwortet nur eine Frage:

> Welche Personen sind im Bild, und ist es über mehrere Bilder hinweg dieselbe?

Noch **keine** Startnummernerkennung, keine virtuellen Linien, keine
Wettkampflogik. Und bewusst noch keine Behauptung, dass eine erkannte Person ein
Sportler ist — die Klasse heißt deshalb `person` und nicht `athlete`.

## Verarbeitungskette

```text
Videodatei
    ↓
Videodecoder            ffmpeg als eigener Prozess, RGB über eine Pipe
    ↓
Person Detector         RT-DETRv2, nur COCO-Klasse 'person'
    ↓
Detections              Box + Confidence
    ↓
ByteTrack               Zuordnung über zwei Stufen
    ↓
Tracks                  Box + Confidence + stabile Track-Kennung
    ↓
Debug-Ausgabe           JSON Lines und optional ein annotiertes Video
```

Die Module folgen dieser Kette:

| Datei | Aufgabe |
|---|---|
| `racevision/video.py` | Dekodieren und Kodieren über `ffmpeg` |
| `racevision/detection.py` | RT-DETRv2 als reiner Personendetektor |
| `racevision/tracking/` | ByteTrack samt Kalman-Filter, Zuordnung und Track-Lebenszyklus |
| `racevision/pipeline.py` | verbindet Detektor und Tracker |
| `racevision/observation.py` | die Beobachtung als Ausgabeeinheit |
| `racevision/draw.py` | Debugdarstellung |
| `racevision/cli.py` | Kommandozeile |

`pipeline.py` kennt weder Dateiformate noch die Debugdarstellung: es bekommt
Bilder herein und gibt Beobachtungen heraus. Eine spätere andere Bildquelle
müsste nur denselben Iterator liefern. RTSP ist hier bewusst **nicht**
implementiert.

## Einrichten

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
.venv/bin/python -m pip install -r requirements.txt
```

Der CPU-Build von `torch` ist Absicht: der Standard-Build zieht über 2 GB
CUDA-Bibliotheken nach, die ohne GPU nichts tun.

Zusätzlich wird `ffmpeg` als Programm gebraucht (`apt install ffmpeg`).

Die Modellgewichte lädt `transformers` beim ersten Lauf selbst herunter
(rund 80 MB nach `~/.cache/huggingface`).

Lizenzen und Herkunft aller Komponenten: [`THIRD_PARTY.md`](THIRD_PARTY.md).

## Aufruf

```bash
.venv/bin/python -m racevision \
  --input crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \
  --output debug/crosslauf-tracked.mp4
```

Meist will man nur einen Ausschnitt:

```bash
.venv/bin/python -m racevision \
  --input crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \
  --output debug/crosslauf-62s.mp4 \
  --start 50 --duration 30
```

Ohne `--output` entsteht kein Video, nur die Beobachtungen. Die
Beobachtungsdatei liegt standardmäßig neben dem Video unter demselben Namen mit
der Endung `.jsonl`.

`--help` zeigt alle Schalter. Die wichtigsten:

| Schalter | Bedeutung | Standard |
|---|---|---|
| `--input` | Eingabevideo | — |
| `--output` | annotiertes Debugvideo | keins |
| `--observations` | Beobachtungen als JSON Lines | neben `--output` |
| `--summaries` | Track-Zusammenfassungen als JSON Lines | neben `--output` |
| `--start`, `--duration` | Ausschnitt in Sekunden | ganzes Video |
| `--detection-fps` | Auswertefrequenz in Hertz (`0` = jedes Bild) | `10` |
| `--confidence` | unterste Detection-Confidence | `0.25` |
| `--model` | RT-DETRv2-Modell | `PekingU/rtdetr_v2_r18vd` |
| `--track-thresh` | ab hier gilt eine Erkennung als sicher | `0.5` |
| `--new-track-thresh` | ab hier entsteht ein neuer Track | `0.6` |
| `--match-thresh` | maximale Zuordnungskosten `1 - IoU` | `0.8` |
| `--track-buffer-seconds` | **Sekunden**, die ein verlorener Track überlebt | `1.5` |
| `--min-box-area` | kleinere Boxen werden nicht ausgegeben | `0` |
| `--confirm-detections` | Zuordnungen, bevor ein Track bestätigt wird | `3` |
| `--confirm-continuity` | Treffer je Gelegenheit | `0.6` |
| `--confirm-duration` / `--confirm-confidence` | Weg 1 der Bestätigung | `0.8` s / `0.50` |
| `--confirm-strong-detections` / `--confirm-strong-confidence` | Weg 2 der Bestätigung | `3` / `0.85` |
| `--roles` | `none`, `motion` oder `visual` | `motion` |
| `--crops-per-track` | Ausschnitte je Track für das Bildmodell | `4` |
| `--no-dedup` | doppelte Boxen nicht zusammenfassen | aus |
| `--dedup-log` | Protokoll der Duplikatentscheidungen | keins |
| `--batch-size` | Bilder je Modellaufruf | `1` |
| `--device` | `cpu` oder `cuda` | `cpu` |

Zwei Schalter haben sich in der zweiten Stufe geändert: `--fps` heißt jetzt
`--detection-fps` (der alte Name funktioniert weiter) und meint nicht mehr, mit
welcher Bildrate das Video umgerechnet wird, sondern wie oft ausgewertet wird.
`--track-buffer` zählte Bilder und heißt jetzt `--track-buffer-seconds`.
Warum, steht weiter unten unter [Zeit statt Bilder](#zeit-statt-bilder).

## Ausgabe

Eine Zeile je Beobachtung, mitlaufend geschrieben, keine Datenbank:

```json
{"timestamp": 62.67, "track_id": 17, "class": "person", "confidence": 0.94, "bbox": [812.4, 254.3, 867.4, 455.8], "frame": 431}
```

`timestamp` ist die Position in der Quelldatei, `bbox` sind Pixel als
`[x1, y1, x2, y2]`.

Damit lässt sich die Ausgabe direkt weiterverarbeiten:

```bash
# wie viele Bilder hat Track 17?
grep '"track_id": 17,' debug/crosslauf-62s.jsonl | wc -l

# alle Tracks nach Anzahl Beobachtungen
jq -r .track_id debug/crosslauf-62s.jsonl | sort -n | uniq -c | sort -rn | head
```

## Debugvideo ansehen

Die Debugvideos landen in `debug/`. Dieses Verzeichnis liegt unterhalb der
Repository-Wurzel und wird deshalb vom vorhandenen Sichtungswerkzeug
automatisch gefunden:

```bash
python3 review/server.py
```

Im Browser erscheint neben `crosslauf` und `rollski` eine Gruppe `debug`. Die
Debugvideos lassen sich dort mit denselben Mitteln durchsehen wie das
Testmaterial — Zeitlupe, `4×`, Zeitmarken mit `M`. Das Werkzeug selbst wurde
dafür nicht verändert.

`debug/` und `*.jsonl` stehen in `.gitignore`: die Artefakte entstehen bei jedem
Lauf neu und gehören nicht ins Repository.

Eingezeichnet werden ausschließlich Box, Track-Kennung, Klasse und
Erkennungswahrscheinlichkeit:

```text
ID 17 · person · 94 %
```

Keine Startnummern, keine Namen, keine Wettkampf- oder Ergebnisdaten. Jede
Track-Kennung bekommt eine eigene Farbe, damit ein ID-Wechsel sofort auffällt.

## Tests

```bash
.venv/bin/python -m unittest discover -t . -s racevision -p 'test_*.py'
```

`-t .` ist nötig, damit die Testmodule als Teil des Pakets geladen werden;
ohne das scheitern die paketinternen Importe.

oder einzeln:

```bash
.venv/bin/python -m racevision.test_tracking   # Grundlagen aus M1
.venv/bin/python -m racevision.test_m2         # Zeitbasis, Duplikate, Rollen
.venv/bin/python -m racevision.test_m21        # Track Lifecycle
```

Die Tests kommen ohne die realen Videos und ohne ein Modell aus. Geprüft wird
die Logik, die in diesem Repository selbst geschrieben ist — insbesondere die
Fälle, auf die es ankommt: Annäherung an die Kamera, kurze Verdeckung,
einbrechende Confidence, Kreuzung zweier Personen, ungleiche Zeitabstände,
Teilkörperboxen, die Frage, wann `unknown` herauskommen muss, und wann eine
Spur zur bestätigten Beobachtung wird.

## Was die Baseline leistet

Gemessen am 2026-09-20 auf einem AMD Ryzen 7 2700, 4 Kerne, **ohne GPU**.
Quellmaterial 1280×720, Modelleingang 640×640.

### Durchsatz

| | |
|---|---|
| Originalauflösung | 1280×720 |
| Modelleingang | 640×640 (verzerrend skaliert, kein Letterbox) |
| Processing-FPS | **1,8** |
| Echtzeitfaktor | 0,06–0,08× |

Die Verarbeitungszeit verteilt sich fast vollständig auf die Inferenz:

| Stufe | ms/Bild | Anteil |
|---|---|---|
| Videodecoding (Wartezeit am Rohr) | 2,7 | 0,5 % |
| Preprocessing/Resize | 9,8 | 1,7 % |
| **RT-DETR-Inferenz** | **546,1** | **96,2 %** |
| Detection-Postprocessing | 0,4 | 0,1 % |
| ByteTrack | 1,0 | 0,2 % |
| Debug-Overlay | 5,1 | 0,9 % |
| Video-Encoding (Schreiben) | 2,2 | 0,4 % |

Zum Einordnen: reines Dekodieren von 12 s Video dauert 0,56 s — rund 500 fps.
Die Bildbeschaffung ist also kein Engpass und wird auch keiner. Jede
Beschleunigung muss an der Inferenz ansetzen.

### Trackstabilität

Das entscheidende Kriterium dieser Stufe ist nicht die Zahl erkannter Personen,
sondern ob ein Sportler während der Annäherung **eine** Kennung behält.

| Ausschnitt | Bilder | Tracks | Ergebnis |
|---|---|---|---|
| Crosslauf 50–80 s | 694 | 11 | Sportler von 43 px auf 442 px, 285 Bilder, lückenlos eine Kennung |
| Crosslauf 918–948 s | 694 | 48 | fünf vollständige Annäherungen, u. a. 37 → 658 px über 302 Bilder lückenlos |
| Rollski 115–145 s | 899 | 58 | Sportler bis 722 px, 404 Bilder, durchgehend eine Kennung |
| Rollski 1195–1225 s | 899 | 45 | fast nur stehende Zuschauer, entsprechend stabil |

Die starke Größenänderung bei der Annäherung — der eigentlich kritische Fall bei
frontaler Kameraposition — ist damit **kein Problem**. Das
Kalman-Bewegungsmodell skaliert seine Unsicherheit mit der Boxhöhe, sodass eine
kameranahe Person große Bildsprünge machen darf.

### Bekannte Schwächen

1. **Doppelte Tracks auf einer Person.** Liefert der Detektor gleichzeitig eine
   Ganzkörper- und eine Teilkörperbox, entstehen zwei Kennungen für dieselbe
   Person. Im Crosslauf-Ausschnitt betrifft das einen stehenden Kampfrichter
   über rund sieben Sekunden. Die vorhandene Duplikatauflösung greift erst ab
   85 % Überlappung und sieht diesen Fall nicht.
2. **Kurzlebige Geisterspuren.** Einzelne Tracks leben nur ein bis vier Bilder,
   meist an teilverdeckten Personen im Hintergrund. In der dichten Szene sind
   das 6 von 48 Tracks.
3. **Keine Wiedererkennung nach langem Verlust.** Verschwindet eine Person
   länger als `--track-buffer` Bilder, bekommt sie beim Wiederauftauchen eine
   neue Kennung. Das ist so gewollt — eine Wiedererkennung gehört nicht in diese
   Stufe.
4. **Zuschauer sind Personen.** Das Modell erkennt jede Person, auch sitzende
   Zuschauer und Kampfrichter. Das ist korrekt und beabsichtigt: race-vision
   behauptet in dieser Stufe nicht, dass eine erkannte Person ein Sportler ist.
5. **Überlappende Beschriftungen.** Stehen mehrere Personen dicht beieinander,
   überdecken sich die Schilder im Debugbild. Reines Darstellungsproblem.

### Wie weit lässt sich die Analysefrequenz senken?

Gemessen auf zwei kurzen Referenzausschnitten mit unveränderten Schwellenwerten.
Maßstab ist, ob eine Annäherung weiterhin als ein lückenloser Track geführt wird.

| Analysefrequenz | einfache Szene (56–68 s) | dichte Szene (930–942 s) |
|---|---|---|
| voll (23,15 fps) | 1 Annäherung, lückenlos | 3 saubere Annäherungen + 1 Fragment |
| 10 fps | 1 Annäherung, lückenlos | 3 saubere Annäherungen + 1 Fragment |
| 5 fps | 1 Annäherung, lückenlos | 3 saubere, 1 Track auf 2 von 17 Bildern zerfallen |
| 2,5 fps | 1 Annäherung, lückenlos | nur noch 3 Nah-Tracks, einer davon zeitlich über zwei Sportler gezogen |

**10 fps ist die kleinste unbedenkliche Analysefrequenz.** Bei 5 fps hält die
Annäherung noch, einzelne Tracks zerfallen aber. Bei 2,5 fps verschmilzt die
dichte Szene zwei Sportler zu einer Kennung — das ist schlimmer als ein
Abbruch, weil eine falsche Zuordnung später eine falsche Startnummer erbt.

Zu beachten: `--track-buffer` zählt **Bilder**, nicht Sekunden. Bei 2,5 fps
überlebt ein verlorener Track dadurch 12 s statt 1,3 s, was das Verschmelzen
begünstigt. Der Schwellenwert müsste bei abweichender Analysefrequenz
mitgeführt werden.

> Genau das ist in der zweiten Stufe behoben: der Schwellenwert zählt jetzt
> Sekunden. Siehe [Zeit statt Bilder](#zeit-statt-bilder).

### Modelleingang

| Eingang | Processing-FPS | Ergebnis |
|---|---|---|
| 480×480 | 2,90 | Annäherung weiterhin lückenlos, Sportler wird 1,6 s später erfasst |
| 640×640 | 1,85 | Referenz |
| 800×800 | 1,23 | mehr entfernte Personen, dafür eine zusätzliche Doppelspur |

480×480 kostet Reichweite in der Ferne, nicht Stabilität im Nahbereich. Da die
Startnummernerkennung später ohnehin erst im Nahbereich stattfindet, ist das
eine ernsthafte Option — aber eine Entscheidung für später, nicht für jetzt.

---

# Zweite Stufe: Zeit, Duplikate, Rollen

Die erste Stufe hat gezeigt, dass Personendetektion und Tracking auf diesem
Material tragen. Sie hat aber auch drei Dinge offengelegt, die vor allem
weiteren im Weg stehen:

1. Der Tracker rechnete in **Bildern**. Damit hing sein Verhalten unbemerkt an
   der Analysefrequenz — und die Quelle ist gar nicht gleichmäßig getaktet.
2. Derselbe Mensch bekam gelegentlich **zwei Kennungen**, weil der Detektor
   gleichzeitig eine Ganzkörper- und eine Oberkörperbox lieferte.
3. Jede Person war `person`. Ob es ein Sportler, ein Kampfrichter oder ein
   Zuschauer war, stand nirgends — und wurde für jede weitere Stufe gebraucht.

Die zweite Stufe beantwortet diese drei Punkte. Detektor und Tracker bleiben
unverändert: RT-DETRv2 und ByteTrack, kein neues Erkennungsverfahren.

## Zeit statt Bilder

Die vorhandene Aufnahme ist **nicht** gleichmäßig getaktet. `ffprobe` meldet für
den Crosslauf-Mitschnitt im Mittel 23,15 fps — was nirgends in der Datei
tatsächlich vorkommt:

```text
  60 s   15,00 fps     Bildabstand 66,7 ms
 100 s   27,97 fps     Bildabstand 33,3 bis 166,6 ms
 200 s   15,00 fps
 600 s   15,13 fps     Bildabstand 41,7 bis 275,4 ms
 700 s   30,01 fps
1200 s   30,01 fps
```

Der Mitschnitt wechselt zwischen 15 und 30 fps und hat Lücken von über einer
Viertelsekunde. Der Rollski-Mitschnitt läuft dagegen konstant mit 30,01 fps.
Beide Quellen, dasselbe Programm — und künftig kommen Netzwerkstreams dazu, die
noch weniger Zusagen machen.

In M1 war das versteckt: `ffmpeg` rechnete die Quelle mit dem Filter `fps` auf
eine konstante Bildrate um. Der Zeitstempel eines Bildes war dann
`start + index / fps`. Das war **ungefähr** richtig, hatte aber zwei Folgen:

* 30 s Crosslauf enthalten real 571 Bilder; M1 hat 694 verarbeitet. Rund 18 %
  der Inferenzzeit ging für **verdoppelte Bilder** drauf.
* Der Tracker sah gleichmäßige Abstände, wo keine waren.

Seit M2 gilt:

| | M1 | M2 |
|---|---|---|
| Zeitstempel | `start + index / fps` | echter PTS aus dem Video |
| Bildauswahl | `-vf fps=…`, konstante Bildrate | Auswahl über die Uhr, echte Bilder |
| Track-Lebensdauer | `--track-buffer` in Bildern | `--track-buffer-seconds` in Sekunden |
| Kalman-Schritt | fest `dt = 1` Bild | tatsächliches `dt` in Sekunden |
| Geschwindigkeit im Zustand | Pixel je Bild | Pixel je Sekunde |
| Track-Merkmale | `frame_number`, `frames_since_seen` | `first_seen`, `last_seen`, `duration`, `time_since_last_detection` |

Die echten Zeitstempel kommen über den `showinfo`-Filter von `ffmpeg`
zusammen mit den Rohbildern aus demselben Prozess — kein zweiter
Dekodierdurchlauf, keine Annahme über den Takt. Mit `-copyts` sind es direkt die
Zeitstempel der Quelle.

### Detection Cadence ist nicht die Quellbildrate

Das sind zwei verschiedene Dinge, und sie werden jetzt auch getrennt benannt:

```text
Quelle           15 … 30 fps, schwankend
   ↓             dekodiert vollständig (rund 500 Bilder/s, kostet nichts)
Cadence          10 Hz gewünscht
   ↓             Auswahl über den echten Zeitstempel
Auswertung       tatsächliche Abstände 67 … 134 ms
```

`--detection-fps 10` heißt: *werte etwa alle 100 ms ein Bild aus*. Welche Bilder
das sind, entscheidet die Uhr. Liegt das nächste Quellbild erst 134 ms später,
dann eben 134 ms — und der Tracker erfährt das, statt es zu raten. Nach einer
Lücke wird nichts nachgeholt; die verlorene Zeit ist verloren.

`10` ist ein vorläufiger, konservativer Vorgabewert aus der M1-Messung. Es ist
**keine** Systemannahme: `--detection-fps 0` wertet jedes dekodierte Bild aus,
jeder andere Wert ist ebenso zulässig. Die Architektur trifft hier keine
Entscheidung, die später schwer zurückzunehmen wäre.

### Kalman mit echtem `dt`

Das Bewegungsmodell aus SORT/ByteTrack hat `dt = 1` fest in der
Übergangsmatrix. Jetzt ist `dt` ein Argument in Sekunden:

* die Übergangsmatrix wird je Schritt gebaut,
* das Prozessrauschen wächst mit dem tatsächlichen Abstand,
* die Geschwindigkeiten im Zustand sind Pixel je Sekunde.

Damit die Schwellenwerte aus M1 weiter passen, sind die Rauschgewichte
unverändert die von ByteTrack; sie gelten dort je Bild bei rund 30 fps und
werden über `REFERENCE_FPS` auf Sekunden umgerechnet. Große Schritte werden bei
`MAX_STEP_SECONDS = 2` gekappt — nach zwei Sekunden ohne Beobachtung ist die
Vorhersage ohnehin wertlos, und ein unbegrenztes `dt` würde nur die Kovarianz
aufblähen.

Eine Folge ist wichtig: ein Track, der zum Zeitpunkt *t* länger als
`track_buffer_seconds` ungesehen ist, wird **vor** der Zuordnung aufgegeben,
nicht danach. Bei einem bildzählenden Tracker kam die Prüfung zwangsläufig jedes
Bild dran; bei echten Zeitstempeln kann zwischen zwei Aktualisierungen beliebig
viel Zeit liegen, und dann darf eine drei Sekunden alte Spur keine neue Box mehr
einsammeln.

## Doppelte Boxen auf einer Person

RT-DETR liefert für eine Person regelmäßig zwei Boxen: die ganze Person und
zusätzlich Kopf und Oberkörper. Beide sind `person`, beide sind plausibel, und
ByteTrack macht daraus folgerichtig zwei Tracks.

Eine IoU-Schwelle allein hilft nicht. Eine Oberkörperbox liegt vollständig in
der Ganzkörperbox, hat aber nur rund die halbe Fläche — die IoU liegt bei etwa
0,5. Aus dem realen Material:

```text
behalten  [816, 254, 868, 458]  conf 0.70
weg       [817, 254, 867, 372]  conf 0.39
          IoU 0.58   enthalten 1.00   Fläche 0.56   Breite 0.97
```

Entscheidend ist nicht die Überlappung, sondern die **Enthaltung**: welcher
Anteil der kleineren Box in der größeren liegt.

Enthaltung allein reicht aber ebenfalls nicht. Bei frontaler Kamera steht
regelmäßig eine ferne Person vollständig *innerhalb* der Box einer nahen —
Enthaltung 1,0 und trotzdem zwei Menschen. Deshalb kommen zwei
Größenbedingungen dazu:

| Kriterium | Vorgabe | Warum |
|---|---|---|
| gleiche Klasse `person` | — | alles andere gibt es hier nicht |
| IoU | ≥ 0,80 → deckungsgleich | zwei Boxen auf derselben Stelle |
| Enthaltung (IoS) | ≥ 0,85 | die kleinere liegt in der größeren |
| Flächenverhältnis | ≥ 0,25 | eine ferne Person ist viel kleiner |
| **Breitenverhältnis** | ≥ 0,70 | eine Oberkörperbox ist so breit wie die ganze Person, eine zweite Person darin ist schmal |
| Mittenversatz | ≤ 0,25 Breiten | seitlich versetzte Boxen sind zwei Menschen |
| Confidence | Vorsprung 0,10 | nur bei deckungsgleichen Boxen; sonst gewinnt die größere |

Das Breitenverhältnis ist das eigentliche Unterscheidungsmerkmal. Behalten wird
grundsätzlich die **größere** Box: die Ganzkörperbox ist das, was Tracker und
Bewegungsmerkmale brauchen.

Alle Schwellen sind über die Kommandozeile einstellbar, und `--dedup-log`
schreibt jede einzelne Entscheidung mit allen Zahlen mit. Die Richtung ist
bewusst konservativ: **ein übrig gebliebener Doppeltrack ist ein sichtbarer
Schönheitsfehler, zwei zusammengezogene Sportler ein stiller Datenfehler.**

## Die Track-Zusammenfassung

Zu jedem abgeschlossenen Track entsteht eine Zeile in `*.tracks.jsonl`. Ein
Track wird abgeschlossen, sobald der Tracker ihn aufgibt — erst dann steht sein
Lebenslauf fest.

```json
{"track_id": 5, "class": "person", "first_seen": 56.17, "last_seen": 68.5,
 "duration": 12.33, "number_of_detections": 213,
 "bbox_start": [612.1, 289.4, 629.0, 332.5], "bbox_end": […],
 "min_bbox_size": [16.9, 43.1], "max_bbox_size": [113.0, 264.0],
 "distance_travelled_in_image": 1204.6, "average_motion": 97.7, "max_motion": 402.1,
 "motion": {"path_body_heights": 7.44, "average_speed_bh": 0.6,
            "height_growth": 18.3, "straightness": 0.91, "leaves_frame": true, …},
 "role": "athlete", "role_score": 0.83,
 "role_candidates": {"athlete": 0.83, "official": 0.09, "spectator": 0.09, "unknown": 0.0}}
```

Jedes Bewegungsmaß gibt es zweimal: in **Pixeln**, weil das die unmittelbare
Beobachtung ist, und in **Körperhöhen**, weil nur das über die Bildtiefe
vergleichbar ist. Eine Person, die 40 px hoch am Horizont steht, legt bei
gleicher realer Geschwindigkeit viel weniger Pixel zurück als dieselbe Person
400 px hoch vor der Kamera.

## Sportler oder Umstehender?

Das ist das neue fachliche Experiment. Wichtig vorweg:

> Die Rolle ist eine **zusätzliche Beobachtung**, keine Auswahl. Die Klasse
> eines Tracks bleibt `person`. Niemand wird aus dem Tracking entfernt, weil er
> als Zuschauer eingeschätzt wurde.

Entschieden wird nie aus einem Einzelbild, sondern aus dem ganzen Track.

### Was die Bewegung verrät

Zehn Merkmale, jedes einzeln nachvollziehbar, jedes als weiche Schwelle
zwischen 0 und 1:

| Merkmal | spricht für | Gewicht |
|---|---|---|
| bewegt sich zügig (Körperhöhen/s) | Sportler | 1,0 |
| überwiegend in Bewegung | Sportler | 0,6 |
| geradlinige Bahn | Sportler | 0,6 |
| kommt auf die Kamera zu (Boxhöhe wächst) | Sportler | 1,0 |
| durchquert das Bild und verlässt es | Sportler | 0,8 |
| kurze Spitzengeschwindigkeit | Sportler | 0,4 |
| bleibt nahezu stehen | Umstehender | 1,0 |
| Größe bleibt gleich | Umstehender | 0,5 |
| lange im Bild | Umstehender | 0,8 |
| bleibt an derselben Stelle | Umstehender | 0,7 |

Keine harte Regel. Es gibt ausdrücklich **keine** Zeile „steht still, also
Kampfrichter“ — Sportler bleiben nach dem Ziel ebenfalls stehen, und ein langer
stehender Track wird deshalb nur zum *Umstehenden*, nicht zum Kampfrichter.

Denn weiter kommt Bewegung nicht: **ein Kampfrichter und ein Zuschauer stehen
beide.** Die Bewegung trennt Sportler von Umstehenden, mehr nicht. Die Masse
„Umstehender“ verteilt sich zunächst zu gleichen Teilen auf `official` und
`spectator` — und bleibt damit ohne weitere Evidenz bei `unknown` hängen. Das
ist keine Schwäche der Umsetzung, sondern die ehrliche Grenze des Merkmals.

### Was das Bild verrät

Erst hier lassen sich Kampfrichter und Zuschauer trennen, denn das ist eine
Frage der Kleidung und der Umgebung, nicht der Bewegung.

Verwendet wird **SigLIP 2** (`google/siglip2-base-patch16-224`, Apache-2.0 für
Code und Gewichte, Einzelheiten in [`THIRD_PARTY.md`](THIRD_PARTY.md)) als
Zero-Shot-Klassifikator. Kein eigenes Training, kein Fine-Tuning.

Nicht jedes Bild wird klassifiziert. Ein Track mit 300 Beobachtungen zeigt
300-mal fast dasselbe; drei bis fünf gute, zeitlich verteilte Ausschnitte tragen
praktisch die ganze Information. Die Auswahl:

* Boxhöhe ≥ 70 px — kleinere Ausschnitte sind Matsch,
* höchstens 10 % der Box außerhalb des Bildes,
* mindestens 0,6 s Abstand zwischen zwei Kandidaten,
* Bewertung aus Größe und Schärfe (Varianz des Laplace-Operators),
* am Ende je ein Zeitabschnitt des Tracks, damit die Ausschnitte garantiert
  aus verschiedenen Momenten stammen,
* quadratisch mit echtem Bildinhalt seitlich statt grauer Balken.

Die tatsächlich verwendeten Prompts, fünf je Rolle:

```text
athlete    a photo of an athlete competing in a race
           a runner racing in a cross country competition
           a competitor wearing a race bib number
           an athlete in sportswear racing on roller skis
           a person running fast in a sports competition

official   a race official
           a volunteer helping at a race
           an organiser working at a sports event
           a timekeeper at a table with a laptop

spectator  a photo of a spectator watching a race
           a person in everyday clothes watching from the sideline
           a bystander standing in the crowd at a sports event
           a person watching a race and taking a photo with a phone
           a person standing and watching, not taking part
```

Je Ausschnitt zählt der beste Prompt einer Rolle, danach wird über die
Ausschnitte gemittelt.

Die `official`-Prompts haben zwei Umwege gebraucht, und beide sind lehrreich
genug, um sie festzuhalten. Geprüft wurde an einem von Hand nachgesehenen Satz
von 21 Ausschnitten aus beiden Videos — eine Handprüfung, kein Benchmark.

**Erster Umweg: Kleidung, die hier niemand trägt.** Die erste Fassung
beschrieb Kampfrichter über *Warnweste*, *Schiedsrichter* und *Dienstjacke*.
`official` gewann damit auf 240 s Crosslauf **kein einziges Mal** — die Helfer
stehen in Alltagskleidung an der Strecke, und echte Kampfrichter kamen als
`spectator` heraus.

**Zweiter Umweg: ein Ort statt einer Rolle.** Die nächste Fassung beschrieb die
Tätigkeit und traf die Kampfrichter — enthielt aber
`a person working at the finish line of a race`. Das beschreibt einen *Ort*, den
Sportler genauso einnehmen. In der dichten Szene hat dieser eine Prompt fünf
Sportler-Tracks nach `unknown` oder `official` gezogen; der Athlete-Score eines
klar erkennbaren Läufers fiel von 0,90 auf 0,55.

| Prompt-Fassung | richtig | Fehler | Sportler-Score, klarer Läufer |
|---|---|---|---|
| Warnweste, Schiedsrichter | 15 / 21 | 2 Kampfrichter → `spectator`, 3 Zuschauer → `official` | 0,75 |
| Tätigkeit, mit „finish line“ | 20 / 21 | 1 Sportler am Ziel → `official` | 0,55 |
| **Tätigkeit, ohne Ort (jetzt)** | **19 / 21** | 1 Kampfrichter → `spectator`, 1 Sportler → `spectator` | **0,90** |

Die jetzige Fassung liegt auf dem Crop-Satz einen Treffer hinter der mittleren,
trennt Sportler aber sehr viel sauberer — und das zählt im Gesamtergebnis mehr,
weil die Bewegungsevidenz genau dort die zweite Stimme hat.

Die Regel, die daraus folgt: **ein Prompt soll die Rolle beschreiben, nicht den
Ort.** Wo jemand steht, steht ohnehin schon in den Bewegungsmerkmalen.

SigLIP bewertet jedes Bild-Text-Paar einzeln mit einer Sigmoid-Funktion, nicht
als Softmax über alle Texte. Der rohe Wert ist deshalb absolut lesbar — und
genau das wird gebraucht: auf einem verwischten oder unbrauchbaren Ausschnitt
liegen **alle** Werte nahe null, die anschließende Normierung würde daraus aber
trotzdem eine klare Verteilung machen. Deshalb zählt eine Bildaussage nur, wenn
drei Dinge zusammenkommen: das Modell erkennt überhaupt etwas wieder, eine Rolle
liegt vorn, und es gibt mehr als einen Ausschnitt.

### Zusammenführen

```text
Bewegung ──► athlete / bystander        ──┐
                                          ├─► multiplikativ, dann normiert
Bild     ──► athlete / official / spectator┘
                        ↓
            mit der Verlässlichkeit des Tracks skaliert
                        ↓
            was übrig bleibt, ist unknown
```

Drei Vorkehrungen halten das ehrlich:

* **Keine Null.** Beide Verteilungen werden leicht geglättet. Ohne das könnte
  eine Quelle eine Rolle endgültig ausschließen — beim multiplikativen
  Zusammenführen ist eine Null nicht mehr zu heilen. Keine der beiden Quellen
  ist gut genug, um sich das zu erlauben.
* **Widerspruch schwächt.** Sagt die Bewegung „Sportler“ und das Bild
  „Zuschauer“, wird das Ergebnis *unsicherer*, nicht sicherer. Gemessen wird der
  Bhattacharyya-Koeffizient beider Verteilungen, gewichtet mit der Belastbarkeit
  der Bildaussage — eine unentschiedene Bildverteilung ist kein Widerspruch,
  sondern schlicht keine Information.
* **Vorsprung doppelt.** Die beste Rolle muss die zweitbeste **und** `unknown`
  um einen Mindestabstand schlagen. Wer seine beste Vermutung nur knapp über das
  Eingeständnis der Unsicherheit hebt, hat keine Vermutung, sondern Unsicherheit.

Es heißt bewusst **Score** und nicht Wahrscheinlichkeit: das Verfahren ist nicht
kalibriert, und so zu tun wäre unredlich.

### `unknown` ist ein Ergebnis

Eine falsche sichere Einschätzung ist schlechter als ein ehrliches „weiß
nicht“. `unknown` kommt heraus, wenn

* der Track zu kurz ist oder zu wenige Beobachtungen hat,
* die Bewegungsmerkmale sich gegenseitig aufheben,
* Bewegung und Bild sich widersprechen,
* oder — der häufigste Fall ohne Bildmodell — eine Person erkennbar
  *herumsteht*, sich aber nicht entscheiden lässt, ob als Kampfrichter oder als
  Zuschauer.

## Debugvideo

Im Debugvideo steht die Rolle unter der Kennung:

```text
ID 17            ID 8             ID 14
person 96 %      person 98 %      person 94 %
athlete 82 %     official 71 %    unknown
```

Die Klasse bleibt `person`; die Rolle setzt sich als zweite Zeile davon ab.
`unknown` wird ohne Zahl geschrieben — eine Prozentzahl an einem „weiß nicht“
wäre nur Schein. Weiterhin keine Startnummern, keine Namen, keine Wettkampf-
oder Ergebnisdaten.

Der Lauf hat dafür **zwei Durchgänge**: im ersten wird erkannt, verfolgt und
bewertet, im zweiten gezeichnet. Das ist Absicht — die Rolle eines Tracks steht
erst fest, wenn er zu Ende ist. Im zweiten Durchgang trägt deshalb jedes Bild
die endgültige Einschätzung statt einer, die sich mitten im Video noch ändert.
Dekodieren kostet rund ein halbes Prozent der Laufzeit; der zweite Durchgang
fällt nicht ins Gewicht.

Die Videos landen wie bisher in `debug/` und erscheinen im vorhandenen
Sichtungswerkzeug (`python3 review/server.py`) automatisch in der Gruppe
`debug`. Am Review-Werkzeug wurde nichts geändert.

## Was M2 auf langem Material leistet

Gemessen am 2026-09-20 auf derselben Maschine wie M1 (AMD Ryzen 7 2700), jetzt
mit **8 nutzbaren Kernen** statt vier, weiterhin **ohne GPU**. Quellmaterial
1280×720, Modelleingang 640×640, Detection Cadence 10 Hz, vier Crops je Track.

### Die Testszenen

Bewusst nach *Szenentyp* ausgewählt, nicht nach Personendichte. Die dichteste
Stelle im Rollski-Material sind 19 Zuschauer — als Sportlerreferenz taugt das
nicht.

| Szene | Quelle | Abschnitt | Charakter |
|---|---|---|---|
| **A** | Crosslauf | 50–290 s | klarer Wettkampf, einzelne Zieleinläufe, wenige Umstehende |
| **D** | Crosslauf | 900–1140 s | dicht: mehrere Zieleinläufe, Überholen, Verdeckung |
| **B** | Rollski | 110–350 s | Mischszene: Sportler, Rundendurchläufe, viel Publikum |
| **C** | Rollski | 1150–1390 s | überwiegend Publikum und Helfer, dazwischen ein Pulk |

Jeweils **vier Minuten**, also rund 2 300–2 400 ausgewertete Bilder je Szene.

### Durchsatz

| Szene | Bilder | Gesamt | Detektion | Rollenmodell | Zeichnen | Bilder/s | Echtzeit |
|---|---|---|---|---|---|---|---|
| A | 2 316 | 837 s | 795 s (343 ms) | 28 s | 31 s | 2,77 | 0,29× |
| D | 2 340 | 861 s | 803 s (343 ms) | 40 s | 36 s | 2,72 | 0,28× |
| B | 2 400 | 920 s | 835 s (348 ms) | 60 s | 56 s | 2,61 | 0,26× |
| C | 2 400 | 946 s | 848 s (353 ms) | 67 s | 69 s | 2,54 | 0,25× |

Die acht Kerne haben die Inferenz von 546 ms auf rund 345 ms je Bild gebracht —
sie bleibt mit **93–95 % der Laufzeit** der alles beherrschende Posten.

Die neuen Stufen kosten fast nichts:

| Stufe | Anteil an der Laufzeit |
|---|---|
| Duplikatprüfung | 0,1–0,6 % |
| Tracking | 0,3–0,7 % |
| Crop-Auswahl | 0,2–0,5 % |
| **Rollenmodell (SigLIP 2)** | **3,3–7,1 %** |
| Debugvideo (zweiter Durchgang) | 3,7–7,3 % |

Die Rollenklassifikation ist mit 1 292 klassifizierten Ausschnitten über alle
vier Szenen also **billig** — weil eben nicht jedes Bild klassifiziert wird,
sondern vier je Track. Wären es alle 69 000 Beobachtungen gewesen, hätte allein
das Bildmodell mehr als drei Stunden gebraucht.

### Ist die bekannte Doppelspur beseitigt?

Ja. Gemessen wird mit demselben Kriterium, mit dem die Unterdrückung arbeitet:
zwei Tracks, deren Boxen ineinander liegen und nach Breite und Fläche dieselbe
Person zeigen.

| Lauf | längste Doppelspur |
|---|---|
| **M1**, `crosslauf-62s` (30 s) | **ID 3 + ID 10 — 129 Bilder, 7,1 s** |
| M1, `crosslauf-930s` (30 s) | 8 Paare, längstes 1,1 s |
| M1, `rollski-1200s` (30 s) | 8 Paare, längstes 3,4 s |
| **M2**, derselbe Ausschnitt, volle Cadence | ID 3 + ID 5 — **3 Bilder, 0,1 s** |
| M2, Szene A (240 s) | 1 Paar, **1 Bild** |
| M2, Szene D (240 s), dicht | 1 Paar, 2 Bilder |
| M2, Szene B (240 s), 230 Tracks | 8 Paare, längstes 0,7 s |
| M2, Szene C (240 s), 238 Tracks | 8 Paare, längstes 1,0 s |

Der bekannte Fall ist weg. Was bleibt, sind einzelne Bilder beim Entstehen und
Verschwinden eines Tracks — dort ist die Box noch nicht eingeschwungen und
erfüllt das Breitenkriterium kurz nicht. Das erzeugt keine parallele Kennung
über Sekunden mehr.

Unterdrückt werden dabei **16–23 % aller Erkennungen**. Das klingt viel, ist es
aber nicht: RT-DETR liefert bei ab 0,25 Confidence für die meisten Personen
zusätzlich eine Teilkörperbox. In Szene A sind das 4 585 von 19 574 Erkennungen.

### Rollen

| Szene | Tracks | athlete | official | spectator | unknown |
|---|---|---|---|---|---|
| A Crosslauf, Wettkampf | 89 | 23 | 1 | 12 | 53 (60 %) |
| D Crosslauf, dicht | 122 | 32 | 0 | 14 | 76 (62 %) |
| B Rollski, gemischt | 230 | 32 | 0 | 30 | 168 (73 %) |
| C Rollski, Publikum | 238 | 15 | 0 | 60 | 163 (69 %) |
| **gesamt** | **679** | **102** | **1** | **116** | **460 (68 %)** |
| nur Tracks ab 3 s | 405 | 97 (24 %) | 1 | 112 (28 %) | 195 (**48 %**) |

Zwei Drittel `unknown` klingt nach wenig — der Wert ist aber stark von kurzen
Tracks geprägt: 274 der 679 Tracks dauern unter drei Sekunden und sind meist
Geisterspuren an teilverdeckten Personen im Hintergrund. Für die Tracks, um die
es geht, liegt der Anteil bei **48 %**.

Dass `unknown` trotzdem die größte Gruppe bleibt, ist beabsichtigt. Jede dieser
Personen wird weiterhin vollständig verfolgt; es fehlt nur die Zusatzaussage.

### Wo die Einschätzung trägt

**Sportler bei der Annäherung** — der stärkste Fall. Von den 23
`athlete`-Tracks in Szene A wachsen **17 um mehr als das Vierfache**, das sind
die Zieleinläufe:

| Track | Dauer | Weg | Wachstum | Höhe | Rolle |
|---|---|---|---|---|---|
| A ID 47 | 10,8 s | 4,4 Körperhöhen | 24,9× | 24 → 305 px | athlete 0,94 |
| A ID 42 | 8,6 s | 5,3 | 22,7× | 27 → 399 px | athlete 0,94 |
| D ID 7 | 19,9 s | 9,7 | 36,7× | 25 → 439 px | athlete 0,82 |
| B ID 11 | 17,2 s | 9,9 | 18,2× | 43 → 618 px | athlete 0,94 |

Das ist der Rollski-Läufer mit der Startnummer 103 aus der Sichtung und der
Crosslauf-Zieleinlauf, den M1 schon lückenlos verfolgt hat — jetzt zusätzlich
als Sportler eingeschätzt.

Die übrigen sechs `athlete`-Tracks in Szene A wachsen kaum (1,4× bis 3,9×) und
haben entsprechend niedrigere Scores von 0,65 bis 0,87. Es sind Läufer, die
seitlich oder in der Ferne durchs Bild gehen — dort trägt die Aussage weniger,
und das steht auch im Score.

**Stehendes Publikum** — 60 `spectator`-Tracks in Szene C, viele über eine
Minute lang, mit Scores um 0,85–0,90.

**Helfer und Kampfrichter** — hier trägt es am wenigsten, dazu gleich mehr.

### Was das Bildmodell wirklich beiträgt

Die entscheidende Frage: bringt SigLIP 2 etwas gegenüber reinen
Bewegungsmerkmalen? Dafür wurde die Bewertung aus den gespeicherten Merkmalen
noch einmal gerechnet — einmal ohne und einmal mit Bildevidenz.

| Szene | Bewegung sagt `unknown`, Bild entscheidet | Bild dreht die Bewegung um | Bild macht aus `athlete` ein `unknown` |
|---|---|---|---|
| A | 5 | 8 | 3 |
| D | 7 | 7 | 8 |
| B | 29 | 2 | 2 |
| C | 54 | 7 | 4 |
| **gesamt** | **95** | **24** | **17** |

**95 Tracks bekommen ihre Rolle ausschließlich durch das Bildmodell.** Das sind
fast alles stehende Personen — genau die Gruppe, bei der Bewegung
konstruktionsbedingt nichts mehr sagen kann. Ohne Bildmodell blieben sie alle
`unknown`.

Umgekehrt widerspricht das Bild der Bewegung in 24 Fällen und macht in 17
Fällen aus einer Bewegungsaussage ein `unknown`. Drei dieser Umkehrungen wurden
im Debugvideo nachgesehen (Szene A, ID 51, ID 101, ID 102): es sind Personen,
die am Streckenrand ein paar Schritte gehen und deren Box dabei mäßig wächst —
für die Bewegungsmerkmale sieht das wie ein entfernter Sportler aus, im Bild
sind es eindeutig Umstehende. Dort liegt das Bild richtig. Die übrigen 21
wurden nicht einzeln geprüft.

Die Antwort ist also **ja, und der Beitrag ist groß** — aber nicht dort, wo man
ihn zuerst vermuten würde. Sportler erkennt die Bewegung allein schon sehr gut.
Das Bildmodell ist für die *Umstehenden* da.

### Wo es nicht funktioniert

**1. `official` wird praktisch nie vergeben — 1 von 679 Tracks.**

Das ist die klarste Schwäche. Die Kampfrichter und Helfer in diesem Material
tragen keine Warnwesten, keine Dienstjacken und stehen nicht erkennbar anders
da als ein interessierter Zuschauer. Der Unterschied ist ihre *Aufgabe*, und die
ist auf einem 200 px hohen Ausschnitt schlicht nicht zu sehen.

Nachvollziehbar an zwei Tracks aus Szene A:

* **ID 1** (240 s, sitzt am Tisch neben der Ziellinie, offensichtlich
  Zeitnahme) — mit den ersten Prompts `spectator` 0,82, jetzt `official` 0,56.
  Richtig, aber knapp: der Bildscore steht 0,60 zu 0,39.
* **ID 3** (13 s, arbeitet am Veranstaltungsfahrzeug) — `spectator` 0,62, dabei
  ist auch das ein Helfer. **Fehlklassifikation.** Der Bildscore steht hier
  0,88 zu 0,10 gegen die richtige Antwort.

Dieselbe Person wechselt je nach Prompt-Formulierung die Rolle. Das heißt
nichts anderes, als dass die Bildevidenz diese Unterscheidung nicht trägt.
Ehrlich wäre an dieser Stelle meist `unknown` — und dorthin fallen die übrigen
Helfer auch, weil Bewegung und Bild sich nicht einig werden.

**2. Kurze, kleine Tracks bleiben `unknown`.** Unter 70 px Boxhöhe gibt es gar
keinen Ausschnitt, unter vier Beobachtungen keine Verlässlichkeit. In Szene B
und C sind das jeweils über 100 Tracks. Das ist die richtige Antwort, aber es
heißt auch: die Rolleneinschätzung greift erst, wenn die Person schon
einigermaßen nah ist.

**3. Sportler, die weit entfernt quer durchs Bild laufen.** Sie wachsen nicht,
sind klein und bewegen sich seitlich. Bewegung und Bild sind sich dann oft
uneins, und das Ergebnis ist `unknown` — in Szene D betrifft das acht Tracks.

**4. Geisterspuren.** 274 der 679 Tracks leben unter drei Sekunden. Das ist die
bekannte M1-Schwäche, an der M2 nichts geändert hat.

**5. Beschriftungen im Debugvideo.** Stehen viele Personen dicht beieinander,
kollidieren die Schilder. M2 setzt ein Schild deshalb nach unten aus, wenn es
ein bereits gesetztes verdecken würde — in der Rollski-Szene mit acht
gleichzeitigen Tracks sind damit alle acht lesbar. Bei sehr vielen Personen am
oberen Bildrand bleibt es eng.

### Ist das Tracking zeitbasiert weiterhin stabil?

Ja. Die Zeitstempel schwanken in den Testszenen erheblich — der größte Abstand
zweier Aktualisierungen war **467 ms** in Szene A, bei angeforderten 100 ms.
Trotzdem:

* die langen Annäherungen aus M1 bleiben lückenlos und behalten eine Kennung,
* Szene D führt einen Track über 74,9 s durchgehend,
* Szene B einen über 158 s, Szene C einen über 150 s,
* die Doppelspuren sind auf einzelne Bilder zurückgegangen.

Der M1-Referenzausschnitt zeigt den Unterschied am deutlichsten: 30 s Crosslauf
enthalten 571 echte Bilder. M1 hat 694 verarbeitet und dabei 123 davon doppelt
gesehen. M2 wertet 571 aus — bei gleichem Ergebnis und 18 % weniger Inferenz.

### Erzeugte Debugvideos

```text
debug/m2-A-crosslauf-sport.mp4       + .jsonl  .tracks.jsonl  .dedup.log
debug/m2-D-crosslauf-dicht.mp4       + .jsonl  .tracks.jsonl  .dedup.log
debug/m2-B-rollski-sport.mp4         + .jsonl  .tracks.jsonl  .dedup.log
debug/m2-C-rollski-publikum.mp4      + .jsonl  .tracks.jsonl  .dedup.log
```

Alle vier erscheinen im Sichtungswerkzeug unter `debug`.

### Beantwortete Fragen und was daraus folgt

| Frage | Antwort |
|---|---|
| Bleibt das Tracking mit echten Zeitstempeln stabil? | Ja. Bis 467 ms Abstand ohne sichtbaren Nachteil; die langen Annäherungen aus M1 bleiben lückenlos. |
| Ist die Doppelspur ID 3 / ID 10 beseitigt? | Ja. 7,1 s → 0,1 s im selben Ausschnitt. |
| Lassen sich Sportler von Umstehenden unterscheiden? | Ja, gut. 102 `athlete`-Tracks in 16 Minuten, die geprüften sind richtig. |
| Welche Merkmale helfen? | Wachstum der Boxhöhe (weitaus am stärksten), zurückgelegter Weg in Körperhöhen, Bewegungsanteil. Beim Publikum: das Bild. |
| Wo funktioniert es nicht? | `official` gegen `spectator`. 1 von 679 Tracks. |
| Wie oft ist `unknown` nötig? | 68 % aller Tracks, 48 % der Tracks ab 3 s. |
| Bringt die visuelle Klassifikation etwas? | Ja: 95 Tracks bekommen ihre Rolle nur dadurch. Für Sportler reicht Bewegung fast allein. |
| Reicht das für M3? | Ja — siehe unten. |

**Für M3 („Startnummer innerhalb eines Athlete-Tracks finden“)** ist die
Grundlage da, und zwar besser als nötig:

* Es gibt eine belastbare Teilmenge von Tracks, auf die sich die Suche
  beschränken kann. In Szene A sind das 23 von 89 Tracks — **drei Viertel der
  Arbeit fallen weg**, bevor sie beginnt.
* Innerhalb eines solchen Tracks ist bekannt, *wann* die Person groß war: die
  Zusammenfassung enthält Anfangs- und Endhöhe, das Maximum und den Zeitpunkt.
  Eine Startnummer ist nur im Nahbereich lesbar.
* Die Crop-Auswahl aus `visual.py` — groß, scharf, zeitlich verteilt, nicht
  abgeschnitten — ist genau die Auswahl, die eine Startnummernerkennung
  ebenfalls braucht. Sie ist bereits geschrieben und kostet 0,2–0,5 % der
  Laufzeit.

Die schwache Stelle, die Trennung von Kampfrichtern und Zuschauern, ist für M3
**nicht kritisch**: beide sind Nicht-Sportler und tragen keine Startnummer. Sie
gehört deshalb nicht als nächstes angefasst.

---

# Zwischenstufe M2.1: Erkennung ist noch keine Beobachtung

Die M2-Auswertung hat eine Zahl geliefert, die so nicht bleiben konnte:

```text
679 Tracks gesamt
274 davon unter 3 Sekunden
```

Ein großer Teil davon sind keine Menschen. Eine teilverdeckte Person im
Hintergrund, ein Stück Absperrband, ein Schatten am Fahrzeug — der Detektor
liefert zwei bis vier schwache Boxen, ByteTrack macht folgerichtig einen Track
daraus, und der steht dann in der Ausgabe neben einem Sportler, der zwölf
Sekunden lang auf die Kamera zuläuft.

Für den Tracker ist das richtig: er soll sofort arbeiten und nichts wegwerfen.
Falsch wird es erst danach. Wenn später ein Ereignis entsteht — *diese Person
hat diese Linie zu dieser Zeit passiert* —, dann darf dahinter kein
Detektionsartefakt stehen.

## Nicht löschen, sondern unterscheiden

Der naheliegende Weg wäre, kurze Tracks wegzuwerfen. Das wäre aus zwei Gründen
falsch:

1. Gerade diese Tracks sind beim Entwickeln interessant. Wer sie löscht, sieht
   nicht mehr, wo der Detektor schwächelt.
2. **Kurz heißt nicht unecht.**

Stattdessen bekommt jeder Track einen Lebenszyklus:

```text
Person wird erkannt
      ↓
provisional        der Tracker führt die Spur, mehr nicht
      ↓            genug Evidenz
confirmed          eine Beobachtung, auf die man etwas bauen darf
```

Der Übergang ist einseitig. Einmal bestätigt, bleibt bestätigt — sonst verlöre
eine Person, die kurz hinter einem Pfosten verschwindet, ihren Stellenwert, und
ein nachgelagertes System müsste mit Beobachtungen rechnen, die sich rückwirkend
zurücknehmen.

Vorläufige Tracks werden **nicht** aus der Ausgabe entfernt. Sie tragen
`"state": "provisional"` und behalten ihre vollständige Zusammenfassung. Das
Ziel ist eine fachliche Trennung, kein Aufräumen.

## Warum keine Drei-Sekunden-Regel

Die naheliegende Regel wäre:

```python
if duration >= 3.0:
    confirmed = True
```

Sie ist in **beide** Richtungen falsch.

**Zu streng.** Ein Sportler kann spät ins Bild kommen, schnell durch eine Ecke
laufen oder halb verdeckt sein. Drei Sekunden hat er dann nie — und ist trotzdem
eindeutig da, weil er fünfmal hintereinander mit 90 % erkannt wurde. Ihn zu
verwerfen hieße, genau die Sportler zu verlieren, auf die es ankommt.

**Zu lasch.** Eine teilverdeckte Person im Hintergrund erzeugt über vier
Sekunden hinweg immer wieder schwache Boxen. Die Dauer reicht, der Inhalt nicht.

Dauer ist also ein Merkmal von mehreren, nicht *das* Kriterium.

## Die Regel

Eine Grundbedingung, danach zwei alternative Wege:

```text
Grundbedingung        mindestens 3 Zuordnungen
                      Kontinuität >= 0,6      (Treffer je Gelegenheit)
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
   Weg 1: Dauer                Weg 2: Sicherheit
   mindestens 0,8 s            mindestens 3 Erkennungen
   mittlere Confidence >= 0,50 mit jeweils >= 0,85
              │                           │
              └─────────────┬─────────────┘
                            ▼
                        confirmed
```

**Weg 2 ist der wichtige.** Er rettet den kurzen, eindeutigen Track: wer dreimal
hintereinander mit 85 % erkannt wird, ist da — auch wenn er nach einer halben
Sekunde wieder aus dem Bild ist.

**Die Kontinuität ist der Grund, warum die Regel nicht an der Analysefrequenz
hängt.** Sie zählt keine Bilder, sondern setzt Treffer ins Verhältnis zu
Versuchen. Bei 5 Hz und bei 20 Hz kommt für dieselbe Szene derselbe Wert heraus.

Alle Schwellen sind über die Kommandozeile einstellbar (`--confirm-…`). Warum
diese Kombination und nicht eine andere, steht in
[`docs/TRACK_LIFECYCLE.md`](docs/TRACK_LIFECYCLE.md).

## Was das für die Rollen bedeutet

| | vorläufiger Track | bestätigter Track |
|---|---|---|
| Bewegungsmerkmale | ja | ja |
| Rolle aus der Bewegung | ja | ja |
| Ausschnitte sammeln | **nein** | ja |
| SigLIP-2-Bewertung | **nein** | ja |
| fachlich belastbar | **nein** | ja |

Eine Geisterspur aus vier schwachen Erkennungen bekommt also keine
Bildbewertung mehr. Der gesparte Rechenaufwand ist ein Nebeneffekt — der Zweck
ist, dass so eine Spur keine Rollenaussage erzeugt, die wie ein Ergebnis
aussieht.

## In der Ausgabe

`*.tracks.jsonl` — `state` steht weit vorn, weil es entscheidet, ob die Zeile
eine Beobachtung ist oder eine Notiz:

```json
{"track_id": 47, "class": "person", "state": "confirmed",
 "confirmed_at": 128.31, "confirmed_by": "confidence",
 "confirmation_evidence": {"detections": 100, "strong_detections": 71,
                           "mean_confidence": 0.81, "continuity": 1.0}, "…": "…"}
```

`confirmed_by` sagt, über welchen der beiden Wege der Track bestätigt wurde —
damit lässt sich prüfen, ob einer davon zu großzügig ist.

Nur die belastbaren Tracks:

```bash
jq -c 'select(.state == "confirmed")' debug/lauf.tracks.jsonl
```

`*.jsonl` — jede Beobachtungszeile trägt zusätzlich den Zustand **zu diesem
Zeitpunkt**, sodass sich nachlesen lässt, ab wann eine Spur als Beobachtung
galt.

Im Debugvideo genügt ein Zeichen:

```text
ID 17            P 103
person 96 %      person 61 %
athlete 82 %     unknown
```

`P` statt `ID` heißt: dieser Track wurde nie bestätigt.

## Vorbereitet, nicht gebaut

Es gibt weiterhin **keine** Schnittstelle nach außen. M2.1 legt nur die
Bedeutung fest:

```text
confirmed    → darf später ein Observation Event erzeugen
provisional  → bleibt interne Beobachtung
```

`TrackingPipeline.confirmed_summaries()` ist die Stelle, an der eine solche
Schnittstelle später ansetzt.

---

# Zwischenstufe M2.2: menschliche Ground Truth

Nach M2.1 gibt es automatische Aussagen — eine Rolle je Track, einen Score,
einen Lebenszyklus. Was fehlt, ist der **Maßstab**. Solange niemand hingesehen
hat, ist `athlete 0,94` nur eine Zahl.

M2.2 erfasst deshalb, was ein Mensch sieht. Der vorhandene Sichtungsplayer
bekommt dafür einen Bereich **Track Review**; ein zweites Werkzeug gibt es
nicht.

## Zwei Datensätze, die sich nie berühren

```text
debug/*.jsonl              was race-vision beobachtet hat   → wird nur gelesen
debug/*.tracks.jsonl       was race-vision daraus schließt  → wird nur gelesen
review/track_ground_truth.json   was ein Mensch sieht       → wird geschrieben
```

Würde ein menschliches Urteil in die automatischen Dateien geschrieben, ginge
genau die Information verloren, die gebraucht wird: *was hat der Algorithmus
ausgegeben?* Man könnte nach einer Korrektur nicht mehr sagen, ob eine
Verbesserung vom neuen Code kam oder davon, dass jemand die alten Zahlen
überschrieben hat. Ein Test prüft, dass ein Urteil die automatischen Dateien
**byteweise** unverändert lässt.

## Nicht bewertet ist kein Fehler

Das ist die Regel, an der hier alles hängt. Eine Sichtung darf jederzeit
abgebrochen werden, und ein Video darf zu drei Prozent gesichtet sein.

| Zustand | zählt als |
|---|---|
| Track bewertet | geht in die Auswertung ein |
| Track **nicht** bewertet | *nicht bewertet* — weder richtig noch falsch |
| Zeitbereich **nicht** gesichtet | erzeugt keine verpassten Athleten |

Ein unbewerteter Track ist **kein** false negative. Ein nicht gesichteter
Abschnitt ist **kein** Fehler. `Athlete fehlt` zählt **nur** dort, wo jemand
ausdrücklich hingesehen und es vermerkt hat. Und es gibt keine Warnung, weil
eine Sichtung unvollständig ist — unvollständig ist der Normalfall.

In der Oberfläche steht „noch nicht bewertet“ deshalb gedämpft und nicht in
einer Warnfarbe: eine Feststellung, kein Mangel.

Jede Sitzung trägt zusätzlich einen Abdeckungsgrad, `partial` oder `complete`,
und optional die tatsächlich gesichteten Zeitbereiche.

## Die Labels

**Person** — bewusst grob, drei Werte:

| Label | Bedeutung |
|---|---|
| `athlete` | nimmt am Wettkampf teil |
| `not_athlete` | für race-vision **kein** Sportler |
| `unclear` | aus dem Bild nicht sicher zu entscheiden |

Zwischen Kampfrichter, Helfer und Zuschauer wird hier **nicht** unterschieden:
alle drei sind „kein Sportler“, und die Grenze ist auf einem 200 px hohen
Ausschnitt ohnehin Auslegungssache. Auch **richtig** erkannte Athleten werden
markiert — sonst entstünde eine Datei, die nur Fehler enthält, und daraus ließe
sich keine Precision rechnen.

**Trackfehler** — ein *getrenntes* Feld, keine vierte Rolle. Eine Person kann
richtig als Sportler eingestuft und die Spur trotzdem kaputt sein:
`id_switch`, `merged`, `split`, `wrong_box`, `other`. Trackfehler werden
separat ausgewiesen und verändern Precision und Recall nicht.

**Athlete fehlt** — eine eigene Fehlerklasse: im Bild ist eindeutig ein
Sportler, für den kein brauchbarer Track existiert. Dort hat nicht die
Einschätzung versagt, sondern Erkennung oder Tracking. Geht deshalb **nicht**
in den Recall ein.

## Auswertung

| automatisch | menschlich | zählt als |
|---|---|---|
| `athlete` | `athlete` | true positive |
| `athlete` | `not_athlete` | false positive |
| nicht `athlete` | `athlete` | verpasster Athlet |
| nicht `athlete` | `not_athlete` | richtig verworfen |
| beliebig | `unclear` | **gar nicht** |

Precision und Recall werden **ausschließlich über manuell bewertete Tracks**
gerechnet. Gibt es nichts zu rechnen, steht dort `–` und nicht `0 %`.

Keine gemeinsame Kennzahl über mehrere Videos: Benchmark- und Stressmaterial
gehören nicht in denselben Topf.

## Warum nicht nur die Track-ID

Track-Kennungen sind nicht stabil über Algorithmus-Versionen — aus ID 47 wird
womöglich ID 51. Gespeichert werden deshalb zusätzlich Quellvideo, Zeitstempel
**im Quellvideo** und die Box zum Zeitpunkt der Bewertung. Die automatische
Aussage wird mitgeschrieben, nicht nachgeschlagen: sonst änderte sich die
Auswertung alter Urteile, sobald ein neuer Lauf die Trackdatei ersetzt.

Ein Track wird **einmal** bewertet, nicht Bild für Bild; eine zweite Bewertung
ersetzt die erste.

## Bedienung

Der Bereich erscheint von selbst, sobald zu einem Video Trackdaten vorliegen —
also für `debug/*.mp4`. Video laufen lassen, Track in der Liste anklicken,
Urteil wählen. Keine Eingabe einer Kennung: sie steht in den Daten.

Weiterhin **keine neuen Tastenkürzel** — der Player hat nur die vier aus M1,
alles Übrige ist sichtbar und anklickbar.

Einzelheiten, Datenformat und Grenzen der Aussagekraft:
[`docs/GROUND_TRUTH_REVIEW.md`](docs/GROUND_TRUTH_REVIEW.md).

---

# Stufe M3a: Wer ist überhaupt groß genug für eine Startnummer?

> Groß genug für einen Leseversuch ist noch keine gelesene Startnummer.

M3a beginnt **nicht** mit OCR. Es beginnt mit der Frage davor: von den
bestätigten Tracks, die M2.1 meldet — welche zeigen die Person überhaupt so
groß und so vollständig, dass ein Leseversuch sinnvoll wäre?

Dafür bekommt ein bestätigter `athlete`-Track eine zusätzliche Eigenschaft:

```text
bib_eligible = true / false
```

Das heißt **nicht**, dass eine Startnummer erkannt wurde. Es heißt nicht
einmal, dass die Person eine trägt. Es heißt nur: die Größe reicht. Die
Rollenklassifikation bleibt unverändert, `bib_eligible` überschreibt nichts.

Einzelheiten, Datenformat und Begründungen:
[`docs/BIB_CANDIDATES.md`](docs/BIB_CANDIDATES.md).

## Der Produktionspfad kennt keinen Menschen

Im Livebetrieb steht niemand daneben und bestätigt Tracks. Deshalb hängt
**kein produktiver Pfad** von `human_role` oder von `track_ground_truth.json`
ab:

```text
confirmed track → automatische Athlete-Einstufung → BIB-Eignung
→ Kandidatenframes → BIB-Lokalisierung → OCR → Beobachtungsereignis
```

Ein M3a-Lauf funktioniert ohne jede Ground-Truth-Datei vollständig. Die
menschlichen Label aus M2.2 hängen sich **daneben**, nicht dazwischen: sie
ändern weder die Auswahl der Tracks noch die der Kandidatenframes, sondern
liefern eine Referenzgruppe, den Vergleich automatisch gegen menschlich und den
Ausschluss verworfener Tracks.

An jedem Track steht `production_selected` — ob der Produktionspfad ihn gewählt
hätte, berechnet allein aus Lebenszyklus und automatischer Rolle. Genau daran
lässt sich messen, was die Heuristik verfehlt.

## Zwei Datensätze, nie in einer Kennzahl

Nicht alle Videos und nicht alle Tracks sind gesichtet. Jeder Ausgabesatz trägt
deshalb seine Herkunft in `selection_source`:

| `selection_source` | Bedingung | Bedeutung |
|---|---|---|
| `human_ground_truth` | `confirmed` + `human_role == athlete` | Referenz. Maßgeblich für jede Qualitätsaussage. |
| `automatic_athlete` | `confirmed` + automatisch `athlete` + nicht gesichtet | Exploration. Zusätzliche Beispiele, keine Ground Truth. |
| *(keiner)* | `human_role` ist `not_athlete` oder `unclear` | Ausgeschlossen. |

`not_athlete` sticht die Heuristik. `unclear` geht in **keine** Quote ein.
**Nicht bewertet ist keine Aussage**: ein Track ohne Urteil landet in der
Exploration, nicht im Papierkorb, und trägt `"human_role": null`.

Die beiden Gruppen werden nie addiert.

## Was die Ground Truth abdeckt

> Die menschlichen Label sind Ground Truth für **bestätigte Zielläufe**, nicht
> für sämtliche Athleten im Video.

Gesichtet wurde entlang der Ziellinie. Wer im Hintergrund joggt, sich warmläuft
oder eine Runde vorher vorbeikommt, wurde in aller Regel nicht beurteilt — auch
dann nicht, wenn er ein Athlet ist.

Deshalb lässt sich **Recall** rechnen (von den bestätigten Zielläufen: wie
viele hat die Heuristik `athlete` genannt?), **Precision** aber nicht: ein
automatisch erkannter Athlet ohne menschliches Urteil ist kein False Positive,
sondern ein Track, den niemand angesehen hat. Er wird nie als Fehler gezählt.

`python3 -m racevision.evaluate` rechnet das aus und trennt dabei drei
Fehlerarten, die sich sonst gegenseitig die Zahlen färben: Rolle verfehlt
(Recall-Verlust), Bestätigung verfehlt (`provisional` geblieben) und Track
fehlt ganz.

## Ein menschliches Urteil ist ein Track-Label

Wer einen Track als `athlete` markiert, sagt: *diese Person ist ein Athlet* —
für den **ganzen** Track. Nicht: *dieses Bild ist gut für eine Startnummer*.

Geklickt wird irgendwann, während die Spur stabil sichtbar ist; die besten
Bilder liegen fast immer später. Zeitpunkt, Bildnummer und Box sind deshalb
**Identitätsanker**, kein Kandidat. `bib.py` bekommt den Anker gar nicht erst
zu sehen — ein Test prüft nach, dass das Wort dort nicht vorkommt. Gesucht wird
im ganzen Track.

## Migration: M2-Urteile auf M2.1 heben

Ein Teil der Sichtung fand an M2-Debugvideos statt. Diese Läufe sind älter als
der Lebenszyklus und tragen kein `state`. Die Urteile gelten aber einer Person,
nicht einem Dateiformat — und M2.1 hat am Detektor, an der Duplikatprüfung und
am Tracker nichts geändert, nur den Lebenszyklus ergänzt. Dieselben Erkennungen,
Zahl für Zahl; nur die Track-Kennungen können anders vergeben sein.

```bash
python3 -m racevision.migrate --ground-truth … --target-run debug/…mp4 \
  --observations … --summaries … --from debug/m2-A-crosslauf-sport.mp4 \
  --out debug/m3a-labels/….labels.json
```

Übertragen wird nur bei vollständiger Eindeutigkeit: genau eine Beobachtung zum
Ankerzeitpunkt mit derselben Box auf **0,15 px**, Ziel-Track `confirmed`, kein
zweiter Anspruch, kein Widerspruch. Sonst `unresolved` — keine
Nächster-Nachbar-Suche, keine großzügige IoU. Jedes migrierte Label trägt
`label_origin: "migrated_from_m2"` samt Quellvideo, Quell-Track und Anker.

Die Ground-Truth-Datei wird nur gelesen; ihr SHA-256 steht vor und nach dem
Lauf in der Provenienz.

Sie liegt im Original-Checkout und ist **live** — sie ändert sich, während im
Review-Player gesichtet wird. Für eine Messreihe wird sie deshalb einmal
kopiert und danach nur noch die Kopie benutzt, sonst bekommt jeder Lauf einen
anderen Stand:

```bash
cp /home/tori/race-vision/review/track_ground_truth.json \
   debug/m3a-groundtruth-snapshot.json
```

Einzelheiten: [`docs/BIB_CANDIDATES.md`](docs/BIB_CANDIDATES.md).

## Nichts wird neu gerechnet

M3a liest die Ausgabe eines **abgeschlossenen** M2.1-Laufs — Beobachtungen und
Track-Zusammenfassungen — und holt sich dazu die Originalframes aus dem
Quellvideo. Detektor, Tracker und Rollenmodell laufen dabei nicht.

Das ist Absicht. M3a bewegt sich auf genau den Tracks, die M2.1 gemeldet hat.
Ein Unterschied im Ergebnis ist damit auch wirklich M3a zuzuschreiben und nicht
einem nebenbei geänderten Schwellenwert weiter vorn.

```bash
.venv/bin/python -m racevision.m3a \
  --scene        m2.1-A-crosslauf-sport \
  --observations debug/m2.1-A-crosslauf-sport.jsonl \
  --summaries    debug/m2.1-A-crosslauf-sport.tracks.jsonl \
  --video        crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \
  --out          debug/m3a-candidates
```

## Zwei Größenmaße

| Maß | Was es sagt |
|---|---|
| `person_height_px` | Boxhöhe im Originalbild — entscheidet über die Lesbarkeit |
| `person_height_ratio` | Boxhöhe / Bildhöhe der Quelle — bleibt über Auflösungen vergleichbar |

Nur Pixel wäre falsch: dieselbe Person in derselben Entfernung hat in 1080p
anderthalbmal so viele Pixel wie in 720p, ohne dass sie näher wäre. Nur das
Verhältnis wäre ebenfalls falsch: es würde behaupten, 720p sei so lesbar wie 4K
derselben Szene. Deshalb gelten beide Schranken.

Das vorhandene Testmaterial ist durchweg 720p — der Unterschied wird erst
sichtbar, wenn anderes Material dazukommt. Genau dafür steht das Verhältnis
schon jetzt in den Daten.

## Der Ausschnitt kommt aus dem Originalframe

```text
Originalvideo 1280x720
      │
      ├── Detector-Eingang 640x640  ──►  Boxen, zurückgerechnet auf 1280x720
      │                                            │
      ▼                                            ▼
Originalframe ───────────────── Crop ──────────────┘
```

Die Rückrechnung passiert bereits in `detection.py`. M3a schneidet daraus einen
Bildausschnitt und **skaliert ihn nie** — kein Resize, kein quadratischer
Zuschnitt. Anders als bei der Rollenklassifikation gibt es hier keinen
Modelleingang fester Kantenlänge, der das verlangen würde. Es gibt die Frage,
wie viele echte Pixel auf einer Startnummer liegen, und jede Skalierung würde
sie unbeantwortbar machen.

## Ergebnis auf dem vollständig gesichteten Volllauf

`m2.1-full-crosslauf-braunsdorf` — 57 Minuten Crosslauf, 761 bestätigte
Tracks, die Ziellinie vollständig gesichtet: **119 bestätigte Zielläufe**.

| | |
|---|---:|
| bestätigte Zielläufe | 119 |
| davon mit Track | **119** (keiner fehlt) |
| davon `confirmed` | 118 |
| automatisch `athlete` | 102 |
| **Recall der Athlete-Einstufung** | **86,4 %** |
| `bib_eligible` | 116 von 119 |
| Kandidatenframes | 463 |

Alle 16 verfehlten Zielläufe tragen automatisch `unknown` — **keiner** wurde
`spectator` oder `official`. Die Heuristik verwechselt Athleten also nicht mit
Umstehenden, sie enthält sich. 13 der 16 erreichen mehr als die halbe
Bildhöhe, sind also visuell alles andere als schwierig.

Die drei nicht `bib_eligible`: zwei bleiben zu klein (61 px und 80 px), einer
ist ein Track von 0,2 s Länge, der nie bestätigt wurde.

Zusätzlich gemessen, ohne jede Ground Truth: `m2.1-full-rollski-oederan`,
60 Minuten, 2 378 bestätigte Tracks, **368 automatische Athlete-Tracks, davon
211 `bib_eligible`** mit 820 Kandidatenframes. Dieser Lauf ist nicht gesichtet
und liefert deshalb ausschließlich Explorationsdaten — er zeigt aber, dass der
Produktionspfad ohne Ground-Truth-Datei vollständig durchläuft.

## Referenz und Exploration je Lauf

| Lauf | best. Tracks | Referenz | `bib_eligible` | Recall | Exploration | `bib_eligible` |
|---|---:|---:|---:|---:|---:|---:|
| A crosslauf-sport | 63 | 22 | 18 | 81,0 % | 5 | 0 |
| B rollski-sport | 175 | 17 | 15 | 82,4 % | 16 | 1 |
| C rollski-publikum | 209 | 17 | 15 | 70,6 % | 2 | 1 |
| D crosslauf-dicht | 99 | 22 | 21 | 90,9 % | 11 | 0 |
| E sayda-zieleinlauf | 119 | 2 | 2 | 50,0 % | 0 | 0 |
| F sayda-dicht | 210 | 12 | 12 | 83,3 % | 1 | 0 |
| **full crosslauf-braunsdorf** | 761 | **119** | **116** | **86,4 %** | 95 | 2 |
| full rollski-oederan *(ungesichtet)* | 2 378 | – | – | – | 368 | 211 |

„Recall" ist der Anteil der bestätigten Zielläufe, die die automatische
Einstufung `athlete` genannt hat. Die kleinen Szenen tragen zweistellige
Stichproben — E mit zwei Tracks ist keine Aussage.

Die Szenen A–F sind Ausschnitte aus demselben Material wie der Volllauf; ihre
Zahlen sind deshalb **nicht** zum Volllauf zu addieren.

## Was an den sechs M2.1-Szenen gemessen wurde

**875 bestätigte Tracks** über sechs Szenen, je vier Minuten: Crosslauf
(einfach und dicht), Rollski (Mischszene und Publikum), Sayda (Zieleinlauf und
dicht). Größter Wert von `person_height_ratio` je Track:

| Rolle | <5 % | 5–10 % | 10–20 % | 20–30 % | 30–50 % | >50 % | Tracks |
|---|---:|---:|---:|---:|---:|---:|---:|
| `athlete` | 0 | 21 | 20 | 3 | 2 | **68** | 114 |
| `official` | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| `spectator` | 0 | 2 | **169** | 17 | 5 | 2 | 195 |
| `unknown` | 15 | 247 | 207 | 59 | 12 | 25 | 565 |
| zusammen | 15 | 270 | 396 | 79 | 19 | 96 | 875 |

Zwei Dinge fallen auf.

**Die Verteilung ist zweigipflig, nicht glockenförmig.** `athlete`-Tracks sind
entweder sehr groß (68 von 114 über der halben Bildhöhe) oder klein (41 unter
20 %). Dazwischen liegt fast nichts. Das ist kein Zufall: eine statische
Zielkamera zeigt denselben Sportler erst weit weg und dann sehr nah, und der
Übergang dauert eine Sekunde. Ein Schwellenwert irgendwo zwischen 20 % und 40 %
trifft deshalb kaum eine Entscheidung — er trennt zwei weit auseinanderliegende
Häufungen.

**Zuschauer haben eine eigene Größe.** 169 von 195 `spectator`-Tracks liegen im
Bereich 10–20 %: sie stehen am Rand, in immer derselben Entfernung. Das ist
keine Erkenntnis über Zuschauer, sondern über die Kameraposition — aber es
erklärt, warum die relative Größe hier so sauber trennt.

## Ist relative Größe ein brauchbares erstes Gate?

Ja, und mit Abstand. Auf Bildebene, über alle betrachteten `athlete`-Tracks
(12 580 Beobachtungen):

| Grund, warum ein Bild ausfällt | Anteil |
|---|---:|
| zu klein im Bild | 67,8 % |
| **geeignet** | **30,6 %** |
| seitlich angeschnitten | 1,3 % |
| Detection zu unsicher | 0,2 % |
| unplausibles Seitenverhältnis | 0,1 % |
| zu schmal | 0,1 % |

Die Größe entscheidet praktisch allein. Alle weiteren Kriterien zusammen
betreffen 1,7 % der Bilder. Sie sind deshalb **keine Gates, sondern
Verfeinerungen** — sie sortieren innerhalb der bereits großen Bilder, und genau
dort verdienen sie ihren Platz: der seitliche Bildanschnitt trifft 166 Bilder,
und das sind gerade die größten.

## Der Rand zählt nicht überall gleich

* **Links und rechts** fehlt ein Teil des Oberkörpers — und dort sitzt die
  Nummer. Das schließt aus.
* **Oben** fehlt der Kopf, **unten** fehlen die Beine. Beides stört eine
  Brustnummer kaum, und bei einer nahen Person ist der untere Rand der
  Normalfall.

Eine Regel „Box berührt den Bildrand, also weg" hätte genau die größten und
damit besten Bilder weggeworfen.

## Die Auswahl verteilt über das brauchbare Fenster, nicht über den Track

Ein Track mit 130 Beobachtungen liefert nicht 130 brauchbare Bilder. Verteilt
wird deshalb über die Zeit, in der die Person groß genug **war**. Sonst gingen
bei einem Läufer, der von 60 px auf 500 px heranläuft, zwei von vier Plätzen an
Bilder, auf denen er noch 60 px hoch war.

Bei den 75 geeigneten Tracks der sechs Szenen ist dieses Fenster im Median
**4–9 Sekunden** lang und enthält **31–87 brauchbare Bilder**. Vier Kandidaten
daraus auszuwählen ist also reichlich bedient.

## Laufzeit

| Lauf | Videolänge | Profile (ohne Video) | Originalframes holen | gesamt |
|---|---:|---:|---:|---:|
| A–F, je Szene | 240 s | 0,1–0,8 s | 2–27 s | 3–28 s |
| full crosslauf-braunsdorf | 3 449 s | 2,6 s | 266 s | 269 s |
| full rollski-oederan | 3 602 s | 5,8 s | 429 s | 435 s |

Die eigentliche Entscheidung — Größenprofil, `bib_eligible`, Vorauswahl der
Zeitpunkte — kostet **unter sechs Sekunden für eine Stunde Video**. Alles
Übrige ist Dekodieren, und zwar nur über das Zeitfenster, in dem wirklich
Ausschnitte gebraucht werden.

Zum Vergleich: M2.1 braucht für dieselben vier Minuten zwischen 837 s und
946 s. M3a kostet **0,3 bis 3 %** davon; auf dem Volllauf läuft es mit dem
**8- bis 13-fachen der Echtzeit**.

## Zum Ansehen: die Größenleiter

Die Frage „ab welcher Personengröße ist eine Startnummer überhaupt erkennbar?"
wird hier **nicht automatisch beantwortet**. Sie wird sichtbar gemacht.

`--ladder` wählt je Größenbereich **ein** Bild **derselben** Person, klein
zuerst. Dieselbe Person, dasselbe Trikot, dieselbe Nummerngröße — nur die
Entfernung ändert sich:

```bash
.venv/bin/python -m racevision.m3a --scene … \
  --out debug/m3a-size-study \
  --roles alle --min-height-ratio 0.04 --min-height-px 30 --ladder
```

Über alle gesichteten Läufe entstehen so **742 Sprossen** von 76 px bis 532 px
(10,5 % bis 73,9 % der Bildhöhe), gleichmäßig über die Größenbereiche verteilt:
179 im Bereich 10–20 %, 187 in 20–30 %, 189 in 30–50 % und 187 über 50 %.

Die erzeugte Seite zeigt die Ausschnitte in **Originalgröße**; nichts wird
hochgerechnet, weil eine vergrößerte Ansicht genau die Frage verfälschen würde.

```bash
python3 -m http.server 8771 --bind 0.0.0.0 -d debug/m3a-size-study
```

Die Debugdaten gehören nicht ins Repository; `debug/` steht in `.gitignore`.

## Bekannte Schwächen und offene Punkte

**M2.x — Athlete-Einstufung.** 86,4 % Recall auf bestätigten Zielläufen. Die
16 Fehlschläge sind alle `unknown`, also Enthaltungen, keine Verwechslungen —
und 13 davon sind groß im Bild. Die Rollenscores dieser Tracks streuen von 0,00
bis 1,00, es gibt also keinen einfachen Schwellenwert, der sie einsammelt. Nicht
untersucht und nicht optimiert; hier steht zuerst die Messung.

**M2.x — Precision ist nicht gemessen und derzeit nicht messbar.** Die Ground
Truth deckt die Ziellinie ab. Dafür bräuchte es eine Sichtung, die auch
Nicht-Zielläufer beurteilt, oder ein Stichprobenverfahren über automatisch
erkannte Athleten außerhalb des Ziels. Belegt sind bislang zwei
Fehlklassifikationen (Mensch `not_athlete`, Automatik `athlete`) im Volllauf.

**M2.1 — Bestätigung.** Ein bestätigter Zielläufer blieb `provisional`:
Track 41, 0,2 s, drei Beobachtungen. Das ist eine korrekte Entscheidung der
Regel bei einer sehr kurzen Spur, aber es ist ein verlorener Zielläufer.

**M3a — die Referenz ist nach oben verzerrt.** 112 der 119 bestätigten
Zielläufer des Volllaufs füllen mehr als die halbe Bildhöhe. Für die untere
Grenze der Lesbarkeit trägt die Referenz deshalb wenig bei; die Größenleiter
hilft, weil sie *dieselben* Athleten in ihren frühen, kleinen Momenten zeigt —
sie reicht aber auch nur bis 76 px hinunter.

**M3a — die Schwellen sind nicht gemessen.** `18 %` und `120 px` sind
Startwerte und Kommandozeilenargumente, keine Konstanten. Die Entscheidung
gehört an die Größenleiter, nicht an eine runde Zahl.

**Alles Material ist 720p.** `person_height_ratio` steht bereits in den Daten,
lässt sich aber erst an anderem Material prüfen.

## Offene Benchmark-Arbeiten

* `m2.1-full-herbstcross-sayda` läuft noch; danach ist der dritte Volllauf
  auszuwerten.
* `m2.1-full-rollski-oederan` ist noch nicht gesichtet — 368 automatische
  Athlete-Tracks warten auf eine Zielliniensichtung, die daraus eine zweite
  Referenzmenge machen würde. Erst dann lässt sich der Recall auf
  Rollski-Material messen; das Crosslauf-Ergebnis überträgt sich nicht
  automatisch.
* Eine Sichtung, die gezielt **kleine** Zielläufer bestätigt, würde die untere
  Grenze der BIB-Lesbarkeit messbar machen.
* Für Precision fehlt ein Verfahren, das auch Nicht-Zielläufer beurteilt.

## Was M3a noch nicht kann

* **Keine Startnummer gelesen**, keine lokalisiert, keine Aussage darüber, ob
  die Person überhaupt eine trägt. Es gibt in der Ausgabe kein Feld, das so
  etwas behaupten könnte — die Tests prüfen das nach.
* **Die Größenverteilung oben stammt aus der automatischen Rolle** über alle
  bestätigten Tracks. Sie beantwortet die Frage nach dem ersten Gate; für
  Qualitätsaussagen gilt die Referenzgruppe.
* **Die Referenz ist nach oben verzerrt.** Von 85 bestätigten Athleten der
  sechs Szenen erreichen 75 mehr als die halbe Bildhöhe — im Debugvideo
  erkennt man einen Athleten dann als solchen, wenn er groß ist. Für die untere
  Grenze der Lesbarkeit trägt die Referenz deshalb wenig bei; die Größenleiter
  hilft, weil sie *dieselben* Athleten in ihren frühen, kleinen Momenten zeigt.
* **Athlet, BIB-eligible und BIB sichtbar sind drei verschiedene Aussagen.**
  Ein bestätigter Athlet in bester Größe kann trotzdem keine sichtbare Nummer
  zeigen — auf der anderen Körperseite, gefaltet, verdeckt, oder gar keine. Das
  ist ein gültiger Fall und kein Fehler der Personenerkennung. Die dritte
  Aussage macht erst die BIB-Lokalisierung.
* **Die Schwellen sind nicht gemessen.** `18 %` und `120 px` sind Startwerte,
  damit überhaupt eine Verteilung entsteht. Sie sind Argumente der
  Kommandozeile und keine Konstanten im Code.
