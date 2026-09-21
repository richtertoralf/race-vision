# Pipeline contracts

This document distinguishes the implemented offline M1–M3 path from the target
observation contract. The limited architecture check below covers that
contract only, not a general architecture review. Algorithm baseline: `7963fef`;
source/result metadata added for the narrowed issue #2 on 2026-09-21.
Localization, OCR, a live worker and a public API are not implemented.

## Responsibility of the output

Race Vision describes image observations with their media time, position and
numerical values. Consumers decide whether a result is sufficient for their
use, including start-list matching, finish/ranking interpretation, graphics,
display duration and production timing. In the planned BIB stages, Race Vision
may aggregate recognition evidence and rank candidates; it does not declare a
BIB confirmed, reliable, strong/weak or usable for a particular consumer.

The existing `provisional` / `confirmed` lifecycle describes technical track
evidence. It remains valid, as do internal role and candidate-selection
filters that allocate computation. None of them constitutes BIB confirmation
or a mandatory external acceptance rule. The target public contract selects
consumer-relevant observations; it is not an export of all internal debug
state. Review artifacts and telemetry remain separate.

## Data flow

`racevision` reads video frames and their source timestamps. Detection produces
person boxes, tracking associates detections with a track, and the lifecycle
keeps provisional or confirmed track state. The pipeline records native
`Observation` values containing the track id, media seconds, bounding box,
person detection score and a shared `FrameContext`. Role assessment consumes track evidence and may return `athlete`,
`spectator`, `official`, or `unknown`.

`TrackingPipeline.run()` yields `(Frame, list[Observation])` during processing,
including observations whose lifecycle is still `provisional`. It builds a
`TrackSummary` when a recorded track finishes or the input ends. The CLI
writes observations during the run, but `ObservationWriter` does not flush
each record. The CLI writes all summaries only after the run finishes.
Neither file path is a live BIB publisher.

The M3 command reads those observation and summary files. Its reusable
functions do not require a summary or a `finalize()` call:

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
2. Frame preselection scores geometry, size, detection confidence and image
   edges; pixel processing later adds sharpness. Role assessment uses motion
   evidence separately.
3. Pixel access matches requested source PTS values to original frames. It
   retains the crop origin as `FrameCandidate.crop_bbox` in memory and JSON.
4. Candidate reduction chooses the existing bounded set using the scores and
   temporal selection rules, after sharpness has been measured.
5. File writing is an adapter in `racevision.m3a.CropWriter`; it does not
   participate in candidate calculation.

`racevision.bib` owns selection/scoring and reduction rules;
`racevision.bib_pixels` owns pixel collection and reduction of the available
batch. The caller owns the frame iterator and its lifetime. The
`m3a.harvest_crops` command adapter owns the FFmpeg reader and preserves the
existing offline window and output file roles. No component assumes that a track has
ended merely because a currently requested candidate batch is ready.

The pixel helper reports missing source frames explicitly and copies crop
arrays before advancing the source iterator. Callers own further retention;
the helper does not provide a live frame buffer or schedule future requests.

## Core and evaluation data

The core `TrackProfile` contains production fields and `track_selected`. The
offline adapter in `racevision.bib_offline` adds
`human_role`, `production_selected`, and `selection_source` for evaluation
JSON. Review labels stay outside core production calculations. There is one
serialization path with the current metadata fields, no legacy-output mode.

Ground truth may select the cohort that an evaluation run measures. That is an
evaluation input, not a production dependency. The production profile is
calculated independently and can be compared with a label-selected cohort.
The review and evaluation tools remain outside the production runner.

## Time and identity

### Implemented media time

[`video.py`](../racevision/video.py) uses FFmpeg `-copyts`, `showinfo` and
`-fps_mode passthrough`. It parses `pts_time` into `Frame.timestamp`: a float
in source-media **seconds**, not integer PTS ticks, UTC, or `frame / fps`.
Detection cadence selects decoded frames using that time; `Frame.dt` is the
gap between selected frames. If a parsed timestamp is nonfinite, the existing
fallback estimates it from configured start and average FPS.
`timestamp_origin` marks this as `estimated`, versus `source_pts` for parsed
source time; caller-created frames default to `unspecified`. Nonfinite times
are rejected at the frame-reference boundary. Estimated timing cannot promise
exact source alignment. Source time retains the precision of FFmpeg
`showinfo` output, not arbitrary precision of underlying PTS ticks.

| Existing field | Meaning / preservation |
| --- | --- |
| `Frame.index` → `Observation.frame` → `FrameCandidate.frame` | Selected analysis-frame index, starting at zero in this reader run. Also used to align the debug video; not a global source-frame number. |
| `Frame.source_index` | Decoded-frame counter local to this read/seek, including frames skipped by cadence. Preserved in `frame_context.source_index`; caller-created frames may leave it unknown (`null`). |
| `timestamp` in observations and M3 candidates | Source media seconds; the existing top-level JSON value remains rounded to 3 decimals. `frame_context.timestamp` separately retains the unrounded parsed observation time. Raw integer PTS and time base are not retained. |
| `FrameContext` | `source` (`source_id`, `run_id`), `timestamp`, `timestamp_origin`, `frame`, `source_index`, `width`, `height`. One immutable reference per analysis frame, shared by its observations and copied through M3/file boundaries. |
| `tracking_first_seen` | Earliest media time assigned by the tracker, propagated to records, summaries and M3 profiles; separate from observation span. |
| `TrackSummary.first_seen`, `last_seen`, `duration` | Times/span of the recorded person observations; see the three beginnings below. |
| `confirmed_at` | Media time at which the technical lifecycle rule was met. Neither BIB time nor emission time. |
| `PipelineStats` runtime values | Aggregate processing measurements; no per-observation emission timestamp or end-to-end latency. |

[`bib_pixels.py`](../racevision/bib_pixels.py) re-associates requested times
with source frames using a 2 ms tolerance. This supports the existing offline
replay but is not an exact, globally unique frame identity guarantee.
`crop_timestamp` and `crop_timestamp_origin` retain the actual matched frame
time and its provenance; the candidate retains its original observation
reference. The offline reader may restart local frame counters after seeking.
The debug video's constant-rate playback clock is a separate time axis; see
[ground-truth review](GROUND_TRUTH_REVIEW.md#zwei-zeitachsen).

Each `TrackingPipeline` owns one source/run: tracker IDs, records, timeline,
summaries and crop retention are instance-local. `SourceContext` lives at the
reader/pipeline boundary and inside result frame references, not inside each
detector/Kalman/lifecycle object. A supplied context must remain consistent;
the pipeline rejects conflicting source/run or frame dimensions before
processing a batch. It can bind identity from incoming frames or accept
caller-created frames with an explicit pipeline context. An unidentified run
cannot be rebound after processing has begun. Direct calculation callers may
omit identity; `null` means unknown, never a generated global identity.

The CLI supplies source ID (default absolute input path) and run ID (default
fresh UUID); both can be set explicitly. Callers managing IDs own their
uniqueness. M3 profiles carry `source_context`; file loaders reject mixed
source/run inputs and duplicate summary track IDs before grouping by local
track ID. Pixel batches reject mixed profiles and explicitly conflicting
frame identities. For a replay iterator without identity, the caller must
supply the correct original video; neither path labels nor matching timestamps
verify file contents. M3's `--video` remains such a caller-supplied replay.
Dimensions are checked against candidate references before crop extraction.

Interleaved-source tests verify independent results with the same local track
IDs and different media-time origins. The shared Kalman helper holds fixed
matrices, not source history; model thread settings are process resources,
not track state. This does not implement multi-worker/model concurrency.

M3 file metadata additionally supplies scene and video path. No current field
records emission wall-clock time or maps source PTS to UTC. Subtracting media
seconds from a future UTC emission time would not yield latency: a clock
mapping is needed for source-to-output latency, or an ingest/processing clock
for processing duration. A consumer's Time Machine must use the same media
time domain and source/run context.

### Three different beginnings

1. **Recorded track start:** [`Track.activate()`](../racevision/tracking/bytetrack.py)
   sets `Track.first_seen` from the first detection assigned to that track.
   Reactivation keeps it. This is the earliest presence recorded by tracking,
   not proof of the first physical appearance in unsampled/undetected video.
2. **First emitted person observation:** the tracker returns only activated
   tracks, subject also to the configured minimum box area. New tracks after
   the first update initially have `is_activated=False`; their first detection
   can precede their first output. [`TrackingPipeline._record()`](../racevision/pipeline.py)
   starts a `TrackRecord` only for an output observation.
   [`motion_features()`](../racevision/summary.py) uses `record.times[0]` for
   summary `first_seen`, rather than `Track.first_seen`. M3 profiles similarly
   start at the first supplied observation. Emission wall-clock time itself
   is not recorded.
3. **First BIB observation:** not implemented. The first eligible frame,
   first selected crop and lifecycle `confirmed_at` are not BIB observations.

The pipeline now carries `Track.first_seen` as `tracking_first_seen` through
`TrackRecord`, `TrackSummary` and M3 profiles without resetting it on
reactivation. Existing `first_seen` and `duration` still describe emitted person
observations. Records/summaries also retain `first_frame_context` and
`last_frame_context` for those observations, not the earlier activation frame.
Tracks never returned by the tracker still have no observation record. Tests
cover a track born after the first frame and temporarily lost/reacquired; no
tracking rule or public presence-summary schema is changed.

`last_seen` currently means the last recorded detection-backed observation,
not the later timeout/finalization time. A summary may close because the input
section ended; that does not establish that the person left the image.

## Spatial and numerical data: implemented fields

[`Detection.bbox`](../racevision/detection.py) is in original-image pixels,
`(x1, y1, x2, y2)`. The pipeline emits the track's Kalman-filtered `tlbr` in
the same coordinate system, not a separate raw detector box. Person
observations and M3 candidate JSON round boxes to 0.1 px. Summary
`bbox_start`/`bbox_end` retain endpoints; `motion.image_position` is an
aggregated normalized center, not a current person bbox.

`FrameCandidate.crop_bbox` records the actual clipped crop including context,
so a later localizer can translate crop-relative coordinates back to the
source image. Candidate JSON now includes `crop_bbox`, `crop_size`, the
original `frame_context` and the actual crop media time. Before pixel
collection, crop bounds/time are `null`. There are no BIB boxes or polygons
yet. `frame_context.width`/`height` retain original image dimensions in
individual observations and candidates; no resize/normalization is introduced.

| Existing numerical value | Actual meaning |
| --- | --- |
| `Detection.confidence`, `Observation.confidence`, candidate `confidence` | Person detection score, retained via the latest matched `Track.score`; not athlete-role or BIB confidence. |
| Summary `confidence` | Maximum person detection score over recorded observations; not a recognition aggregate. |
| `confirmation_evidence` | Technical tracking counts, continuity, duration, mean/max detection scores. Its history can begin before emitted observations. |
| `role_score`, `role_candidates`, numerical `reliability`, motion/visual evidence | Role assessment values, including separate visual raw scores; not calibrated participant identity or race membership. |
| Candidate `geometry_score`, `quality_score`, `sharpness`, `score`, `sharp_quality` | Frame-selection measurements. JSON includes these separate score components as well as `confidence` and geometry. The final M3 score combines size, quality and relative sharpness. |

No `bib_detection_score`, `bib_recognition_score` or `bib_aggregate_score`
exists yet. Existing numeric scores retain their meanings and field names in
the offline artifacts. The future public boundary must name their meaning unambiguously
and keep distinct model scores distinct; an unavailable value must not be
invented or replaced with an unrelated M3 score. Internal diagnostic
components need not all become public fields.

## Role assessment and internal selection

Role assessment is evidence about a track, not an irreversible BIB gate. A
track can be assessed before it has a useful BIB frame. In the existing runner
that assessment runs at finalization; `assess_record()` also accepts a partial
record. `BibConfig` defaults to `confirmed_only=True` and `roles=(athlete,)`.
Thus a default M3 profile excludes an unknown-role track even if its geometry
is suitable. Existing configuration (`roles=()`, `confirmed_only=False`) or
an explicit selection decision can widen this processing policy. No heuristic
change is required to keep those responsibilities separate.

The current code does not schedule repeated assessments or recognition attempts
for an active track. It only exposes calculations that no longer require track
completion; deciding when to run them incrementally is a later live/product
step.

## Target views from one observation history — planned

These are semantic requirements, not implemented models, endpoint names or a
frozen JSON schema. Extend the existing observation/record/summary boundaries
rather than building independent recognition pipelines.

| View | Required semantics | Existing starting point |
| --- | --- | --- |
| Live observations | Source/run, track and frame/media reference; current person position; available BIB region, recognized text and separate numeric model scores. Publish available recognition results before track end, without waiting for an aggregate threshold. | `Observation` and the pipeline iterator currently carry person observations only. |
| Current track state | Recorded presence start, latest observed position and its time, current ranked BIB candidates and aggregates, observation counts and the history cutoff used. Available while the track is active. | `TrackRecord`, `assess_record()` and `profile_observations()` allow calculations on partial history. No public snapshot/BIB state exists. |
| Closed track / presence summary | Recorded first/last presence and duration, aggregation over the same BIB observations, their count, first/last BIB media times and best observation including its original spatial/numerical data. Closure must be distinguishable from last visibility. | `TrackSummary` summarizes person/motion/role history only. No BIB history or aggregation exists. |

A track without a BIB result still has presence. Missing recognition must not
be interpreted as proof that no BIB is worn. Live observations support
consumers with zero or small Time Machine delay; closed summaries additionally
serve consumers with 60, 120 seconds or longer delay. Summary availability
must never be a prerequisite for live output.

When recognition supplies alternative texts, preserve the alternatives and
their scores. Current `TrackProfile.candidates` are **frame candidates** and
`role_candidates` are **roles**, neither is a list of OCR hypotheses. The
future contract must distinguish them. Numeric aggregation may rank number
candidates and identify a best observation, with a documented method; it does
not settle start-list identity, declare a number safe, or impose consumer
acceptance thresholds. No aggregation formula or calibrated probability is
claimed before recognition output exists.

Keep original-pixel coordinates internally. For an independent consumer a
boundary projection can supply normalized `x, y, w, h`, using frame width
`W` and height `H`: `(x1/W, y1/H, (x2-x1)/W, (y2-y1)/H)`. The chosen public
representation, origin and frame dimensions must be explicit. Translate BIB
crop coordinates to the full image first. Include polygons only if actually
produced by localization; a person crop is not a detected BIB region.

Source/run identity and the media-seconds unit now exist at native/file
boundaries. The future public output boundary still needs emission timing. Retaining integer PTS plus time base is an option
if the later ingest needs it, not an existing feature or a reason to replace
the current seconds-based tracker. Precision, timestamp validity and frame
identity must be specified before promising exact Time Machine alignment.

## Telemetry boundary

Domain results (for example, a BIB observation or a track-ended result) should
remain separate from operational telemetry (candidate selected, processing lag,
overload, or worker state). The current refactoring keeps both as ordinary
return values/counters and does not introduce an event bus. Future publishers
can adapt domain results without making the core depend on REST, SSE, Redis, or
another transport.

## Limited architecture check

Status describes support for the requested contract at this baseline; an
extension point is not counted as an implemented BIB feature.

| # | Requirement | Status | Evidence / remaining boundary |
| --- | --- | --- | --- |
| 1 | Separate athlete tracking and BIB recognition | Teilweise unterstützt | Person tracking and role assessment are separate from M3; recognition does not exist. [`pipeline.py`](../racevision/pipeline.py), [`roles.py`](../racevision/roles.py), [`bib.py`](../racevision/bib.py). |
| 2 | Track starts before first BIB recognition | Bereits unterstützt | Tracking has no BIB dependency. Presence exists without a number; `tracking_first_seen` preserves internal start separately from observation start. [`tracking/bytetrack.py`](../racevision/tracking/bytetrack.py), [`summary.py`](../racevision/summary.py). |
| 3 | Publish live BIB observations before track end | Teilweise unterstützt | Person iterator and active-track candidate calculations provide the path; BIB recognition, incremental scheduling and publication are absent. [`pipeline.py`](../racevision/pipeline.py), [`bib_pixels.py`](../racevision/bib_pixels.py), [`cli.py`](../racevision/cli.py). |
| 4 | Preserve person and BIB positions | Teilweise unterstützt | Person boxes, exported crop origin and original-image dimensions exist; BIB geometry and public output projection do not. [`observation.py`](../racevision/observation.py), [`bib.py`](../racevision/bib.py). |
| 5 | Aggregate several BIB observations of a track | Aktuell nicht unterstützt | `TrackRecord` aggregates person history; there is no BIB observation collection or recognition aggregation. [`summary.py`](../racevision/summary.py). |
| 6 | Live observation and closed summary share data | Teilweise unterstützt | Person observations feed the same `TrackRecord` used by summaries. BIB history, current BIB state and closed BIB summary are missing. [`pipeline.py`](../racevision/pipeline.py), [`summary.py`](../racevision/summary.py). |
| 7 | No unnecessary consumer/production/GFX/race logic | Bereits unterstützt | Core performs image processing and technical selection, without start lists, result classes or graphics scheduling. Debug rendering and review/evaluation are separate uses. [`pipeline.py`](../racevision/pipeline.py), [`bib_offline.py`](../racevision/bib_offline.py), [`draw.py`](../racevision/draw.py). Lifecycle/output docstrings now explicitly separate technical filtering from consumer acceptance. |
| 8 | Preserve numeric scores without qualitative substitution | Teilweise unterstützt | Detection, role and M3 values remain numeric and distinct. Technical lifecycle/role labels coexist legitimately; explicit BIB model/aggregate scores do not yet exist. [`observation.py`](../racevision/observation.py), [`roles.py`](../racevision/roles.py), [`bib.py`](../racevision/bib.py). |
| 9 | Unambiguous media/frame association | Teilweise unterstützt | Source/run, unrounded parsed media seconds, analysis/decoder indices, dimensions and timestamp provenance are retained. Raw PTS/time base, emission time and exact replay matching remain outside the implementation. [`video.py`](../racevision/video.py), [`observation.py`](../racevision/observation.py), [`bib_pixels.py`](../racevision/bib_pixels.py). |
| 10 | Architecture permits API/event output later | Bereits unterstützt | Core returns data without depending on a transport; file writers and review HTTP are adapters. The public BIB contract and publisher still need implementation. [`pipeline.py`](../racevision/pipeline.py), [`observation.py`](../racevision/observation.py), [`summary.py`](../racevision/summary.py). |

## Concrete gaps and smallest next changes

The existing module boundaries can support the target. No new framework,
directory reorganization or replacement of tracking/M3 is indicated by this
limited check.

| Priority | Gap / conflict | Smallest next task and affected modules |
| --- | --- | --- |
| Next BIB-stage task | No localization/recognition result types yet. | Add minimal result types with the actual localizer/recognizer: full-frame geometry, frame/source reference, separate model scores and absent results. Crop origin and frame context are already available. Do not invent OCR alternatives or a model-specific score formula before the model supplies them. |
| Next implementation | No BIB localizer or recognizer. | Implement localization first, then recognition as separate steps over existing crops. Return full-frame geometry and model scores; no start-list or production decisions. |
| Next implementation, begin alongside BIB stages | Offline completion/replay path cannot supply live BIB results. | Add an incremental caller of `assess_record`, candidate/pixel functions and BIB stages with bounded frame retention and prompt output. Current `timeline`, `summaries` and record histories grow with a run; do not reuse that retention unchanged for an endless worker. |
| Next implementation | No common BIB history for live, current and closed views. | Collect emitted BIB observations per track and compute current/final numeric aggregates from them, preserving first/last/best evidence and counts. Extend record/summary boundaries rather than running recognition again for summaries. |
| Later | No public API/event transport, emission timing or operational live ingest. | Once the contract and incremental path are tested, add a consumer adapter and live-source handling; define emission/clock mapping there. Multi-worker orchestration and moving cameras remain separate work. |

## Relationship to GitHub issue #2

The narrowed [#2 — Architecture Baseline / Pipeline Contracts](https://github.com/richtertoralf/race-vision/issues/2)
is implemented by the current working-tree changes. Its older broader wording
is not the implementation specification. The accepted scope is:

- Reuse the existing calculation boundaries (`assess_record`,
  `profile_observations`, pixel helpers) and keep evaluation separate.
- Carry minimal source/run/frame references through observations, records,
  summaries, M3 adapters and crops. Preserve existing time/score meanings.
- Preserve recorded tracking start independently from first person output;
  keep future BIB observation time separate.
- Clarify technical lifecycle and compute-selection semantics in source docs,
  without changing detection, tracking, role or M3 policies.
- Verify source isolation, active calculations, frame/time/crop provenance and
  unchanged algorithm behavior with focused contracts and regression fixtures.

Those baseline tasks have no known remaining implementation gap. No legacy
serializer, migration layer, new framework or global track-ID system was
introduced. Localization/OCR result types belong with their actual stages;
BIB aggregation/current state, prompt live scheduling, public API/publishers,
emission timing and live ingest remain later issues. They are not required
to close the narrowed #2.

The tests below establish functional regressions and decoder semantics, not a
new inference-speed or accuracy benchmark. Existing model/configuration and
historical measurement procedures remain the reproducibility reference.
Neither closing the GitHub issue nor committing changes is automatic.
[#1 — Moving cameras](https://github.com/richtertoralf/race-vision/issues/1)
remains independent; no GitHub milestone order is changed.

## Existing algorithm references

M3's thresholds, score formula, ordering, crop geometry, and source-PTS
matching remain the baseline. The implementation and [M3 documentation](BIB_CANDIDATES.md)
are authoritative; this file names the boundaries without restating every
heuristic. Role feature and lifecycle details are in
[TRACK_LIFECYCLE.md](TRACK_LIFECYCLE.md).

## Verification

The regression fixture in `racevision/fixtures/contracts.json` freezes the
baseline M3 calculation values, candidate order, pixel hashes, and pipeline
observations. Tests compare those values after excluding the newly added
metadata fields; that projection exists only in tests, not in serialization.
`racevision.test_contracts` also checks that active observations can be profiled
and that assessment does not consume an active record. Existing suites cover
tracking, variable time steps/cadence, lifecycle, roles, M3 geometry/pixels and
evaluation separation. These are not OCR accuracy or live-latency tests.
`racevision.test_context` adds interleaved source/run isolation, pre-batch
validation, actual tracking start versus first output, CLI identity assignment,
active profiles, file/M3/crop round trips, a real FFmpeg cadence/seek sample,
and explicit timestamp fallback tests. Run the core suites with:

```bash
.venv/bin/python -B -m unittest racevision.test_tracking racevision.test_m2 racevision.test_m21 racevision.test_m3a racevision.test_contracts racevision.test_context
```

Review/server tests use a local HTTP socket; they are part of the repository's
full test suite and do not make review data a production input. See
[review test commands](../review/README.md#tests) and the
[historical measurements](BASELINE_MEASUREMENTS.md). Validation on 2026-09-21:
194 core/contract tests and 149 review/server tests passed. These changes do
not establish new model benchmark results or live readiness.
