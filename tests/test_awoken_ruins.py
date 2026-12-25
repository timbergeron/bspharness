"""Contracts for the raised masonry, organic tubes and nonsolid models."""

from math import sqrt
from random import Random
import unittest

from bspharness.geometry import dot, normalize, vector
from maps.awoken.masonry import COURSES, REPEAT, SLABS, layout
from maps.awoken.ruins import alternate, frustum, pier, trunk, tube


class AwokenRuinsTests(unittest.TestCase):
    def test_stone_layouts_tile_one_repeat_without_overlap(self):
        for kind,heights in (("wall",COURSES),("floor",SLABS)):
            self.assertEqual(sum(heights),REPEAT)
            covered=set()
            for u0,v0,u1,v1 in layout(kind):
                for u in range(u0,u1,4):
                    for v in range(v0,v1,4):
                        cell=(u%REPEAT,v%REPEAT)
                        self.assertNotIn(cell,covered)
                        covered.add(cell)
            self.assertEqual(len(covered),(REPEAT//4)**2)

    def test_vertical_joints_never_stack_between_courses(self):
        rows={}
        for u0,v0,_,_ in layout("wall"):
            rows.setdefault(v0,[]).append(u0%REPEAT)
        edges=[rows[v] for v in sorted(rows)]
        for upper,lower in zip(edges,edges[1:]):
            self.assertGreaterEqual(min(min((a-b)%REPEAT,(b-a)%REPEAT) for a in upper for b in lower),12)

    def test_bent_tube_keeps_bark_continuous_across_every_elbow(self):
        path=[(0,0,0),(9,4,80),(-6,14,170),(20,0,250),(20.2,0.1,330)]
        pieces=tube(path,[20,18,15,11,9],sides=6,repeat=(72,160))
        self.assertEqual(len(pieces),4)
        shared=0
        for lower,upper in zip(pieces,pieces[1:]):
            for a,b in zip(lower.faces[2:],upper.faces[2:]):
                for p in lower.face_vertices(a):
                    if any(sqrt(dot(vector(p,q),vector(p,q)))<0.6 for q in upper.face_vertices(b)):
                        shared+=1
                        for x,y in zip(a.uv(p),b.uv(p)):
                            self.assertAlmostEqual(x,y,delta=0.1)
        self.assertGreater(shared,6)

    def test_touching_segments_never_share_a_model(self):
        path=[(0,0,0),(1,3,30),(4,2,60),(3,6,90),(8,5,120)]
        pieces=tube(path,[3,2.6,2,1.4,0.8],sides=3)
        parts=alternate(pieces)
        self.assertEqual(sum(map(len,parts)),len(pieces))
        for part in parts:
            for a,b in zip(part,part[1:]):
                self.assertGreater(abs(pieces.index(a)-pieces.index(b)),1)
        self.assertEqual(alternate([]),[])

    def test_slight_bends_reuse_one_plane_instead_of_a_near_coplanar_seam(self):
        lower,upper=tube([(0,0,0),(0,0,100),(0.2,0,200)],[10,10,10])
        for a,b in zip(lower.faces[2:],upper.faces[2:]):
            alignment=dot(normalize(a.normal),normalize(b.normal))
            self.assertTrue(a is b or alignment<=0.99997)

    def test_trunks_are_reproducible_bounded_convex_brushes(self):
        first,second=(trunk(Random(8),100,200,-792,-34,34,(20,-30),True) for _ in range(2))
        self.assertEqual([[b.text() for b in stem] for stem in first],[[b.text() for b in stem] for stem in second])
        for brush in (b for stem in first for b in stem):
            self.assertTrue(all(-840<p[2]<20 for p in brush.vertices))

    def test_raised_stone_is_embedded_and_faces_out_of_either_wall_side(self):
        for axis in (0,1):
            for sign in (-1,1):
                stone=frustum(axis,64,sign,(0,0,40,20),(3,3,37,17),-0.5,4,"aw_stone")
                depths=[(p[axis]-64)*sign for p in stone.vertices]
                self.assertAlmostEqual(min(depths),-0.5)
                self.assertAlmostEqual(max(depths),4)

    def test_piers_stay_shallower_than_the_player_hull(self):
        # Nonsolid trim must never let a player see through its front face.
        for brush in pier(0,0,1,100,-600,-300,"aw_coil"):
            self.assertLess(max(p[0] for p in brush.vertices),16)


class AngledMasonryTests(unittest.TestCase):
    def test_angled_walls_keep_true_scale_and_join_at_corners(self):
        from math import sqrt
        from bspharness import Material
        from bspharness.kits import prism
        from maps.awoken.polish import unroll
        stone = Material("aw_stone",repeat=(256,256),family="ashlar",projection="axial_wrap")
        # Square wall, 45-degree buttress and a shallower facet beyond it.
        block = prism(((0,0),(96,0),(136,40),(152,80),(152,200),(0,200)),0,128,2,stone)
        report = unroll([block])
        self.assertEqual(report,dict(mapped=2,joined=2))
        class Library(dict):
            def __missing__(self, name):
                return dict(width=1024,height=1024)
        def coordinate(face, p):
            f = face.material.map_face(face,Library())
            return (dot(f.uaxis,p)/f.scale+f.uoff)/1024
        walls = {tuple(round(x,2) for x in normalize(f.normal)):f for f in block.faces}
        square,diagonal = walls[(0,-1,0)],walls[(0.71,-0.71,0)]
        run = coordinate(diagonal,(136,40,0))-coordinate(diagonal,(96,0,0))
        self.assertAlmostEqual(abs(run)*256,40*sqrt(2),places=3)
        offset = coordinate(diagonal,(96,0,0))-coordinate(square,(96,0,0))
        self.assertAlmostEqual(offset,round(offset),places=5)

    def test_gate_inlays_hold_whole_motifs_clear_of_the_mitres(self):
        from maps.awoken.polish import gate_keys
        repeats = [f.material.repeat for b in gate_keys() for f in b.faces if f.material]
        self.assertEqual(repeats,[(16,48),(16,48),(64,16)])
        for brush in gate_keys():
            self.assertLessEqual(max(p[2] for p in brush.vertices),-608)
            self.assertTrue(all(1104<p[1]<1200 and 1671<p[0]<1689 for p in brush.vertices))


class PalmAndStairTests(unittest.TestCase):
    def test_palm_leaves_have_volume_from_every_direction_and_never_repeat(self):
        from math import cos, sin, pi
        from maps.awoken.ruins import palm_crown
        for seed in range(12):
            art = "{aw_fan" if seed%2 else "{aw_palm"
            dome,cup = palm_crown(300+97*seed,900-61*seed,-560,210+8*seed,seed*0.5,art)
            leaves = [f for b in (dome,cup) for f in b.faces if f.texture==art]
            self.assertEqual(len(leaves),2*(8*3+7))
            for brush in (dome,cup):
                for face in brush.faces:
                    if face.texture!=art:
                        continue
                    for p in brush.face_vertices(face):
                        self.assertTrue(-1e-6<=face.uv(p)[1]/128<=1.003)
            # Edge-on, a flat card has no width at all. Whatever the level
            # viewing direction, part of every folded leaf must face it.
            for brush,count,segments in ((dome,8,3),(cup,7,1)):
                facets = [brush.faces[k*segments:(k+1)*segments] for k in range(2*count)]
                for leaf in range(count):
                    normals = [normalize(f.normal) for f in (*facets[2*leaf-1],*facets[2*leaf])]
                    for k in range(48):
                        view = (cos(k*pi/24),sin(k*pi/24),0)
                        self.assertGreater(max(abs(dot(n,view)) for n in normals),0.10)

    def test_stair_ramps_touch_every_nosing_and_stay_walkable(self):
        from maps.awoken.polish import FLIGHTS, stair_ramps
        ramps = stair_ramps()
        self.assertEqual(len(ramps),len(FLIGHTS))
        for ramp,(name,(x,y),(dx,dy),(right,left),floor,rise,run,count) in zip(ramps,FLIGHTS):
            self.assertTrue(all(f.texture=="clip" for f in ramp.faces))
            slope = next(f for f in ramp.faces if 0.01<normalize(f.normal)[2]<0.999)
            n = normalize(slope.normal)
            self.assertGreater(n[2],0.85,name)      # Quake walks down to 0.7
            for step in range(count):
                across = (right+left)/2
                p = (x+dx*run*step-dy*across,y+dy*run*step+dx*across,floor+rise*(step+1))
                self.assertAlmostEqual(dot(n,p),dot(n,slope.points[1]),places=4,msg=name)


class GalleryDetailTests(unittest.TestCase):
    """Fourth-pass details: maps/awoken/details.py."""
    @staticmethod
    def survey(*brushes):
        from types import SimpleNamespace
        from maps.awoken.geometry import Solids
        return SimpleNamespace(solid=Solids(brushes),world=Solids(brushes))

    def test_waterline_crust_covers_only_the_wet_side_and_never_shares_its_plane(self):
        from collections import Counter
        from bspharness import box
        from maps.awoken.details import WATER, waterline
        from maps.awoken.geometry import Solids
        wall = box(0,0,-800,32,256,-600,texture="aw_stone")
        pool = Solids([box(32,0,-800,300,256,WATER,texture="*aw_water")])
        strips = waterline(self.survey(wall),[wall],pool,Counter())
        self.assertEqual(len(strips),1)
        drawn = [f for f in strips[0].faces if f.texture!="skip"]
        self.assertEqual([f.texture for f in drawn],["{aw_lime"])
        verts = strips[0].face_vertices(drawn[0])
        self.assertTrue(all(0.5<p[0]-32<1 for p in verts))
        self.assertLess(min(p[2] for p in verts),WATER)
        self.assertEqual((min(p[1] for p in verts),max(p[1] for p in verts)),(0,256))
        # Exactly one vertical repeat, so the ragged top never starts again.
        self.assertLessEqual(max(p[2] for p in verts)-min(p[2] for p in verts),40+1e-6)

    def test_release_names_carry_an_optional_version(self):
        from maps.awoken.package import edition
        self.assertEqual(edition("awoken"),(False,"awoken"))
        self.assertEqual(edition("awoken_b1"),(False,"awoken_b1"))
        self.assertEqual(edition("awoken_vortex_b12"),(True,"awoken_b12"))
        for name in ("awoken_b","awoken_b1_vortex","temple_b1"):
            with self.assertRaises(ValueError):
                edition(name)

    def test_versioned_release_uses_the_particle_manifest_and_exact_map_name(self):
        from maps.awoken.package import ROOT, release_source
        stem="awoken_b1"
        source=ROOT/"src"/"awoken"/(stem+".map")
        manifest={"source":str(source),"runtime_assets":{}}
        with self.assertRaisesRegex(ValueError,"particle build"):
            release_source(stem,manifest)
        with self.assertRaisesRegex(ValueError,"particle build"):
            release_source("awoken",manifest)
        with self.assertRaisesRegex(ValueError,"as awoken_b1"):
            release_source("awoken_vortex_b1",manifest)
        manifest["entity_update"]={}
        manifest["runtime_assets"]={"particles/map_awoken_vortex_b1.cfg":{"kind":"fte_particles"}}
        with self.assertRaisesRegex(ValueError,"map_awoken_b1.cfg"):
            release_source(stem,manifest)
        manifest["runtime_assets"]={"particles/map_awoken_b1.cfg":{"kind":"fte_particles"}}
        self.assertEqual(release_source(stem,manifest),source.with_suffix(""))
        manifest["source"]=str(source.with_name("awoken_b5.map"))
        with self.assertRaisesRegex(ValueError,"matching Awoken source"):
            release_source(stem,manifest)

    def test_plants_show_leaves_from_every_side_and_never_float(self):
        from collections import Counter
        from bspharness import box
        from maps.awoken.ruins import grass_clump, plant
        for seed in range(40):
            outer,inner = plant((0,0,-1.2),30,(1,0),"{aw_leaf",(64,64),1,Random(seed))
            # No facet is upright, so none turns into a line from overhead.
            for brush,least in ((outer,0.35),(inner,0.12)):
                drawn = [normalize(f.normal) for f in brush.faces if f.texture!="skip"]
                self.assertGreater(min(abs(n[2]) for n in drawn),least)
                lowest = min(p[2] for p in brush.vertices)
                self.assertAlmostEqual(lowest,-1.2)     # one root, below the floor
                self.assertEqual(sum(abs(p[2]-lowest)<0.01 for p in brush.vertices),1)
        floor,wall = box(0,-64,-16,96,64,0),box(-16,-64,0,0,64,96)
        self.assertEqual(len(grass_clump(self.survey(floor,wall),0,0,1,0,0,30,Random(2),Counter())),1)
        ledge = box(0,-64,-16,4,64,0)
        self.assertEqual(grass_clump(self.survey(ledge,wall),0,0,1,0,0,30,Random(2),Counter()),[])

    def test_fieldstone_is_a_flush_card_with_no_rim_and_never_floats(self):
        from collections import Counter
        from types import SimpleNamespace
        from bspharness import box
        from maps.awoken.details import fallen_facing
        from maps.awoken.ruins import Survey
        wall = box(1184,860,-760,1420,896,-500,texture="aw_stone")
        survey = Survey(SimpleNamespace(entities=[],details=[]),[wall])
        cards = fallen_facing(survey,Counter())
        self.assertEqual(len(cards),1)
        drawn = [f for f in cards[0].faces if f.texture!="skip"]
        self.assertEqual([f.texture for f in drawn],["{aw_rubble"])
        verts = cards[0].face_vertices(drawn[0])
        self.assertTrue(all(abs(p[1]-896.5)<1e-6 for p in verts))
        self.assertEqual(len(survey.taken),1)       # raised blocks keep clear
        narrow = Survey(SimpleNamespace(entities=[],details=[]),[box(1184,860,-760,1290,896,-500,texture="aw_stone")])
        self.assertEqual(fallen_facing(narrow,Counter()),[])

    def test_stair_lips_overhang_each_open_riser_below_the_tread(self):
        from collections import Counter
        from bspharness import box
        from maps.awoken.details import stair_lips
        from maps.awoken.polish import FLIGHTS
        _,(x,y),(dx,_),(right,left),floor,rise,run,count = next(f for f in FLIGHTS if f[0]=="quad to lightning")
        steps = [box(x+k*run,y+right,floor-16,x+count*run+64,y+left,floor+rise*(k+1),texture="aw_stone") for k in range(count)]
        lips = stair_lips(self.survey(*steps),Counter())
        self.assertEqual(len(lips),count)
        for k,lip in enumerate(sorted(lips,key=lambda b:b.interior[0])):
            top = max(p[2] for p in lip.vertices)
            self.assertAlmostEqual(top,floor+rise*(k+1)-0.5)
            self.assertAlmostEqual(min(p[0] for p in lip.vertices),x+k*run-2.4)

    def test_blind_door_projects_little_and_closes_the_grooves_behind_it(self):
        from collections import Counter
        from maps.awoken.details import blind_door
        pieces = blind_door(1,928,1,448,-544,Counter())
        points = [p for b in pieces for p in b.vertices]
        self.assertLessEqual(max(p[1] for p in points),928+10)
        self.assertLessEqual(min(p[1] for p in points),928-28)
        self.assertGreaterEqual(min(p[2] for p in points),-544-1e-6)

    def test_box_items_lose_only_a_yaw_that_would_displace_them(self):
        from maps.awoken.build import square_box_item
        for name,angle,changed in (("item_health","270",True),("item_shells","44",True),
                                   ("item_rockets","360",False),("weapon_rocketlauncher","90",False)):
            keys = {"classname":name,"angle":angle}
            self.assertEqual(square_box_item(keys),changed)
            self.assertEqual("angle" in keys,not changed)
        self.assertFalse(square_box_item({"classname":"item_cells"}))

    def test_angled_and_wide_panels_fit_whole_motifs_without_cropping(self):
        from bspharness import Material
        from bspharness.kits import prism
        # Rotated 45-degree monument band like NE tower b=733 (271.5 x 128).
        tower = prism(((0,192),(192,0),(320,128),(128,320)),-500,-372,2,"aw_panel")
        library = {"aw_panel":{"width":128,"height":256},"aw_plaque":{"width":128,"height":128}}
        for face in tower.faces:
            n = normalize(face.normal)
            if abs(n[2]) >= 0.001:
                continue
            verts = tower.face_vertices(face)
            u_axis,_ = Material("aw_panel",projection="surface").axes(n)
            us = [dot(u_axis,p) for p in verts]
            span = max(us)-min(us)
            bottom,top = min(p[2] for p in verts),max(p[2] for p in verts)
            height = top-bottom
            d = dot(n,verts[0])
            anchor = (n[0]*d+u_axis[0]*min(us),n[1]*d+u_axis[1]*min(us),top)
            cols = max(1,round(span/(height/2)))
            mapped = Material("aw_panel",repeat=(span/cols,height),anchor=anchor,projection="surface").map_face(face,library)
            uvs = [mapped.uv(p) for p in verts]
            self.assertAlmostEqual(min(u for u,_ in uvs)/128,0.0,places=4)
            self.assertAlmostEqual(max(u for u,_ in uvs)/128,float(cols),places=4)
            self.assertAlmostEqual(min(v for _,v in uvs)/256,0.0,places=4)
            self.assertAlmostEqual(max(v for _,v in uvs)/256,1.0,places=4)

    def test_bsp2_architectural_groups_stay_separate_and_bounded(self):
        from collections import Counter
        from maps.awoken.details import architectural
        stats = Counter()
        groups = architectural(stats)
        self.assertEqual(len(groups),6)
        vbars,hbars,coffers,corbels,rings,claws = groups
        self.assertEqual(stats["grille_3d_frames"],11)
        self.assertEqual(stats["quad_coffers"],5)
        self.assertEqual(stats["drainage_spouts"],2)
        self.assertEqual(stats["bridge_corbels"],10)
        self.assertEqual(stats["pad_containment_rings"],4)
        self.assertGreater(len(vbars),30)
        self.assertGreater(len(hbars),20)
        # Central bridge corbels sit strictly above the z=-555 stringcourse and below z=-512.
        for b in corbels:
            xs = [p[0] for p in b.vertices]
            zs = [p[2] for p in b.vertices]
            if max(xs) < 1600 and max(zs) < -500:
                self.assertGreaterEqual(min(zs),-553.1)
                self.assertLessEqual(max(zs),-511.9)
        self.assertEqual(len(rings),32)
        self.assertEqual(len(claws),16)


if __name__=="__main__":
    unittest.main()
