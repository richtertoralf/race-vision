# Race Vision

Race Vision is an independent video observation system. It aims to describe
what was detected, when it appeared in the source video, where it was in the
image, and the associated numerical detection/recognition values. Its product
goal is:

```text
video → persons → tracks → athletes → BIB candidates →
BIB localization/recognition → observations / current track state / track summary
```

The current repository implements the person, tracking, lifecycle, role
assessment, and M3 candidate selection and original-crop export tools.
Localization and OCR are the next planned stages; they are not implemented
yet. The supported development baseline uses static cameras.

Race Vision supplies observation data; consumers such as GFX Engine and Live
Production Engine decide how to use it. Race Vision does not confirm a BIB,
declare a result safe or usable, resolve participants, determine finishers or
rankings, choose consumer score thresholds, or control graphics and their
display duration. Start-list matching and production decisions belong to
consumers. Debug drawings and review labels are development tools.

## Current scope

The supported development path is offline video analysis from a fixed camera.
It includes RT-DETRv2 person detection, ByteTrack/Kalman tracking, provisional
and confirmed tracks, motion and optional SigLIP2 role assessment, and the M3
candidate selection and original-crop export tools. Unknown role assessments
remain possible and are not a substitute for BIB evidence. `confirmed` is a
technical track-lifecycle state, not confirmation of an athlete or BIB.
Lifecycle, role and M3 filters may allocate processing effort; they do not
determine whether an observation is usable by a consumer.

Moving or PTZ cameras, camera-motion compensation, live workers, public APIs,
OCR/localization, start lists, LPE integration, and production orchestration
are outside the current implementation. Ground truth and review tools are
development and evaluation tools only; they are not inputs to production
processing.

## Processing at a glance

The offline path reads frames with source timestamps, detects people, assigns
detections to tracks, and yields person observations during processing. It
builds summaries on track completion; the CLI writes the summary file after
the entire run. Observation JSONL is written during the run, with buffered I/O
and no immediate-delivery guarantee. M3 subsequently selects a small set of
original-frame candidates from those files. The reusable candidate and
assessment functions already accept observations before track finalization;
the current offline runner does not schedule that incremental processing.

No current stage localizes or reads a BIB number. M3 candidates are selected
images, not alternative recognized numbers.

## Target data contract — not yet implemented

One observation history should support three temporal views:

- **Live observations:** publish available BIB observations while the track is
  active, without waiting for track completion. Consumers with no or little
  Time Machine delay can act on them immediately.
- **Current track state:** expose the known presence, latest position,
  accumulated BIB candidates, numerical scores and observation counts while
  processing continues.
- **Closed track / presence summary:** add presence duration and aggregated
  BIB results, including first, last and best BIB observations. Consumers with
  a 60- or 120-second Time Machine can use this additional view; it does not
  replace live observations.

Presence starts independently of BIB visibility. The tracker already records
its first detection. Records, summaries and M3 profiles preserve that time as
`tracking_first_seen`; summary `first_seen` remains the first emitted person
observation and can be later. Neither is the first BIB observation, which does
not exist yet. Tracking does not establish when an undetected person first
entered the image.

Current person boxes use original-image pixels (`x1, y1, x2, y2`), and
`timestamp` uses source media seconds. The target contract must retain person
and BIB positions, source/frame context, and distinct detection, recognition
and aggregate scores when available. Normalized output can be derived at the
boundary; it does not require replacing internal pixel models. BIB polygons
and alternative number candidates should be exposed only if the models
actually supply them.

Source/run identity, frame dimensions, analysis/decoder indices and media-time
provenance now accompany person observations and M3 candidates. Crop output
also retains the actual original-image crop bounds and matched media time.
Media time and emission time must be distinguishable; emission timestamps,
BIB results and their aggregation are still missing.
This is a stable consumer-facing contract to develop, not a promise to publish
every internal state or review artifact. See the [pipeline reference](docs/PIPELINE.md)
for the existing fields, gaps and limited architecture check.

## Quickstart

Create the project environment and install the pinned dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

FFmpeg is required by the video readers. The main runner can process a local
video and write the existing debug outputs:

```bash
.venv/bin/python -m racevision \
  --input path/to/video.mp4 \
  --start 0 --duration 30 \
  --roles visual \
  --output debug/run.mp4
```

The runner assigns a new UUID to each run and uses the absolute input path as
the default source ID. Set `--source-id Course01 --run-id your-run-id` when the
caller manages these identities. Local track IDs are scoped to source/run.

M3 consumes the runner's observation and track-summary files and writes its
candidate output:

```bash
.venv/bin/python -m racevision.m3a \
  --scene run \
  --video path/to/video.mp4 \
  --observations debug/run.jsonl \
  --summaries debug/run.tracks.jsonl \
  --out debug/m3a-candidates
```

The review application is useful for inspecting videos, tracks, and review
labels during development:

```bash
.venv/bin/python review/server.py --host 127.0.0.1
```

See [review/README.md](review/README.md) for its options and workflow.

## Limitations

The current role score is an assessment signal, not a calibrated probability,
and `unknown` is a valid result. M3 eligibility is a candidate-selection
signal, not a recognized BIB and not a guarantee that a number is visible.
The offline command still processes its normal run through track completion;
there is no live scheduling, reconnect, overload handling, or event publisher.

The repository contains regression fixtures and evaluation data for the
development baseline. They document and test behavior, but do not turn manual
labels into a complete truth set for every person in a video.

## Further documentation

- [Pipeline contracts and data flow](docs/PIPELINE.md)
- [Track lifecycle](docs/TRACK_LIFECYCLE.md)
- [M3 BIB candidates](docs/BIB_CANDIDATES.md)
- [Ground truth and review](docs/GROUND_TRUTH_REVIEW.md)
- [Historical baseline measurements](docs/BASELINE_MEASUREMENTS.md)
- [Third-party models and licenses](THIRD_PARTY.md)

The detailed documents contain implementation notes, evaluation semantics, and
historical measurements that are intentionally kept out of this product
entrypoint.
