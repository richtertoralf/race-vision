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
