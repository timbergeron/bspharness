"""Contracts for the modeled weathering and the pads' flight sparks."""

from collections import Counter
from math import hypot
import unittest

from bspharness import box
from maps.awoken import weather
from maps.awoken.particles import GRAVITY, JUMPS, PADS, ambient_effects, check_jumps, flight


def limits(points):
    points = list(points)
    return tuple(tuple(f(p[i] for p in points) for i in range(3)) for f in (min,max))


class AwokenWeatherTests(unittest.TestCase):
    def test_megaliths_swell_from_the_wall_and_stay_inside_their_joints(self):
        for axis in (0,1):
            for sign in (-1,1):
                for choice in (0.05,0.5,0.95):
                    pieces = weather.pillow(axis,100,sign,(200,-500,290,-440),7,choice)
                    self.assertEqual(len(pieces),3)
                    low,high = limits(p for b in pieces for p in b.vertices)
                    self.assertGreaterEqual(low[1-axis],200-1e-4)
                    self.assertLessEqual(high[1-axis],290+1e-4)
                    self.assertGreaterEqual(low[2],-500-1e-4)
                    self.assertLessEqual(high[2],-440+1e-4)
                    near,far = sorted((abs((low if sign>0 else high)[axis]-100),abs((high if sign>0 else low)[axis]-100)))
                    self.assertAlmostEqual(near,0.5,places=3)
                    self.assertAlmostEqual(far,7,places=3)

    def test_boulder_rounds_every_edge_without_leaving_its_bounds(self):
        low,high = (0,0,0),(90,42,34)
        stone = weather.boulder(low,high,5)
        self.assertEqual(len(stone.faces),26)
        a,b = limits(stone.vertices)
        for i in range(3):
            self.assertAlmostEqual(a[i],low[i],places=3)
            self.assertAlmostEqual(b[i],high[i],places=3)
        # A sharp corner would be a point where three limits meet.
        for p in stone.vertices:
            self.assertLess(sum(min(abs(p[i]-low[i]),abs(p[i]-high[i]))<0.01 for i in range(3)),2)

    def test_ragged_slabs_clear_the_blocks_inside_them(self):
        from collections import Counter
        from types import SimpleNamespace
        blocks = [box(600,1860,-544+32*k,700-20*k,1892,-512+32*k,texture="aw_trim") for k in range(3)]
        inside = lambda p:any(all(min(v[i] for v in b.vertices)<p[i]<max(v[i] for v in b.vertices) for i in range(3)) for b in blocks)
        survey = SimpleNamespace(solid=SimpleNamespace(occupied=inside),taken=[])
        slabs = weather.ragged_ends(survey,blocks,Counter())
        self.assertEqual(len(slabs),3)
        for slab,block in zip(slabs,blocks):
            for i in range(3):
                for pick in (min,max):
                    apart = abs(pick(v[i] for v in slab.vertices)-pick(v[i] for v in block.vertices))
                    self.assertGreaterEqual(apart,0.45)
                    self.assertAlmostEqual(apart*2,round(apart*2),places=3)

    def test_border_stones_cover_each_paving_join_from_end_to_end(self):
        from collections import Counter
        stones = weather.thresholds(Counter())
        for axis,line,low,high,floor in weather.JOINS:
            row = [s for s in stones if min(v[1-axis] for v in s.vertices)<line-7 and max(v[1-axis] for v in s.vertices)>line+7
                   and low-1<s.interior[axis]<high+1 and max(v[1-axis] for v in s.vertices)<line+9]
            self.assertAlmostEqual(min(v[axis] for s in row for v in s.vertices),low,delta=1)
            self.assertAlmostEqual(max(v[axis] for s in row for v in s.vertices),high,delta=1)
            self.assertTrue(all(0.8<max(v[2] for v in s.vertices)-floor<1.4 for s in row))

    def test_runner_joints_never_fold(self):
        self.assertTrue(weather.supple([(0,0,0),(2,0,-30),(5,1,-60)],3))
        self.assertFalse(weather.supple([(0,0,0),(0,0,-30),(28,0,-34)],3))
        self.assertFalse(weather.supple([(0,0,0),(0,0,-5),(0,0,-30)],3))

    def test_passage_ribs_leave_the_player_route_clear(self):
        stats = Counter()
        pieces = weather.ribs(stats)
        self.assertEqual(stats["passage_ribs"],7)
        for brush in pieces:
            low,high = limits(brush.vertices)
            axis,center = (1,768) if high[0]<1100 else (0,2496)
            near = 0 if low[axis]<center<high[axis] else min(abs(low[axis]-center),abs(high[axis]-center))
            # A post stands beside the 16-unit hull; anything nearer is overhead.
            self.assertTrue(near>=80 or low[2]>=-470-1e-4,(low,high))

    def test_arch_trim_clears_the_opening_and_never_lies_flush_on_the_posts(self):
        for axis,center,places in weather.PASSAGES:
            for at,direction in ((min(places),-1),(max(places),1)):
                parts = weather.arch_inlays(axis,center,at,direction)
                self.assertTrue(parts)
                for brush in parts:
                    lo,hi = limits(brush.vertices)
                    if lo[2] >= -470-1e-4:
                        continue
                    near = min(abs(lo[1-axis]-center),abs(hi[1-axis]-center))
                    self.assertGreaterEqual(near,80)
                    self.assertGreater(abs(near-84),0.12)
                    self.assertGreater((brush.interior[axis]-at)*direction,0)

    def test_seal_blades_are_reproducible_and_low(self):
        first,second = (weather.blades(100,200,30,-600) for _ in range(2))
        self.assertEqual([b.vertices for b in first],[b.vertices for b in second])
        self.assertEqual(len(first),9)
        for p in (p for b in first for p in b.vertices):
            self.assertLessEqual(hypot(p[0]-100,p[1]-200),35)
            self.assertLessEqual(p[2],-597.5)

    def test_new_surfaces_have_painters(self):
        from pathlib import Path
        from maps.awoken import glyphs
        from maps.awoken.materials import MATERIALS
        painted = set(glyphs.jobs(Path("masters"),Path("output")))
        listed = {record[0] for record in MATERIALS.values()}
        self.assertLessEqual(painted-{"aw_seal"},listed|{n.lstrip("{") for n in MATERIALS})

    def test_flight_sparks_follow_the_player_down_to_each_ledge(self):
        effects = ambient_effects()
        self.assertEqual(set(JUMPS),set(PADS))
        for name,(_,_,_,ledge) in JUMPS.items():
            (vx,vy,vz),time = flight(name)
            x,y,z = PADS[name]
            self.assertAlmostEqual(z+22+vz*time-GRAVITY*time*time/2,ledge,places=5)
            self.assertLess(vz-GRAVITY*time,0)
            self.assertGreater(hypot(vx,vy)*time,100)
            for part in ("flight_","glint_"):
                keys = {q.split()[0]:q.split()[1:] for q in effects[part+name]}
                self.assertEqual(float(keys["gravity"][0]),GRAVITY)
                self.assertLess(float(keys["die"][0]),time)
                for a,b in zip(map(float,keys["velbias"]),(vx,vy,vz)):
                    self.assertAlmostEqual(a,b,places=2)

    def test_particle_edition_rejects_pads_whose_launch_has_changed(self):
        class Push:
            def __init__(self, name, speed):
                pitch,yaw,_,_ = JUMPS[name]
                self.keys = dict(classname="trigger_push",angles=f"{pitch} {yaw} 0",speed=str(speed))
        pushes = [Push(name,JUMPS[name][2]) for name in JUMPS]
        check_jumps(pushes)
        with self.assertRaisesRegex(ValueError,"launch"):
            check_jumps(pushes[:-1]+[Push("grenade",80)])


class SlenderRootTests(unittest.TestCase):
    def test_a_folded_root_is_rejected_and_a_plain_one_kept(self):
        path,radii = [(0,0,0),(1,0,-30),(2,1,-60)],[3,2.4,1.8]
        plain = [box(-2,-2,-31,2,2,1),box(-1,-1,-61,2,2,-30)]
        self.assertTrue(weather.slender(path,radii,plain))
        self.assertFalse(weather.slender(path,radii,[plain[0],box(-1,-1,-61,2,26,-30)]))


if __name__=="__main__":
    unittest.main()
