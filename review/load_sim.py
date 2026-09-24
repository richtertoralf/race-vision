#!/usr/bin/env python3
"""Backlog simulation for BIB extraction load (docs/BIB_EVIDENCE.md, "Momente sichern").

    .venv/bin/python review/load_sim.py

No inference: arrivals are the media times of the attempts a planning
strategy would request in the crosslauf run (from the dense study), service
time is the measured docTR time per attempt on the development VM. A single
worker processes pending moments; the simulation reports backlog, deadline
misses for a consumer delay D and recovery after peaks. FIFO order is used:
it does not change total work, only which moments wait.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dense_study as ds  # noqa: E402

SERVICE_S = 8560 / 4408          # measured: dense extraction, single process, all cores
DELAYS = (15.0, 60.0)


def simulate(arrivals: list[float], service: float, delay: float) -> dict:
    arrivals = sorted(arrivals)
    free_at = 0.0
    backlog_peak = 0
    missed = 0
    lateness = []
    queue_since = None
    recoveries = []
    for index, t in enumerate(arrivals):
        start = max(t, free_at)
        if start > t and queue_since is None:
            queue_since = t
        if start <= t and queue_since is not None:
            recoveries.append(t - queue_since)
            queue_since = None
        finish = start + service
        free_at = finish
        lateness.append(finish - t)
        if finish - t > delay:
            missed += 1
        # pending = arrivals already in but not yet started
        waiting = sum(1 for a in arrivals[index:] if a <= start)
        backlog_peak = max(backlog_peak, waiting)
    lateness.sort()
    return {"attempts": len(arrivals), "missed_deadline": missed,
            "median_latency_s": round(lateness[len(lateness) // 2], 1),
            "max_latency_s": round(lateness[-1], 1), "peak_waiting": backlog_peak,
            "recoveries": len(recoveries), "max_recovery_s": round(max(recoveries, default=0.0), 1)}


def main() -> int:
    runner = ds.Runner(0.0)
    reference = runner.evaluate(list(runner.attempts))
    sets = ds.strategies(runner, reference)
    span = max(a.frame.timestamp for a in runner.attempts) - min(a.frame.timestamp for a in runner.attempts)
    out = {"service_s": round(SERVICE_S, 3), "capacity_per_s": round(1 / SERVICE_S, 3), "span_s": round(span, 1),
           "strategies": {}}
    for name in ("B", "N", "NR", "G-S", "F5-S", "F10-S"):
        arrivals = [a.frame.timestamp for a in sets[name]]
        rate = len(arrivals) / span
        block = {"arrival_rate_per_s": round(rate, 3), "load_factor": round(rate * SERVICE_S, 2)}
        for workers in (1, 4):
            for delay in DELAYS:
                block[f"workers{workers}_D{int(delay)}"] = simulate(arrivals, SERVICE_S / workers, delay)
        # busiest minute
        per_minute = {}
        for t in arrivals:
            per_minute[int(t // 60)] = per_minute.get(int(t // 60), 0) + 1
        block["busiest_minute_attempts"] = max(per_minute.values())
        block["busiest_minute_load_factor_1worker"] = round(max(per_minute.values()) * SERVICE_S / 60, 2)
        out["strategies"][name] = block
    (ds.DENSE / "load_sim.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
