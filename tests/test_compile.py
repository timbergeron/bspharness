"""Real compiler tests, enabled explicitly with BSPHARNESS_INTEGRATION=1."""

import os
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from bspharness import Brush, Face, Map, Material, Palette, arch, box, fixture, stairs
from bspharness.bsp import BSP
from bspharness.coverage import check
from bspharness.pipeline import ROOT, build, digest, package, verified_build
from bspharness.seams import bsp_surfaces
from bspharness.collision import EMPTY, SOLID, Hull
from bspharness.source import read
from bspharness.wad import make_blockout, miptex, write_wad, png


@unittest.skipUnless(os.environ.get("BSPHARNESS_INTEGRATION")=="1","set BSPHARNESS_INTEGRATION=1 after bootstrap")
class CompileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bspharness-test-",dir=ROOT/"out" if (ROOT/"out").exists() else ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.wad = make_blockout(self.root/"utility.wad")
        self.map = Map("Compile test",_minlight="16")
        self.map.room("room",(-256,-256,0),(256,256,256))
        self.map.entity("info_player_start",(0,0,24))
        self.map.light((64,64,160),300)
        self.source = self.map.write(self.root/"room.map",[self.wad])

    def test_all_formats_and_release_hashes(self):
        for fmt in ("bsp29","bsp2","2psb"):
            with self.subTest(fmt=fmt):
                result = build(self.source,self.root/fmt,"draft",fmt)
                self.assertTrue(BSP(result).validate(fmt)["passed"])
                verified_build(result)
                if fmt=="bsp29":
                    credits = self.root/"credits.txt"
                    credits.write_text("Original blockout; built with ericw-tools.\n")
                    package(result,self.root/"map.zip",credits)
                    qa = self.root/"qa.json"
                    evidence = {"passed":True,"bsp_sha256":digest(result),
                                "artifacts":verified_build(result)["artifacts"]}
                    qa.write_text(json.dumps(evidence))
                    package(result,self.root/"reviewed.zip",credits,qa)
                    evidence["artifacts"][result.with_suffix(".lit").name] = "changed-lighting"
                    qa.write_text(json.dumps(evidence))
                    with self.assertRaisesRegex(ValueError,"including colored lighting"):
                        package(result,self.root/"stale-qa.zip",credits,qa)
                    result.write_bytes(result.read_bytes()+b"changed")
                    with self.assertRaisesRegex(ValueError,"successful"):
                        verified_build(result)

    def test_stable_qbsp_with_plus_vis_and_light(self):
        result = build(self.source,self.root/"stable","draft",qbsp_dir=ROOT/"tools/ericw/stable")
        self.assertTrue(BSP(result).validate()["passed"])
        stages = verified_build(result)["stages"]
        for stage,directory in (("qbsp","stable"),("vis","plus"),("light","plus")):
            executable = Path(stages[stage]["command"][0])
            self.assertTrue(executable.is_relative_to(ROOT/"tools/ericw"/directory))

    def test_plus_decompiles_a_copy_to_valve_220(self):
        from bspharness.pipeline import DEFAULT_TOOLS, resolve_tool, run_stage
        result = build(self.source,self.root/"plus","draft")
        self.assertTrue(Path(verified_build(result)["stages"]["qbsp"]["command"][0])
                        .is_relative_to(ROOT/"tools/ericw/plus"))
        copy = self.root/"copy.bsp"
        copy.write_bytes(result.read_bytes())
        run_stage([resolve_tool(DEFAULT_TOOLS,"bsputil"),"-decompile",copy],
                  self.root,self.root/"decompile.log",30)
        self.assertTrue(read(self.root/"copy.decompile.map")[0].brushes)
        self.assertEqual(digest(copy),digest(result))

    def test_particle_entity_update_preserves_all_geometry_and_lighting_formats(self):
        from maps.awoken.particle_build import build as particle_build
        from maps.awoken.particles import PADS
        from bspharness.bsp import NAMES
        arena=Map('Entity copy',_minlight='16')
        arena.room('room',(-256,-256,0),(256,256,256),
                   Palette(wall=Material('bh_wall',repeat=(64,64))))
        arena.entity('info_player_start',(0,0,24));arena.light((64,64,160),300)
        original=arena.write(self.root/'original.map',[self.wad])
        variant=self.root/'variant.map'
        anchors='\n'.join('{\n"classname" "light_globe"\n"origin" "'+
                          ' '.join(map(str,p))+'"\n"light" "1"\n}\n' for p in PADS.values())
        variant.write_bytes(original.read_bytes()+b'\n'+anchors.encode('ascii'))
        contract=json.loads(original.with_suffix('.materials.json').read_text())
        contract['map_sha256']=digest(variant)
        variant.with_suffix('.materials.json').write_text(json.dumps(contract))
        variant.with_suffix('.assets.json').write_text(json.dumps(dict(schema=1,
                      map_sha256=digest(variant),root='.',files={})))
        variant.with_suffix('.particles.json').write_text(json.dumps(dict(
                      source_sha256=digest(original),map_sha256=digest(variant))))
        for fmt in ('bsp29','bsp2','2psb'):
            with self.subTest(fmt=fmt):
                reference=build(original,self.root/fmt,'final',fmt)
                saved=digest(reference)
                result=particle_build(reference,variant,self.root/('entity-'+fmt))
                a,b=BSP(reference),BSP(result)
                self.assertEqual(a.format,b.format)
                self.assertTrue(all(a.lump(n)==b.lump(n) for n in NAMES[1:]))
                self.assertEqual(digest(reference.with_suffix('.lit')),digest(result.with_suffix('.lit')))
                self.assertEqual(digest(reference),saved)
                self.assertEqual(len(b.entities()),len(a.entities())+4)
                verified_build(result)
        variant.write_bytes(variant.read_bytes().replace(b'info_player_start',b'info_player_deathmatch'))
        with self.assertRaisesRegex(ValueError,'exact original MAP'):
            particle_build(reference,variant,self.root/'unsafe-entity-update')

    def test_runtime_assets_are_bound_snapshotted_and_packaged(self):
        relative="textures/room/bh_wall.png"
        original=self.root/"art"/relative
        original.parent.mkdir(parents=True)
        png(original,62,62,bytes([100,110,120])*62*62)
        records={relative:{"sha256":digest(original),"width":62,"height":62,
                           "engine_name":"textures/room/bh_wall"}}
        effect="particles/map_room.cfg"
        script=self.root/"art"/effect;script.parent.mkdir()
        script.write_text('r_part vapor\n{\n type normal\n}\n')
        records[effect]={"sha256":digest(script),"kind":"fte_particles"}
        sidecar=self.source.with_suffix(".assets.json")
        sidecar.write_text(json.dumps({"schema":1,"map_sha256":digest(self.source),
                                       "root":"art","files":records}))
        result=build(self.source,self.root/"native","draft")
        manifest=verified_build(result)
        self.assertEqual(manifest["runtime_assets"],records)
        # A mutable incoming directory cannot alter the compiled snapshot.
        original.write_bytes(b"replaced after compile")
        verified_build(result)
        credits=self.root/"credits.txt";credits.write_text("Original test art")
        qa=self.root/"qa.json"
        report={"passed":True,"bsp_sha256":digest(result),"artifacts":manifest["artifacts"]}
        qa.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError,"external runtime textures"):
            package(result,self.root/"wrong.zip",credits,qa)
        report["runtime_assets"]=records;qa.write_text(json.dumps(report))
        archive=package(result,self.root/"native.zip",credits,qa)
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(z.read(relative),(result.parent/"runtime"/relative).read_bytes())
            self.assertEqual(z.read(effect),script.read_bytes())
        # Bind a new external texture set without altering compiled geometry,
        # collision, lighting, or the preserved original runtime snapshot.
        from bspharness.assets import bind
        png(original,128,128,bytes([90,110,100])*128*128)
        updated={relative:{**records[relative],"sha256":digest(original),"width":128,"height":128}}
        sidecar.write_text(json.dumps({"schema":1,"map_sha256":digest(self.source),
                                       "root":"art","files":updated}))
        variant=bind(result,sidecar,self.root/"variant")
        self.assertEqual(verified_build(variant)["artifacts"],manifest["artifacts"])
        self.assertEqual(verified_build(variant)["runtime_assets"],updated)
        self.assertEqual(verified_build(result)["runtime_assets"],records)
        with self.assertRaisesRegex(ValueError,"external runtime textures"):
            package(variant,self.root/"wrong-variant.zip",credits,qa)
        (result.parent/"runtime"/relative).write_bytes(b"changed in build")
        with self.assertRaisesRegex(ValueError,"Modified or missing"):
            verified_build(result)
        stale=json.loads(sidecar.read_text());stale["map_sha256"]="0"*64
        sidecar.write_text(json.dumps(stale))
        with self.assertRaisesRegex(ValueError,"manifest is stale"):
            build(self.source,self.root/"stale-native","draft")
        with self.assertRaisesRegex(ValueError,"compiled MAP hash"):
            bind(variant,sidecar,self.root/"stale-variant")

    def test_lighting_profile_contracts(self):
        for profile in ("mono","showcase"):
            with self.subTest(profile=profile):
                result = build(self.source,self.root/profile,profile)
                report = BSP(result).validate()
                self.assertTrue(report["passed"])
                if profile=="mono":
                    self.assertFalse(result.with_suffix(".lit").exists())
                    self.assertNotIn("RGBLIGHTING",report["bspx"])
                else:
                    self.assertTrue({"RGBLIGHTING","DECOUPLED_LM","LIGHTGRID_OCTREE","LIGHTING_E5BGR9"}.issubset(report["bspx"]))

    def test_plus_missing_hidden_texture_fails_before_vis(self):
        # A missing tool texture can be removed by CSG and escape BSP-only checks.
        self.map.detail(box(40,40,10,60,60,40,texture="bh_wall",bottom="skip"))
        no_skip = write_wad(self.root/"no_skip.wad", {
            name:miptex(name,64,64,bytes([9])*4096)
            for name in ("bh_wall","bh_ceil","bh_floor")})
        source = self.map.write(self.root/"hidden.map",[no_skip])
        with self.assertRaisesRegex(ValueError,"Missing texture"):
            build(source,self.root/"missing","draft")
        self.assertFalse(list((self.root/"missing").rglob("vis.log")))

    def test_missing_texture_and_leak_fail_and_invalidate_previous_build(self):
        build(self.source,self.root/"failed","draft")
        self.source.write_text(self.source.read_text().replace("bh_wall","unavailable"))
        with self.assertRaises(ValueError):
            build(self.source,self.root/"failed","draft")
        self.assertFalse((self.root/"failed/room/draft/build.json").exists())
        # A floor without enclosing walls is an intentional leak.
        self.source.write_text('{\n"classname" "worldspawn"\n"wad" "'+self.wad.as_posix()+'"\n'+
                               box(-256,-256,-64,256,256,0).text()+'\n}\n'+
                               '{\n"classname" "info_player_start"\n"origin" "0 0 24"\n}\n')
        with self.assertRaises(ValueError):
            build(self.source,self.root/"leaked","draft")
        self.assertFalse((self.root/"leaked/room/draft/build.json").exists())

    def material_source(self, density_mismatch=False):
        extra = write_wad(self.root/"extra.wad",{
            "tile64":miptex("tile64",64,64,bytes([9])*4096),
            "tile128":miptex("tile128",128,128,bytes([9])*16384),
            "wide":miptex("wide",128,64,bytes([9])*8192)})
        small = Material("tile64",repeat=(128,128),anchor=(64,32,0),family="tiles")
        large = Material("tile128",repeat=(256 if density_mismatch else 128,128),
                         anchor=(64,32,0),family="tiles")
        wall = Material("wide",repeat=(128,256),anchor=(0,0,32))
        arena = Map("Material compile test",_minlight="16")
        arena.room("west",(-256,-128,0),(0,128,256),Palette(wall=wall,floor=small))
        arena.room("east",(0,-128,0),(256,128,256),Palette(wall=wall,floor=large))
        arena.wall_run(wall,[(-256,-128),(256,-128),(256,128),(-256,128),(-256,-128)])
        arena.entity("info_player_start",(-128,0,24))
        arena.light((0,0,160),300)
        return arena.write(self.root/"materials.map",[extra,self.wad])

    def test_compiled_materials_and_wrapped_corners_in_all_formats(self):
        source = self.material_source()
        for fmt in ("bsp29","bsp2","2psb"):
            with self.subTest(fmt=fmt):
                result = build(source,self.root/f"materials-{fmt}","draft",fmt)
                report = json.loads((result.parent/"seams.json").read_text())
                self.assertTrue(report["passed"])
                self.assertGreater(report["checked_wrapped_edges"],0)
                self.assertEqual(report["unchecked_wall_corners"],0)
                self.assertEqual(report["warnings"],[])
                surfaces = bsp_surfaces(BSP(result))
                for texture,size in (("tile64",64),("tile128",128)):
                    faces = [s for s in surfaces if s.texture==texture]
                    self.assertTrue(faces)
                    for face in faces:
                        self.assertEqual(face.uv((64,32,0)),(0,0))
                        self.assertEqual(face.uv((192,-96,0)),(size,size))
                for face in (s for s in surfaces if s.texture=="wide"):
                    self.assertEqual(face.density(),(1,0.25))
                verified_build(result)

    def test_compiled_misalignment_and_repeat_mismatch_fail_build(self):
        source = self.material_source()
        # Move only tile128's U offset by eight pixels. Update the source
        # hash to test compiled UV rejection, rather than stale metadata.
        lines = source.read_text().splitlines()
        for index,line in enumerate(lines):
            if " tile128 " in line:
                lines[index] = line.replace("[ 1 0 0 -64 ]","[ 1 0 0 -56 ]")
        source.write_text("\n".join(lines)+"\n")
        sidecar = source.with_suffix(".materials.json")
        contract = json.loads(sidecar.read_text())
        contract["map_sha256"] = digest(source)
        sidecar.write_text(json.dumps(contract))
        with self.assertRaisesRegex(ValueError,"Texture seam checks failed"):
            build(source,self.root/"misaligned","draft")
        evidence, = (self.root/"misaligned/materials/draft").glob("run-*/seams.json")
        self.assertIn("uv_discontinuity",json.loads(evidence.read_text())["counts"])
        source = self.material_source(density_mismatch=True)
        with self.assertRaisesRegex(ValueError,"Texture seam checks failed"):
            build(source,self.root/"density","draft")

    def test_material_contract_and_evidence_hashes(self):
        source = self.material_source()
        original = source.read_text()
        source.write_text(original+"// changed\n")
        with self.assertRaisesRegex(ValueError,"contract is stale"):
            build(source,self.root/"stale","draft")
        source.write_text(original)
        result = build(source,self.root/"evidence","draft")
        credits = self.root/"credits.txt"
        credits.write_text("Original test textures.\n")
        archive = package(result,self.root/"materials.zip",credits)
        import zipfile
        with zipfile.ZipFile(archive) as release:
            self.assertIn("seams.json",release.namelist())
            self.assertIn("source/materials.materials.json",release.namelist())
        evidence = result.parent/"seams.json"
        evidence.write_text(evidence.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"Modified material/seam evidence"):
            verified_build(result)
        with self.assertRaisesRegex(ValueError,"Modified material/seam evidence"):
            package(result,self.root/"tampered.zip",credits)

    def test_wad_precedence_matches_material_dimension_lookup(self):
        first = write_wad(self.root/"first.wad",{"duplicate":miptex("duplicate",64,64,bytes([9])*4096)})
        last = write_wad(self.root/"last.wad",{"duplicate":miptex("duplicate",128,128,bytes([9])*16384)})
        self.map.airs.clear()
        self.map.room("room",(-256,-256,0),(256,256,256),
                      Palette(floor=Material("duplicate",repeat=(128,128))))
        source = self.map.write(self.root/"precedence.map",[first,last,self.wad])
        for compiler in ("plus","stable"):
            with self.subTest(compiler=compiler):
                result = build(source,self.root/f"precedence-{compiler}","draft",
                               qbsp_dir=ROOT/"tools/ericw"/compiler)
                faces = [s for s in bsp_surfaces(BSP(result)) if s.texture=="duplicate"]
                self.assertTrue(faces)
                self.assertTrue(all(s.size==(128,128) for s in faces))
                self.assertTrue(all(s.density()==(1,1) for s in faces))

    def test_compiler_detail_roles_preserve_selected_collision_in_all_formats(self):
        self.map.structural(box(-144,-16,0,-112,16,64))
        self.map.detail(box(-80,-16,0,-48,16,64))
        self.map.detail(box(-16,-16,0,16,16,64),mode="wall")
        self.map.detail(box(48,-16,0,80,16,64),mode="fence")
        self.map.detail(box(112,-16,0,144,16,64),mode="illusionary",_shadow="1")
        source = self.map.write(self.root/"roles.map",[self.wad])
        for fmt in ("bsp29","bsp2","2psb"):
            with self.subTest(fmt=fmt):
                result = build(source,self.root/f"roles-{fmt}","draft",fmt)
                bsp = BSP(result)
                hull = Hull(bsp)
                self.assertEqual(hull.contents((-128,0,48)),SOLID)
                self.assertEqual(hull.contents((-64,0,48)),SOLID)
                self.assertEqual(hull.contents((0,0,48)),SOLID)
                self.assertEqual(hull.contents((64,0,48)),SOLID)
                self.assertEqual(hull.contents((128,0,48)),EMPTY)
                self.assertEqual(bsp.count("models"),1)
                self.assertFalse(any(e["classname"].startswith("func_detail") for e in bsp.entities()))

    def test_compiled_stair_surfaces_arch_clearance_and_fixture(self):
        self.map.structural(*stairs((-192,64,0),width=96,rise=12,run=48,steps=4))
        self.map.detail(*arch((0,0,0),width=160,spring=104,rise=64,thickness=16,wall_height=256),mode="detail")
        fixture(self.map,(-32,240,96),(32,248,144),offset=16)
        source = self.map.write(self.root/"kits.map",[self.wad])
        result = build(source,self.root/"kits","draft")
        hull = Hull(BSP(result))
        for i in range(4):
            self.assertEqual(hull.contents((-168+i*48,112,(i+1)*12+24.1)),EMPTY)
            self.assertEqual(hull.contents((-168+i*48,112,(i+1)*12+10)),SOLID)
        self.assertEqual(hull.contents((0,0,24.1)),EMPTY)
        self.assertEqual(hull.contents((100,0,48)),SOLID)
        self.assertEqual(hull.contents((0,0,220)),SOLID)

    def test_explicit_build_budgets_fail_and_metrics_match_actual_bsp(self):
        result = build(self.source,self.root/"budget","draft",budgets={"faces":5000,"clipnodes":5000})
        manifest = verified_build(result)
        self.assertEqual(manifest["metrics"],BSP(result).metrics())
        with self.assertRaisesRegex(ValueError,"Build budget exceeded"):
            build(self.source,self.root/"budget","draft",budgets={"faces":1})
        self.assertFalse((result.parent/"build.json").exists())

    def test_imported_explicit_shell_seals_without_generated_room_geometry(self):
        imported=read(self.source)
        arena=Map("Imported test",shell="explicit",_minlight="16")
        arena.structural(*(b.mapped(lambda f:f.texture) for b in imported[0].brushes))
        for entity in imported[1:]:
            keys=entity.keys.copy();name=keys.pop("classname");origin=keys.pop("origin",None)
            arena.entity(name,tuple(map(float,origin.split())) if origin else None,**keys)
        source=arena.write(self.root/"imported.map",[self.wad])
        for fmt in ("bsp29","bsp2","2psb"):
            result=build(source,self.root/f"import-{fmt}","draft",fmt)
            self.assertTrue(BSP(result).validate(fmt)["passed"])
            self.assertEqual(Hull(BSP(result)).contents((0,0,24.1)),EMPTY)
        # Removing an outer structural wall must expose a leak, not trigger
        # an automatically generated box that conceals the missing geometry.
        before=len(arena.details)
        arena.details=[b for b in arena.details if min(p[0] for p in b.vertices)<255.9]
        self.assertLess(len(arena.details),before)
        source=arena.write(source,[self.wad])
        with self.assertRaises(ValueError):build(source,self.root/"import-leaked","draft")

    def test_coverage_finds_ground_swallowed_by_a_slab_in_the_same_model(self):
        """Uneven triangles draw whole until world detail passes through them."""
        def point(i, j):
            return (i*24-96,j*24-96,20+(i*7+j*5+i*j*3)%8/4)
        ground = []
        for i in range(8):
            for j in range(8):
                a,b,c,d = point(i,j),point(i+1,j),point(i+1,j+1),point(i,j+1)
                for tri in ((a,b,c),(a,c,d)):
                    low = tuple((x,y,2) for x,y,_ in tri)
                    faces = [Face(tri,"bh_floor"),Face(low,"bh_floor")]
                    faces += [Face((low[k],low[(k+1)%3],tri[(k+1)%3]),"bh_floor") for k in range(3)]
                    ground.append(Brush(faces,tuple(sum(p[k] for p in tri+low)/6 for k in range(3))))
        self.map.detail(*ground,mode="illusionary",_phong="1")
        up = lambda face: face.normal[2]>0
        result = build(self.map.write(self.root/"ground.map",[self.wad]),self.root/"ground","draft")
        check(result,ground,up)
        slab = box(-100,-100,20.5,100,100,21,"bh_trim")
        self.map.entity("func_illusionary",brushes=(slab,))
        result = build(self.map.write(self.root/"apart.map",[self.wad]),self.root/"apart","draft")
        check(result,ground,up)
        self.map.entities.pop()
        self.map.detail(slab,mode="illusionary")
        result = build(self.map.write(self.root/"sunk.map",[self.wad]),self.root/"sunk","draft")
        with self.assertRaisesRegex(ValueError,"not drawn exactly once"):
            check(result,ground,up)


if __name__=="__main__":
    unittest.main()
