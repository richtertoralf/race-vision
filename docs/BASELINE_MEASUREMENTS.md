# Baseline measurements

The first section records current stage costs on the development VM
(2026-09-23). The later sections are retained as historical development
context from the M1–M3 baseline.

## Rates and stage costs, development VM, 2026-09-23

**Do not describe Race Vision as "running at 10 fps".** Ten hertz is the
*configured detection sampling rate*. The processing speed on this machine is
far lower, and no live target has been set yet. Keep the three apart:

| | Value | Kind |
|---|---|---|
| Source video | 30 fps (both holdout_v1 sources), 25 fps (holdout v2 clip); Crosslauf live recording ~23 fps, Rollski live recording ~30 fps (average rates) | measured (ffprobe) |
| Decoding | every source frame (`-fps_mode passthrough`) | code (`racevision/video.py`) |
| Person detection and tracking | 10 Hz by default (`--detection-fps`); frames between are decoded and dropped, the tracker only updates on detection frames | configured |
| M3 BIB candidates | 4 crops per track (`BibConfig.candidates_per_track`) | configured |
| Localizer calls in `holdout_v1` | one per M3 crop | configured (`review/bib_holdout_run.py`) |
| End-to-end throughput, `holdout_v1` | ~2.3 analysed frames/s at 720p, ~1.9 at 1080p (0.2× real time at 10 Hz detection), from `review/holdout_runs/holdout_v1/summary.json` | measured |
| Localizer in `holdout_v1` | 0.89 s per crop including image loading and preprocessing (1366 crops, 1222 s) | measured |
| Live target | not defined; target hardware open | — |

Per-stage costs, measured with `review/benchmark_stages.py` on an AMD Ryzen 7
2700 VM (16 logical CPUs, 7 GB RAM, no GPU), torch 2.8.0 CPU with 16 threads.
Median (range) of three passes after a warm-up:

| Stage | Material | Cost |
|---|---|---|
| Decode every frame to RGB | Erdmannsdorf 1280×720 AV1 | 326 frames/s |
| Decode every frame to RGB | Rollski 1920×1080 H.264 | 167 frames/s |
| Person detection, 640 input | 720p frames | 425 ms (398–445) per frame, batch 1; 408 ms batch 8 |
| Person detection, 640 input | 1080p frames | 410 ms (391–412) per frame, batch 1; 408 ms batch 8 |
| ByteTrack update | 3600 stored time points | 1.6 ms per update |
| BIB localizer `feasibility_v1`, 640 | 12 holdout crops | 429 ms (425–438) per crop, batch 1; 450 ms batch 12 |
| BIB localizer, 416 (timing only) | 12 holdout crops | 228 ms (225–245) batch 1; 198 ms batch 12 |
| BIB localizer, 320 (timing only) | 12 holdout crops | 191 ms (179–202) batch 1; 123 ms batch 12 |

Consequences for planning:

* Model inference dominates. Decoding is 5–10× faster than real time for all
  frames; tracking is negligible.
* One localizer call at 640 costs as much as one person detection. This
  machine sustains roughly 2–3 such model calls per second in total, shared
  between detection and BIB attempts. Even 10 Hz detection alone is 4–5×
  slower than real time here.
* Batching does not help at 640 on this CPU. At smaller inputs it does, but
  416 and 320 are **timing only**: the model was trained at 640, and whether
  it localizes as well at smaller inputs is unmeasured.
* An early single-pass run showed noisy batch-1 values at 416/320 (up to
  470 ms), which is why the script reports the median of three passes.

These numbers describe this machine and configuration. They are not a live
promise and not a benchmark of the target hardware.

## Historical M1–M3 measurements

These figures are retained as development context from the M1–M3 baseline.
They are not a current performance promise, an OCR accuracy measurement, or a
reason to change the existing thresholds. The refactoring did not benchmark or
tune the algorithms.

### Conditions

The measurements were made on 720p material with the then-current RT-DETRv2
configuration. M1 used a Ryzen 7 2700 with four active cores; M2 used eight
cores. The runs were CPU-oriented and dates/configuration details remain in the
repository history and source configuration. Model startup, disk and decoder
behavior affect the numbers.

### Detection and tracking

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

### M3 candidate baseline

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

### How to use these numbers

The tables explain why the project keeps regression fixtures for candidate
order, timestamps, and pixels. They do not establish detector, role, or future
OCR quality. New measurements should state their source material, hardware,
configuration, and whether labels cover the whole video before being compared
with this historical snapshot.
