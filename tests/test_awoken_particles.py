"""The optional particle variant must preserve its source and native artwork."""

import json
from pathlib import Path
import re
import tempfile
import unittest

from maps.awoken.particles import (AMBIENT_SPRITES, CANAL, CASCADE, DRIP_GRAVITY, PADS, SUN_MANGLE,
                                   ambient_effects, anchors, cascade_config, entity_bytes, sun_direction)

from bspharness.assets import files
from bspharness.pipeline import digest, write_json
from bspharness.source import read
from maps.awoken.particles import config, generate, png, LAYERS, SECTORS, effect_nodes


class AwokenParticleVariantTests(unittest.TestCase):
    def test_all_effect_sectors_are_reachable_with_short_explicit_names(self):
        script=config('map_variant')
        blocks=re.findall(r'r_part (\S+)\n\{\n(.*?)\n\}',script,re.S)
        names={name for name,body in blocks}
        self.assertEqual(len(names),len(effect_nodes()))
        self.assertTrue(all(not n.startswith('+') and len('map_variant.'+n)<64 for n in names))
        links={name:re.findall(r'^\s*assoc (\S+)',body,re.M) for name,body in blocks}
        visited=set();current='vortex'
        while current:
            self.assertIn(current,names)
            self.assertNotIn(current,visited)
            visited.add(current)
            current=links[current][0] if links[current] else None
        self.assertEqual(len(visited),SECTORS*len(LAYERS))
        # Child orbits must terminate and cannot spawn the entire root chain.
        emitted=set()
        bodies=dict(blocks)
        for root in visited:
            current=root;path=set()
            while current:
                self.assertIn(current,names)
                self.assertNotIn(current,path)
                path.add(current)
                children=re.findall(r'^\s*emit (\S+)',bodies[current],re.M)
                self.assertLessEqual(len(children),1)
                if children:
                    lifetime=float(re.search(r'^\s*die ([\d.]+)',bodies[current],re.M)[1])
                    start=float(re.search(r'^\s*emitstart ([\d.]+)',bodies[current],re.M)[1])
                    interval=float(re.search(r'^\s*emitinterval ([\d.]+)',bodies[current],re.M)[1])
                    self.assertLess(start,lifetime)
                    self.assertGreater(interval,lifetime)
                if current not in visited:
                    self.assertFalse(links[current])
                    self.assertIn('    count 0 0 1',bodies[current])
                    self.assertNotIn('    countextra ',bodies[current])
                current=children[0] if children else None
            emitted.update(path)
        self.assertEqual(emitted,names)

    def test_ambient_sites_reference_known_effects_and_preserve_pad_anchors(self):
        script=cascade_config()
        names=set(re.findall(r"^r_part (\S+)",script,re.M))
        linked=set(re.findall(r"^    (?:assoc|emit) (\S+)",script,re.M))
        blades={f"{gate}_{k:02d}" for gate in ("burst","flare") for k in range(1,18)}|{"burst_glow","flare_glow"}
        self.assertEqual(linked,{"spray","ring","bead","halo","wash","vapor","strand"}|{"glint_"+name for name in PADS}|blades)
        self.assertEqual(names,set(CASCADE)|linked)
        self.assertTrue(all(tex in {l["name"] for l in LAYERS}|set(AMBIENT_SPRITES)
                            for tex in re.findall(r"texture particles/awoken_pad/(\w+)",script)))
        old=anchors("map_variant",False)
        effects=anchors("map_variant",True)
        self.assertEqual(effects[:4],old)
        self.assertEqual(len(effects),4+sum(map(len,CASCADE.values())))
        self.assertEqual(len(set(e["origin"] for e in effects)),len(effects))
        for e in effects[4:]:
            self.assertEqual(e["classname"],"misc_emitter")
            self.assertIn(e["effect"],{"map_variant."+name for name in CASCADE})
        from bspharness.source import parse
        world = '{\n"classname" "worldspawn"\n}\n'
        self.assertEqual([e.keys for e in parse(world+entity_bytes(effects).decode())[1:]],effects)

    def test_ambient_effects_stay_finite_and_within_a_population_budget(self):
        effects=ambient_effects()
        population=0
        for name,settings in effects.items():
            keys={q.split()[0]:q.split()[1:] for q in settings}
            self.assertGreater(float(keys["die"][0]),0,name)
            self.assertLessEqual(float(keys["die"][0]),20 if name in ("shaft","beam") else 9,name)
            parent=lambda n:next((k for k,v in effects.items() if "assoc "+n in v or "emit "+n in v),None)
            rate=float(keys["count"][0]) or float(dict(q.split()[:2] for q in effects[parent(name)])["count"])
            owner=name
            while parent(owner):
                owner=parent(owner)
            population+=rate*float(keys["die"][0])*len(CASCADE[owner])
        # Every site at once; PVS and frustum culling remove most of them.
        self.assertLess(population,1100)

    def test_rays_cross_fade_at_constant_brightness(self):
        effects=ambient_effects()
        for name,settings in effects.items():
            if "rampmode lerp" in settings:
                # The engine starts a randomly shortened particle mid-ramp.
                self.assertEqual(len(next(q for q in settings if q.startswith("die ")).split()),2,name)
        for name in ("shaft","beam"):
            keys={q.split()[0]:q.split()[1:] for q in effects[name]}
            alpha=[float(q.split()[4]) for q in effects[name] if q.startswith("ramp ")]
            life,rate=float(keys["die"][0]),float(keys["count"][0])
            self.assertEqual((alpha[0],alpha[-1]),(0,0))
            def level(age):
                if not 0<=age<life:
                    return 0
                position=len(alpha)*age/life
                low=min(int(position),len(alpha)-1)
                high=min(low+1,len(alpha)-1)
                return alpha[low]+(alpha[high]-alpha[low])*(position-low)
            totals=[sum(level(t/10-k/rate) for k in range(20)) for t in range(300,600)]
            self.assertLess(max(totals)-min(totals),0.02*max(totals),name)
            # No single ray may change faster than a quarter of the beam a second.
            self.assertLess(max(abs(a-b) for a,b in zip(alpha,alpha[1:]))*len(alpha)/life,0.25*totals[0],name)

    def test_gate_wisps_fade_at_both_ends_of_their_lives(self):
        for name in ("rift","portal"):
            settings = ambient_effects()[name]
            self.assertIn("rampmode lerp",settings)
            alphas = [float(row.split()[4]) for row in settings if row.startswith("ramp ")]
            self.assertEqual((alphas[0],alphas[-1]),(0,0))
            self.assertEqual(alphas,alphas[::-1])
            self.assertGreater(max(alphas),0)
            self.assertLess(max(alphas),0.6)
            self.assertFalse(any(row.startswith("alphadelta ") for row in settings))

    def test_gate_blades_point_outward_past_the_frame_and_never_flicker(self):
        for root,across,half,height in (("burst",1,33,52),("flare",0,42,58)):
            blades=[v for k,v in ambient_effects().items() if k==root or re.fullmatch(root+r"_\d\d",k)]
            self.assertEqual(len(blades),18)
            turns=[]
            for settings in blades:
                keys={q.split()[0]:[float(x) for x in q.split()[1:]] for q in settings
                      if q.split()[0] in ("orgbias","velbias","die","stretchfactor","count")}
                place=(keys["orgbias"][across],keys["orgbias"][2])
                travel=(keys["velbias"][across],keys["velbias"][2])
                self.assertGreater(sum(a*b for a,b in zip(place,travel)),0)
                self.assertTrue(abs(place[0])>half or abs(place[1])>height)
                self.assertEqual(len(keys["die"]),1)
                self.assertGreater(keys["die"][0],2)
                alpha=[float(q.split()[4]) for q in settings if q.startswith("ramp ")]
                self.assertEqual((alpha[0],alpha[-1]),(0,0))
                turns.append(place)
            self.assertTrue({(x>0,z>0) for x,z in turns}=={(a,b) for a in (True,False) for b in (True,False)})

    def test_rays_follow_the_baked_sun_and_drops_meet_the_water(self):
        from maps.awoken.temple import temple_lighting
        yaw,pitch,_=map(float,temple_lighting()["_sun_mangle"].split())
        self.assertEqual((yaw,pitch),SUN_MANGLE)
        self.assertAlmostEqual(sum(q*q for q in sun_direction()),1)
        self.assertLess(sun_direction()[2],-0.8)
        drip={q.split()[0]:q.split()[1:] for q in ambient_effects()["drip"]}
        start=float(drip["emitstart"][0])
        for _,_,z in CASCADE["drip"]:
            height=z-DRIP_GRAVITY*start*start/2-CANAL
            self.assertGreater(height,1)
            self.assertLess(height,14)
        self.assertLess(start,float(drip["die"][0]))
        self.assertGreater(float(drip["emitinterval"][0]),float(drip["die"][0]))
        self.assertTrue(all(CANAL<z<CANAL+4 for name in ("ripple","plash") for _,_,z in CASCADE[name]))

    def test_waterfall_jet_centers_land_at_matching_foam_sites(self):
        effects = ambient_effects()
        settings = {q.split()[0]:q.split()[1:] for q in effects["ribbon"]}
        t = float(settings["die"][0])
        vx, vy, vz = map(float, settings["velbias"])
        g = float(settings["gravity"][0])
        self.assertEqual(len(CASCADE["ribbon"]), len(CASCADE["impact"]))
        for (x, y, z), target in zip(CASCADE["ribbon"], CASCADE["impact"]):
            self.assertEqual((x+vx*t, y+vy*t, z+vz*t-g*t*t/2), target)
            self.assertTrue(-576 < target[2] <= -573)
        for name in ("spray", "strand"):
            self.assertIn("texture drop", effects[name])
        self.assertIn("type udecal", effects["wash"])

    def test_cascade_loop_moves_down_by_one_eighth_and_wraps(self):
        from unittest.mock import patch
        from maps.awoken import particles
        # Use uniquely numbered scanlines so direction and wrap are unambiguous.
        rows = b"".join(i.to_bytes(2, "big")*1024 for i in range(1024))
        names = [f"textures/test/+{i}aw_fall.png" for i in range(8)]
        records = {n:dict(width=512, height=1024) for n in names}
        with tempfile.TemporaryDirectory() as tmp:
            def capture(path, width, height, pixels):
                self.assertEqual((width, height), (512, 1024))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(pixels)
            with patch.object(particles, "waterfall_tile", return_value=rows), \
                 patch.object(particles, "write_rgba", side_effect=capture):
                particles.waterfall_frames(Path(tmp), records, "test")
                for name in names:
                    self.assertEqual((Path(tmp)/name).read_bytes(), rows)
                    self.assertEqual(records[name]["sha256"], digest(Path(tmp)/name))
                    step = len(rows)//8
                    rows = rows[-step:]+rows[:-step]
                self.assertEqual((Path(tmp)/names[0]).read_bytes(), rows)
                del records[names[-1]]
                with self.assertRaisesRegex(ValueError, "complete temple waterfall"):
                    particles.waterfall_frames(Path(tmp), records, "test")

    def test_engine_rejects_unresolved_ambient_effects(self):
        from bspharness.qa import audit_log
        errors=audit_log('misc_emitter: unknown effect "map_variant.foam"',[])
        self.assertTrue(any("misc_emitter" in e for e in errors))

    def test_copy_preserves_entities_and_rebinds_map_texture_namespace(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'awoken.map'
            source.write_text('{\n"classname" "worldspawn"\n}\n'+
                              '{\n"classname" "trigger_push"\n"speed" "60"\n}\n'*4)
            original=source.read_bytes()
            art=root/'art';name='textures/awoken/aw_pad.png'
            png(art/name,'haze',size=128)
            records={name:dict(sha256=digest(art/name),width=128,height=128,
                              engine_name=name[:-4])}
            write_json(source.with_suffix('.assets.json'),dict(schema=1,map_sha256=digest(source),
                                                              root='art',files=records))
            write_json(source.with_suffix('.materials.json'),dict(schema=1,map_sha256=digest(source)))
            for suffix in ('routes.json','cameras.json'):
                write_json(source.with_suffix('.'+suffix),[])
            output=root/'variant.map';runtime=root/'runtime'
            generate(source,output,runtime)
            self.assertEqual(source.read_bytes(),original)
            self.assertTrue(output.read_bytes().startswith(original))
            entities=read(output)
            self.assertEqual(entities[:5],read(source))
            self.assertEqual(len(entities),9)
            self.assertTrue(all(e.keys['classname']=='light_globe' and not e.brushes
                                for e in entities[5:]))
            data=json.loads(output.with_suffix('.assets.json').read_text())
            rebound='textures/variant/aw_pad.png'
            self.assertNotIn(name,data['files'])
            self.assertEqual(data['files'][rebound]['engine_name'],rebound[:-4])
            self.assertEqual((runtime/rebound).read_bytes(),(art/name).read_bytes())
            self.assertEqual(len(files(runtime,data['files'])),len(LAYERS)+2)
            self.assertEqual(data['map_sha256'],digest(output))
            with self.assertRaisesRegex(ValueError,'fresh'):
                generate(source,output,runtime)
            self.assertEqual(source.read_bytes(),original)


if __name__=='__main__':
    unittest.main()
