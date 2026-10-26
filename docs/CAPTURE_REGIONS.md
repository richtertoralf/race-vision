# Erfassungsbereiche und Video-Replay

Umsetzung von #48; ersetzt drei feste Einsatzprofile. Zielstellung:
[RECOGNITION_TARGETS.md](RECOGNITION_TARGETS.md). Diese Erweiterung verbessert
nicht automatisch OCR oder die physische Trackidentität (#41–#43).

## Regelvertrag (implementierter Kern)

Konfiguration Version 1 enthält mehrere `areas`. Geometrie ist normiert auf
0..1 (x/Bildbreite, y/Bildhöhe); Personenreferenz ist wie in `scene.py` der
Fußpunkt ihrer Box. Aktive Bereiche sind ODER-verknüpft. Kein aktiver Bereich
bedeutet uneingeschränkte Auswahl. Richtung, Geschwindigkeitsintervall und
Stillstand sind optional; die Passagelinie ist niemals Lesevoraussetzung.

Bildgeschwindigkeit ist Bildhöhen/s: horizontaler Pixelweg wird ebenfalls durch
die Bildhöhe geteilt. Keine km/h oder Perspektivkalibrierung. Defaultfenster
1 s, mindestens drei Beobachtungen über 0,3 s; vorher ist Bewegung unklar und
bleibt zur Erfassung zugelassen. Richtungstoleranz standardmäßig 60 Grad,
Stillstand höchstens 0,02 Bildhöhen/s. Weglänge statt Nettoabstand verhindert,
dass Hin-und-her-Bewegung fälschlich als Stillstand gilt. Unklare Richtung bei
sehr kleiner Nettobewegung verhindert ein willkürliches Richtungsgate.

BibFlow bewertet jede Beobachtung neu. Eindeutige Irrelevanz vermeidet Bild-/
Basisaufträge; `avoided_base` zählt sonst durch CapturePolicy geplante Basisjobs,
nicht spekulative Nachfass-OCR. Alle Personenboxen bleiben für Attribution
vorhanden; unzulässige Empfänger werden erst nach Zuordnung abgewiesen.
Neue Regeln entfernen keine Konkurrenzbox und erleichtern dadurch keine
falsche Zuordnung zur verbleibenden Person.

Lücken über 1 s, rückläufige Zeit oder große Positionssprünge beginnen eine
neue Evidenzphase, verwerfen alte Reserven und wartende Aufträge. Bereits
laufende alte OCR darf anschließend keine neue Phase beschreiben. Diese
konservative Kontinuitätsprüfung kann richtige Evidenz verlieren und erkennt
keinen unauffälligen Identitätstausch eng überlappender Personen. Sie ersetzt
nicht #43. Ohne aktive Auswahl bleibt die bisherige Baseline unverändert.

## Nachweise des ersten Implementierungsschritts

`python -m unittest racevision.test_capture_regions racevision.test_moments
racevision.test_live -q`: 45 Tests bestanden, 2026-10-26. Keine Qualitäts- oder
CPU-Aussage aus diesen Tests. GUI, Liveanbindung und Replay sind beim ersten
Commit noch in Bearbeitung; spätere Abschnitte dokumentieren deren Abnahme.
