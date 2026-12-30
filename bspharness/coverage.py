"""Find brush faces that qbsp left out of the drawn map, or drew twice.

A compile log says nothing when a visible face disappears between two brushes.
This compares the brushes a generator meant to show with the faces in the BSP:

    from bspharness.coverage import check
    check("out/dunes/final/dunes.bsp", dunes, lambda face: face.normal[2] > 0)

The rule picks the faces a player should see whole. Leave out sides hidden
against a neighbour, since qbsp is right to remove those. Only faces with the
brush face's own texture count; bspharness.overlaps finds flicker between models.
"""

from collections import defaultdict
from dataclasses import dataclass

from .geometry import cross, dot, normalize, vector

CELL = 64


@dataclass(frozen=True)
class Gap:
    drawn: int      # Faces found at the point: 0 is a hole, 2 or more flicker.
    texture: str
    point: tuple


def _samples(points):
    """The middle of a face and a point toward each corner, all off its symmetry lines."""
    weights = [1+0.13*(i%3)+0.017*i for i in range(len(points))]
    middle = tuple(sum(w*p[i] for w,p in zip(weights,points))/sum(weights) for i in range(3))
    return [middle]+[tuple(m+(x-m)*0.71 for m,x in zip(middle,p)) for p in points]


def _covers(face, point, near):
    if abs(dot(face.normal,vector(face.vertices[0],point)))>near:
        return False
    side = 0
    for a,b in zip(face.vertices,face.vertices[1:]+face.vertices[:1]):
        turn = dot(cross(vector(a,b),vector(a,point)),face.normal)
        if turn*side<0:
            return False
        side = turn or side
    return bool(side)


def gaps(surfaces, brushes, visible=lambda face: True, near=0.1):
    """Points on the chosen brush faces that are not drawn exactly once."""
    cells = defaultdict(list)
    for face in surfaces:
        spans = [range(int((min(p[i] for p in face.vertices)-near)//CELL),
                       int((max(p[i] for p in face.vertices)+near)//CELL)+1) for i in range(3)]
        for x in spans[0]:
            for y in spans[1]:
                for z in spans[2]:
                    cells[x,y,z].append(face)
    found = []
    for brush in brushes:
        for face in brush.faces:
            if not visible(face):
                continue
            normal = normalize(face.normal)
            for point in _samples(brush.face_vertices(face)):
                drawn = sum(other.texture.casefold()==face.texture.casefold()
                            and dot(normal,other.normal)>0.99 and _covers(other,point,near)
                            for other in cells[tuple(int(x//CELL) for x in point)])
                if drawn!=1:
                    found.append(Gap(drawn,face.texture,tuple(round(x,1) for x in point)))
    return found


def check(path, brushes, visible=lambda face: True):
    from .bsp import BSP
    from .seams import bsp_surfaces
    found = gaps(bsp_surfaces(BSP(path)),brushes,visible)
    if found:
        raise ValueError(f"{len(found)} points are not drawn exactly once, first: {found[0]}")
