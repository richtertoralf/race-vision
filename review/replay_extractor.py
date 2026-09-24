"""Replays stored BibAttempts behind the BibExtractor protocol (offline evaluation only).

The attempts of an earlier run are looked up by (track, media time); the
producer is the original one (e.g. docTR), because that is where the
evidence came from -- the replay is only transport. Pixels of the query are
ignored. A query without a stored attempt raises ``NotInReplay`` so that the
caller can report it instead of mistaking it for "no hit".
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from racevision.bib_evidence import BibAttempt, BibQuery  # noqa: E402


class NotInReplay(KeyError):
    pass


class ReplayExtractor:
    def __init__(self, attempts_path: Path) -> None:
        self._cache: dict[tuple[int, float], BibAttempt] = {}
        with attempts_path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    attempt = BibAttempt.from_dict(json.loads(line))
                    self._cache[(attempt.track_id, round(attempt.frame.timestamp, 3))] = attempt
        self.producer = next(iter(self._cache.values())).producer if self._cache else None

    def has(self, track_id: int, media_time: float) -> bool:
        return (track_id, round(media_time, 3)) in self._cache

    def extract(self, queries: Sequence[BibQuery]) -> list[BibAttempt]:
        out = []
        for query in queries:
            stored = self._cache.get((query.track_id, round(query.frame.timestamp, 3)))
            if stored is None:
                raise NotInReplay((query.track_id, query.frame.timestamp))
            out.append(replace(stored, known_at=None))
        return out
