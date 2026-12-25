"""Contracts for the portal gate, stone lattices and the open swamp."""

from random import Random
import unittest

from bspharness import Map, box
from maps.awoken import vista
from maps.awoken.polish import coping, gate_clasps
from maps.awoken.particles import CASCADE


def limits(brush):
    return tuple(tuple(f(p[i] for p in brush.vertices) for i in range(3)) for f in (min,max))


def overlap(a, b):
    (la,ha),(lb,hb) = a,b
    return all(la[i]<hb[i]-1e-6 and lb[i]<ha[i]-1e-6 for i in range(3))


class AwokenVistaTests(unittest.TestCase):
    def test_gallery_coping_shares_its_mitres_and_has_constant_width(self):
        from math import hypot
        path = [(2272,832),(2432,928),(2496,992),(2592,1152),(2624,1312)]
        pieces = list(coping(path,"aw_trim","aw_metal"))
        self.assertEqual(len(pieces),2*(len(path)-1))
        def plan(brush):
            return {(round(x,5),round(y,5)) for x,y,_ in brush.vertices}
        for i,(p,q) in enumerate(zip(path,path[1:])):
            dx,dy = q[0]-p[0],q[1]-p[1]
            for j,bounds in enumerate(((-6,1),(1,3))):
                points = plan(pieces[2*i+j])
                offsets = sorted(((x-p[0])*dy-(y-p[1])*dx)/hypot(dx,dy) for x,y in points)
                self.assertEqual([round(v,4) for v in offsets],sorted(bounds*2))
                if i:
                    self.assertEqual(len(points & plan(pieces[2*i+j-2])),2)
            self.assertEqual(len(plan(pieces[2*i]) & plan(pieces[2*i+1])),2)

    def test_gate_fittings_leave_a_clear_sightline_in_both_directions(self):
        for axis,wall,center,mid,half,rise in [(0,1674,1152,-676,32,52),(1,396,1440,-543,40,57)]:
            pieces = gate_clasps(axis,wall,center,mid,half,rise)
            self.assertTrue(pieces)
            for b in pieces:
                low,high = limits(b)
                self.assertTrue(low[2]>=mid+rise-12-1e-6 or high[1-axis]<=center-half+9+1e-6
                                or low[1-axis]>=center+half-9-1e-6)

    def test_lattice_fills_its_opening_without_overlaps_and_hides_its_back(self):
        for axis,sign,back in ((1,1,(0,-1)),(0,1,(-1,0))):
            pieces = vista.lattice(axis,439,sign,1568,1728,-544,-448,4,2,mullion=6,bar=2.2)
            sizes = [limits(b) for b in pieces]
            for low,high in sizes:
                self.assertGreaterEqual(low[1-axis],1568-1e-6)
                self.assertLessEqual(high[1-axis],1728+1e-6)
                self.assertGreaterEqual(low[2],-544-1e-6)
                self.assertLessEqual(high[2],-448+1e-6)
                self.assertLessEqual(high[axis]-low[axis],8+1e-6)
            for i,a in enumerate(sizes):
                self.assertFalse(any(overlap(a,b) for b in sizes[i+1:]))
            for brush in pieces:
                hidden = [f for f in brush.faces if f.texture=="skip"]
                self.assertEqual(len(hidden),1)
                normal = hidden[0].normal
                self.assertGreater(normal[0]*back[0]+normal[1]*back[1],0)

    def test_lattice_is_mostly_open(self):
        area = sum((high[0]-low[0])*(high[2]-low[2]) for low,high in
                   map(limits,vista.lattice(1,439,1,1568,1728,-544,-448,4,2,mullion=6,bar=2.2)))
        self.assertTrue(0.2<area/(160*96)<0.5,area/(160*96))

    def test_strangler_climbs_without_folding_even_from_a_parapet(self):
        from collections import Counter
        from random import Random
        from types import SimpleNamespace
        survey = SimpleNamespace(drop=lambda x,y,z,limit=0:-576 if y>40 else None if x>40 else -608)
        stems = vista.strangler(Random(4242),survey,0,0,22,-608,-242,Counter())
        self.assertEqual(len(stems),14)
        for stem in stems[:-1]:
            heights = [b.interior[2] for b in stem]
            self.assertTrue(all(b>a-1 for a,b in zip(heights,heights[1:])),heights)

    def test_gate_blocks_its_opening_and_leaves_the_arriving_player_clear(self):
        arena = Map("gate",shell="explicit")
        vista.gate(arena)
        solid = [limits(b) for b in arena.details if not all(f.texture=="clip" for f in b.faces)]
        clips = [limits(b) for b in arena.details if all(f.texture=="clip" for f in b.faces)]
        # The teleport destination and the deathmatch start beside the gate:
        # a start inside the frame shoves the player aside at spawn.
        for x,y in ((1440,432),(1504,416)):
            z = vista.GATE[2]
            player = ((x-17,y-17,z),(x+17,y+17,z+56))
            self.assertFalse(any(overlap(player,b) for b in solid+clips),(x,y))
        # Nobody can walk through the film: every spot in the opening is held.
        self.assertEqual(len(clips),1)
        (x0,_,z0),(x1,_,z1) = clips[0]
        self.assertLessEqual(z0,z+8)
        self.assertGreaterEqual(z1-z0,100)
        self.assertGreaterEqual(x1-x0,80)
        # The frame stands inside the open arch between the two walls.
        self.assertTrue(all(1344<=low[0] and high[0]<=1536 for low,high in solid))
        films = [(keys,b) for keys,brushes in arena.entities for b in brushes
                 if any(f.texture=="*aw_rift" for f in b.faces)]
        self.assertEqual(len(films),1)
        self.assertEqual(films[0][0]["classname"],"func_illusionary")
        # A single unbroken pattern across the aperture, with no mixed contents.
        film = films[0][1]
        lo,hi = limits(film)
        for f in film.faces:
            self.assertEqual(f.texture,"*aw_rift")
            self.assertEqual(f.material.repeat,(hi[0]-lo[0],hi[2]-lo[2]))
            self.assertEqual(f.material.anchor,(lo[0],0,hi[2]))
        # The film leads back down: a player walking in touches the trigger
        # before the clip, and one arriving at either end stands clear of it.
        triggers = [(keys,limits(b)) for keys,brushes in arena.entities for b in brushes
                    if keys["classname"]=="trigger_teleport"]
        self.assertEqual(len(triggers),1)
        keys,(low,high) = triggers[0]
        self.assertGreater(high[1],clips[0][1][1])
        self.assertLess(high[1],432-17)
        target = [k for k,_ in arena.entities if k["classname"]=="info_teleport_destination"]
        self.assertEqual([k["targetname"] for k in target],[keys["target"]])
        self.assertLess(float(target[0]["origin"].split()[0])+17,1672)
        # The particle edition plays just in front of that film.
        for name in ("portal","arc","mote"):
            for px,py,_ in CASCADE[name]:
                self.assertEqual(px,vista.GATE[0])
                self.assertTrue(0<py-vista.GATE[1]<12)

    def test_mist_thickens_toward_the_rim_and_stays_under_the_floors(self):
        reaches,alphas = zip(*vista.mist_sheets())
        self.assertEqual(list(reaches),sorted(reaches,reverse=True))
        clear = 1
        steps = []
        for alpha in alphas:
            self.assertAlmostEqual(alpha*254,round(alpha*254),places=6)
            steps.append(clear*alpha)
            clear *= 1-alpha
        self.assertLess(clear,0.12)          # the water is gone at the rim
        # Seen from above, a sheet's edge must stay under about five grey
        # levels even against black water, and edges may not leave wide bands.
        self.assertLess(max(steps),0.022)
        self.assertLess(max(a-b for a,b in zip(reaches,reaches[1:])),48)
        for index,(distance,_) in enumerate(vista.mist_sheets()):
            self.assertTrue(distance<480 or vista.mist_level(index)<-746)
        arena = Map("mist",shell="explicit")
        vista.mist(arena)
        for _,brushes in arena.entities:
            for brush in brushes:
                low,high = limits(brush)
                self.assertGreater(low[2],vista.WATER+1)
                # Only the outer fog bank may rise past the canal floors.
                self.assertTrue(high[2]<-744 or min(low[0]-64,low[1]-96,3072-high[0],2592-high[1])<1)
                self.assertLess(high[2],-712)
                self.assertEqual(sum(f.texture!="skip" for f in brush.faces),1)

    def test_giants_stay_inside_the_sky_and_are_reproducible(self):
        for x,y,radius in vista.GIANTS:
            first = vista.banyan(Random(5),x,y,-36,radius)
            again = vista.banyan(Random(5),x,y,-36,radius)
            self.assertEqual([b.interior for s in first for b in s],[b.interior for s in again for b in s])
            for stem in first:
                for brush in stem:
                    low,high = limits(brush)
                    self.assertTrue(32<low[0] and high[0]<3104 and 64<low[1] and high[1]<2624 and high[2]<=-18,(low,high))

    def test_only_the_outer_rim_becomes_sky(self):
        arena = Map("rim",shell="explicit")
        rim = box(32,600,-736,64,900,-600,texture="aw_wmoss")
        wall = box(288,600,-736,320,900,-600,texture="aw_wmoss")
        water = box(32,900,-800,64,1000,-776,texture="*aw_water")
        arena.structural(rim,wall,water)
        self.assertEqual(vista.open_horizon(arena),1)
        self.assertEqual({f.texture for f in rim.faces},{"sky_aw"})
        self.assertEqual({f.texture for f in wall.faces},{"aw_wmoss"})
        self.assertEqual({f.texture for f in water.faces},{"*aw_water"})
        self.assertEqual(vista.open_horizon(arena),0)


if __name__=="__main__":
    unittest.main()
