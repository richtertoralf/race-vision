"""Read-only view of an end-to-end BIB run for the review server (/e2e).

No inference and no racevision import (the server is standard library only):
everything comes from the stored run artifacts in review/e2e_runs/<name>/ --
raw/observations.jsonl (person boxes), events.<extractor>.jsonl (raw evidence
and attribution) and bib_tracks.<extractor>.json (track view). The state of a
track "as known at k" is read from the track view alone, as any consumer
would: the last timeline snapshot with known_at <= k, and the attempts with
known_at <= k from the attempt history.
"""

from __future__ import annotations

import bisect
import json
import threading
from collections import defaultdict
from pathlib import Path

FRAME_TOLERANCE = 0.051      # half the 10 Hz analysis interval
EVIDENCE_WINDOW = 0.26       # show evidence of attempts this close to the current media time


def _jsonl(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


class E2ERun:
    """One run with one extractor, loaded lazily on first use."""

    def __init__(self, directory: Path, extractor: str) -> None:
        self.directory = directory
        self.extractor = extractor
        self._lock = threading.Lock()
        self._loaded = False

    @property
    def name(self) -> str:
        return self.directory.name

    def missing(self) -> list[str]:
        needed = ["raw/observations.jsonl", f"events.{self.extractor}.jsonl", f"bib_tracks.{self.extractor}.json"]
        return [n for n in needed if not (self.directory / n).is_file()]

    def _load(self) -> None:
        with self._lock:
            if self._loaded:
                return
            view = json.loads((self.directory / f"bib_tracks.{self.extractor}.json").read_text(encoding="utf-8"))
            self.header = {k: v for k, v in view.items() if k != "tracks"}
            self.tracks = {t["track_id"]: t for t in view["tracks"]}
            self.timeline_times = {tid: [c["known_at"] for c in t["timeline"]] for tid, t in self.tracks.items()}
            self.attempt_times = {tid: sorted(known for _, known, _ in t["attempts"]["history"])
                                  for tid, t in self.tracks.items()}
            by_time: dict[float, list] = defaultdict(list)
            for row in _jsonl(self.directory / "raw" / "observations.jsonl"):
                by_time[row["frame_context"]["timestamp"]].append((row["track_id"], row["bbox"], row.get("state")))
            self.frame_times = sorted(by_time)
            self.persons = [by_time[t] for t in self.frame_times]
            events: dict[float, list] = defaultdict(list)
            for event in _jsonl(self.directory / f"events.{self.extractor}.jsonl"):
                events[event["attempt"]["frame"]["timestamp"]].append(event)
            self.event_times = sorted(events)
            self.events = [events[t] for t in self.event_times]
            self._loaded = True

    # -- views -----------------------------------------------------------

    def summary(self) -> dict:
        self._load()
        rows = []
        for t in self.tracks.values():
            crossings = [e for e in t.get("scene_events", []) if e["kind"] == "cross" and e["direction"] == 1]
            rows.append({"track_id": t["track_id"], "first_seen": t["presence"]["first_seen"],
                         "last_seen": t["presence"]["last_seen"], "duration": t["presence"]["duration"],
                         "status": t["status"], "leader": t["leader"], "attempts": t["attempts"]["count"],
                         "first_reading": t["first_reading"], "first_plausible": t["first_plausible"],
                         "crossed": min((e["media_time"] for e in crossings), default=None)})
        rows.sort(key=lambda r: r["first_seen"])
        return {"name": self.name, "extractor": self.extractor, "header": self.header, "tracks": rows}

    def state(self, track_id: int, known_at: float | None) -> dict:
        """Track state as known at ``known_at`` (None: end of the run), from the track view alone."""
        self._load()
        track = self.tracks[track_id]
        as_of = self.header["as_of"] if known_at is None else known_at
        index = bisect.bisect_right(self.timeline_times[track_id], as_of) - 1
        attempts = bisect.bisect_right(self.attempt_times[track_id], as_of)
        if index < 0:
            snapshot = {"leader": None, "status": "no_attempt" if attempts == 0 else "no_reading",
                        "readings": 0, "candidates": []}
        else:
            snapshot = {k: track["timeline"][index][k] for k in ("leader", "status", "readings", "candidates")}
        return {"track_id": track_id, "as_of": as_of, "attempts": attempts, **snapshot}

    def track(self, track_id: int, known_at: float | None) -> dict:
        self._load()
        track = self.tracks.get(track_id)
        if track is None:
            raise KeyError(track_id)
        return {"track": track, "state": self.state(track_id, known_at)}

    def frame(self, media_time: float, known_at: float | None) -> dict:
        """Everything at one media time: persons, nearby evidence, track states as known at ``known_at``."""
        self._load()
        index = bisect.bisect_left(self.frame_times, media_time)
        nearest = min((i for i in (index - 1, index) if 0 <= i < len(self.frame_times)),
                      key=lambda i: abs(self.frame_times[i] - media_time), default=None)
        persons = []
        if nearest is not None and abs(self.frame_times[nearest] - media_time) <= FRAME_TOLERANCE:
            for track_id, bbox, lifecycle in self.persons[nearest]:
                row = {"track_id": track_id, "bbox": bbox, "lifecycle": lifecycle}
                if track_id in self.tracks:
                    state = self.state(track_id, known_at)
                    row.update(status=state["status"], leader=state["leader"], readings=state["readings"],
                               attempts=state["attempts"])
                persons.append(row)
        evidence = []
        lo = bisect.bisect_left(self.event_times, media_time - EVIDENCE_WINDOW)
        hi = bisect.bisect_right(self.event_times, media_time + EVIDENCE_WINDOW)
        for events in self.events[lo:hi]:
            for event in events:
                attempt = event["attempt"]
                for item, assignment in zip(attempt["evidence"], event["assignments"]):
                    if item["region"] is None:
                        continue
                    evidence.append({
                        "media_time": attempt["frame"]["timestamp"], "known_at": attempt["known_at"],
                        "query_track_id": attempt["track_id"], "region": item["region"], "claim": item["claim"],
                        "text": item["hypotheses"][0]["text"] if item["hypotheses"] else None,
                        "score": item["hypotheses"][0]["score"] if item["hypotheses"] else item["region_score"],
                        "assigned_to": assignment["track_id"], "reason": assignment["reason"],
                    })
        return {"media_time": media_time,
                "frame_time": None if nearest is None else self.frame_times[nearest],
                "known_at": self.header["as_of"] if known_at is None else known_at,
                "persons": persons, "evidence": evidence}


class E2ELibrary:
    """All runs under review/e2e_runs that have a track view."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._runs: dict[tuple[str, str], E2ERun] = {}

    def runs(self) -> list[dict]:
        out = []
        for view in sorted(self.root.glob("*/bib_tracks.*.json")):
            extractor = view.name[len("bib_tracks."):-len(".json")]
            if "." in extractor:        # frozen earlier versions such as bib_tracks.doctr.v1.json
                continue
            run = self.get(view.parent.name, extractor)
            config = json.loads((view.parent / "config.json").read_text(encoding="utf-8"))
            out.append({"name": run.name, "extractor": extractor, "video": config["video"],
                        "missing": run.missing()})
        return out

    def get(self, name: str, extractor: str) -> E2ERun:
        key = (name, extractor)
        if key not in self._runs:
            directory = (self.root / name).resolve()
            if directory.parent != self.root.resolve() or not directory.is_dir():
                raise KeyError(name)
            self._runs[key] = E2ERun(directory, extractor)
        return self._runs[key]
