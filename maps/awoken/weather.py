"""Detail pass: what a thousand wet seasons did to the masonry.

Pillow-edged megaliths, broken wall ends, carved medallions, ribbed passages,
pierced finials, root runners and turf. BSP2 leaves room to model these rather
than paint them. All of it is nonsolid dressing over the recovered shell, so
routes, jumps and hulls stay exactly as they were.
"""

from math import cos, hypot, pi, sin
from random import Random

from bspharness import Material, box
from bspharness.geometry import Brush, Face, cross, normalize
from bspharness.kits import prism
from maps.awoken.geometry import plane

TRIM = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
BRONZE = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
WORN = Material("aw_worn",repeat=(128,128),projection="axial_wrap")
MOSSY = Material("aw_mossy",repeat=(128,128),projection="axial_wrap")


def pillow(axis, wall, sign, rect, depth, choice, texture=WORN, cap=MOSSY):
    """One rounded megalith: clipped corners, swelling face, moss on top.

    choice in 0..1 varies the crown so that no two stones look machined.
    """
    u0,z0,u1,z1 = rect
    small = min(u1-u0,z1-z0)
    cut = min(4.5,small*(0.07+0.07*choice))
    skew = (choice-0.5)*3
    def ring(inset, d, shift=0):
        a,b,c,e = u0+inset+shift,z0+inset,u1-inset+shift,z1-inset
        outline = ((a+cut,b),(c-cut,b),(c,b+cut),(c,e-cut),(c-cut,e),(a+cut,e),(a,e-cut),(a,b+cut))
        return [(wall+d*sign,u,z) if axis==0 else (u,wall+d*sign,z) for u,z in outline]
    edge = min(6.5,small*0.20)
    stages = [ring(0,-0.5),ring(edge*0.10,depth*0.50),ring(edge*0.42,depth*0.84),ring(edge,depth,skew*0.4)]
    pieces = []
    for back,front in zip(stages,stages[1:]):
        center = tuple(sum(p[i] for p in back+front)/16 for i in range(3))
        faces = [Face(tuple(back[:3]),texture),Face(tuple(front[:3]),texture)]
        # Edge 4 is the top; the shoulders beside it catch moss on old stones.
        damp = {4} | ({3,5} if choice>0.45 else set())
        faces += [Face((back[i],back[(i+1)%8],front[(i+1)%8]),cap if i in damp else texture) for i in range(8)]
        pieces.append(Brush(faces,center))
    return pieces


def boulder(low, high, ease, texture=WORN, cap=MOSSY):
    """A free-standing block with every edge and corner worn round."""
    middle = tuple((a+b)/2 for a,b in zip(low,high))
    faces = []
    for i in range(3):
        for s in (-1,1):
            n = tuple(s if k==i else 0 for k in range(3))
            p = tuple((high if s>0 else low)[k] if k==i else middle[k] for k in range(3))
            faces.append(plane(n,p,cap if n[2]>0 else texture))
    for i in range(3):
        for j in range(i+1,3):
            for s in (-1,1):
                for t in (-1,1):
                    n = [0,0,0]
                    n[i],n[j] = s,t
                    p = list(middle)
                    p[i] = high[i]-ease if s>0 else low[i]+ease
                    p[j] = high[j] if t>0 else low[j]
                    faces.append(plane(normalize(n),tuple(p),cap if n[2]>0 else texture))
    for s in (-1,1):
        for t in (-1,1):
            for w in (-1,1):
                corner = tuple(high[k] if q>0 else low[k] for k,q in enumerate((s,t,w)))
                p = tuple(corner[k]-q*ease*0.72 for k,q in enumerate((s,t,w)))
                faces.append(plane(normalize((s,t,w)),p,cap if w>0 else texture))
    return Brush.from_planes(faces)


# Broken wall ends stand inside these volumes (the jungle has loose blocks too).
# Each is (low, high, axis along which the wall runs).
RAGGED = (((500,600,-600),(1360,700,-300),0),((500,1240,-600),(560,1360,-400),1),((500,1840,-560),(700,1930,-270),0),
          ((1380,2160,-620),(1650,2220,-270),0),((2000,2070,-620),(2160,2120,-300),0),((2610,1460,-620),(2670,1610,-300),1),
          ((1620,1690,-590),(1670,1830,-520),1))


CLEAR = 0.5


def ragged_ends(survey, solids, stats):
    """Wrap each stepped block of a broken wall in its own rounded slab."""
    pieces = []
    o = survey.solid.occupied
    for brush in solids:
        low = [min(p[i] for p in brush.vertices) for i in range(3)]
        high = [max(p[i] for p in brush.vertices) for i in range(3)]
        size = [b-a for a,b in zip(low,high)]
        if not (14<=min(size[:2]) and max(size[:2])<=200 and 24<=size[2]<=40 and
                all(f.texture in ("aw_trim","aw_stone") for f in brush.faces)):
            continue
        run = next((r for a,b,r in RAGGED if all(a[i]<=low[i] and high[i]<=b[i] for i in range(3))),None)
        if run is None or not 30<=size[1-run]<=34:
            continue
        middle = [(a+b)/2 for a,b in zip(low,high)]
        def beyond(s, d):
            p = list(middle)
            p[run] = (high[run] if s>0 else low[run])+s*d
            return o(tuple(p))
        ends = [s for s in (-1,1) if not beyond(s,3)]
        if not ends:
            continue
        rng = Random(round(low[0]*7+low[1]*13+low[2]*3))
        a,b = list(low),list(high)
        # Sizes keep to half units. Planes of two slabs a tenth apart leave a
        # sliver that qbsp drops, and daylight shows through the crack.
        swell = rng.choice((4.5,5,5.5,6))
        for s in (-1,1):
            # Loose ends stop at uneven lengths; the others meet their neighbor.
            grow = rng.randint(round(2*swell)+1,28)/2 if s in ends else 0.5
            if grow>0 and beyond(s,grow+6):
                grow = swell
            if s>0:
                b[run] += grow
            else:
                a[run] -= grow
        a[1-run] -= swell
        b[1-run] += swell
        # Top and bottom must clear the block inside. On the same plane the two
        # stones flicker through each other wherever a ledge is exposed.
        a[2] -= CLEAR
        b[2] += CLEAR
        # The groove between two courses is cut by the bevels alone; it can
        # never be deeper than the swell, or the flat block inside would show.
        pieces.append(boulder(a,b,swell-0.5))
        survey.taken.append((tuple(a),tuple(b)))
        stats["ragged_slabs"] += 1
    return pieces


# Joins between the crazy paving and the square slabs, each on one floor:
# (axis the join runs along, its fixed coordinate, from, to, floor).
JOINS = ((0,1856,2136,2496,-608),(1,2144,1776,1848,-608),(1,2016,1882,2022,-608))


def thresholds(stats, half=8):
    """Dressed border stones where one paving pattern meets another.

    Two layouts can never line up along a straight cut, so a course of long
    slabs finishes both, as a mason would. Each stands an inch proud.
    """
    from maps.awoken.ruins import prism
    pieces = []
    for number,(axis,line,low,high,floor) in enumerate(JOINS):
        rng = Random(910+number)
        count = max(1,round((high-low)/46))
        cuts = [low]+[low+(high-low)*(i+rng.uniform(-0.2,0.2))/count for i in range(1,count)]+[high]
        for a,b in zip(cuts,cuts[1:]):
            top,wide = floor+rng.uniform(0.9,1.3),half+rng.uniform(-0.6,0.6)
            profile = ((line-wide,floor-0.5),(line+wide,floor-0.5),(line+wide,top-0.7),
                       (line+wide-0.9,top),(line-wide+0.9,top),(line-wide,top-0.7))
            pieces.append(prism(profile,a+0.35,b-0.35,axis,WORN if rng.random()<0.35 else TRIM))
        stats["threshold_courses"] += 1
    return pieces


def medallions(survey, stats, limit=9):
    """Great square carvings centered in the widest empty bays."""
    from maps.awoken.ruins import slab
    pieces,placed,found = [],[],[]
    zones = {"mega":(-430,-452),"west":(-420,-446),"court":(-430,-452),"rocket":(-420,-400),"east":(-400,-420),"banana":(-400,-420)}
    for key in survey.planes:
        axis,wall,sign = key
        for half in (56,48,40):
            for z in sorted({z for pair in zones.values() for z in pair}):
                for u0,u1 in list(survey.runs(*key,z-half-10,z+half+10,12)):
                    if u1-u0<2*half+24:
                        continue
                    count = max(1,int((u1-u0)//340))
                    for i in range(count):
                        u = u0+(u1-u0)*(i+0.5)/count
                        name = survey.zone(axis,wall,sign,u,z)
                        if name in zones and z in zones[name]:
                            found.append((-half,z!=zones[name][0],-(u1-u0),key,u,z,name))
    for negative,_,_,key,u,z,name in sorted(found):
        axis,wall,sign = key
        half = -negative
        spot = (wall,u) if axis==0 else (u,wall)
        if len(placed)>=limit or any(hypot(spot[0]-a,spot[1]-b)<230 for a,b in placed):
            continue
        if not survey.open(*key,u-half-9,u+half+9,z-half-9,z+half+9,12):
            continue
        s = lambda *a,**k: slab(axis,wall,sign,*a,**k)
        anchor = [0,0,z+half]
        anchor[1-axis] = u-half
        pieces.append(s(u-half,u+half,z-half,z+half,3.4,BRONZE,Material("aw_medallion",repeat=(2*half,2*half),anchor=tuple(anchor))))
        for lo,hi in ((-half-8,-half),(half,half+8)):
            pieces.append(s(u+lo,u+hi,z-half,z+half,7.5))
        pieces += [s(u-half-9,u+half+9,z-half-9,z-half,9),s(u-half-9,u+half+9,z+half,z+half+8,9)]
        survey.claim(*key,u-half-9,u+half+9,z-half-9,z+half+9,10)
        placed.append(spot)
        stats["medallions"] += 1
    return pieces


# Axis, center, consecutive rib planes.
PASSAGES = ((0,768,(1009,989,969)),(1,2496,(1385,1413,1441,1465)))


def arch_inlays(axis, center, at, direction):
    """Stone and bronze returns around each outer arch. Work from the spring
    point up, leaving the center clear even at the lowest visible bead."""
    def piece(points,back,front,material):
        lo,hi=sorted((at+direction*back,at+direction*front))
        return prism([(center+u,z) for u,z in points],lo,hi,axis,material)
    parts = []
    for side in (-1,1):
        def wing(shape,back,front,texture):
            return piece([(side*u,z) for u,z in shape],back,front,texture)
        # Staggered vertical channels, a stone impost and a lighter inner
        # chamfer following the diagonal of the original support.
        parts += [wing(((82.5,-584),(90,-584),(90,-482),(82.5,-482)),4,9,WORN),
                  wing(((91,-584),(95,-584),(95,-482),(91,-482)),4,8,BRONZE),
                  wing(((81,-480),(97,-480),(97,-466),(81,-466)),5,11,WORN),
                  wing(((84,-466),(92,-466),(53,-422),(46,-422)),4,9,WORN),
                  wing(((83,-465),(85,-465),(48,-424),(46,-424)),8,10,BRONZE),
                  wing(((13,-427),(44,-427),(49,-420),(13,-420)),4,8,WORN)]
    parts.append(piece(((-13,-414),(-9,-435),(9,-435),(13,-414)),3,12,TRIM))
    parts.append(piece(((0,-433),(7,-424),(0,-416),(-7,-424)),11,14,BRONZE))
    return parts


def ribs(stats):
    """Successive stone frames inside the two gate chambers.

    They hug walls that players cannot touch with the camera: ten units of
    post against a hull of sixteen, with braces only above jump height.
    """
    pieces = []
    for axis,center,places in PASSAGES:
        for at in places:
            def bar(outline, texture=TRIM, half=5):
                return prism([(center+u,z) for u,z in outline],at-half,at+half,axis,texture)
            for q in (-1,1):
                pieces += [bar(((q*97,-609),(q*97,-470),(q*84,-470),(q*84,-609))),
                           bar(((q*97,-609),(q*97,-590),(q*81,-590),(q*81,-609)),half=7),
                           bar(((q*97,-470),(q*97,-415),(q*52,-415),(q*44,-426),(q*84,-470))),
                           bar(((q*85,-474),(q*85,-466),(q*81,-466),(q*81,-474)),BRONZE,6)]
            pieces.append(bar(((-54,-415),(-46,-428),(46,-428),(54,-415))))
            stats["passage_ribs"] += 1
    return pieces


def finial(x, y, z, s=1.0):
    """A pierced stone head: daylight shows between its interlocking bars."""
    def block(a, b, c, d, e, f, texture=WORN, **faces):
        return box(x+a*s,y+b*s,z+c*s,x+d*s,y+e*s,z+f*s,texture=texture,**faces)
    pieces = [block(-15,-15,-2,15,15,7,TRIM),block(-9,-9,7,9,9,14,BRONZE),block(-13,-13,14,13,13,19,TRIM)]
    glyph = lambda low: Material("aw_cartouche",repeat=(14*s,56*s),anchor=low)
    pieces.append(block(-7,-7,19,7,7,47,WORN,
                        north=glyph((x-7*s,0,z+47*s)),south=glyph((x-7*s,0,z+47*s)),
                        east=glyph((0,y-7*s,z+47*s)),west=glyph((0,y-7*s,z+47*s))))
    for a in (-1,1):
        for b in (-1,1):
            u,v = sorted((a*9,a*15)),sorted((b*9,b*15))
            pieces.append(block(u[0],v[0],19,u[1],v[1],50 if a*b>0 else 55))
            u,v = sorted((a*13,a*18)),sorted((b*13,b*18))
            pieces.append(block(u[0],v[0],41,u[1],v[1],60 if a*b>0 else 64))
    for low,high in ((25,30),(37,42)):
        for q in (-1,1):
            a,b = sorted((q*10.5,q*14))
            # Alternate the bars so opposite faces interlock like joinery.
            if (low==25) == (q>0):
                pieces += [block(-9,a,low,9,b,high),block(a,-9,low,b,9,high)]
            else:
                pieces += [block(-9,a,low+2,-2,b,high+5),block(a,2,low+2,b,9,high+5)]
    pieces += [block(-11,-11,47,11,11,52),block(-5,-5,52,5,5,58)]
    return pieces


def supple(points, radius):
    """No joint folds tighter than the stem's own thickness allows."""
    steps = [tuple(b-a for a,b in zip(p,q)) for p,q in zip(points,points[1:])]
    if any(hypot(*s)<3*radius for s in steps):
        return False
    heads = [normalize(s) for s in steps]
    return all(sum(a*b for a,b in zip(p,q))>0.72 for p,q in zip(heads,heads[1:]))


def slender(path, radii, pieces):
    """No segment swells far beyond its own stem, as a badly mitred one does."""
    for a,b,r,piece in zip(path,path[1:],radii,pieces):
        d = normalize(tuple(q-p for p,q in zip(a,b)))
        for v in piece.vertices:
            w = tuple(q-p for p,q in zip(a,v))
            along = sum(p*q for p,q in zip(w,d))
            if hypot(*(p-along*q for p,q in zip(w,d)))>2.2*r+0.5:
                return False
    return True


def runners(survey, stats, limit=40):
    """Thin roots that found the wall top and came down every joint."""
    from maps.awoken.ruins import tube
    rng = Random(6151)
    groups = []
    o,w = survey.solid.occupied,survey.world.occupied
    for (axis,wall,sign),spans in survey.planes.items():
        first,last = min(r[0] for r in spans),max(r[2] for r in spans)
        u = first+rng.uniform(20,120)
        while u<last-16 and len(groups)<limit:
            spot,u = u,u+rng.uniform(86,210)
            if survey.zone(axis,wall,sign,spot,-330) in (None,"gallery","passage"):
                continue
            def at(s, d, z):
                return (wall+d*sign,s,z) if axis==0 else (s,wall+d*sign,z)
            if not o(at(spot,-3,-330)) or o(at(spot,8,-330)):
                continue
            top = -330
            while top<-60 and o(at(spot,-3,top+4)) and not o(at(spot,8,top+4)):
                top += 4
            floor = survey.drop(*at(spot,14,-330))
            if floor is None or top-floor<150:
                continue
            length = min(top-floor-34,rng.uniform(120,270))
            def drape(s, z):
                """Rest on whatever dresses the wall here: courses, frames."""
                if not (o(at(s,-2,z)) or z>top-3):
                    return None
                return next((d for d in (1.6,3.5,6,9,12,15) if not w(at(s,d,z)) and not w(at(s,d+1.4,z))),None)
            def strand(s, z, drop, radius, wander, steps, lean=0):
                path,phase = [],[rng.uniform(0,2*pi) for _ in range(3)]
                depths = []
                for i in range(steps+1):
                    t = i/steps
                    q = s+lean*t**0.7+wander*(sin(phase[0]+t*5.3)-sin(phase[0]))*0.6+wander*0.4*(sin(phase[1]+t*13)-sin(phase[1]))
                    h = z-drop*t
                    d = drape(q,h)
                    if d is None:
                        break
                    path.append((q,h))
                    depths.append(d)
                if len(path)<4:
                    return []
                # Stand off early so a strand bends over a ledge, not through it.
                soft = [max(depths[max(0,i-1):i+2]) for i in range(len(depths))]
                points = [at(q,d+0.35*radius,h) for (q,h),d in zip(path,soft)]
                return points if supple(points,radius) else []
            radius = rng.uniform(1.9,3.6)
            main = strand(spot,top+1,length,radius,rng.uniform(9,20),9)
            if not main:
                continue
            def limb(path, thick):
                n = len(path)-1
                # Three sides: the flat one lies against the masonry, unseen.
                radii = [thick*(1-0.78*i/n) for i in range(n+1)]
                pieces = tube(path,radii,sides=3,repeat=(20,64))
                return pieces if slender(path,radii,pieces) else []
            group = [limb(main,radius)]
            if not group[0]:
                stats["root_runners_rejected"] += 1
                continue
            for _ in range(rng.choice((2,2,3,3))):
                i = rng.randrange(1,max(2,len(main)-3))
                x = main[i]
                side = rng.choice((-1,1))
                branch = strand(x[1-axis],x[2],rng.uniform(46,130),radius*0.6,rng.uniform(4,10),5,side*rng.uniform(16,52))
                branch = limb(branch,radius*rng.uniform(0.42,0.62)) if branch else []
                if branch:
                    group.append(branch)
            groups.append(group)
            stats["root_runners"] += len(group)
    return groups


def turf(survey, solids, stats, limit=420):
    """Grass and moss along the foot of walls and curbs, in broken runs."""
    from maps.awoken.details import _plank
    rng = Random(8803)
    pieces = []
    o = survey.solid.occupied
    floors = sorted({round(max(p[2] for p in b.vertices)) for b in solids})
    # Curbs are cut from paving, so index every upright stone face, not just
    # the walls that Survey keeps for carved dressing.
    planes = {}
    for brush in solids:
        for face in brush.faces:
            n = normalize(face.normal)
            axis = 0 if abs(n[0])>0.99999 else 1 if abs(n[1])>0.99999 else None
            verts = brush.face_vertices(face) if axis is not None and face.texture in ("aw_stone","aw_trim","aw_pave","aw_metal") else ()
            if len(verts)>2:
                u,z = [p[1-axis] for p in verts],[p[2] for p in verts]
                planes.setdefault((axis,round(face.points[1][axis],3),1 if n[axis]>0 else -1),[]).append((min(u),min(z),max(u),max(z)))
    for (axis,wall,sign),spans in sorted(planes.items()):
        for z0 in floors:
            if not -700<z0<-400 or not any(r[1]<z0+12 and r[3]>z0+5 for r in spans):
                continue
            first,last = min(r[0] for r in spans),max(r[2] for r in spans)
            def at(u, d, z):
                return (wall+d*sign,u,z) if axis==0 else (u,wall+d*sign,z)
            w = survey.world.occupied
            def footing(u):
                """Distance from the wall to the first open paving, past any plinth."""
                if (survey.zone(axis,wall,sign,u,z0+20) is None or not o(at(u,-1,z0+5)) or not o(at(u,-1,z0+11))):
                    return None
                d = next((d for d in (0,3,6,9,12) if not w(at(u,d+0.6,z0+3)) and not w(at(u,d+4,z0+3))),None)
                if d is None or any(all(a<=x<=b for a,x,b in zip(lo,at(u,d+2,z0+3),hi)) for lo,hi in survey.taken):
                    return None
                return d if all(o(at(u,d+q,z0-1.5)) and not o(at(u,d+q,z0+2)) for q in (2,8)) else None
            u,start,here = first+2,None,None
            while u<=last:
                now = footing(u) if u<last-2 else None
                clear = now is not None and (start is None or now==here)
                if clear:
                    here = now
                if clear and start is None:
                    start = u
                if start is not None and (not clear or u-start>=96):
                    a,b,start = start,u-(0 if clear else 8),None
                    if b-a>=18 and rng.random()<0.78 and len(pieces)<limit:
                        tall = rng.uniform(12,19)
                        lean = 0.42
                        n = at(0,1,0)
                        n = tuple(q-r for q,r in zip(n,at(0,0,0)))          # off the wall
                        up = normalize(tuple(-lean*q for q in n[:2])+(1,))
                        front = normalize(tuple(q for q in n[:2])+(lean,))
                        along = cross(up,front)
                        forward = along[1-axis]>0
                        foot = here+lean*tall+0.6
                        top = at(a if forward else b,foot-lean*tall,z0-0.6+tall)
                        phase = rng.uniform(0,64)
                        art = Material("{aw_fringe",repeat=(4*tall,tall),projection="surface",
                                       anchor=tuple(q-phase*r for q,r in zip(top,along)))
                        pieces.append(_plank(art,top,along,up,b-a,tall*hypot(1,lean),front,0.3))
                        stats["turf_runs"] += 1
                u += 8
    return pieces


def blades(x, y, radius, level):
    """Hooked iron blades round a floor seal, as if it could still turn."""
    iron = Material("aw_iron",repeat=(128,128),projection="axial_wrap")
    pieces = []
    for k in range(9):
        a = k*2*pi/9+0.15
        def at(r, t):
            return (x+r*cos(a+t),y+r*sin(a+t))
        pieces.append(prism((at(radius-2.2,0),at(radius-0.6,0.10),at(radius+4.6,0.44),at(radius-1.4,0.52),at(radius-3.0,0.28)),
                            level-0.5,level+1.8,2,iron))
    return pieces


def turned_box(center, size, axes, texture, faces=None):
    """A box on its own three axes; faces maps (axis, sign) to a fitted image."""
    half = tuple(q/2 for q in size)
    sides = []
    for i in range(3):
        j,k = ((1,2),(0,2),(0,1))[i]       # images read upright along the height
        for sign in (-1,1):
            middle = tuple(center[n]+sign*half[i]*axes[i][n] for n in range(3))
            across,down = axes[j],tuple(-q for q in axes[k])
            corner = tuple(middle[n]-half[j]*across[n]-half[k]*down[n] for n in range(3))
            name = (faces or {}).get((i,sign))
            su,sv = (size[j]/128,size[k]/128) if name else (1.0,1.0)
            points = (tuple(middle[n]+0.8*half[j]*across[n] for n in range(3)),middle,
                      tuple(middle[n]+0.8*half[k]*down[n] for n in range(3)))
            sides.append(Face(points,name or texture,su,-sum(a*b for a,b in zip(across,corner))/su,
                              -sum(a*b for a,b in zip(down,corner))/sv,across,down,sv).oriented(center))
    return Brush(sides,center)


def carved_block(center, size, axes):
    """A loose capital: a pale stone core with a scroll tablet on each side."""
    x,y,z = size
    pieces = [turned_box(center,size,axes,"aw_trim")]
    for axis,span in ((0,y),(1,x)):
        for sign in (-1,1):
            plate = [1.4,1.4,z*0.74]
            plate[1-axis] = span*0.74
            middle = tuple(center[n]+axes[axis][n]*sign*(size[axis]/2+0.4) for n in range(3))
            pieces.append(turned_box(middle,plate,axes,"aw_trim",{(axis,sign):"aw_coil"}))
    return pieces


# Where the reference leaves broken capitals: by the gate, on ledges, at corners.
TUMBLED = ((1364,408,-548),(1512,376,-548),(2236,1970,-580),(2310,1960,-580),(2070,720,-580),(1230,2110,-550),
           (420,1090,-490),(1580,900,-560),(690,700,-580),(2560,1980,-580),(1700,2130,-550),(2600,900,-550))


def tumbled(survey, stats):
    """Fallen capitals against walls, off every item and out of the paths."""
    pieces = []
    for number,(gx,gy,gz) in enumerate(TUMBLED):
        rng = Random(640+number)
        edge = rng.uniform(18,23)
        size = (edge,edge*rng.uniform(0.92,1.1),edge*rng.uniform(0.72,0.9))
        reach = 0.75*edge+1
        spots = sorted(((dx,dy) for dx in range(-88,89,8) for dy in range(-88,89,8)),key=lambda d:(hypot(*d),d))
        for dx,dy in spots:
            x,y = gx+dx,gy+dy
            floor = survey.drop(x,y,gz)
            if floor is None or not -700<floor<gz-4:
                continue
            if not all(survey.solid.occupied((x+a*reach,y+b*reach,floor-1.5)) for a in (-1,0,1) for b in (-1,0,1)):
                continue
            low,high = (x-reach,y-reach,floor+0.3),(x+reach,y+reach,floor+edge*1.2)
            if not survey.free(low,high) or not any(
                    survey.solid.occupied((x+a*(reach+9),y+b*(reach+9),floor+8)) for a,b in ((1,0),(-1,0),(0,1),(0,-1))):
                continue
            yaw,tilt = rng.uniform(0,2*pi),rng.choice((0,0.20,0.30,-0.26))
            across = (cos(yaw),sin(yaw),0)
            along = (-sin(yaw)*cos(tilt),cos(yaw)*cos(tilt),sin(tilt))
            up = (sin(yaw)*sin(tilt),-cos(yaw)*sin(tilt),cos(tilt))
            # It rests on its lowest edge, a little sunk into the moss.
            rise = abs(along[2])*size[1]/2+up[2]*size[2]/2-1.2
            pieces += carved_block((x,y,floor+rise),size,(across,along,up))
            survey.taken.append((low,high))
            stats["fallen_capitals"] += 1
            break
        else:
            stats["fallen_capitals_omitted"] += 1
    return pieces


def hangings(rng, paths, stats):
    """Moss beards and leafy lianas under the boughs that cross the courts."""
    from maps.awoken.details import _plank
    from maps.awoken.ruins import tube
    cards,vines = [],[]
    for path,radius in paths:
        for i in range(1,len(path)-1):
            x,y,z = path[i]
            dx,dy = path[i+1][0]-path[i-1][0],path[i+1][1]-path[i-1][1]
            size = hypot(dx,dy)
            a = (dx/size,dy/size,0)
            pick = rng.random()
            if pick<0.52:
                width,height = rng.uniform(30,48),rng.uniform(26,58)
                for side in (1,-1):
                    along = tuple(q*side for q in a)
                    normal = (along[1],-along[0],0)
                    corner = tuple((x,y,z-radius*0.35)[k]-along[k]*width/2+normal[k]*0.3 for k in range(3))
                    cards.append(_plank("{aw_beard",corner,along,(0,0,1),width,height,normal,0.25))
                stats["bough_beards"] += 1
            elif pick<0.80:
                drop = rng.uniform(46,120)
                sway = [rng.uniform(-9,9) for _ in range(5)]
                line = [(x+sway[k]*(k>0),y+sway[-k]*(k>0),z-drop*k/4) for k in range(5)]
                vines.append(tube(line,(1.5,1.3,1.1,0.9,0.5),sides=3,repeat=(12,48)))
                for k in range(1,5):
                    turn = rng.uniform(0,2*pi)
                    along = (cos(turn),sin(turn),0)
                    leaf = rng.uniform(24,36)
                    # Each spray grows from the vine, outward and a little down.
                    up = normalize((-along[1],along[0],rng.uniform(-0.45,0.30)))
                    for side in (1,-1):
                        e = tuple(q*side for q in along)
                        normal = tuple(q*side for q in cross(along,up))
                        corner = tuple(line[k][q]-e[q]*leaf/2+up[q]*leaf+normal[q]*0.2 for q in range(3))
                        cards.append(_plank("{aw_leaf",corner,e,up,leaf,leaf,normal,0.15))
                stats["lianas"] += 1
    return cards,vines
