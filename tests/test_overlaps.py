import unittest

from bspharness.overlaps import overlaps
from bspharness.seams import Surface


def card(model, texture, low, high, z=0.0, facing=1):
    a,b = low,high
    points = ((a[0],a[1],z),(a[0],b[1],z),(b[0],b[1],z),(b[0],a[1],z))
    return Surface(0,model,texture,(64,64),(0,0,facing),points if facing>0 else points[::-1],((1,0,0,0),(0,1,0,0)))


class OverlapTests(unittest.TestCase):
    def test_flush_faces_of_two_models_are_reported_with_their_shared_area(self):
        found = overlaps([card(0,"wall",(0,0),(100,100)),card(1,"moss",(50,50),(150,150),0.05)])
        self.assertEqual(len(found),1)
        self.assertAlmostEqual(found[0].area,2500)
        self.assertEqual(found[0].center[:2],(75,75))

    def test_clear_opposed_touching_and_invisible_faces_are_not(self):
        wall = card(0,"wall",(0,0),(100,100))
        for other in (card(1,"moss",(0,0),(100,100),0.5),card(1,"moss",(0,0),(100,100),0,-1),
                      card(1,"moss",(100,0),(200,100)),card(1,"trigger",(0,0),(100,100)),
                      card(1,"wall",(0,0),(100,100)),card(0,"moss",(0,0),(100,100))):
            self.assertEqual(overlaps([wall,other]),[],other)


if __name__=="__main__":
    unittest.main()
