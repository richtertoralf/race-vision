# Eignungsprüfung vorhandener Skiaufnahmen für die Erfassungshypothese

**Bewertet am 2026-10-26**, PR [#58](https://github.com/richtertoralf/race-vision/pull/58),
Issues #5/#40/#46. Fragestellung: Können die vorhandenen Belege bereits zeigen,
ob drei zeitlich verteilte Erfassungsmomente/s ausreichend sind?
Keine neue Inferenz, keine Optimierung, keine Messung der OCR-Qualität.

## Vorhandene Erkenntnisse und neue, begrenzte Sichtung

Die [temporale Studie](../../docs/TEMPORAL_BIB_V1.md) untersuchte Skating;
ihre Localizer-Trefferfenster sind keine unabhängigen Lesbarkeitsphasen. Sie
bezeichnet die Doppelstockhypothese ausdrücklich als nicht prüfbar. Der
[Startversuch](../../docs/SKI_START_TEST_V1.md) dokumentiert statische
Präsentation, Quellruckler/Standbilder und Einzelbild-OCR, keine kontinuierliche
Sichtphasenreferenz. Diese Untersuchungen wurden nicht wiederholt.

Gemäß [Vorabplan](PLAN.md) wurden die ersten drei lokalen Startsegmente geprüft:
zwölf Übersichtsmomente bei jeweils +15/45/75/105 s sowie je +45–47 s,
insgesamt sechs Sekunden in 60 Vorschaubildern bei 10 Hz. Alle 299 decodierten
nativen Frames dieser sechs Sekunden sind zusätzlich über framemd5 erfasst.
Die Zeiten beziehen sich auf den Dateianfang; ffprobe-Startzeiten stehen im
[Ergebnismanifest](results.json). Die fps-Vorschaubilder sind zeitlich abgetastete
Übersichten, keine exakten nativen Einzelbildannotationen.

| Quelle | Native Frames in +45–47 s | Verschiedene vollständige Frame-Hashes | Visuelle Einordnung der 10-Hz-Tafel |
|---|---:|---:|---|
| [source_0000](source_0000-45-47.jpg) | 99 | 91 | Sportler in Startaufstellung, Offizieller bewegt sich vor ihm; keine referenzierten wiederkehrenden Doppelstockzyklen. |
| [source_0001](source_0001-45-47.jpg) | 100 | 93 | Startaufstellung, kleine Körper-/Armbewegungen; keine belastbare periodische Lesbarkeitsfolge. |
| [source_0002](source_0002-45-47.jpg) | 100 | 94 | Sportler und Offizieller in Aufstellung; kleine Änderungen, keine ausreichend dokumentierte Doppelstock-Sichtphase. |

Die [Gesamtübersicht](overview.jpg) zeigt verschiedene Sportler in Aufstellung
und teils geneigter Haltung. Zahlen auf TV-Einblendungen wurden nicht als
BIB-Referenz übernommen. **Reviewer ist Codex**, kein menschlich freigegebener
Phasendatensatz. Es wurden weder Nummerntranskripte noch Qualitätsquoten erzeugt.

Die Dateien kündigen 50 fps an. Wiederholte vollständige Hashes sind messbar;
verschiedene Hashes beweisen aber keine neuen Körperhaltungen oder unabhängigen
Sichtgelegenheiten (etwa Hintergrund-/Kompressionsänderungen). Aus diesem
kleinen Ausschnitt wird keine Freeze-Rate des ganzen Videos abgeleitet.
Die früher dokumentierten Quellstörungen bleiben ein zusätzlicher Vorbehalt.

## Ergebnis und Grenze

**Drei Erfassungsmomente/s sind weder als ausreichend noch als unzureichend
belegt.** Die vorhandene temporale Studie und diese bewusst begrenzte Startprobe
liefern keine unabhängige Sichtphasenreferenz für Doppelstockbewegungen. Nicht
alle 139 lokalen Startsegmente wurden neu gesichtet; geeignete weitere Stellen
sind damit nicht ausgeschlossen. Kein pauschales Urteil über alle Skivideos.

Eine vollständige Frequenzbewertung benötigt zunächst verifizierte kontinuierliche
Doppelstocksequenzen, native Sichtbarkeits-/Lesbarkeitsintervalle pro physischer
Person und verschiedene Phasenlagen, kurze Auftritte und mehrere Sportler.
Unter #5/#40 weiterführen, ohne die alte Localizer-Studie als Ground Truth zu
verwenden. Auch höhere/adaptive Erfassung gegen 3 Hz vergleichen, aber nicht
vorab als nötig oder ausreichend festlegen. Im idealisierten Raster beträgt
der Abstand bei 3 Hz 333 ms; kürzere lesbare Fenster können dazwischenliegen.
Das begründet eine Prüfpflicht, keine aus diesen Videos gemessene Fehlerquote.

## Reproduktion und Sicherungsstatus

Aufrufe (lokale Beispielpfade; bestehende Umgebung, nichts installiert):

```bash
/home/tori/race-vision/.venv/bin/python review/capture_target_review_20261026/probe.py \
  /home/tori/race-vision-ski-start-20261006/recordings /tmp/rv-capture-reproduction
```

[probe.py](probe.py) verwendet nur ffmpeg/ffprobe und vorhandenes Pillow.
[results.json](results.json) hält Versionen, Skripthash, Eingabehashes/-größen,
ffprobe und Prüfsummen aller Bild-/Frame-Nachweise fest. Runtime-Codebasis
`85d49869cd818b778c37c0c1937ed95335fcc50f`; Review-Code im selben PR wie dieser
Bericht. Kein Modell, keine produktive Konfiguration oder historische Daten geändert.

Alle drei Eingabegrößen und SHA-256 stimmen mit den bestehenden
[Quellidentitäten](../../artifacts/ski-start-20261006-sources.json) überein.
Die kleinen abgeleiteten Nachweise (rund 1,73 MB), Skript und Bericht werden in
Git gesichert. Native Originalvideos sind **nur lokal nachgewiesen**; #53 bleibt
bestehen. Die kleinen Tafeln erlauben Prüfung dieser Sichturteile, aber keine
vollständige Neuberechnung ohne Originale. Deshalb **teilweise gesichert**,
keine behauptete vollständige Reproduzierbarkeit aus Git allein. Keine großen
Datenübertragungen oder Änderungen/Löschungen an Originaldateien.

Verifikation: erneuter Lauf in separatem `/tmp/rv-capture-reproduction` erzeugte
identisches Ergebnismanifest und identische sieben Bild-/Frame-Dateiprüfsummen.
Quellhashes gegen das alte Manifest geprüft; lokale Dokumentlinks und
`git diff --check` ohne Befund. Keine Laufzeittests der produktiven Pipeline.

**Extern geprüft:** Die elf Dateien dieses Prüfbestands wurden am 2026-10-26
vollständig aus GitHub am Commit `02eeab99791c3f27046fb93bb9f97749e98af43c`
in ein getrenntes Verzeichnis zurückgeladen (1.739.199 Bytes); alle SHA-256
stimmten überein. [Restore-Receipt](github-restore-receipt.json) enthält Pfade,
Größen, Prüfsummen und den fehlgeschlagenen Raw-Transport vor erfolgreicher
JSON/Base64-Wiederholung. Dies sichert die abgeleiteten Belege, nicht die
Originalvideos; deren Sicherungslücke bleibt bestehen.
