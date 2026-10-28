# Monitor und Linda-Ergebnisse: Abschluss 28.10.2026

## Übernommener Entwicklungsstand

Die bisher getrennten Ansichten sind in `/monitor` zusammengeführt. `/capture`
und seine alten Assets sind vollständig entfernt, auch als Weiterleitung.
Interne Capture-APIs bleiben erhalten. Gemeinsame Quellenwahl, Start/Pause/
Fortsetzung, Polygon-/Richtungskonfiguration, automatische Personen-/BIB-Overlays,
BIB-Filter, Diagnose und optionaler A/B-Vergleich sind implementiert. Testdaten
bleiben von Produktiv-Consumern getrennt; Fortsetzung beginnt eine neue
Evidenzphase. Kein produktiver Dienst oder dessen Konfiguration wurde umgestellt.

PR #58 wurde als `2af973f19b867fa01970c645c6479ee8157b76b3` gemergt.
PR #62 enthält die Umsetzung und baut jetzt auf `main` auf. Die endgültigen
Merge-/Codeversionen und Linda-Befunde werden nach Konsolidierung ergänzt.
Ältere Experimente #36/#50/#57 bleiben unverändert erhalten; keine Voraussetzung
für diese GUI-Übernahme.

## Regression und Sicherung

Vollsuite: **371 Tests, 370 bestanden**, ein bereits bekannter Rechte-Fixture-
Fehler. Der positive Konfigurationsprüftest gab dem vorhandenen Dienstkonto
keinen Zugriff auf sein temporäres Verzeichnis. Ausschließlich dieses
Testverzeichnis wurde im Fixture korrigiert; danach **13 betroffene Tests
bestanden**. Kein Fehler in der produktiven Rechteprüfung kaschiert.
Die Vollsuite enthält Browser-/Replay-/RTSP-Wiederverbindungsprüfungen.

Vorhandene GUI-Nachweise: sechs BIB-Filterkombinationen, Statuskorrekturen,
zeitliche Relevanz, Identitätsreset und 16 Layoutkombinationen aus vier Zuständen,
zwei Quellarten und zwei Desktopauflösungen. Details und Fehlversuche bleiben
in den [Abschlussnachweisen](../review/consolidation_linda/20261028/README.md).
Die früheren Untersuchungen wurden unverändert als
`artifacts/gui-consolidation-20261028.tar.zst` mit Dateiprüfsummen gesichert.
Keine Linda-Originalvideos und kein temporärer privater TLS-Testschlüssel darin.

## Linda-Bewertung

Gemäß korrigiertem Auftrag ausschließlich vorhandene, vorrangig manuell
geprüfte Streckenkamera-Ergebnisse bewerten. Keine neue Referenzinferenz und
keine umfangreiche Testkampagne. Quantitative A/B-Aussagen nur für tatsächlich
vergleichbare Quellen, Zeiträume und Parameter; fehlende Belege bleiben offen.
Auswertung und Empfehlung folgen nach der Codekonsolidierung.
