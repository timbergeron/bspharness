"""Adapt 4Bidden's recovered Q2 Awoken brushwork to stock Quake 1."""

import argparse
from collections import Counter
from dataclasses import replace
from math import sqrt
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from bspharness import Bounds, Map, Material, Move, WalkRoute, box, lighting_recipe
from bspharness.geometry import Brush, normalize, dot, vector
from bspharness.pipeline import DEFAULT_TOOLS, digest, resolve_tool, run_stage, write_json
from bspharness.source import read
from bspharness.wad import make_blockout
from maps.awoken.materials import make_materials, bind_runtime
from maps.awoken.polish import carvings, temple_details, gate_clasps, gate_keys, stair_ramps, unroll
from maps.awoken.temple import build_temple, temple_lighting
from maps.awoken.geometry import profiles
from maps.awoken.ruins import ruins
from maps.awoken.vista import open_horizon

SOURCE_SHA256 = "17451ce49877375e4e0efdc4ba306be1044275fc7ec3c909c7cf76730f9bf251"


BOX_ITEMS = {"item_health","item_shells","item_spikes","item_rockets","item_cells"}


def square_box_item(keys):
    """Quake turns a box item about its corner, not its middle, so a yaw kept
    from Quake 2 draws the box up to 32 units from where it is touched."""
    if keys["classname"] in BOX_ITEMS and float(keys.get("angle",0))%360:
        keys.pop("angle")
        return True
    return False


def clean_rotor(brush):
    """Remove decompiler slivers on the static, non-colliding pad spokes."""
    for face in brush.faces:
        normal=normalize(face.normal)
        if len(brush.faces)<=6 or max(abs(n) for n in normal[:2])<0.999999:
            continue
        try:
            candidate=Brush.from_planes(f for f in brush.faces if f is not face)
        except ValueError:
            continue  # Removing a real side would open the brush.
        # Require containment within a thousandth of a unit of the old plane.
        if all(dot(normal,vector(v,face.points[1]))<0.001 for v in candidate.vertices):
            brush=candidate
    return brush


def generate(reference, stock_wad, output, style="video"):
    if digest(reference)!=SOURCE_SHA256:
        raise ValueError("This Awoken recipe expects the recorded 4Bidden Q2 reference BSP")
    work = ROOT/"out/references/awoken/conversion"
    work.mkdir(parents=True,exist_ok=True)
    original = work/"reference.bsp"
    shutil.copy2(reference,original)
    decompiler,_ = run_stage([resolve_tool(DEFAULT_TOOLS,"bsputil"),"-decompile",original],
              work,work/"decompile.log",180)
    entities = read(original.with_suffix(".decompile.map"))
    video = style in ("video", "temple")
    art_wad = build_temple() if style == "temple" else make_materials() if video else None
    arena = Map("Awoken — Quake 1",shell="explicit",
                **lighting_recipe(sun=120 if video else 300,sky=80 if video else 180,minlight=20 if video else 38,
                                  bounce=1 if video else 2,dirt=0.35 if video else 0.25,
                                  sun_color=(235,245,220) if video else (255,222,185),
                                  sky_color=(190,215,235) if video else (165,195,235)))
    # ASCII engine metadata; original brushwork and gameplay positions remain.
    arena.worldspawn["message"] = "Awoken - Quake 1"
    if style == "temple":
        arena.worldspawn.update(temple_lighting())
        arena.worldspawn["fog"] = "0.031 0.50 0.64 0.57"
        # Opaque canals whatever the player's r_wateralpha. The waterfall and
        # gate film are entities with their own alpha.
        arena.worldspawn.update(wateralpha="1",slimealpha="1")
    if video:
        # Smooth the 22.5-degree support facets while keeping 45-degree
        # frame chamfers and recessed architectural joints sharp.
        arena.worldspawn.update(_phong_angle="30",_phong_angle_concave="1")
        arena.worldspawn["sky"] = "awoken"
    wall = Material("aw_stone",repeat=(256,256),family="ashlar",projection="axial_wrap") if video else Material("city4_2",repeat=(128,128))
    stone = Material("aw_trim", repeat=(128,128), projection="axial_wrap") if video else Material("stone1_7",repeat=(128,128))
    rock = stone if video else Material("rock3_7",repeat=(128,128))
    floor = Material("aw_pave",repeat=(128,128),family="paving") if video else Material("ground1_6",repeat=(128,128))
    trim = Material("aw_trim", repeat=(128,128), projection="axial_wrap") if video else Material("metalt2_3",repeat=(64,64))
    light = Material("aw_light",repeat=(128,32)) if video else Material("tlight02",repeat=(64,64))
    materials = {
        "1und/grudbr1a":wall,"1und/rtnick2d":stone,"1und/rtbrockbm":rock,
        "1und/flo3":floor,"1und/flo4b":floor,"stark/brickfloor2":floor,
        "1und/hrudgb":trim,"1und/grudsign2":Material("aw_panel",repeat=(64,128)) if video else Material("rune2_3",repeat=(64,64)),
        "1und/grud1ctr":stone,"1und/gnotiley31":Material("aw_metal",repeat=(128,128),projection="axial_wrap") if video else Material("afloor1_4",repeat=(128,128)),
        "1und/rtgnobr":stone,"1und/grud1atr":wall,"1und/pieaseds":trim,
        "1und/grud-br1":wall,"1und/rtgnobotd":stone,"1und/flo2a":floor,
        "mosswall/mossfloor02":floor,"1und/rtgriff":stone,"1und/ttzutilgr":light,
        "1und/contilec":stone,"e3u3/bluelite":light,"e1u1/grnx2_1":light,
        "e2u3/lead1_2":trim}
    def material(f):
        if f.texture=="e1u1/skip":return "skip"
        if f.texture=="e1u1/clip":return "clip"
        if f.texture=="e1u1/trigger":return "trigger"
        if f.flags&4 or f.texture=="e1u1/sky1":return "sky_aw" if video else "sky1"
        if f.contents&32:return Material("*aw_water" if video else "*water0",repeat=(128,128))
        if f.texture not in materials:raise ValueError(f"Unmapped source texture: {f.texture}")
        return materials[f.texture]
    changes = Counter()
    emitters, solids, cornices, reskin_regions = [], [], [], []
    for entity in entities:
        name = entity.keys["classname"]
        # Plus can recover Q2 world brushes inside compiler-only groups.
        # Classify their individual contents before converting game entities.
        group = name
        if name in ("func_group","func_detail_fence","func_illusionary_visblocker"):
            name = "worldspawn"
        brushes = []
        for source in entity.brushes:
            if all(f.contents&16777216 for f in source.faces):
                changes["origin brushes removed"]+=1
                continue
            if all(f.contents&268435456 and not f.contents&32 for f in source.faces):
                if video and any(f.texture in ("stark/vine06","stark/dk_vines") for f in source.faces):
                    vine = source.mapped(lambda f:Material("{aw_vines" if f.texture=="stark/dk_vines" else "{aw_vine",repeat=(256,256),anchor=(0,0,-192))
                                         if f.texture in ("stark/vine06","stark/dk_vines") else "skip")
                    arena.detail(vine,mode="illusionary",_shadow="1")
                    changes["nonblocking vine brushes restored"]+=1
                    continue
                changes["Q2 alpha foliage/decal brushes removed"]+=1
                continue
            if (style=="temple" and name=="worldspawn" and
                    all(f.contents&64 and f.flags&128 and f.flags&4 for f in source.faces)):
                # Q2 translucent nodraw sky lights are neither solid nor visible.
                # A literal Q1 sky brush here makes a hole in the floor or wall.
                x,y,z=source.mapped("skip").interior
                arena.light((x,y+48,z) if y<500 else (x,y,z+48),205,(196,235,211))
                changes["invisible Q2 sky fixtures replaced by fill lights"]+=1
                continue
            if video and name=="worldspawn" and any(f.contents&32 and f.flags&64 for f in source.faces):
                # Q2's flowing/translucent waterfall is a visual sheet, not
                # another opaque green pool wall. Fitz/QSS alpha works with
                # stock id1 QuakeC; texture animation supplies downward flow.
                fall=source.mapped(Material("+0aw_fall",repeat=(128,256),anchor=(0,0,-192)))
                arena.entity("func_illusionary",brushes=(fall,),alpha="0.59" if style=="temple" else "0.42",_alpha="0.59" if style=="temple" else "0.42",_shadow="0")
                changes["flowing waterfall brushes made translucent"]+=1
                continue
            brush = source.mapped(material)
            if name=="func_rotating" and style=="temple":
                brush=clean_rotor(brush)
            if video and any(f.texture in ("1und/rtbrockbm","e2u3/lead1_2") for f in source.faces):
                # Preserve the previous stone-role selection during profiling;
                # apply the final cliff/metal art to its descendants afterwards.
                name_skin = "aw_cliff" if any(f.texture=="1und/rtbrockbm" for f in source.faces) else "aw_metal"
                reskin_regions.append((name_skin,[(normalize(f.normal),f.points[1]) for f in brush.faces]))
            if video and name=="worldspawn" and any(f.texture=="1und/hrudgb" for f in source.faces):
                cornices.append(brush)
            if name=="worldspawn":
                contents = source.faces[0].contents
                if group=="func_illusionary_visblocker":
                    arena.detail(brush,mode="illusionary")
                    continue
                if group=="func_detail_fence":
                    arena.detail(brush,mode="fence")
                    continue
                if not contents&(64|65536|32):solids.append(brush)
                if any(f.flags&4 for f in source.faces) or contents&65536:
                    arena.structural(brush)
                elif contents&64:
                    arena.detail(brush,mode="illusionary",_shadow="1")
                elif contents&134217728 and not contents&32:
                    arena.detail(brush)
                else:
                    arena.structural(brush)
                changes["world brushes retained"]+=1
                # Q2 uses surface emission instead of point-light entities.
                # Recover its low-power trim glow and stronger blue fixtures.
                for raw,face in zip(source.faces,brush.faces):
                    if raw.flags&1 and not raw.flags&4 and not raw.contents&32:
                        vertices = brush.face_vertices(face)
                        if vertices:
                            center = tuple(sum(p[i] for p in vertices)/len(vertices) for i in range(3))
                            n = normalize(face.normal)
                            emitters.append((tuple(center[i]+n[i]*20 for i in range(3)),
                                             min(360,70+sqrt(max(0,raw.value))*10),
                                             (110,170,255) if video and raw.texture=="e3u3/bluelite" else
                                             (175,205,255) if raw.texture=="e3u3/bluelite" else
                                             (205,235,215) if video else (255,220,175)))
            else:
                brushes.append(brush)
        if name=="worldspawn":continue
        keys = {k:v for k,v in entity.keys.items() if k not in ("classname","model")}
        if name=="func_rotating":
            # Vanilla id1 has no Q2 func_rotating. Preserve the five floor-pad
            # ornaments as nonblocking static compiler detail.
            arena.detail(*brushes,mode="illusionary",_shadow="1")
            changes["rotating ornaments made static"]+=1
        elif name in ("trigger_push","trigger_hurt"):
            if name=="trigger_push" and keys.get("angle")=="-1":
                # id1 replaces horizontal velocity on contact, and Quake's
                # air acceleration cannot carry a vertical launch off these
                # broad pads. Give each lift its required landing direction.
                pitch,yaw,speed={"57":(-70,90,60),"55":(-75,270,57),
                                 "60":(-75,180,62)}[keys["speed"]]
                keys.pop("angle")
                keys.update(angles=f"{pitch} {yaw} 0",speed=str(speed))
                changes["vertical pads angled toward Q1 landing ledges"]+=1
            arena.entity(name,brushes=brushes,**keys)
        elif name=="misc_teleporter_dest":
            p=tuple(map(float,keys.pop("origin").split())); p=(p[0],p[1],p[2]+9)
            arena.entity("info_teleport_destination",p,**keys)
        elif name=="misc_teleporter":
            x,y,z=map(float,keys.pop("origin").split())
            arena.entity("trigger_teleport",brushes=(box(x-24,y-24,z-24,x+24,y+24,z+40,texture="trigger"),),
                         target=keys["target"])
            arena.detail(box(x-28,y-28,z-24,x+28,y+28,z-20,texture=trim,top=light),mode="wall")
        elif name=="item_armor_shard":
            changes["armor shards removed"]+=1
        else:
            mapping={"weapon_machinegun":"weapon_nailgun","weapon_chaingun":"weapon_supernailgun",
                "weapon_hyperblaster":"weapon_supernailgun","weapon_railgun":"weapon_lightning",
                "weapon_supershotgun":"weapon_supershotgun","weapon_rocketlauncher":"weapon_rocketlauncher",
                "weapon_grenadelauncher":"weapon_grenadelauncher","ammo_shells":"item_shells",
                "ammo_bullets":"item_spikes","ammo_slugs":"item_cells","ammo_grenades":"item_rockets",
                "ammo_rockets":"item_rockets","ammo_cells":"item_spikes","item_health_large":"item_health",
                "item_health_mega":"item_health","item_armor_combat":"item_armor2",
                "item_armor_jacket":"item_armor1","item_quad":"item_artifact_super_damage",
                "info_player_start":"info_player_start","info_player_deathmatch":"info_player_deathmatch"}
            if name not in mapping:raise ValueError(f"Unmapped source entity: {name}")
            p=tuple(map(float,keys.pop("origin").split()))
            if not name.startswith("info_player"):
                p=(p[0],p[1],p[2]+8)
            if name=="info_player_start":
                p=(p[0]-4,p[1],p[2])   # Q1's hull touched the wall beside the Q2 start
            if name=="item_health_mega":keys["spawnflags"]="2"
            if name=="ammo_slugs":keys["spawnflags"]="1" # large cells supply the rail -> lightning replacement
            if name=="item_quad":keys["spawnflags"]="1792" # absent on every SP skill; retained in DM
            mapped=mapping[name]
            if mapped in ("item_health","item_shells","item_spikes","item_rockets","item_cells"):
                # Q2 authored item centers; id1 ammo/health use a 0..32 box.
                p=(p[0]-16,p[1]-16,p[2])
            if mapped=="item_spikes" and tuple(map(round,p)) in ((944,2000,-552),(1984,496,-584)):
                mapped="item_cells"; keys["spawnflags"]="1" # supply LG across both halves (7/7/7 + 3 large cells)
            if name=="item_armor_combat" and p[0]<1000:mapped="item_armorInv"
            arena.entity(mapped,p,**keys)
            changes[name+" -> "+mapped]+=1
            if name=="info_player_deathmatch":
                arena.light((p[0],p[1],p[2]+104),180,(195,215,240))
    # Match-end intermission cameras (eye height = camera origin + 22u view_ofs).
    for origin,mangle in (((1744,1088,-298),"16 160 0"),
                          ((1576,2110,-502),"-6 226 0"),
                          ((650,1540,-459),"-9 167 0")):
        arena.entity("info_intermission",origin,mangle=mangle)
    changes["info_intermission cameras added"]=3
    # Discard emitters buried behind another recovered solid, rather than
    # nudging lights through walls and lighting the wrong room.
    solid_planes=[(Bounds(tuple(min(p[i] for p in b.vertices) for i in range(3)),
                         tuple(max(p[i] for p in b.vertices) for i in range(3))),
                   [(normalize(f.normal),f.points[1]) for f in b.faces]) for b in solids]
    seen=set()
    for p,intensity,color in emitters:
        if p in seen or any(bounds.contains(p) and all(dot(n,vector(p,o))<0 for n,o in planes)
                            for bounds,planes in solid_planes):continue
        if style=="temple" and 1570<p[0]<1800 and 1072<p[1]<1220 and p[2]<-570:
            intensity *= 0.18
        seen.add(p);arena.light(p,intensity,color)
    changes["recovered exposed surface lights"]=len(seen)
    # Broad fill within the covered courts keeps paths readable under the
    # retained roofs while preserving the warmer fixture/cooler sky contrast.
    for p in ((1408,1664,-580),(768,1120,-580),(1000,1120,-580),(1600,1152,-570),
              (1968,1552,-330),(1408,2048,-420),(768,1456,-340),(1312,736,-440),
              (1792,544,-440),(2500,1000,-420),(2400,1700,-450)):
        if style=="temple":
            if p==(1408,2048,-420): p=(1424,1984,-412)
            if p==(1600,1152,-570): p=(1512,1112,-600)
            power=145 if p==(1512,1112,-600) else 267
            arena.light(p,power,(194,232,222),delay="2",wait="0.81")
            continue
        arena.light(p,350,(210,235,225) if video else (210,225,255),delay="2",wait="0.7")
    ornaments = []
    geometry = None
    if video:
        geometry = profiles(arena,solids,cornices)
        changes["stone brushes with eased exposed edges"] = geometry["eased_brushes"]
        changes["exposed stone edges eased"] = geometry["eased_edges"]
        changes["upper stone bands with recessed cornice profiles"] = geometry["profiled_cornices"]
        if style=="temple":
            changes["temple surround and inset pieces"] = temple_details(arena)
        ornaments = carvings(arena,solids)
        changes["beveled carved wall reliefs added"] = len(ornaments)
        if style=="temple":
            changes.update(ruins(arena,solids))
            arena.entity("func_illusionary",_hulls="1",_shadow="0",brushes=(*gate_keys(),*gate_clasps(0,1674,1152,-676,32,52)))
            ramps = stair_ramps()
            arena.structural(*ramps)
            changes["stair flights smoothed with player clip"] = len(ramps)
            # Plasma fills the narrow throat of the gate, behind the keyed frame.
            # The trigger keeps its bounds and carries players off before it.
            film = Material("*aw_rift",repeat=(63,103),anchor=(0,1120.5,-624.5))
            arena.entity("func_illusionary",alpha="0.9",_alpha="0.9",_shadow="0",_hulls="1",
                         brushes=(box(1700,1120.5,-727.5,1701,1183.5,-624.5,texture=film),))
        # Cool cues at the four lifts and teleporter, restrained against the
        # neutral stone instead of making every doorway blue metal.
        for x,y,z in ((1408,1908,-720),(768,844,-720),(684,1696,-720),(1904,1008,-700)):
            radius=40
            if style=="temple" and z==-720:
                # The actual rotor tops stand eight units above the floor.
                x,y={(1408,1908):(1408,1904),(768,844):(768,848),(684,1696):(688,1696)}[x,y]
                z,radius=-711,48
            arena.detail(box(x-radius,y-radius,z-17,x+radius,y+radius,z-15.5,texture=trim,
                             top=Material("aw_pad",repeat=(2*radius,2*radius),anchor=(x-radius,y+radius,z))),
                         mode="illusionary")
            arena.light((x,y,z+88),118 if style=="temple" else 200,(64,160,255) if style=="temple" else (105,155,255),delay="2",wait="0.8")
        arena.light((1652,1152,-652),78 if style=="temple" else 250,(52,138,255) if style=="temple" else (90,150,255),delay="2",wait="0.6")
        arena.light((1408,1920,-652),60 if style=="temple" else 200,(100,170,255),delay="2",wait="0.7")
    # Initial viewpoints are fixed in source coordinates for visual iteration.
    arena.camera("central-courtyard",(1744,1088,-320),(16,160,0))
    arena.camera("rocket-terrace",(1248,736,-536),(8,155,0))
    arena.camera("lower-arena",(1408,1696,-650),(8,180,0))
    arena.camera("mega-balcony",(1552,2048,-400),(18,230,0))
    arena.camera("bridge",(2312,1320,-552),(14,205,0))
    if video:
        arena.camera("cornice-close",(1456,1088,-384),(-22,180,0))
        arena.camera("relief-close",(1280,1584,-432),(0,146,0))
        arena.camera("rocket-arch-close",(1152,768,-536),(0,180,0))
    routes=[]
    for i,(keys,_) in enumerate(arena.entities):
        if keys["classname"]=="info_player_deathmatch":
            p=tuple(map(float,keys["origin"].split()))
            routes.append(WalkRoute(f"dm-spawn-{len(routes)+1:02d}",p,(0,float(keys.get("angle",0)),0),
                                   (Move(1,()),),Bounds(tuple(x-8 for x in p),tuple(x+8 for x in p))))
    routes.extend([
        WalkRoute("lower-crossing",(1456,1664,-712),(0,180,0),(Move(190),),
                  Bounds((860,1640,-720),(1000,1688,-704))),
        WalkRoute("rocket-terrace-walk",(720,736,-584),(0,0,0),(Move(205),),
                  Bounds((1240,712,-592),(1360,760,-576))),
        WalkRoute("grenade-bridge-walk",(1952,1632,-456),(0,270,0),(Move(115),),
                  Bounds((1920,1240,-464),(1984,1360,-448))),
        WalkRoute("mega-jump-pad",(1408,1808,-712),(0,90,0),
                  (Move(70,expect=Bounds((1370,1880,-610),(1450,2090,-460))),Move(90,())),
                  Bounds((1370,1960,-560),(1450,2136,-544))),
        WalkRoute("rocket-jump-pad",(768,944,-712),(0,270,0),
                  (Move(65,expect=Bounds((730,740,-600),(810,900,-480))),Move(90,())),
                  Bounds((730,680,-592),(810,800,-576))),
        WalkRoute("quad-jump-pad",(800,1696,-712),(0,180,0),
                  (Move(70,expect=Bounds((540,1656,-560),(740,1736,-420))),Move(100,())),
                  Bounds((520,1656,-528),(650,1736,-512))),
        WalkRoute("grenade-jump-pad",(1904,1136,-712),(0,90,0),
                  (Move(30,("back",)),Move(75,expect=Bounds((1872,1200,-440),(1936,1280,-380))),Move(100,())),
                  Bounds((1872,1230,-464),(1936,1450,-448))),
        WalkRoute("lower-teleporter",(1620,1152,-712),(0,0,0),
                  (Move(30),Move(40,())),Bounds((1410,424,-592),(1470,600,-576))),
        WalkRoute("quad-to-lightning-stairs",(552,1456,-520),(0,0,0),(Move(121),),
                  Bounds((860,1432,-464),(980,1480,-448))),
        WalkRoute("lightning-to-quad-stairs",(960,1456,-456),(0,180,0),(Move(130),),
                  Bounds((520,1432,-528),(630,1480,-496))),
        WalkRoute("rocket-to-center-stairs",(1408,736,-584),(0,45,0),(Move(140),),
                  Bounds((1660,988,-528),(1740,1068,-496))),
        # Between nosings the player must stand on the clip slope, not a tread.
        WalkRoute("center-to-rocket-ramp",(1680,1290,-456),(0,270,0),
                  (Move(60,expect=Bounds((1660,1100,-486),(1700,1165,-474))),Move(40)),
                  Bounds((1660,940,-528),(1700,1050,-512))),
        WalkRoute("grenade-to-nailgun-jump",(1952,1280,-456),(0,0,0),
                  (Move(16),Move(24,("forward","jump"),
                                 Bounds((2020,1256,-440),(2080,1304,-388))),Move(50)),
                  Bounds((2160,1256,-624),(2290,1304,-608))),
    ])
    if video:
        # Check the newly profiled frames/ledge edges from both directions.
        routes.extend([
            WalkRoute("lower-crossing-return",(960,1664,-712),(0,0,0),(Move(190),),
                      Bounds((1440,1640,-720),(1560,1688,-704))),
            WalkRoute("rocket-terrace-return",(1280,736,-584),(0,180,0),(Move(205),),
                      Bounds((640,712,-592),(760,760,-576))),
            WalkRoute("grenade-bridge-return",(1952,1280,-456),(0,90,0),(Move(115),),
                      Bounds((1920,1570,-464),(1984,1700,-448))),
        ])
        if style=="temple":
            routes.append(WalkRoute("upper-teleporter",(1440,460,-584),(0,270,0),
                                    (Move(30),Move(40,())),Bounds((1440,1120,-720),(1644,1184,-704))))
            arena.camera("border-stones",(2170,1800,-552),(24,40,0))
            arena.camera("border-east",(2380,1930,-552),(22,225,0))
            arena.camera("border-west",(2090,1960,-552),(28,190,0))
            arena.camera("stacked-stones",(1470,2110,-530),(14,60,0))
            arena.camera("waterfall",(1488,1872,-416),(-5,142,0))
            arena.camera("high-court",(1672,1000,-388),(-5,164,0))
            arena.camera("flooded-vault",(892,1664,-686),(3,310,0))
            arena.camera("ruin-palms",(1580,2110,-530),(-4,92,0))
            arena.camera("riser-seam",(1984,1949,-562),(19,261,0))
            arena.camera("waterline",(1480,1280,-660),(8,70,0))
            arena.camera("item-seals",(1230,690,-520),(28,45,0))
            arena.camera("fieldstone",(1226,1010,-650),(-4,300,0))
            arena.camera("grass",(1300,1290,-425),(46,205,0))
            arena.camera("broadleaf",(1235,740,-545),(50,264,0))
            arena.camera("blind-door",(520,1080,-470),(4,270,0))
            arena.camera("gallery",(1712,1896,-452),(1,115,0))
            arena.camera("bridge-grilles",(2152,1104,-476),(0,82,0))
            arena.camera("outer-terrace",(1536,604,-480),(4,320,0))
            arena.camera("portal-gate",(1500,620,-556),(3,254,0))
            arena.camera("lattice-corridor",(1600,560,-556),(2,318,0))
            arena.camera("swamp",(420,1560,-486),(4,205,0))
            arena.camera("terrace-curb",(1300,740,-545),(16,70,0))
            arena.camera("turf-steps",(560,1420,-480),(24,20,0))
            arena.camera("flagstones",(560,1700,-480),(25,250,0))
            arena.camera("megaliths",(1300,1640,-480),(0,160,0))
            arena.camera("rib-gate",(2496,1240,-556),(0,90,0))
            arena.camera("broken-wall",(1510,2040,-520),(0,100,0))
            arena.camera("idol",(1424,1872,-520),(-38,135,0))
            arena.camera("idol-portrait",(1392,1904,-211),(-20,135,0))
            arena.camera("idol-profile",(1430,2000,-250),(-25,159,0))
            arena.camera("idol-spill",(1358,1938,-294),(-19,135,0))
            arena.camera("east-arch",(2496,1220,-549),(-6,90,0))
            arena.camera("east-court",(2352,1044,-520),(-16,123,0))
            arena.camera("west-arch",(843,768,-556),(-6,0,0))
            arena.camera("gate-swamp",(1404,560,-534),(24,212,0))
            arena.camera("terrace-swamp",(352,1120,-476),(24,183,0))
            arena.camera("strangler",(2176,1936,-540),(-4,48,0))
            arena.camera("slatted-frieze",(1300,1700,-430),(-25,20,0))
            arena.camera("slotted-posts",(2160,1180,-400),(-20,75,0))
            arena.camera("floor-grille",(1752,548,-552),(36,358,0))
            arena.camera("blocked-niche",(850,1180,-660),(-4,92,0))
            arena.camera("branch-tangle",(1500,1700,-460),(-38,160,0))
            arena.camera("northeast-tower",(2450,1970,-520),(-14,45,0))
            # Corresponding vistas in the nine-view reference gallery.
            arena.camera("lightning",(2106,950,-570),(-12,43,0))
            arena.camera("passage",(1748,1810,-692),(-5,318,0))
            arena.camera("banana",(2260,1928,-475),(14,314,0))
            arena.camera("mega",(1576,2110,-524),(-6,226,0))
            arena.camera("quad",(650,1540,-481),(-9,167,0))
            arena.camera("armor",(918,1170,-412),(25,219,0))
            arena.camera("rocket",(1400,665,-503),(13,83,0))
            arena.camera("lower",(1280,994,-688),(-20,37,0))
            arena.camera("balcony",(1410,1344,-436),(-5,54,0))
            for p in ((400,1410,-398),(400,1720,-408),(598,1490,-402),
                      (612,1730,-418),(762,1072,-512),(876,900,-450),
                      (1848,1656,-662),(2380,1816,-450),
                      (1520,1400,-352),(1600,1072,-406),(2352,1160,-498)):
                power=165 if p[0]<700 else 250 if p[0]<1000 else 108 if p[0]<1600 else 188
                arena.light(p,power,(168,234,228),delay="2",wait="0.87")
            for y in (1632,1772):
                arena.light((1968,y,-664),415,(184,238,224))
            arena.light((1776,1584,-676),295,(196,232,218))
            for p,power,color in (
                # Raking light across the face of the idol and its fluted outlet.
                ((1352,1972,-118),465,(255,210,143)),
                ((1284,1978,-241),370,(122,211,234)),
                ((1256,1984,-515),378,(155,219,245)),
                # Cool reflected light from the open east gallery and low pools.
                ((2200,1110,-540),510,(94,175,238)),
                ((2406,1130,-514),395,(129,211,230)),
                ((2496,1330,-477),325,(186,224,225)),
                ((1082,784,-483),344,(241,211,172)),
                ((796,1170,-652),280,(157,220,201)),
                ((1450,1805,-671),325,(101,167,207)),
                ((1320,1720,-436),330,(242,224,168)),
                ((2420,1584,-516),340,(215,242,221)),
                ((1500,812,-458),362,(232,241,217)),
                ((1872,1720,-664),235,(192,235,224)),
                ((1072,1696,-664),390,(247,233,178)),
                ((1376,1032,-534),335,(204,226,220)),
                ((1576,1616,-368),310,(194,228,225)),
                ((1420,1152,-660),214,(142,200,202)),
                ((1120,736,-512),370,(240,217,170)),
                ((1704,1316,-405),310,(204,238,230)),
                ((1350,1650,-388),305,(223,246,230)),
                ((1192,850,-432),240,(237,228,198)),
                ((1392,1112,-380),255,(255,234,192)),
                ((1460,1350,-394),150,(221,238,200)),
                ((1224,736,-416),245,(255,228,173)),
                ((2184,1192,-422),410,(169,231,219)),
                ((1360,1920,-330),230,(174,222,240)),
                ((904,1664,-650),420,(255,222,160)),
                # The deepest corners: dim, never blind.
                ((980,1560,-655),420,(164,212,200)),((1120,1470,-655),340,(164,212,200)),
                ((1980,1922,-545),440,(170,212,200))):
                arena.light(p,power,color)
        # Pale stone needs substantially less light than the first dark stock
        # palette. Scale every recovered/fill/landmark light consistently.
        for keys,_ in arena.entities:
            if keys["classname"]=="light":
                # The temple keeps its fill low: sun pools and windows model the rooms.
                keys["light"] = str(round(float(keys["light"])*(0.33 if style=="temple" else 0.45)))
                red,green,blue = map(float,keys.get("_color","255 255 255").split())
                if style=="temple" and red<green and red<blue:
                    # Open shade under this canopy is teal, not neutral; the
                    # sky light itself seldom reaches the courts.
                    keys["_color"] = f"{red*0.95:.0f} {green:.0f} {min(255,blue*1.09):.0f}"
                    keys["light"] = str(round(float(keys["light"])*1.07))
            if style=="temple" and square_box_item(keys):
                changes["box items drawn where they are touched"] += 1
        if style=="temple":
            changes["outer rim brushes opened to the horizon"] = open_horizon(arena)
        # Finish geometry first so its stone profile selection remains stable.
        # Coherent damp courts use whole-surface variants with common world UVs.
        # The wet wall master has no masonry joints: reserve it for a separate
        # future water alcove instead of blending it into the ashlar family.
        material_counts=Counter()
        for brush in [*arena.details,*(b for _,bs in arena.entities for b in bs)]:
            center=brush.interior
            skin=next((n for n,planes in reskin_regions if
                       all(dot(normal,vector(center,p))<=0.001 for normal,p in planes)),None)
            damp=center[0]<1000 or center[1]>1750
            wet=center[0]>2100 and center[1]<1400 and center[2]<-540
            # The quad gallery and the outer bend keep their crazy paving.
            top=max(v[2] for v in brush.vertices)
            bedded=style=="temple" and ((center[0]<740 and abs(top+544)<1) or (center[0]>2000 and center[1]>1340))
            faces=[]
            for face in brush.faces:
                name=face.texture
                crazed="aw_flags" if bedded and normalize(face.normal)[2]>0.99 else None
                if style=="temple" and name in ("aw_trim","aw_pave") and face.material is not None:
                    # The composited stone covers 256 units without repeating.
                    face=replace(face,texture=replace(face.material,repeat=(256,256)))
                if style=="temple" and name=="aw_light" and face.material.projection=="world":
                    # Imported lamps are too narrow for a whole key motif. The
                    # gate gets fitted inlays; the grenade rotors stay plain.
                    face=replace(face,texture=Material("aw_trim" if center[2]<-728 else "aw_metal",
                                                       repeat=(256,256) if center[2]<-728 else (128,128),
                                                       projection="axial_wrap"))
                if style=="temple" and name=="aw_metal":
                    # Bronze is for inlays; whole door reveals and soffits are dressed stone.
                    extents=sorted(max(p[i] for p in brush.face_vertices(face))-min(p[i] for p in brush.face_vertices(face))
                                   for i in range(3))
                    if extents[1]>=28 and extents[2]>=60:
                        face=replace(face,texture=Material("aw_trim",repeat=(256,256),projection="axial_wrap"))
                if style=="temple" and name=="aw_stone" and normalize(face.normal)[2]>0.999:
                    face=replace(face,texture=Material("aw_fwet" if wet else crazed or "aw_fmoss" if damp else "aw_pave",
                                                       repeat=(256,256),family="paving"))
                elif name=="aw_trim" and skin and (style!="temple" or skin!="aw_cliff"):
                    face=replace(face,texture=Material(skin,repeat=(256,256) if skin=="aw_cliff" else (128,128),
                                                       projection="world" if skin=="aw_cliff" else "axial_wrap"))
                elif name=="aw_stone" and damp:
                    face=replace(face,texture=Material("aw_wmoss",repeat=(256,256),family="ashlar",projection="axial_wrap"))
                elif name=="aw_pave" and (damp or wet):
                    face=replace(face,texture=Material("aw_fwet" if wet else crazed or "aw_fmoss",repeat=(256,256) if style=="temple" else (128,128),family="paving"))
                elif name=="aw_panel":
                    n=normalize(face.normal)
                    verts=brush.face_vertices(face)
                    if abs(n[2])>=0.001:
                        if style=="temple":
                            face=replace(face,texture=Material("aw_trim",repeat=(256,256),projection="axial_wrap"))
                    else:
                        u_axis,_=Material("aw_panel",projection="surface").axes(n)
                        us=[dot(u_axis,p) for p in verts]
                        s0,s1=min(us),max(us)
                        span=s1-s0
                        bottom=min(p[2] for p in verts);top=max(p[2] for p in verts)
                        height=top-bottom
                        if span>=24 and height>=32:
                            d=dot(n,verts[0])
                            anchor=(n[0]*d+u_axis[0]*s0,n[1]*d+u_axis[1]*s0,top)
                            square=0.78<=span/height<=1.28
                            if square:
                                face=replace(face,texture=Material("aw_plaque",repeat=(span,height),
                                                                  anchor=anchor,projection="surface"))
                            else:
                                cols=max(1,round(span/(height/2)))
                                face=replace(face,texture=Material("aw_panel",repeat=(span/cols,height),
                                                                  anchor=anchor,projection="surface"))
                        elif style=="temple":
                            face=replace(face,texture=Material("aw_trim",repeat=(256,256),projection="axial_wrap"))
                material_counts[face.texture]+=1
                faces.append(face)
            brush.faces=tuple(faces)
        if style=="temple":
            changes.update({f"angled wall planes {k}":n for k,n in
                            unroll([*arena.details,*(b for _,bs in arena.entities for b in bs)]).items()})
    # The temple WAD also carries tool textures so editors need only one WAD.
    wads = [art_wad] if style=="temple" else [
        stock_wad,make_blockout(ROOT/"assets/wads/blockout.wad"),*([art_wad] if art_wad else [])]
    output=arena.write(output,wads)
    runtime_assets=bind_runtime(output,art_wad) if video else {}
    if not video:
        output.with_suffix(".assets.json").unlink(missing_ok=True)
    write_json(output.with_suffix(".cameras.json"),arena.cameras)
    write_json(output.with_suffix(".routes.json"),[r.metadata() for r in routes])
    write_json(output.with_suffix(".conversion.json"),{
        "reference_sha256":SOURCE_SHA256,"reference_author":"4Bidden","changes":dict(changes),
        "bsputil_sha256":decompiler["tool_sha256"],
        "source_brushes":sum(len(e.brushes) for e in entities),"world_brushes":len(arena.details),
        "entity_brushes":sum(len(b) for _,b in arena.entities),"generator_sha256":digest(__file__),
        "style":style,"carved_reliefs":ornaments,
        "runtime_assets":runtime_assets,
        "materials":dict(material_counts) if video else {},
        "geometry":geometry,
        "geometry_sha256":digest(ROOT/"maps/awoken/geometry.py") if video else None,
        "art_wad_sha256":digest(art_wad) if art_wad else None,
        "vista_sha256":digest(ROOT/"maps/awoken/vista.py") if style=="temple" else None,
        "weather_sha256":digest(ROOT/"maps/awoken/weather.py") if style=="temple" else None,
        "idol_sha256":digest(ROOT/"maps/awoken/idol.py") if style=="temple" else None,
        "frieze_sha256":digest(ROOT/"maps/awoken/frieze.py") if style=="temple" else None,
        "glyphs_sha256":digest(ROOT/"maps/awoken/glyphs.py") if style=="temple" else None,
        "ruins_sha256":digest(ROOT/"maps/awoken/ruins.py") if style=="temple" else None,
        "details_sha256":digest(ROOT/"maps/awoken/details.py") if style=="temple" else None,
        "masonry_sha256":digest(ROOT/"maps/awoken/masonry.py") if style=="temple" else None,
        "polish_sha256":digest(ROOT/"maps/awoken/polish.py") if video else None})
    print(output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference",type=Path,default=ROOT/"out/references/awoken/q2-awoken-original.bsp")
    p.add_argument("--stock-wad",type=Path,default=ROOT/"assets/wads/id1.wad")
    p.add_argument("--output",type=Path,default=ROOT/"src/awoken.map")
    p.add_argument("--style",choices=("stock","video","temple"),default="stock")
    a=p.parse_args();generate(a.reference,a.stock_wad,a.output,a.style)
