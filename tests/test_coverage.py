import unittest

from bspharness import box
from bspharness.coverage import gaps
from bspharness.seams import Surface


def top(face):
    return face.normal[2]>0


def drawn(x0, x1, z=16.0, facing=1, model=0, texture="floor"):
    points = ((x0,0,z),(x0,64,z),(x1,64,z),(x1,0,z))
    return Surface(0,model,texture,(64,64),(0,0,facing),points if facing>0 else points[::-1],((1,0,0,0),(0,1,0,0)))


class CoverageTests(unittest.TestCase):
    slab = box(0,0,0,64,64,16,"floor")

    def test_a_face_drawn_whole_or_split_is_covered(self):
        self.assertEqual(gaps([drawn(0,64)],[self.slab],top),[])
        self.assertEqual(gaps([drawn(0,24),drawn(24,64)],[self.slab],top),[])

    def test_missing_partial_and_doubled_faces_are_reported(self):
        self.assertTrue(all(g.drawn==0 for g in gaps([],[self.slab],top)))
        partial = gaps([drawn(0,32)],[self.slab],top)
        self.assertTrue(partial and all(g.drawn==0 and g.point[0]>32 for g in partial))
        doubled = gaps([drawn(0,64),drawn(0,64,model=1)],[self.slab],top)
        self.assertTrue(doubled and all(g.drawn==2 for g in doubled))

    def test_the_wrong_height_side_or_texture_does_not_count(self):
        for face in (drawn(0,64,15.5),drawn(0,64,facing=-1),drawn(0,64,texture="moss")):
            self.assertTrue(gaps([face],[self.slab],top),face)

    def test_only_the_chosen_faces_are_expected(self):
        self.assertEqual(gaps([],[self.slab],lambda face: False),[])


if __name__=="__main__":
    unittest.main()
