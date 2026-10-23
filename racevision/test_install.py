"""install.sh / upgrade.sh / uninstall.sh / race-vision CLI in a staging prefix (docs/INSTALLATION.md).

Runs the real scripts with RACE_VISION_PREFIX and RACE_VISION_TEST_MODE=1:
no root, no apt, no users, no systemd, and the Python environment is a link
to the development .venv. What is tested: which files land where, that
operator configuration survives, that a second install refuses, that an
upgrade swaps and a failed one rolls back, and what uninstall leaves behind.
The real system path (sudo, systemd, pip) is validated separately.
"""

import os
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ("racevision", "race-vision", "upgrade.sh", "uninstall.sh", "VERSION", "requirements.txt",
           "requirements-ocr.txt", "config", "systemd", "tools", "README.md", "THIRD_PARTY.md")


class TestInstallLifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rv-install-"))
        self.prefix = self.tmp / "root"
        self.env = dict(os.environ, RACE_VISION_PREFIX=str(self.prefix), RACE_VISION_TEST_MODE="1",
                        RACE_VISION_TEST_VENV=str(ROOT / ".venv"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, *command, ok=True, env=None):
        result = subprocess.run([str(c) for c in command], capture_output=True, text=True, env=env or self.env,
                                timeout=300)
        output = result.stdout + result.stderr
        if ok:
            self.assertEqual(result.returncode, 0, output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
        return output

    def source_with_version(self, version: str) -> Path:
        source = self.tmp / f"src-{version}"
        source.mkdir()
        for item in RUNTIME:
            path = ROOT / item
            (shutil.copytree if path.is_dir() else shutil.copy2)(path, source / item)
        (source / "VERSION").write_text(version + "\n")
        return source

    def test_install_upgrade_rollback_uninstall(self):
        p = self.prefix
        opt, etc, state = p / "opt/race-vision", p / "etc/race-vision", p / "var/lib/race-vision"
        cli, unit = p / "usr/local/bin/race-vision", p / "etc/systemd/system/race-vision.service"
        installed_version = (ROOT / "VERSION").read_text().strip()

        out = self.run_script(ROOT / "install.sh")
        self.assertIn("Konfiguration angelegt", out)
        self.assertIn("WICHTIG: DIENST UND AUTOSTART SIND NOCH NICHT AKTIVIERT", out)
        self.assertIn("Nach einem Rechnerneustart startet Race Vision noch NICHT automatisch.", out)
        self.assertIn("sudo systemctl enable --now race-vision.service", out)
        self.assertIn("race-vision --status", out)
        self.assertIn("Autostart: enabled", out)
        self.assertIn("Ohne Schritt 3 bleibt der Autostart deaktiviert.", out)
        self.assertNotIn("[test] systemctl enable", out)
        self.assertNotIn("[test] systemctl start", out)
        for path in (opt / "VERSION", opt / "BUILD", opt / "racevision/live.py",
                     opt / "racevision/operator_status.py",
                     opt / "racevision/static/monitor.html", opt / "racevision/static/monitor.js",
                     opt / "racevision/static/monitor.css", etc / "race-vision.yml",
                     etc / ".managed-by-race-vision", state / "runs", unit):
            self.assertTrue(path.exists(), path)
        self.assertTrue(cli.is_symlink())
        self.assertEqual(list(opt.glob("racevision/test_*.py")), [])      # no tests in the runtime
        self.assertIn(f"race-vision {installed_version} (commit", self.run_script(cli, "--version"))
        self.assertIn("--status", self.run_script(cli, "--help"))

        # A second install never overwrites.
        self.assertIn("existiert bereits", self.run_script(ROOT / "install.sh", ok=False))

        # The operator edits the configuration; upgrades keep it byte for byte.
        config = etc / "race-vision.yml"
        edited = config.read_text().replace("id: finish01", "id: cam-north")
        config.write_text(edited)

        out = self.run_script(cli, "--upgrade", "--source", self.source_with_version("9.0.0"))
        self.assertIn(f"Upgrade erfolgreich: {installed_version} -> 9.0.0", out)
        self.assertEqual((opt / "VERSION").read_text().strip(), "9.0.0")
        self.assertIn('"source": "upgrade.sh"', (opt / "BUILD").read_text())
        self.assertEqual(config.read_text(), edited)
        self.assertEqual([x.name for x in p.glob("opt/race-vision.*")], [])   # no staging or rollback left
        # A source without git provenance is rebuilt instead of silently skipped.
        self.assertIn("Upgrade erfolgreich", self.run_script(cli, "--upgrade", "--source", self.source_with_version_again("9.0.0")))

        # A failure after the swap restores the previous runtime.
        fail_env = dict(self.env, RACE_VISION_TEST_FAIL_AFTER_SWAP="1")
        out = self.run_script(cli, "--upgrade", "--source", self.source_with_version("9.1.0"), ok=False, env=fail_env)
        self.assertIn("Rollback", out)
        self.assertEqual((opt / "VERSION").read_text().strip(), "9.0.0")

        # A configuration the new version cannot read stops the upgrade before the swap; nothing is rewritten.
        config.write_text(edited + "\nunknown_section: {}\n")
        broken = config.read_text()
        out = self.run_script(cli, "--upgrade", "--source", self.source_with_version("9.2.0"), ok=False)
        self.assertIn("passt nicht zur neuen Version", out)
        self.assertEqual((opt / "VERSION").read_text().strip(), "9.0.0")
        self.assertEqual(config.read_text(), broken)

        # The same for a device this installation cannot use (CPU torch, analysis.device: cuda).
        import torch

        if not torch.cuda.is_available():
            config.write_text(edited.replace("analysis:\n  device: cpu", "analysis:\n  device: cuda"))
            self.assertIn("device: cuda", config.read_text())
            out = self.run_script(cli, "--upgrade", "--source", self.source_with_version("9.3.0"), ok=False)
            self.assertIn("CUDA is not available", out)
            self.assertEqual((opt / "VERSION").read_text().strip(), "9.0.0")
        config.write_text(edited)

        # Uninstall keeps configuration and run data; a new install adopts them; --purge removes all.
        (state / "runs" / "keep.txt").write_text("run data")
        out = self.run_script(opt / "uninstall.sh")
        self.assertIn("Erhalten bleiben", out)
        self.assertFalse(opt.exists() or cli.exists() or unit.exists())
        self.assertTrue((state / "runs/keep.txt").exists())
        self.assertIn("bleibt unverändert", self.run_script(ROOT / "install.sh"))
        self.assertEqual(config.read_text(), edited)
        self.run_script(ROOT / "uninstall.sh", "--purge")
        self.assertFalse(opt.exists() or etc.exists() or state.exists())
        self.assertTrue((ROOT / ".venv/bin/python").exists())              # the linked venv is untouched

    def source_with_version_again(self, version: str) -> Path:
        return self.tmp / f"src-{version}"

    def test_same_version_new_commit_upgrades_then_identical_commit_skips(self):
        source = self.source_with_version("0.1.3")

        def git(*args):
            return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

        git("init", "-q")
        git("config", "user.name", "Upgrade Test")
        git("config", "user.email", "upgrade@example.invalid")
        git("add", ".")
        git("commit", "-qm", "Initial runtime")
        first = git("rev-parse", "HEAD")
        # Install scripts are not runtime files; install from ROOT, then use the
        # upgrade path to establish the fixture's first revision.
        self.run_script(ROOT / "install.sh")
        cli = self.prefix / "usr/local/bin/race-vision"
        self.run_script(cli, "--upgrade", "--source", source)
        opt = self.prefix / "opt/race-vision"
        config = self.prefix / "etc/race-vision/race-vision.yml"
        original_config = config.read_bytes()
        (source / "README.md").write_text("New commit with unchanged version\n")
        git("add", "README.md")
        git("commit", "-qm", "Same-version correction")
        second = git("rev-parse", "HEAD")
        self.assertNotEqual(first, second)
        out = self.run_script(cli, "--upgrade", "--source", source)
        self.assertIn("Upgrade erfolgreich: 0.1.3 -> 0.1.3", out)
        self.assertEqual(json.loads((opt / "BUILD").read_text())["commit"], second)
        self.assertEqual(config.read_bytes(), original_config)
        self.assertIn("Bereits aktuell", self.run_script(cli, "--upgrade", "--source", source))
        # Legacy abbreviated BUILD revisions still identify an identical runtime.
        build = json.loads((opt / "BUILD").read_text())
        build["commit"] = second[:7]
        (opt / "BUILD").write_text(json.dumps(build))
        self.assertIn("Bereits aktuell", self.run_script(cli, "--upgrade", "--source", source))
        (source / "README.md").write_text("Uncommitted operator correction\n")
        self.assertIn("Upgrade erfolgreich", self.run_script(cli, "--upgrade", "--source", source))
        self.assertTrue(json.loads((opt / "BUILD").read_text())["dirty"])

    def env_with_python(self, version: str) -> dict:
        """The staging environment with a python3 on PATH that reports ``version``."""
        shim = self.tmp / f"python-{version}"
        shim.mkdir()
        (shim / "python3").write_text(f"#!/bin/sh\necho {version}\n")
        (shim / "python3").chmod(0o755)
        return dict(self.env, PATH=f"{shim}{os.pathsep}{os.environ['PATH']}")

    def test_unsupported_python_stops_before_any_change(self):
        for version in ("3.11", "3.15"):
            out = self.run_script(ROOT / "install.sh", ok=False, env=self.env_with_python(version))
            self.assertIn(f"Python {version}", out)
            self.assertIn("wird nicht unterstützt", out)
            self.assertIn("torch==", out)                                  # names the pinned wheels
            self.assertFalse(self.prefix.exists(), out)                    # nothing created

    def test_failed_environment_build_removes_this_runs_paths(self):
        env = dict(self.env)
        del env["RACE_VISION_TEST_VENV"]                                   # rv_build_venv fails here
        out = self.run_script(ROOT / "install.sh", ok=False, env=env)
        self.assertIn("entferne die in diesem Lauf angelegten Dateien", out)
        for path in ("opt/race-vision", "etc/race-vision", "var/lib/race-vision", "usr/local/bin/race-vision",
                     "etc/systemd/system/race-vision.service"):
            self.assertFalse((self.prefix / path).exists(), path)
        self.run_script(ROOT / "install.sh")                               # a new attempt starts clean

    def test_unsupported_python_stops_upgrade_before_staging(self):
        self.run_script(ROOT / "install.sh")
        opt = self.prefix / "opt/race-vision"
        before = (opt / "VERSION").read_text()
        out = self.run_script(opt / "upgrade.sh", "--source", self.source_with_version("9.0.0"), ok=False,
                              env=self.env_with_python("3.11"))
        self.assertIn("wird nicht unterstützt", out)
        self.assertEqual((opt / "VERSION").read_text(), before)
        self.assertEqual([x.name for x in self.prefix.glob("opt/race-vision.*")], [])


class TestTorchPins(unittest.TestCase):
    """The installer takes torch/torchvision from the requirements; they must be a matching pair."""

    def test_pins_come_from_requirements_and_match_the_environment(self):
        from importlib.metadata import requires, version

        out = subprocess.run(["bash", "-c", 'source tools/install-lib.sh && rv_torch_packages .'], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        pins = dict(line.split("==") for line in out.split())
        self.assertEqual(set(pins), {"torch", "torchvision"})
        self.assertNotRegex((ROOT / "tools/install-lib.sh").read_text(), r"torch(vision)?==\d")  # one place
        # The development .venv (also the environment of the staging tests) is built from these pins.
        self.assertEqual(version("torch").split("+")[0], pins["torch"])
        self.assertEqual(version("torchvision").split("+")[0], pins["torchvision"])
        self.assertIn(f"torch=={pins['torch']}", [re.sub(r"[\s()]", "", r) for r in requires("torchvision")])


if __name__ == "__main__":
    unittest.main()
