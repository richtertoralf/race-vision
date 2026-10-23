"""Linux resource samples, including source-free startup and missing sensors."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from .resources import ResourceUsage


class TestResourceUsage(unittest.TestCase):
    def test_cpu_deltas_rss_memory_and_cpu_sensor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "self").mkdir()
            (root / "self/statm").write_text("2000 100 0 0 0 0 0\n")
            (root / "meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
            # ACPI/board sensors must not be labelled as CPU temperature.
            for name, kind, temperature in (("thermal_zone0", "acpitz", "25000"),
                                            ("thermal_zone1", "x86_pkg_temp", "53500")):
                zone = root / name
                zone.mkdir()
                (zone / "type").write_text(kind)
                (zone / "temp").write_text(temperature)
            usage = ResourceUsage(root, root)
            with patch("racevision.resources.time.monotonic", side_effect=[10, 12]), \
                 patch("racevision.resources.os.times", side_effect=[SimpleNamespace(user=1, system=0),
                                                                      SimpleNamespace(user=4, system=1)]), \
                 patch("racevision.resources.os.sysconf", return_value=1024):
                (root / "stat").write_text("cpu 100 0 0 900 0 0 0 0 1000 1000\n")
                first = usage.sample()
                self.assertIsNone(first["host"]["cpu_percent"])
                (root / "stat").write_text("cpu 200 0 0 1000 0 0 0 0 9000 9000\n")
                sample = usage.sample()
            self.assertEqual(sample["host"]["cpu_percent"], 50)
            self.assertEqual(sample["process"]["cpu_percent"], 200)  # Two fully used logical cores.
            self.assertEqual(sample["host"]["memory_percent"], 75)
            self.assertEqual(sample["host"]["memory_used_bytes"], 750 * 1024)
            self.assertEqual(sample["process"]["memory_rss_bytes"], 100 * 1024)
            self.assertEqual(sample["process"]["memory_percent"], 10)
            self.assertEqual(sample["host"]["cpu_temperature_c"], 53.5)

    def test_missing_or_malformed_linux_values_do_not_break_the_service(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            usage = ResourceUsage(root, root)
            for content in (None, "not a cpu counter"):
                if content is not None:
                    (root / "stat").write_text(content)
                    (root / "meminfo").write_text("MemTotal: invalid\nMemAvailable: invalid\n")
                sample = usage.sample()
                for key in ("cpu_percent", "memory_percent", "memory_used_bytes", "cpu_temperature_c"):
                    self.assertIsNone(sample["host"][key])
                self.assertIsNone(sample["process"]["memory_rss_bytes"])


if __name__ == "__main__":
    unittest.main()
