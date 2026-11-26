# Arbeitsregeln für Coding-Agenten

Diese Datei ist die einzige allgemeine Arbeitsanweisung für Coding-Agenten in
diesem Repository. Sie beschreibt, wie hier gearbeitet wird – nicht, wie
Race Vision technisch funktioniert. Fachliche und technische Regeln stehen an
ihrem primären Ort und werden hier nicht wiederholt.

## Projekt und Navigation

Race Vision analysiert Sportvideos: Personen, Tracks, Rollen und
BIB-Kandidaten, als Grundlage für spätere zeitgestempelte
Startnummernbeobachtungen. Einstieg und aktueller Stand stehen in
[README.md](README.md).

[docs/INDEX.md](docs/INDEX.md) nennt für jedes Thema den primären Ort. Für eine
Änderung zählen die Dokumente des betroffenen Bereichs, nicht alle. Häufige
Einstiege:

| Bereich | Dokument |
|---|---|
| Aktueller Entwicklungsstand, Linda-Befunde und nächste Aufgaben | [docs/ENTWICKLUNGSSTAND.md](docs/ENTWICKLUNGSSTAND.md#weiterarbeit-nach-der-linda-abnahme) |
| Verbindliche fachliche Ziele und messbare Abnahme der BIB-Erkennung | [docs/RECOGNITION_TARGETS.md](docs/RECOGNITION_TARGETS.md) |
| Verarbeitungsstufen, Datenverträge, Zeit und Identität | [docs/PIPELINE.md](docs/PIPELINE.md) |
| Track Lifecycle | [docs/TRACK_LIFECYCLE.md](docs/TRACK_LIFECYCLE.md) |
| M3 BIB-Kandidaten | [docs/BIB_CANDIDATES.md](docs/BIB_CANDIDATES.md) |
| BIB-Box-Annotation, Datensatz, Split, COCO | [docs/BIB_DATASET.md](docs/BIB_DATASET.md) |
| BIB-Localizer: Training und Evaluation | [docs/BIB_LOCALIZATION.md](docs/BIB_LOCALIZATION.md) |
| BIB-Architektur: Extraktion, Zuordnung, Track-Evidenz, Momente, Scheduler | [docs/BIB_EVIDENCE.md](docs/BIB_EVIDENCE.md) |
| Livebetrieb, REST-API, Installation | [docs/LIVE.md](docs/LIVE.md), [docs/API.md](docs/API.md), [docs/INSTALLATION.md](docs/INSTALLATION.md) |
| Neuer Linux-Rechner: Clone, Installation, Test-/Dienststart; Daten und Git LFS | [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md#neuer-linux-entwicklungsrechner-konkreter-einstieg) |
| Review-Anwendung | [review/README.md](review/README.md) |
| Modelle und Lizenzen | [THIRD_PARTY.md](THIRD_PARTY.md) |

Maßgeblich für tatsächlich implementiertes Verhalten sind Code, Tests und
Konfiguration. Widerspricht ein Dokument dem Code, das melden und das
zuständige Dokument korrigieren.

## Arbeitsweise

- Die kleinste robuste Lösung bevorzugen, die den konkreten Bedarf erfüllt.
- Neue Komponenten, Dienste, Frameworks, Abstraktionsschichten oder
  Abhängigkeiten nur einführen, wenn ein konkreter Nutzen sie rechtfertigt.
- Betriebs-, Wartungs- und Fehlersuchaufwand gehören zu den technischen Kosten.
  Das Projekt muss für ein kleines beziehungsweise Einmann-Team nachvollziehbar
  und wartbar bleiben.
- Nicht vorsorglich für hypothetische Anforderungen oder Skalierung bauen.
- Vor einer Änderung den betroffenen Code, die zuständige Dokumentation und die
  vorhandenen Tests lesen.
- Den tatsächlichen Stand prüfen, statt ihn aus älteren Dokumenten oder
  Annahmen abzuleiten.
- Bestehende Konzepte und Begriffe weiterverwenden.
- Änderungen klein, zusammenhängend und einzeln prüfbar halten.
- Keine unbeauftragten Refactorings, keine Nebenbaustellen mit umbauen.
- Erkannte Folgeaufgaben benennen, statt sie nebenbei umzusetzen.
- Klaren Code vor cleverer oder unnötig abstrakter Lösung.
- Im bestehenden Checkout arbeiten; für parallele Arbeit nur temporäre
  Git-Worktrees, die nach Integration oder Sicherung wieder entfernt werden.
  Keine zusätzlichen Klone oder Experimentverzeichnisse anlegen. Lokale
  Ablage von Code, Daten und Entwicklungsinstanz:
  [DEVELOPMENT.md](docs/DEVELOPMENT.md#lokaler-entwicklungsrechner-arbeitskopien-daten-und-dienst).

## Sicherung von Untersuchungen und Experimenten

Bei allen Entwicklungs-, Analyse- und Experimentierarbeiten sind die
verbindlichen Regeln in [docs/EXPERIMENT_POLICY.md](docs/EXPERIMENT_POLICY.md)
zu beachten. Das gilt auch für GitHub-Issues und Pull Requests.
Frühere Ergebnisse, Fehlversuche, Testdaten und Erkenntnisse müssen erhalten
bleiben. Vor neuen Untersuchungen den dokumentierten Stand prüfen;
abgeschlossene Experimente mit Code, Konfiguration und referenzierten Daten
nachvollziehbar sichern, ohne unfertige Verfahren produktiv zu aktivieren.

## Auftragsgrenze

Ohne ausdrücklichen Auftrag nicht:

- Branch wechseln, committen, pushen, mergen, releasen oder deployen,
- externe Systeme ändern (etwa GitHub-Issues, Releases),
- Systemdienste verändern oder `sudo` verwenden,
- Dateien außerhalb des Repositorys verändern,
- zusätzliche Abhängigkeiten installieren.

Ausdrücklich beauftragte Aufgaben dürfen diese Schritte enthalten. Bestehende
Benutzeränderungen und nicht zum Auftrag gehörende Dateien im Arbeitsbaum
nicht überschreiben oder mit einchecken.

## Gemeinsame Regeln

Gemeinsam beschlossene Regeln (vollständig in richter-production-architecture,
ADR-001 bis ADR-007). **Heute** beschreibt den vorhandenen Stand, **Ziel**
eine beschlossene, noch offene Umsetzung mit Issue. Ein Ziel ist kein
Auftrag, es nebenbei oder im Vorgriff umzusetzen.

- Verwaltung heute: `race-vision --help | --version | --status | --upgrade
  [--source] | --uninstall [--purge [--yes]] | check`. Ziel: `--check` als
  Schreibweise neben `check`, ungültige Konfiguration mit Exit 2 (#37).
- MediaMTX: race-vision empfängt Streams (RTSP) und darf über die
  vorgesehenen Protokolle einen eigenen Strom veröffentlichen. MediaMTX zu
  verwalten oder `mediamtx.yml` zu ändern gehört nicht zu seinen Aufgaben.
- Datenanbieter: race-vision behält seine API; Konsumenten lesen sie direkt.
  Startnummer, Zeitbezug und Unsicherheit gelten nach `docs/API.md`;
  nichts erfinden. Die Daten sind heute flüchtig (#104).
- Releases: Bei einem beauftragten Release erhält der `main`-Commit einen
  unveränderlichen Tag `vX.Y.Z` und ein GitHub Release; nicht jeder Commit ist
  ein Release. Versionsquelle und Badge ändern sich im selben Commit.
  `--upgrade` darf weiterhin neue Commits des vorgesehenen Branches
  übernehmen; `--version` nennt Version und Commit.
- Oberfläche `/monitor`: Ziel sind Token-Datei und Umschalter Hell/Dunkel
  (#107).
- Zugang heute: keine Anmeldung. Ziel: Anmeldung für die Oberfläche, Schutz
  der schreibenden API nach Risikobewertung. Konten nach dem Standard
  „Lokale Benutzerkonten“; keine Sitzungs-, Rollen- oder Kopplungsverfahren
  auf Vorrat.
- Ausgabe, Ziel: Unveränderte Eingangsdaten und wiederholte Zustandsmeldungen
  unterbrechen keine laufende Grafik oder Anzeige und bauen sie nicht neu auf.
  Vorgesehene Wechsel, Zeitsteuerungen und die Wiederherstellung nach einer
  Unterbrechung bleiben zulässig; ein Regressionstest sichert das.
- Einfachheit: die kleinste robuste Lösung, nichts auf Vorrat. Keine zweite
  Implementierung derselben Funktion und kein Sonderweg je Sportart, Marke
  oder Quelle, wo ein allgemeiner Mechanismus reicht. Vor einer größeren
  Erweiterung früh und produktübergreifend klären: fachliches Ziel,
  wiederverwendbare Mechanismen, einfachere Lösung, unvermeidbare
  Komplexität, was dadurch entfallen kann.
- Prüfen: Vorhandene Simulatoren, Originaldaten und Testinfrastrukturen
  sind aktiv und vorrangig zu nutzen, für Module, Adapter, automatische und
  zeitliche Abläufe, Zustandswechsel und Zusammenspiel. Weitere
  Wettkampfdaten erst anfordern, wenn eine konkrete Prüfsituation nicht
  abgedeckt ist; nicht auf einen Feldtest warten, wo Simulation reicht.
  Erweiterungen vorhandener Simulatoren aufgrund konkret nachgewiesener
  Testlücken sind zulässig. Neue eigenständige Simulatoren oder parallele
  Testinfrastrukturen benötigen einen konkret begründeten Bedarf. Eine
  Simulation belegt Verhalten, kein Quellformat: Was keine Quelle belegt
  liefert, bleibt unbekannt.
- Python: Unterstützt werden Ubuntu 24.04 LTS mit Python 3.12 und Ubuntu 26.04
  LTS mit Python 3.14; andere Versionen werden nicht eigens unterstützt oder
  getestet. Nichts verwenden, was erst nach 3.12 eingeführt wurde, außer
  ausdrücklich begründet. Bewährte, einfache Lösungen, möglichst wenige
  Abhängigkeiten, keine experimentellen Frameworks. Die Funktion wird für
  beide Zielplattformen nachgewiesen, vorzugsweise auf eigener Infrastruktur;
  GitHub Actions ist keine Pflicht, keine weiteren Versionsmatrizen, keine
  Mehrfachläufe nur wegen verschiedener GitHub-Ereignisse. Installer und
  Upgrader prüfen die Python-Kompatibilität und verwalten die venv; die
  System-Python-Version ersetzen sie nicht. Gilt für jede Änderung;
  Bestehendes wird nicht allein deswegen umgebaut. Heute abweichend: keine
  (Installation auf Ubuntu 26.04.1 mit Python 3.14.4 in `docs/INSTALLATION.md`
  belegt).
- Tests heute: die Testbefehle aus `docs/DEVELOPMENT.md`. Der Prüfbefehl läuft
  vor dem Merge vollständig lokal; das Ergebnis steht im PR. Ein Nachweis für
  Ubuntu 26.04 mit Python 3.14 erfolgt vor Release und Feldeinsatz.

## Dokumentationsregel

Dokumentation ist Teil jeder Änderung und beschreibt den Stand des Branches,
auf dem sie liegt.

- Projektdokumentation ist deutsch: README.md, AGENTS.md, `docs/*.md`,
  `review/README.md`. Etablierte Fachbegriffe (BIB, Track, Ground Truth, COCO,
  RT-DETRv2, ByteTrack, JSONL …) bleiben unverändert.
- Source Code ist englisch: Namen, Kommentare, Docstrings, Log- und
  Fehlermeldungen, Testnamen und -beschreibungen in neu geschriebenen oder
  ohnehin geänderten Codebereichen. Bestehender Code wird nicht allein zur
  Sprachbereinigung umgeschrieben. Sichtbare UI-Texte sind Produkttexte und
  davon getrennt zu betrachten.
- Jedes Thema hat einen primären Ort nach [docs/INDEX.md](docs/INDEX.md).
  Andere Dokumente ordnen kurz ein und verlinken dorthin, statt Inhalte zu
  wiederholen. Einen Inhalt erst durch einen Verweis ersetzen, wenn er am
  Zielort vollständig dokumentiert ist. Überholte Aussagen ersetzen oder
  entfernen; gültige Informationen nicht ohne fachlichen Grund entfernen.
- Ist-Stand und Zielbild klar trennen: „implementiert“, „vorbereitet“,
  „Zielbild“, „bewusst nicht Bestandteil“. Nicht Implementiertes nicht wie
  vorhandene Funktion beschreiben.
- **Vor jedem Commit:** betroffene Dokumentation im selben Commit nachführen.
  Ist keine betroffen, entsteht keine künstliche Änderung.
- **Vor jedem Merge:** Umsetzung gegen die betroffene Dokumentation und die
  geltenden Regeln prüfen; Folgen für andere Repositories und gemeinsame
  Schnittstellen nennen; Roadmap (`docs/PRIORITAETEN.md`) und Aufgabenstatus
  auf den tatsächlichen Stand bringen.
- **Vor jedem Release:** Installation, Konfiguration, Schnittstellen,
  Bedienung und bekannte Einschränkungen gegen den Release-Stand abgleichen.
  Nichts Erledigtes steht als offen, nichts Ungeprüftes als abgenommen. Der
  Release-PR nennt, was fachlich hinzukam, und den Umfang seit dem letzten
  Release (`git diff --shortstat <letzter Tag>..HEAD`).
- Lokale Entwicklungsdetails (Rechneradressen, persönliche Pfade) nur als
  gekennzeichnete Beispiele, nie als Produkteigenschaft.
- AGENTS.md enthält keine Kopie der Architektur und keine Komponenten-,
  Port-, API- oder Datenfeldlisten, die fachlich dokumentiert sind.
- `CLAUDE.md` verweist ausschließlich auf diese Datei. Keine weiteren
  agentenspezifischen Regelwerke, Skill- oder Instruktionsverzeichnisse.

## README

Die README ist die Einstiegsseite für Anwender, Interessenten und Mitwirkende;
Vertiefendes steht in `docs/`.

- Nutzen vor technischen Details. Gliederung und Überschriften passend zum
  Produkt wählen.
- Nur tatsächlich vorhandene Funktionen und Befehle als verfügbar
  beschreiben; Erprobtes und Geplantes getrennt kennzeichnen.
- Einen Entwicklungsstatus nur nennen, wenn er nachvollziehbar belegt ist:
  **Konzept** (keine nutzbare Implementierung), **In Entwicklung**
  (begonnen, eventuell noch nicht installierbar; nennen, was funktioniert und
  wie man es ausprobiert), **Im Praxistest** (bei mindestens einem realen
  Einsatz betreut erprobt, datierter Beleg in `docs/`), **Im Einsatz**
  (wiederholt produktiv genutzt, Beleg in `docs/`), **Archiviert**. Fehlen
  Belege, die Aussage weglassen; Installations- und Upgradeprüfungen belegen
  keinen Praxiseinsatz.
- Nur verifizierte Informationen aufnehmen: Aussagen zuerst an Code und
  Dokumentation prüfen; was sich nicht bestätigen lässt, weglassen. Fehlende
  Dokumentation ist kein Beleg für eine fehlende Funktion.
- Einschränkungen nur nennen, wenn sie nachgewiesen und für Anwender relevant
  sind; keine vermuteten Risiken, vorsorglichen Warnhinweise oder künstlich
  offenen Fragen. Lieber kürzer und sachlich richtig als ausführlich mit
  Annahmen.
- Bei Änderungen an Funktionen, Installation, Bedienung, Verwaltungsbefehlen
  oder Entwicklungsstand auch die README auf nötige Anpassungen prüfen.
- Alles Notwendige steht in diesem Repository; andere Repositories nur
  ergänzend verlinken.
- Bestehende Informationen nicht ohne fachlichen Grund entfernen, sondern bei
  Bedarf nach `docs/` verschieben.
- Der Leitgedanke von RICHTER.PROJECTS, „Möglichkeiten schaffen.“, ist
  erkennbar, in eigenen Worten passend zum Produkt.
- Natürliches, sachliches Deutsch ohne Werbe- und Füllformeln; vorhandene
  Bilder und Beispiele erhalten.

Gemeinsamer Qualitätsmaßstab ist der README-Standard in
`richter-production-architecture` (`docs/standards/readme.md`). Die Regeln
hier gelten unabhängig davon vollständig.

## Verifikation und Abschluss

- Die zur Änderung passenden Tests ausführen; die vorhandenen Wege stehen in
  [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
- Diff und Repository-Status vor Abschluss prüfen (`git diff --check`).
- Wahrheitsgemäß berichten: tatsächlich ausgeführte und nicht ausgeführte
  Prüfungen, relevante Fehlermeldungen, ausgelassene Schritte mit Begründung
  und verbleibende Risiken.
- Relevante technische Entscheidungen im bestehenden Abschlussbericht in
  insgesamt 2–6 Sätzen erläutern. Die gewählte Lösung begründen und nur
  tatsächlich geprüfte Alternativen samt Verwerfungsgrund erwähnen. Einen
  konkreten Zielkonflikt, ein technisches Konzept oder eine wesentliche
  Unsicherheit bei Bedarf kurz benennen. Bei Routineänderungen entfällt der
  Zusatz.
