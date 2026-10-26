# Verbindliche Sicherung von Untersuchungen und Experimenten

Diese Richtlinie gilt für Entwicklungs-, Analyse- und Experimentierarbeiten,
einschließlich GitHub-Issues und Pull Requests. Sie ergänzt die technischen
Ablage-/Prüfverfahren in [DEVELOPMENT.md](DEVELOPMENT.md); Auswertungs- und
Splitregeln bleiben in [BIB_EVALUATION.md](BIB_EVALUATION.md).

## Vor Beginn und bei Abschluss

1. Zuerst [Untersuchungsregister](ENTWICKLUNGSSTAND.md#untersuchungsregister),
   zuständigen Bericht, vorhandene Artefakte sowie relevante Issues/PRs lesen.
   Unveränderte Untersuchungen nur mit konkretem Anlass wiederholen.
2. Fragestellung, Eingaben, Auswahl/Splits, Konfiguration und Vergleich vor
   der Auswertung festhalten. Änderungen am Versuchsplan datiert ergänzen.
3. Beim Abschluss auch fehlgeschlagene, abgebrochene und verworfene Versuche
   sichern: Ergebnisse, Gegenbefunde, Grenzen und Entscheidung bleiben erhalten.
   Ein Versuch ohne gesicherte Reproduktionsgrundlage wird als teilweise
   gesichert gekennzeichnet, nicht als vollständig abgeschlossen ausgegeben.

## Mindestnachweis pro Untersuchung

Ein kurzer Bericht oder vorhandener Manifeststand nennt:

- Ziel, Datum und Status: geplant, laufend, bewertet oder abgebrochen;
- exakte Codeversion; relevante uncommittete Änderungen als Snapshot/Hash;
- Programme/Aufrufe, Konfiguration, Modelle/Gewichtshashes und erforderliche
  Paketversionen; fehlende Voraussetzungen ausdrücklich als Lücke;
- Eingabedaten mit Herkunft, unveränderlicher Identität/Hash und Ablageort;
  Annotationen mit Reviewer-Herkunft, Umfang, Unsicherheit und Split;
- Roh-/Auswertungsdaten, Messergebnisse und Tests einschließlich Fehlschlägen;
- Reproduktions-/Wiederherstellungsweg sowie Bericht-, Issue- und PR-Verweise.

Keine neue Datenbank oder Verwaltungsplattform: vorhandene Berichte, Git,
Git LFS und einfache Manifeste genügen. Relevante Originaldaten und Messwerte
bleiben unverändert; menschliche Urteile und Ableitungen werden getrennt
versioniert. Eine Korrektur ergänzt ihre Herkunft und ersetzt keine alten Bytes.

## Dauerhafte Ablage und geprüfte Sicherung

- Kleine Berichte, Konfigurationen, Urteile, Ergebnisse und Manifeste in Git;
  umfangreiche Lauf-/Bilddaten als unveränderliche LFS-Archive mit Datei- und
  Archivprüfsummen. Vorhandenes Werkzeug: `review/archive_artifacts.py`.
- Ein Hash, lokales Archiv, zweiter Ordner derselben SSD oder LFS-Zeiger ist
  kein Nachweis einer unabhängigen Nutzdatenkopie. Externe Originalvideos
  bleiben eigene Voraussetzungen, auch wenn ein Rohdatenarchiv existiert.
- Nach einer Sicherung aus der externen Quelle in einen getrennten Zielordner
  zurückladen, Größe und SHA-256 prüfen und benötigte Archivmitglieder prüfen.
  Datum, Quelle, Umfang und tatsächliche Prüfung als Receipt erhalten.
  Objektmetadaten/Range-Probe, lokaler Hash und vollständiger externer Restore
  sind unterschiedliche Nachweisstufen; historische Prüfungen datiert lassen.
- Große Übertragungen, Umstrukturierungen und Löschungen nur im beauftragten
  Umfang ausführen. Nicht geprüfte oder nur lokale Daten als solche ausweisen;
  fehlende Aufnahmeanteile können durch Archivierung nicht nacherzeugt werden.

## GitHub, Register und Produktivgrenze

Bewertete Erkenntnisse und erforderliche Reproduktionsgrundlagen nach
Möglichkeit nach `main` übernehmen, ohne experimentelle Verfahren produktiv
zu aktivieren. Dafür sind reine Berichts-/Daten-/Quellcode-Snapshots oder
isolierte Review-Werkzeuge möglich. Offene PRs und Branches mit exakten
Commits verlinken und klar von `main` unterscheiden.

Keine Entwicklungsbranches löschen, bevor ihre relevanten Berichte, Daten
und Reproduktionsgrundlagen dauerhaft erhalten sind. Auch bei Nichtübernahme
einer Implementierung bleiben die Erkenntnisse zugänglich. Bei jedem
bewerteten Versuch das bestehende Untersuchungsregister aktualisieren;
keinen konkurrierenden zweiten Gesamtkatalog anlegen. Sicherung ist keine
Freigabe der Erkennungsqualität und kein Deployment.
