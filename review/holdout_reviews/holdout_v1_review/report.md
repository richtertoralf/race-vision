# Holdout-Review holdout_v1_review

Lauf: `review/holdout_runs/holdout_v1` · Einheit: Tracks (keine Personen; Fragmentierung nicht korrigiert)

Anteile: k/n (Anteil; 95-%-Wilson-Intervall). Hochrechnung = Anteil × Schichtgröße, Intervall ohne Endlichkeitskorrektur.

## Datenlage

* Einträge: 124, davon für die Schichten auswertbar (Person, bei Athleten auch BIB): 124
* nicht auswertbar: –
* Größenleiter: 12/97 Bilder in 4/35 Tracks beantwortet

## Schichten

| Quelle | Schicht | N | beurteilt | Athlet | BIB sichtbar | lesbar | Athlet + BIB sichtbar | Tracks gesch. |
|---|---|---:|---:|---|---|---|---|---|
| erdmannsdorf | reference | 287 | 25/25 | 20/25 (80%; 61%–91%) | 17/25 (68%; 48%–83%) | 16/25 (64%; 45%–80%) | 17/25 (68%; 48%–83%) | 195 (139–238) |
| erdmannsdorf | role_blocked | 223 | 25/25 | 3/25 (12%; 4%–30%) | 2/25 (8%; 2%–25%) | 2/25 (8%; 2%–25%) | 2/25 (8%; 2%–25%) | 18 (5–56) |
| erdmannsdorf | lifecycle_blocked | 53 | 12/12 | 1/12 (8%; 1%–35%) | 0/12 (0%; 0%–24%) | 0/12 (0%; 0%–24%) | 0/12 (0%; 0%–24%) | 0 (0–13) |
| erdmannsdorf | geometry_blocked | 302 | 0/0 | – | – | – | – | – |
| erdmannsdorf | provisional_other | 125 | 0/0 | – | – | – | – | – |
| rollski_oederan_kontrollpunkt | reference | 62 | 25/25 | 17/25 (68%; 48%–83%) | 12/25 (48%; 30%–67%) | 7/25 (28%; 14%–48%) | 12/25 (48%; 30%–67%) | 30 (19–41) |
| rollski_oederan_kontrollpunkt | role_blocked | 250 | 25/25 | 12/25 (48%; 30%–67%) | 8/25 (32%; 17%–52%) | 6/25 (24%; 11%–43%) | 8/25 (32%; 17%–52%) | 80 (43–129) |
| rollski_oederan_kontrollpunkt | lifecycle_blocked | 27 | 12/12 | 0/12 (0%; 0%–24%) | 0/12 (0%; 0%–24%) | 0/12 (0%; 0%–24%) | 0/12 (0%; 0%–24%) | 0 (0–7) |
| rollski_oederan_kontrollpunkt | geometry_blocked | 832 | 0/0 | – | – | – | – | – |
| rollski_oederan_kontrollpunkt | provisional_other | 492 | 0/0 | – | – | – | – | – |

## Athleten ohne sichtbare BIB – Gründe

* erdmannsdorf / reference: {'none_worn': 3}
* erdmannsdorf / role_blocked: {'none_worn': 1}
* erdmannsdorf / lifecycle_blocked: {'none_worn': 1}
* rollski_oederan_kontrollpunkt / reference: {'view': 1, 'none_worn': 1, 'occluded': 1}
* rollski_oederan_kontrollpunkt / role_blocked: {'view': 2, 'none_worn': 2}

## Größenleiter (dieselbe Person, BIB im besten Bild sichtbar)

Nur ein Bild je Größenband. Bei Rollski/Skilanglauf wechselt die Sichtbarkeit der BIB innerhalb weniger Bilder (Arme, Stöcke, Drehung); ein einzelnes Bild misst dann den Moment, nicht die Größe. Keine Größenkurve – siehe docs/HOLDOUT_V1.md.

| Quelle | Pixelhöhe | Tracks | lesbar | sichtbar |
|---|---|---:|---|---|
| erdmannsdorf | <100 px | 1 | 2/2 (100%; 34%–100%) | 2/2 (100%; 34%–100%) |
| erdmannsdorf | 100-130 px | 1 | 1/1 (100%; 21%–100%) | 1/1 (100%; 21%–100%) |
| rollski_oederan_kontrollpunkt | 100-130 px | 3 | 0/4 (0%; 0%–49%) | 4/4 (100%; 51%–100%) |
| rollski_oederan_kontrollpunkt | 130-160 px | 2 | 1/2 (50%; 9%–91%) | 1/2 (50%; 9%–91%) |
| rollski_oederan_kontrollpunkt | 160-200 px | 3 | 1/3 (33%; 6%–79%) | 3/3 (100%; 44%–100%) |
