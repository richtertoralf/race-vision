"""install.sh / upgrade.sh / uninstall.sh / race-vision CLI in a staging prefix (docs/INSTALLATION.md).

Runs the real scripts with RACE_VISION_PREFIX and RACE_VISION_TEST_MODE=1:
no root, no apt, no users, no systemd, and the Python environment is a link
to the development .venv. What is tested: which files land where, that
operator configuration survives, that a second install refuses, that an
upgrade swaps and a failed one rolls back, and what uninstall leaves behind.
The real system path (sudo, systemd, pip) is validated separately.
"""

import os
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
        for path in (opt / "VERSION", opt / "BUILD", opt / "racevision/live.py", etc / "race-vision.yml",
                     etc / ".managed-by-race-vision", state / "runs", unit):
            self.assertTrue(path.exists(), path)
        self.assertTrue(cli.is_symlink())
        self.assertEqual(list(opt.glob("racevision/test_*.py")), [])      # no tests in the runtime
        self.assertIn(f"race-vision {installed_version} (commit", self.run_script(cli, "--version"))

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
        self.assertIn("Bereits aktuell", self.run_script(cli, "--upgrade", "--source", self.source_with_version_again("9.0.0")))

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


if __name__ == "__main__":
    unittest.main()
