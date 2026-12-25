"""Tests for smooth 60fps Catmull-Rom QSS-M flythrough capture helpers."""

from pathlib import Path
import tempfile
import unittest

from bspharness import box
from bspharness.flythrough import (
    EYE_HEIGHT,
    build_configs,
    check_clearance,
    look_angles,
    sample_waypoints,
    sort_screenshots,
)


class FlythroughTests(unittest.TestCase):
    def test_sample_waypoints_interpolates_smoothly_without_euler_wrap_snaps(self):
        waypoints = [
            {"eye": [0, 0, 100], "target": [100, -10, 100], "seconds": 0.5},
            {"eye": [0, 0, 100], "target": [100, 10, 100], "seconds": 0.5},
            {"eye": [0, 0, 100], "target": [100, 30, 100], "seconds": 0.0},
        ]
        frames = sample_waypoints(waypoints, fps=60)
        self.assertEqual(len(frames), 61)
        # Crossing yaw=0 between -5.7 deg and +5.7 deg stays continuous via target spline.
        mid_eye, mid_ang, _ = frames[15]
        self.assertAlmostEqual(mid_eye[2], 100.0, places=4)
        self.assertTrue(mid_ang[1] < 10.0 or mid_ang[1] > 350.0)
        self.assertAlmostEqual(look_angles((0, 0, 0), (100, 0, -100))[0], 45.0, places=3)

    def test_check_clearance_flags_wall_grazes_and_accepts_clear_paths(self):
        wall = box(100, -64, 0, 132, 64, 128, texture="stone")
        clear = [((60, 0, 64), (0, 0, 0), (100, 0, 64))]
        grazing = [((88, 0, 64), (0, 0, 0), (100, 0, 64))]
        self.assertEqual(check_clearance(clear, [wall], clearance=18.0), [])
        hits = check_clearance(grazing, [wall], clearance=18.0)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][0], 0)

    def test_build_configs_chains_chunks_offsets_eye_height_and_paces_renderer(self):
        waypoints = [
            {"eye": [0, 0, 100], "target": [100, 0, 100], "seconds": 2.5},
            {"eye": [200, 0, 100], "target": [300, 0, 100], "seconds": 0.0},
        ]
        frames = sample_waypoints(waypoints, fps=60)
        configs = build_configs(frames, fps=60, pace_fps=16, warmup_seconds=1.0, chunk_frames=120)
        self.assertIn("fly_init.cfg", configs)
        self.assertIn("fly_00.cfg", configs)
        self.assertIn("fly_01.cfg", configs)
        init = configs["fly_init.cfg"]
        self.assertIn("host_maxfps 16", init)
        self.assertIn("host_framerate 0.016666667", init)
        self.assertIn(f"setpos 0.00 0.00 {100.0 - EYE_HEIGHT:.2f}", init)
        self.assertIn("exec fly_01.cfg", configs["fly_00.cfg"])
        self.assertIn("FLYTHROUGH_COMPLETE", configs["fly_01.cfg"])

    def test_sort_screenshots_orders_same_second_suffixes_numerically(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = [
                "qssm_awoken_b1_12-24-2026-212011_10.png",
                "qssm_awoken_b1_12-24-2026-212011_2.png",
                "qssm_awoken_b1_12-24-2026-212011.png",
                "qssm_awoken_b1_12-24-2026-212012.png",
                "qssm_awoken_b1_12-24-2026-212011_9.png",
            ]
            for name in names:
                (root / name).write_bytes(b"")
            ordered = [p.name for p in sort_screenshots(root)]
            self.assertEqual(ordered, [
                "qssm_awoken_b1_12-24-2026-212011.png",
                "qssm_awoken_b1_12-24-2026-212011_2.png",
                "qssm_awoken_b1_12-24-2026-212011_9.png",
                "qssm_awoken_b1_12-24-2026-212011_10.png",
                "qssm_awoken_b1_12-24-2026-212012.png",
            ])


if __name__ == "__main__":
    unittest.main()
