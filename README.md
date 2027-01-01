# bspharness

A scriptable workshop for building high-quality **Quake 1 BSP maps**: describe
playable spaces in Python, generate sealed Valve 220 geometry, compile with
[ericw-tools-plus](https://github.com/timbergeron/ericw-tools-plus), inspect the BSP, and collect in-engine evidence with QSS-M.

The aim is deliberate layouts, strong architecture, readable materials,
expressive lighting, and reliable gameplay. The atrium provides a blockout;
Ember Cloister provides a stock-textured architectural reference with stairs,
arches, a gallery, fixture lighting, fixed cameras, and movement probes.
Polished gameplay maps still need art direction and playtesting.

## Screenshots

[Awoken](maps/awoken/README.md) `awoken_b1` in QSS-M. The idol, courtyard and
colonnade are frames from the map's 60 fps flythrough preview. The jump pad is
an engine screenshot. Click an image for its full size.

[![Carved idol above a waterfall, framed by ivy, roots and misty jungle](docs/screenshots/awoken-idol.png)](docs/screenshots/awoken-idol.png)

| Central courtyard | Carved colonnade | Jump-pad vortex |
| --- | --- | --- |
| [![Courtyard with a carved owl panel and a stone walkway over green water](docs/screenshots/awoken-courtyard.png)](docs/screenshots/awoken-courtyard.png) | [![Colonnade of carved stone columns with jungle behind](docs/screenshots/awoken-colonnade.png)](docs/screenshots/awoken-colonnade.png) | [![Jump pad ringed by electric-blue particle filaments in a mossy alcove](docs/screenshots/awoken-fte-vortex.png)](docs/screenshots/awoken-fte-vortex.png) |

See the [Awoken particle recipe](maps/awoken/PARTICLES.md) for the effects
and [capture provenance](docs/screenshots/provenance.json) for each image's
source, frame or camera, and hashes.

## What is in the harness

| Stage | Tools |
| --- | --- |
| Build | Rooms, architectural kits and materials in Python, compiled by pinned, [optimized compilers](#optimized-compilers) with leak, texture, lighting and size checks |
| Check the setup | `doctor` builds and validates a small room without any Quake files |
| Check the BSP | `inspect`, `seams`, `compare-bsp`, and the [overlap, coverage and floor-line checks](#check-a-compiled-map) |
| Check in the engine | `qa` runs movement probes, item and spawn audits, and fixed cameras in QSS-M; `compare-qa` pairs two camera passes |
| Import | `extract-wad`, `bsputil` decompiling and `bspharness.source` recover [textures and brushes](docs/WORKFLOW.md#recover-brush-references) from existing maps |
| Effects | [FTE particles](#author-particle-effects) and high-resolution textures, tied to the map by hash; `bind-assets` swaps them without a new bake |
| Show and ship | `bspharness.flythrough` records a [60 fps preview](#record-a-flythrough); `package` builds the release ZIP |

## First build

The harness core uses only the Python 3.10+ standard library. Building
the pinned compiler fork requires Git, CMake, a C++20 toolchain, oneTBB
and Embree 4. On macOS with Xcode installed, use
`brew install cmake tbb embree`. On Ubuntu 24.04 install `build-essential
git cmake libtbb-dev libembree-dev`. Run these commands from the repository
root.

```sh
python3 tools/bootstrap.py
python3 -m bspharness doctor
python3 examples/atrium.py
python3 -m bspharness build src/atrium.map --profile draft
python3 -m bspharness inspect out/atrium/draft/atrium.bsp
```

If you already have compilers, start with `doctor`. It checks all three
executable paths, then builds and validates a small room with generated
textures. It needs no Quake assets or engine. A successful check removes
the temporary room. A failed compile keeps the inputs and logs under
`out/doctor-*/` and exits with a nonzero status. Use the same `--qbsp-dir`
and `--lighting-dir` overrides for both `doctor` and `build`.

For final lighting or the extended QSS-M lighting formats:

```sh
python3 -m bspharness build src/atrium.map --profile final
python3 -m bspharness build src/atrium.map --profile showcase
```

`draft` uses fast VIS; `final` uses full VIS, 4x4 light sampling, and external
plus embedded colored lighting. `showcase` also bakes 8-unit luxels, HDR, and
a lightgrid. `mono` keeps standard grayscale BSP lighting and discards the
colored sidecar. Large maps explicitly select `--format bsp2`.

QuakeSpasm is the support base, so BSP2 and protocol 666 or 999 are fine for
detailed maps. Use `--max-faces` and `--max-clipnodes` to catch runaway brush
splitting, not to hold a map to BSP29 limits.

## Optimized compilers

Builds use [ericw-tools-plus](https://github.com/timbergeron/ericw-tools-plus)
for qbsp, vis and light by default. It is a fork of
[ericw-tools](https://github.com/ericwa/ericw-tools) tuned for compile speed.
The fork's own benchmarks, run on an Apple M1 Pro with the CPU backend, show:

| Tool | Speed against upstream |
| --- | --- |
| `light` | About 2.1 times faster on two large maps |
| `vis` | About 1.4 times faster |
| `qbsp` | 1.4 to 2.5 times faster, with the larger gains on bigger maps |

Its `bsputil --decompile` also restores texture alignment and clip brushes
more faithfully, which helps when recovering an existing map. The fork has an
optional Metal GPU mode for macOS. The harness profiles do not turn it on.

Bootstrap builds native Release binaries from the commit in
[`configs/tools-lock.json`](configs/tools-lock.json). The checkout, submodules
and incremental CMake build stay under `tools/cache/`. After the first
online build, `python3 tools/bootstrap.py --offline` reuses this cache.

Light runs with several threads can store the same samples in a different
order. Add `--threads 1` when you need matching file hashes.

Bootstrap also installs stable qbsp for comparison builds and for
[ornate imported maps](docs/WORKFLOW.md#compile-an-imported-map). On Apple
Silicon it compiles that target natively. Elsewhere the pinned stable
bundles require x86_64. Use `--toolchain plus` for only the fork, or
`--toolchain modern` to install the previous upstream alpha11 bundle
separately. Select overrides with `--qbsp-dir` and `--lighting-dir`.

## Original Quake textures

Use your local `pak0.pak` and `pak1.pak`. The harness extracts embedded BSP
textures into a WAD2 and optionally extracts your palette for previews:

```sh
python3 -m bspharness id-wad /path/to/id1/pak0.pak /path/to/id1/pak1.pak \
  --output assets/wads/id1.wad --palette assets/palette.lmp
python3 -m bspharness wad-preview assets/wads/id1.wad \
  --palette assets/palette.lmp --output out/textures/id1
python3 examples/atrium.py --stock-wad assets/wads/id1.wad --output src/atrium_id1.map
python3 -m bspharness build src/atrium_id1.map --profile final
```

Open `out/textures/id1/index.html` to browse the extracted textures by name.
The example also generates original development textures for light strips
and tool materials. No downloaded WAD is needed for the default blockout.

Makkon textures and skyboxes are excluded for now. Other WAD download links
are collected in [the texture catalog](docs/TEXTURES.md). PAKs, WADs,
palettes, compiler binaries, and generated outputs stay out of Git.

## Author maps at the room level

```python
from bspharness import Map, Palette, box, ramp

arena = Map("My map", _bounce="1", _minlight="16")
arena.room("hall", (-384, -256, 0), (384, 256, 320), Palette())
arena.room("side", (384, -128, 0), (768, 128, 192), Palette(wall="bh_accent"))
arena.entity("info_player_start", (0, 0, 24), angle="0")
arena.light((0, 0, 224), 350)
arena.write("src/my_map.map", ["assets/wads/blockout.wad"])
```

Rooms carve air from a padded solid world. Shared boundaries become
doorways, face materials come from room palettes, and sky volumes provide
sunlight openings. Details, ramps, items, lights, and brush entities add
intentional structure inside that shell. See [atrium.py](examples/atrium.py)
for a complete layout with multiple routes and vertical gameplay.

`stairs`, `arch`, `column`, `beam`, and `trim_profile` provide reusable
architectural brushes. `Map.structural` defines walking surfaces and major
partitions; `Map.detail` uses real compiler detail, with wall, fence, and
illusionary variants. Visible `fixture` lights and `lighting_recipe` provide
a starting point for daylight, bounce, and ambient occlusion. See
[the architecture guide](docs/ARCHITECTURE.md), including the 0.3 change to
`Map.detail` behavior.

```sh
python3 examples/reference_hall.py
python3 -m bspharness build src/reference_hall.map --profile final \
  --max-faces 3500 --max-clipnodes 5000
```

This example requires the local stock WAD. Follow
[the reference hall guide](docs/REFERENCE_HALL.md) to test six routes,
review five cameras, retain a baseline, and package the result.

## Align materials and their joins

`Material` supports texel density, physical repeat sizes, shared anchors,
and compatible texture families. Declared wall paths wrap patterns around
corners. Transition rules add doorway frames and flush floor borders
between different room materials. Builds check the compiled BSP's shared
edges and reject UV discontinuities or conflicting repeat sizes.

```sh
python3 examples/materials.py
python3 -m bspharness build src/materials_demo.map --profile final
python3 -m bspharness seams out/materials_demo/final/materials_demo.bsp
```

The diagnostic uses original generated textures, including matching 64px
and 128px tile images. See [the material guide](docs/MATERIALS.md) for API
examples, wall wrapping, trim rules, and the checks' scope. Artwork
compatibility and undeclared corners still require visual review.
The `axial_wrap` projection keeps masonry continuous around square corners.

## Check a compiled map

A clean compile can still hide visible faults. These checks read the finished
BSP and fail when they find one:

```sh
python3 -m bspharness.overlaps out/my_map/final/my_map.bsp
python3 -m bspharness.markings out/my_map/final/my_map.bsp src/my_map.markings.json
python3 -m bspharness compare-bsp shipped.bsp rebuilt.bsp --only entities
```

- `overlaps` finds surfaces of different models that share a plane and would
  flicker. Run it on any map with many brush models.
- `markings` confirms that painted floor lines have the right size and place
  and appear nowhere else.
- `compare-bsp` lists which parts of the BSP differ between two compiles.
  With `--only`, it fails if anything outside the named parts changed.
- `bspharness.coverage.check` is called from a generator. It finds ground or
  cladding faces that the compiler dropped or drew twice.

[The workflow guide](docs/WORKFLOW.md#inspect-materials-and-lighting) has
examples and the limits of each check.

## Author particle effects

Original FTE particle scripts and PNG sprites can accompany a map through
source-bound asset manifests. The harness snapshots and verifies their hashes,
stages them for engine QA, checks sprite upload dimensions, and includes the
runtime files in release packages. Use a QSS-M or FTE build with native particle
support. See [the particle guide](docs/PARTICLES.md) for authoring and verification.

The [Awoken jump-pad recipe](maps/awoken/PARTICLES.md) generates electric-blue
filaments, moving white hot spots, rising arcs, and sparse lightning from
original 512px sprites. Its entity-only helper adds visual anchors to a verified
BSP copy while preserving collision, VIS, BSP format, and lighting. Subsequent
sprite/config tuning can use `bind-assets` in a fresh build directory without
repeating the geometry or lighting bake.

Review effects in motion as well as in stills. Camera `settle_frames` controls
warmup; allow for complete paths and staggered emissions. Some unsupported
particle fields are silently ignored, so successful loading alone does not
establish that every layer or moving accent works. The guide also covers map
emitters, moving water, effects started from QuakeC, and dust over bright ground.

## Record a flythrough

```sh
python3 -m bspharness.flythrough out/my_map/final/my_map.bsp \
  --waypoints src/my_map.flythrough.json --engine /path/to/QSS-M \
  --basedir /path/to/quake --output dist/my_map-preview.mp4
```

Give it a list of camera points. It smooths the path, checks that the camera
stays clear of walls, captures every frame in QSS-M and encodes a 60 fps MP4.
It needs FFmpeg. See [the waypoint format](docs/WORKFLOW.md#record-a-smooth-60-fps-flythrough-preview).

## Engine QA and packaging

[Awoken](maps/awoken/README.md) is the first complete imported arena recipe:
it recovers 4Bidden's Q2 brushwork, maps stock id1 materials and gameplay,
and authors Q1 pad, teleport, spawn, and traversal checks. An optional video
style adds original pale masonry and masked vines, carved reliefs, and
reference-directed lighting. The [temple style](maps/awoken/TEMPLE.md)
uses four new masters and includes a standalone playable material check.
Its geometry pass refines exposed stone
edges, cornices and relief surrounds, with collision checks and close views. Reference assets
and generated BSP/LIT files stay local.

```sh
python3 -m bspharness qa out/atrium/final/atrium.bsp \
  --cameras src/atrium.cameras.json --engine /path/to/QSS-M \
  --basedir /path/to/quake --gamedir bspharness_atrium_qa
python3 -m bspharness package out/atrium/final/atrium.bsp \
  --credits examples/atrium-readme.txt --output dist/atrium.zip \
  --qa-report /path/to/quake/bspharness_atrium_qa/qa.json
```

Use a fresh QA gamedir on every pass. QA checks player ground/health, item
survival in XYZ with unique runtime matches, engine errors, and screenshot count.
Add `--routes src/reference_hall.routes.json` for authored walking/jump probes:
normal collision and health checks run before noclip cameras. Omit
`--cameras` for movement-only checks. Review the PNGs yourself;
automated QA does not judge map design. Packaging checks artifact hashes and
includes the BSP, `.lit` when present, source, credits, and build/validation
reports. QA is optional for development packages; include it for reviewed
releases. Declared runtime PNGs, including skyboxes, and FTE particle scripts
are included in the package. Engine binaries and mod dependencies require
separate installation.
Material builds also include their hash-verified contract and seam report.
Use `compare-qa before/qa.json after/qa.json --output out/comparison-01`
to collect hash-checked, named before/after camera views for visual review.
For an actual stock deathmatch spawn/item audit, use `qa --mode dm` without
routes or cameras. QSS-M disables positioning commands in deathmatch;
run a separate SP pass to check collision and collect fixed views.

## Lessons from finished maps

[docs/LESSONS.md](docs/LESSONS.md) records what went wrong on real maps and how
to avoid it. The ones that matter most often:

- **Look where the fixed cameras do not.** Players found defects that had passed
  nearly every automated check. View new detail edge-on, from above and up close.
- **Build dense detail from separate models.** Crossing pieces in one model cut
  each other into thousands of extra faces.
- **Keep play intact.** Test every start against the finished map's collision, and
  keep wall trim shallow and nonsolid.
- **Measure the reference.** Compare named views, light levels and motion instead of
  judging by eye. Use published dimensions where they exist.
- **Prove the toolchain first.** Rebuild the unchanged map and compare it before
  editing, so later differences come from your change.
- **Release from a fresh clone.** Then test the unpacked archive, not the folder
  it came from.

## Repository guide

| Path | Purpose |
| --- | --- |
| `bspharness/` | Geometry, MAP/WAD/PAK/BSP readers, compilation, QA, packaging |
| `examples/` | Tracked generators and map credits |
| `maps/` | [Awoken](maps/awoken/README.md) conversion recipe and the original [Sunwell](maps/sunwell/build.py) duel map |
| `configs/` | Compile profiles and pinned tool downloads/hashes |
| `assets/wads/` | Local, untracked texture libraries |
| `src/`, `out/`, `dist/` | Generated sources, compile evidence, release archives |
| [docs/WORKFLOW.md](docs/WORKFLOW.md) | Build/edit/verify procedures and known limits |
| [docs/MATERIALS.md](docs/MATERIALS.md) | Physical texture scale, wall wraps, trim rules, seam checks |
| [docs/LESSONS.md](docs/LESSONS.md) | What the Awoken revisions taught about dense detail, review views, reference matching and releases, plus building to real dimensions |
| [docs/PARTICLES.md](docs/PARTICLES.md) | Native FTE effects, safe map variants, motion and particle QA |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kits, geometry roles, fixture lighting, and build budgets |
| [docs/CONVERGENCE.md](docs/CONVERGENCE.md) | Joining maps, sealing doorway cuts and comparing source warnings |
| [docs/ECLIPSE.md](docs/ECLIPSE.md) | Rocket Arena case study covering texture recovery, camera checks and mod-specific spawns |
| [docs/REFERENCE_HALL.md](docs/REFERENCE_HALL.md) | Stock benchmark and camera review workflow |
| [docs/DESIGN.md](docs/DESIGN.md) | Quality goals, architecture, and next capabilities |
| [docs/operator-manual.md](docs/operator-manual.md) | Original `mapharness.md` field notes |

## Check the harness

```sh
python3 -m unittest discover -s tests -v
BSPHARNESS_INTEGRATION=1 python3 -m unittest discover -s tests -v
```

Integration checks use the pinned compilers to build BSP29, BSP2, and 2PSB,
exercise the stable-qbsp/Plus-light combination, reject leaks and missing
textures, and verify package hashes. No game PAKs or third-party textures are
needed by CI.
Material checks also compile mixed resolutions and wrapped corners, reject
misalignments, and verify WAD precedence and material-evidence hashes.
