"""Package Awoken with matching movement, actual DM, and reviewed camera evidence."""

import argparse
import json
import re
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from bspharness.overlaps import check as check_overlaps
from bspharness.pipeline import digest, package, verified_build


def edition(stem):
    """Recognize historical vortex suffixes and ordinary arena names."""
    match=re.fullmatch(r"awoken(_vortex)?(_b\d+)?",stem)
    if not match:
        raise ValueError("Expected awoken or awoken_vortex, optionally with a _bN version")
    return bool(match[1]),"awoken"+(match[2] or "")


def release_source(stem, manifest):
    """A versioned arena ships with its effects under one public name."""
    legacy,base=edition(stem)
    if legacy:
        raise ValueError(f"Generate the particle map as {base} before packaging")
    config=f"particles/map_{stem}.cfg"
    if ("entity_update" not in manifest or
            manifest["runtime_assets"].get(config,{}).get("kind")!="fte_particles"):
        raise ValueError(f"Release requires the particle build with {config}")
    source=Path(manifest["source"]).resolve()
    if source.name!=stem+".map" or not source.is_relative_to(ROOT/"src"):
        raise ValueError("Expected a matching Awoken source inside src/")
    return source.with_suffix("")


def release(bsp, movement, deathmatch, cameras, review, output):
    bsp=Path(bsp).resolve()
    manifest=verified_build(bsp)
    # Showcase is final plus 8-unit luxels and light-grid BSPX data. Both keep
    # full VIS, 4x4 supersampling and the classic external LIT.
    if manifest["profile"] not in ("final","showcase"):
        raise ValueError("Awoken release packaging requires a full-VIS final or showcase build")
    src=release_source(bsp.stem,manifest)
    if digest(src.with_suffix(".map"))!=manifest["source_sha256"]:
        raise ValueError("Current Awoken source must match the packaged build")
    parent=verified_build(Path(manifest["entity_update"]["reference_bsp"]))
    arena=Path(parent["source"]).resolve().with_suffix("")
    if not arena.is_relative_to(ROOT/"src") or edition(arena.name)[0]:
        raise ValueError("Expected the original arena bake in src/")
    recipe=json.loads((bsp.with_suffix(".particles.json")).read_text())
    if (parent!=json.loads((bsp.parent/"inherited-build.json").read_text())
            or digest(arena.with_suffix(".map"))!=parent["source_sha256"]
            or recipe["source_sha256"]!=parent["source_sha256"]
            or recipe["generator_sha256"]!=digest(ROOT/"maps/awoken/particles.py")
            or recipe["runtime_assets"]!=manifest["runtime_assets"]
            or digest(src.with_suffix(".assets.json"))!=manifest["assets_manifest_sha256"]):
        raise ValueError("Regenerate the particle map from the current verified arena")
    conversion=json.loads(arena.with_suffix(".conversion.json").read_text())
    if conversion["generator_sha256"]!=digest(ROOT/"maps/awoken/build.py"):
        raise ValueError("Regenerate Awoken after changing its conversion recipe")
    art=None
    temple=conversion.get("style")=="temple"
    art_root=ROOT/"assets/awoken"
    wad=ROOT/"assets/wads/awoken.wad"
    if temple:
        art_root=art_root/"temple"
        wad=wad.with_name("awoken-temple.wad")
    if conversion.get("style") in ("video","temple"):
        art=json.loads((ROOT/"maps/awoken"/("temple.json" if temple else "art.json")).read_text())
        for source in art["sources"].values():
            if digest(art_root/source["file"])!=source["sha256"]:
                raise ValueError("Modified original texture source")
        if (digest(wad)!=conversion["art_wad_sha256"] or
                digest(ROOT/"maps/awoken/polish.py")!=conversion["polish_sha256"] or
                digest(ROOT/"maps/awoken/geometry.py")!=conversion["geometry_sha256"]):
            raise ValueError("Modified polish geometry or texture WAD; regenerate and rebuild")
        if temple and any(conversion.get(name+"_sha256")!=digest(ROOT/f"maps/awoken/{name}.py")
                          for name in ("ruins","details","masonry","vista","weather","glyphs","idol","frieze")):
            raise ValueError("Ruin geometry or masonry layout changed; regenerate and rebuild")
        if temple:
            check_overlaps(bsp)
        texture_manifest=json.loads(wad.with_suffix(".json").read_text())
        if temple and texture_manifest.get("recipe_sha256")!=digest(ROOT/"maps/awoken/temple.py"):
            raise ValueError("Temple material assembly changed; regenerate and rebuild")
        if any(r.get("runtime_generator_sha256")!=digest(ROOT/"maps/awoken/runtime.py")
               for r in texture_manifest["runtime_files"].values()):
            raise ValueError("Runtime texture compatibility generator evidence is stale")
        if (texture_manifest["generator_sha256"]!=digest(ROOT/"maps/awoken/materials.py") or
                texture_manifest["wad_sha256"]!=conversion["art_wad_sha256"]):
            raise ValueError("Texture generator evidence is stale")
    paths={"movement":Path(movement),"deathmatch":Path(deathmatch),"cameras":Path(cameras)}
    reports={k:json.loads(p.read_text()) for k,p in paths.items()}
    for name,report in reports.items():
        if (not report.get("passed") or report.get("bsp_sha256")!=digest(bsp)
                or report.get("artifacts")!=manifest["artifacts"]):
            raise ValueError(f"{name} QA must pass and match the BSP and LIT")
        if report.get("runtime_assets",{})!=manifest.get("runtime_assets",{}):
            raise ValueError(f"{name} QA must match every external runtime texture")
    if conversion.get("runtime_assets",{})!=parent.get("runtime_assets",{}):
        raise ValueError("Current runtime texture recipe differs from the build")
    expected={r["name"]:r for r in json.loads(arena.with_suffix(".routes.json").read_text())}
    actual={r["name"]:r for r in reports["movement"]["routes"]}
    if set(actual)!=set(expected) or any(not actual[n]["passed"] or actual[n]["specification"]!=s
                                        for n,s in expected.items()):
        raise ValueError("Movement report must cover the complete current Awoken route specification")
    if reports["deathmatch"]["physics"]["mode"]!="stock deathmatch":
        raise ValueError("Supply an actual deathmatch spawn/item audit")
    shots=reports["cameras"]["screenshots"]
    views={c["name"]:c for c in json.loads(src.with_suffix(".cameras.json").read_text())}
    names=set(views)
    if (len(shots)!=len(names) or {s["camera"] for s in shots}!=names
            or any(s["view"]!=views[s["camera"]] for s in shots)):
        raise ValueError("Camera pass must contain all current Awoken views")
    reviewed=json.loads(Path(review).read_text())
    if reviewed.get("runtime_assets",{})!=manifest.get("runtime_assets",{}):
        raise ValueError("Visual review must match the external runtime textures")
    if reviewed.get("artifacts")!=manifest["artifacts"] or any(
            not reviewed.get("cameras",{}).get(n,{}).get("accepted") for n in names):
        raise ValueError("Review must accept every camera for these exact artifacts")
    for shot in shots:
        if (digest(shot["file"])!=shot["sha256"] or
                reviewed["cameras"][shot["camera"]].get("sha256")!=shot["sha256"]):
            raise ValueError("A reviewed screenshot was modified")
    archive=package(bsp,output,ROOT/"maps/awoken/credits.txt",paths["cameras"])
    with zipfile.ZipFile(archive,"a",compression=zipfile.ZIP_DEFLATED) as z:
        z.write(paths["movement"],"qa/movement.json")
        z.write(paths["deathmatch"],"qa/deathmatch.json")
        z.write(review,"qa/visual-review.json")
        z.write(ROOT/"maps/awoken/reference.json","reference.json")
        for filename in ("PARTICLES.md","particles.py","particle_build.py","particle_preview.py"):
            z.write(ROOT/"maps/awoken"/filename,"source/recipe/"+filename)
        # The complete editable MAP already includes all particle entities.
        # Keep the parent bake's conversion evidence separate from its sidecars.
        z.write(arena.with_suffix(".conversion.json"),"source/recipe/geometry.conversion.json")
        for suffix in ("routes.json","cameras.json","assets.json"):
            path=src.with_suffix("."+suffix)
            if path.exists():z.write(path,"source/"+path.name)
        for shot in shots:z.write(shot["file"],f"screenshots/{shot['camera']}.png")
        for filename in ("temple.py","ruins.py","details.py","masonry.py","vista.py","weather.py","glyphs.py","idol.py","frieze.py","temple.json","TEMPLE.md","build.py","materials.py","runtime.py","polish.py","geometry.py","review.py","package.py",
                         "art.json","art-v1.json","baseline.json","README.md","POLISH.md","GEOMETRY.md","TEXTURES.md","TEXTURE_BRIEF.md"):
            z.write(ROOT/"maps/awoken"/filename,"source/recipe/"+filename)
        for baseline in sorted((ROOT/"maps/awoken/baselines").glob("*.json")):
            z.write(baseline,"source/recipe/baselines/"+baseline.name)
        if art:
            for source in art["sources"].values():
                z.write(art_root/source["file"],"source/art/"+source["file"])
            z.write(wad,"source/wads/"+wad.name)
            z.write(wad.with_suffix(".json"),"source/wads/"+wad.stem+".json")
    # Also provide directly usable files next to the archive.
    folder=archive.with_suffix("");folder.mkdir(parents=True,exist_ok=True)
    (folder/"maps").mkdir(exist_ok=True)
    for suffix in (".bsp",".lit"):
        shutil.copy2(bsp.with_suffix(suffix),folder/"maps"/(bsp.stem+suffix))
        # Earlier releases used loose map files; remove the obsolete copies.
        (folder/(bsp.stem+suffix)).unlink(missing_ok=True)
    from bspharness.assets import stage
    if manifest.get("runtime_assets"):
        stage(bsp.parent/"runtime",manifest["runtime_assets"],folder)
    shutil.copy2(ROOT/"maps/awoken/credits.txt",folder/"README.txt")
    print(archive)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bsp",type=Path,default=ROOT/"out/awoken-b3/awoken_b3.bsp")
    for name in ("movement","deathmatch","cameras","review"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--output",type=Path,default=ROOT/"dist/awoken_b3.zip")
    args=parser.parse_args()
    release(**vars(args))
