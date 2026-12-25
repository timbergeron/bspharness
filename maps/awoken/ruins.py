"""Third-pass architecture: relief masonry, carved piers and living jungle.

Everything here is nonblocking compiler detail surveyed against the finished
arena, so the reference port keeps its hulls, routes and sightlines. Raised
stones use the same layout as masonry.py: their edges follow painted joints.
"""

from math import atan2, cos, hypot, pi, sin, sqrt
from random import Random

from bspharness import Material, box
from bspharness.geometry import Brush, Face, cross, dot, normalize, vector
from bspharness.kits import prism
from maps.awoken.geometry import Solids
from maps.awoken.masonry import REPEAT, layout
from maps.awoken.details import architectural, fallen_facing, finish
from maps.awoken import frieze, weather

TRIM = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
BRONZE = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
ASHLAR = Material("aw_stone",repeat=(256,256),family="ashlar",projection="axial_wrap")

# Playable volumes: (low, high), heights of string courses, pier rhythm.
ZONES = {
    "gallery":(((290,940,-580),(590,1960,-318)),(),0),
    "west":(((576,890,-738),(1056,1860,-150)),(-560,-338),168),
    "court":(((1180,905,-738),(1648,1545,-150)),(-566,-316),152),
    "mega":(((1180,1530,-738),(1648,2180,-150)),(-566,-316),160),
    "rocket":(((600,600,-612),(1765,905,-150)),(-478,-300),150),
    "east":(((1740,690,-744),(2650,1346,-150)),(-486,-300),176),
    "banana":(((2010,1340,-612),(2620,2100,-150)),(-468,-300),150),
    "passage":(((1645,1050,-738),(2020,1860,-574)),(),0),
}


def slab(axis, wall, sign, u0, u1, z0, z1, depth, texture=TRIM, face=None, embed=1):
    """A box on a wall plane; u is Y on X walls, and X on Y walls."""
    low,high = sorted((wall-embed*sign,wall+depth*sign))
    bounds = (low,u0,z0,high,u1,z1) if axis==0 else (u0,low,z0,u1,high,z1)
    side = (("west","east"),("south","north"))[axis][sign>0]
    return box(*bounds,texture=texture,**({side:face} if face else {}))


def frustum(axis, wall, sign, rect, inner, start, depth, texture):
    """Convex block tapering between two rectangles parallel to a wall."""
    def ring(r, d):
        return [((wall+d*sign,u,z) if axis==0 else (u,wall+d*sign,z))
                for u,z in ((r[0],r[1]),(r[2],r[1]),(r[2],r[3]),(r[0],r[3]))]
    back,front = ring(rect,start),ring(inner,depth)
    faces = [Face(tuple(back[:3]),texture),Face(tuple(front[:3]),texture)]
    faces += [Face((back[i],back[(i+1)%4],front[(i+1)%4]),texture) for i in range(4)]
    center = tuple(sum(p[i] for p in back+front)/8 for i in range(3))
    return Brush(faces,center)


def moulding(axis, wall, sign, u0, u1, z, height, depth, texture=TRIM):
    """A weathered string course with a sloping top and undercut drip."""
    profile = ((-1,z),(depth-2,z),(depth,z+2),(depth,z+height-3),(depth-3,z+height),(-1,z+height))
    points = [(wall+d*sign,h) for d,h in profile]
    return prism(points,u0,u1,1-axis,texture)


def tube(path, radii, sides=6, texture="aw_bark", repeat=(40,96), twist=0.0, joint="skip"):
    """Chain of convex tapered segments following an organic path.

    Neighbors meet on the plane bisecting their bend. That closes the outside
    of every elbow without overlapping brushes for the compiler to split. A
    textured joint backs the hairline that twisted facets can leave there.
    """
    directions = [normalize(vector(b,a)) for a,b in zip(path,path[1:])]
    cuts = [directions[0]]
    cuts += [normalize(tuple(x+y for x,y in zip(a,b))) for a,b in zip(directions,directions[1:])]
    cuts.append(directions[-1])
    d = directions[0]
    u = normalize(cross(d,(0,0,1) if abs(d[2])<0.8 else (1,0,0)))
    pieces,skin = [],[None]*sides
    su,sv = repeat[0]/128,repeat[1]/256
    for index,(a,b,d) in enumerate(zip(path,path[1:],directions)):
        # Carry the frame along so facets run continuously down the stem.
        u = normalize(tuple(x-dot(u,d)*y for x,y in zip(u,d)))
        v = cross(d,u)
        size = sqrt(dot(vector(b,a),vector(b,a)))
        def ring(origin, radius, cut):
            result = []
            for k in range(sides):
                t = 2*pi*k/sides+twist
                p = tuple(origin[i]+radius*(cos(t)*u[i]+sin(t)*v[i]) for i in range(3))
                slide = dot(vector(origin,p),cut)/dot(d,cut)
                result.append(tuple(x+slide*y for x,y in zip(p,d)))
            return result
        def cap(origin, radius, cut, outward, texture):
            # Defined beside the axis: the mean side planes may trim the ring.
            e = normalize(tuple(x-dot(u,cut)*y for x,y in zip(u,cut)))
            f = cross(cut,e)
            reach = max(8,0.5*radius)
            points = (tuple(origin[i]+reach*e[i] for i in range(3)),origin,
                      tuple(origin[i]+reach*f[i] for i in range(3)))
            face = Face(points,texture)
            return face if dot(face.normal,d)*outward>0 else Face(points[::-1],texture)
        back,front = ring(a,radii[index],cuts[index]),ring(b,radii[index+1],cuts[index+1])
        centre = tuple((x+y)/2 for x,y in zip(a,b))
        faces = [cap(a,radii[index],cuts[index],-1,joint if index else texture),
                 cap(b,radii[index+1],cuts[index+1],1,joint if index<len(path)-2 else texture)]
        for k in range(sides):
            p,q,r,o = back[k],back[(k+1)%sides],front[(k+1)%sides],front[k]
            # A tapered, mitred quad can twist slightly; take its mean plane.
            chord = normalize(tuple((q[i]-p[i])+(r[i]-o[i]) for i in range(3)))
            grain = normalize(tuple((o[i]-p[i])+(r[i]-q[i]) for i in range(3)))
            grain = normalize(tuple(x-dot(grain,chord)*y for x,y in zip(grain,chord)))
            middle = tuple((p[i]+q[i]+r[i]+o[i])/4 for i in range(3))
            reach = max(8,0.2*min(size,radii[index],radii[index+1]))   # qbsp loses planes given by specks
            points = (tuple(middle[i]+reach*chord[i] for i in range(3)),middle,
                      tuple(middle[i]+reach*grain[i] for i in range(3)))
            bark = Face(points,texture).oriented(centre)
            if skin[k] and dot(normalize(skin[k].normal),normalize(bark.normal))>0.99997:
                # Too slight a bend to see: stay on exactly the same plane.
                faces.append(skin[k])
                continue
            # Continue the bark from the facet below: agree with it along the
            # shared edge, then advance by the distance actually travelled.
            if skin[k]:
                low,high = skin[k].uv(p),skin[k].uv(q)
            else:
                low = (k*repeat[0]/3/su,0)
                high = (low[0]+sqrt(dot(vector(p,q),vector(p,q)))/su,0)
            start = tuple((x+y)/2 for x,y in zip(p,q))
            finish = tuple((x+y)/2 for x,y in zip(r,o))
            travel = vector(start,finish)
            goal = ((low[0]+high[0])/2,(low[1]+high[1])/2+sqrt(dot(travel,travel))/sv)
            e,f = vector(q,p),vector(finish,p)
            e,f = (dot(e,chord),dot(e,grain)),(dot(f,chord),dot(f,grain))
            area = e[0]*f[1]-e[1]*f[0]
            mapping = []
            for i in (0,1):
                m,n = high[i]-low[i],goal[i]-low[i]
                g = ((m*f[1]-n*e[1])/area,(n*e[0]-m*f[0])/area)
                g = tuple(g[0]*x+g[1]*y for x,y in zip(chord,grain))
                density = sqrt(dot(g,g))
                mapping.append((tuple(x/density for x in g),1/density,low[i]-dot(g,p)))
            (ua,us,uo),(va,vs,vo) = mapping
            skin[k] = Face(bark.points,texture,us,uo,vo,ua,va,vs)
            faces.append(skin[k])
        pieces.append(Brush.from_planes(faces))
    return pieces


def alternate(pieces):
    """Even and odd segments apart, so no model holds two that touch.

    Neighbors differ by a few degrees. In one model qbsp cuts each by the
    other's planes, triples the faces, and now and then loses a plane: the
    facet then runs on as a flat board far beyond its stem.
    """
    return [part for part in (pieces[::2],pieces[1::2]) if part]


def cup(root, turn, count, length, lean, shift, texture, size, halves, rng):
    """One convex shell of leaves opening from a point just under the floor.

    Crossed upright cards turn into thin lines when a player looks down on
    them, and leaning cards cut one another into thousands of faces. Facets of
    a single inverted pyramid do neither: each carries one spray of art whose
    blades start at the shared root, and the ragged rim lies in one plane.
    """
    radius,height = length*sin(lean),length*cos(lean)
    slope = (rng.uniform(-0.10,0.10),rng.uniform(-0.10,0.10))
    rim = []
    for k in range(count):
        angle = turn+2*pi*(k+rng.uniform(-0.09,0.09))/count
        r = radius*rng.uniform(0.92,1.08)
        x,y = r*cos(angle),r*sin(angle)
        rim.append((root[0]+shift[0]+x,root[1]+shift[1]+y,root[2]+height+slope[0]*x+slope[1]*y))
    faces = []
    for k,a in enumerate(rim):
        half = rng.randrange(halves)
        faces.append(mapped((tuple(root),a,rim[(k+1)%count]),
                            (((half+0.5)/halves,1),(half/halves,0),((half+1)/halves,0)),texture,size))
    faces.append(Face(tuple(rim[:3]),"skip"))
    middle = tuple(root[i]*0.25+sum(p[i] for p in rim)*0.75/count for i in range(3))
    return Brush([f.oriented(middle) for f in faces],middle)


def plant(root, length, away, texture, size, halves, rng):
    """An open cup of drooping leaves around a steeper one, tipped off the wall."""
    turn = rng.uniform(0,2*pi)
    return [cup(root,turn,5,length,rng.uniform(0.88,1.02),[length*0.26*a for a in away],texture,size,halves,rng),
            cup(root,turn+0.4,3,length*1.06,rng.uniform(0.50,0.60),[length*0.08*a for a in away],texture,size,halves,rng)]


def lathe(x, y, z, profile, texture, sides=6, mouth=None):
    """Turned pottery: stacked convex frusta sharing each radius."""
    pieces = []
    for (h0,r0),(h1,r1) in zip(profile,profile[1:]):
        rings = [[(x+r*cos(2*pi*(k+0.5)/sides),y+r*sin(2*pi*(k+0.5)/sides),z+h)
                  for k in range(sides)] for h,r in ((h0,r0),(h1,r1))]
        a,b = rings
        faces = [Face(tuple(a[:3]),texture),Face(tuple(b[:3]),texture)]
        faces += [Face((a[k],a[(k+1)%sides],b[(k+1)%sides]),texture) for k in range(sides)]
        pieces.append(Brush(faces,(x,y,z+(h0+h1)/2)))
    if mouth:                              # a dark throat inside the rim
        height,r = profile[-1]
        rim = [(x+0.78*r*cos(2*pi*k/sides),y+0.78*r*sin(2*pi*k/sides)) for k in range(sides)]
        pieces.append(prism(rim,z+height-0.5,z+height+0.15,2,mouth))
    return pieces


class Survey:
    """Clearance queries against recovered solids and everything visible."""
    def __init__(self, arena, solids):
        visible = [b for keys,brushes in arena.entities
                   if not keys["classname"].startswith("trigger_") for b in brushes
                   if any(f.texture not in ("clip","skip","trigger") and not f.texture.startswith(("*","{","+"))
                          for f in b.faces)]
        self.solid = Solids(solids)
        self.world = Solids(dict.fromkeys([*solids,*visible]))
        self.taken = []
        # Leaf and root cards already hanging on the walls: axis, plane, extent.
        self.cards = []
        for brush in [*arena.details,*(b for _,group in arena.entities for b in group)]:
            for face in brush.faces:
                n = normalize(face.normal)
                axis = next((i for i in (0,1) if abs(n[i])>0.999),None)
                if axis is None or not face.texture.startswith("{"):
                    continue
                verts = brush.face_vertices(face)
                u,z = [p[1-axis] for p in verts],[p[2] for p in verts]
                self.cards.append((axis,verts[0][axis],min(u),max(u),min(z),max(z)))
        planes = {}
        for brush in solids:
            for face in brush.faces:
                n = normalize(face.normal)
                axis = 0 if abs(n[0])>0.99999 else 1 if abs(n[1])>0.99999 else None
                if axis is None or face.texture not in ("aw_stone","aw_trim"):
                    continue
                verts = brush.face_vertices(face)
                if len(verts)<3:
                    continue
                u,z = [p[1-axis] for p in verts],[p[2] for p in verts]
                key = (axis,round(face.points[1][axis],3),1 if n[axis]>0 else -1)
                planes.setdefault(key,[]).append((min(u),min(z),max(u),max(z),face.texture))
        self.planes = dict(sorted(planes.items()))

    def bounds(self, axis, wall, sign, u0, u1, z0, z1, near, far):
        a,b = sorted((wall+near*sign,wall+far*sign))
        return ((a,u0,z0),(b,u1,z1)) if axis==0 else ((u0,a,z0),(u1,b,z1))

    def free(self, low, high):
        return (not self.world.intersects_box(low,high) and
                not any(all(a[i]<high[i] and low[i]<b[i] for i in range(3)) for a,b in self.taken))

    def clash(self, axis, plane, u0, u1, z0, z1, gap=0.5):
        """Would a face on this plane flicker against a card hanging there?"""
        return any(a==axis and abs(p-plane)<gap and u0<d and c<u1 and z0<f and e<z1
                   for a,p,c,d,e,f in self.cards)

    def backed(self, axis, wall, sign, u0, u1, z0, z1):
        """The whole rectangle needs masonry immediately behind it."""
        def at(u,z):
            p = wall-0.6*sign
            return self.solid.occupied((p,u,z) if axis==0 else (u,p,z))
        return all(at(u0+(u1-u0)*i/4,z0+(z1-z0)*j/4) for i in range(5) for j in range(5))

    def open(self, axis, wall, sign, u0, u1, z0, z1, depth):
        return (self.backed(axis,wall,sign,u0+0.2,u1-0.2,z0+0.2,z1-0.2) and
                self.free(*self.bounds(axis,wall,sign,u0,u1,z0,z1,0.06,depth)))

    def claim(self, axis, wall, sign, u0, u1, z0, z1, depth):
        self.taken.append(self.bounds(axis,wall,sign,u0,u1,z0,z1,0,depth))

    def zone(self, axis, wall, sign, u, z):
        p = wall+10*sign
        point = (p,u,z) if axis==0 else (u,p,z)
        for name,((low,high),_,_) in ZONES.items():
            if all(a<=x<=b for a,x,b in zip(low,point,high)):
                return name
        return None

    def runs(self, axis, wall, sign, z0, z1, depth, step=8):
        """Maximal clear horizontal intervals between two heights."""
        spans = [r for r in self.planes[axis,wall,sign] if r[1]<z1 and r[3]>z0]
        if not spans:
            return
        first,last = min(r[0] for r in spans),max(r[2] for r in spans)
        start,u = None,first
        while u < last-0.01:
            end = min(last,u+step)
            clear = (self.zone(axis,wall,sign,(u+end)/2,(z0+z1)/2) is not None and
                     self.open(axis,wall,sign,u,end,z0,z1,depth))
            if clear and start is None:
                start = u
            if not clear and start is not None:
                yield start,u
                start = None
            u = end
        if start is not None:
            yield start,last

    def drop(self, x, y, z, limit=-745):
        """First supporting surface under a point, to the nearest unit."""
        while z > limit:
            if self.solid.occupied((x,y,z)):
                return z+1
            z -= 1
        return None

    def rise(self, x, y, z, limit=-34):
        while z < limit:
            if self.solid.occupied((x,y,z)):
                return z
            z += 1
        return limit


def pier(axis, wall, sign, u, bottom, top, motif):
    """The arena's signature pilaster: plinth, twin rails, inlay and capital."""
    s = lambda *a,**k: slab(axis,wall,sign,*a,**k)
    base = min(34,(top-bottom)*0.2)
    anchor = [0,0,bottom+base-5]
    anchor[1-axis] = u-9
    badge = Material("aw_plaque",repeat=(18,base-10),anchor=tuple(anchor))
    pieces = [frustum(axis,wall,sign,(u-17,bottom,u+17,bottom+base),(u-17,bottom,u+17,bottom+base-3),-1,10,TRIM),
              s(u-9,u+9,bottom+5,bottom+base-5,11,BRONZE,badge),
              s(u-12.6,u+12.6,bottom+base,top-16,5)]
    for side in (-1,1):
        a,b = sorted((u+side*13,u+side*9))
        pieces.append(s(a,b,bottom+base,top-16,8))
    # Whole carved motifs, centered between plain dressed stone.
    span = top-bottom-base-36
    if span >= 26 and motif=="aw_braid":
        # Plaited straps fill the whole recess, in whole diamonds.
        rows = max(1,round(span/18))
        low = bottom+base
        anchor = [0,0,top-16]
        anchor[1-axis] = u-9
        carved = Material(motif,repeat=(18,(top-16-low)/rows),anchor=tuple(anchor))
        pieces.append(s(u-9,u+9,low,top-16,6.5,BRONZE,carved))
    elif span >= 26:
        count = min(5,max(1,int(span//30)))
        height = min(count*24,span)
        low = (bottom+base+top-16-height)/2
        anchor = [0,0,low+height]
        anchor[1-axis] = u-7
        # A glyph column has four different blocks; start each pier on another.
        anchor[2] += (int(abs(u)+abs(wall))//16%4)*height/count if motif=="aw_cartouche" else 0
        carved = Material(motif,repeat=(14,height/count*(4 if motif=="aw_cartouche" else 1)),anchor=tuple(anchor))
        pieces += [s(u-7,u+7,low,low+height,6.5,BRONZE,carved),
                   s(u-9,u+9,low-4,low,7.5),s(u-9,u+9,low+height,low+height+4,7.5)]
    pieces += [frustum(axis,wall,sign,(u-19,top-16,u+19,top-6),(u-16,top-14,u+16,top-6),-1,11,TRIM),
               s(u-21,u+21,top-6,top,12)]
    return pieces


def dress_walls(survey, stats):
    """Piers, string courses, plinths, then raised stones in remaining bays."""
    pieces,stones,boulders = [],[],[]
    rng = Random(2203)
    motifs = ("aw_coil","aw_braid","aw_cartouche")
    for key in survey.planes:
        axis,wall,sign = key
        for name,(_,levels,rhythm) in ZONES.items():
            if not rhythm:
                continue
            for z in levels[:1]:
                for u0,u1 in list(survey.runs(*key,z+20,z+64,13)):
                    if survey.zone(*key,(u0+u1)/2,z+40)!=name or u1-u0<92:
                        continue
                    count = max(1,round((u1-u0-44)/rhythm))
                    for i in range(count+1):
                        u = u0+22+(u1-u0-44)*i/count
                        front = [0,0,z+40]
                        front[axis],front[1-axis] = wall+7*sign,u
                        bottom = survey.drop(*front)
                        if bottom is None:
                            continue
                        top = survey.rise(*front)
                        while top>bottom and not survey.backed(*key,u-20,u+20,top-14,top-1):
                            top -= 4
                        top = min(top,-196)
                        if top-bottom<104:
                            continue
                        if not survey.open(*key,u-21,u+21,bottom+0.5,top-0.5,12.5):
                            continue
                        pieces += pier(*key,u,bottom,top,motifs[stats["piers"]%3])
                        survey.claim(*key,u-21,u+21,bottom,top,12)
                        stats["piers"] += 1
    for key in survey.planes:
        for name,(_,levels,_) in ZONES.items():
            for index,z in enumerate(levels):
                height,depth = (11,6) if index==0 else (13,7)
                for u0,u1 in list(survey.runs(*key,z-1,z+height+1,depth+1)):
                    if survey.zone(*key,(u0+u1)/2,z)!=name or u1-u0<72:
                        continue
                    pieces.append(moulding(*key,u0,u1,z,height,depth))
                    pieces.append(slab(*key,u0,u1,z-3,z,3,BRONZE))
                    survey.claim(*key,u0,u1,z-3,z+height,depth)
                    stats["string_courses"] += 1
        # Raised stones stay clear of the mineral crust that details.py lays.
        for u0,u1 in list(survey.runs(*key,-727,-703,4,step=16)):
            if u1-u0<32:
                continue
            survey.claim(*key,u0,u1,-731,-697,2.5)
    patches = fallen_facing(survey,stats)
    wall_layout = layout("wall")
    for key,spans in survey.planes.items():
        axis,wall,sign = key
        seen = set()
        for u_low,z_low,u_high,z_high,texture in spans:
            if texture!="aw_stone":
                continue
            # axial_wrap uses U = x+y; repeat rows run downward from z=0.
            for iu in range(int((u_low+wall)//REPEAT)-1,int((u_high+wall)//REPEAT)+1):
                for iv in range(int(-z_high//REPEAT)-1,int(-z_low//REPEAT)+1):
                    for number,(a,b,c,d) in enumerate(wall_layout):
                        u0,u1 = a+iu*REPEAT-wall,c+iu*REPEAT-wall
                        z1,z0 = -(b+iv*REPEAT),-(d+iv*REPEAT)
                        if u1<u_low or u0>u_high or z1<z_low or z0>z_high:
                            continue
                        spot = (round(u0,2),round(z0,2))
                        if spot in seen:
                            continue
                        seen.add(spot)
                        name = survey.zone(axis,wall,sign,(u0+u1)/2,(z0+z1)/2)
                        if name is None:
                            continue
                        rough = boulder_field(axis,wall,sign,(u0+u1)/2,(z0+z1)/2)
                        choice = Random(int(axis*7+wall*31+u0*131+z0*17+sign*3)).random()
                        if not rough and choice>0.42:
                            continue
                        if not survey.open(*key,u0+0.6,u1-0.6,z0+0.6,z1-0.6,9 if rough else 4):
                            continue
                        rect = (u0+0.7,z0+0.7,u1-0.7,z1-0.7)
                        if rough:
                            depth = 4+4.5*choice
                            art = Material("aw_mossy" if choice*7%1<0.24 else "aw_worn",repeat=(128,128),
                                           projection="axial_wrap",phase=(choice,choice*7%1))
                            boulders += weather.pillow(*key,rect,depth,choice,art)
                            stats["boulders"] += 1
                        else:
                            depth = 1.2+choice*5.2
                            while survey.clash(axis,wall+depth*sign,u0,u1,z0,z1):
                                depth += 0.4
                            inset = min(3.4,depth+0.8)
                            # Two bevels roll the shoulder instead of folding it.
                            mid = (u0+1.1,z0+1.1,u1-1.1,z1-1.1)
                            stones += [frustum(*key,rect,mid,-0.5,depth*0.62,ASHLAR),
                                       frustum(*key,mid,(u0+inset,z0+inset,u1-inset,z1-inset),depth*0.62,depth,ASHLAR)]
                            stats["raised_stones"] += 1
                        survey.claim(*key,u0+0.7,u1-0.7,z0+0.7,z1-0.7,depth)
    return pieces,stones,boulders,patches


def boulder_field(axis, wall, sign, u, z):
    """Collapsed corners where the original replaces ashlar with fieldstone."""
    x,y = (wall,u) if axis==0 else (u,wall)
    return ((1180<=x<=1210 and 1530<y<1800 and z>-560) or
            (590<x<760 and 1850<y<1990 and z>-545) or
            (1180<=x<1420 and 640<y<700) or
            (2010<x<2200 and 1340<=y<1360 and z<-300) or
            (1620<x<1660 and 1840<y<2180) or
            (1744<=x<=1830 and 1840<=y<1870 and z<-570))


def pads(survey, stats):
    """Recessed key-pattern lights behind the alcove lifts, as in the original."""
    pieces = []
    for x,y,axis,sign in ((1408,1904,1,1),(768,848,1,-1),(688,1696,0,-1)):
        p = [x,y,-664]
        while not survey.solid.occupied(tuple(p)):
            p[axis] += sign
        wall,face,u = p[axis] if sign<0 else p[axis],-sign,p[1-axis]
        if sign<0:
            wall = p[axis]+1
        s = lambda *a,**k: slab(axis,wall,face,*a,**k)
        for side in (-1,1):
            low,high = -706,-618
            art = Material("aw_glyph",repeat=(20,44),anchor=((0,u-10,high) if axis==0 else (u-10,0,high)))
        pieces += [s(u-10,u+10,low,high,2,BRONZE,art),
                   s(u-14,u-10,low-4,high+4,4.5),s(u+10,u+14,low-4,high+4,4.5),
                   s(u-10,u+10,low-4,low,4.5),s(u-10,u+10,high,high+4,4.5)]
        stats["glyph_panels"] += 1
    return pieces


def reveals(survey, stats):
    """Vertical battens and raised jambs inside the deep court doorways."""
    pieces = []
    for axis,wall,sign,u0,u1,z0,z1 in (
            (0,1376,1,1440,1504,-480,-320),(0,1536,-1,1440,1504,-480,-320),
            (0,1376,1,1440,1504,-728,-576),(0,1536,-1,1440,1504,-728,-576),
            (1,1568,1,1088,1152,-728,-576),(1,1728,-1,1088,1152,-728,-576),
            (1,1056,1,1088,1152,-728,-576),(1,1216,-1,1088,1152,-728,-576)):
        s = lambda *a,**k: slab(axis,wall,sign,*a,**k)
        pieces += [s(u0+1,u0+9,z0+18,z1-14,2.6),s(u1-9,u1-1,z0+18,z1-14,2.6),
                   *(s(u0+q,u0+q+7,z0+18,z1-14,1.7) for q in (13,24,35,46)),
                   frustum(axis,wall,sign,(u0,z0-1,u1,z0+18),(u0+1,z0-1,u1-1,z0+16),-1,3.6,TRIM),
                   s(u0,u1,z1-14,z1,3.6)]
        stats["battened_reveals"] += 1
    return pieces


def meander(rng, start, end, waver, steps):
    """Organic polyline; both endpoints stay fixed."""
    result = []
    phase = [rng.uniform(0,2*pi) for _ in range(6)]
    for i in range(steps+1):
        t = i/steps
        envelope = sin(pi*t)**0.6 if 0<t<1 else 0
        result.append(tuple(start[k]+(end[k]-start[k])*t+envelope*waver[k]*(
            0.65*sin(phase[k]+t*5.1)+0.45*sin(phase[k+3]+t*11.3)) for k in range(3)))
    return result


def trunk(rng, x, y, base, top, radius, lean=(0,0), wound=False):
    """A flared trunk, optionally strangled by a second climbing stem."""
    steps,turn = 5,rng.uniform(0,2*pi)
    def core(t):
        sway = radius*0.42*sin(turn+t*5.2)
        return (x+lean[0]*t*t+sway*cos(turn),y+lean[1]*t*t+sway*sin(turn),base+(top-base)*t)
    path = [core(i/steps) for i in range(steps+1)]
    stems = [tube(path,[radius*(1.5 if i==0 else 1.05-0.42*i/steps) for i in range(steps+1)],
                  sides=6,repeat=(72,160))]
    if wound:
        count,spiral,radii = 11,[],[]
        for i in range(count+1):
            t = i/count
            reach = radius*(1.32-0.42*t)
            c = core(t)
            angle = turn+t*8.2
            spiral.append((c[0]+cos(angle)*reach,c[1]+sin(angle)*reach,c[2]))
            radii.append(radius*(0.36-0.17*t))
        stems.append(tube(spiral,radii,sides=4,repeat=(36,96)))
    return stems


def mapped(points, coordinates, texture, size=(64,128)):
    """A face whose three points receive exact texture coordinates (0..1)."""
    a,b,c = points
    e,f = vector(b,a),vector(c,a)
    n = normalize(cross(e,f))
    p,q = cross(f,n),cross(n,e)
    area = dot(e,p)
    result = []
    for i in (0,1):
        low = coordinates[0][i]*size[i]
        m,k = (coordinates[j][i]*size[i]-low for j in (1,2))
        g = tuple((m*x+k*y)/area for x,y in zip(p,q))
        density = sqrt(dot(g,g))
        result.append((tuple(x/density for x in g),1/density,low-dot(g,a)))
    (ua,us,uo),(va,vs,vo) = result
    return Face(tuple(points),texture,us,uo,vo,ua,va,vs)


def leaf_shell(hub, headings, profile, reach, tilt, leaf="{aw_palm"):
    """One tier of palm leaves as the facets of a single convex brush.

    Separate leaves would cut one another into thousands of BSP nodes. Here
    midribs lie on alternate corners of a faceted dome or cup,
    and each facet carries half a leaf. Every leaf is therefore folded along
    its midrib and bends along its length, and no two facets ever cross.
    headings holds (angle, relative length) for each leaf, 0.97 to 1.03 so the
    outline stays convex; profile holds (radius, height) stations; reach is
    the half width of the art. Art always ends exactly at the rim: past it the
    texture would repeat and a second leaf would sprout from every tip.
    """
    count = len(headings)
    corners = []
    for k,(angle,share) in enumerate(headings):
        after = headings[(k+1)%count][0]+(2*pi if k==count-1 else 0)
        corners += [(angle,headings[k][1],True),((angle+after)/2,0.99,False)]
    def at(corner, station):
        angle,scale,_ = corner
        r,h = profile[station][0]*scale,profile[station][1]
        x,y = r*cos(angle),r*sin(angle)
        return (hub[0]+x,hub[1]+y,hub[2]+h+tilt[0]*x+tilt[1]*y)
    travel = [0]
    for (r0,h0),(r1,h1) in zip(profile,profile[1:]):
        travel.append(travel[-1]+hypot(r1-r0,h1-h0))
    faces = []
    for k in range(2*count):
        a,b = corners[k],corners[(k+1)%(2*count)]
        rib,edge,side = (a,b,1) if a[2] else (b,a,-1)
        spread = (edge[0]-rib[0]+pi)%(2*pi)-pi
        for i in range(len(profile)-1):
            def uv(station, corner):
                along,r = travel[station],profile[station][0]*corner[1]
                if corner is rib:
                    return (0.5,1-along/travel[-1])
                return (0.5+side*r*abs(sin(spread))/(2*reach),
                        1-(along-profile[station][0]+r*cos(spread))/travel[-1])
            points = (at(rib,i),at(rib,i+1),at(edge,i+1))
            faces.append(mapped(points,(uv(i,rib),uv(i+1,rib),uv(i+1,edge)),leaf))
    for station in (0,len(profile)-1):
        faces.append(Face(tuple(at(corners[q],station) for q in (0,4,8)),"skip"))
    middle = tuple(sum(at(c,i)[q] for c in corners for i in range(len(profile)))/(2*count*len(profile))
                   for q in range(3))
    return Brush([f.oriented(middle) for f in faces],middle)


def palm_crown(x, y, z, size, turn, leaf="{aw_palm"):
    """Old leaves arch out and hang; young ones stand in a cup above them."""
    rng = Random(round(x*7+y*13))
    tilt = (rng.uniform(-0.16,0.16),rng.uniform(-0.16,0.16))
    def ring(count, start):
        return [(turn+(i+start+rng.uniform(-0.08,0.08))*2*pi/count,rng.uniform(0.97,1.03)) for i in range(count)]
    length = size*0.62
    def arc(first, pitches):
        r,h,result = first[0],first[1],[first]
        for pitch,share in pitches:
            r += cos(pitch)*length*share
            h += sin(pitch)*length*share
            result.append((r,h))
        return result
    dome = leaf_shell((x,y,z),ring(8,0),arc((2.5,0),((-0.06,0.34),(-0.42,0.36),(-0.98,0.32))),
                      size*0.175,tilt,leaf)
    cup = leaf_shell((x,y,z+0.5),ring(7,0.5),arc((2.5,0),((0.74,0.92),)),size*0.165,tilt,leaf)
    return [dome,cup]


def palm_clear(survey, crown):
    """No leaf may cross masonry."""
    for brush in crown:
        middle = brush.interior
        # Facet corners are the crown's vertices; solving its planes again for
        # every trial position used to take most of the map's build time.
        for p in {p for f in brush.faces for p in f.points}:
            for k in range(3,9):
                if survey.solid.occupied(tuple(m+(q-m)*k/8 for m,q in zip(middle,p))):
                    return False
    return True


def jungle(rng, survey, stats, giants=()):
    """Real trunks and palms in the space between the arena and sky shell.

    Returns one brush list per plant so each becomes its own small model.
    """
    wood,leaves = [],[]
    trees = ((118,1030,34),(196,1300,26),(96,1560,38),(182,1800,28),(250,2070,30),
             (640,330,30),(985,250,36),(1255,470,24),(1690,300,34),(2210,330,32),(2560,480,36),
             (2815,760,32),(2930,1060,38),(2800,1420,30),(2890,1740,36),(2780,2130,32),
             (2662,1796,26),(880,2330,34),(1260,2430,30),(1720,2400,36),(2120,2310,30),(2470,2290,28))
    for x,y,radius in trees:
        # Only trees seen at close range through a window need the extra stem.
        stems = trunk(rng,x,y,-792,-34,radius,(rng.uniform(-50,50),rng.uniform(-50,50)),radius>=34 or x==2662)
        if any(hypot(x-a,y-b)<2.4*r for a,b,r in giants):
            continue                       # a giant stands here instead
        wood += stems
        stats["trees"] += 1
    palms = ((222,1000,-560),(150,1160,-590),(236,1210,-500),(170,1420,-560),(238,1540,-590),
             (140,1690,-520),(236,1850,-570),(330,2010,-600),
             (700,470,-590),(860,380,-520),(1080,500,-600),(1190,360,-540),
             (1330,300,-590),(1800,360,-560),(2060,400,-590),(2330,560,-600),(2480,640,-560),
             (2700,720,-590),(2760,930,-530),(2720,1130,-590),(2850,1250,-540),(2700,1330,-600),
             (2700,1560,-590),(2770,1650,-540),(2690,1850,-600),(2620,2010,-560),
             (2330,2130,-600),(2180,2200,-560),(1960,2270,-590),(1560,2290,-540),(1420,2330,-590),
             (1130,2270,-560),(960,2210,-600),(720,2130,-570))
    for index,(x,y,z) in enumerate(palms):
        leaf = "{aw_fan" if index%2 else "{aw_palm"
        size = rng.uniform(210,300)
        bend = (rng.uniform(-26,26),rng.uniform(-26,26))
        turn = rng.uniform(0,pi)
        # Step away from the walls before settling for a smaller plant.
        away = atan2(y-1300,x-1450)
        places = [(size*q,x+cos(away+a)*d,y+sin(away+a)*d) for q in (1,0.85,0.72)
                  for d,a in ((0,0),(28,0),(28,0.9),(28,-0.9),(52,0),(52,0.9),(52,-0.9))]
        for size,px,py in places:
            crown = palm_crown(px,py,z-8,size,turn,leaf)
            if (70<px<2960 and 100<py<2500 and palm_clear(survey,crown) and
                    all(hypot(px-a,py-b)>r+0.38*size for a,b,r in giants)):
                break
        else:
            stats["palms_omitted"] += 1
            continue
        stem = tube([(px-bend[0],py-bend[1],-792),(px-bend[0]*0.7,py-bend[1]*0.7,-700),(px,py,z-6.5)],(9,7,4),sides=4)
        leaves.append(crown)
        # A solid inside a shell would be clipped away, so the stem belongs to
        # the model of the nearest tree instead.
        min(wood,key=lambda group: hypot(group[0].interior[0]-x,group[0].interior[1]-y)).extend(stem)
        stats["palms"] += 1
    return wood,leaves


def canopy(rng, stats):
    """Leaf layers above the courts. They cut the sun into moving-looking pools."""
    cards = []
    spots = ((1180,860,-58),(1420,1010,-74),(1290,1330,-52),(1500,1560,-66),(1230,1720,-80),(1430,1900,-56),
             (640,960,-64),(860,1180,-78),(620,1420,-60),(880,1600,-72),(760,1840,-58),(500,1230,-62),(430,1660,-70),
             (700,640,-66),(980,690,-80),(1330,620,-58),(1560,760,-72),
             (1840,860,-60),(2080,1010,-76),(2330,900,-58),(2300,1190,-70),(2010,1230,-54),
             (2080,1500,-66),(2290,1430,-52),(2380,1660,-78),(2160,1800,-60),(2480,1900,-64))
    for index,(x,y,z) in enumerate(spots):
        z += index%7*0.6                     # no two leaf layers share a plane
        w,h = rng.uniform(300,400),rng.uniform(300,400)
        art = Material("{aw_canopy",repeat=(w,h),anchor=(x-w/2,y+h/2,z))
        x0,y0 = max(40,x-w/2),max(72,y-h/2)
        cards.append(box(x0,y0,z,x0+w,y0+h,z+0.5,texture="skip",top=art,bottom=art))
        stats["canopy_layers"] += 1
    return cards


def rooted(survey, start, reach=120):
    """Move a bough's butt onto the nearest wall top, so no cut end shows."""
    x,y,z = start
    # Low butts already sit inside a jungle trunk.
    if z<-200 or survey.solid.occupied(start):
        return start
    for dx,dy in sorted(((a,b) for a in range(-reach,reach+1,8) for b in range(-reach,reach+1,8)),key=lambda d:(hypot(*d),d)):
        top = survey.drop(x+dx,y+dy,-36)
        if top is not None and -215<top<-60:
            # Sunk well in: the first segment leaves at a shallow angle.
            return (x+dx,y+dy,top-9)
    return start


def boughs(rng, survey, stats, paths):
    """Branches over the courts and creepers under the flooded vault."""
    wood = []
    for start,end,radius in (
            ((2640,1830,-330),(2190,1500,-150),15),((2640,1830,-300),(2330,1980,-130),11),
            ((1100,600,-240),(1690,860,-150),11),((1130,590,-230),(1330,900,-128),8),
            ((1175,1840,-150),(1610,1610,-118),10),((1660,2150,-160),(1300,1960,-126),8),
            ((1050,1850,-170),(640,1500,-120),10),((590,900,-150),(1010,1180,-112),9),
            ((1770,1340,-150),(2180,1000,-104),10),((2640,1330,-140),(2250,1130,-108),8),
            # Thin crossing limbs knot together over the middle of each court.
            ((1650,1560,-138),(1200,1880,-112),6),((1650,2060,-150),(1190,1720,-104),5),
            ((1190,1580,-128),(1560,2120,-98),5),((1170,900,-132),(1700,1130,-108),6),
            ((1930,1350,-126),(1640,780,-112),6),((1660,1180,-130),(1230,980,-96),5),
            ((2250,1350,-126),(2430,930,-108),6),((2380,1350,-116),(2570,1000,-96),5),
            ((2050,1910,-134),(2430,1650,-104),6),((880,900,-120),(700,1240,-104),6)):
        start = rooted(survey,start)
        path = meander(rng,start,end,(26,26,14) if radius>7 else (44,44,20),9)
        bough = tube(path,[radius*(1-0.72*i/(len(path)-1)) for i in range(len(path))],sides=6 if radius>7 else 4)
        twigs = []
        for i in (3,5,7) if radius>7 else (2,5,7):
            tip = tuple(path[i][k]+rng.uniform(-70,70) if k<2 else path[i][2]+rng.uniform(-46,16) for k in range(3))
            tip = (tip[0],tip[1],min(tip[2],-44))
            twig = meander(rng,path[i],tip,(9,9,6),3)
            twigs += tube(twig,[radius*q for q in (0.36,0.26,0.15,0.05)],sides=4 if radius>7 else 3)
        wood += alternate(bough)+alternate(twigs)
        if radius>5:
            paths.append((path,radius))
        stats["boughs"] += 1
    # Roots snake across the vault soffit and dip between its ribs.
    def creep(start, end, sway, size, steps):
        turn,rate = rng.uniform(0,2*pi),rng.uniform(5,9)
        length = hypot(end[0]-start[0],end[1]-start[1])
        side = (-(end[1]-start[1])/length,(end[0]-start[0])/length)
        path = []
        for i in range(steps+1):
            t = i/steps
            w = sway*(sin(turn+t*rate)+0.45*sin(2.3*turn+t*rate*2.1))
            path.append((min(1996,max(1750,start[0]+(end[0]-start[0])*t+side[0]*w)),
                         start[1]+(end[1]-start[1])*t+side[1]*w,-578.6-size*0.3-1.6*sin(turn+t*11)))
        # Three sides suffice: a flat one always lies against the vault.
        wood.extend(alternate(tube(path,[size*(1-0.6*t/steps) for t in range(steps+1)],sides=3,repeat=(16,48),twist=pi/6)))
        stats["vault_roots"] += 1
    for index in range(10):
        x = 1762+index*24
        creep((x,rng.uniform(1210,1330)),(x+rng.uniform(-40,40),rng.uniform(1620,1835)),
              rng.uniform(9,17),rng.uniform(1.7,4.4),13)
    for index in range(6):
        y = 1236+index*112+rng.uniform(-18,18)
        creep((1750,y),(1996,min(1840,y+rng.uniform(-80,80))),rng.uniform(8,14),rng.uniform(1.8,3.6),11)
    return wood


def props(rng, survey, stats):
    """Pottery and split decking, kept against walls and off item origins."""
    clay,dark = Material("aw_clay",repeat=(32,32)),Material("aw_iron",repeat=(64,64))
    pots,boards = [],[]
    # A long-necked water jar, a squat wide bowl and a small lidless pot.
    shapes = (((0,5.5),(4,10),(12,13.5),(21,13),(29,8),(34,4.6),(44,4.2),(47,6.6),(49,6.2)),
              ((0,8),(4,13),(10,16.5),(16,16),(19,13.5),(22,15.4)),
              ((0,5),(4,8.5),(11,9.5),(16,6.5),(19,5),(22,6.6)))
    groups = ((1212,2140,-540),(2120,1372,-570),(1612,930,-500),(2310,1910,-570),(640,720,-560),(1740,640,-560),
              (560,1010,-540),(330,1820,-500),(1210,1390,-440),(2500,860,-540),(2050,760,-560),(1600,2150,-540))
    for gx,gy,gz in groups:
        placed = []
        candidates = sorted(((dx,dy) for dx in range(-96,97,8) for dy in range(-96,97,8)),
                            key=lambda d:(hypot(*d),d))
        for dx,dy in candidates:
            if len(placed)==3:
                break
            shape = shapes[len(placed)]
            r = max(q for _,q in shape)+1
            x,y = gx+dx,gy+dy
            floor = survey.drop(x,y,gz)
            if floor is None or floor>gz-6 or floor<-700:
                continue
            if any(hypot(x-a,y-b)<r+q+1 for a,b,q in placed):
                continue
            corners = [(x+a*r,y+b*r) for a in (-1,1) for b in (-1,1)]
            if not all(survey.solid.occupied((a,b,floor-1.5)) for a,b in corners):
                continue
            if not survey.free((x-r,y-r,floor+0.3),(x+r,y+r,floor+shape[-1][0]+3)):
                continue
            # Stay in a corner: masonry within a hand's width on some side.
            if not any(survey.solid.occupied((x+a*(r+14),y+b*(r+14),floor+12))
                       for a,b in ((1,0),(-1,0),(0,1),(0,-1))):
                continue
            pots += lathe(x,y,floor,shape,clay,8,dark)
            placed.append((x,y,r))
            stats["pots"] += 1
    # A collapsed boardwalk follows the banana bend; three boards have slipped.
    for index in range(9):
        heading,length,width = 2.33,rng.uniform(88,122),rng.uniform(14,17)
        if index<6:
            across,along = (index-2.5)*18,rng.uniform(-9,9)
            yaw = heading+rng.uniform(-0.03,0.03)
        else:
            across,along = ((index-7)*34,86+rng.uniform(-6,10))
            yaw,length = heading+(index-7)*0.42+rng.uniform(-0.12,0.12),rng.uniform(52,78)
        x = 2468+cos(heading)*along+sin(heading)*across
        y = 1600+sin(heading)*along-cos(heading)*across
        floor = survey.drop(x,y,-560)
        if floor is None:
            continue
        ends = [(x+a*cos(yaw)*length/2-b*sin(yaw)*width/2,y+a*sin(yaw)*length/2+b*cos(yaw)*width/2)
                for a,b in ((-1,-1),(1,-1),(1.08,0.2),(1,1),(-1,1))]
        if not all(survey.solid.occupied((a,b,floor-1.5)) for a,b in ends):
            continue
        grain = (-sin(yaw),cos(yaw),0)
        along = (cos(yaw),sin(yaw),0)
        scale = 32/128                   # one painted board per plank
        plank = prism(ends,floor-0.5,floor+2.2+index*0.23,2,"aw_plank")
        plank.faces = tuple(Face(f.points,"aw_plank",width/32,
                                 16-dot(grain,(x,y,0))*32/width,-dot(along,(x,y,0))/(scale*2),
                                 grain,along,scale*2) if normalize(f.normal)[2]>0.99 else f
                            for f in plank.faces)
        boards.append(plank)
        stats["planks"] += 1
    return pots,boards


def undergrowth(rng, survey, stats, limit=100):
    """Fern and grass clumps where walls meet the damp paving."""
    clumps,roots,seen = [],[],0
    for key in survey.planes:
        axis,wall,sign = key
        spans = survey.planes[key]
        first,last = min(r[0] for r in spans),max(r[2] for r in spans)
        u = first+rng.uniform(8,60)
        while u<last-10 and seen<limit:
            d = rng.uniform(7,13)
            p = [0,0,-470]
            p[axis],p[1-axis] = wall+d*sign,u
            for start in (-470,-520):
                p[2] = start
                name = survey.zone(axis,wall,sign,u,start)
                if name is None or survey.solid.occupied(tuple(p)):
                    continue
                floor = survey.drop(*p,limit=-660)
                if floor is None or not survey.solid.occupied(tuple(p[i]-d*sign*1.2 if i==axis else p[i] if i<2 else floor+8 for i in range(3))):
                    continue
                w = rng.uniform(22,40)
                rng.uniform(0,pi),rng.uniform(0,1),rng.uniform(0,1)   # keeps later props in place
                seen += 1
                if all(abs(p[0]-x)+abs(p[1]-y)+2*abs(floor-z)>60 for x,y,z in roots):
                    found = grass_clump(survey,axis,wall,sign,u,floor,w,Random(seen*37+5),stats)
                    clumps += found
                    roots += [(p[0],p[1],floor)]*len(found)
                break
            u += rng.uniform(46,150)
    return clumps


def grass_clump(survey, axis, wall, sign, u, floor, size, rng, stats):
    """Grass rooted at the foot of a wall, arching out over the paving."""
    root = [0,0,floor-1.2]
    root[axis],root[1-axis] = wall+rng.uniform(3.5,6)*sign,u
    def level(x, y):
        return survey.solid.occupied((x,y,floor-1.5)) and not survey.solid.occupied((x,y,floor+1.5))
    # A root needs paving all round; otherwise it hangs over a step or curb.
    if not all(level(root[0]+a,root[1]+b) for a,b in ((0,0),(3,0),(-3,0),(0,3),(0,-3))):
        stats["grass_omitted"] += 1
        return []
    stats["grass"] += 1
    away = (0,sign) if axis else (sign,0)
    return [plant(root,size*0.82,away,"{aw_grass",(256,128),2,rng)]


def ruins(arena, solids):
    """Dress the finished arena; returns counts for the conversion report."""
    from collections import Counter
    stats = Counter()
    rng = Random(5591)
    frieze.rehang(arena,stats)
    survey = Survey(arena,solids)
    slats,crown = frieze.friezes(survey,stats)
    # Roots coming down the walls drape over the new stone, not through it.
    survey.world.add([*crown,*(b for group in slats for b in group)])
    alcove,drain = frieze.niche(survey,stats),frieze.grille(survey,stats)
    details = pads(survey,stats)+reveals(survey,stats)+weather.ribs(stats)
    # Loose stones would crowd the narrow slots beside the teleporter gate.
    survey.taken.append(((1632,1080,-736),(1760,1224,-576)))
    survey.taken.append(((1364,376,-608),(1516,424,-440)))
    details += weather.medallions(survey,stats)
    ragged = weather.ragged_ends(survey,solids,stats)
    pieces,stones,boulders,patches = dress_walls(survey,stats)
    ragged = {k:[b for b in ragged if round(b.interior[2]/32)%2==k] for k in (0,1)}
    boulders += ragged[0]
    details += pieces
    # Finials stand on the actual parapet surface under each position.
    for x,y in ((1880,1352),(2070,1352),(2260,1352),(2450,1352),(2240,838),(2425,945),(2560,1130),
                (1188,960),(1188,1140),(1640,1700),(1640,1980)):
        z = survey.drop(x,y,-36)
        if z is not None and -215<z<-96:
            size = next((q for q in (1.55,1.35,1.2) if all(
                abs((survey.drop(x+a*13*q,y+b*13*q,-36) or 0)-z)<2 for a in (-1,1) for b in (-1,1))),1.05)
            details += weather.finial(x,y,z,min(size,(-40-z)/66))
            stats["totems"] += 1
    from maps.awoken import vista
    wood,palms = jungle(rng,survey,stats,vista.GIANTS)
    paths = []
    wood += boughs(rng,survey,stats,paths)
    for post in vista.FIGS:
        wood += vista.strangler(Random(4242),survey,*post,stats)
    cards,lianas = weather.hangings(Random(3371),paths,stats)
    vines = weather.runners(survey,stats)
    layers,tufts = canopy(rng,stats),undergrowth(rng,survey,stats)
    giants,reeds = vista.swamp(arena,survey,Random(7710),stats)
    stats["lattice_screens"] = len(vista.screens(arena,survey))
    stats["gate_pieces"] = vista.gate(arena)
    vista.mist(arena)
    pots,boards = props(rng,survey,stats)
    # Stacked slabs interlock by a hair. In one model they would cut each other
    # to pieces, so every other course is drawn along with the pottery.
    pots += ragged[1]
    details += weather.tumbled(survey,stats)+weather.thresholds(stats)
    details += crown+drain
    boulders += alcove
    carved,lips,masked,plants,leafy = finish(arena,survey,solids,stats)
    vbars,hbars,coffers,corbels,pad_rings,pad_claws = architectural(stats)
    tufts += leafy
    details += carved
    # Isolate the salt from foliage so only the water's edge receives
    # the low, pale reflected light of the canal.
    salt = [b for b in masked if any(f.texture=="{aw_lime" for f in b.faces)]
    masked = [b for b in masked if b not in salt]+patches
    plants += cards
    arena.detail(*boards,mode="illusionary",_shadow="1")
    # Organic forms are separate nonsolid models. As world detail, every
    # angled bark plane would split the masonry and exhaust BSP29's nodes.
    # Nothing collides with them, so _hulls keeps only the drawing hull.
    def model(brushes, **keys):
        if brushes:
            arena.entity("func_illusionary",brushes=brushes,**{"_shadow":"1","_hulls":"1",**keys})
            stats["organic_models"] += 1
    # Haze lifts the jungle beyond the arena; it never falls to black outside.
    haze = {"_minlight":"142","_minlight_color":"176 228 208"}
    for group in wood:
        outside = min(b.interior[2] for b in group)<-745
        model(group,_phong="1",_phong_angle="75",**(haze if outside else {"_minlight":"30"}))
    # Stems and branches go in separate models, so no strand cuts the one it
    # grows from; a shared model needs four times the faces.
    for limbs in ([group[0] for group in vines],[b for group in vines for b in group[1::2]],[b for group in vines for b in group[2::2]]):
        cells = {}
        for limb in limbs:
            for parity,part in enumerate(alternate(limb)):
                cells.setdefault((*(int(q//256) for q in limb[0].interior[:2]),parity),[]).extend(part)
        for cell in sorted(cells):
            model(cells[cell],_phong="1",_phong_angle="75",_minlight="26")
    for vine in (part for vine in lianas for part in alternate(vine)):
        model(vine,_phong="1",_phong_angle="75",_minlight="40")
    # Pale old bark, brightened by the open water around it.
    for group in giants:
        model(group,_phong="1",_phong_angle="75",_minlight="150",_minlight_color="208 226 212")
    # Bronze takes its light from the sky behind it as well as from the court.
    from maps.awoken import idol
    for axis,center,places in weather.PASSAGES:
        for at,sign in ((min(places),-1),(max(places),1)):
            trim = weather.arch_inlays(axis,center,at,sign)
            model(trim,_minlight="49",_minlight_color="182 213 204")
            stats["arch_inlays"] += len(trim)
    for name,group in idol.idol().items():
        model(group,_phong="1",_phong_angle="50",**idol.light(name))
        stats["idol_brushes"] += len(group)
    for group in reeds:
        model(group,_mirrorinside="1",_shadow="-1",_light_twosided="1",**haze)
    # One model per palm: neighbors' leaf planes would only split each other.
    # Mirrored faces show each shell from below and through its own gaps.
    for palm in palms:
        model(palm,_mirrorinside="1",**haze)
    # One model per run: slats side by side never cut each other.
    for group in slats:
        model(group,_phong="1",_phong_angle="70",_minlight="22")
    # Masonry and pottery, batched by neighborhood so PVS still culls them.
    # Stair lips stay apart: a stud's plane grazing a lip's corner makes qbsp cut
    # a sliver there and weld the edge out of plane, which draws a bright line.
    for group,keys in ((pots,{"_phong":"1","_phong_angle":"50"}),(details,{}),(lips,{}),(stones,{}),(boulders,{"_phong":"1","_phong_angle":"70"}),
                       (vbars,{}),(hbars,{}),(coffers,{}),(corbels,{}),(pad_rings,{}),(pad_claws,{})):
        cells = {}
        for brush in group:
            cells.setdefault(tuple(int(q//512) for q in brush.interior[:2]),[]).append(brush)
        for cell in sorted(cells):
            model(cells[cell],**keys)
    model(layers,_minlight="84",_minlight_color="196 232 176")   # sunlit through
    # Decals and moss take light but never throw it on the wall they touch.
    # Hanging moss is lit through from behind; unlit it is a black cutout.
    for group,keys in ((salt,{"_minlight":"32","_minlight_color":"168 198 182"}),(masked,{}),(plants,{"_light_twosided":"1","_minlight":"46","_minlight_color":"205 230 190"})):
        cells = {}
        for brush in group:
            cells.setdefault(tuple(int(q//1024) for q in brush.interior[:2]),[]).append(brush)
        for cell in sorted(cells):
            arena.entity("func_illusionary",brushes=cells[cell],_shadow="-1",_hulls="1",**keys)
            stats["organic_models"] += 1
    cells = {}
    for blade in weather.turf(survey,solids,stats):
        cells.setdefault(tuple(int(q//512) for q in blade.interior[:2]),[]).append(blade)
    for cell in sorted(cells):
        model(cells[cell],_shadow="-1",_light_twosided="1",_minlight="44",_minlight_color="205 230 190")
    # Every cup is its own model: inside one model the outer brush would swallow
    # the leaves it surrounds. Cups shade the paving but not themselves,
    # and light passes through them, so no leaf turns into a black cutout.
    for clump in tufts:
        for leaves in clump:
            model([leaves],_mirrorinside="1",_shadow="0",_shadowworldonly="1",
                  _light_twosided="1",_minlight="34",_minlight_color="205 230 190")
    stats["ruin_brushes"] = sum(map(len,(details,lips,boards,stones,boulders,pots,layers,*tufts,*wood,*palms)))
    return dict(stats)
