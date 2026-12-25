"""Playable material and profile check, independent of the imported arena."""

from bspharness import Bounds, Map, Material, Move, Palette, WalkRoute, arch, box, stairs
from bspharness.pipeline import ROOT, write_json
from maps.awoken.geometry import profiles
from maps.awoken.materials import bind_runtime
from maps.awoken.polish import carvings
from maps.awoken.temple import WAD, temple_lighting


def generate(output=ROOT/"src/temple_check.map"):
    arena = Map("Temple material check", shell="explicit", sky="awoken", _phong_angle="30",
                _phong_angle_concave="1", **temple_lighting())
    stone = Material("aw_stone", repeat=(256,256), family="ashlar",projection="axial_wrap")
    moss = Material("aw_wmoss", repeat=(256,256), family="ashlar",projection="axial_wrap")
    trim = Material("aw_trim", repeat=(128,128), projection="axial_wrap")
    floor = Material("aw_pave", repeat=(128,128), family="paving")
    palette = Palette(wall=stone, floor=floor, trim=trim, ceiling=trim)
    arena.structural(box(1024,1024,-704,1920,1792,-640,texture=floor),
                     box(1024,1024,-192,1920,1792,-128,texture="sky_aw"),
                     box(960,1024,-640,1024,1792,-192,texture=stone),
                     box(1920,1024,-640,1984,1792,-192,texture=moss),
                     box(1024,960,-640,1920,1024,-192,texture=stone),
                     box(1024,1792,-640,1920,1856,-192,texture=stone))
    arena.entity("info_player_start",(1408,1104,-584),angle="90")
    arena.entity("info_player_deathmatch",(1280,1120,-584),angle="90")
    for x,end,finish in ((1024,1280,"aw_fmoss"),(1280,1536,"aw_pave"),(1536,1664,"aw_fwet")):
        arena.structural(box(x,1024,-640,end,1792,-608,texture=trim,
                             top=Material(finish,repeat=(128,128),family="paving")))
    arena.structural(box(1664,1024,-640,1920,1792,-616,texture=Material("*aw_water",repeat=(128,128))))
    arena.structural(box(1664,1736,-616,1920,1792,-240,texture=Material("aw_cliff",repeat=(256,256))))
    arena.entity("func_illusionary",alpha="0.57",_shadow="0",brushes=(
        box(1728,1730,-620,1856,1732,-240,texture=Material("+0aw_fall",repeat=(128,256))),))
    arena.structural(*stairs((1312,1344,-608),width=192,rise=12,run=24,steps=8,along="y",palette=palette))
    arena.structural(box(1280,1536,-608,1536,1792,-512,texture=trim,top=floor))
    arena.structural(*arch((1408,1584,-512),width=160,spring=96,rise=64,
                           depth=48,thickness=24,segments=6,palette=palette,wall_height=192))
    walls = [box(1056,1568,-608,1304,1648,-320,texture=stone),
             box(1512,1568,-608,1664,1648,-320,texture=moss)]
    header = box(1056,1536,-320,1664,1632,-192,texture=trim)
    arena.structural(*walls,header)
    profiles(arena,[*walls,header],[header])
    carvings(arena,walls,limit=1)
    arena.structural(box(1024,1024,-608,1056,1280,-192,texture=moss),
                     box(1024,1280,-608,1056,1792,-192,texture=stone))
    for x,texture in ((1056,"{aw_vine"),(1408,"{aw_vines")):
        arena.detail(box(x,1532,-448,x+256,1534,-192,texture="skip",
                         south=Material(texture,repeat=(256,256),anchor=(x,1532,-192))),
                     mode="illusionary",_shadow="1")
    arena.detail(box(1368,1192,-608,1448,1272,-607,texture=trim,
                     top=Material("aw_pad",repeat=(80,80),anchor=(1368,1272,-608))),mode="illusionary")
    # A pair of pilasters flanks the threshold. Keep their bases out of
    # the stair path and recess the accent light inside the far landing.
    for x in (1280,1536):
        for z,top,radius in ((-608,-558,30),(-558,-546,26),(-546,-356,20),
                             (-356,-344,24),(-344,-320,30)):
            arena.structural(box(x-radius,1552-radius,z,x+radius,1552+radius,top,texture=trim))
    arena.structural(box(1344,1776,-448,1472,1792,-416,texture=Material("aw_metal"),
                         south=Material("aw_light",repeat=(128,32),anchor=(1344,1776,-416))))
    for y in (1064,1320,1576):
        arena.structural(box(1872,y-40,-616,1920,y+40,-192,texture=trim))
        arena.detail(box(1868,y-32,-440,1872,y+32,-376,texture=trim,
                         west=Material("aw_plaque",repeat=(64,64),anchor=(1868,y-32,-376))),
                     mode="illusionary")
        arena.detail(box(1862,y-40,-540,1864,y+216,-204,texture="skip",
                         west=Material("{aw_vine",repeat=(256,336),anchor=(1862,y-40,-204))),
                     mode="illusionary",_shadow="1")
    for z,top in ((-616,-576),(-304,-288),(-228,-192)):
        arena.structural(box(1864,1024,z,1920,1792,top,texture=trim))
    arena.light((1176,1392,-408),285,(222,242,255))
    arena.light((1472,1200,-414),220,(210,238,255))
    arena.light((1700,1496,-462),260,(158,213,255))
    arena.light((1408,1696,-416),245,(90,185,255))
    arena.light((1408,1232,-550),140,(90,175,255))
    arena.camera("court",(1240,1072,-424),(14,64,0))
    arena.camera("landing",(1408,1272,-547),(-9,90,0))
    arena.camera("stone",(1280,1392,-468),(6,128,0))
    arena.camera("pond",(1600,1136,-479),(6,71,0))
    arena.camera("pad",(1456,1144,-510),(48,115,0))
    route = WalkRoute("stairs",(1408,1104,-584),(0,90,0),(Move(188),),
                      Bounds((1392,1584,-494),(1424,1696,-480)))
    arena.write(output,[WAD])
    bind_runtime(output,WAD)
    write_json(output.with_suffix(".cameras.json"),arena.cameras)
    write_json(output.with_suffix(".routes.json"),[route.metadata()])
    return output


if __name__ == "__main__":
    print(generate())
