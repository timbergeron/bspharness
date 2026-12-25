# Awoken temple materials

This optional replacement pack fits the high-resolution Q1 version of
Awoken described in baseline.json. It contains original artwork for all
30 runtime image paths, including the six sky faces and eight animated
waterfall frames. It contains no BSP, LIT, game code or game PAKs.

In a **fresh** QSS-M game directory, place copies of your existing video-style
awoken.bsp and awoken.lit under maps/. Extract textures/ and gfx/ beside
maps/. Before loading the map, set gl_load24bit 1, gl_max_size 0,
gl_picmip 0, r_fastturb 0 and r_fastsky 0. Run map awoken.
For an existing awoken_vortex build, use textures/awoken_vortex/ for the
surface PNGs and keep the original particle files.

A texture-only install retains your BSP's lighting, geometry, collision
and UVs. To get the updated material alignment and lighting, regenerate
from your preserved reference with the temple style. The separate
temple_check courtyard is an original test scene for reviewing these
materials and testing movement. Its results apply only to that scene.

## Full temple arena

The full arena includes stone, water, ivy, relic and frieze atlases, roots
and the jungle sky. Grilles, reliefs, fluting, lanterns and mineral stains
are exclusive to the rebuild. The 30-file texture-only ZIP keeps the earlier
set of paths.

### B1 parity and BSP2 craft pass

`awoken_b1` adds four 1024 × 1024 parity masters (`parity_water.png`,
`parity_stone.png`, `parity_bronze.png`, `parity_relief.png`) recorded in
`temple.json`, aligned against the 1080p Quake Champions Remixed Awoken
capture:

- Seamless non-mirrored murky olive-jade canal water (`*aw_water`) replacing
  the four-way mirrored dark tile.
- Velvety dark-olive cushion moss, pitted weathered limestone, rain-damp
  slate floor sheen, and darker monolithic core rubble (`{aw_rubble`) across
  masonry, paving, crazy flagstones, and relief carvings.
- Cool pale-mint backlit geometric stepped-lattice passage windows
  (`aw_lantern` + `aw_lantern_luma` + cool passage lights), dark oxidized
  iron/bronze wall grilles (`aw_screen`), sculpted 3D weathered stone friezes
  (`aw_fret`, `aw_coil`, `aw_trim_carved`, `aw_flute`), and a higher-detail
  9-blade iron/bronze ritual item mount (`aw_seal` + `aw_seal_luma`).
- Softened pale gray-sage waterline crust (`{aw_lime`) with reduced
  `_minlight` (32), darker damp hanging roots (`{aw_roots`), tighter
  portal-rim light blades, and deeper shadow/daylight contrast in
  `temple_lighting()`.
- Geometry craft pass (BSP2): tangent-projected whole-motif UV fitting across
  all angled and wide `aw_panel`/`aw_plaque` faces (zero cropped motifs across
  all 137 faces, verified in `northeast-tower`), stepped stone sill and crown
  moldings on both exterior carved towers, matching concentric stone-and-bronze
  surround on `west-arch`, tapered arch keystones/base shoes/thresholds on all
  four hexagonal doorway faces, angle-matched plinths/bronze collars/capitals on
  the five rotated exterior colonnade columns in `lightning` and `banana`,
  central rocket pillar bronze necking collars, a stone-kerbed oxidized bronze
  `floor-grille`, dark-iron unified `item-seals` blades, monolithic chamfered
  `portal-gate` crown, real 3D oxidized-bronze grille bars and stepped corbelled
  hoods on all eleven wall screens and backlit passage lanterns, five recessed
  bronze-trimmed ceiling coffers in `quad`, cantilevered canal bridge corbels
  and bronze drainage scuppers flush under the `-512` soffit feeding the bridge
  runnels, and 3D octagonal dark-iron jump-pad containment rings with radial
  stabilizer claws.
- Gameplay polish: balanced ammo to 3 large `item_cells` (`spawnflags=1`) plus
  7 spikes / 7 shells / 7 rockets, and added 3 eye-height `info_intermission`
  cameras (`central-courtyard`, `mega`, `quad`).

### B3 visual checks

Use the same camera, exposure and texture settings when comparing versions.
In B3, watch `waterfall` from the court and `cascade-close` at the drain.
Check the full fall from the bronze lip to the impact line, then check that
the mist clears the leading bars of the grate and the vessel on the right.
The timings below refer to the supplied Remixed Awoken gameplay capture.
The recording stays outside the map packages.

- At 0:00 the blue light outlines the gate. Each film uses a single repeat
  of `*aw_rift`, with the brightest branches near the edges. The two gates
  share a tapered keystone and two iron clasps with bronze inserts. Check
  `portal-gate` and the close view `rift-close` for a dark center,
  intact glyphs and visible wall joints beside the opening.
- At 0:18 the pickup sits on a raised circular mount. Check `item-seals`
  and `rocket` for the two 24-sided tiers, the nine teeth and four amber
  arcs. Only the arcs and the compass point in the hub have a glow mask.
  After a pickup the seal should still mark the empty position.
- At 1:04 the continuous stone edge guides the eye round the gallery.
  In `lightning` follow the narrow bronze strip past the turns. The coping
  uses a common point at each mitre, keeping a seven-unit stone lip and
  a two-unit strip the same width around the bend.
- In `flooded-vault` check that the lantern glow follows the warm panes
  and leaves the metalwork and surrounding fieldstone in shadow.

- At 0:14 and 0:17 the axial passages have a bright edge around a dark
  opening. Check both ends of each run for the stepped stone keys and
  bronze strip. The innermost post sits 82.5 units from the centerline.
- At 0:16 and 0:38 a pale band separates the canal from the wall. The
  mineral strip has its own minimum light. The masked leaves and fallen
  rubble remain in shade. Look for the lower green band at water level.
- At 1:08 only the bottom of the guardian briefly enters the picture.
  The detailed face and headdress are an original continuation of B1.
  Compare `idol` from the floor and `idol-spill` at the lip of the fall.
- At 1:34 compare the rectangular reliefs, hanging roots and blue bounce
  beneath the east parapet. Use `east-court` to check its upper outline.

The trim belongs to non-solid brush entities. Test both directions of
the teleporter, the stair ramps, all four pads and the spawn positions
using the versioned routes file.

### Jungle sky

The runtime sky uses six **4096 × 4096** PNGs projected from an **8192 × 4096**
equirectangular panorama. The panorama is a composite of five new 1254 × 1254
detail views and the original 1774 × 887 jungle. The lower face retains the
original fog. The generator matches exposure and fades each detail view into
the original at its borders. FFmpeg v360 handles both projections with Lanczos
sampling. Each face uses Quake's horizontal orientation, including the poles.

The panorama is generated at `assets/awoken/temple/surfaces/jungle-8k.png`.
The six game textures are under `runtime-compatible/gfx/env/` beside it.
The indexed sky inside the BSP still uses the original. For a sky-only
upgrade, back up the six previous files and extract the new `gfx/env/`
directory into the same game folder. Reload the map with `gl_load24bit 1`,
`gl_max_size 0`, `gl_picmip 0` and `r_fastsky 0`. Check the QSS-M
`imagelist` for six 4096 × 4096 uploads. The sky alone requires 384 MiB
of uncompressed RGBA storage at the base mip level.

The full arena ships as `awoken_b3` with FTE particles included.
See [particle setup](PARTICLES.md) for the QSS-M emitter settings. The final
MAP uses the absolute path of the local WAD. When moving the source, relink
the editor to `source/wads/awoken-temple.wad` from the same archive.

### Composited masonry

`masonry.py` builds the wall, floor, trim, bark, plank, clay, foliage and
glow surfaces from the same masters. Walls and floors use 256-unit repeats
of individually sampled stones with irregular courses, so there is no
mirrored tile. `layout()` is shared with `ruins.py`: raised blocks land on
painted joints. Pad, frieze and glyph surfaces also export `_luma` masks
for engines with external glow maps. The complete bake is cached in
`surfaces/bake.json` and repeats when an input or output hash changes.

### Angled walls and the teleporter gate

`unroll()` in `polish.py` maps angled masonry last. World projection stretches
a 45-degree wall by 1.41, so these planes get tangent axes and one phase each.
Phases spread from the square walls through shared vertical edges. Stones keep
their size and run on around at least one corner of each joined face.

`gate_keys()` sets three fitted inlays into the bronze bevels of the gate. Each
holds whole motifs and stops short of the mitred corners. Do not put `aw_light`
directly on a narrow imported face: the pattern will be cropped.

### Palm crowns

A flat crossed card collapses to a line when seen edge-on. Each palm is now two
convex brushes: a dome of eight hanging leaves and a cup of seven young ones.
Midribs lie on alternate corners, so each facet holds half a leaf and every
leaf is folded and curved. `_mirrorinside` shows the leaves from below. Modeling
the leaves as separate brushes was tried first: they cut one another into
27,000 extra BSP nodes. The shells need fewer nodes than the old cards. The
leaf art (`{aw_palm`) is a single feather leaf and must end at the rim, since
texture past its tip would repeat.

### Stair ramps

`stair_ramps()` in `polish.py` lays player clip across the nosings of the six
walked flights (`FLIGHTS`), so players glide instead of stepping. The visible
steps are unchanged, and shots and grenades still hit them because clip exists
only in the player hulls. Measured slopes are 14 to 27 degrees, well inside
Quake's 45-degree walking limit.

### Opaque canals

Worldspawn sets `wateralpha` and `slimealpha` to 1, overriding the player's
`r_wateralpha` and `r_slimealpha`. The waterfall and gate film are brush
entities with their own alpha and stay translucent.

### Gallery details

`details.py` holds the small recurring motifs found by standing the same nine
cameras in this map as in the public Quake Champions gallery. The gallery is
only looked at; every surface is painted by `masonry.py`.

- `{aw_lime` is the pale crust at the waterline. It follows angled walls, and
  each strip is exactly one vertical repeat. It lies 0.7 units off the stone.
- `{aw_rubble` shows fieldstone where facing has fallen. `FALLEN` lists the spots.
  Each patch is one flush card. Its broken outline, shadow and moss are painted
  at the wall's own 4 pixels per unit. Do not give it side faces: a raised rim
  catches light and makes the patch look like a sticker.
- `aw_seal` marks weapons, armor, the mega health and quad with a bronze disc.
  A seal shrinks, or is left out, where the floor under it is not level.
- `{aw_litter`, `{aw_beard` and `{aw_leaf` are leaf drifts, hanging moss and
  split-leaf plants. Cards of moss in one plane must never touch each other.
- `{aw_fan` gives every second palm round fans instead of feather leaves.
- Ledge studs, rounded stair lips and the blind door over the armor pool are
  batched stone. None of it collides, and lips stay below the tread.

Box items lose the yaw they had in Quake 2. Quake turns a box about its corner,
so eleven boxes used to be drawn beside the place where they are picked up.

### Ruins pass

`ruins.py` dresses the finished arena with carved piers, string courses,
raised and tumbled stones, door battens, pierced finials, pottery
and a broken boardwalk. Beyond the walls it adds trunks and palms, with
leaf layers above that break the sun into pools. All of it is nonsolid.
Trim stays within 12.5 units of a wall, inside the 16-unit player clearance.

Organic pieces and batched trim are separate `func_illusionary` models with
`_hulls 1`, which omits their clipping hulls. As world detail their angled
planes exceeded BSP29's node limit.

QuakeSpasm/QSS-M is the base engine for support, so protocol 666 or 999 and
**BSP2** are standard. Unlike BSP29's 16-bit indices (65,535 faces and 32,767
nodes, leaves, and clipnodes), BSP2 widens those fields to **32-bit integers**,
removing the legacy geometry cap. The `--max-faces` and `--max-clipnodes` flags
on BSP2 builds serve purely as generous regression guardrails against
accidental plane-splitting explosions rather than format ceilings. Use the
preserved earlier release for engines restricted to BSP29 limits.

Grass and broad-leaf plants are nested inverted pyramids (`cup` in `ruins.py`),
one model per plant. Every facet shows one spray that starts at the root, so
the plant is a full rosette from above. Do not go back to upright crossed
cards: they turn into thin lines when a player looks down. Separate leaning
cards are no better, because they cut each other into thousands of faces.

### Vista pass

`vista.py` holds five things taken from Quake Champions gameplay footage. The
footage is only looked at; every shape and surface is original.

- The sun is stronger and the shade much deeper. `temple_lighting()` holds the
  values. Judge both ends: players must still read in the darkest corner, so
  two dim lights stand in the flooded vault.
- `gate()` stands a dark iron portal frame at the upper end of the teleporter.
  It works both ways, unlike the Quake 2 source: walking into the film returns
  a player to the lower gate. A clip behind the trigger seals the opening.
- `lattice()` builds real stone bars, not a cutout. The three corridor windows
  also hold a solid `skip` slab, so neither shots nor players pass through.
  The same bars make the low railings of the outer colonnade.
- `open_horizon()` turns the outer rim walls into sky. Stacked sheets of
  `aw_mist` lie on the water and thicken outward, so no hard edge shows where
  the water stops. There are 72, each adding under two percent: with ten, every
  sheet drew its own band across the tree trunks. Beds of `{aw_reed` stand in it.
- `banyan()` makes the three giant trees from twisted strands and buttress
  roots. Keep each stem one model and the twist gentle, or joints show.

### Weathering pass

`weather.py` and `glyphs.py` hold the close-range detail that BSP2 has room for.
The Quake Champions footage is only looked at; every shape and surface is
original.

- `glyphs.py` carves the reliefs from one height field: octagonal cartouches,
  great square medallions, polygon flagstones and the bladed floor seals.
- `ragged_ends()` wraps each stepped block of a broken wall in a rounded slab.
  Its swelling must exceed its bevel, or the flat block inside shows through.
  It runs before the wall dressing and reserves its space in `survey.taken`.
  Every size is a multiple of half a unit. Slabs also stand half a unit clear
  of the block above and below, since two faces on one plane flicker.
- `thresholds()` lays a course of border stones wherever crazy paving meets
  square slabs. Two layouts never line up along a straight cut.
- `tumbled()` drops carved capitals beside walls, clear of items and routes.
- `pillow()` shapes the raised megaliths. Keep the crown shallow: steep steps
  read as cut gems.
- `ribs()` frames the two gate chambers with posts 80 units off the center
  line. Only the braces above jump height reach further in.
- `runners()` and `hangings()` grow root strands down the walls and moss and
  lianas under the boughs. Stems and branches go in separate models, since
  crossing tubes in one model multiply its faces. Three sides are enough.
- `ruins.alternate()` puts odd and even segments of every thin stem in two
  models. Touching segments differ by a few degrees; together, qbsp cuts each
  by the other's planes, triples the faces and sometimes loses a plane, which
  leaves a flat board hanging far off the stem. Thick trunks and the fig stay
  whole, because light is only smoothed inside one model.
- `turf()` plants grass at the foot of walls, curbs and stairs. It indexes
  every upright stone face, because curbs are not walls to `Survey`.

### Friezes, niche and grille

`frieze.py` adds what crowns the original's courts.

- `RUNS` lists the beam faces. Each gets stone rails, half-round slats and
  carved posts; a post under a parapet finial is the slotted kind and runs on
  down the wall. Slats are one model per run, so they never cut each other.
- `rehang()` lifts ivy and root cards clear of the slats and keeps ivy on
  every other bay. A card always ends behind a post, never in a straight cut.
- `niche()` packs rough blocks into the alcove of the armor pool. They stay
  within ten units of the wall, and the slot into the next room stays open.
- `grille()` sets a key-pattern drain flush in the portal corridor.
- `ruins.rooted()` moves the butt of each bough onto the nearest wall top, so
  no cut end hangs in the sky.

### Idol

`idol.py` builds the horned bronze figure over the waterfall, after the one in
the Quake Champions arena: ribbed belly, beaded collar, two cowls with green
tusks, and a skull between upright horns. It is original geometry, nonsolid,
and stays under the sky lid at -34. Players only see it from below, so the
whole figure leans out over the water by `LEAN`. `GLOW` gives each part its own
minimum light, or the bright sky behind would turn it black.

The B2 figure has 262 brush pieces. The separate mask has a warmer fill
than the ribbed cowls. The eye stones, forehead stone and pendant share
a turquoise fill. Three pairs of shoulder plates step down to keep the horns
clear against the canopy. The lower drums and stone spouts sit at the top
of the FTE streams. The sculpture and arch trim use the drawing hull only.

### Flicker check

`python3 -m bspharness.overlaps MAP.bsp` lists different surfaces that share a
plane. qbsp cleans these up inside one model but never between two, and the
arena has hundreds of models. The packager runs the same check and refuses a
map that fails it.

## Comparing the arena in QSS-M

The final nine standard views follow the [Quake Champions area
gallery](https://churchofquake.com/wiki/awoken-2/) in order. The view names
are lightning, passage, banana, mega, quad, armor, rocket, lower and balcony.
The capture script gives short effects 72 frames
to settle, allows 420 for leaves and vapor and 1320 for rays, and appends ten effect
close-ups. Capture these cameras after edits
and compare against the last release using the same engine, FOV and texture
settings. Reference positions are approximate. Items, water reflections and
some openings differ between the original and 4Bidden’s port.

The raised lightning rail follows the four angled runs with whole motifs.
Two ranks of stepped piers frame the quad gallery. In the passage, light the
grilles on the east wall and keep the southern route open. The additional
stone profiles, screens and roots use nonblocking brushes. Check thin cutouts
at grazing angles, especially where they pass in front of reliefs. The seam
audit tests shared UVs and reports different-material boundaries separately.

## Build from the repository root

The original masters live in `assets/awoken/temple/`. Keep a copy
outside Git. The built-in image generator prompts, filenames and checksums
are in `maps/awoken/temple.json`. The archive of masters restores the
images under that directory when extracted into the repository root.
Run the main README bootstrap and id-wad steps first. FFmpeg is required.

```sh
python3 -m maps.awoken.temple
python3 -m maps.awoken.temple_check
python3 -m bspharness build src/temple_check.map --profile final
python3 -m bspharness qa out/temple_check/final/temple_check.bsp \
  --cameras src/temple_check.cameras.json --routes src/temple_check.routes.json \
  --engine /path/to/QSS-M --basedir /path/to/qa --gamedir temple_pass1
```

The first command builds the indexed WAD, power-of-two runtime images and
`dist/awoken-temple-textures.zip`. All paths must match the recorded
Awoken baseline. The other commands build and test a separate original
courtyard. The pad is a material sample with no push trigger in this room.

### Building awoken_b1

The compiler needs an intermediate geometry bake. The public map and the
particle script share the name `awoken_b1`. Generate into fresh paths so
an older experiment cannot be overwritten.

```sh
python3 maps/awoken/build.py --style temple --output src/awoken/awoken.map
python3 -m bspharness build src/awoken/awoken.map --profile showcase --threads 8 \
  --out out/awoken-bake --format bsp2 --max-faces 250000 --max-clipnodes 32000 --timeout 1800
python3 maps/awoken/particles.py --source src/awoken/awoken.map \
  --output src/awoken/awoken_b1.map --runtime out/awoken-b1-assets
python3 maps/awoken/particle_build.py \
  --reference out/awoken-bake/awoken/showcase/awoken.bsp \
  --source src/awoken/awoken_b1.map --output out/awoken-b1
```

Only package the last build. The particle generator binds the texture paths,
emitter names and script to the public basename. Run [the engine checks](PARTICLES.md#checking-awoken_b3)
against that exact build before packaging.

The showcase profile keeps full VIS, 4×4 supersampling and the classic LIT.
It adds 8-unit decoupled lightmaps for the leaf shadows, HDR and a light grid.
Use `--profile final` where file size matters more than shadow detail.
