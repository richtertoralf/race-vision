"""Byte ranges and ffprobe numbers of the shared media helpers (racevision/media.py)."""
import unittest

from racevision import media


class TestParseRange(unittest.TestCase):
    def test_ranges(self):
        cases = {None: (0, 99, False), "bytes=0-9": (0, 9, True), "bytes=90-": (90, 99, True),
                 "bytes=-10": (90, 99, True), "bytes=50-500": (50, 99, True), "bytes=-500": (0, 99, True)}
        for header, expected in cases.items():
            with self.subTest(header=header):
                self.assertEqual(media.parse_range(header, 100), expected)

    def test_unsatisfiable(self):
        for header in ("bytes=-", "bytes=-0", "bytes=100-", "bytes=9-3", "items=0-1", "bytes=a-b"):
            with self.subTest(header=header), self.assertRaises(ValueError):
                media.parse_range(header, 100)


class TestNumber(unittest.TestCase):
    def test_fractions_and_defaults(self):
        self.assertAlmostEqual(media.number("30000/1001"), 29.97, places=2)
        self.assertEqual(media.number("25"), 25.0)
        self.assertEqual(media.number("N/A"), 0.0)
        self.assertEqual(media.number("0/0", 1.0), 1.0)
        self.assertIsNone(media.number(None, None))


if __name__ == "__main__":
    unittest.main()
