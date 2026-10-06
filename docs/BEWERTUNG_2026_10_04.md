# Historische Bestandsbewertung vor Livetest v2

**Zeitstand: 2026-10-04, vor den Live-v2-Messungen.** Dies ist die damalige
Bewertung, keine Beschreibung des heutigen Betriebs. Inhaltlich aus dem
Sessionprotokoll übernommen; Dateilinks sind auf Dokumente dieses Verzeichnisses
angepasst. Die damaligen Tests wurden für diese Übernahme nicht erneut ausgeführt.
Aktuelle Einordnung und Veränderungen: [ENTWICKLUNGSSTAND.md](ENTWICKLUNGSSTAND.md).

Quelle (lokales Beispiel): `~/codex-session-01a108c6-7834-7d61-9e02-f0385eee73fa.md`.
SHA-256 des vollständigen damaligen Sessionprotokolls: `a2889728b3d0f5572282395cd66d247e8bb3da9fe01cff0352da1ac695cfbf53`.
Es wird nur die abschließende Bewertung übernommen, nicht das gesamte
Protokoll mit anderen Aufgaben. „Aktuell“, „heute“ und Betriebsadressen im
folgenden Text beziehen sich auf diesen historischen Zeitstand.

---

**Ja, ihr seid grundsätzlich auf dem richtigen Weg. Aber die aktuelle Version ist noch kein ausreichend brauchbares System für rechtzeitige Live-Startnummernerkennung.** Die vorhandene Hardware ist dabei kein belegter Ausschlussgrund. Die Messungen sprechen dafür, dass eine deutlich sparsamere Erkennung darauf möglich sein könnte; Zuverlässigkeit und gemeinsamer Echtzeitbetrieb sind noch nicht nachgewiesen.

Ich habe zuerst `race-vision`, anschließend `mediamtxMonitor` gelesen: Dokumentation, zentrale Verarbeitungspfade, Konfigurationen, Versuchsdaten und Tests. Dienste und Dateien habe ich nicht verändert.

**Die Hardware**

| Komponente | Ausgelesener Stand |
|---|---|
| CPU | AMD Ryzen 5 8500GE, 6 Kerne, 12 Threads |
| RAM | 14,25 GiB vom Betriebssystem erkannt, aktuell etwa 10 GiB verfügbar |
| Grafik | Integrierte Radeon 740M |
| SSD | Samsung NVMe, 512 GB nominal |
| Systempartition | 98 GiB, davon ungefähr 73 GiB frei |
| Netzwerk | Realtek Gigabit-Ethernet |
| Betriebssystem | Ubuntu 26.04.1 LTS |

Der Prozessor besitzt zwei Zen-4- und vier Zen-4c-Kerne und eine nominelle TDP von 35 W. Die zwölf Threads sind deshalb keine zwölf gleich leistungsfähigen Rechenkerne. [AMD-Spezifikation](https://www.amd.com/en/products/processors/desktops/ryzen/8000-series/amd-ryzen-5-8500ge.html)

Die Aussage „keine GPU“ in der Projektdokumentation ist technisch ungenau: Eine integrierte GPU ist vorhanden. **Der aktuelle Analysepfad verwendet CPU-Inferenz.** Einen tragfähigen Beschleunigungspfad über die Radeon sehe ich im untersuchten Code nicht.

RAM und SSD erscheinen für den bisherigen Betrieb ausreichend. Der nachgewiesene Engpass liegt bei der Modellinferenz.

**Was an Race Vision richtig angelegt ist**

Die Architektur enthält wesentliche Entscheidungen, die für diese begrenzte Hardware sinnvoll sind:

- Die Videoanalyse nimmt jeweils das neueste Bild. Ein wachsender Videorückstand wird vermieden.
- Detektion und OCR sind getrennt; OCR kann auf gesicherten Ausschnitten nacharbeiten.
- Wartende Basisaufträge werden pro Track begrenzt und durch aussichtsreichere Bilder ersetzt.
- Lesung, Zuordnung zur Person und Bestätigung einer Track-Nummer sind getrennte Schritte.
- Medienzeit und Zeitpunkt des Bekanntwerdens sind getrennt. Das ist für verzögerte Liveproduktion entscheidend.
- Rollen sind im Livepfad kein hartes Ausschlusskriterium. Die Holdout-Ergebnisse rechtfertigen das.

Auch die Versuchsmethodik ist eine Stärke: blind annotierte Daten, vorher festgelegte Kriterien und archivierte Rohdaten. Dass E1 trotz deutlich höherer Ausbeute verworfen wurde, zeigt, dass falsche Nummern ernst genommen werden.

**Wo der aktuelle Stand scheitert**

Die entscheidenden Ergebnisse aus [E1](E1_V1.md) sind:

| Variante | Richtige Bestätigungen, solange die Person im Bild ist | Personen mit falscher Bestätigung |
|---|---:|---:|
| Aktueller Leser und aktuelle Regel | 1 von 75 | 1 |
| Schneller Leser V7 mit `exact2` | 27 von 75 | 4 |

Das sind **Wiedergaben mit gespeicherten Modellvorhersagen und festen angenommenen Lesezeiten**, keine vollständigen Echtzeitläufe dieser Varianten.

Daraus folgen drei getrennte Probleme:

1. **Der aktuelle Leser ist zu langsam.** Rund 2,7 Sekunden je Auftrag passen nicht zu mehreren Personen und kurzen Sichtfenstern. Selbst der perfekte Relevanzfilter verbessert die rechtzeitigen Bestätigungen laut Versuch nur von einer auf zwei.
2. **Mehr Geschwindigkeit löst die Bestätigungsfehler nicht.** Wiederholt gelesene Teilausschnitte einer Nummer können ebenfalls falsch sein. Zwei übereinstimmende Bilder sind kein verlässlicher Beweis.
3. **Die Zuordnung bleibt kritisch.** E1 enthält eine bestätigte Nummer auf einer Person ohne eigene BIB. Die geometrische Zuordnung nach Rumpfbereich und unterem Boxrand ist nachvollziehbar, bleibt bei überlappenden Personen aber eine Heuristik.

Die älteren Offline-Ergebnisse mit 65 plausiblen Nummern bei 81 lesbaren Zieleinläufen belegen Potenzial. Sie belegen nicht dieselbe Qualität unter Live-Rechenbudget.

**Die jüngste Relevanzarbeit ist sinnvoll — ihr Nutzen muss aber richtig eingeordnet werden**

Die [Relevanzanalyse](RELEVANCE_V1.md) zeigt: Ein perfekter BIB-Filter reduziert die Aufträge erheblich und stabilisiert die Warteschlange. Er hebt die rechtzeitige Erkennung jedoch nur von 27 auf 28 Personen.

Damit ist Relevanzfilterung **eine Kapazitätsmaßnahme**. Der größere Erkennungsgewinn muss aus besser nutzbaren Bildern, einem besseren Leser und einer verlässlicheren Bestätigung kommen.

Den vorhandenen BIB-Localizer vor V7 zu schalten wäre nach den Messungen kontraproduktiv: etwa 210 ms gegenüber 42 ms für V7 allein, zusätzlich mit Erkennungsverlusten. Auch Lesepausen nach erfolglosen Versuchen verlieren nachweislich richtige Nummern. Diese Ansätze weiter auszubauen hätte derzeit geringe Priorität.

Außerdem ist „schlechtes Material ergibt eine Untergrenze“ zu stark formuliert. Besseres Kameramaterial dürfte helfen; **wie viel es hilft und welche Variante dann gewinnt, ist offen**. Hochskalierte 720p-Aufnahmen liefern keine zusätzlichen Zifferndetails.

**MediaMTX Monitor passt zu diesem Aufbau**

Collector, Redis, API und Browser sind sauber vom Streamingdienst getrennt. Die laufenden Monitorprozesse wirken ressourcensparend. Ich sehe dort keinen belegten Hauptengpass der Erkennung.

Die Vorschau transkodiert bei Bedarf mit FFmpeg. Ein realistischer Lasttest muss daher auch ein geöffnetes Dashboard mit Vorschau einschließen.

Ein konkreter Betriebsbefund: Die API liefert als Vorschauadresse `192.168.95.144`, während die Systemdaten `192.168.95.145` melden. Ob die ältere Adresse weiterhin erreichbar ist, habe ich nicht geprüft.

Der Monitor zeigt Transport- und Hostzustand. Er beantwortet noch nicht, ob Race Vision brauchbare Nummern rechtzeitig liefert.

**Was ich als Nächstes priorisieren würde**

1. **Erfolg definieren:** Muss die Nummer vor dem Verlassen des Bildes vorliegen, oder sind beispielsweise 15 Sekunden Produktionsverzögerung erlaubt? Dazu Ausbeute und maximal tolerierbare falsche Ausgaben festlegen.
2. **Direktes Kameramaterial prüfen:** Originalauflösung, kurze Belichtungszeit und eine Position mit ausreichend großem, länger sichtbarem BIB-Bereich. Das nutzt denselben Rechner.
3. **Schnellen Leser und Bestätigung gemeinsam weiterentwickeln:** Teillesungen und fremde Nummern getrennt behandeln; anschließend auf neuem, blind annotiertem Material testen.
4. **Vollständigen Dauerlauf auf diesem Rechner messen:** Detektion, OCR, Monitoring und Vorschau gleichzeitig; ruhige Abschnitte und Pulks. Entscheidend sind Analyseabstände, richtige rechtzeitige Ausgaben, falsche Ausgaben und Speicherentwicklung.

Zwei konkrete Codepunkte gehören vor einen belastbaren Dauerbetrieb: Der Telemetriethread hat keine Ausnahmeabsicherung; außerdem werden die Historie des Zuordners und der Track-Zustand der Aufnahmepolitik beim Vergessen eines Tracks nicht bereinigt. Das kann innerhalb langer Läufe Speicherbedarf und Suchaufwand erhöhen.

**Prüfung und Grenzen**

93 ausgewählte Race-Vision-Tests und 212 Python-Tests des Monitors bestanden. Python-Kompilierung, Shell-Syntax und Whitespace-Prüfungen bestanden ebenfalls. Die vollständige Monitor-Verifikation stoppte bei den JavaScript-Tests, weil `node` fehlt.

Race Vision ist aktuell gestoppt; MediaMTX meldet keine Streams. Die geschützten Laufdateien unter `/var/lib/race-vision/runs` konnte ich nicht lesen.

**Meine Empfehlung ist, die Entwicklung fortzusetzen und die vorhandene Pipeline beizubehalten.** Den aktuellen schweren OCR-Leser würde ich als Referenz betrachten. Der nächste entscheidende Nachweis ist eine schnelle, ausreichend fehlerarme Erkennung im vollständigen Livebetrieb auf genau diesem Rechner. Dafür gibt es begründetes Potenzial, aber noch keine belastbare Zusage.
