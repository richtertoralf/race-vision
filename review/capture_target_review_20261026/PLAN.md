# Skimaterial: Eignungsprüfung für das korrigierte Zielbild

Vorabplan, 2026-10-26, PR #58 / Issues #5, #40, #46. Keine Inferenz,
keine Frequenzoptimierung und keine Änderung historischer Versuche.
Codebasis: 85d49869cd818b778c37c0c1937ed95335fcc50f; Review-Code in diesem PR.

Auswahl vor Sichtung: erste drei vorhandene, abgeschlossene Ski-Start-Segmente
`source_0000.mkv` bis `source_0002.mkv` aus den archivierten Quellidentitäten.
Je Segment Übersicht bei 15/45/75/105 s relativ zum Dateianfang;
zusätzlich 45–47 s mit allen nativen Bildprüfsummen und 10-Hz-Sichtübersicht.
Die Auswahl dient ausschließlich der Prüfung, ob dieses vorhandene Material
eine belastbare Aussage zur Hypothese drei Erfassungsmomente/s erlaubt.
Sie ist weder unabhängig von früheren Startversuchen noch repräsentativ für Ski.

Prüfen: Start-/Stand-/Bewegungssituation, Wiederholungsbilder, belegbare
Doppelstockzyklen und Verfügbarkeit menschlicher Sichtphasenreferenz.
Kein OCR- oder Detektorresultat ist Ground Truth. Sichturteil hier durch Codex,
kein menschlich freigegebener Sichtphasen-Datensatz. BIB-Zahlen nicht aus
TV-Einblendungen ableiten. 10-Hz-Tafeln sind keine Annotation aller nativen Frames.

Erhalten: Skript, Quellen-/Ausgabesha256, ffprobe, native framemd5,
kleine Übersichtsbilder und Bewertung in Git. Originalvideos nur lokal;
keine zusätzliche große Datenübertragung. Fehlende vollständige externe
Originalsicherung bleibt #53. Wiederherstellung der kleinen Nachweise aus Git
ermöglicht Nachprüfung der Sichtübersichten, ersetzt nicht native Videos.
