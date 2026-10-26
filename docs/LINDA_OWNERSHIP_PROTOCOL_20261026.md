# Linda: erste isolierte Zuordnungsprüfung

Vorab festgelegt am 26.10.2026 für #43 nach dem abgeschlossenen Vergleich #52.
27 Belege: alle bisherigen 21 Flächenfälle, fünf vorab annotierte neue
Papierflächen (E06/E07 überlappende Personen, E12 Kind/Begleiter, E18 Bein,
E20 gefaltete Papier-BIB) und E20-Hosenaufdruck 69 als getrenntes Objekt.
Historische OCR-Regionen und manuell vorgegebene neue Objektregionen getrennt.
Letztere sind keine erfolgreichen OCR-Lesungen. Keine vollständige Zahlenquote.

Vergleich mit vorhandenen Mitteln, ohne neue Modelle/Gewichte/Produktivänderung:

1. Unveränderter TorsoAttributor auf neu ausgeführten bestehenden RT-DETRv2-
   Personendetektionen derselben archivierten Frames, ohne Tracker.
2. Jede Konkurrenz mehrerer Torsohalter als unsicher statt Vordersten wählen.
3. Zusätzlicher Objektbeleg aus bereits gespeicherten Runner-RGB-Vorschlägen
   des größeren Crops: mindestens 50 % der Evidenzregion überdeckt, Score 0,25.
4. Kombination von 2 und 3; keine nachträgliche Parameterwahl.

Die komplette historische Personenmenge ist nicht in den Linda-Fällen
archiviert. Frische Detektionen mit synthetischen Frame-IDs sind deshalb eine
neue Offline-Rekonstruktion, keine behauptete Wiederholung des damaligen
Trackings. Die nächste Detektion zur Referenz-Personenbox wird nur bei IoU
≥0,5 als deren Kandidat verwendet; fehlende Person wird als fehlend geführt,
nicht durch eine erfundene Detektion ersetzt. Die Zuordnungen werden visuell
nachgeprüft. Kennzeichenzahlen haben keinen physischen Personenbesitzer;
Kleidungsdruck kann korrekt zur Person gehören und trotzdem keine BIB sein.
Diese zwei Sicherheiten werden getrennt protokolliert. Sieben alte Nicht-BIB-
Regionen haben keine eigenständige physische Eigentumsannotation und zählen
nicht als bewiesene falsche Personenzuordnung.

Gezählt: richtige/falsche/suspendierte physische Zuordnung, Zurückweisung von
Nicht-BIB-Objekten und Verlust echter Papierflächen. Zusatzkosten der reinen
Regeln separat; Kosten der bestehenden Personenstufe nicht als neue Modell-
verbesserung verkaufen. Kein Static-Text-Verlauf aus unvollständigen Snapshots
künstlich erzeugen: je Probe frischer Attributor, ausdrücklich ohne historischen
Kontext. Auch ein bestandener Objektfilter ist kein Eigentumsbeweis.
