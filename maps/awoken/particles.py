"""Add the FTE effects to the verified Awoken arena source."""

import argparse
import json
from math import cos, exp, pi, sin, sqrt
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bspharness.assets import stage
from bspharness.pipeline import digest, write_json
from bspharness.source import read

# Retained ornaments are 96 units across, with tops at -728. The grenade
# pad has a higher 80-unit marking. Emit four units above the visible tops,
# not from the buried marking or the player's launch origin.
PADS = {
    "mega": (1408, 1904, -724),
    "rocket": (768, 848, -724),
    "quad": (688, 1696, -724),
    "grenade": (1904, 1008, -711.5),
}
# Each pad's trigger_push as built: pitch, yaw and speed, then the height of
# the ledge it serves. id1 multiplies the speed by ten.
JUMPS = {
    "mega": (-70, 90, 60, -528),
    "rocket": (-75, 270, 57, -560),
    "quad": (-75, 180, 62, -496),
    "grenade": (-75, 90, 72, -432),
}
GRAVITY = 800
SECTORS = 24
# Rates describe new paths per sector per second. Chained steps continue a path
# once, rather than multiplying it. Clockwise is viewed from above (+Z).
LAYERS = (
    dict(name="haze", radius=44, tangent=32, inward=12, rise=1,
         rate=2.5, life=.70, minimum=.45, scale=(18, 30), alpha=.055,
         alpha_random=.025, jitter=(4, 4, 1), velocity_random=(5, 5, 1),
         rotation=(-180, 180, -60, -25), rgb=(35, 100, 255), grow=2),
    dict(name="core", radius=39, tangent=0, inward=0, rise=.8,
         rate=3, life=.10, minimum=.10, scale=(8, 12), alpha=.78,
         alpha_random=.12, jitter=(.6, .6, .3), velocity_random=(1, 1, .3),
         rotation=(0, 0, 0, 0), rgb=(60, 155, 255), grow=0,
         render="texturedspark", stretch=-13, steps=6, step_time=.075),
    dict(name="streak", radius=43, tangent=85, inward=23, rise=2,
         rate=2.8, life=.45, minimum=.28, scale=(14, 22), alpha=.36,
         alpha_random=.14, jitter=(2, 2, .8), velocity_random=(8, 8, 1),
         rotation=(0, 0, 0, 0), rgb=(30, 110, 255), grow=-6,
         render="texturedspark", stretch=-18),
    dict(name="wisp", radius=43, tangent=0, inward=0, rise=22,
         rate=.18, life=.145, minimum=.145, scale=(12, 18), alpha=.40,
         alpha_random=.06, jitter=(1, 1, .4), velocity_random=(1, 1, 1),
         rotation=(0, 0, 0, 0), rgb=(45, 140, 255), grow=0,
         render="texturedspark", stretch=-8, steps=8, step_time=.12),
    dict(name="hot", radius=40, tangent=0, inward=0, rise=.4,
         rate=.27, life=.125, minimum=.125, scale=(22, 30), alpha=.85,
         alpha_random=.05, jitter=(1, 1, .3), velocity_random=(1, 1, .3),
         rotation=(0, 0, 0, 0), rgb=(220, 245, 255), grow=0,
         render="normal", steps=10, step_time=.10),
    dict(name="snap", radius=24, tangent=14, inward=-3, rise=7,
         rate=.40, life=.30, minimum=.30, scale=(14, 20), alpha=.7,
         alpha_random=0, jitter=(3, 3, 1), velocity_random=(5, 5, 3),
         rotation=(-180, 180, -30, 30), rgb=(100, 210, 255), grow=0,
         render="normal"),
    dict(name="orb", radius=48, tangent=20, inward=5, rise=20,
         rate=.20, life=.60, minimum=.45, scale=(7, 10), alpha=.65,
         alpha_random=.12, jitter=(6, 6, 2), velocity_random=(4, 4, 5),
         rotation=(-180, 180, -20, 20), rgb=(40, 135, 255), grow=-2),
    dict(name="center", radius=0, tangent=0, inward=0, rise=0,
         rate=.08, life=.8, minimum=.6, scale=(28, 34), alpha=.014,
         alpha_random=.006, jitter=(1, 1, .2), velocity_random=(0, 0, 0),
         rotation=(-180, 180, -20, 20), rgb=(30, 100, 255), grow=0),
    dict(name="feed", radius=10, tangent=28, inward=-55, rise=1,
         rate=.08, life=.55, minimum=.40, scale=(2, 3), alpha=.16,
         alpha_random=.06, jitter=(1, 1, .5), velocity_random=(3, 3, 1),
         rotation=(0, 0, 0, 0), rgb=(60, 155, 255), grow=-1,
         render="texturedspark", stretch=-1.5),
)


STAGGERED = {"wisp", "hot", "snap", "orb", "center", "feed"}

def effect_nodes():
    """Roots are model emissions; finite children continue individual orbits."""
    roots = [(layer, sector, -1 if layer["name"] in STAGGERED else 0)
             for layer in LAYERS for sector in range(SECTORS)]
    children = [(layer, sector, hop) for layer in LAYERS
                for sector in range(SECTORS)
                for hop in range(0 if layer["name"] in STAGGERED else 1, layer.get("steps", 1))]
    return roots + children


def node_name(layer, sector, hop):
    if layer["name"] == "haze" and sector == 0 and hop == 0:
        return "vortex"
    return f"v_{layer['name']}_{sector:02d}_{hop:02d}"


def path_velocity(layer, sector, hop=0):
    direction = -1 if (sector*7 + sum(map(ord,layer["name"]))) % 24 < 17 else 1
    angle = (sector + direction*hop)*2*pi/SECTORS
    c, s = cos(angle), sin(angle)
    if "steps" in layer:
        next_angle = angle + direction*2*pi/SECTORS
        dt = layer["step_time"]
        return ((cos(next_angle)-c)*layer["radius"]/dt,
                (sin(next_angle)-s)*layer["radius"]/dt, layer["rise"])
    return (-s*layer["tangent"]*direction-c*layer["inward"],
            c*layer["tangent"]*direction-s*layer["inward"], layer["rise"])


def water_alpha(name,u,v):
    """Velocity runs along u on a spark. Keep its narrow end transparent."""
    r2=u*u+v*v
    if name=="drop":
        return exp(-4*u*u-10*v*v)*(.65+.35*exp(-54*(v+.09)**2))
    if name=="veil":
        # Irregular, air-filled strings peeling off the front of the sheet.
        w=v+.036*sin(7*u)+.016*sin(21*u+12*v)
        lace=.27+.5*cos(19*w+sin(7*u+w))**4+.23*cos(47*w+3*u)**8
        return exp(-2.4*u*u-4*w*w)*lace
    # Broken pockets of white water. Rotate individual patches independently.
    wave=sin(10*u+4*v)*cos(9*v-3*u)+.45*sin(19*v+21*u)+.23*cos(37*v-23*u)
    bubbles=sin(32*u+4*sin(7*v))*cos(29*v+2*sin(11*u))
    if name=="wash":
        d=sqrt(r2)-.67-.052*wave
        return (exp(-d*d*115)+.3*exp(-d*d*19))*(.5+.22*wave+.13*bubbles)
    return max(0,1-r2+.21*wave)**1.8*(.66+.15*wave+.08*bubbles)


def waterfall_tile(width,height):
    """Periodic, vertically stretched currents for the slow Quake texture loop.

    Broad ridges move one eighth of the tile per frame. The much quicker fine
    motion comes from the independently accelerated particles in front.
    """
    result=bytearray()
    for y in range(height):
        t=2*pi*(y+.5)/height
        for x in range(width):
            a=2*pi*(x+.5)/width
            u=a+.011*sin(4*a+t)+.005*cos(13*a-2*t)+.002*sin(47*a+t)
            body=.46+.22*sin(5*u+.5*cos(t+u))+.14*cos(9*u-t)+.09*sin(18*u+t)
            fold=.5+.5*cos(21*u+1.3*sin(6*u+t)+.35*cos(2*t))
            thread=.5+.5*sin(53*u+cos(7*u+t)+.18*sin(3*t+13*a))
            fleck=.5+.5*cos(119*u+2*sin(3*t+15*u)+.35*cos(9*t-39*u))
            crest=.5+.5*sin(8*u-2*t+sin(29*u+t))
            foam=(.34*fold**3+.31*thread**4+.28*fleck**6)*(.28+.72*crest)
            light=.065+.48*body+foam
            result.extend((min(255,round(24+229*light)),min(255,round(85+175*light)),
                           min(255,round(96+167*light)),255))
    return bytes(result)


def waterfall_frames(runtime,records,stem):
    """Replace only the temple's external sheet, keeping the baked fallback."""
    names=[f"textures/{stem}/+{i}aw_fall.png" for i in range(8)]
    width,height=512,1024
    if any(n not in records or (records[n]["width"],records[n]["height"])!=(width,height)
           for n in names):
        raise ValueError("Expected the complete temple waterfall sequence")
    tile=waterfall_tile(width,height)
    for i,name in enumerate(names):
        shift=i*(height//8)*width*4
        path=runtime/name
        write_rgba(path,width,height,tile[-shift:]+tile[:-shift])
        records[name].update(sha256=digest(path),processing=f"Procedural temple cascade, phase {i}/8",
                             runtime_generator_sha256=digest(__file__))


def png(path, name, size=512):
    """Original soft alpha sprites, analytically drawn with no dependencies."""
    pixels = bytearray()
    for y in range(size):
        for x in range(size):
            u, v = (x + .5) / size * 2 - 1, (y + .5) / size * 2 - 1
            if name in ("core", "streak", "wisp", "snap", "feed"):
                # Long, irregular electric filaments with a sharp spine and a
                # broad, faint sheath. No whole-ring billboard or decal.
                if name == "snap":
                    # Faceted branching bolt, with a second offshoot.
                    bend = .18*sin(round(u*10)/10*13) + .06*sin(u*35)
                    branch = bend + .38*(u+.15)
                elif name == "wisp":
                    bend = .17*sin(u*7) + .05*sin(u*23)
                    branch = bend + .35*(u-.3)
                else:
                    bend = .23*(u*u-.4) + .045*sin(u*11)
                    branch = bend + .24*(u+.1)
                d = v-bend
                spine = exp(-d*d*(700 if name=="core" else 450))
                sheath = .20*exp(-d*d*25)
                secondary = .26*exp(-(v-branch)**2*650)*exp(-(u-.2)**2*5)
                a = (spine+sheath+secondary)*exp(-u*u*.9)
            elif name in ("drop","veil","froth","wash"):
                a = water_alpha(name,u,v)
            elif name == "hot":
                r2=u*u+v*v
                a = exp(-r2*180)+.32*exp(-r2*12)
                a += .65*exp(-v*v*1900-u*u*8)
                a += .65*exp(-u*u*1900-v*v*8)
                a += .25*exp(-(u-v)**2*1600-r2*13)
            elif name == "orb":
                a = exp(-(u*u+v*v)*150)+.22*exp(-(u*u+v*v)*18)
            elif name == "shaft":
                # U runs down the ray. Soft slats keep it from reading as a card.
                slats = .72+.16*sin(v*9+.6)+.12*sin(v*21+2)
                a = max(0, 1-u*u)**1.5*(1+.22*u)*exp(-v*v*4.2)*slats
            elif name == "flare":
                # A blade of light: hot and narrow at the gate, spreading as it goes.
                t = (u+1)/2
                width = .26+.50*t
                a = (1-t)**1.15*min(1, t*6)*(exp(-(v/width)**2*2.6)+.40*exp(-(v/width)**2*16))
                a *= .84+.16*sin(v*13+2*u)
            elif name == "mist":
                billow = .62+.20*sin(4.1*u+2.3*v+1)*cos(3.7*v-1.9*u)+.10*sin(9*u-5*v)+.08*cos(11*v+4*u)
                a = max(0, 1-(u*u+v*v))**1.6*billow
            elif name == "ripple":
                r = (u*u+v*v)**.5
                a = exp(-((r-.78)*15)**2)+.42*exp(-((r-.50)*18)**2)+.16*exp(-((r-.26)*20)**2)
            elif name == "leaf":
                half = .30*max(0, 1-abs(u)**2.2)*(1+.28*u)
                bend = v-.10*sin(u*2.4)
                a = max(0, min(1, (half-abs(bend))*30))
                shade = 1-.45*exp(-(bend*34)**2)-(.16 if bend>0 else 0)
            else:
                bend = v + .16*sin(u*5)
                a = exp(-u*u*4 - bend*bend*5)
                a *= .65 + .17*sin(11*u+5*v) + .12*cos(7*v-4*u)
                a += .18*exp(-(u+.25)**2*12 - (v-.20)**2*15)
            # Fully transparent border prevents square edges under filtering.
            edge = max(0, 1-max(abs(u), abs(v))**4)**2
            alpha = round(255*min(1, max(0, a*edge)))
            # Hot spots have a white center and blue halo within one sprite.
            if name == "hot":
                white = exp(-(u*u+v*v)*120)
                pixels.extend((round(65+190*white), round(160+95*white), 255, alpha))
            elif name == "leaf":
                pixels.extend((round(255*shade),)*3+(alpha,))
            else:
                pixels.extend((255, 255, 255, alpha))
    write_rgba(path,size,size,pixels)


def write_rgba(path,width,height,pixels):
    """Encode a tightly packed RGBA buffer with unfiltered PNG scanlines."""
    stride=width*4
    if len(pixels)!=height*stride:
        raise ValueError("Unexpected RGBA buffer size")
    pixels=b"".join(b"\0"+pixels[i:i+stride] for i in range(0,len(pixels),stride))
    def chunk(kind, data):
        return struct.pack(">I", len(data))+kind+data+struct.pack(">I", zlib.crc32(kind+data))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+
                    chunk(b"IHDR", struct.pack(">IIBBBBB",width,height,8,6,0,0,0))+
                    chunk(b"IDAT", zlib.compress(pixels))+chunk(b"IEND", b""))


def config(namespace):
    lines = ["// Original Awoken miniature blue cyclone. Generated by particles.py.",
             "// Silent light_globe anchors; finite orbits, no custom progs.dat.",
             f"r_effect progs/s_light.spr {namespace}.vortex replace"]
    nodes = effect_nodes()
    root_count = SECTORS*len(LAYERS)
    for i, (layer, sector, hop) in enumerate(nodes):
        name = node_name(layer, sector, hop)
        angle = sector*2*pi/SECTORS
        child = hop+1 < layer.get("steps", 1)
        alpha = layer["alpha"]
        if layer["name"] == "hot":
            # Each travelling patch blooms then fades over its finite orbit.
            alpha *= (.35 + .65*sin(pi*(hop+.5)/layer["steps"]))
        if layer["name"] == "wisp":
            alpha *= 1-hop/layer["steps"]
        lines += [f"// {layer['name']} sector {sector:02d}, path step {hop}",
                  "r_part "+name, "{"]
        if i+1 < root_count:
            lines.append("    assoc "+node_name(*nodes[i+1]))
        if hop == -1:
            # Native fractional model emission otherwise starts all sparse
            # sectors together. Delay each invisible seed by its own phase.
            phase = ((sector*7+sum(map(ord,layer["name"]))) % SECTORS+.5)/SECTORS
            delay = phase/layer["rate"]
            lines += ["    type normal", "    texture particles/awoken_pad/haze",
                      "    blend adda", "    scalefactor 1", "    spawnmode box",
                      f"    count {layer['rate']}", f"    die {delay+.04:.5f}",
                      "    scale 1", "    alpha 0", "    alphadelta 0",
                      "    orgbias 0 0 0", "    velbias 0 0 0",
                      "    emit "+node_name(layer,sector,0),
                      f"    emitstart {delay:.5f}", f"    emitinterval {delay+1:.5f}", "}"]
            continue
        lines += ["    type "+layer.get("render", "normal"),
                  f"    texture particles/awoken_pad/{layer['name']}",
                  "    blend adda", "    scalefactor 1", "    spawnmode box"]
        if "stretch" in layer:
            lines.append(f"    stretchfactor {layer['stretch']}")
        if i >= root_count:
            # The third count argument is the unconditional extra count in
            # native FTE. Standalone countextra belongs to DP effectinfo.
            lines += ["    count 0 0 1"]
        else:
            lines.append(f"    count {layer['rate']*.78:.5f} {layer['rate']*.44:.5f}")
        if hop:
            lines.append("    orgbias 0 0 0")
        else:
            lines += [f"    orgbias {cos(angle)*layer['radius']:.5f} {sin(angle)*layer['radius']:.5f} 0",
                      "    orgwrand "+" ".join(map(str,layer["jitter"]))]
        lines += ["    die "+f"{layer['life']} {layer['minimum']}",
                  "    scale "+" ".join(map(str,layer["scale"])),
                  "    scaledelta "+str(layer["grow"]),
                  "    rgb "+" ".join(map(str,layer["rgb"])),
                  "    alpha "+f"{alpha:.5f}",
                  "    alpharand "+str(layer["alpha_random"]),
                  "    alphadelta "+str(0 if child else round((alpha+layer["alpha_random"])/layer["life"],5)),
                  "    velbias "+" ".join(f"{v:.5f}" for v in path_velocity(layer,sector,hop)),
                  "    velwrand "+" ".join(map(str,layer["velocity_random"])),
                  "    rotation "+" ".join(map(str,layer["rotation"])),
                  "    friction 0 0 0" if "steps" in layer else "    friction 0.15 0.15 0.2",
                  "    flurry 1" if "steps" in layer else "    flurry 3"]
        if child:
            lines += ["    emit "+node_name(layer,sector,hop+1),
                      f"    emitstart {layer['step_time']}", "    emitinterval 5"]
        if layer["name"] == "snap":
            lines += ["    rampmode lerp", "    ramp 35 100 255 0.15 18",
                      "    ramp 70 180 255 0.70 18", "    ramp 230 250 255 0.90 16",
                      "    ramp 150 220 255 0 14", "    ramp 150 220 255 0 14"]
        lines.append("}")
    return "\n".join(lines)+"\n"


# The diagonal sheet ends on the grate at z=-576. These sites sit outside
# the plane x-y=-848 so the translucent brush never hides the entire plume.
CANAL = -728                      # still water; ripples float just above it
COURTS = ((1430,1120,-365),(1470,1890,-355),(1360,760,-375),
          (2340,1000,-385),(2360,1680,-400),(820,1250,-380))
FALL_JETS = (1202,1213,1227,1240,1254)
CASCADE = {
    # Five jets follow x-y=-848. Their nominal landing centers are three
    # units forward along each axis. The grate is at -576.
    "impact": [(x+3,x+837,-574) for x in FALL_JETS],
    "ribbon": [(x,x+840,-246) for x in FALL_JETS],
    "spindrift": [(1211,2047,-251),(1249,2085,-251)],
    "pollen": [(1376,1072,-295),(1540,1264,-314),(1456,1860,-344),
               (2350,1600,-470),(2210,1010,-490),(820,1480,-470),(1380,740,-470)],
    "rift": [(1660,1152,-672)],
    # The free-standing gate at the exit: energy over the film, arcs, motes.
    "portal": [(1440,388,-546)],
    "arc": [(1440,389,-548)],
    # Light breaking outward past the frames of both gates.
    "burst": [(1657,1152,-676)],
    "flare": [(1440,403,-545)],
    "mote": [(1440,392,-592)],
    # Ray centers above the open courts, aligned with the baked sunlight.
    "shaft": [(x+6,y+44,z+8) for x,y,z in COURTS],
    "beam": [(x+dx,y+dy,z+dz) for x,y,z in COURTS for dx,dy,dz in ((-64,-28,0),(62,-20,-8))],
    "leaf": [(1420,1230,-118),(1450,1880,-118),(1330,740,-118),
             (2280,1010,-118),(2330,1700,-118),(830,1330,-118)],
    "mist": [(1420,1250,-704),(1410,1720,-704),(880,1400,-704),(1840,1500,-704)],
    "drip": [(1800,1300,-585),(1850,1560,-585),(1920,1740,-585)],
    "ripple": [(1410,1130,-726.5),(1400,1690,-726.5),(870,1290,-726.5),(1850,1440,-726.5)],
    "trickle": [(1398,1405,-486),(1512,1405,-486)],
    "plash": [(1398,1400,-725),(1512,1400,-725)],
    "firefly": [(1840,1680,-655),(440,1430,-470),(890,1700,-650)],
    "lift": [(x,y,z+8) for x,y,z in PADS.values()],
    # Sparks that fly the player's own path from each pad to its ledge.
    **{"flight_"+name: [(x,y,z+22)] for name,(x,y,z) in PADS.items()},
}
AMBIENT_SPRITES = ("shaft","mist","ripple","leaf","flare","veil","drop","froth","wash")
# Views whose long-lived rays, leaves and vapor need a populated scene.
SLOW_VIEWS = {"jump-arc","sun-shafts","vault-drips","bridge-runnels","cascade-close","rift-close","portal-gate",
              "central-courtyard","high-court","mega","banana","rocket","passage","waterfall"}
# A beam reaches its steady level after one full fade.
RAY_VIEWS = {"sun-shafts","central-courtyard","high-court","mega","banana","rocket","waterfall"}
SUN_MANGLE = (35,-66)             # yaw, pitch of temple_lighting()
DRIP_GRAVITY = 500


def flight(name):
    """Launch velocity of a pad, and the time a player needs to come down on its ledge."""
    pitch,yaw,speed,ledge = JUMPS[name]
    pitch,yaw,speed = -pitch*pi/180,yaw*pi/180,speed*10
    vx,vy,vz = speed*cos(pitch)*cos(yaw),speed*cos(pitch)*sin(yaw),speed*sin(pitch)
    climb = ledge-(PADS[name][2]+22)
    return (vx,vy,vz),(vz+sqrt(vz*vz-2*GRAVITY*climb))/GRAVITY


def check_jumps(entities):
    """The sparks promise a landing, so they must match the pads as built."""
    built = sorted(tuple(map(float,(*e.keys.get("angles","0 0 0").split()[:2],e.keys["speed"])))
                   for e in entities if e.keys.get("classname")=="trigger_push")
    if built != sorted(tuple(map(float,jump[:3])) for jump in JUMPS.values()):
        raise ValueError("A pad launch differs from JUMPS; update the flight sparks")


def flight_sparks(name):
    """Glowing motes, each with a companion streak, thrown exactly as a player is."""
    velocity,time = flight(name)
    path = ["orgwrand 15 15 3","velbias "+" ".join(f"{v:.2f}" for v in velocity),"velwrand 10 10 18",
            f"gravity {GRAVITY}",f"die {0.92*time:.3f}","rampmode lerp"]
    return {
        "flight_"+name: ["assoc glint_"+name,"type normal","texture orb","count 20",*path,
                         "ramp 60 160 255 0 6","ramp 120 205 255 0.95 15","ramp 90 185 255 0.85 13",
                         "ramp 70 165 255 0.55 10","ramp 50 140 255 0 5"],
        "glint_"+name: ["type texturedspark","texture core","stretchfactor 0.06 6","count 9",*path,
                        "ramp 90 180 255 0 4","ramp 190 235 255 0.9 9","ramp 130 205 255 0.7 8",
                        "ramp 80 170 255 0.4 6","ramp 50 140 255 0 3"],
    }


def sun_direction():
    yaw,pitch = (a*pi/180 for a in SUN_MANGLE)
    return cos(yaw)*cos(pitch), sin(yaw)*cos(pitch), sin(pitch)


def ray(width, peak, fade=18.0, overlap=4, steps=13):
    """One fixed beam whose brightness stays constant while its texture drifts.

    Each particle follows sin squared from dark to dark, and evenly spaced
    copies of that curve add up to a constant. The engine divides a lifetime by
    the number of ramp entries and holds the last one, hence steps/(steps-1).
    Never give a ramped effect a random lifetime: QSS-M starts a shorter one
    partway along the ramp, so it appears already bright.
    """
    ramp = [f"ramp 210 230 204 {peak*sin(pi*i/(steps-1))**2:.4f} {width}" for i in range(steps)]
    return ["type texturedspark","texture shaft","blend blendalpha","stretchfactor -190",
            f"count {overlap/fade:.4f}","orgwrand 9 9 6",
            "velbias "+" ".join(f"{q*0.5:.4f}" for q in sun_direction()),
            f"die {fade*steps/(steps-1):.3f}","rampmode lerp",*ramp]


def burst(root, across, half, height, reach, blades=18):
    """Rays leaving a gate's edge on all sides, each breathing on its own.

    across is the horizontal axis of the gate, half and height its opening.
    A blade fades in and out by sine squared over a fixed life, like the sun's
    rays, so the glow swells and drifts but never flickers.
    """
    effects,steps = {},9
    out = (-1,0) if across==(0,1) else (0,1)          # toward the viewer
    names = [root if k==0 else f"{root}_{k:02d}" for k in range(blades)]+[root+"_glow"]
    for k,name in enumerate(names[:-1]):
        # The golden angle and two plain hashes keep the spokes irregular.
        turn = 2*pi*(k+0.36*sin(k*5.1))/blades
        c,s = cos(turn),sin(turn)
        # They spring from inside the film and shine across the frame.
        edge = min(half/max(abs(c),1e-6),height/max(abs(s),1e-6))*0.80
        length = reach*(0.50+0.50*sin(k*2.4+0.7)**2)
        middle = edge+length
        width = reach*(0.20+0.16*sin(k*1.7)**2)
        life = 2.3+0.9*(k*7%5)/4
        peak = 0.13+0.15*(k*3%4)/3
        ramp = [f"ramp 58 138 255 {peak*sin(pi*i/(steps-1))**2:.4f} {width*(0.8+0.4*i/(steps-1)):.2f}" for i in range(steps)]
        effects[name] = ["assoc "+names[k+1],"type texturedspark","texture flare",f"stretchfactor -{2*length:.2f}",
                         f"count {1.7/life:.4f}",
                         f"orgbias {across[0]*c*middle:.3f} {across[1]*c*middle:.3f} {s*middle:.3f}","orgwrand 1.5 1.5 1.5",
                         "velbias "+" ".join(f"{q*7:.3f}" for q in (across[0]*c+out[0]*0.12,across[1]*c+out[1]*0.12,s)),
                         "velwrand 0.4 0.4 0.4",f"die {life*steps/(steps-1):.3f}","rampmode lerp",*ramp]
    # A wide, even bloom sits behind the blades and joins them to the gate.
    ramp = [f"ramp 44 120 255 {0.11*sin(pi*i/(steps-1))**2:.4f} {height*(2.3+0.5*i/(steps-1)):.1f}" for i in range(steps)]
    effects[names[-1]] = ["type normal","texture orb","count 1.0","orgwrand 3 3 3",f"velbias {out[0]*2} {out[1]*2} 0",
                          "velwrand 0 0 0",f"die {3*steps/(steps-1):.3f}","rampmode lerp",*ramp]
    return effects


def ambient_effects():
    """Name -> settings for finite, independently culled map emitters."""
    # A drop meets the canal just as its ripple child is due.
    fall = round((2*(-585-(CANAL+9))/DRIP_GRAVITY)**.5,3)
    # The rim carries the contrast. Let each short streak rise and dissolve
    # before it can cross the crown, even at the top of its spawn volume.
    wisp = ["die 0.62","rampmode lerp",
            *[f"ramp 80 179 255 {0.54*sin(pi*i/6)**2:.4f} {3+3*sin(pi*i/6):.2f}" for i in range(7)]]
    puff = ["type normal","texture mist","rotation -180 180 -9 9"]
    return {
        # Water hits the grate first. Foam stays low, then thins into runoff,
        # while a separate, coarser spray arcs back down under gravity.
        "impact": ["assoc wash","type normal","texture froth","blend blendalpha",
                   "rotation -180 180 -80 80","count 16","orgwrand 16 16 1",
                   "velbias 18 -18 34","velwrand 13 13 11","gravity 114","die 0.46","rampmode lerp",
                   "ramp 145 191 187 0 9","ramp 207 237 227 0.39 24","ramp 184 222 219 0.33 34",
                   "ramp 159 201 201 0.18 40","ramp 132 183 189 0 46"],
        "wash": ["assoc spray","type udecal","texture wash","rotation -180 180 -10 10",
                 "count 4","orgwrand 10 10 0","velbias 23 -23 0","velwrand 8 8 0",
                 "die 0.82","rampmode lerp","ramp 180 220 212 0 6","ramp 183 217 215 0.12 21",
                 "ramp 159 202 207 0.08 31","ramp 136 186 191 0 44"],
        "spray": ["assoc vapor","type texturedspark","texture drop","stretchfactor 0.035 1",
                  "count 44","orgwrand 7 7 1","velbias 29 -29 97","velwrand 58 58 48",
                  "gravity 383","die 0.58","rampmode lerp","ramp 160 209 211 0 1.3",
                  "ramp 211 238 235 0.69 1.9","ramp 166 218 224 0.65 1.37",
                  "ramp 157 203 214 0.40 1.12","ramp 139 192 197 0 0.7"],
        "vapor": [*puff,"count 6","orgwrand 16 16 4","velbias 14 -14 25",
                  "velwrand 16 16 10","die 1.74","rampmode lerp",
                  "ramp 182 221 224 0 16","ramp 204 240 238 0.165 72","ramp 180 222 220 0.119 92",
                  "ramp 160 210 212 0.060 123","ramp 156 210 216 0 150"],
        "ribbon": ["assoc strand","type texturedspark","texture veil","stretchfactor 0.143 15",
                   "count 12","orgwrand 9 9 2","velbias 3 -3 -196","velwrand 6 6 8",
                   "gravity 264","die 1.00","rampmode lerp",
                   "ramp 206 240 236 0 5","ramp 183 227 223 0.116 13","ramp 174 216 216 0.156 17",
                   "ramp 184 226 225 0.165 19","ramp 210 238 237 0.18 20","ramp 192 233 235 0.14 19"],
        "strand": ["type texturedspark","texture drop","stretchfactor 0.052 2",
                   "count 10","orgwrand 9 9 2","velbias 6 -6 -199","velwrand 8 8 9",
                   "gravity 256","die 1.00","rampmode lerp","ramp 177 219 220 0 0.8",
                   "ramp 194 233 237 0.38 1.4","ramp 163 202 215 0.33 1.5","ramp 176 228 228 0.28 1.4"],
        "spindrift": [*puff,"count 5","orgwrand 9 9 2","velbias 8 -8 -64","velwrand 7 7 7",
                      "gravity 108","die 1.12","rampmode lerp","ramp 189 227 237 0 9",
                      "ramp 198 229 237 0.15 20","ramp 169 210 229 0.08 30","ramp 146 202 222 0 40"],
        # Air: drifting pollen, slow light rays and tumbling leaves.
        "pollen": ["type normal","texture orb","count 5","orgwrand 84 84 55","velbias 4 -3 -6",
                   "velwrand 8 7 5","flurry 6","die 4.2","rampmode lerp","ramp 255 234 160 0 2",
                   "ramp 255 234 160 0.50 3.6","ramp 238 246 186 0.36 3.4","ramp 230 252 194 0.30 3","ramp 230 252 194 0 2"],
        "shaft": ray(54,0.23),
        "beam": ray(32,0.17),
        "leaf": ["type normal","texture leaf","blend blendalpha","count 0.55","orgwrand 120 120 8",
                 "velbias 7 5 -40","velwrand 12 12 9","flurry 26","rotation -180 180 -150 150","die 9",
                 "scale 4 7","rgb 128 138 62","rgbrand 74 20 14","alpha 1","alphadelta 0.02"],
        # Water: low vapor, ceiling drips, rings, bridge runnels.
        "mist": [*puff,"count 0.75","orgwrand 170 170 5","velbias 3 2 1.5","velwrand 6 6 1","die 7",
                 "rampmode lerp","ramp 150 196 180 0 90","ramp 158 206 186 0.10 124",
                 "ramp 150 200 184 0.08 146","ramp 146 196 182 0 160"],
        "drip": ["type texturedspark","texture feed","stretchfactor 0.022 2","count 1.7","orgwrand 78 92 0",
                 "velbias 0 0 0","velwrand 0 0 1","gravity "+str(DRIP_GRAVITY),f"die {fall+.03:.3f}",
                 "rgb 206 232 220","scale 1.5 2.4","alpha 0.8","alphadelta 0",
                 "emit ring",f"emitstart {fall}","emitinterval 5"],
        "ring": ["type udecal","texture ripple","count 0 0 1","velwrand 0 0 0","die 1.5",
                 "rampmode lerp","ramp 190 226 208 0.55 3","ramp 180 218 200 0.28 11","ramp 170 210 196 0 19"],
        "ripple": ["type udecal","texture ripple","count 1.1","orgwrand 130 110 0","velwrand 0 0 0",
                   "die 2.6","rampmode lerp","ramp 176 214 196 0 4","ramp 180 218 200 0.30 14","ramp 170 210 196 0 34"],
        "trickle": ["type texturedspark","texture streak","stretchfactor 0.05 3","count 26","orgwrand 1.6 1.2 1",
                    "velbias 0 -5 -14","velwrand 1.6 1.4 6","gravity 480","die 0.985","scale 1.8 4",
                    "rgb 186 220 212","alpha 0.46","alphadelta 0.08"],
        "plash": ["assoc bead","type udecal","texture ripple","count 3.4","orgwrand 7 5 0","velwrand 0 0 0",
                  "die 1.3","rampmode lerp","ramp 196 230 214 0.5 4","ramp 184 220 204 0.24 15","ramp 170 210 196 0 25"],
        "bead": ["type texturedspark","texture feed","stretchfactor -1.8","count 16","orgwrand 3 3 1",
                 "velbias 0 0 58","velwrand 26 26 22","gravity 360","die 0.36 0.22","rgb 200 232 220",
                 "scale 1.2 2.2","alpha 0.7","alphadelta 1.7"],
        # Machinery and life.
        "rift": ["assoc halo","type texturedspark","texture wisp","stretchfactor -9","count 30","orgwrand 3 24 30",
                 "velbias -9 0 29","velwrand 8 5 6",*wisp],
        "halo": [*puff,"count 5","orgwrand 4 18 24","velbias -10 0 5","velwrand 4 6 7","die 1.6",
                 "rampmode lerp","ramp 60 160 255 0 26","ramp 70 176 255 0.12 52","ramp 50 140 240 0.06 70","ramp 40 120 230 0 78"],
        "portal": ["type texturedspark","texture wisp","stretchfactor -11","count 34","orgwrand 33 2 33",
                   "velbias 0 9 31","velwrand 8 6 7",*wisp],
        "arc": ["type normal","texture snap","count 8","orgwrand 30 2 42","velbias 0 4 0","velwrand 4 2 4",
                "rotation -180 180 -40 40","die 0.22","rampmode lerp","ramp 60 130 255 0 22","ramp 170 220 255 1 40",
                "ramp 80 160 255 0.4 46","ramp 60 130 255 0 48"],
        "mote": ["type normal","texture orb","count 11","orgwrand 40 20 6","velbias 0 10 34","velwrand 6 8 12","flurry 12",
                 "die 1.9","rampmode lerp","ramp 60 150 255 0 3","ramp 130 210 255 1 6","ramp 70 160 255 0.7 4.5","ramp 60 140 255 0 2"],
        "firefly": ["type normal","texture orb","count 0.8","orgwrand 110 130 34","velbias 0 0 2",
                    "velwrand 10 10 5","flurry 16","die 5","rampmode lerp","ramp 190 255 120 0 3",
                    "ramp 200 255 130 0.85 5","ramp 190 250 120 0.12 4","ramp 205 255 135 0.90 5",
                    "ramp 190 250 120 0.10 4","ramp 190 255 120 0 3"],
        "lift": ["type texturedspark","texture streak","stretchfactor 0.10 2","count 11","orgwrand 24 24 1",
                 "velbias 0 0 118","velwrand 5 5 40","die 0.85","rampmode lerp","ramp 60 170 255 0 3",
                 "ramp 110 205 255 0.42 4.4","ramp 80 180 255 0.22 3.2","ramp 60 160 255 0 2"],
        **burst("burst",(0,1),33,52,40),
        **burst("flare",(1,0),42,58,48),
        **{key:value for name in PADS for key,value in flight_sparks(name).items()},
    }


def cascade_config():
    lines = []
    for name,settings in ambient_effects().items():
        settings = [q.replace("texture ","texture particles/awoken_pad/") for q in settings]
        if not any(q.startswith("blend ") for q in settings):
            settings.append("blend adda")
        lines += [f"r_part {name}","{",*("    "+q for q in (*settings,"scalefactor 1","spawnmode box")),"}"]
    return "\n"+"\n".join(lines)+"\n"


def anchors(namespace, ambient):
    entities = [dict(classname="light_globe",origin=" ".join(map(str,p)),light="1")
                for p in PADS.values()]
    if ambient:
        entities.extend(dict(classname="misc_emitter",origin=" ".join(map(str,p)),
                             effect=namespace+"."+name)
                        for name,sites in CASCADE.items() for p in sites)
    return entities


def entity_bytes(entities):
    return ("\n"+"\n".join("{\n"+"".join(f'"{k}" "{v}"\n' for k,v in e.items())+"}\n"
                          for e in entities)).encode("ascii")


def generate(source, output, runtime):
    source, output, runtime = (Path(p).resolve() for p in (source,output,runtime))
    if source == output or output.exists() or runtime.exists():
        raise ValueError("Use fresh output/runtime paths; the source and existing variants are preserved")
    if not re.fullmatch(r"[A-Za-z0-9_-]+",output.stem):
        raise ValueError("Variant basename must contain letters, digits, underscores, or hyphens")
    entities = read(source)
    if (sum(e.keys.get("classname")=="trigger_push" for e in entities)!=4 or
            any(e.keys.get("classname")=="light_globe" for e in entities)):
        raise ValueError("Expected the four-pad Awoken source without existing globe anchors")
    sidecar = source.with_suffix(".assets.json")
    assets = json.loads(sidecar.read_text())
    if assets["map_sha256"] != digest(source):
        raise ValueError("Source runtime assets are stale")
    stage(sidecar.parent/assets["root"],assets["files"],runtime)
    records = {}
    # Quake replacement textures use the BSP basename as their directory.
    # A differently named comparison map needs matching native PNG paths.
    for name, record in assets["files"].items():
        prefix = f"textures/{source.stem}/"
        new_name = f"textures/{output.stem}/"+name[len(prefix):] if name.startswith(prefix) else name
        new_record = dict(record)
        if new_name != name:
            target = runtime/new_name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(runtime/name,target)
            if new_record.get("engine_name") == name[:-4]:
                new_record["engine_name"] = new_name[:-4]
        records[new_name] = new_record
    ambient = any(f.texture=="aw_icon" for e in entities for b in e.brushes for f in b.faces)
    if ambient:
        check_jumps(entities)
        if any(f.texture=="+0aw_fall" for e in entities for b in e.brushes for f in b.faces):
            waterfall_frames(runtime,records,output.stem)
    for sprite in (*(layer["name"] for layer in LAYERS),*(AMBIENT_SPRITES if ambient else ())):
        name = f"particles/awoken_pad/{sprite}.png"
        png(runtime/name,sprite)
        records[name] = dict(sha256=digest(runtime/name),width=512,height=512,
                             engine_name=name[:-4])
    namespace = "map_"+output.stem
    name = f"particles/{namespace}.cfg"
    (runtime/name).write_text(config(namespace)+(cascade_config() if ambient else ""),encoding="ascii")
    records[name] = dict(sha256=digest(runtime/name),kind="fte_particles")
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(source.read_bytes()+entity_bytes(anchors(namespace,ambient)))
    write_json(output.with_suffix(".assets.json"),dict(schema=1,map_sha256=digest(output),
               root=os.path.relpath(runtime,output.parent),files=records))
    for suffix in ("materials.json","routes.json","cameras.json"):
        data = json.loads(source.with_suffix("."+suffix).read_text())
        if suffix == "materials.json":
            data["map_sha256"] = digest(output)
        if suffix == "cameras.json":
            data.extend([
                dict(name="vortex-mega",origin=(1408,1780,-640),angles=(27,90,0)),
                dict(name="vortex-rocket",origin=(768,960,-640),angles=(32,270,0)),
                dict(name="vortex-quad",origin=(832,1696,-640),angles=(30,180,0)),
                dict(name="vortex-grenade",origin=(1904,1150,-620),angles=(30,270,0)),
            ])
            if ambient:
                data.extend([
                    dict(name="cascade-close",origin=(1350,1940,-506),angles=(16,137,0)),
                    dict(name="rift-close",origin=(1516,1144,-672),angles=(5,2,0)),
                    dict(name="sun-shafts",origin=(1200,1000,-430),angles=(-8,30,0)),
                    dict(name="vault-drips",origin=(1790,1800,-690),angles=(-2,292,0)),
                    dict(name="jump-arc",origin=(2060,1130,-560),angles=(-6,200,0)),
                    dict(name="bridge-runnels",origin=(1420,1200,-690),angles=(-6,78,0)),
                ])
            for camera in data:
                # Scene rendering was disabled during the physics audit.
                # Give the newly visible static emitters a full lifetime.
                camera["settle_frames"] = (72 if not ambient else 1320 if camera["name"] in RAY_VIEWS
                                           else 420 if camera["name"] in SLOW_VIEWS else 72)
        write_json(output.with_suffix("."+suffix),data)
    write_json(output.with_suffix(".particles.json"),dict(schema=1,source=str(source),
               source_sha256=digest(source),map_sha256=digest(output),generator_sha256=digest(__file__),
               anchors=PADS,ambient=CASCADE if ambient else {},sectors=SECTORS,layers=LAYERS,runtime_assets=records,
               particles_per_second_per_pad=SECTORS*sum(l["rate"]*(l.get("steps",1)+(l["name"] in STAGGERED)) for l in LAYERS),
               clockwise_fraction=17/24,finite_orbit_steps=True))
    print(output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT/"src/awoken/awoken.map")
    parser.add_argument("--output",type=Path,default=ROOT/"src/awoken/awoken_b3.map")
    parser.add_argument("--runtime",type=Path,default=ROOT/"out/awoken-b3-assets")
    args = parser.parse_args()
    generate(args.source,args.output,args.runtime)
