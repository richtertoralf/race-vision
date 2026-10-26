# Universelle Erfassungsbereiche – laufendes Arbeitsprotokoll

## Aktueller Status

- Letzte Aktualisierung: 2026-10-26 17:36 UTC
- Aktueller Arbeitsschritt: **In Bearbeitung** – Bestandsaufnahme und GitHub-Aufteilung.
- Fertiggestellte Funktionen: Noch keine neue Funktion implementiert.
- Offene Aufgaben: Persistenter Polygon-/Pfeil-/Linieneditor; Bewegungsbewertung; OCR-Auswahl; GUI-Replay mit tatsächlicher Inferenz und A/B-Vergleich; Regressionen und Browserprüfung.
- Bekannte Probleme: PR #58 mit korrigierter Zielstellung ist noch offen. Originalvideos teilweise nur lokal gesichert (#53). Keine unabhängigen Qualitätsreferenzen für alle geplanten Szenarien.
- Nächster Schritt: Wenige Teilissues veröffentlichen; Geometrie-/Bewegungsvertrag und Integration in BibFlow implementieren.

## Chronologisches Arbeitsprotokoll

### 2026-10-26 17:36 UTC – In Bearbeitung: Ausgangsstand und laufende Transparenz

Auftrag: universelle Erfassungsbereiche ersetzen die drei festen Profile aus #48.
Dies ist eine Implementierung mit GUI und Video-Replay, keine Konzeptstudie.
Dieses Protokoll wird während der Arbeit bei Teilschritten, Entscheidungen,
Fehlern und Testergebnissen aktualisiert, nicht nur vor Commits. Zwischenstände
werden regelmäßig veröffentlicht; frühere Einträge bleiben erhalten.

Geprüft: `live_api.py` (Standardbibliothek-HTTP, bisher lesende API),
`scene.py` (Polygone, Fußpunkt, Linienquerung), `TrackingPipeline`/ByteTrack,
`CapturePolicy`, `MomentStore`, `Scheduler`, `BibFlow`, `FrameReader` und
`LiveService`. Vorhandene Komponenten bleiben Grundlage. Live und Replay dürfen
nicht gleichzeitig zwei Videoströme in derselben Instanz verarbeiten.

Arbeitsbasis: Branch `feat/capture-regions-replay` auf `1851575` (PR #58).
Ein Implementierungs-PR wird zunächst auf dessen Branch aufgebaut; keine
ungeprüfte Übernahme/Änderung der produktiven Installation.

Tests: Noch keine Implementierungstests ausgeführt. Bestandsaufnahme ist kein
Funktionsnachweis. Beim Worktree-Anlegen startete unerwünschtes LFS-Smudge;
der Vorgang wurde abgebrochen und der neue Worktree mit
`GIT_LFS_SKIP_SMUDGE=1` angelegt. Keine Originaldaten gelöscht. Der zunächst
versuchte Zugriff auf den automatisch entfernten Worktree schlug fehl; die
Neuanlage war erfolgreich. Keine vollständige Archivwiederherstellung nötig.

## Verworfene oder zurückgestellte Ansätze

### 2026-10-26 17:36 UTC – Verworfen: drei feste Einsatzprofile

Betreiberentscheidung: räumliche Bereiche mit optionalen Bewegungsbedingungen
statt getrennter Vorstart-/Start-/Streckenlogik. Historischer Issue-Text bleibt
in #48 erhalten. Keine drei Modelle oder parallelen Verarbeitungspipelines.

### 2026-10-26 17:36 UTC – Zurückgestellt: Ski-Frequenzoptimierung

Keine Voraussetzung für diese Umsetzung. Bestehende korrigierte Zielstellung
und deren Grenzen gelten; keine neue Erkennungsqualität behaupten.

## Offene technische Fragen und Risiken

- Bildbewegung ist perspektivabhängig: normierte Bildstrecke/s, keine km/h.
- Kurze/unsichere Historie muss Chancen behalten; eindeutige Irrelevanz darf
  OCR vermeiden. Regeln werden je Beobachtung neu bewertet.
- Numerische Track-ID allein garantiert keine physische Identität. Keine
  neue Evidenzübertragung bei Wechseln; bestehende #43-Grenzen offen ausweisen.
- Replay muss dieselben Komponenten nutzen, Ergebnisse/Configs unveränderlich
  speichern und Referenz-/Konfigurationsläufe fair vergleichen.
- Fachliche Wettkampfvergleiche erfolgen nach manueller Videoauswahl in der GUI.

## GitHub-Referenzen

- Übergeordnet: https://github.com/richtertoralf/race-vision/issues/48
- Zielstellung/Basis: https://github.com/richtertoralf/race-vision/pull/58
- Teilissues und Implementierungs-PR: werden im nächsten Eintrag ergänzt.
