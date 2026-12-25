"""Geometry contracts for the video-directed Awoken stone profiles."""

import unittest

from bspharness import Map, box
from bspharness.geometry import dot, normalize, vector
from bspharness.kits import prism
from maps.awoken.polish import carvings, temple_details
from maps.awoken.geometry import Solids, cornice, ease, profiles


def inside(brush, point):
    return all(dot(normalize(f.normal),vector(point,f.points[1])) <= 0.0001
               for f in brush.faces)


class AwokenProfileTests(unittest.TestCase):
    def test_temple_frets_end_on_whole_motifs_even_on_diagonals(self):
        arena=Map(shell="explicit")
        count=temple_details(arena)
        self.assertEqual(count,sum(len(bs) for _,bs in arena.entities))
        self.assertFalse(arena.details)
        library={"aw_fret":{"width":128,"height":64}}
        diagonals=0
        for keys,brushes in arena.entities:
            self.assertEqual(keys["classname"],"func_detail_illusionary")
            for brush in brushes:
                for face in brush.faces:
                    if face.texture!="aw_fret":
                        continue
                    mapped=face.material.map_face(face,library)
                    for point in brush.face_vertices(face):
                        u,v=mapped.uv(point)
                        self.assertAlmostEqual(u/128,round(u/128),places=5)
                        self.assertAlmostEqual(v/64,round(v/64),places=5)
                    if all(abs(n)>0.001 for n in normalize(face.normal)[:2]):
                        diagonals+=1
        self.assertGreaterEqual(diagonals,4)

    def test_temple_roots_clear_the_bridge_and_stair_inlays(self):
        arena=Map(shell="explicit")
        temple_details(arena)
        roots=[b for _,bs in arena.entities for b in bs
               if any(f.texture=="{aw_roots" for f in b.faces)]
        self.assertTrue(any(max(v[1] for v in b.vertices)>1543 and
                            min(v[0] for v in b.vertices)<1360<max(v[0] for v in b.vertices)
                            for b in roots))
        self.assertTrue(any(max(v[0] for v in b.vertices)<1742 and
                            min(v[1] for v in b.vertices)<1236<max(v[1] for v in b.vertices)
                            for b in roots))

    def test_bevel_removes_exposed_corners_and_retains_face_centers(self):
        original=box(1000,1000,-600,1064,1064,-400,texture="aw_stone")
        refined,edges=ease(original,Solids([original]))
        self.assertTrue(edges)
        self.assertTrue(all(inside(original,p) for p in refined.vertices))
        self.assertFalse(inside(refined,(1000,1000,-500)))
        for p in ((1000,1032,-500),(1064,1032,-500),(1032,1000,-500),
                  (1032,1064,-500),(1032,1032,-600),(1032,1032,-400)):
            self.assertTrue(inside(refined,p))

    def test_shared_wall_joint_and_small_grate_bar_are_preserved(self):
        a=box(1000,1000,-600,1064,1064,-400,texture="aw_stone")
        b=box(1064,1000,-600,1128,1064,-400,texture="aw_stone")
        refined,edges=ease(a,Solids([a,b]))
        self.assertTrue(inside(refined,(1064,1000,-500)))
        self.assertFalse(any(all(p[0]==1064 for p in (e["start"],e["end"])) for e in edges))
        bar=box(1000,1000,-500,1004,1016,-300,texture="aw_trim")
        same,edges=ease(bar,Solids([bar]))
        self.assertIs(same,bar)
        self.assertFalse(edges)

    def test_edge_touching_a_floor_corner_to_corner_stays_closed(self):
        # The riser stands past the floor's end, so they share one line only.
        # Beveling that line once opened a slit down to the canal.
        riser=box(1920,1824,-608,2016,1856,-576,texture="aw_stone")
        floor=box(1632,1856,-736,2016,2176,-608,texture="aw_stone")
        alone,_=ease(riser,Solids([riser]))
        self.assertFalse(inside(alone,(1968,1856,-608)))
        joined,edges=ease(riser,Solids([riser,floor]))
        for x in (1930,1968,2006):    # clear of the end bevels
            self.assertTrue(inside(joined,(x,1856,-608)))
        # Edges with open space around them are still eased.
        self.assertTrue(edges)
        # Contact along only part of the edge must hold it as well.
        for part in (box(1960,1856,-736,1964,1900,-608,texture="aw_stone"),
                     prism(((1940,1856),(1990,1856),(1965,1890)),-736,-608,2,"aw_stone")):
            joined,_=ease(riser,Solids([riser,part]))
            self.assertTrue(inside(joined,(1965,1856,-608)))

    def test_bevel_does_not_nip_the_end_of_a_corner_contact(self):
        # The posts share the vertical line (672,1856). Easing the bottom edge
        # that ends there would leave a pinhole at the foot of that line.
        post=box(640,1856,-512,672,1888,-480,texture="aw_stone")
        other=box(672,1824,-560,704,1856,-400,texture="aw_stone")
        alone,_=ease(post,Solids([post]))
        self.assertFalse(inside(alone,(672,1856,-509)))
        joined,edges=ease(post,Solids([post,other]))
        for z in (-512,-509,-496):
            self.assertTrue(inside(joined,(672,1856,z)))
        self.assertTrue(edges)

    def test_thin_joints_between_old_probe_points_remain_solid(self):
        wall=box(1000,1000,-600,1064,1064,-400,texture="aw_stone")
        brace=box(993,1000,-553,1000,1012,-550,texture="aw_trim")
        refined,_=ease(wall,Solids([wall,brace]))
        self.assertTrue(inside(refined,(1000,1000,-552)))
        beam=box(1000,1000,-320,1064,1512,-192,texture="aw_trim")
        support=box(990,1140,-312,1000,1144,-204,texture="aw_trim")
        pieces,_=cornice(beam,Solids([beam,support]))
        self.assertTrue(any(inside(piece,(1000,1142,-286)) for piece in pieces))

    def test_relief_rejects_a_rib_crossing_its_center(self):
        wall=box(1200,1500,-608,1456,1564,-320,texture="aw_stone")
        rib=box(1326,1496,-560,1330,1500,-380,texture="aw_trim")
        front=(1328,1500,-464)
        self.assertIn(front,carvings(Map(shell="explicit"),[wall]))
        self.assertNotIn(front,carvings(Map(shell="explicit"),[wall,rib]))

    def test_overhanging_detail_shifts_relief_clear_of_lintel(self):
        wall=box(1200,1500,-608,1456,1564,-320,texture="aw_stone")
        arena=Map(shell="explicit")
        lintel=box(1200,1472,-404,1456,1488,-320,texture="aw_trim")
        arena.detail(lintel,mode="illusionary")
        self.assertEqual(carvings(arena,[wall],limit=1),[(1328,1500,-496)])
        self.assertTrue(all(v[2]<-404 for _,bs in arena.entities[1:]
                            for b in bs for v in b.vertices))

    def test_relief_mitres_meet_across_both_bevels(self):
        for wall in (box(1200,1500,-608,1456,1564,-320,texture="aw_stone"),
                     box(1408,1300,-608,1472,1556,-320,texture="aw_stone")):
            arena=Map(shell="explicit")
            self.assertEqual(len(carvings(arena,[wall],limit=1)),1)
            rims=[bs[0] for keys,bs in arena.entities[1:]]
            self.assertEqual(len(rims),4)
            for a,b in zip(rims,rims[1:]+rims[:1]):
                # Each mitre shares two back corners, two bevel shoulders
                # and the two corners of its flat front.
                def points(brush):
                    return {tuple(round(x,4) for x in p) for p in brush.vertices}
                self.assertEqual(len(points(a)&points(b)),6)

    def test_fascia_uv_matches_at_return_corner(self):
        beam=box(1000,1100,-320,1256,1292,-192,texture="aw_trim")
        pieces,_=cornice(beam,Solids([beam]))
        library={"aw_band":{"width":192,"height":64}}
        band=next(b for b in pieces if any(f.texture=="aw_band" for f in b.faces))
        for point in band.vertices:
            faces=[f for f in band.faces if f.texture=="aw_band" and
                   point in band.face_vertices(f)]
            self.assertEqual(len(faces),2)
            a,b=[f.material.map_face(f,library).uv(point) for f in faces]
            self.assertAlmostEqual(a[0],b[0])
            self.assertAlmostEqual(a[1],b[1])

    def test_cornice_is_continuous_and_keeps_its_rear_seal(self):
        original=box(1000,1000,-320,1064,1512,-192,texture="aw_trim")
        wall=box(1064,1000,-400,1100,1512,-160,texture="aw_stone")
        pieces,faces=cornice(original,Solids([original,wall]))
        self.assertTrue(faces)
        self.assertGreater(len(pieces),1)
        self.assertTrue(all(inside(original,p) for b in pieces for p in b.vertices))
        # The reveal removes only the front six units, with a solid back
        # through every slice, including their exact shared boundaries.
        for z in range(-320,-191):
            self.assertTrue(any(inside(b,(1064,1256,z)) for b in pieces))
        self.assertFalse(any(inside(b,(1002,1256,-286)) for b in pieces))
        self.assertTrue(any(inside(b,(1007,1256,-286)) for b in pieces))

    def test_angled_arch_jamb_does_not_get_nicked_at_its_end(self):
        lower=box(1000,1000,-600,1064,1064,-400,texture="aw_stone")
        upper=prism(((1000,-400),(1064,-400),(1096,-336),(1032,-336)),
                    1000,1064,1,"aw_stone")
        refined,edges=ease(lower,Solids([lower,upper]))
        self.assertTrue(inside(refined,(1000,1000,-400)))
        self.assertFalse(any(e["start"][:2]==e["end"][:2] for e in edges))

    def test_cornice_detail_has_the_same_envelope_and_a_simple_structural_core(self):
        beam=box(1000,1000,-320,1064,1512,-192,texture="aw_trim")
        arena=Map(shell="explicit");arena.structural(beam)
        expected,_=cornice(beam,Solids([beam]))
        profiles(arena,[beam],[beam])
        self.assertEqual(len(arena.details),1)
        self.assertEqual(len(arena.details[0].faces),6)
        self.assertEqual(arena.entities[0][0]["classname"],"func_detail_wall")
        actual=[*arena.details,*arena.entities[0][1]]
        for x in range(1000,1065,2):
            for z in range(-320,-191,2):
                point=(x,1256,z)
                self.assertEqual(any(inside(b,point) for b in expected),
                                 any(inside(b,point) for b in actual),point)


if __name__=="__main__":
    unittest.main()
