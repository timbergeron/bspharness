"""Fourth-pass details measured against the nine Quake Champions gallery views.

Each builder answers one recurring motif: the mineral waterline, fieldstone
behind fallen facing, item seals, leaf litter, hanging moss, ledge studs,
worn stair lips and the blind doors above the armor pool. Nothing here
collides, and every piece is surveyed so it cannot cross a route or float.
"""

from itertools import combinations
from math import cos, floor, hypot, pi, sin
from random import Random

from bspharness import Material, box
from bspharness.geometry import Brush, Face, dot, normalize, vector
from bspharness.kits import prism
from maps.awoken.geometry import STONE, Solids
from maps.awoken.polish import FLIGHTS
from maps.awoken.weather import blades

TRIM = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
BRONZE = Material("aw_metal",repeat=(128,128),projection="axial_wrap")

WATER = -728
# (axis, wall, sign, u, z): centers where facing has come away. No two share
# a corner, and each needs unbroken masonry behind the entire patch.
FALLEN = (
    (0,2016,-1,1571,-650),(0,2016,-1,1698,-652),    # between the lantern grilles
    (1,896,1,1290,-654),(0,1056,-1,1140,-440),
)


def fallen_facing(survey, stats):
    """Rubble core behind lost facing: one flush, masked card for each patch.

    The outline, its shadow and the moss over it are all painted by
    masonry.fieldstone, so there is no raised rim. Placed before the ashlar:
    raised blocks stop at the break and overlap only its mossy margin.
    """
    pieces = []
    for axis,wall,sign,cu,cz in FALLEN:
        # Nudge a patch along its wall, or shrink it, rather than let it float.
        fits = ((size,cu+du,cz+dz) for size in (128,112,96) for dz in (0,8,-8,16)
                for du in (0,8,-8,16,-16,24,-24,32,-32)
                if survey.backed(axis,wall,sign,cu+du-size*0.47,cu+du+size*0.47,
                                 cz+dz-size*0.41,cz+dz+size*0.37)
                # Frames and blocks may overlap the mossy margin, not the stones.
                and survey.free(*survey.bounds(axis,wall,sign,cu+du-size*0.39,cu+du+size*0.39,
                                               cz+dz-size*0.33,cz+dz+size*0.33,0.06,3)))
        size,u,z = next(fits,(0,0,0))
        if not size:
            continue
        half = stats["fieldstone_patches"]%2
        normal = (sign,0,0) if axis==0 else (0,sign,0)
        along = (-normal[1],normal[0],0)
        def at(s):
            q = [0,0,z+size/2]
            q[axis],q[1-axis] = wall+0.5*sign,u
            return tuple(c+t*s for c,t in zip(q,along))
        art = Material("{aw_rubble",repeat=(2*size,size),anchor=at(-size/2-half*size),projection="surface")
        pieces.append(_plank(art,at(-size/2),along,(0,0,1),size,size,normal))
        survey.claim(axis,wall,sign,u-size*0.40,u+size*0.40,z-size*0.35,z+size*0.33,3)
        stats["fieldstone_patches"] += 1
    return pieces


def _plank(texture, corner, along, up, width, height, normal, thickness=0.4, anchor=None):
    """A thin one-sided card: corner is its upper left as seen from the front."""
    a,b = normalize(along),normalize(up)
    p = [corner,tuple(corner[i]+a[i]*width for i in range(3))]
    p += [tuple(q[i]-b[i]*height for i in range(3)) for q in (p[1],p[0])]
    back = [tuple(q[i]-normal[i]*thickness for i in range(3)) for q in p]
    centre = tuple(sum(q[i] for q in p+back)/8 for i in range(3))
    art = texture if isinstance(texture,Material) else Material(
        texture,repeat=(width,height),anchor=anchor or corner,projection="surface")
    faces = [Face(tuple(p[:3]),art),Face(tuple(back[:3]),"skip")]
    faces += [Face((p[i],p[(i+1)%4],back[(i+1)%4]),"skip") for i in range(4)]
    return Brush(faces,centre)


def waterline(survey, solids, water, stats):
    """A pale crust along every exposed wall that stands in the canals."""
    pieces,covered = [],{}
    for brush in solids:
        for face in brush.faces:
            n = normalize(face.normal)
            if abs(n[2])>0.001 or face.texture not in STONE:
                continue
            verts = brush.face_vertices(face)
            if len(verts)<3 or min(p[2] for p in verts)>WATER or max(p[2] for p in verts)<WATER+12:
                continue
            t = (-n[1],n[0],0)
            cuts = []
            # Corners come unordered; over a convex face every pair is safe.
            for p,q in combinations(verts,2):
                if (p[2]-WATER-1)*(q[2]-WATER-1)<0:
                    k = (WATER+1-p[2])/(q[2]-p[2])
                    cuts.append(dot(t,tuple(a+(b-a)*k for a,b in zip(p,q))))
            if len(cuts)<2:
                continue
            low,high,d = min(cuts),max(cuts),dot(n,verts[0])
            def at(s, out, z):
                return (n[0]*(d+out)+t[0]*s,n[1]*(d+out)+t[1]*s,z)
            count = max(1,round((high-low)/8))
            step,start = (high-low)/count,None
            for i in range(count+1):
                s = low+(i+0.5)*step
                wet = i<count and water.occupied(at(s,3,WATER-3)) and not any(
                    survey.solid.occupied(at(s,3,z)) for z in (WATER+2,WATER+14))
                if wet and start is None:
                    start = low+i*step
                if wet or start is None:
                    continue
                stop,(a,start) = low+i*step,(start,None)
                # Source blocks overlap at some corners; one crust is enough.
                key = (round(n[0],3),round(n[1],3),round(d,1))
                for b,c in covered.get(key,()):
                    if a<c and b<stop:
                        a,stop = (c,stop) if b<=a else (a,b)
                if stop-a<8:
                    continue
                covered.setdefault(key,[]).append((a,stop))
                roof = min(WATER+36,max(p[2] for p in verts))
                # World-anchored along the wall, so abutting faces run on.
                art = Material("{aw_lime",repeat=(128,40),anchor=at(floor(a/128)*128,0.7,WATER+36),projection="surface")
                shape = [at(a,0.7,0)[:2],at(stop,0.7,0)[:2],at(stop,-0.5,0)[:2],at(a,-0.5,0)[:2]]
                strip = prism(shape,WATER-4,roof,2,"skip")
                strip.faces = tuple(Face(f.points,art) if dot(normalize(f.normal),n)>0.999 else f for f in strip.faces)
                pieces.append(strip)
                stats["waterline_crust"] += 1
    return pieces


def flat(survey, x, y, z, radius, rings=(0.5,1)):
    """Level support everywhere under a disc, with nothing standing on it."""
    points = [(x,y)]+[(x+radius*q*cos(k*pi/6),y+radius*q*sin(k*pi/6)) for q in rings for k in range(12)]
    return all(survey.solid.occupied((a,b,z-1)) and not survey.solid.occupied((a,b,z+1.5)) and
               not survey.world.occupied((a,b,z+1.5)) for a,b in points)


def seals(arena, survey, stats):
    """Carved bronze discs under the weapons, armor, mega health and quad."""
    pieces,places = [],[]
    wanted = {"weapon_rocketlauncher","weapon_lightning","weapon_grenadelauncher","weapon_supernailgun",
              "item_armor1","item_armor2","item_armorInv","item_artifact_super_damage"}
    for keys,_ in arena.entities:
        name = keys["classname"]
        mega = name=="item_health" and keys.get("spawnflags")=="2"
        if name not in wanted and not mega:
            continue
        x,y,z = map(float,keys["origin"].split())
        if mega:
            x,y = x+16,y+16
        level = survey.drop(x,y,z+8)
        if level is None or level<-700:
            continue                            # the canal hides its floor
        radius = next((r for r in (34,30,26,22,18) if flat(survey,x,y,level,r+5)),None)
        if radius is None:
            stats["seals_omitted"] += 1
            continue
        def ring(r):
            return [(x+r*cos((k+0.5)*pi/12),y+r*sin((k+0.5)*pi/12)) for k in range(24)]
        inset = radius-1
        art = Material("aw_seal",repeat=(2*inset,2*inset),anchor=(x-inset,y+inset,level))
        pieces.append(prism(ring(radius),level-0.5,level+0.5,2,BRONZE))
        pieces.append(prism(ring(inset),level+0.5,level+1.5,2,BRONZE,top=art))
        pieces += blades(x,y,radius,level)
        places.append((x,y,radius+5))
        stats["item_seals"] += 1
    return pieces,places


def leaves(survey, places, stats, limit=26):
    """Drifts of fallen leaves, where wind would leave them: beside walls."""
    rng = Random(8123)
    spots = [(1300,2110,-540),(1560,2080,-540),(1500,1990,-540),(1230,830,-560),(1380,660,-560),(1500,850,-560),
             (980,660,-560),(700,850,-560),(1700,620,-560),(2380,1560,-560),(2300,1800,-560),(2540,1500,-560),
             (2120,1900,-560),(2480,1720,-560),(420,1200,-500),(560,1500,-500),(400,1760,-500),(560,1000,-520),
             (2000,900,-520),(2180,960,-520),(2480,1010,-520),(1290,1400,-420),(1220,1290,-420),(1640,1420,-420),
             (1900,1560,-420),(1960,1450,-420),(900,1400,-420),(1000,1560,-420),(2420,800,-520),(1000,2060,-520)]
    pieces,placed = [],[]
    for gx,gy,gz in spots:
        best = None
        for _ in range(60):
            x,y = gx+rng.uniform(-70,70),gy+rng.uniform(-70,70)
            size = rng.uniform(76,128)
            level = survey.drop(x,y,gz)
            if level is None or level>gz-4 or level<-700 or not flat(survey,x,y,level,size*0.36):
                continue
            if any(hypot(x-a,y-b)<size*0.4+r+14 for a,b,r in places) or any(hypot(x-a,y-b)<96 for a,b in placed):
                continue
            wall = min((d for d in range(12,97,12) for k in range(8)
                        if survey.solid.occupied((x+d*cos(k*pi/4),y+d*sin(k*pi/4),level+10))),default=120)
            if best is None or wall<best[0]:
                best = (wall,x,y,level,size)
        if best is None or len(placed)>=limit:
            continue
        _,x,y,level,size = best
        turn = rng.uniform(0,2*pi)
        a,b = (cos(turn),sin(turn),0),(-sin(turn),cos(turn),0)
        lift = level+0.45+len(placed)%4*0.1
        corner = tuple((x,y,lift)[i]-a[i]*size/2+b[i]*size/2 for i in range(3))
        # A rotated floor decal needs its own axes: Face takes them directly.
        ends = [(x+a[0]*p*size/2+b[0]*q*size/2,y+a[1]*p*size/2+b[1]*q*size/2) for p,q in ((-1,-1),(1,-1),(1,1),(-1,1))]
        card = prism(ends,level-0.3,lift,2,"skip")
        scale = size/128
        down = tuple(-q for q in b)
        card.faces = tuple(Face(f.points,"{aw_litter",scale,-dot(a,corner)/scale,-dot(down,corner)/scale,a,down,scale)
                           if normalize(f.normal)[2]>0.99 else f for f in card.faces)
        pieces.append(card)
        placed.append((x,y))
        stats["leaf_drifts"] += 1
    return pieces


def beards(survey, stats):
    """Moss that trails from wet beams and the lips of the bridges."""
    rng = Random(4409)
    pieces = []
    rows = [(x,y,-630,0) for y in (1540.5,1563.5,1732.5,1755.5) for x in (1756,1812,1876,1944)]
    rows += [(x,1243.5,-560,0) for x in (1332,1398,1470,1560)]
    rows += [(515.5,y,-380,pi/2) for y in (1432,1590,1764)]
    rows += [(x,1413,-370,0) for x in (1400,1500)]+[(x,1531,-370,0) for x in (1420,1512)]
    for x,y,z,yaw in rows:
        # Neighbors never touch: overlapping cards in one plane would flicker.
        x,y = (x+rng.uniform(-5,5),y) if not yaw else (x,y+rng.uniform(-14,14))
        width,height = rng.uniform(34,44),rng.uniform(26,44)
        if rng.random()<0.12:
            continue
        a = (cos(yaw),sin(yaw),0)
        n = (a[1],-a[0],0)
        # Highest free point directly over the strand's middle.
        top = survey.rise(x,y,z,limit=z+100)
        if top>=z+99 or not all(survey.solid.occupied((x+a[0]*q*width/2,y+a[1]*q*width/2,top+1.5)) or
                                 survey.world.occupied((x+a[0]*q*width/2,y+a[1]*q*width/2,top+1.5)) for q in (-0.8,0,0.8)):
            stats["moss_omitted"] += 1
            continue
        for side in (1,-1):
            along = tuple(q*side for q in a)
            normal = tuple(q*side for q in n)
            corner = (x-along[0]*width/2+normal[0]*0.3,y-along[1]*width/2+normal[1]*0.3,top+0.5)
            pieces.append(_plank("{aw_beard",corner,along,(0,0,1),width,height,normal,0.25))
        stats["moss_beards"] += 1
    return pieces


def broadleaves(survey, stats):
    """Split-leaf plants rooted in the corners the gallery shows overgrown."""
    from maps.awoken.ruins import plant        # ruins.py imports this module
    rng = Random(3907)
    pieces = []
    for gx,gy,gz in ((2560,1700,-560),(2130,2040,-560),(1220,2150,-540),(2630,1370,-560),(330,980,-500),(330,1900,-500),
                     (1720,640,-560),(640,640,-560),(2570,860,-520),(1880,1700,-420),(1210,700,-560),(2030,1370,-560)):
        for d in range(0,120,10):
            spot = None
            for k in range(8 if d else 1):
                x,y = gx+d*cos(k*pi/4),gy+d*sin(k*pi/4)
                level = survey.drop(x,y,gz)
                if level is None or level>gz-4 or level<-700 or not flat(survey,x,y,level,8,(1,)):
                    continue
                if not survey.free((x-13,y-13,level+0.5),(x+13,y+13,level+40)):
                    continue
                if any(survey.solid.occupied((x+26*cos(j*pi/4),y+26*sin(j*pi/4),level+16)) for j in range(8)):
                    spot = (x,y,level)
                    break
            if spot:
                break
        else:
            continue
        x,y,level = spot
        pieces.append(plant((x,y,level-1.2),rng.uniform(34,44),(0,0),"{aw_leaf",(64,64),1,rng))
        stats["broadleaf_plants"] += 1
    return pieces


def studs(survey, stats, limit=64):
    """Square keyed blocks spaced along the fascia of a walkable ledge."""
    from maps.awoken.ruins import frustum      # ruins.py imports this module
    pieces = []
    for (axis,wall,sign),spans in survey.planes.items():
        for top in sorted({round(r[3]) for r in spans}):
            if not -600<=top<=-440:
                continue
            for u0,u1 in list(survey.runs(axis,wall,sign,top-26,top-4,5)):
                if u1-u0<88 or survey.zone(axis,wall,sign,(u0+u1)/2,top-15) in (None,"passage"):
                    continue
                def at(u, out, z):
                    return (wall+out*sign,u,z) if axis==0 else (u,wall+out*sign,z)
                middle = (u0+u1)/2
                # Only a real ledge: floor behind the edge and air above it.
                if survey.solid.occupied(at(middle,-10,top+6)) or not survey.solid.occupied(at(middle,-10,top-3)):
                    continue
                count = min(9,int((u1-u0-30)//46)+1)
                if stats["ledge_studs"]+count>limit:
                    continue
                for i in range(count):
                    u = middle+(i-(count-1)/2)*46
                    # Bevelled, with dark flanks: square sides caught the sun
                    # and made each block look like a tile adrift of the wall.
                    anchor = [0,0,top-7]
                    anchor[1-axis] = u-8
                    face = Material("aw_plaque",repeat=(16,16),anchor=tuple(anchor))
                    block = frustum(axis,wall,sign,(u-11,top-26,u+11,top-4),(u-8,top-23,u+8,top-7),-0.5,4,TRIM)
                    block.faces = tuple(Face(f.points,face) if n==1 else f for n,f in enumerate(block.faces))
                    pieces.append(block)
                    survey.claim(axis,wall,sign,u-11,u+11,top-26,top-4,5)
                    stats["ledge_studs"] += 1
    return pieces


def stair_lips(survey, stats):
    """Rounded, overhanging treads on the flights that players walk."""
    pieces = []
    for _,(x,y),(dx,dy),(right,left),base,rise,run,count in FLIGHTS:
        for k in range(count):
            top = base+rise*(k+1)
            def at(along, across, z):
                return (x+dx*(run*k+along)-dy*across,y+dy*(run*k+along)+dx*across,z)
            # Draw a lip only along the open part of this riser.
            steps = max(1,round((left-right)/16))
            start = None
            for i in range(steps+1):
                q = right+(left-right)*(i+0.5)/steps
                clear = (i<steps and survey.solid.occupied(at(4,q,top-3)) and not survey.solid.occupied(at(4,q,top+4))
                         and not survey.solid.occupied(at(-4,q,top-3)))
                if clear and start is None:
                    start = right+(left-right)*i/steps
                if clear or start is None:
                    continue
                a,b,start = start+0.5,right+(left-right)*i/steps-0.5,None
                if b-a<12:
                    continue
                profile = ((3,-6),(-0.8,-6),(-2.4,-4.6),(-2.4,-2.2),(-0.9,-0.5),(3,-0.5))
                ends = [[at(d,q,top+h) for d,h in profile] for q in (a,b)]
                centre = tuple(sum(p[i] for e in ends for p in e)/12 for i in range(3))
                faces = [Face(tuple(e[:3]),TRIM) for e in ends]
                faces += [Face((ends[0][i],ends[0][(i+1)%6],ends[1][i]),TRIM) for i in range(6)]
                pieces.append(Brush(faces,centre))
                stats["stair_lips"] += 1
    return pieces


def blind_door(axis, wall, sign, u, bottom, stats, width=100, height=150, recess=30):
    """A sealed, angular doorway carved against the face of a solid block."""
    pieces = []
    def solid(outline, near, far, texture):
        low,high = sorted((wall+near*sign,wall+far*sign))
        return prism([(u+a,bottom+b) for a,b in outline],low,high,axis,texture)
    def outline(d):
        w,h = width/2,height
        return [(-w-d,0),(-w-d,h*0.56),(-w*0.46-d*0.55,h+d),(w*0.46+d*0.55,h+d),(w+d,h*0.56),(w+d,0)]
    # The slab behind the door also closes the grooves cut into the block.
    pieces.append(solid(outline(14),-recess,1,TRIM))
    for inner,outer,depth,finish in ((0,4,3.5,BRONZE),(4,16,8,TRIM),(16,19,4,BRONZE)):
        a,b = outline(inner),outline(outer)
        pieces += [solid((a[i],a[i+1],b[i+1],b[i]),-1,depth,finish) for i in range(5)]
    for q in (-33,-13,9,29):
        pieces.append(solid(((q,6),(q,height*(0.62 if abs(q)>20 else 0.84)),(q+4,height*(0.62 if abs(q)>20 else 0.84)),(q+4,6)),0,2.4,TRIM))
    side = (("west","east"),("south","north"))[axis][sign>0]
    def badge(cu, cz, half, depth, name):
        low,high = sorted((wall,wall+depth*sign))
        z0,z1 = bottom+cz-half,bottom+cz+half
        anchor = [0,0,z1]
        anchor[1-axis] = u+cu-half
        bounds = (low,u+cu-half,z0,high,u+cu+half,z1) if axis==0 else (u+cu-half,low,z0,u+cu+half,high,z1)
        return box(*bounds,texture=BRONZE,**{side:Material(name,repeat=(2*half,2*half),anchor=tuple(anchor))})
    pieces += [badge(0,height*0.44,11,4,"aw_plaque"),badge(0,height+9,7,9.5,"aw_plaque")]
    pieces += [badge(q*(width/2+10),height*0.36,6,9.5,"aw_plaque") for q in (-1,1)]
    stats["blind_doors"] += 1
    return pieces


def finish(arena, survey, solids, stats):
    """Returns named brush groups for ruins.py to batch into small models."""
    water = Solids([b for b in [*arena.details,*(b for _,bs in arena.entities for b in bs)]
                    if any(f.texture=="*aw_water" for f in b.faces)])
    discs,places = seals(arena,survey,stats)
    stone = discs+studs(survey,stats)
    stone += blind_door(1,928,1,448,-544,stats)
    masked = waterline(survey,solids,water,stats)+leaves(survey,places,stats)
    return stone,stair_lips(survey,stats),masked,beards(survey,stats),broadleaves(survey,stats)
