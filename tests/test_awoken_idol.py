"""The idol over the waterfall stays original, bounded and out of play."""

import unittest

from maps.awoken import idol


class AwokenIdolTests(unittest.TestCase):
    def test_mask_is_lit_and_shoulders_step_down_below_the_horns(self):
        groups = idol.idol()
        mantle = groups["mantle"]
        peaks = [round(max(p[2] for p in b.vertices),6) for b in mantle]
        self.assertEqual(peaks[::2],peaks[1::2])
        self.assertEqual(len(set(peaks)),3)
        self.assertEqual(peaks,sorted(peaks,reverse=True))
        self.assertGreater(int(idol.light("insets")["_minlight"]),
                           int(idol.light("mask")["_minlight"]))
        self.assertGreater(int(idol.light("mask")["_minlight"]),
                           int(idol.light("cowls")["_minlight"]))
        eyes = groups["insets"][:2]
        self.assertEqual(len(eyes),2)
        def side(eye):
            x,y,_ = eye.interior
            return (x-idol.LIP[0]+y-idol.LIP[1])*idol.S
        self.assertAlmostEqual(side(eyes[0]),-side(eyes[1]))

    def test_streams_clear_the_lip_and_reach_the_grate(self):
        from maps.awoken.particles import CASCADE, ambient_effects
        ribbon = dict((s.split()[0],s.split()[1:]) for s in ambient_effects()["ribbon"])
        seconds = float(ribbon["die"][0])
        dz = float(ribbon["velbias"][2])*seconds-float(ribbon["gravity"][0])*seconds**2/2
        for x,y,z in CASCADE["ribbon"]:
            self.assertGreater(x-y,-848)
            self.assertAlmostEqual(z,idol.FOOT,delta=8)
            self.assertAlmostEqual(z+dz,-576,delta=3)
        self.assertTrue(all(z<idol.FOOT+2 for _,_,z in CASCADE["spindrift"]))

    def test_model_is_symmetric_and_fits_between_the_fall_and_the_sky(self):
        groups = idol.idol()
        points = [v for brushes in groups.values() for b in brushes for v in b.vertices]
        self.assertLess(max(p[2] for p in points),idol.SKY)
        self.assertGreater(min(p[2] for p in points),-262)
        across = [((p[0]-idol.LIP[0])+(p[1]-idol.LIP[1]))*idol.S for p in points]
        self.assertAlmostEqual(max(across),-min(across),delta=1.5)
        self.assertLess(max(across),115)
        # The horns are the highest thing on it, and the belly hangs lowest.
        top = lambda name:max(v[2] for b in groups[name] for v in b.vertices)
        self.assertTrue(max(groups,key=top).startswith("horns"))
        low = lambda name:min(v[2] for b in groups[name] for v in b.vertices)
        self.assertTrue(all(low("belly")<=low(name) for name in groups))

    def test_model_uses_existing_surfaces_and_is_reproducible(self):
        first,second = idol.idol(),idol.idol()
        self.assertEqual({k:[b.interior for b in v] for k,v in first.items()},
                         {k:[b.interior for b in v] for k,v in second.items()})
        self.assertLessEqual({f.texture for v in first.values() for b in v for f in b.faces},
                             {"aw_iron","aw_metal","aw_worn","skip"})


if __name__=="__main__":
    unittest.main()
