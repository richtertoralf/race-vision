"""Small Linux host/process samples for the existing live telemetry ticker."""

from __future__ import annotations

import os
import time
from pathlib import Path


class ResourceUsage:
    def __init__(self, proc: Path = Path("/proc"), thermal: Path = Path("/sys/class/thermal")) -> None:
        self.proc, self.thermal = proc, thermal
        self._previous = None

    @staticmethod
    def _read(path: Path) -> str:
        try:
            return path.read_text()
        except OSError:
            return ""

    def sample(self) -> dict:
        """CPU deltas since the previous sample; unavailable values stay None.

        Host CPU is 0-100% of the machine. Process CPU is 100% per logical
        core and includes all threads, but no child processes. RAM is RSS.
        """
        now = time.monotonic()
        process_time = os.times()
        process_cpu = process_time.user + process_time.system
        host = {"cpu_percent": None, "memory_percent": None,
                "memory_used_bytes": None, "memory_total_bytes": None, "cpu_temperature_c": None}
        process = {"pid": os.getpid(), "cpu_percent": None,
                   "memory_rss_bytes": None, "memory_percent": None}
        cpu = self._read(self.proc / "stat").splitlines()
        try:
            fields = [int(v) for v in cpu[0].split()[1:9]]
            total, idle = sum(fields), fields[3] + fields[4]
            if self._previous is not None:
                previous_time, previous_cpu, previous_total, previous_idle = self._previous
                if total > previous_total:
                    host["cpu_percent"] = round(max(0, min(100, 100 *
                        (1 - (idle - previous_idle) / (total - previous_total)))), 1)
                if now > previous_time:
                    process["cpu_percent"] = round(max(0, 100 *
                        (process_cpu - previous_cpu) / (now - previous_time)), 1)
            self._previous = (now, process_cpu, total, idle)
        except (IndexError, ValueError):
            self._previous = None

        memory = {}
        for line in self._read(self.proc / "meminfo").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:"):
                try:
                    memory[parts[0]] = int(parts[1]) * 1024
                except ValueError:
                    pass
        total_memory, available = memory.get("MemTotal:"), memory.get("MemAvailable:")
        if total_memory and available is not None:
            used = max(0, total_memory - available)
            host.update(memory_total_bytes=total_memory, memory_used_bytes=used,
                        memory_percent=round(100 * used / total_memory, 1))
        try:
            rss = int(self._read(self.proc / "self/statm").split()[1]) * os.sysconf("SC_PAGE_SIZE")
            process.update(memory_rss_bytes=rss,
                           memory_percent=round(100 * rss / total_memory, 1) if total_memory else None)
        except (IndexError, ValueError, OSError):
            pass

        try:
            zones = sorted(self.thermal.glob("thermal_zone*"))
        except OSError:
            zones = []
        for zone in zones:
            kind = self._read(zone / "type").strip().lower()
            if kind not in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal", "cpu", "k10temp"):
                continue
            try:
                host["cpu_temperature_c"] = round(float(self._read(zone / "temp")) / 1000, 1)
                break
            except ValueError:
                pass
        return {"sampled_at": time.time(), "host": host, "process": process}
