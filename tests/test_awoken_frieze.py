"""Contracts for the slatted friezes, blocked niche and floor grille."""

import unittest

from bspharness.geometry import normalize
from maps.awoken import frieze


class AwokenFriezeTests(unittest.TestCase):
    def test_posts_cover_both_ends_and_stand_under_every_finial(self):
        for run in frieze.RUNS:
            centers = frieze.posts(run)
            self.assertEqual(centers,sorted(centers))
            self.assertEqual((centers[0],centers[-1]),(run[3]+frieze.HALF+frieze.INSET,run[4]-frieze.HALF-frieze.INSET))
            self.assertTrue(set(run[7])<=set(centers))
            for a,b,_ in frieze.bays(run):
                self.assertGreater(b-a,2*frieze.PITCH)

    def test_ivy_and_bare_bays_alternate(self):
        for run in frieze.RUNS:
            green = [g for *_,g in frieze.bays(run)]
            self.assertTrue(all(a!=b for a,b in zip(green,green[1:])))

    def test_slats_face_out_of_either_wall_side_and_hide_their_backs(self):
        for axis in (0,1):
            for sign in (-1,1):
                b = frieze.slat(axis,100,sign,40,5,-50,30,"aw_worn")
                self.assertTrue(all(b.face_vertices(f) for f in b.faces))
                seen = [f for f in b.faces if f.texture!="skip"]
                self.assertEqual(len(seen),3)
                self.assertTrue(all(normalize(f.normal)[axis]*sign>0.3 for f in seen))
                reach = max((p[axis]-100)*sign for p in b.vertices)
                self.assertLess(reach,frieze.STAND)

    def test_niche_blocks_stay_shallow_apart_and_out_of_the_slot(self):
        for x0,x1,z0,z1,wall,depth in frieze.NICHE:
            self.assertLessEqual(depth,10)      # the player's eye stays 16 off
            self.assertFalse(x1>800 and z1>-680 and z0<-632)
        for i,a in enumerate(frieze.NICHE):
            for b in frieze.NICHE[i+1:]:
                self.assertFalse(a[0]<b[1] and b[0]<a[1] and a[2]<b[3] and b[2]<a[3],(a,b))

    def test_grille_bars_rebuild_a_turned_symmetric_pattern_once(self):
        rows = frieze.pattern()
        self.assertEqual(rows,tuple(r[::-1] for r in rows[::-1]))
        covered = set()
        for x0,y0,x1,y1 in frieze.bars(rows):
            self.assertTrue(x1-x0==1 or y1-y0==1)
            for cell in ((r,c) for r in range(y0,y1) for c in range(x0,x1)):
                self.assertNotIn(cell,covered)
                covered.add(cell)
        self.assertEqual(covered,{(r,c) for r,row in enumerate(rows) for c,q in enumerate(row) if q=="#"})


if __name__=="__main__":
    unittest.main()
