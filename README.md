# Race Vision

Race Vision analyses video from sporting events with a static camera. Its
product goal is:

```text
video → persons → tracks → athletes → BIB candidates →
BIB localization/recognition → BIB + evidence/confidence + source timestamp
```

The current repository implements the person, tracking, lifecycle, role
assessment, and M3 candidate selection and original-crop export tools.
Localization and OCR are the next planned stages; they are not implemented
yet. Results describe observations from the image. They do not resolve
participants, rankings, or race control.

## Current scope

The supported development path is offline video analysis from a fixed camera.
It includes RT-DETRv2 person detection, ByteTrack/Kalman tracking, provisional
and confirmed tracks, motion and optional SigLIP2 role assessment, and the M3
candidate selection and original-crop export tools. Unknown role assessments
remain possible and are not a substitute for BIB evidence.

Moving or PTZ cameras, camera-motion compensation, live workers, public APIs,
OCR/localization, start lists, LPE integration, and production orchestration
are outside the current implementation. Ground truth and review tools are
development and evaluation tools only; they are not inputs to production
processing.

## Processing at a glance

The offline path reads frames with source timestamps, detects people, assigns
detections to tracks, and releases track summaries after the current runner's
track-completion step. M3 then scores suitable observations and selects a
small set of original-frame candidates. The reusable candidate and assessment
functions already accept native observations before track finalization, while
the existing offline runner keeps its established end-of-track behavior.

No current stage reads a BIB number. A future localization stage will find a
visible BIB region, and a future recognition stage will report observations
such as a number, evidence, confidence, track, and original source PTS.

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
- [Third-party models and licenses](docs/THIRD_PARTY.md)

The detailed documents contain implementation notes, evaluation semantics, and
historical measurements that are intentionally kept out of this product
entrypoint.
