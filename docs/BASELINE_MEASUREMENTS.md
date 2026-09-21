# Historical baseline measurements

These figures are retained as development context from the M1–M3 baseline.
They are not a current performance promise, an OCR accuracy measurement, or a
reason to change the existing thresholds. The refactoring did not benchmark or
tune the algorithms.

## Conditions

The measurements were made on 720p material with the then-current RT-DETRv2
configuration. M1 used a Ryzen 7 2700 with four active cores; M2 used eight
cores. The runs were CPU-oriented and dates/configuration details remain in the
repository history and source configuration. Model startup, disk and decoder
behavior affect the numbers.

## Detection and tracking

At 640-pixel model input, the recorded M1 inference rate was about 1.85 fps
(546 ms per inference). The recorded size sweep was approximately 2.9 fps at
480, 1.85 fps at 640, and 1.23 fps at 800 pixels. A separate sampling
experiment measured roughly 23.15, 10, 5, and 2.5 sampled frames per second;
that experiment used the former frame-buffer path and is historical context,
not a recommendation for a live worker.

The M2 scene runs contained the following track counts and role distributions.
They are measurements of the then-current classifier output, not ground-truth
accuracy:

| scene | tracks | athlete | spectator | official | unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| A crosslauf sport | 63 | 0 | 0 | 0 | 63 |
| B rollski sport | 175 | 21 | 2 | 0 | 152 |
| C rollski audience | 209 | 20 | 169 | 0 | 20 |
| D dense crosslauf | 99 | 3 | 17 | 0 | 79 |
| E finish area | 119 | 2 | 5 | 0 | 112 |
| F dense Sayda | 210 | 68 | 2 | 1 | 139 |

Visual evidence changed 24 role decisions in the recorded comparison, with 17
moving from athlete to unknown. The role score is not calibrated. Prompt and
model experiments are intentionally not reproduced here; the implementation
and its tests are the authoritative record.

## M3 candidate baseline

The following snapshot records the original M3 evaluation report. “Reference”
and “exploration” were evaluation cohorts, not production accuracy classes.
Eligibility means that a candidate was selected by the M3 rules; it does not
mean that a BIB was visible or recognized.

| run | confirmed tracks | reference | reference eligible | exploration | exploration eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 63 | 22 | 18 | 5 | 0 |
| B | 175 | 17 | 15 | 16 | 1 |
| C | 209 | 17 | 15 | 2 | 1 |
| D | 99 | 22 | 21 | 11 | 0 |
| E | 119 | 2 | 2 | 0 | 0 |
| F | 210 | 12 | 12 | 1 | 0 |
| full Crosslauf | 761 | 119 | 116 | 95 | 2 |

The recorded finish-line anchor for full Braunsdorf Crosslauf had 119 reviewed
tracks, 119 with a track, 118 confirmed, 102 automatic athlete assessments,
and 16 unknown. The historical report measured 86.4% reference coverage; it
was not a global athlete recall measure. The full Rollski report had 211
selected candidates from 368 exploratory tracks before its review coverage was
complete, so it must not be read as a complete labeled evaluation.

The M3 source-quality accounting recorded 12,580 observations: about 67.8%
were rejected as too small, 30.6% were usable, and 1.3% were side views. These
are hard filters in that baseline, not OCR results. A deduplication example
reduced 129 images over 7.1 seconds to three images in one case; it is an
example of the configured rule, not a universal performance guarantee.

On the recorded machine, profiling took roughly 0.1–0.8 seconds and pixel
harvesting 2–27 seconds for the A–F scenes. Full Crosslauf took about 2.6
seconds profiling and 266 seconds harvesting; full Rollski about 5.8 and 429
seconds. Decoder, disk, and video length dominate these figures.

## How to use these numbers

The tables explain why the project keeps regression fixtures for candidate
order, timestamps, and pixels. They do not establish detector, role, or future
OCR quality. New measurements should state their source material, hardware,
configuration, and whether labels cover the whole video before being compared
with this historical snapshot.
