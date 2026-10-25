"""LFS identity parsing and inventory, without network or existing repository changes."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review.experiment_storage_audit import inventory, pointer


class TestStorageAudit(unittest.TestCase):
    def test_pointer_identity_and_non_pointer(self):
        raw = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"a"*64 + b"\nsize 123\n"
        self.assertEqual(pointer(raw), {"oid": "a"*64, "size": 123})
        self.assertIsNone(pointer(b"An ordinary document\n"))

    def test_invalid_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            pointer(b"version https://git-lfs.github.com/spec/v1\noid sha256:bad\nsize 1\n")

    def test_two_paths_share_one_payload_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            def run(*args):
                return subprocess.check_output(["git", "-C", tmp, *args], stderr=subprocess.DEVNULL)
            run("init", "-q")
            raw = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "a"*64 + "\nsize 123\n"
            for name in ("one.bin", "two.bin"):
                (Path(tmp)/name).write_text(raw)
            (Path(tmp)/"ordinary.md").write_text("Small document")
            run("add", ".")
            run("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
            with patch("review.experiment_storage_audit.git", side_effect=run):
                commits, objects = inventory(["HEAD"])
            self.assertEqual(len(objects), 1)
            self.assertEqual(len(objects[0]["references"]), 2)
            self.assertEqual(len(commits["HEAD"]), 40)


if __name__ == "__main__":
    unittest.main()
