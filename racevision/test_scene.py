"""Scene zones and lines (racevision/scene.py); no models, no video."""

import json
import tempfile
import unittest
from pathlib import Path

from .scene import Line, Scene, Zone, zone_events

CHUTE = Zone("kanal", ((100, 0), (200, 0), (300, 400), (0, 400)))
FINISH = Line("ziel", (0, 100), (300, 100))
SCENE = Scene("test", (CHUTE,), (FINISH,))


def box(foot_x, foot_y):
    return (foot_x - 10, foot_y - 80, foot_x + 10, foot_y)


class TestScene(unittest.TestCase):
    def test_polygon_contains(self):
        self.assertTrue(CHUTE.contains((150, 200)))
        self.assertFalse(CHUTE.contains((20, 50)))

    def test_crossing_time_and_direction(self):
        events = zone_events(SCENE, [(2.0, box(150, 150)), (1.0, box(150, 50))])   # unsorted on purpose
        cross = [e for e in events if e["kind"] == "cross"]
        self.assertEqual(len(cross), 1)
        self.assertAlmostEqual(cross[0]["media_time"], 1.5)
        self.assertEqual(cross[0]["direction"], 1)                                # towards larger y
        back = [e for e in zone_events(SCENE, [(1.0, box(150, 150)), (2.0, box(150, 50))]) if e["kind"] == "cross"]
        self.assertEqual(back[0]["direction"], -1)

    def test_enter_and_leave_keep_the_whole_history(self):
        events = zone_events(SCENE, [(0.0, box(20, 50)), (1.0, box(150, 200)), (2.0, box(20, 30))])
        self.assertEqual([(e["kind"], e["media_time"]) for e in events if e["kind"] != "cross"],
                         [("enter", 1.0), ("leave", 2.0)])

    def test_load(self):
        path = Path(tempfile.mkdtemp()) / "scene.json"
        path.write_text(json.dumps({"name": "test", "zones": [{"name": "kanal", "polygon": [[100, 0], [200, 0], [300, 400], [0, 400]]}],
                                    "lines": [{"name": "ziel", "a": [0, 100], "b": [300, 100]}]}))
        self.assertEqual(Scene.load(path), SCENE)


if __name__ == "__main__":
    unittest.main()
