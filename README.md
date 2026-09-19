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
