"""Check the 4K sky projection with a small direction-encoded test sphere."""

from math import cos, pi, sin
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from maps.awoken.materials import SKY_ANGLES, TEMPLE_SKY_SIZE, _project_sky, decode, encode


class AwokenSkyTests(unittest.TestCase):
    def test_temple_sky_contract(self):
        self.assertEqual(TEMPLE_SKY_SIZE, 4096)
        self.assertEqual(set(SKY_ANGLES), {"rt", "bk", "lf", "ft", "up", "dn"})

    @unittest.skipUnless(os.environ.get("BSPHARNESS_INTEGRATION") == "1" and shutil.which("ffmpeg"),
                         "requires the optional FFmpeg asset tool and integration tests")
    def test_quake_face_orientation_and_edges(self):
        # Grayscale avoids dependence on FFmpeg's RGB conversion matrix.
        # Distinct weights on all three axes detect flips and pole rotations.
        def value(x, y, z):
            return round(105 + 40*x + 32*y + 22*z)

        pixels = bytearray()
        for j in range(128):
            lat = pi * (0.5 - (j + 0.5)/128)
            for i in range(256):
                lon = 2*pi * ((i + 0.5)/256 - 0.5)
                level = value(cos(lon)*cos(lat), sin(lon)*cos(lat), sin(lat))
                pixels.extend((level, level, level, 255))
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/"sphere.png"
            encode(source, 256, 128, pixels)
            size = 64
            samples = {}
            for name, (yaw, pitch) in SKY_ANGLES.items():
                face = Path(directory)/(name+".png")
                _project_sky(source, face, size, yaw, pitch)
                rgb = decode(face, size, size)
                for row in (0, 16, 32, 48, 63):
                    for col in (0, 16, 32, 48, 63):
                        s, t = 2*(col+0.5)/size-1, 1-2*(row+0.5)/size
                        direction = {"rt":(1,-s,t), "lf":(-1,s,t), "bk":(s,1,t),
                                     "ft":(-s,-1,t), "up":(-t,-s,1), "dn":(t,-s,-1)}[name]
                        length = (1+s*s+t*t)**0.5
                        expected = value(*(d/length for d in direction))
                        actual = rgb[(size*row+col)*4]
                        samples.setdefault(expected, []).append(actual)
            # Daylight grading shifts gray levels. Corresponding rays must
            # still have the same intensity and preserve the input gradient.
            offsets = [v - 0.90*k for k, levels in samples.items() for v in levels]
            shift = sum(offsets)/len(offsets)
            self.assertGreater(shift, 0)
            for expected, values in samples.items():
                self.assertLessEqual(max(values)-min(values), 5)
                self.assertAlmostEqual(sum(values)/len(values), 0.90*expected+shift, delta=4)
