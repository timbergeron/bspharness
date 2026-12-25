"""Assemble the original temple atlases into repeating Quake materials with FFmpeg."""

import hashlib
import inspect
import json
import shutil
import subprocess
import zipfile

from bspharness.assets import files as runtime_files

from bspharness import lighting_recipe
from bspharness.pipeline import ROOT, digest
from maps.awoken import masonry
from maps.awoken.materials import make_materials, record

MASTERS = ROOT/"assets/awoken/temple"
WAD = ROOT/"assets/wads/awoken-temple.wad"


def quadrant(x, y, size=512):
    # Exclude the atlas dividers and the neighboring quadrant's filter footprint.
    return f"crop=610:610:{8+627*x}:{8+627*y},scale={size}:{size}:flags=lanczos,format=gbrp"


def pquad(x, y, size=512):
    # 1024x1024 2x2 parity atlases; inset 6px from each border and midline.
    return f"crop=500:500:{6+512*x}:{6+512*y},scale={size}:{size}:flags=lanczos,format=gbrp"


def mirror():
    """Continuous periodic tile from a single atlas cell, including its corners."""
    return ("split[a][b];[b]hflip[c];[a][c]hstack,split[d][e];"
            "[e]vflip[f];[d][f]vstack")


def jungle_panorama(sources, target):
    """Render the 8K panorama from five detailed views and the original mist."""
    from maps.awoken.materials import SKY_ANGLES
    # FFmpeg cubemap faces, before the horizontal flip used by Quake.
    order = ("bk", "ft", "up", "dn", "rt", "lf")
    base = MASTERS/sources["jungle"]["file"]
    inputs = ["-i", base]
    graph = ["[0:v]format=gbrp,split=6" + "".join(f"[ref{i}]" for i in range(6))]
    # At each border both views converge to the same spherical reference.
    # The smoothstep ends with zero slope and preserves full center detail.
    fade = "clip((min(min(X,W-1-X),min(Y,H-1-Y))-2)/144,0,1)"
    for i,face in enumerate(order):
        yaw,pitch = SKY_ANGLES[face]
        view = (f"[ref{i}]v360=input=e:output=flat:w=1254:h=1254:h_fov=90:v_fov=90:"
                f"yaw={yaw}:pitch={pitch}:interp=lanczos")
        if face=="dn":
            graph.append(view+f"[f{i}]")
            continue
        index = len(inputs)//2
        inputs.extend(["-i", MASTERS/sources["jungle_"+face]["file"]])
        # Match low-frequency fog and exposure to the common reference.
        # Keep fine branches from each new view without a bright seam.
        graph.extend([view+f",split[edge{i}][a{i}]",
                      f"[{index}:v]format=gbrp,split[detail{i}][b{i}]",
                      f"[a{i}]gblur=sigma=18:steps=3[low{i}]",
                      f"[b{i}]gblur=sigma=18:steps=3[blur{i}]",
                      f"[low{i}][blur{i}]blend=all_expr='128+0.82*(A-B)'[delta{i}]",
                      f"[detail{i}][delta{i}]blend=all_expr='clip(A+B-128,0,255)'[match{i}]",
                      f"[edge{i}][match{i}]blend=all_expr='st(0,{fade});"
                      f"A+(B-A)*ld(0)*ld(0)*(3-2*ld(0))'[f{i}]"])
    graph.append("".join(f"[f{i}]" for i in range(6))+
                 "xstack=inputs=6:layout=0_0|w0_0|w0+w0_0|0_h0|w0_h0|w0+w0_h0,"
                 "v360=input=c3x2:in_forder=rludfb:output=e:w=8192:h=4096:interp=lanczos,"
                 "format=rgb24")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*inputs,
                    "-filter_complex",";".join(graph),"-frames:v","1",target],check=True)


def build_temple():
    sources = json.loads((ROOT/"maps/awoken/temple.json").read_text())["sources"]
    for entry in sources.values():
        path = MASTERS/entry["file"]
        if not path.is_file() or digest(path) != entry["sha256"]:
            raise ValueError(f"Missing or modified temple master: {path}")
    output = MASTERS/"surfaces"
    output.mkdir(exist_ok=True)
    # Geometry iterations reuse a finished bake only if every input is the
    # same and the WAD and all runtime images still match their hashes.
    folder = ROOT/"maps/awoken"
    inputs = [digest(folder/n) for n in ("temple.py","masonry.py","glyphs.py","materials.py","runtime.py","temple.json")]
    inputs += [digest(ROOT/"assets/palette.lmp"), digest(ROOT/"bspharness/wad.py")]
    stamp = output/"bake.json"
    report = WAD.with_suffix(".json")
    if stamp.is_file() and WAD.is_file() and report.is_file():
        metadata = json.loads(report.read_text())
        if (json.loads(stamp.read_text()) == {"inputs":inputs,"wad":digest(WAD),"report":digest(report)}):
            try:
                runtime_files(metadata["runtime_root"], metadata["runtime_files"])
                return WAD
            except ValueError:
                pass
    files = {}

    def bake(name, atlas, graph=None, extra=None):
        source = MASTERS/sources[atlas]["file"]
        target = output/(name+".png")
        if graph:
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                            "-i", source, *(["-i",MASTERS/sources[extra]["file"]] if extra else []), "-filter_complex", graph, "-frames:v", "1", target],
                           check=True)
        else:
            shutil.copy2(source, target)
        files[name] = {**record(target), "file": target.name}

    # Coursed stone, paving, foliage, canal water and glow masks are composited.
    for name in masonry.compose(MASTERS, output):
        target = output/(name+".png")
        files[name] = {**record(target), "file": target.name}
    # Damp, darker olive-brown roots so they integrate under shadowed eaves.
    bake("aw_roots","roots","format=rgba,eq=brightness=-0.10:contrast=1.08:saturation=0.72,"
         "colorchannelmixer=rr=0.86:gg=0.92:bb=0.82:aa=1")
    # Weathered monolithic pillar scroll relief (isolate central carved band).
    bake("aw_coil","parity_relief","crop=304:500:104:6,scale=512:512:flags=lanczos,format=gbrp,hue=s=0.88,eq=brightness=-0.04:contrast=0.92")
    # Sculpted 3D weathered limestone stepped-key fret frieze with verdigris recesses.
    bake("aw_fret","parity_bronze","crop=500:340:6:574,scale=768:512:flags=lanczos,format=gbrp,hue=s=0.88,eq=brightness=-0.03:contrast=0.95")
    # Deeply recessed moody vertical fluted bronze/stone frieze.
    bake("aw_flute","parity_relief",pquad(1,1)+",hue=s=0.82,eq=brightness=-0.04:contrast=0.96")
    bake("aw_salt","frieze",quadrant(0,1)+",hue=s=0.75,split[l][r];[r]hflip[rr];[l][rr]hstack")
    # Cool pale-mint misty jungle daylight behind crisp dark stepped fretwork.
    bake("aw_lantern","parity_bronze",pquad(0,0)+",eq=brightness=-0.01:contrast=1.02")
    # Backlighting strictly follows the bright cool-mint panes, keeping the dark
    # bronze lattice completely opaque and silhouetted like the QC passage windows.
    lantern = output/"aw_lantern_luma.png"
    subprocess.run(["ffmpeg","-loglevel","error","-y","-i",output/"aw_lantern.png",
                    "-vf","format=gray,geq=lum='clip((lum(X,Y)-112)*1.45,0,152)*(0.72+0.28*Y/H)',"
                          "format=rgb24,colorchannelmixer=rr=0.78:gg=0.98:bb=0.94",
                    "-frames:v","1",lantern],check=True)
    files["aw_lantern_luma"] = {**record(lantern), "file": lantern.name}
    bake("aw_icon","relic",quadrant(1,1)+",hue=s=0.82")
    # Deep dark oxidized iron/bronze wall drainage grille over a dark void.
    bake("aw_screen","parity_bronze",pquad(1,0)+",hue=s=0.86,eq=brightness=-0.03:contrast=1.02")
    # Weathered monolithic stone horizontal stepped-labyrinth cornice band.
    bake("aw_trim_carved","parity_relief","crop=500:312:6:612,scale=512:340:flags=lanczos,format=gbrp,"
         "hue=s=0.88,eq=brightness=-0.03:contrast=0.94,split=3[a][b][c];[b]hflip[d];[a][d][c]hstack=inputs=3")
    for name, x, y in (("aw_cliff",0,1), ("aw_metal",1,1)):
        # The bronze needs highlights that read against the iron of the idol.
        tone = {
            "aw_metal":"eq=brightness=0.055:contrast=1.19:saturation=1.22,",
        }.get(name,"")
        bake(name, "water", quadrant(x,y)+","+tone+mirror())
    # Gunmetal for the free-standing gate: the bronze plate, cooled and darkened.
    bake("aw_iron","water",quadrant(1,1)+",hue=s=0.38,eq=brightness=-0.09:contrast=1.06,"
         "colorchannelmixer=rr=0.62:gg=0.70:bb=0.82,"+mirror())
    bake("aw_fall", "water", quadrant(1,0)+",scale=256:512,"+mirror())
    bake("aw_vine_dense", "ivy")
    bake("aw_vine_sparse", "ivy", "hflip,scale=1254:850,pad=1254:1254:0:0:color=black@0")
    # Bring the horizon up around the outer rooms and diffuse the dark canopy.
    bake("aw_sky", "jungle","eq=brightness=0.095:contrast=0.90:saturation=0.81")
    # Preserve the original indexed sky in the WAD. The high-resolution
    # panorama supplies only the external sky and leaves the BSP untouched.
    hd = output/"jungle-8k.png"
    projected = output/"panorama.json"
    # The 8K composite depends only on the masters and this assembly code.
    key = [sources[n]["sha256"] for n in sorted(sources) if n.startswith("jungle")]
    key.append(hashlib.sha256(inspect.getsource(jungle_panorama).encode()).hexdigest())
    if not (hd.is_file() and projected.is_file() and
            json.loads(projected.read_text()) == {"key":key,"sha256":digest(hd)}):
        jungle_panorama(sources, hd)
        projected.write_text(json.dumps({"key":key,"sha256":digest(hd)}))
    files["jungle_hd"] = {**record(hd), "file": hd.name}
    result = make_materials(output=WAD, sources=output, metadata={"sources":files},
                            recipe_sha256=digest(__file__))
    stamp.write_text(json.dumps({"inputs":inputs,"wad":digest(WAD),"report":digest(report)}))
    return result


def temple_lighting():
    # A high sun finds gaps in the leaf canopy; the sky fill stays misty teal-cyan.
    # Deeper interior shade with brighter exterior daylight contrast matches QC Awoken.
    return lighting_recipe(sun=415, sky=225, minlight=19, bounce=3, dirt=0.66,
                           sun_angles=(35,-66,0), sun_color=(255,244,218), sky_color=(140,226,236))



def texture_pack(output=ROOT/"dist/awoken-temple-textures.zip"):
    """Check the complete replacement set against the reviewed MAP's paths."""
    metadata = json.loads(WAD.with_suffix(".json").read_text())
    expected = json.loads((ROOT/"maps/awoken/baseline.json").read_text())["runtime_assets"]
    records = {p:r for p,r in metadata["runtime_files"].items() if p in expected}
    if metadata["recipe_sha256"] != digest(__file__) or records.keys() != expected.keys():
        raise ValueError("Regenerate the temple materials and check the Awoken replacement paths")
    images = runtime_files(metadata["runtime_root"], records)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, image in images.items():
            if records[name]["texture"] != expected[name]["texture"]:
                raise ValueError(f"Unexpected Awoken replacement: {name}")
            archive.write(image, name)
        archive.writestr("temple-textures.json", json.dumps(records, indent=2))
        archive.write(ROOT/"maps/awoken/TEMPLE.md", "README.md")
    return output


if __name__ == "__main__":
    print(build_temple())
    print(texture_pack())
