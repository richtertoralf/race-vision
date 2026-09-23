# Temporale BIB-Studie v1 – Auswertung

Treffer: box score >= 0.1 with centre in torso zone x(0.2, 0.8) y(0.15, 0.7) of the crop. Einheit: tracks of the holdout_v1_review sample; relevant = athlete with at least visible BIB.

## Strategien (Schicht A)

| Quelle | Gruppe | Strategie | Tracks mit Treffer | Versuche/Track | Median s bis 1. Treffer |
|---|---|---|---|---:|---:|
| erdmannsdorf | relevant | spread4 | 18/19 (95%; 75%–99%) | 4.0 | 0.0 |
| erdmannsdorf | relevant | rate_1hz | 19/19 (100%; 83%–100%) | 7.8 | 0.0 |
| erdmannsdorf | relevant | rate_2hz | 19/19 (100%; 83%–100%) | 15.1 | 0.0 |
| erdmannsdorf | relevant | rate_5hz | 19/19 (100%; 83%–100%) | 36.2 | 0.0 |
| erdmannsdorf | relevant | all_10hz | 19/19 (100%; 83%–100%) | 69.7 | 0.0 |
| erdmannsdorf | relevant | quality4 | 17/19 (89%; 69%–97%) | 4.0 | 5.0 |
| erdmannsdorf | relevant | quality8 | 18/19 (95%; 75%–99%) | 8.0 | 4.8 |
| erdmannsdorf | relevant | m3_actual | 17/17 (100%; 82%–100%) | 4.0 | – |
| erdmannsdorf | nicht relevant | spread4 | 12/43 (28%; 17%–43%) | 3.5 | 0.0 |
| erdmannsdorf | nicht relevant | rate_1hz | 10/43 (23%; 13%–38%) | 3.7 | 0.0 |
| erdmannsdorf | nicht relevant | rate_2hz | 12/43 (28%; 17%–43%) | 6.7 | 0.2 |
| erdmannsdorf | nicht relevant | rate_5hz | 16/43 (37%; 24%–52%) | 15.3 | 0.4 |
| erdmannsdorf | nicht relevant | all_10hz | 18/43 (42%; 28%–57%) | 29.3 | 0.3 |
| erdmannsdorf | nicht relevant | quality4 | 13/43 (30%; 19%–45%) | 3.5 | 0.4 |
| erdmannsdorf | nicht relevant | quality8 | 14/43 (33%; 20%–47%) | 5.7 | 0.3 |
| erdmannsdorf | nicht relevant | m3_actual | 3/8 (38%; 14%–69%) | 4.0 | – |
| rollski_oederan_kontrollpunkt | relevant | spread4 | 15/20 (75%; 53%–89%) | 3.9 | 0.0 |
| rollski_oederan_kontrollpunkt | relevant | rate_1hz | 13/20 (65%; 43%–82%) | 3.3 | 0.0 |
| rollski_oederan_kontrollpunkt | relevant | rate_2hz | 14/20 (70%; 48%–85%) | 5.8 | 0.0 |
| rollski_oederan_kontrollpunkt | relevant | rate_5hz | 15/20 (75%; 53%–89%) | 12.4 | 0.0 |
| rollski_oederan_kontrollpunkt | relevant | all_10hz | 15/20 (75%; 53%–89%) | 23.0 | 0.0 |
| rollski_oederan_kontrollpunkt | relevant | quality4 | 12/20 (60%; 39%–78%) | 3.9 | 0.8 |
| rollski_oederan_kontrollpunkt | relevant | quality8 | 15/20 (75%; 53%–89%) | 7.2 | 0.3 |
| rollski_oederan_kontrollpunkt | relevant | m3_actual | 10/12 (83%; 55%–95%) | 3.9 | – |
| rollski_oederan_kontrollpunkt | nicht relevant | spread4 | 11/42 (26%; 15%–41%) | 3.5 | 0.0 |
| rollski_oederan_kontrollpunkt | nicht relevant | rate_1hz | 10/42 (24%; 13%–39%) | 8.0 | 0.0 |
| rollski_oederan_kontrollpunkt | nicht relevant | rate_2hz | 14/42 (33%; 21%–48%) | 14.5 | 0.2 |
| rollski_oederan_kontrollpunkt | nicht relevant | rate_5hz | 15/42 (36%; 23%–51%) | 33.9 | 0.2 |
| rollski_oederan_kontrollpunkt | nicht relevant | all_10hz | 19/42 (45%; 31%–60%) | 65.3 | 0.5 |
| rollski_oederan_kontrollpunkt | nicht relevant | quality4 | 7/42 (17%; 8%–31%) | 3.5 | 0.7 |
| rollski_oederan_kontrollpunkt | nicht relevant | quality8 | 11/42 (26%; 15%–41%) | 6.0 | 0.5 |
| rollski_oederan_kontrollpunkt | nicht relevant | m3_actual | 1/13 (8%; 1%–33%) | 3.9 | – |

## Rollen-Gate (alle Bilder der Schicht A)

| Quelle | Schicht | Gruppe | Tracks mit Treffer | Bilder mit Treffer |
|---|---|---|---|---|
| erdmannsdorf | reference | relevant | 17/17 (100%; 82%–100%) | 855/1245 (69%; 66%–71%) |
| erdmannsdorf | reference | nicht relevant | 5/8 (62%; 31%–86%) | 54/345 (16%; 12%–20%) |
| erdmannsdorf | role_blocked | relevant | 2/2 (100%; 34%–100%) | 68/80 (85%; 76%–91%) |
| erdmannsdorf | role_blocked | nicht relevant | 11/23 (48%; 29%–67%) | 69/879 (8%; 6%–10%) |
| erdmannsdorf | lifecycle_blocked | nicht relevant | 2/12 (17%; 5%–45%) | 4/36 (11%; 4%–25%) |
| rollski_oederan_kontrollpunkt | reference | relevant | 10/12 (83%; 55%–95%) | 70/141 (50%; 42%–58%) |
| rollski_oederan_kontrollpunkt | reference | nicht relevant | 10/13 (77%; 50%–92%) | 36/643 (6%; 4%–8%) |
| rollski_oederan_kontrollpunkt | role_blocked | relevant | 5/8 (62%; 31%–86%) | 194/319 (61%; 55%–66%) |
| rollski_oederan_kontrollpunkt | role_blocked | nicht relevant | 7/17 (41%; 22%–64%) | 124/2059 (6%; 5%–7%) |
| rollski_oederan_kontrollpunkt | lifecycle_blocked | nicht relevant | 2/12 (17%; 5%–45%) | 3/42 (7%; 2%–19%) |

## Sichtbarkeit entlang des Tracks (relevante Tracks, Schicht A)

| Quelle | Tracks | Treffer-Folgen | Median Anteil Bilder mit Treffer | Median Folgenlänge (Bilder) | Anteil Einzelbild-Folgen | längste Folge |
|---|---:|---:|---:|---:|---:|---:|
| erdmannsdorf | 19 | 153 | 77% | 2 | 42% | 60 |
| rollski_oederan_kontrollpunkt | 20 | 65 | 47% | 2 | 37% | 32 |

## Größe (relevante Tracks, Schichten A und B)

| Quelle | Pixelhöhe | Tracks mit Treffer im Band | Bilder mit Treffer |
|---|---|---|---|
| erdmannsdorf | <100 px | 2/9 (22%; 6%–55%) | 2/47 (4%; 1%–14%) |
| erdmannsdorf | 100-130 px | 13/17 (76%; 53%–90%) | 68/184 (37%; 30%–44%) |
| erdmannsdorf | 130-160 px | 14/15 (93%; 70%–99%) | 107/174 (61%; 54%–68%) |
| erdmannsdorf | 160-200 px | 14/17 (82%; 59%–94%) | 104/162 (64%; 57%–71%) |
| erdmannsdorf | >=200 px | 18/18 (100%; 82%–100%) | 710/985 (72%; 69%–75%) |
| rollski_oederan_kontrollpunkt | 100-130 px | 9/13 (69%; 42%–87%) | 16/104 (15%; 10%–24%) |
| rollski_oederan_kontrollpunkt | 130-160 px | 10/15 (67%; 42%–85%) | 30/143 (21%; 15%–28%) |
| rollski_oederan_kontrollpunkt | 160-200 px | 14/18 (78%; 55%–91%) | 156/336 (46%; 41%–52%) |
| rollski_oederan_kontrollpunkt | >=200 px | 15/17 (88%; 66%–97%) | 194/330 (59%; 53%–64%) |
