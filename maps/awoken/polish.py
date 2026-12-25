"""Recessed relief assemblies with modeled stone surrounds, without collision."""

from dataclasses import replace
from heapq import heappop, heappush
from math import cos, pi, sin, sqrt

from bspharness import Material
from bspharness.geometry import Brush, Face, dot, normalize, vector
from bspharness.kits import prism
from maps.awoken.geometry import Solids, plane


def unroll(brushes):
    """Give angled masonry its true scale and carry it around the corners.

    World projection stretches a 45-degree wall by 1.41. Angled vertical faces
    get tangent axes instead, with one phase per plane. Phases spread outward
    from the square walls (whose U is x+y) through shared vertical edges, tallest
    edge first, so a stone runs on across one corner of a buttress and through
    every facet of a curved wall. Returns the number of planes and those reached.
    """
    planes,buckets,corners,faces = [],{},{},[]
    for brush in brushes:
        for index,face in enumerate(brush.faces):
            if face.material is None or face.material.projection!="axial_wrap":
                continue
            n = normalize(face.normal)
            if abs(n[2])>1e-5:
                if max(map(abs,n))<0.99999:
                    faces.append((brush,index,None))
                continue
            d = dot(n,face.points[1])
            near = buckets.setdefault((round(n[0],2),round(n[1],2)),[])
            ident = next((i for i in near if abs(planes[i][0][0]-n[0])+abs(planes[i][0][1]-n[1])<4e-4
                          and abs(planes[i][1]-d)<0.05),None)
            if ident is None:
                ident = len(planes)
                near.append(ident)
                square = min(abs(n[0]),abs(n[1]))<1e-6
                u,_ = replace(face.material,projection="surface").axes(n)
                planes.append((n,d,square,u))
            if not planes[ident][2]:
                faces.append((brush,index,ident))
            verts = brush.face_vertices(face)
            low,high = min(p[2] for p in verts),max(p[2] for p in verts)
            for p in (min(verts,key=lambda p:dot(p,planes[ident][3])),max(verts,key=lambda p:dot(p,planes[ident][3]))):
                corners.setdefault((round(p[0],1),round(p[1],1)),[]).append((ident,p,low,high))
    links = {}
    for touching in corners.values():
        for a,p,low,high in touching:
            for b,_,bottom,top in touching:
                overlap = min(high,top)-max(low,bottom)
                if a!=b and overlap>=8:
                    links.setdefault(a,[]).append((overlap,b,p))
    phases,queue = {},[]
    def spread(ident):
        for overlap,other,p in links.get(ident,()):
            heappush(queue,(-overlap,other,ident,p))
    for ident,(_,_,square,_) in enumerate(planes):
        if square:
            spread(ident)
    while queue:
        _,ident,source,p = heappop(queue)
        if planes[ident][2] or ident in phases:
            continue
        here = p[0]+p[1] if planes[source][2] else dot(p,planes[source][3])+phases[source]
        phases[ident] = here-dot(p,planes[ident][3])
        spread(ident)
    changes = {}
    for brush,index,ident in faces:
        material = brush.faces[index].material
        shift = phases.get(ident,0)/material.repeat[0]%1 if ident is not None else 0
        changes.setdefault(id(brush),(brush,{}))[1][index] = replace(
            material,projection="surface",phase=(shift,material.phase[1]))
    for brush,materials in changes.values():
        brush.faces = tuple(replace(f,texture=materials[i],material=None) if i in materials else f
                            for i,f in enumerate(brush.faces))
    return dict(mapped=sum(not p[2] for p in planes),joined=len(phases))


def gate_clasps(axis, wall, center, mid, half_width, rise):
    """Shared silhouette on both gates. The clasps belong to the non-solid trim."""
    iron = Material("aw_iron",repeat=(128,128),projection="axial_wrap")
    bronze = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
    outward = -1 if axis==0 else 1
    def relief(profile,back,front,material):
        depths = sorted((wall+outward*back,wall+outward*front))
        return prism([(center+u,mid+z) for u,z in profile],*depths,axis,material)

    pieces = []
    for side in (-1,1):
        def wing(points):
            return [(side*(half_width+u),v) for u,v in points]
        pieces.append(relief(wing([(-9,-1),(-2,-7),(13,-9),(18,-5),(18,6),(10,9),(-3,5)]),-6,4.5,iron))
        pieces.append(relief(wing([(-6,-1),(5,-3),(14,-2),(14,2),(5,3)]),4.5,6,bronze))
    crown = [(-10,15),(-8,0),(0,-12),(8,0),(10,15)]
    pieces.append(relief([(u,rise+z) for u,z in crown],-5,6.5,iron))
    pieces.append(relief([(0,rise-8),(4,rise+3),(0,rise+12),(-4,rise+3)],6.5,8,bronze))
    return pieces


def coping(path,stone,metal):
    """A dressed lip and flush bronze stringer with a shared mitre at each turn."""
    normals = [normalize((q[1]-p[1],p[0]-q[0],0)) for p,q in zip(path,path[1:])]
    edges = []
    for p,a,b in zip(path,[normals[0],*normals],[*normals,normals[-1]]):
        scale = 1+dot(a,b)
        edges.append([tuple(p[i]+d*(a[i]+b[i])/scale for i in (0,1)) for d in (-6,1,3)])
    for a,b in zip(edges,edges[1:]):
        yield prism([a[0],b[0],b[1],a[1]],-576,-574,2,stone)
        yield prism([a[1],b[1],b[2],a[2]],-577,-574.5,2,metal)


def gate_keys():
    """Whole key motifs inlaid on the three front bevels of the teleporter.

    The bevels are 22.6 wide and mitred. Panels stop short of the mitres, so
    no motif is cropped, and the bronze behind them forms the frame.
    """
    pieces,r = [],sqrt(0.5)
    for y,side in ((1192,1),(1112,-1)):
        along,out = (r,-side*r),(-r,-side*r)
        corner = lambda s,o: (1680+along[0]*s+out[0]*o,y+along[1]*s+out[1]*o)
        face = Material("aw_glyph",repeat=(16,48),anchor=(*corner(-8,0.6),-628),projection="surface")
        brush = prism((corner(-8,0.6),corner(8,0.6),corner(8,-0.6),corner(-8,-0.6)),-724,-628,2,"aw_metal")
        brush.faces = tuple(replace(f,texture=face,material=None) if dot(normalize(f.normal),(*out,0))>0.999 else f
                            for f in brush.faces)
        pieces.append(brush)
    # Tilted a hair past 45 degrees: a tie would project this as a ceiling.
    c,s = 0.7115,0.70269
    corner = lambda q,o: (1680+s*q-c*o,-616-c*q-s*o)
    face = Material("aw_light",repeat=(64,16),anchor=(corner(-8,0.7)[0],1120,corner(-8,0.7)[1]),projection="surface")
    brush = prism((corner(-8,0.7),corner(8,0.7),corner(8,-0.7),corner(-8,-0.7)),1120,1184,1,"aw_metal")
    brush.faces = tuple(replace(f,texture=face,material=None) if dot(normalize(f.normal),(-c,0,-s))>0.999 else f
                        for f in brush.faces)
    return (*pieces,brush)


# Foot of the first riser, uphill direction, lateral limits, floor below the
# flight, then rise, run and number of steps. Lateral is measured to the left
# of the uphill direction.
_D = sqrt(0.5)
FLIGHTS = (
    ("quad to lightning",(608,1344),(1,0),(0,192),-544,16,32,4),
    ("rocket terrace, diagonal",(1136,1136),(_D,_D),(-864*_D,-544*_D),-608,16,80*_D,4),
    ("rocket terrace, straight",(1600,1056),(0,1),(-160,0),-544,16,64,4),
    ("banana landing",(1696,1856),(-1,0),(-192,0),-608,16,64,2),
    ("canal ledge",(1040,1824),(0,-1),(0,16),-576,16,32,6),
    ("quad landing",(320,1312),(0,1),(-192,0),-576,16,32,2),
)


def stair_ramps():
    """Invisible player clip laid across the nosings of every walked flight.

    Clip exists only in the player hulls. Steps are drawn unchanged, and
    shots, grenades and gibs still meet them. The foot starts one tread before
    the first riser, so the slope never lifts a player above a step's edge.
    """
    ramps = []
    for _,(x,y),(dx,dy),(right,left),floor,rise,run,count in FLIGHTS:
        def at(along, across, z):
            return (x+dx*along-dy*across,y+dy*along+dx*across,z)
        foot,top,height = -run,run*(count-1),rise*count
        a,b = ([at(foot,q,floor),at(top,q,floor+height),at(top,q,floor)] for q in (right,left))
        faces = [Face(tuple(a),"clip"),Face(tuple(b),"clip"),
                 Face((a[0],a[1],b[1]),"clip"),Face((a[1],a[2],b[2]),"clip"),Face((a[2],a[0],b[0]),"clip")]
        middle = tuple(sum(p[i] for p in (*a,*b))/6 for i in range(3))
        ramps.append(Brush(faces,middle))
    return tuple(ramps)


def _panel_position(verts, boundary, world, n, axis, across):
    """Stay centered when possible, otherwise try nearby half-course offsets."""
    lo = [min(p[i] for p in verts) for i in range(3)]
    hi = [max(p[i] for p in verts) for i in range(3)]
    if hi[across]-lo[across] < 160 or hi[2]-lo[2] < 176:
        return None
    center = tuple((a+b)/2 for a,b in zip(lo,hi))
    offsets = sorted(((u,v) for u in (0,-32,32,-64,64) for v in (0,-32,32,-64,64)),
                     key=lambda uv: (uv[0]**2+uv[1]**2, abs(uv[0])))
    for du,dz in offsets:
        p = list(center)
        p[across] += du
        p[2] += dz
        if not (600 < p[0] < 2350 and 700 < p[1] < 2150 and -660 < p[2] < -320):
            continue
        corners = [tuple(p[i]+(u if i==across else v if i==2 else 0)
                         for i in range(3)) for u in (-42,42) for v in (-78,78)]
        if any(dot(q,vector(c,o)) > 1e-5 for c in corners for q,o in boundary):
            continue
        # Reserve a clear sightline in front of the eight-unit rim as well
        # as the physical relief. A separate lintel can mask the upper panel.
        low,high = list(map(min,zip(*corners))),list(map(max,zip(*corners)))
        low[axis],high[axis] = sorted(p[axis]+n[axis]*d for d in (0.05,32))
        if not world.intersects_box(low,high):
            return tuple(p)
    return None


def carvings(arena, solids, limit=12):
    # Include visible compiler details and brush models in the clearance
    # check. The opaque support list deliberately omits these during profiling.
    blockers = [b for keys,brushes in arena.entities
                if not keys["classname"].startswith("trigger_") for b in brushes
                if any(f.texture not in ("clip","skip","trigger") for f in b.faces)]
    world = Solids(dict.fromkeys([*solids,*blockers]))
    planes = [[(normalize(f.normal), f.points[1]) for f in b.faces] for b in solids]
    candidates = []
    for brush, boundary in zip(solids, planes):
        for face in brush.faces:
            if face.texture != "aw_stone":
                continue
            n = normalize(face.normal)
            if abs(n[2]) > 1e-6 or min(abs(n[0]), abs(n[1])) > 1e-6:
                continue
            verts = brush.face_vertices(face)
            axis = 0 if abs(n[0]) > 0.99 else 1
            across = 1-axis
            p = _panel_position(verts,boundary,world,n,axis,across)
            if p is None:
                continue
            candidates.append((sum((p[i]-t)**2 for i,t in enumerate((1408,1500,-480))),p,n,axis,across))
    placed = []
    for _,p,n,axis,across in sorted(candidates):
        if any(sqrt(sum((a-b)**2 for a,b in zip(p,q))) < 192 for q in placed):
            continue
        def ring(depth,width,height):
            return [tuple(p[i]+(n[i]*depth if i==axis else u if i==across else v)
                          for i in range(3)) for u,v in ((-width,-height),(width,-height),
                                                        (width,height),(-width,height))]
        back,front = ring(-0.5,36,68),ring(1,32,64)
        anchor = list(p);anchor[across]-=32;anchor[2]+=64
        panel = Material("aw_panel",repeat=(64,128),anchor=tuple(anchor))
        trim = Material("aw_trim", repeat=(128,128), projection="axial_wrap")
        faces = [Face(tuple(back[:3]),trim),Face(tuple(front[:3]),panel)]
        faces.extend(Face((back[i],back[(i+1)%4],front[(i+1)%4]),trim) for i in range(4))
        arena.detail(Brush(faces,tuple(p[i]+n[i]*0.25 for i in range(3))),
                     mode="illusionary",_shadow="1")
        # Four convex stone frame pieces leave the carved center recessed
        # seven units behind the rim. This is modeled depth, not a painted bevel.
        outer = [(p[across]+u,p[2]+v) for u,v in ((-40,-76),(40,-76),(40,76),(-40,76))]
        inner = [(p[across]+u,p[2]+v) for u,v in ((-32,-64),(32,-64),(32,64),(-32,64))]
        low,high = sorted((p[axis]-n[axis]*0.5,p[axis]+n[axis]*8))
        for i in range(4):
            j=(i+1)%4
            rim=prism((outer[i],outer[j],inner[j],inner[i]),low,high,axis,trim)
            # Both bevels meet the mitres at the same fraction of their
            # length, even where the wider sill joins the thinner jamb.
            side = across if i%2 else 2
            sign = 1 if i in (1,2) else -1
            width = 8 if side==across else 12
            cuts = []
            for direction,edge in ((1,outer),(-1,inner)):
                point = list(p)
                point[axis] += n[axis]*6
                point[side] = edge[i][0 if side==across else 1]
                normal = list(n)
                normal[side] = direction*sign*8/width
                cuts.append(plane(normalize(normal),tuple(point),trim))
            rim = Brush.from_planes((*rim.faces,*cuts))
            arena.detail(rim,mode="illusionary",_shadow="1")
        placed.append(p)
        if len(placed) == limit:
            break
    return placed


def temple_details(arena):
    """Shallow nonblocking architectural layers on surveyed port wall planes."""
    from bspharness import box
    trim = Material("aw_trim",repeat=(128,128),projection="axial_wrap")
    bronze = Material("aw_metal",repeat=(128,128),projection="axial_wrap")
    pieces = []

    def panel(axis,wall,sign,center,bottom,top,width,name,rows=1):
        """A deeply framed panel with corbelled sill brackets and stepped cornice hood."""
        side = (("west","east"),("south","north"))[axis][sign>0]
        def slab(u0,u1,z0,z1,depth,finish=trim,face=None):
            low,high=sorted((wall-sign,wall+depth*sign))
            left,right=center+u0,center+u1
            bounds=(low,left,z0,high,right,z1) if axis==0 else (left,low,z0,right,high,z1)
            pieces.append(box(*bounds,texture=finish,**({side:face} if face else {})))
        r=width/2
        anchor=[0,0,top]
        anchor[1-axis]=center-r
        inset=Material(name,repeat=(width,(top-bottom)/rows),anchor=tuple(anchor))
        slab(-r,r,bottom,top,3,bronze,inset)
        slab(-r-6,-r,bottom,top,7)
        slab(r,r+6,bottom,top,7)
        # Projecting sill with twin sculpted console brackets beneath it.
        slab(-r-9,r+9,bottom-8,bottom,9)
        slab(-r-6,r+6,bottom-11,bottom-8,6,bronze)
        if width >= 30 and bottom > -710:
            for side_sign in (-1,1):
                u0,u1 = sorted((side_sign*(r+5),side_sign*(r-2)))
                slab(u0,u1,bottom-16,bottom-8,7.5)
        # Stepped overhanging cornice hood with recessed bronze drip band.
        slab(-r-9,r+9,top,top+3,9)
        slab(-r-11,r+11,top+3,top+9,11)
        slab(-r-7,r+7,top+9,top+12,7,bronze)

    # West side of the main court. Stop above the lower passage lintel.
    for y in (964,1204):
        panel(0,1184,1,y,-514,-334,48,"aw_cartouche")
    panel(0,1184,1,1084,-482,-378,104,"aw_icon")
    for y in (964,1204):
        pieces.append(box(1183,y-18,-560,1190,y+18,-525,texture=trim))
    # Pilasters and drainage screens in the bridge room and lower canal.
    for x in (2072,2328):
        panel(1,1344,-1,x,-576,-432,56,"aw_screen")
    panel(1,1344,-1,2200,-552,-392,40,"aw_cartouche")
    panel(1,1248,-1,1456,-450,-344,70,"aw_flute")
    panel(1,1536,1,1008,-708,-580,52,"aw_screen")
    panel(0,736,1,1540,-712,-584,52,"aw_screen")
    panel(0,1184,1,1810,-552,-356,49,"aw_cartouche")

    # Short mineral-stained plinths just above the water. Stop each run at
    # a surveyed door edge, without bridging passages or crossing a pad.
    for y0,y1 in ((896,1024),(1760,1856)):
        pieces.append(box(1183,y0,-735,1188,y1,-706,texture=trim))
        pieces.append(box(1183,y0,-706,1190,y1,-701,texture=bronze))
    for x0,x1 in ((960,1056),(1056,1184)):
        pieces.append(box(x0,1756,-735,x1,1761,-706,texture=trim))
    # Two concentric stone rebates follow the six-sided rocket opening on both sides,
    # crowned with tapered keystones, base plinth shoes, and flush thresholds.
    def outline(d):
        return [(704-d,-608),(704-d,-512),(736-d/2,-448+d),
                (800+d/2,-448+d),(832+d,-512),(832+d,-608)]
    def arch_craft(axis,wall,sign,center):
        # Tapered trapezoidal keystone wedge + bronze clasp at arch crown.
        lo,hi=sorted((wall-sign,wall+13*sign))
        key=((center-11,-451),(center+11,-451),(center+16,-419),(center-16,-419))
        pieces.append(prism(key,lo,hi,axis,trim))
        lo_b,hi_b=sorted((wall+11*sign,wall+14.5*sign))
        clasp=((center-6,-447),(center+6,-447),(center+8,-424),(center-8,-424))
        pieces.append(prism(clasp,lo_b,hi_b,axis,bronze))
        # Stepped base plinth shoes outside the clear 128u doorway opening.
        lo_s,hi_s=sorted((wall-sign,wall+12.5*sign))
        for side_sign in (-1,1):
            u0,u1=sorted((center+side_sign*68,center+side_sign*93))
            bounds=(lo_s,u0,-608,hi_s,u1,-584) if axis==0 else (u0,lo_s,-608,u1,hi_s,-584)
            pieces.append(box(*bounds,texture=trim))
            bounds_b=(lo_s,u0,-584,hi_s,u1,-580) if axis==0 else (u0,lo_s,-584,u1,hi_s,-580)
            pieces.append(box(*bounds_b,texture=bronze))
        # Flush stone threshold slab + dark bronze centerline strip.
        lo_t,hi_t=sorted((wall-2*sign,wall+10*sign))
        t_bounds=(lo_t,center-64,-608.5,hi_t,center+64,-606.8) if axis==0 else (center-64,lo_t,-608.5,center+64,hi_t,-606.8)
        pieces.append(box(*t_bounds,texture=trim))
        lo_c,hi_c=sorted((wall+3*sign,wall+5*sign))
        c_bounds=(lo_c,center-64,-608.5,hi_c,center+64,-606.4) if axis==0 else (center-64,lo_c,-608.5,center+64,hi_c,-606.4)
        pieces.append(box(*c_bounds,texture=bronze))
    for wall,sign in ((1056,1),(928,-1)):
        for inner,outer,depth,finish in ((0,5,4,bronze),(5,22,10,trim),(22,26,5,bronze)):
            a,b=outline(inner),outline(outer)
            lo,hi=sorted((wall-sign,wall+depth*sign))
            for i in range(5):
                pieces.append(prism((a[i],a[i+1],b[i+1],b[i]),lo,hi,0,finish))
        arch_craft(0,wall,sign,768)
        panel(0,wall,sign,768,-409,-361,48,"aw_plaque")
        side="east" if sign>0 else "west"
        lo,hi=sorted((wall,wall+13*sign))
        for y in (688,848):
            pieces.append(box(lo,y-12,-537,hi,y+12,-513,texture=trim,
                              **{side:Material("aw_plaque",repeat=(24,24),anchor=(wall,y-12,-513))}))
    # Match the two faces of the eastern gateway. Its spring line and
    # shoulders are the same as the rocket entrance, rotated a quarter turn.
    for wall,sign in ((1344,-1),(1504,1)):
        for inner,outer,depth,finish in ((0,5,4,bronze),(5,22,10,trim),(22,26,5,bronze)):
            a,b=outline(inner),outline(outer)
            lo,hi=sorted((wall-sign,wall+depth*sign))
            for i in range(5):
                section=tuple((u+1728,z) for u,z in (a[i],a[i+1],b[i+1],b[i]))
                pieces.append(prism(section,lo,hi,1,finish))
        arch_craft(1,wall,sign,2496)
        panel(1,wall,sign,2496,-405,-357,48,"aw_coil")

    # Both ranks of the power-up colonnade. The stepped feet project six
    # units at most, leaving the same traversable gaps and lift trajectory.
    for x,first in ((496,1360),(304,1040)):
        for y in range(first,1841,160):
            for r,lo,hi,finish in ((22,-544,-513,trim),(20,-513,-508,bronze),
                                   (19,-356,-350,bronze),(22,-350,-330,trim),(25,-330,-320,trim)):
                pieces.append(box(x-r,y-r,lo,x+r,y+r,hi,texture=finish))
            coil=Material("aw_coil",repeat=(20,36),anchor=(0,y-10,-360))
            pieces.append(box(x+15,y-10,-504,x+20,y+10,-360,texture=bronze,east=coil))
            for dy in (-13,10):
                pieces.append(box(x+15,y+dy,-508,x+22,y+dy+3,-356,texture=trim))

    # Follow each change in heading with a whole number of motifs. Offset
    # inwards from the parapet edge and recess the bronze between stone lips.
    def band(p,q,lo,hi,n,name="aw_fret",depth=4):
        dx,dy=q[0]-p[0],q[1]-p[1]
        length=sqrt(dx*dx+dy*dy)
        def offset(pos,d):
            return (pos[0]-dy*d/length,pos[1]+dx*d/length)
        def strip(z0,z1,d,face=None):
            shape=(offset(p,d),offset(q,d),offset(q,-1),offset(p,-1))
            b=prism(shape,z0,z1,2,trim)
            if face:
                b.faces=tuple(Face(f.points,face) if i==2 else f for i,f in enumerate(b.faces))
            pieces.append(b)
        strip(lo,hi,depth,Material(name,repeat=(length/n,hi-lo),anchor=(*p,hi),projection="surface"))
        for z in (lo-4,hi):
            strip(z,z+4,depth+3)
    gallery = [(2272,832),(2432,928),(2496,992),(2592,1152),(2624,1312)]
    for p,q,n in zip(gallery,gallery[1:],(3,2,3,3)):
        band(p,q,-604,-580,n)
    pieces.extend(coping(gallery,trim,bronze))
    band((1600,1248),(1312,1248),-508,-484,6)
    band((512,1856),(512,1344),-315,-293,8)
    # Diagonal recesses along the inside of the banana bend.
    for p,q in (((2304,1632),(2368,1504)),((2176,1760),(2304,1632)),((2048,1824),(2176,1760))):
        def at(t):
            return tuple(a+(b-a)*t for a,b in zip(p,q))
        band(at(0.34),at(0.66),-578,-474,1,"aw_screen")
        for t in (0.30,0.66):
            x,y=at(t)
            u,v=at(t+0.04)
            length=sqrt((u-x)**2+(v-y)**2)
            dx,dy=(y-v)*7/length,(u-x)*7/length
            pieces.append(prism(((x,y),(u,v),(u+dx,v+dy),(x+dx,y+dy)),-582,-470,2,bronze))
        band(p,q,-436,-372,3,"aw_flute")
    # Stairs, bridge and the return into the upper gallery.
    for y in (866,1016,1166):
        panel(0,1760,-1,y,-474,-364,56,"aw_screen")
    for y in (792,940,1092,1236):
        pieces.append(box(1749,y-12,-544,1761,y+12,-316,texture=trim))
        panel(0,1749,-1,y,-393,-333,12,"aw_coil",3)
    band((1760,1248),(1760,800),-312,-254,7,"aw_flute")
    for x in (1392,1520):
        panel(1,1248,-1,x,-462,-302,22,"aw_coil",5)
    # The bridge portal repeats the stair pier rhythm on both approaches.
    for x in (1360,1552):
        for y,sign in ((1408,-1),(1536,1)):
            lo,hi=sorted((y-sign,y+sign*5))
            coil=Material("aw_coil",repeat=(20,32),anchor=(x-10,0,-336))
            pieces.append(box(x-10,lo,-464,x+10,hi,-336,texture=bronze,
                              **{"north" if sign>0 else "south":coil}))
            # One unit of embed keeps the return off the recovered bevel.
            low,high=sorted((y-sign,y+sign*7))
            for z in (-480,-336):
                pieces.append(box(x-19,low,z,x+19,high,z+16,texture=trim))
    band((1376,1536),(1536,1536),-316,-292,3)
    band((1536,1408),(1376,1408),-316,-292,3)
    for z,top in ((-576,-540),(-352,-320)):
        pieces.append(box(1403,859,z,1445,901,top,texture=trim))
    for z,top in ((-540,-535),(-357,-352)):
        pieces.append(box(1406,862,z,1442,898,top,texture=bronze))
    pieces.append(box(1412,859,-534,1436,865,-358,texture=bronze,
                      south=Material("aw_coil",repeat=(24,44),anchor=(1412,0,-358))))
    # Milled plinths, bronze reveal collars and capitals on the bare rotated
    # exterior colonnade shafts in lightning and banana, matching quad's rhythm.
    def rot_ring(cx,cy,half,deg,lo,hi,finish):
        rad=deg*pi/180; c,s=cos(rad),sin(rad)
        pts=[(cx+u*c-v*s,cy+u*s+v*c) for u,v in ((-half,-half),(half,-half),(half,half),(-half,half))]
        return prism(pts,lo,hi,2,finish)
    for cx,cy,deg,foot,head in ((2448,1904,45,-608,-384),(2576,1712,30,-512,-384),
                                (2352,880,30,-576,-320),(2544,1072,-30,-576,-320),
                                (2704,992,-30,-576,-320)):
        plinth=22 if head-foot>=200 else 16
        for r,lo,hi,finish in ((21,foot,foot+plinth,trim),(19.2,foot+plinth,foot+plinth+4.5,bronze),
                               (19.2,head-18.5,head-14,bronze),(21,head-14,head-6,trim),(22.5,head-6,head,trim)):
            pieces.append(rot_ring(cx,cy,r,deg,lo,hi,finish))
    # Stepped stone sill and crown moldings framing the exterior carved towers
    # so their carved relief bands never terminate on raw box edges.
    def offset_poly(pts, d):
        out=[]
        n=len(pts)
        for i in range(n):
            a,b,c=pts[(i-1)%n],pts[i],pts[(i+1)%n]
            e1=(b[0]-a[0],b[1]-a[1]); l1=sqrt(e1[0]**2+e1[1]**2)
            e2=(c[0]-b[0],c[1]-b[1]); l2=sqrt(e2[0]**2+e2[1]**2)
            n1=(e1[1]/l1,-e1[0]/l1); n2=(e2[1]/l2,-e2[0]/l2)
            bx,by=n1[0]+n2[0],n1[1]+n2[1]
            scale=d/(bx*n1[0]+by*n1[1])
            out.append((b[0]+bx*scale,b[1]+by*scale))
        return out
    ne_tower=[(2560,2272),(2752,2080),(2880,2208),(2688,2400)]
    for d,lo,hi,finish in ((7,-508,-500,trim),(4,-500,-497,bronze),
                           (4,-372,-368,bronze),(8,-368,-358,trim),(3,-358,-352,trim)):
        pieces.append(prism(offset_poly(ne_tower,d),lo,hi,2,finish))
    nw_tower=[(240,2288),(336,2288),(368,2320),(368,2416),(336,2448),(240,2448),(208,2416),(208,2320)]
    for d,lo,hi,finish in ((7,-584,-576,trim),(4,-576,-572,bronze),
                           (4,-452,-448,bronze),(8,-448,-439,trim)):
        pieces.append(prism(offset_poly(nw_tower,d),lo,hi,2,finish))
    # Flooded passage. The southern span is open beneath the bridge.
    for y,finish in ((1508,"aw_screen"),(1632,"aw_lantern"),(1772,"aw_lantern")):
        panel(0,2016,-1,y,-708,-622,34,finish)
    panel(1,1856,-1,1868,-708,-622,36,"aw_screen")
    salt=Material("aw_salt",repeat=(160,30),anchor=(0,0,-701),projection="axial_wrap")
    for y in (1552,1744):
        pieces.append(box(1728,y-11,-600,1984,y+11,-576,texture=trim))
        pieces.append(box(1728,y-6,-606,1984,y+6,-600,texture=bronze))
        pieces.append(box(1689,y-23,-734,1734,y+23,-705,texture=salt))
        pieces.append(box(1689,y-21,-638,1732,y+21,-606,texture=trim))
    # Single sided cutouts sit just off the stone and hang from the fascia.
    for x,y,w,h,z,side in ((1186,1600,170,265,-192,"east"),(1194,1776,98,156,-192,"east"),
                           (1744,954,200,260,-192,"west"),(1736,1180,75,172,-192,"west"),
                           (2290,1331,184,208,-192,"south"),(1240,1546,200,210,-192,"north"),
                           (2368,1516,128,198,-196,"north"),(1730,1736,80,90,-576,"east")):
        size=(w,1) if side in ("north","south") else (1,w)
        root=Material("{aw_roots",repeat=(w,h),anchor=(x,y,z))
        # Half a unit clear of the plaques and bronze they hang across.
        x+=0.5*((side=="east")-(side=="west"))
        y+=0.5*((side=="north")-(side=="south"))
        pieces.append(box(x,y,z-h,x+size[0],y+size[1],z,texture="skip",**{side:root}))
    arena.detail(*pieces,mode="illusionary",_shadow="1")
    return len(pieces)
