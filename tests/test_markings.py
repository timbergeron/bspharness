import unittest

from bspharness.markings import check_markings
from bspharness.seams import Surface

# A 16 x 8 m court at 32 units per metre, with 5 cm lines inside the boundary.
BOXES = [[[-8,-4],[-7.95,4]],[[7.95,-4],[8,4]],[[-7.95,-4],[7.95,-3.95]],[[-7.95,3.95],[7.95,4]]]


def strip(x0, y0, x1, y1, slope=0.0, normal=(0,0,1), texture="line"):
    points = tuple((x,y,x*slope) for x,y in ((x0,y0),(x0,y1),(x1,y1),(x1,y0)))
    return Surface(0,0,texture,(64,64),normal,points,((1,0,0,0),(0,1,0,0)))


def court(width=1.6, **keys):
    x,y = 256-width,128-width
    return [strip(-256,-128,-x,128,**keys),strip(x,-128,256,128,**keys),
            strip(-x,-128,x,-y,**keys),strip(-x,y,x,128,**keys)]


def check(surfaces, **marking):
    return check_markings(surfaces,{"scale":32,"markings":[{"name":"court","texture":"LINE","boxes":BOXES,**marking}]})


class MarkingTests(unittest.TestCase):
    def test_regulation_lines_pass_flat_sloped_split_or_merged(self):
        self.assertEqual(check(court()),[])
        self.assertEqual(check(court(slope=0.1)),[])
        # qbsp can cut a line at a corner and join that piece to its neighbor.
        west,east,south,north = court()
        merged = [strip(-256,-126.4,-254.4,128),strip(-256,-128,0,-126.4),strip(0,-128,254.4,-126.4),east,north]
        self.assertEqual(check(merged),[])

    def test_wrong_width_center_line_and_missing_line_fail(self):
        self.assertEqual(sum("outside" in e for e in check(court(2))),4)
        self.assertEqual(sum("missing" in e for e in check(court(1.2))),4)
        error, = check([*court(),strip(-1,-126.4,1,126.4)])
        self.assertIn("x -1..1",error)
        error, = check(court()[1:])
        self.assertIn("missing",error)

    def test_other_textures_and_hidden_sides_are_ignored(self):
        self.assertEqual(check([*court(),strip(-9,-9,9,9,texture="sand"),strip(-9,-9,9,9,normal=(0,0,-1))]),[])

    def test_unusable_contracts_do_not_pass(self):
        for boxes in ([],[BOXES[0],BOXES[0]],[[[1,1],[0,2]]],[[[0,0],[float("nan"),1]]]):
            with self.subTest(boxes=boxes),self.assertRaises(ValueError):
                check(court(),boxes=boxes)
        with self.assertRaises(ValueError):
            check_markings(court(),{"markings":[]})


if __name__=="__main__":
    unittest.main()
