# Pipeline contracts

This document describes the current implementation boundaries. It is a
technical reference for the offline M1–M3 path; it does not describe a live
worker or an API that does not yet exist.

## Data flow

`racevision` reads video frames and their source timestamps. Detection produces
person boxes, tracking associates detections with a track, and the lifecycle
keeps provisional or confirmed track state. The pipeline records native
`Observation` values containing the track id, source PTS, bounding box and
confidence. Role assessment consumes track evidence and may return `athlete`,
`spectator`, `official`, or `unknown`.

The offline runner currently waits for the track-completion path before it
creates its `TrackSummary`. This preserves the established M1–M3 behavior. The
reusable functions used by later stages do not require that summary or a
`finalize()` call:

```text
Observation sequence + explicit state/role
    → profile_observations()
    → candidate shortlist and scores
    → collect_candidate_crops()
    → reduce_available_candidates()
    → future localization / recognition
```

`profile_observations()` is a calculation over one chronological track run. It
does not close a track, mutate the input observations, read a video, or write a
file. Its default selection is the production policy in `BibConfig`. Evaluation
code can provide a separate selection decision without putting labels into the
production policy.

`assess_record()` evaluates the evidence currently in a pipeline record and
returns its assessment. It does not remove the record, clear crops, or claim
that the track is final. `TrackingPipeline.finalize()` retains the existing
offline release and cleanup behavior and calls that calculation as part of
building the same summary as before.

## Candidate stages and ownership

Candidate selection has deliberately separate responsibilities:

1. Track selection applies lifecycle and role policy. The result is exposed as
   `TrackProfile.track_selected`.
2. Frame scoring applies the existing geometry, usable-frame, size, sharpness,
   and motion evidence rules.
3. Candidate reduction chooses the existing bounded set in score/order order.
4. Pixel access matches requested source PTS values to original frames. It
   attaches the crop origin as the internal `FrameCandidate.crop_bbox`.
5. File writing is an adapter in `racevision.m3a.CropWriter`; it does not
   participate in candidate calculation.

`racevision.bib_pixels` owns steps 4 and 5's reusable calculations. The caller
owns the frame iterator and decides how long a source is kept open. The
`m3a.harvest_crops` command adapter owns the FFmpeg reader and preserves the
legacy offline window and output files. No component assumes that a track has
ended merely because a currently requested candidate batch is ready.

The pixel helper reports missing source frames explicitly. Consumers that need
to retain a crop beyond the reader callback must copy or persist it; the helper
does not promise a live frame buffer or a growing history.

## Core and evaluation data

The core `TrackProfile` contains production fields and `track_selected`. The
offline adapter in `racevision.bib_offline` adds the legacy
`human_role`, `production_selected`, and `selection_source` fields required by
existing evaluation JSON. This keeps the serialized M3 output compatible while
keeping review labels out of core production calculations.

Ground truth may select the cohort that an evaluation run measures. That is an
evaluation input, not a production dependency. The production profile is
calculated independently and can be compared with a label-selected cohort.
The review and evaluation tools remain outside the production runner.

## Time and identity

Every observation and future result must retain the source PTS that came from
the video source. The existing offline JSON uses the established timestamp
representation and M3's existing tolerance/order. A candidate is therefore
identified by its track context and source PTS, not by wall-clock processing
time.

The current APIs operate on one source and one time domain per invocation.
Track ids are local to that run; persisted M1–M3 records do not yet carry a
universal source or session identifier. A caller handling several sources must
keep source/run context alongside the existing ids. A multi-source worker and
its identity registry are future work, not hidden global state in these core
calculations.

## Role assessment and future results

Role assessment is evidence about a track, not an irreversible BIB gate. A
track can be assessed as an athlete before it has a useful BIB frame, and a
useful BIB candidate can exist while the role remains unknown. Later
localization and recognition can consume a candidate while its track is still
active and emit an observation with track id, source PTS, BIB text and evidence
or confidence. Aggregation, thresholds, correction policy, and API/event
transport are intentionally unspecified until real localization and OCR output
exists.

The current code does not schedule repeated assessments or recognition attempts
for an active track. It only exposes calculations that no longer require track
completion; deciding when to run them incrementally is a later live/product
step.

## Telemetry boundary

Domain results (for example, a BIB observation or a track-ended result) should
remain separate from operational telemetry (candidate selected, processing lag,
overload, or worker state). The current refactoring keeps both as ordinary
return values/counters and does not introduce an event bus. Future publishers
can adapt domain results without making the core depend on REST, SSE, Redis, or
another transport.

## Existing algorithm references

M3's thresholds, score formula, ordering, crop geometry, and source-PTS
matching remain the baseline. The implementation and [M3 documentation](BIB_CANDIDATES.md)
are authoritative; this file names the boundaries without restating every
heuristic. Role feature and lifecycle details are in
[TRACK_LIFECYCLE.md](TRACK_LIFECYCLE.md).

## Verification

The regression fixture in `racevision/fixtures/contracts.json` freezes the
baseline M3 profiles, candidate order, pixel hashes, and pipeline observations.
`racevision.test_contracts` also checks that active observations can be profiled
and that assessment does not consume an active record. Run the complete suite
with:

```bash
.venv/bin/python -B -m unittest discover -s racevision
```

Review/server tests use a local HTTP socket; they are part of the repository's
full test suite and do not make review data a production input.
