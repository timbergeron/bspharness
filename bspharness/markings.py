"""Check painted floor lines in a compiled BSP against their regulation layout.

Court lines and lane markings have exact widths and positions, and a rule can
also say that a line must not exist. A contract lists the only rectangles one
texture may cover:

    {"scale": 32, "markings": [{"name": "court lines", "texture": "bv_line",
      "boxes": [[[-8, -4], [-7.95, 4]], ...]}]}

Boxes are XY corners multiplied by scale, so they can be written in metres.
Run: python3 -m bspharness.markings MAP.bsp CONTRACT.json
"""

import json
from math import hypot, isfinite
from pathlib import Path
import sys

from .overlaps import _area, _clip

UP = (0,0,1)


def _half_perimeter(polygon):
    return sum(hypot(a[0]-b[0],a[1]-b[1]) for a,b in zip(polygon,(*polygon[1:],polygon[0])))/2


def _boxes(marking, scale):
    result = []
    for low,high in marking["boxes"]:
        low,high = (tuple(float(x)*scale for x in p) for p in (low,high))
        if len(low)!=2 or len(high)!=2 or not all(map(isfinite,(*low,*high))) or low[0]>=high[0] or low[1]>=high[1]:
            raise ValueError(f"{marking['name']}: a box needs finite [min, max] XY corners")
        for a,b in result:
            if all(min(high[i],b[i])-max(low[i],a[i])>1e-6 for i in (0,1)):
                raise ValueError(f"{marking['name']}: boxes overlap; butt them together instead")
        result.append((low,high))
    if not result:
        raise ValueError(f"{marking['name']}: expected at least one box")
    return result


def check_markings(surfaces, contract):
    """List paint outside its boxes and boxes that are not fully painted.

    Compares areas seen from above, so sloped ground and lines that qbsp split
    or merged are fine. An edge may be off by tolerance (default 0.05 units).
    """
    errors = []
    scale = contract.get("scale",1)
    if not contract["markings"]:
        raise ValueError("Expected at least one marking")
    for marking in contract["markings"]:
        name,tolerance = marking["name"],marking.get("tolerance",0.05)
        boxes = _boxes(marking,scale)
        painted = [0]*len(boxes)
        frames = [((a[0],a[1],0),(b[0],a[1],0),(b[0],b[1],0),(a[0],b[1],0)) for a,b in boxes]
        for face in surfaces:
            if face.texture.casefold()!=marking["texture"].casefold() or face.normal[2]<0.1:
                continue
            flat = tuple((p[0],p[1],0) for p in face.vertices)
            inside = 0
            for i,frame in enumerate(frames):
                shared = _clip(flat,frame,UP)
                if shared:
                    area = abs(_area(shared,UP))
                    inside += area
                    painted[i] += area
            stray = abs(_area(flat,UP))-inside
            if stray>tolerance*_half_perimeter(flat):
                spans = " ".join(f"{axis} {min(p[i] for p in flat):g}..{max(p[i] for p in flat):g}" for i,axis in enumerate("xy"))
                errors.append(f"{name}: face {face.index} has {stray:.1f} square units outside every box ({spans})")
        for (low,high),frame,area in zip(boxes,frames,painted):
            missing = (high[0]-low[0])*(high[1]-low[1])-area
            if missing>tolerance*_half_perimeter(frame):
                errors.append(f"{name}: box {low}..{high} is missing {missing:.1f} square units of paint")
    return errors


def main(argv=None):
    from .bsp import BSP
    from .seams import bsp_surfaces
    argv = sys.argv[1:] if argv is None else argv
    if len(argv)!=2:
        print("usage: python3 -m bspharness.markings MAP.bsp CONTRACT.json",file=sys.stderr)
        return 2
    try:
        errors = check_markings(bsp_surfaces(BSP(argv[0])),json.loads(Path(argv[1]).read_text()))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(f"markings: {exc!r}",file=sys.stderr)
        return 2
    print("\n".join(errors) if errors else "All markings match")
    return bool(errors)


if __name__=="__main__":
    sys.exit(main())
