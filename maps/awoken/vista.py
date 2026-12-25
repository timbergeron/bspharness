"""The view outward: portal gate, lattice windows and the open swamp.

These follow the Quake Champions arena, where the lower corridor looks out
through pierced stone screens beside a free-standing teleporter frame, and the
ruin stands in shallow water that fades into mist instead of ending at a wall.
"""

from dataclasses import replace
from math import cos, hypot, pi, sin

from bspharness import Material, box
from bspharness.kits import prism
from maps.awoken.ruins import cup, tube

IRON = Material("aw_iron",repeat=(128,128),projection="axial_wrap")
TRIM = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
# Center of the frame on the floor, half sunk into the low bench behind it.
# Its front must stay behind Y 400: a deathmatch start stands at (1504,416).
GATE = (1440,385,-608)
# Where the way back sets a player down: before the lower gate, facing away.
RETURN,LOWER = "tele_2",(1628,1152,-712)
# Openings of the corridor beside the gate: X limits of a wall on Y 416..448.
WINDOWS = ((1568,1728),(1760,1888),(1920,2080))
WATER = -776                         # still surface outside the ruin


def gate(arena):
    """A heavy metal frame around the teleporter's exit.

    The legs, lintel and step are solid. The film leads back to the lower
    gate; a clip behind it stops anything that does not teleport, so nobody
    steps through into the swamp.
    """
    from maps.awoken.polish import gate_clasps
    cx,cy,floor = GATE
    def block(points, y0, y1, texture=IRON):
        return prism([(cx+u,floor+z) for u,z in points],cy+y0,cy+y1,1,texture)
    def pair(points, y0, y1, texture=IRON):
        return [block(points,y0,y1,texture),block([(-u,z) for u,z in reversed(points)],y0,y1,texture)]
    def plate(u0, u1, z0, z1, y0, y1, texture=IRON):
        return pair(((u0,z0),(u1,z0),(u1,z1),(u0,z1)),y0,y1,texture)
    solid = [*pair(((40,0),(68,0),(61,34),(40,34)),-12,12),          # splayed feet
             *plate(40,60,34,116,-11,11),                            # legs
             *pair(((40,116),(60,116),(60,130),(45,146),(40,146)),-11,11),
             block(((-40,122),(40,122),(40,146),(-40,146)),-11,11),  # lintel
             *pair(((26,122),(40,106),(40,122)),-11,11),
             box(cx-46,cy-14,floor,cx+46,cy+15,floor+7,texture=TRIM)]
    arena.detail(*solid)
    bronze = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
    trim = [*pair(((60,48),(71,56),(71,84),(60,92)),-8,8),           # knuckles
            *plate(44,56,40,72,11,14),*plate(44,56,78,112,11,14),    # armor plates
            *plate(44,56,40,72,-14,-11),
            *plate(14,34,126,142,11,14),block(((-9,120),(9,120),(6,150),(-6,150)),11,16),
            # Monolithic chamfered stepped crown replacing boxy crenellations.
            block(((-42,146),(42,146),(30,155),(-30,155)),-10,10),
            block(((-22,155),(22,155),(15,159),(-15,159)),-8,8,bronze),
            block(((-12,159),(12,159),(8,163),(-8,163)),-7,7)]
    # Lit channels down both inner jambs, set in from the front edge.
    for sign in (-1,1):
        lamp = Material("aw_light",repeat=(96,24),anchor=(0,cy-4,floor+104),projection="surface")
        side = "west" if sign>0 else "east"
        trim.append(box(*sorted((cx+sign*40.5,cx+sign*39))[:1],cy-4,floor+12,
                        *sorted((cx+sign*40.5,cx+sign*39))[1:],cy+4,floor+104,texture=IRON,**{side:lamp}))
    trim.extend(gate_clasps(1,cy+11,cx,floor+65,40,57))
    arena.entity("func_illusionary",brushes=trim,_shadow="1",_hulls="1")
    film = Material("*aw_rift",repeat=(79,114),anchor=(cx-39.5,0,floor+121.5))
    arena.entity("func_illusionary",alpha="0.84",_alpha="0.84",_shadow="0",_hulls="1",
                 brushes=(box(cx-39.5,cy-1,floor+7.5,cx+39.5,cy,floor+121.5,texture=film),))
    arena.structural(box(cx-40,cy-2,floor+7,cx+40,cy+2,floor+122,texture="clip"))
    # Players touch this well before the clip, and arrive (at y=cy+47) beyond it.
    arena.entity("trigger_teleport",brushes=(box(cx-38,cy+2,floor+8,cx+38,cy+10,floor+116,texture="trigger"),),target=RETURN)
    arena.entity("info_teleport_destination",LOWER,angle="180",targetname=RETURN)
    # Blue spill over the paving, block and columns, as at the entrance gate.
    arena.light((cx,cy+40,floor+66),132,(34,104,255),delay="2",wait="0.62")
    arena.light((cx,cy-40,floor+70),84,(34,104,255),delay="2",wait="0.7")
    return len(solid)+len(trim)


def lattice(axis, plane, sign, u0, u1, z0, z1, panels, rows, frame=5, mullion=8, bar=2.6, depth=4):
    """Pierced stone screen: nested squares tied to their frame and each other.

    Real bars, so the pattern has depth and its shadow lands on the floor. The
    side that faces the swamp is never seen and carries no texture.
    """
    pieces = []
    back = (("west","east"),("south","north"))[axis][sign<0]
    def slab(a, b, c, d, thick):
        low,high = sorted((plane-thick*sign/2,plane+thick*sign/2))
        bounds = (low,a,c,high,b,d) if axis==0 else (a,low,c,b,high,d)
        pieces.append(box(*bounds,texture=TRIM,**{back:"skip"}))
    slab(u0,u1,z0,z0+frame,depth+4)
    slab(u0,u1,z1-frame,z1,depth+4)
    width = (u1-u0-2*frame-(panels-1)*mullion)/panels
    for i in range(panels+1):
        size = frame if i in (0,panels) else mullion
        a = u0 if i==0 else u0+frame+i*width+(i-1)*mullion
        slab(a,a+size,z0+frame,z1-frame,depth+4)
    low,high = z0+frame,z1-frame
    pitch = (high-low)/(4*rows)
    r = bar/2
    for i in range(panels):
        left = u0+frame+i*(width+mullion)
        step = width/4
        for row in range(rows):
            base = low+4*pitch*row
            inner = (left+step,left+3*step,base+pitch,base+3*pitch)
            slab(inner[0]-r,inner[1]+r,inner[2]-r,inner[2]+r,depth)
            slab(inner[0]-r,inner[1]+r,inner[3]-r,inner[3]+r,depth)
            for u in inner[:2]:
                slab(u-r,u+r,inner[2]+r,inner[3]-r,depth)
            middle = base+2*pitch
            slab(left,inner[0]-r,middle-r,middle+r,depth)
            slab(inner[1]+r,left+width,middle-r,middle+r,depth)
        for tie in range(rows+1):
            bottom = low if tie==0 else low+4*pitch*tie-pitch+r
            top = high if tie==rows else low+4*pitch*tie+pitch-r
            slab(left+2*step-r,left+2*step+r,bottom,top,depth)
    return pieces


def screens(arena, survey):
    """Lattices in the corridor windows and along the outer colonnade."""
    groups = []
    for x0,x1 in WINDOWS:
        groups.append(lattice(1,439,1,x0,x1,-544,-448,4 if x1-x0>140 else 3,2,mullion=6,bar=2.2))
        # Shots and players stop at the screen, not between its bars.
        arena.detail(box(x0,430,-544,x1,434,-448,texture="skip"))
    # Low railings between the outer columns; the swamp stays in full view.
    for y in range(1040,1680,160):
        sill = survey.drop(300,y+80,-440)
        if sill is None or not -548<sill<-480:
            continue
        a,b = y+27,y+133
        if not survey.free((296,a,sill+1),(304,b,sill+30)):
            continue
        groups.append(lattice(0,300,1,a,b,sill,sill+30,3,1,frame=4,mullion=5,bar=2.4))
        arena.detail(box(297,a,sill,299,b,sill+30,texture="skip"))
    for group in groups:
        arena.entity("func_illusionary",brushes=group,_shadow="1",_hulls="1")
    return groups


def banyan(rng, x, y, top, radius, buttresses=8):
    """An old pale giant: fused stems winding upward out of arched roots."""
    turn,base = rng.uniform(0,2*pi),WATER-20
    steps = 5
    def core(t):
        return (x+radius*0.5*sin(turn+t*4),y+radius*0.5*cos(turn+t*3.4),base+(top-base)*t)
    stems = [tube([core(i/steps) for i in range(steps+1)],
                  [radius*(1.25 if i==0 else 1.0-0.06*i) for i in range(steps+1)],sides=7,repeat=(96,192))]
    for k in range(5):
        # A gentle twist: facets that wind faster open slits between lengths.
        path,radii,count = [],[],6
        for i in range(count+1):
            t = i/count
            c,angle = core(t),turn+k*2*pi/5+t*(1.15+0.12*k)
            reach = radius*(0.98-0.20*t)
            path.append((c[0]+cos(angle)*reach,c[1]+sin(angle)*reach,c[2]))
            radii.append(radius*(0.46-0.12*t))
        stems.append(tube(path,radii,sides=5,repeat=(64,160)))
    for k in range(buttresses):
        angle = turn+2*pi*k/buttresses+rng.uniform(-0.25,0.25)
        far = radius*rng.uniform(2.1,3.1)
        def at(d, z, bend=0):
            # Roots stay inside the sky shell.
            return (min(3050,max(86,x+cos(angle+bend)*d)),min(2570,max(118,y+sin(angle+bend)*d)),z)
        rise = rng.uniform(110,190)
        path = [at(radius*0.7,WATER+rise),at(radius*1.2,WATER+rise*0.64,0.04),at(radius*1.65,WATER+rise*0.28,0.11),at(far,WATER-14,0.2)]
        stems.append(tube(path,[radius*q for q in (0.36,0.31,0.24,0.13)],sides=5,repeat=(48,120)))
    # Two limbs reach out over the water before the canopy hides them.
    for k in range(3):
        angle,start = turn+k*2*pi/3+0.6,core(0.58+0.1*k)
        path = [start]
        for i in range(1,4):
            d = radius*(0.6+1.7*i)
            path.append((min(3050,max(86,start[0]+cos(angle+0.12*i)*d)),min(2570,max(118,start[1]+sin(angle+0.12*i)*d)),
                         min(top-14+i,start[2]+18*i*i**0.4)))
        stems.append(tube(path,[radius*q for q in (0.36,0.25,0.14,0.02)],sides=5,repeat=(48,120)))
    return stems


# Square posts of the ruin that a tree has swallowed: center, half width,
# floor, and the level where the beam above begins.
FIGS = ((2256,2032,22,-608,-242),)


def strangler(rng, survey, x, y, half, floor, top, stats):
    """A fig that grew down over a post until the stone is only its core.

    Stems wind upward against the shaft. Each foot runs out over the paving,
    or down the outside of the terrace into the swamp.
    """
    stems,limbs,turn = [],[],rng.uniform(0,2*pi)
    count = 13
    for k in range(count):
        start = turn+2*pi*k/count+rng.uniform(-0.12,0.12)
        # Old stems are thick and lean one way; young ones cross over them.
        old = k%3!=2
        wind = rng.uniform(0.9,1.7) if old else -rng.uniform(1.8,2.8)
        size = rng.uniform(7,11.5) if old else rng.uniform(3,4.6)
        lift,sway,beat = (0 if old else 6),rng.uniform(0.10,0.22),rng.uniform(5,8)
        def at(t, extra=0):
            angle = start+wind*t+sway*sin(beat*t+k)
            c,s = cos(angle),sin(angle)
            # Follow the square shaft with its corners rounded over.
            d = min(half/max(abs(c),abs(s)),half*1.2)+size*0.30+lift+extra
            return x+c*d,y+s*d
        path,radii,foot = [],[],floor
        spread = rng.uniform(34,62) if old else rng.uniform(16,30)
        fx,fy = at(-0.10,spread)
        ground = survey.drop(fx,fy,floor+40,limit=-800)
        ground = WATER-16 if ground is None or ground<floor-80 else ground
        if ground<floor-20:
            path += [(*at(-0.3,24),ground),(*at(-0.16,11),(ground+floor)/2)]
            radii += [size*0.8,size*0.95]
        else:
            # The foot swells, bends in three easy steps and sinks away.
            foot = base = max(ground,floor)      # some rest on the parapet
            path += [(fx,fy,ground-1.5),(*at(-0.07,spread*0.60),base+size*0.28),
                     (*at(-0.04,spread*0.28),base+size*0.9+3),(*at(-0.01,spread*0.08),base+size*1.4+14)]
            radii += [size*0.34,size*0.62,size*0.92,size*1.12]
        steps = 11
        for i in range(steps+1):
            t = i/steps
            path.append((*at(t),foot+size*1.4+34+(top-foot-size*1.4-36)*t))
            radii.append(size*(1.10-0.45*t+0.09*sin(9*t+2*k)))
        stems.append(tube(path,radii,sides=6 if old else 5,repeat=(48,128),joint="aw_bark"))
    # Two limbs leave the crown of the post and feel their way along the beam.
    for k in range(3):
        angle = turn+0.7+k*2.1
        path = [(x+cos(angle)*half*0.9,y+sin(angle)*half*0.9,top-44)]
        for i in range(1,5):
            d = half*0.9+i*22
            path.append((x+cos(angle+0.10*i*i)*d,y+sin(angle+0.10*i*i)*d,top-44-5*i+rng.uniform(-5,5)))
        limbs.append(tube(path,[6.5,5.2,3.8,2.3,0.6],sides=5,repeat=(40,96)))
    stats["strangler_figs"] += 1
    # Stems cross everywhere, so each needs its own model, and a whole one: light
    # is only smoothed inside a model. The limbs leave on separate sides.
    return [*stems,[b for limb in limbs for b in limb]]


# Giants stand where the reference shows them: past the gate, beyond the
# colonnade and behind the round window room.
GIANTS = ((1130,205,54),(158,1440,60),(2950,1010,54))
REEDS = (((1220,150),(2140,345),26),((84,980),(258,1880),22),((2660,650),(3030,1290),16),((1300,2240),(2060,2540),14))


def swamp(arena, survey, rng, stats):
    """Giants and reed beds standing in the water around the ruin."""
    wood = []
    for x,y,radius in GIANTS:
        wood += banyan(rng,x,y,-36,radius)
        stats["giant_trees"] += 1
    beds = []
    for (x0,y0),(x1,y1),count in REEDS:
        placed = []
        for _ in range(count*12):
            if len(placed)==count:
                break
            # Reeds gather: most stand near one that already does.
            if placed and rng.random()<0.65:
                px,py = rng.choice(placed)
                x,y = px+rng.uniform(-70,70),py+rng.uniform(-70,70)
            else:
                x,y = rng.uniform(x0,x1),rng.uniform(y0,y1)
            if (not (x0<=x<=x1 and y0<=y<=y1) or any(hypot(x-a,y-b)<34 for a,b in placed) or
                    any(hypot(x-a,y-b)<r*1.6 for a,b,r in GIANTS) or
                    not survey.free((x-26,y-26,WATER+2),(x+26,y+26,WATER+200))):
                continue
            placed.append((x,y))
            length = rng.uniform(225,330)
            beds.append(cup((x,y,WATER-6),rng.uniform(0,2*pi),5,length,0.17,(0,0),"{aw_reed",(64,128),1,rng))
            stats["reed_clumps"] += 1
    # Clumps that would cut into one another go to different models.
    groups = []
    for bed in beds:
        x,y = bed.interior[:2]
        for group in groups:
            gaps = [hypot(b.interior[0]-x,b.interior[1]-y) for b in group]
            if min(gaps)>96 and max(gaps)<420:
                group.append(bed)
                break
        else:
            groups.append([bed])
    return wood,groups


# The mist is a stack of thin sheets. Each one reaches a little less far in
# from the rim than the one below it, and adds the same small amount of cover.
# Ten sheets once did this; from above, every edge showed as a terrace.
MIST_SHEETS,MIST_REACH,MIST_COVER = 72,716,0.93


def mist_sheets(count=MIST_SHEETS, reach=MIST_REACH, cover=MIST_COVER):
    """(distance from the rim, alpha) per sheet, from the widest inward.

    Engines keep entity alpha in one byte, so each alpha is a whole number of
    254ths. Rounding is carried over: a distance follows from the cover that
    has really built up, and the profile stays smooth.
    """
    sheets,clear = [],1.0
    for index in range(count):
        wanted = 1-cover*(index+1)/count
        alpha = max(1,round(254*(1-wanted/clear)))/254
        middle = (1-clear*(1-alpha/2))/cover
        clear *= 1-alpha
        # Inverse of a smooth ramp: the veil starts and ends without a crease.
        low,high = 0.0,1.0
        for _ in range(30):
            t = (low+high)/2
            low,high = (t,high) if t*t*(3-2*t)<middle else (low,t)
        sheets.append((round(8+(reach-8)*(1-low),2),alpha))
    return tuple(sheets)


def mist_level(index, count=MIST_SHEETS):
    """Height of a sheet. The bank lies on the water by the ruin and rises to
    a man's height at the rim, so trunks fade into it instead of being cut."""
    return WATER+1.5+0.15*index+48*(index/(count-1))**2


def mist(arena):
    """Fog lying on the swamp, thicker toward the rim until water becomes sky.

    Each is evenly lit in the color of the sky's haze.
    """
    x0,y0,x1,y1 = 64,96,3072,2592
    art = Material("aw_mist",repeat=(4096,4096))
    for index,(reach,alpha) in enumerate(mist_sheets()):
        z = mist_level(index)
        a,b,c,d = x0+reach,y0+reach,x1-reach,y1-reach
        strips = [box(*lo,z,*hi,z+0.1,texture="skip",top=art) for lo,hi in
                  (((x0,y0),(x1,b)),((x0,d),(x1,y1)),((x0,b),(a,d)),((c,b),(x1,d)))]
        value = f"{alpha:.5f}"
        arena.entity("func_illusionary",brushes=strips,alpha=value,_alpha=value,_shadow="-1",_hulls="1",
                     _minlight="255",_minlight_color="255 255 255",_lightignore="1")


def open_horizon(arena):
    """Turn the low outer rim into sky, so the water runs on into the mist.

    The rim still seals the map. Only what it draws changes.
    """
    count = 0
    for brush in arena.details:
        low = [min(p[i] for p in brush.vertices) for i in range(3)]
        high = [max(p[i] for p in brush.vertices) for i in range(3)]
        if not (high[0]<=64 or low[0]>=3072 or high[1]<=96 or low[1]>=2592):
            continue
        if any(f.texture in ("clip","skip","trigger") or f.texture.startswith(("*","{")) for f in brush.faces):
            continue
        if all(f.texture=="sky_aw" for f in brush.faces):
            continue
        brush.faces = tuple(replace(f,texture="sky_aw",material=None) for f in brush.faces)
        count += 1
    return count
