"""Slatted friezes, slotted posts, a blocked-up niche and a floor grille.

The original crowns its court walls with tall bands of upright half-round
slats, held between stone rails and broken by carved posts. The recovered
beams carry them here. Everything is nonsolid dressing, shallower than the
player hull can reach, so routes and hulls stay as they were.
"""

from dataclasses import replace
from random import Random

from bspharness import Material, box
from bspharness.geometry import Brush, Face
from maps.awoken.geometry import plane
from maps.awoken.weather import BRONZE, MOSSY, TRIM, WORN, boulder

IRON = Material("aw_iron",repeat=(128,128),projection="axial_wrap")

# Beam faces over the courts: axis, front, side, extent, foot and head. A run
# names its slotted posts where a finial stands on the parapet above them.
RUNS = (
    (0,1184,1,864,1248,-320,-192,(960,1140)),
    (0,1184,1,1536,1984,-320,-192,()),
    (0,2048,1,1824,2208,-320,-192,()),
    (0,1632,-1,1544,2176,-320,-192,(1700,1980)),
    (1,1344,-1,1792,2368,-320,-192,(1880,2070,2260)),
    (1,1504,1,2368,2784,-320,-192,()),
    (1,1248,-1,512,1056,-288,-160,()),
    (0,512,1,1344,1856,-288,-160,()),
    (0,672,-1,1344,1568,-288,-160,()),
    (0,928,-1,640,896,-288,-160,()),
    (1,2112,-1,1312,1440,-320,-192,()),
)
HALF = 14          # half the width of a post
STAND = 9          # ivy and roots hang clear of the slats
PITCH = 11.5
INSET = 0.6        # an end post never shares a plane with the wall's corner


def posts(run):
    """Post centers: both ends, every finial, then evenly between them."""
    _,_,_,u0,u1,_,_,slotted = run
    fixed = [u0+HALF+INSET,*slotted,u1-HALF-INSET]
    result = [fixed[0]]
    for a,b in zip(fixed,fixed[1:]):
        parts = max(1,round((b-a)/170))
        result += [a+(b-a)*i/parts for i in range(1,parts+1)]
    return result


def bays(run):
    """Clear intervals between posts; ivy covers every other one."""
    centers = posts(run)
    return [(a+HALF,b-HALF,(i+RUNS.index(run))%2==0) for i,(a,b) in enumerate(zip(centers,centers[1:]))]


def _at(axis, front, sign, u, d, z):
    return (front+d*sign,u,z) if axis==0 else (u,front+d*sign,z)


def _clip(brush, axis, a, b):
    """The part of a card between two positions along its wall, or None."""
    along = 1-axis
    low,high = min(p[along] for p in brush.vertices),max(p[along] for p in brush.vertices)
    if low>=b-0.5 or high<=a+0.5:
        return None
    if low>=a-0.01 and high<=b+0.01:
        return brush
    faces = list(brush.faces)
    for limit,s in ((a,-1),(b,1)):
        if low<a and s<0 or high>b and s>0:
            n = tuple(s if i==along else 0 for i in range(3))
            faces.append(plane(n,tuple(limit if i==along else 0 for i in range(3)),"skip"))
    piece = Brush.from_planes(faces)
    return Brush.from_planes(f for f in piece.faces if len(piece.face_vertices(f))>=3)


def _shift(brush, offset):
    """Move a card off its wall; its image is fixed along the wall already."""
    return Brush.from_planes(replace(f,points=tuple(tuple(x+d for x,d in zip(p,offset)) for p in f.points))
                             for f in brush.faces)


def rehang(arena, stats):
    """Lift ivy and root cards off the friezes; leave some bays bare.

    Ivy ends behind a post wherever a bay is bare, never in a straight cut.
    """
    def treat(brush):
        names = {str(f.texture) for f in brush.faces}
        ivy = any(n.startswith("{aw_vine") for n in names)
        if not ivy and "{aw_roots" not in names:
            return (brush,)
        for run in RUNS:
            axis,front,sign,u0,u1,z0,z1,_ = run
            v = brush.vertices
            near = min((p[axis]-front)*sign for p in v)
            far = max((p[axis]-front)*sign for p in v)
            if not (-2.5<=near and far<16 and max(p[2] for p in v)>z0+20):
                continue
            if max(p[1-axis] for p in v)<=u0+0.5 or min(p[1-axis] for p in v)>=u1-0.5:
                continue
            offset = tuple(STAND*sign if i==axis else 0 for i in range(3))
            if not ivy:
                stats["frieze_roots"] += 1
                return (_shift(brush,offset),)
            pieces = [_clip(brush,axis,-9999,u0),_clip(brush,axis,u1,9999)]
            for a,b,green in bays(run):
                part = _clip(brush,axis,a-HALF+2,b+HALF-2) if green else None
                if part:
                    pieces.append(_shift(part,offset))
                    stats["frieze_ivy"] += 1
            return tuple(p for p in pieces if p)
        return (brush,)
    arena.details = [p for b in arena.details for p in treat(b)]
    arena.entities = [(keys,brushes if keys["classname"].startswith("trigger_") else
                       tuple(p for b in brushes for p in treat(b))) for keys,brushes in arena.entities]


def slat(axis, front, sign, u, half, z0, z1, texture, depth=5.2):
    """One half-round upright; only the facets that can be seen are textured."""
    outline = [(-half,-1),(-half,0.6),(-half*0.55,depth),(half*0.55,depth),(half,0.6),(half,-1)]
    center = _at(axis,front,sign,u,depth/2,(z0+z1)/2)
    faces = [Face(tuple(_at(axis,front,sign,u+q,d,z) for q,d in outline[:3]),"skip").oriented(center) for z in (z0,z1)]
    for i in range(6):
        (a,c),(b,d) = outline[i],outline[(i+1)%6]
        points = (_at(axis,front,sign,u+a,c,z0),_at(axis,front,sign,u+b,d,z0),_at(axis,front,sign,u+a,c,z1))
        faces.append(Face(points,texture if i in (1,2,3) else "skip").oriented(center))
    return Brush.from_planes(faces)


def _slab(axis, front, sign, u0, u1, z0, z1, d1, texture=TRIM, face=None, d0=-1):
    low,high = sorted((front+d0*sign,front+d1*sign))
    bounds = (low,u0,z0,high,u1,z1) if axis==0 else (u0,low,z0,u1,high,z1)
    side = (("west","east"),("south","north"))[axis][sign>0]
    return box(*bounds,texture=texture,**({side:face} if face else {}))


def carved_post(axis, front, sign, u, z0, z1):
    """A plain post with one framed pair of glyphs, capped above and below."""
    s = lambda *a,**k: _slab(axis,front,sign,*a,**k)
    middle,half = (z0+z1)/2,27
    anchor = [0,0,middle+half]
    anchor[1-axis] = u-7.5
    glyphs = Material("aw_cartouche",repeat=(15,4*half),anchor=tuple(anchor))
    pieces = [s(u-HALF,u+HALF,z0+6,z1-7,9),s(u-HALF-3,u+HALF+3,z1-7,z1,14),s(u-HALF-3,u+HALF+3,z0,z0+6,14),
              s(u-7.5,u+7.5,middle-half,middle+half,11.3,BRONZE,glyphs)]
    for a,b in ((-10.5,-7.5),(7.5,10.5)):
        pieces.append(s(u+a,u+b,middle-half,middle+half,13.2))
    for z in (middle-half-3.5,middle+half):
        pieces.append(s(u-10.5,u+10.5,z,z+3.5,13.2))
    return pieces


def slotted_post(axis, front, sign, u, z0, z1):
    """Dark upright slots, one over another, under a parapet finial."""
    s = lambda *a,**k: _slab(axis,front,sign,*a,**k)
    pieces = [s(u-HALF-3,u+HALF+3,z1-7,z1,14)]
    count = max(2,round((z1-7-z0)/52))
    step = (z1-7-z0)/count
    for i in range(count):
        low = z0+i*step
        pieces += [s(u-HALF-2,u+HALF+2,low,low+5,14),                    # ledge
                   s(u-HALF,u+HALF,low+5,low+13,11,WORN),                # sill block
                   s(u-HALF,u+HALF,low+step-6,low+step,11,WORN)]         # lintel
        for a,b in ((-HALF,-5.5),(5.5,HALF)):
            pieces.append(s(u+a,u+b,low+13,low+step-6,11,WORN))
        pieces.append(s(u-5.5,u+5.5,low+13,low+step-6,0.8,IRON))
    return pieces


def friezes(survey, stats):
    """Rails, slats and posts for every run; returns slat groups and stone."""
    rng = Random(9021)
    groups,stone,claims = [],[],[]
    for run in RUNS:
        axis,front,sign,u0,u1,z0,z1,slotted = run
        low,high = z0+36,z1-17
        slats = []
        def clear(a, b, c, d, depth):
            return survey.free(*survey.bounds(axis,front,sign,a,b,c,d,0.1,depth))
        for u in posts(run):
            if not clear(u-HALF-3,u+HALF+3,z0+24,z1-0.5,12):
                stats["frieze_posts_omitted"] += 1
                continue
            foot = z0+22
            if u in slotted:
                # A slotted post runs on down the wall as far as it is clear.
                foot = next((z for z in range(z0-72,z0+22,8)
                             if survey.open(axis,front,sign,u-HALF-3,u+HALF+3,z,z0+20,12)),foot)
                stone += slotted_post(axis,front,sign,u,foot,z1)
            else:
                stone += carved_post(axis,front,sign,u,foot,z1)
            claims.append((axis,front,sign,u-HALF-3,u+HALF+3,foot,z1,14))
            stats["frieze_posts"] += 1
        for a,b,_ in bays(run):
            count = max(1,round((b-a)/PITCH))
            step = (b-a)/count
            for i in range(count):
                left,right = a+i*step,a+(i+1)*step
                if not clear(left,right,z0+22,z1-4,6):
                    stats["frieze_slats_omitted"] += 1
                    continue
                # A few have lost an end and show the dark bed behind them.
                bottom,top = low-1,high+1
                if rng.random()<0.03:
                    bottom += rng.uniform(8,26)
                elif rng.random()<0.03:
                    top -= rng.uniform(8,30)
                texture = MOSSY if rng.random()<0.45 else WORN
                slats.append(slat(axis,front,sign,(left+right)/2,step/2-0.35,bottom,top,texture))
            if clear(a,b,z0+22,z1-4,9):
                stone += [_slab(axis,front,sign,a,b,low-13,low-3,9),_slab(axis,front,sign,a,b,low-3,low,6.5,MOSSY),
                          _slab(axis,front,sign,a,b,high,high+10,9)]
                stats["frieze_rails"] += 1
            claims.append((axis,front,sign,a,b,z0+22,z1,10))
        stats["frieze_slats"] += len(slats)
        groups.append(slats)
    # Neighbors in a run touch, so nothing is claimed until all of it stands.
    for claim in claims:
        survey.claim(*claim)
    return groups,stone


# Rough blocks closing the alcove in the armor pool: x range, z range and the
# wall plane behind. The slot into the next room stays open for shots.
NICHE = (
    (737,781,-737,-711,1312,8),(782,837,-737,-712,1308,9),(838,895,-737,-713,1308,6),
    (737,761,-708,-682,1312,5),(762,812,-710,-681,1308,8),(813,857,-711,-682,1308,10),
    (737,776,-681,-651,1320,9),(777,799,-680,-650,1320,5),(737,799,-650,-634,1320,10),
    (737,789,-633,-604,1320,8),(801,846,-631,-603,1312,9),(847,895,-631,-604,1312,6),
    (737,765,-603,-575,1304,6),(766,799,-603,-577,1304,9),(801,842,-602,-576,1312,8),(843,895,-602,-575,1312,10),
    (737,799,-574,-546,1304,8),(801,860,-575,-546,1312,6),(861,895,-574,-546,1312,9),
)


def niche(survey, stats):
    """Tumbled masonry packed into the alcove, no two courses alike."""
    pieces = []
    for i,(x0,x1,z0,z1,wall,depth) in enumerate(NICHE):
        stone = boulder((x0+0.4,wall-depth,z0+0.4),(x1-0.4,wall+14,z1-0.4),4.2+(i*7%5)*0.5,WORN,MOSSY)
        pieces.append(stone)
    # One has slipped into the slot.
    pieces.append(boulder((866,1302,-680.5),(893,1324,-663),4,WORN,MOSSY))
    survey.taken.append(((736,1280,-737),(896,1322,-545)))
    stats["niche_blocks"] += len(pieces)
    return pieces


# The top half and middle row; the lower half is the same turned about.
KEYS = ("###################",
        "#.....#.....#.....#",
        "#.###.#.###.#.###.#",
        "#.#.#.#.#.#.#...#.#",
        "#.#.###.#.#.#####.#",
        "#.#.....#.#.....#.#")
GRILLE = (1840,540,-608)
CELL = 7


def pattern():
    return (*KEYS,*(row[::-1] for row in KEYS[-2::-1]))


def bars(rows):
    """Merge a pattern into the fewest straight, nonoverlapping bars."""
    left = {(r,c) for r,row in enumerate(rows) for c,q in enumerate(row) if q=="#"}
    result = []
    def run(r, c, dr, dc):
        cells = []
        while (r,c) in left:
            cells.append((r,c))
            r,c = r+dr,c+dc
        return cells
    while left:
        best = max((run(r,c,*d) for r,c in left for d in ((0,1),(1,0))),key=lambda q:(len(q),[-x for p in q[:1] for x in p]))
        left -= set(best)
        result.append((best[0][1],best[0][0],best[-1][1]+1,best[-1][0]+1))
    return result


def grille(survey, stats):
    """A framed bronze key-pattern drain set flush in the corridor paving."""
    x,y,z = GRILLE
    rows = pattern()
    w,h = CELL*len(rows[0]),CELL*len(rows)
    x0,y1 = x-w/2,y+h/2
    x1,y0 = x0+w,y1-h
    # Stepped stone kerb and bronze rebate frame around the recessed iron bed.
    frame,lip = 5.0,1.8
    pieces = [
        box(x0,y0,z-1,x1,y1,z+0.25,texture="skip",top=IRON),
        box(x0-frame,y1+lip,z-1,x1+frame,y1+frame,z+1.35,texture=TRIM),
        box(x0-frame,y0-frame,z-1,x1+frame,y0-lip,z+1.35,texture=TRIM),
        box(x0-frame,y0-lip,z-1,x0-lip,y1+lip,z+1.35,texture=TRIM),
        box(x1+lip,y0-lip,z-1,x1+frame,y1+lip,z+1.35,texture=TRIM),
        box(x0-lip,y1,z-1,x1+lip,y1+lip,z+1.0,texture=BRONZE),
        box(x0-lip,y0-lip,z-1,x1+lip,y0,z+1.0,texture=BRONZE),
        box(x0-lip,y0,z-1,x0,y1,z+1.0,texture=BRONZE),
        box(x1,y0,z-1,x1+lip,y1,z+1.0,texture=BRONZE),
    ]
    inset = 0.45
    for a,b,c,d in bars(rows):
        pieces.append(box(x0+a*CELL+inset,y1-d*CELL+inset,z+0.25,
                          x0+c*CELL-inset,y1-b*CELL-inset,z+1.05,texture=BRONZE))
    survey.taken.append(((x0-frame-2,y0-frame-2,z),(x1+frame+2,y1+frame+2,z+12)))
    stats["floor_grille_bars"] += len(pieces)-9
    return pieces
