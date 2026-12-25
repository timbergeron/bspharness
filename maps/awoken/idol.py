"""The horned idol above the waterfall.

The Quake Champions arena has a great bronze figure over the fall: a dark
hanging belly, a flaring beaded collar, two tall cowls edged by verdigris
tusks, and a skull between thick upright horns. This is an original, nonsolid
model of that silhouette, set diagonally in the corner of the court. It leans
out over the water, since players only ever see it from far below.
"""

from math import cos, pi, sin, sqrt

from bspharness import Material
from bspharness.geometry import Brush, Face
from maps.awoken.ruins import tube

BODY = Material("aw_iron",repeat=(128,128),projection="axial_wrap")
BRONZE = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
STONE = Material("aw_worn",repeat=(128,128),projection="axial_wrap")
# Middle of the falling sheet at its lip; the sheet runs along (1,1).
LIP = (1222,2074)
FOOT = -252
SKY = -34                            # nothing may reach the sky's lid
LEAN = 0.30                          # forward for every unit of height
S = sqrt(0.5)
# Light of its own, against the black of a backlit shape: level and color.
GLOW = {"belly":(120,"190 222 206"),"cowls":(110,"176 214 200"),"tusks":(230,"140 236 188"),
        "horns":(230,"160 234 200"),"pylons":(24,"200 226 212")}
SHEEN = (195,"236 220 176")
GLOW.update({
    "mantle":(118,"147 202 188"), "edging":(235,"240 211 152"),
    "mask":(246,"237 224 189"), "insets":(380,"82 229 215"),
    "bands":(204,"234 203 154"), "spill":(174,"159 215 199"),
})


def stand(r, f, h):
    """Across the fall, out toward the court, and up from the belly's foot."""
    return (LIP[0]+S*(r+f),LIP[1]+S*(r-f),FOOT+h)


def at(r, f, h):
    return stand(r,f+LEAN*h,h)


def hull(back, front, texture):
    """Convex solid between two outlines with the same number of corners."""
    count = len(back)
    faces = [Face(tuple(back[:3]),texture),Face(tuple(front[:3]),texture)]
    faces += [Face((back[i],back[(i+1)%count],front[(i+1)%count]),texture) for i in range(count)]
    return Brush(faces,tuple(sum(p[i] for p in back+front)/(2*count) for i in range(3)))


def block(points, back, front, texture, bevel=0.86, place=at):
    """A plate drawn as (across, up), its front edge eased all round."""
    cr,ch = (sum(p[i] for p in points)/len(points) for i in (0,1))
    return hull([place(r,back,h) for r,h in points],
                [place(cr+(r-cr)*bevel,front,ch+(h-ch)*bevel) for r,h in points],texture)


def pair(points, *arguments, **keys):
    return [block(points,*arguments,**keys),block([(-r,h) for r,h in reversed(points)],*arguments,**keys)]


def turned(profile, texture, sides, r=0, f=0, depth=1.0):
    """Stacked drums from (height, radius) pairs, flattened front to back."""
    ring = lambda h,q:[at(r+q*cos(2*pi*(k+0.5)/sides),f+depth*q*sin(2*pi*(k+0.5)/sides),h) for k in range(sides)]
    return [hull(ring(*a),ring(*b),texture) for a,b in zip(profile,profile[1:])]


def bead(r, f, h, size):
    return turned(((h-size,size*0.40),(h-size*0.35,size),(h+size*0.45,size*0.95),(h+size,size*0.35)),BRONZE,7,r,f)


def curve(path, radii, sides=7):
    """The same limb on both sides, given as (across, out, up)."""
    return [tube([at(m*r,f,h) for r,f,h in path],radii,sides=sides,texture="aw_metal",repeat=(64,128)) for m in (-1,1)]


def regalia():
    """Stepped shoulder blades, cut-metal mask and a pendant over the sluice.

    The tips step down away from the face to keep the horns clear against
    the sky. Each small front plate sits on a broader, darker casting.
    """
    mantle,edging,bands = [],[],[]
    for n in range(3):
        r,h = 49+13*n,174-15*n
        mantle += pair(((r-16,93),(r-3,94),(r+14,h-14),(r+6,h),(r-8,h-12)),
                       -22-n*3,-6-n*3,BODY,bevel=0.85)
        edging += pair(((r-10,101),(r+9,h-15),(r+5,h-7),(r-1,h-14)),
                       -7-n*3,-2-n*3,BRONZE,bevel=0.82)
    # Strapped, faceted cuffs on each horn. One octagonal casting per band.
    for x,y,h,radius in ((41,3,166,9),(42,4,179,8.3),(39,5,190,7.5)):
        for side in (-1,1):
            bands += turned(((h-2,radius),(h+2,radius-0.3)),BRONZE,8,r=side*x,f=y)
    # Overhanging brows cast a dark slit around the two small jade eyes.
    edging += pair(((1,164),(5,161),(18,165),(22,172),(9,170)),19,29,BRONZE)
    edging += pair(((15,155),(19,150),(29,157),(26,164)),8,18,STONE)
    insets = pair(((5,158),(9,156),(14,160),(9,161)),19,23,STONE,bevel=0.76)
    insets.append(block(((0,164),(4,171),(0,177),(-4,171)),25,30,STONE))
    # Three graduated chevrons on the otherwise flat bridge of the cowls.
    for h,w in ((99,9),(109,7),(119,6)):
        bands += pair(((0.4,h-4),(w,h+1),(w,h+6),(0.4,h+1)),1,14,BRONZE)
    # A central cut stone and radiating guards break the long collar edge.
    bands.append(block(((0,52),(13,69),(0,84),(-13,69)),16,36,BRONZE))
    insets.append(block(((0,59),(7,69),(0,77),(-7,69)),35,40,STONE))
    for i in range(3):
        r = 17+11*i
        h = 51+4*i
        f = 29-3*i
        edging += pair(((r,h),(r+5,63+i*2),(r+4,73),(r-4,72),(r-5,h+8)),
                       f-12,f+3,BRONZE,bevel=0.75)
    # Stone cheeks turn outwards over the lip of the waterfall. Two courses
    # with a projecting bronze drip edge connect the fluted body to the fall.
    spill = pair(((23,10),(44,5),(58,24),(55,52),(39,44)), -17,8,STONE)
    spill += turned(((1,14),(7,23),(11,22)),BRONZE,12,depth=0.84)
    edging += pair(((31,14),(43,11),(51,25),(49,35),(43,28)),5,13,BRONZE)
    return dict(mantle=mantle,edging=edging,bands=bands,insets=insets,spill=spill)


def idol():
    """Named groups of brushes; each group is drawn as its own model."""
    groups = {}
    def spread(name, tubes):
        # Lengths that touch would cut each other's planes into many faces, so
        # neighbors along a tube, and tubes side by side, take separate models.
        for step in (0,1):
            groups[f"{name}{step}"] = [b for t in tubes for b in t[step::2]]
    # A hanging belly, no more than a third of the figure.
    belly,squash = ((0,8),(6,20),(16,31),(30,37),(44,37),(56,31),(64,27)),0.72
    groups["belly"] = turned(belly,BODY,14,depth=squash)
    ribs,knobs = [],[]
    for k in range(7):
        turn = (k-3)*pi/6.6
        spot = lambda h,q:(sin(turn)*q,squash*cos(turn)*q,h)
        ribs.append(tube([at(*spot(h,q+0.8)) for h,q in belly[1:6]],[1.8,2.6,3.0,2.8,2.2],sides=5,texture="aw_metal",repeat=(32,64)))
        for h,q in (belly[2],belly[3],belly[4]):
            knobs += bead(*spot(h,q+3.2),3.2)
    spread("ribs_odd",ribs[1::2])
    spread("ribs_even",ribs[0::2])
    # The collar flares wider than the belly and carries a string of beads.
    flat = 0.52
    groups["knobs"] = knobs
    groups["collar"] = turned(((62,28),(72,49),(77,56),(81,56),(85,50)),BRONZE,16,depth=flat)
    beads = [(k-6)*pi/12.6 for k in range(13)]
    groups["beads"] = [b for k,turn in enumerate(beads) for b in
                       bead(sin(turn)*56,flat*cos(turn)*56+1,75.5,4.8 if k%2 else 6)]
    # Two tall cowls stand on the collar, hollow and dark, with ribbed fronts.
    cowl = ((5,82),(47,82),(57,104),(54,128),(42,146),(22,150),(7,134))
    groups["cowls"] = pair(cowl,-14,8,BODY,bevel=0.94)
    groups["cowls"].append(block(((-9,80),(9,80),(12,146),(-12,146)),-12,2,BODY,bevel=0.94))
    slats = []
    for k in range(6):
        r = 13+k*7.2
        slats += pair(((r-1.5,88+abs(k-2)*1.5),(r+1.5,88+abs(k-2)*1.5),(r+1.2,136-abs(k-2)*5),(r-1.2,136-abs(k-2)*5)),7,11,BRONZE,bevel=0.7)
    groups["knobs"] += slats
    # Rims run up the outer edges; tusks fall from the shoulders, hug the
    # middle and sweep out along the collar to a point.
    rim = curve([(49,9,83),(58,9,104),(55,9,128),(43,9,146),(27,9,152)],[3.0,3.8,4.0,3.6,2.4],sides=6)
    spread("rims",rim)
    tusk = curve([(33,13,153),(23,15,143),(14,17,128),(10,19,112),(13,21,98),(23,23,89),(37,20,86),(52,13,90)],
                 [5.0,6.6,6.8,6.2,5.4,4.4,3.0,0.7])
    spread("tusks",tusk)
    # The skull: cranium, heavy brow, hollow eyes, cheekbones and long teeth.
    base = 142
    groups["beads"] += turned(((base,11),(base+8,17),(base+20,20),(base+32,17),(base+42,7)),BRONZE,10,f=2,depth=0.9)
    groups["belly"] += pair(((4,base+12),(13,base+14),(15,base+21),(4,base+20)),10,20.5,BODY)
    mask = [block(((-18,base+22),(18,base+22),(22,base+30),(0,base+37),(-22,base+30)),8,26,BRONZE,bevel=0.80),
            block(((-3.6,base+5),(3.6,base+5),(2.6,base+23),(-2.6,base+23)),10,26,BRONZE,bevel=0.80),
            *pair(((5,base+3),(14,base+6),(19,base+14),(13,base+13),(4,base+11)),9,24,BRONZE,bevel=0.80),
            block(((-11,base-5),(11,base-5),(14,base+4),(-14,base+4)),7,21,BRONZE,bevel=0.86)]
    for k in range(6):
        r = (k-2.5)*4
        long = 11 if k in (0,5) else 7
        mask.append(block(((r-0.6,base-4-long),(r+0.6,base-4-long),(r+1.8,base-3),(r-1.8,base-3)),16,22,STONE,bevel=0.75))
    groups["mask"] = mask
    groups["collar"] += [block(((r-3,base+34-abs(r)*0.4),(r+3,base+34-abs(r)*0.4),(r*1.15+0.5,base+49-abs(r)*0.7),
                                (r*1.15-0.5,base+49-abs(r)*0.7)),5,12,BRONZE,bevel=0.7) for r in (-15,-7.5,0,7.5,15)]
    # Thick horns stand beside the head and curl over at blunt tips.
    spread("horns",curve([(25,2,148),(36,2,154),(42,3,167),(42,4,182),(38,5,194),(31,6,201),(26,7,205),(24,8,210)],
                         [7.0,7.8,7.4,6.6,5.8,4.8,4.0,2.2]))
    # Leaning pylons hold the figure in the notch of the wall.
    groups["pylons"] = pair(((62,30),(86,30),(98,150),(87,176),(74,156)),-34,-4,STONE,bevel=0.90,place=stand)
    groups["knobs"] += pair(((42,44),(63,32),(63,78),(52,78)),-30,-2,STONE,bevel=0.90,place=stand)
    groups.update(regalia())
    return groups


def light(name):
    """Fill for a group: the key is its name without the model's number."""
    level,color = GLOW.get(name.rstrip("01"),SHEEN)
    return {"_minlight":str(level),"_minlight_color":color}
