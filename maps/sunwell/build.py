"""Sunwell, an original three-tier duel court for stock Quake."""

from math import cos, sin, tau

from bspharness import (Bounds, Map, Material, Move, Palette, WalkRoute,
                        arch, box, column, stairs)
from bspharness.kits import prism
from bspharness.pipeline import ROOT, write_json
from bspharness.wad import miptex, read_wad, write_wad
from maps.awoken.materials import bind_runtime
from maps.awoken.temple import WAD, temple_lighting

STONE = Material("aw_stone",repeat=(256,256),family="ashlar",projection="axial_wrap")
MOSS = Material("aw_wmoss",repeat=(256,256),family="ashlar",projection="axial_wrap")
TRIM = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
FLOOR = Material("aw_pave",repeat=(128,128),family="paving")
DAMP = Material("aw_fmoss",repeat=(128,128),family="paving")
WET = Material("aw_fwet",repeat=(128,128),family="paving")
BRONZE = Material("aw_metal",repeat=(96,96),projection="axial_wrap")
LIGHT = Material("aw_light",repeat=(64,16))
ROCK = Material("aw_cliff",repeat=(256,256))
BAND = Material("aw_band",repeat=(144,48),anchor=(0,0,0))
KIT = Palette(wall=STONE,trim=TRIM,floor=FLOOR)
COOL = (120,201,255)
GOLD = (255,185,100)


def block(arena, bounds, texture=TRIM, **sides):
    arena.structural(box(*bounds,texture=texture,**sides))


def decoration(arena, bounds, texture=TRIM, **sides):
    arena.detail(box(*bounds,texture=texture,**sides),mode="illusionary",_shadow="1")


def ivy(arena, x, y, top, length, face="south", sparse=False):
    # A horizontal row of cutouts uses one continuous anchor per curtain.
    east_west = face in ("east","west")
    end = (x+2,y+length) if east_west else (x+length,y+2)
    tex = Material("{aw_vines" if sparse else "{aw_vine",repeat=(256,224),anchor=(0,0,top))
    decoration(arena,(x,y,top-224,*end,top),"skip",**{face:tex})


def plaque(arena, x, y, z, face="south", tall=True):
    h = 64 if tall else 32
    dx = 32 if face in ("north","south") else 3
    dy = 35-dx
    name = "aw_panel" if tall else "aw_plaque"
    motif = Material(name,repeat=(64,2*h),anchor=(x-dx,y-dy,z+h))
    decoration(arena,(x-dx,y-dy,z-h,x+dx,y+dy,z+h),TRIM,**{face:motif})


def shell(arena):
    # Actual floor, four perimeter walls and sky courtyards seal the world.
    block(arena,(-896,-768,-96,896,768,-24),ROCK)
    block(arena,(-896,-768,-24,896,320,0),TRIM,top=FLOOR)
    for lo,hi,finish in ((-896,-512,DAMP),(-128,128,WET),(128,896,DAMP)):
        block(arena,(lo,320,-24,hi,768,0),TRIM,top=finish)
    # Two shallow canals, with a dry stair footing on the right.
    block(arena,(-512,320,-24,-128,768,-8),Material("*aw_water",repeat=(128,128)))
    block(arena,(-896,-832,-96,896,-768,576),STONE)
    block(arena,(-896,768,-96,896,832,512),MOSS)
    for x,height,skin in ((-960,464,MOSS),(896,416,STONE)):
        block(arena,(x,-768,-96,x+64,768,height),skin)
        block(arena,(x,-768,height,x+64,768,672),"sky_aw")
    block(arena,(-896,-832,576,896,-768,672),"sky_aw")
    block(arena,(-896,768,512,896,832,672),"sky_aw")
    block(arena,(-896,-768,672,896,768,736),"sky_aw")


def shrine(arena):
    # A deep plinth supports a segmented bronze sun with a stepped stone iris.
    block(arena,(-184,640,0,184,768,552),STONE)
    for z,top,w,skin in ((0,32,212,TRIM),(32,48,198,BRONZE),(48,96,190,BAND),
                         (96,112,202,TRIM),(472,480,194,BRONZE),(480,528,200,BAND),
                         (528,552,216,TRIM),(552,564,194,BRONZE)):
        block(arena,(-w,612,z,w,768,top),skin)
    for i in range(24):
        a,b = tau*i/24,tau*(i+1)/24
        def polar(t,r):
            return (cos(t)*r,304+sin(t)*r)
        for inner,outer,depth,skin in ((52,68,54,BRONZE),(68,100,36,TRIM),
                                       (100,110,45,BRONZE),(110,129,28,TRIM)):
            arena.detail(prism((polar(a,inner),polar(a,outer),polar(b,outer),polar(b,inner)),
                               640-depth,640,1,skin),mode="illusionary",_shadow="1")
        mid = (a+b)/2
        tip = 164 if i%3 == 0 else 144
        arena.detail(prism((polar(a,129),polar(mid,tip),polar(b,129)),604,640,1,BRONZE),
                     mode="illusionary",_shadow="1")
    core = tuple((52*cos(tau*i/24),304+52*sin(tau*i/24)) for i in range(24))
    arena.detail(prism(core,578,640,1,BRONZE),mode="illusionary")
    plaque(arena,0,575,304,tall=False)
    arena.light((0,480,328),360,GOLD)
    for s in (-1,1):
        x = 320*s
        block(arena,(x-128,710,0,x+128,768,448),ROCK)
        block(arena,(x-144,670,432,x+144,768,464),TRIM)
        block(arena,(x-144,672,464,x+144,768,480),BRONZE)
        arena.entity("func_illusionary",alpha="0.68",_shadow="0",brushes=(
            box(x-80,698,-8,x+80,702,432,texture=Material("+0aw_fall",repeat=(160,320))),))
        for xx in (x-104,x+104):
            block(arena,(xx-24,676,0,xx+24,710,432),TRIM)
            plaque(arena,xx,673,272,tall=False)
        ivy(arena,x-144,664,464,288,sparse=True)
        arena.light((x,584,104),300,COOL)
        arena.light((x,606,366),250,(174,230,218))
    for x in (-688,688):
        block(arena,(x-160,728,192,x+160,768,464),STONE)
        block(arena,(x-166,714,432,x+166,768,480),BAND)
        block(arena,(x-176,706,480,x+176,768,500),TRIM)
        plaque(arena,x,725,320)
        ivy(arena,x-160,702,490,320)


def galleries(arena):
    for side in (-1,1):
        west = side < 0
        lo,hi = (-896,-512) if west else (512,896)
        skin = MOSS if west else STONE
        for y0,y1 in ((-768,-448),(448,768)):
            block(arena,(lo,y0,0,hi,y1,192),skin,top=DAMP if west else FLOOR)
        block(arena,(lo,-448,144,hi,448,192),TRIM,top=DAMP if west else FLOOR)
        # Two openings below each walk make a flank around the bridge.
        x = side*544
        for y in (-224,224):
            arena.structural(*arch((x,y,0),width=256,spring=72,rise=44,thickness=20,
                                   depth=64,segments=6,axis="x",palette=KIT,wall_height=144))
        for a,b in ((-448,-372),(-76,76),(372,448)):
            block(arena,(x-32,a,0,x+32,b,144),skin)
        face = "east" if west else "west"
        for y in (-416,0,416):
            plaque(arena,509*side,y,72,face,tall=False)
        for y in (-288,288):
            arena.light((side*712,y,91),245,COOL if west else GOLD)
            decoration(arena,(side*704-64,y-8,136,side*704+64,y+8,144),BRONZE,bottom=LIGHT)
        arena.light((side*724,0,92),196,COOL if west else GOLD)
        # The roofed west walk and broken east parapet have distinct silhouettes.
        for y in (-640,-320,0,320,640):
            x = side*860
            block(arena,(x-36,y-48,192,x+36,y+48,464 if west else 416),TRIM)
            plaque(arena,side*821,y,304,face)
        x = side*704
        for z,top,reach,mat in ((144,156,16,BRONZE),(156,180,10,TRIM),(180,192,18,TRIM)):
            a,b = sorted((side*(512-reach),side*512))
            # Stop at the stair landings. No projecting ledge across the path.
            block(arena,(a,-448,z,b,320,top),mat,top=FLOOR if top==192 else mat)
        if west:
            block(arena,(lo,-768,408,hi,768,432),TRIM)
            block(arena,(lo,-768,432,hi,768,480),BAND)
            block(arena,(lo,-768,480,hi+16,768,496),TRIM)
            for y in (-736,-464,-112,112,464,736):
                arena.structural(*column((-552,y,192),216,24,8,20,KIT))
            for y in (-576,-192,192,576):
                arena.light((-684,y,322),285,(222,235,209))
            ivy(arena,-494,-768,488,1536,"east")
        else:
            block(arena,(814,-768,400,896,768,416),BRONZE)
            block(arena,(806,-768,416,896,768,448),TRIM)
            ivy(arena,802,-768,444,1536,"west",True)

    # The crossing has open sides and a sheltered path underneath.
    block(arena,(-512,-96,148,512,96,192),TRIM,top=FLOOR)
    for x in (-264,264):
        for y in (-64,64):
            arena.structural(*column((x,y,0),148,24,8,16,KIT))
    for y in (-104,96):
        decoration(arena,(-496,y,144,496,y+8,184),BAND)
        decoration(arena,(-496,y,184,496,y+8,192),BRONZE)
        for x in (-416,-104,104,416):
            block(arena,(x-18,y,192,x+18,y+8,220),TRIM)
    arena.light((0,0,100),236,(180,210,240))


def terrace(arena):
    arena.structural(*stairs((-128,-704,0),width=192,rise=12,run=24,steps=16,along="-x",palette=KIT))
    arena.structural(*stairs((128,352,0),width=192,rise=12,run=24,steps=16,palette=KIT))
    block(arena,(-96,-768,272,896,-544,320),TRIM,top=DAMP)
    arena.structural(*stairs((576,-288,192),width=224,rise=16,run=32,steps=8,along="-y",palette=KIT))
    for x in (0,384):
        arena.structural(*column((x,-604,0),272,32,8,24,KIT))
    block(arena,(-96,-544,272,512,-536,314),BAND)
    for x in (-720,-408,-96,216,528,840):
        lo = 320 if x>=-96 else 192
        block(arena,(x-44,-768,lo,x+44,-712,560),TRIM)
        plaque(arena,x,-709,432,"north")
    for z,top,d,skin in ((506,528,80,TRIM),(528,576,72,BAND),(576,592,96,TRIM)):
        block(arena,(-896,-768,z,896,-768+d,top),skin)
    ivy(arena,-896,-670,592,1792,"north")
    for x in (96,288):
        arena.light((x,-612,170),240,GOLD)
    arena.light((480,-640,425),235,(237,219,187))


def transport(arena):
    for x,y,yaw in ((352,-320,0),(-352,288,180)):
        decoration(arena,(x-40,y-40,0,x+40,y+40,1),BRONZE,
                   top=Material("aw_pad",repeat=(80,80),anchor=(x-40,y+40,0)))
        arena.entity("trigger_push",angles=f"-72 {yaw} 0",speed="66",
                     brushes=(box(x-32,y-32,0,x+32,y+32,8,texture="trigger"),))
        arena.light((x,y,70),210,COOL)
    # A cyan gate in the west vault exits above the south colonnade.
    arena.entity("trigger_teleport",target="crown",
                 brushes=(box(-864,-56,0,-804,56,104,texture="trigger"),))
    arena.entity("info_teleport_destination",(80,-640,344),angle="90",targetname="crown")
    for y in (-72,56):
        block(arena,(-896,y,0,-788,y+16,128),BRONZE,east=LIGHT)
    block(arena,(-896,-72,128,-788,72,144),BRONZE,east=LIGHT)
    decoration(arena,(-896,-56,0,-894,56,128),BRONZE,east=LIGHT)
    arena.light((-762,0,72),245,COOL)


STARTS = (
    (-696,-602,192,50),(-680,586,192,320),(680,594,192,222),(728,-632,320,140),
    (-688,332,0,332),(704,-304,0,135),(288,-440,0,110),(-80,464,0,285),
    (-288,-194,0,310),(128,152,0,36),
)


def pickups(arena):
    arena.entity("info_player_start",(-384,0,216),angle="24")
    for x,y,z,yaw in STARTS:
        arena.entity("info_player_deathmatch",(x,y,z+24),angle=str(yaw))
    for name,x,y,z in (("weapon_rocketlauncher",-688,0,192),("weapon_lightning",264,-648,320),
                       ("weapon_grenadelauncher",704,352,192),("weapon_supernailgun",0,480,0),
                       ("weapon_supershotgun",720,0,0),("weapon_nailgun",-344,-384,0),
                       ("item_armor2",-688,-312,0),("item_armor1",-608,500,192),
                       ("item_armorInv",696,0,192),("item_health_mega",0,0,192),
                       ("item_artifact_super_damage",0,0,0)):
        flags = {"item_health_mega":"2","item_artifact_super_damage":"1792"}.get(name,"0")
        if name=="item_health_mega":
            name="item_health"
            x,y=x-16,y-16
        arena.entity(name,(x,y,z+24),spawnflags=flags)
    for x,y,z,kind in ((-708,-388,192,"rockets"),(-680,248,192,"health"),
                       (-688,128,0,"spikes"),(-208,-320,0,"shells"),(416,-656,0,"rockets"),
                       (320,200,0,"health"),(680,300,0,"health"),(768,160,192,"rockets"),
                       (520,-624,320,"cells"),(-256,-744,0,"health"),(0,280,0,"spikes"),
                       (-64,-352,0,"cells"),(-264,0,192,"health")):
        arena.entity("item_"+kind,(x-16,y-16,z+24))


def checks(arena, output):
    for name,position,angles in (
        ("sun-court",(-384,-56,260),(9,57,0)),
        ("high-balcony",(120,-536,384),(20,99,0)),
        ("canal",(-320,368,48),(-14,52,0)),
        ("vault",(-598,302,58),(3,237,0)),
        ("bridge",(438,0,232),(3,180,0)),
        ("launch",(88,-404,98),(6,30,0)),
        ("landing",(36,212,56),(-14,32,0)),
        ("underpass",(0,-460,59),(1,90,0))):
        arena.camera(name,position,angles)
    routes = []

    def walk(name, start, yaw, steps, end, tolerance=44):
        def bounds(p,xy):
            x,y,z=p
            return Bounds((x-xy,y-xy,z+16),(x+xy,y+xy,z+32))
        x,y,z=start
        routes.append(WalkRoute(name,(x,y,z+24),(0,yaw,0),steps,bounds(end,tolerance)))

    for i,(x,y,z,yaw) in enumerate(STARTS):
        walk(f"spawn-{i+1:02d}",(x,y,z),yaw,(Move(1,()),),(x,y,z),8)
    for name,start,yaw,frames,end in (
        ("bridge",(-600,0,192),0,425,(600,0,192)),
        ("east-stairs",(64,424,0),0,206,(640,424,192)),
        ("west-stairs",(-64,-580,0),180,206,(-640,-580,192)),
        ("balcony-stairs",(688,-228,192),270,146,(688,-640,320)),
        ("underpass",(0,-480,0),90,350,(0,500,0)),
        ("west-vault",(-392,-224,0),180,120,(-736,-224,0)),
        ("east-vault",(360,224,0),0,134,(744,224,0)),
        ("canal",(-192,480,-24),0,100,(96,480,0))):
        walk(name,start,yaw,(Move(frames),),end)
    for side,y in ((1,-320),(-1,288)):
        walk("east-lift" if side==1 else "west-lift",(side*224,y,0),0 if side==1 else 180,
             (Move(70,expect=Bounds((side*436-80,y-20,200),(side*436+80,y+20,310))),
              Move(100,())),(side*600,y,192),90)
    walk("vault-gate",(-680,0,0),180,(Move(48),Move(64,())),(80,-576,320),96)
    write_json(output.with_suffix(".cameras.json"),arena.cameras)
    write_json(output.with_suffix(".routes.json"),[route.metadata() for route in routes])


def generate(output=ROOT/"src/sunwell.map"):
    arena = Map("Sunwell",shell="explicit",sky="awoken",_phong_angle="34",
                _phong_angle_concave="1",**temple_lighting())
    for assemble in (shell,shrine,galleries,terrace,transport,pickups):
        assemble(arena)
    # Keep the editable source portable with a single, map-specific WAD.
    textures = {name:miptex(name,t["width"],t["height"],t["pixels"])
                for name,t in read_wad(WAD).items()}
    textures["trigger"] = miptex("trigger",16,16,bytes(256))
    library = write_wad(ROOT/"assets/wads/sunwell.wad",textures)
    arena.write(output,[library])
    bind_runtime(output,WAD)
    checks(arena,output)
    return output


if __name__=="__main__":
    print(generate())
