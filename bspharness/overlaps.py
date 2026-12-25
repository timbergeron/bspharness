"""Find surfaces that share one plane and would flicker through each other.

qbsp removes coincident faces inside a model, never between two models. A
nonsolid dressing piece flush with the wall it covers therefore draws twice at
the same depth. Run: python3 -m bspharness.overlaps MAP.bsp
"""

from collections import defaultdict
from dataclasses import dataclass
import sys

from .geometry import dot

HIDDEN = ("trigger","clip","skip","hint","origin")
CELL = 64


@dataclass(frozen=True)
class Overlap:
    area: float
    gap: float
    models: tuple
    textures: tuple
    center: tuple


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def _area(polygon, normal):
    total = 0
    for p,q in zip(polygon[1:],polygon[2:]):
        total += dot(_cross(tuple(x-y for x,y in zip(p,polygon[0])),tuple(x-y for x,y in zip(q,polygon[0]))),normal)
    return total/2


def _clip(polygon, frame, normal):
    """The part of one convex polygon inside another, seen along normal."""
    if _area(frame,normal)<0:
        frame = frame[::-1]
    for a,b in zip(frame,(*frame[1:],frame[0])):
        inward = _cross(normal,tuple(y-x for x,y in zip(a,b)))
        side = [dot(tuple(x-y for x,y in zip(p,a)),inward) for p in polygon]
        kept = []
        for i,(p,s) in enumerate(zip(polygon,side)):
            q,t = polygon[(i+1)%len(polygon)],side[(i+1)%len(polygon)]
            if s>=0:
                kept.append(p)
            if s*t<0:
                kept.append(tuple(x+(y-x)*s/(s-t) for x,y in zip(p,q)))
        polygon = kept
        if len(polygon)<3:
            return ()
    return tuple(polygon)


def overlaps(surfaces, gap=0.12, minimum=40):
    """Same-facing surfaces of different models within gap units, largest first.

    Pairs with one texture are left out: with shared world alignment both draw
    the same picture, so nothing can be seen to flicker.
    """
    found,cells,compared = [],defaultdict(list),set()
    visible = [s for s in surfaces if s.texture not in HIDDEN]
    for index,face in enumerate(visible):
        low,high = ([f(p[i] for p in face.vertices) for i in range(3)] for f in (min,max))
        spans = [range(int(a//CELL),int(b//CELL)+1) for a,b in zip(low,high)]
        turn = tuple(round(x*50) for x in face.normal)
        for x in spans[0]:
            for y in spans[1]:
                for z in spans[2]:
                    group = cells[x,y,z,turn]
                    for other in group:
                        base = visible[other]
                        if (other,index) in compared or base.model==face.model or base.texture==face.texture:
                            continue
                        compared.add((other,index))
                        if dot(base.normal,face.normal)<0.9999:
                            continue
                        level = dot(base.normal,base.vertices[0])
                        if min(abs(dot(base.normal,p)-level) for p in face.vertices)>=gap*4:
                            continue
                        shared = _clip(face.vertices,base.vertices,base.normal)
                        if not shared:
                            continue
                        distance = max(abs(dot(base.normal,p)-level) for p in shared)
                        area = abs(_area(shared,base.normal))
                        if distance<gap and area>=minimum:
                            center = tuple(round(sum(p[i] for p in shared)/len(shared),1) for i in range(3))
                            found.append(Overlap(round(area,1),round(distance,3),(base.model,face.model),
                                                 (base.texture,face.texture),center))
                    group.append(index)
    return sorted(found,key=lambda o:(-o.area,o.center))


def check(path):
    from .bsp import BSP
    from .seams import bsp_surfaces
    found = overlaps(bsp_surfaces(BSP(path)))
    if found:
        raise ValueError(f"{len(found)} overlapping surfaces would flicker, first: {found[0]}")
    return 0


if __name__ == "__main__":
    from .bsp import BSP
    from .seams import bsp_surfaces
    results = overlaps(bsp_surfaces(BSP(sys.argv[1])))
    for item in results:
        print(item)
    print(len(results),"overlapping surfaces")
    sys.exit(bool(results))
