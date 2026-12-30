# Lessons from the Awoken revisions

Awoken went from a converted Q2 layout to a dense BSP2 arena in many reviewed
revisions. This page keeps what carries over to other maps. Recipes and exact
numbers for that map stay in [its recipe folder](../maps/awoken/README.md).

The work was tested in QSS-M. The finished map has not been run in plain
QuakeSpasm, and no populated match has tested its balance.

## Look where the fixed cameras do not

Automated checks passed on nearly every defect a player later reported. The
cameras were placed to show the work, so they missed how it fails. Add views
for these cases before calling a revision finished:

| Seen by a player | Cause | Look for it by |
| --- | --- | --- |
| Palms and grass collapse to thin lines | Flat crossed cards | Looking straight at a card's edge, and down from above |
| Slit of light at a stair | Beveled an edge that other stone met only at the corner | Standing close and sighting along steps and door frames |
| Stones near a gate look stretched | World projection on a 45-degree wall, 1.41 times too wide | Comparing block size on straight and angled walls |
| A repaired patch looks like a sticker | Raised rim catching light | Viewing at a shallow angle in direct sun |
| Bands across the mist | Ten sheets, each visible | Looking out over the water at tree trunks |
| Stacked stones flicker | Two models with faces on one plane | Running the overlap check below |
| Paving pattern breaks along a line | Two layouts butted together | Walking across every change of floor |
| A gate does nothing | Built as scenery at a one-way exit | Using everything that looks usable |
| Carved tower panel is cropped mid-motif | World-aligned repeat on an angled or wide facade | Sighting each exterior tower face straight-on |
| Water stream emerges from bare concrete | Spout modeled at emitter Z inside a solid slab above the soffit | Checking the close-up view where particles actually exit geometry |

A strange line in a screenshot can also be the camera standing inside a wall.
Check the camera position against the collision hull before hunting a map bug.

## Build dense detail out of models

- Decorative pieces with angled planes belong in `func_illusionary` models. As
  world detail they split everything around them; trees alone passed the
  BSP29 node limit.
- Set `_hulls "1"` on models nobody touches. It keeps only the drawing hull.
  Each model still costs a couple of clipnodes, so batch pieces that never meet.
- Do not put many crossing or touching pieces in one model. qbsp cuts each by
  the planes of the others. Splitting stems from branches, and odd from even
  segments, took Awoken b5 from about 78,000 faces to 68,000 with the same look.
- Touching segments that differ by a few degrees can also make qbsp lose a
  plane. The face then runs on as a flat board far outside its brush, with no
  build error. Compare compiled faces with their source brushes to find it:
  the worst strayed 88 units, and under 5 after the split.
- Light is only smoothed inside one model. Keep a thick trunk whole and split
  only thin stems, where the joint does not show.
- Model leaves as one convex shell, with each facet showing part of a leaf.
  Separate leaning cards cut one another into thousands of faces.
- Keep separate surfaces at least half a unit apart. Planes about a tenth of a
  unit apart leave slivers that qbsp drops, seen as white dashes, and they
  flicker. `python3 -m bspharness.overlaps MAP.bsp` lists faces of different
  models that share a plane. It skips pairs with the same texture and areas
  under 40 square units, so close views still matter.
- A stray nearby plane in a batched model can shave an edge. If a clean edge
  shows a bright line, move that piece to its own model.
- When adding corbels, brackets or trim near an existing horizontal string
  course, start them flush at the world wall (`wall` to `wall + reach*sign`)
  rather than embedding them by `wall - sign`. Existing string-course slabs
  often share `wall - sign`, producing zero-gap cross-model overlaps caught by
  `bspharness.overlaps`.
- Keep crossed 3D sub-elements (such as vertical grille bars vs horizontal tie
  bars, or jump-pad containment rings vs radial claws) in separate `_hulls "1"`
  model groups so qbsp never cross-splits them.

QuakeSpasm/QSS-M is the support base, so **BSP2** (32-bit face, node, leaf, and
clipnode indices — removing BSP29's 16-bit 65,535-face and 32,767-node/clipnode
ceilings) and protocol 666 or 999 are standard for detailed arenas. Do not
artificially cap BSP2 architectural detail at a BSP29-sized ceiling: use high
`--max-faces` / `--max-clipnodes` guardrails (for example `250000` / `32000`)
strictly to catch accidental cross-cutting splits inside a model. Keep
non-touching layers in separate `_hulls "1"` `func_illusionary` models so
framerate and compile times stay fast.

## Uneven ground

These come from the sand court in
[Quake Beach Volleyball](https://github.com/timbergeron/quake-beach-volleyball),
which looks lumpy but must play dead flat. The compiler results were repeated
on small maps built with this repository's tools.

- **Separate the look from the footing.** Lower the solid floor, fill up to the
  walking plane with `clip`, and draw the relief as triangular prisms in
  `func_detail_illusionary` with `_phong`. Keep the relief shallow, since feet
  and items still rest on the flat plane.
- **Put the ground texture on every side of the prisms.** With `skip` on the
  hidden sides, the ericw-tools-plus qbsp dropped visible tops: 33 to 47 of
  800 in five gently uneven test patches, with no warning. Textured sides lost
  none. The pinned stable qbsp lost none either way in three of those patches.
- **Keep other world detail clear of the relief.** A `func_detail` or
  `func_detail_illusionary` slab passing through it removes the ground inside
  the slab. Lift it wholly above the surface or make it a `func_illusionary`.
- **Check the result by brush.** `bspharness.coverage` compares the brushes you
  generated with the drawn faces and lists losses the compile log does not
  mention.
- **Set shadow sharpness with texture scale.** Plain BSP light has one sample
  every 16 texels, so a texture scaled up five times gets a sample every 80
  units. Ship a larger fallback miptex at a smaller scale to tighten it, and
  expect more lightmap data. `_lmscale` changed nothing here; the ericw
  documentation marks it broken since 2.0.0-alpha1.
- **Give model shadows a level surface.** QSS-M flattens each model's shadow
  onto one plane, at the height of the world surface under its origin. Bumps
  then hide parts of it. A clear `{` texture sheet just above the relief gives
  every shadow the same height to land on.
- **Break up the repeat.** One tile reads as a grid from above. Paint several
  with identical rims, shuffle them, and shade them with the map's own sun
  direction so painted ripples agree with the baked light.

## Keep play intact under the decoration

- Hold wall trim within 12.5 units of the wall, inside the 16-unit player
  clearance, and make it nonsolid.
- Test every start, including deathmatch and teleport exits, against the player
  hull of the final BSP. A new gate once overlapped a deathmatch start.
- Lay invisible `clip` ramps over stairs so players glide. Shots still hit the
  real steps. Start movement probes on level ground, not on a ramp.
- Before placing a prop, check the route, nearby items and the floor below it.
  Q2 box items also turn about a corner in Quake, so drop their yaw.
- Anything that looks like a door or portal should work or be visibly sealed.
- Audit Q1 weapon burn rates after converting Q2 ammo entities. Mapping Q2
  `ammo_cells` to nails while only Q2 `ammo_slugs` becomes `item_cells` leaves
  `weapon_lightning` (10 cells/sec) starved on one side of the map.
- Include at least one `info_intermission` camera with `mangle` (`pitch yaw roll`).
  Stock Quake's `FindIntermission()` falls back to `info_player_start` when none
  is present. Intermission draws with `view_ofs = 0`, so add `+22` to Z when
  reusing a `setpos` camera origin.

## Give prop models a hull and a shadow

An alias or IQM prop neither blocks players nor casts a baked shadow. In
[Beach Volleyball](https://github.com/timbergeron/quake-beach-volleyball) the
net's posts needed both from the map.

- Block players with a `clip` brush at the prop's widest outline and with
  upright sides. Sloped clip brushes make ledges once expanded by the player
  box. Leave finer shapes for projectiles to game code.
- Cast the shadow from a brush entity with `_shadow "1"` that game code removes
  as the map loads. Check that it is gone in the engine.
- Shape the stand-in like the prop. A 6-unit box under a pad about 15 units wide
  left almost no shadow.
- Keep it coarse, because light samples are far apart. Three stacked eight-sided
  slices looked right for 32 KB. Six slices with 24 sides cost 127 KB.
- Keep the shape's numbers in one place and test the brush, the game code and
  the model against each other. They drift as soon as one is restyled.

## Match a reference by measuring

- Shoot the same named positions in both maps and list the gaps by size. Fix
  large shapes and light first, then surfaces, then small motifs.
- Compare dark, middle and bright percentiles as well as the average. Awoken's
  average looked close while its shadows were about three times too bright.
  Crop the HUD and weapon first. Stop darkening while players still read
  against the darkest wall.
- Copy proportions and motifs, never pixels. Reference footage is only looked
  at. Keep the author's own choices, such as item layout, unless asked.
- Detail that is correct can still read wrong. Check that dark parts are not
  black in game: thin leaves often need `_light_twosided`, no self-shadow and
  some `_minlight`.
- Many faint layers blend; a few strong ones show their edges. The mist needed
  72 sheets at under two percent each.

- For motion, step through the reference at its own frame rate and crop to the
  event. One frame per second is only good for finding it. The volleyball sand
  went from thirteen planned effects to one this way: in the footage, balls,
  knees and landings lifted nothing visible, and only driven feet moved sand.
- List what the reference does *not* show. Cut those effects rather than
  toning them down.

- Measure sunlit and shaded faces apart. Beach volleyball's red pads averaged
  close to the footage while the sunny side sat clipped at 255. Use the channel
  that dominates the colour, since brightness hides a clipped red.

## Build to real dimensions

These come from checking a beach volleyball court against the official rules.
The court, net and posts were right. The lines were 6.25 cm wide instead of
5 cm, and a center line crossed a court that should have none.

- Use one scale everywhere and write it down. That mod uses 32 units per metre.
- Work from the published rules, and note the edition and rule number. Footage
  shows how a thing looks, but rarely its exact size.
- Look for what the rules leave out. The center line had been built on purpose
  and described in the docs, so nobody questioned it.
- Settle which side of a boundary a line is on. Court lines count as part of
  the court, so they lie inside its 16 x 8 m.
- Compare the map with game code too. The drawn line and the code that calls a
  ball in or out each hold their own copy of the boundary.
- Measure the compiled BSP. `bspharness.markings` checks that a texture fills
  its listed rectangles and appears nowhere else. See
  [WORKFLOW.md](WORKFLOW.md#check-painted-lines).
- After fixing a size, search for old screenshots and docs that still show it.

To measure something in broadcast footage, use the court as the ruler. Its four
corners give the camera's position, and a point on the ground plus the pixel
above it gives a height.

- Check the solved camera on an object of known height first. The posts should
  come out at 2.55 m.
- Move each corner by a few pixels and solve again. If the answer jumps, do not
  use it. With the camera nearly square to the court, finding the focal length
  from the right angle between the court's sides swung between 883 and 1,314
  pixels, or had no solution, and made players 2.6 to 4.4 m tall. Using the
  court's known length and width instead stayed near 2,200.

## Compare revisions from the same place

Keep two comparisons separate. The gameplay recording tells you which
proportions, silhouettes and light levels to aim for. The closest frame can
still have a different field of view. Mark its timestamp and describe what
the frame actually shows. In Awoken the camera barely caught the underside
of the waterfall statue, so the face and headdress were design choices.

To judge a change, capture both builds in the same engine with the same
camera origin, angles, field of view, exposure and warmup. Match shots by
name and check the saved `view` values before pairing them. Adding a new
camera in the middle of a list shifts every following index. Keep the view
from the player's route alongside the close-up. One branch crossed the
statue's horns in the portrait view but cleared them in profile.

For moving water, [compare short sequences](PARTICLES.md#waterfall-contact-and-motion).
Particles vary between runs. Watch whether the flow stays connected and
whether nearby pickups remain legible throughout the sequence.

## Textures

- Paint shallow damage, moss and cracks into flush cards at the wall's own
  texel density. Save geometry for shapes with a visible outline.
- Give each angled wall tangent axes, and spread the phase from the square
  walls through shared edges. See [MATERIALS.md](MATERIALS.md).
- Use a texture at one scale wherever its faces meet, or the seam audit fails.
- End a directional pattern on whole motifs, or cover the change with a border.
  On angled or wide exterior facades (such as 45-degree or octagonal towers),
  project panels on surface-tangent axes fitted to an exact integer column count
  (`cols = max(1, round(span / (height / 2)))`, `repeat = (span / cols, height)`)
  so reliefs never crop at edges.
- Avoid four-way mirrored tiling on water surfaces; wrap murky water textures
  with a toroidal cross-fade so canals never show kaleidoscope seams.
- Read the scope of the seam report. Awoken B3 passed 47,023 shared-edge
  checks but still reported 1,568 material boundaries and 5,639 unchecked
  wall corners. Inspect the joins in the engine, especially wet stone against
  trim and the turns in the mineral band above the water.

## Prove the toolchain before changing a map

Rebuild the unchanged source first and compare it with the shipped BSP:

```sh
python3 -m bspharness compare-bsp shipped.bsp rebuilt.bsp --only
```

A pass means later differences come from your edit, not from a different
compiler or stale source. Parallel light runs may store identical samples in a
new order. The report calls that `reordered`, and a plain hash calls it a
mismatch. When you need matching hashes, compile with `--threads 1`: repeated
runs of ericw-tools-plus then gave identical BSP and LIT files, while runs with
two or four threads all differed. After the edit, name the lumps you meant to touch, such as
`--only entities`. It does not compare BSPX lumps or an external LIT file.

## Check what an effects pass changed

For a script or sprite edit on an unchanged MAP, use `bind-assets` and
compare BSP and LIT hashes. Moving an emitter changes the entity lump.
For that case, [Awoken's entity pass](../maps/awoken/particle_build.py)
starts from a verified bake and checks the expected entity list, every
other BSP lump, the BSPX payloads and the external LIT.

Also compare consecutive releases when both are available. Check each
archive against its own manifest first. Then account for the map basename
in the texture directory and particle script path when matching filenames.
The B2 and B3 archives had identical non-entity lumps, BSPX data, LIT and
all entities other than map emitters. The runtime differences were eight
water frames, four new sprites and one script.

## Run releases safely

- Build the release from a fresh clone. Repackaging a working folder can ship a
  map older than its source. Beach Volleyball's working BSP still held old
  versions of six textures. Nobody saw it, because the external replacement
  images were current. `compare-bsp` shows this as a changed `textures` lump.
  Players whose engine skips replacements would have seen the old art.
- Test the archive, not the folder it came from. Unpack it into an empty game
  directory and run the full suite there, with the released engine players will
  use as well as your development build. After publishing, download the files
  and check them against the published checksums.
- Never edit a generator between the final bake and packaging. The packager
  compares its hash with the build. Register each new module in both places.
- Photograph a draft bake while iterating. Rerun movement, deathmatch and
  every camera on the final bake, for each edition.
- Give every version its own basename, set through the generator. The name
  selects texture folders and particle scripts, so renaming a BSP breaks them.
- Watch free space. Each QA folder holds a copy of the textures, and a full disk
  shows up as missing screenshots or a stale manifest instead of a clear error.
  Check the engine log for failed writes. After freeing space, rerun the
  full camera list in a fresh folder. Mixing captures from separate runs
  breaks the link between the ordered views and their hashes.
- Two engine runs side by side were reliable. Running the unit suite beside
  them overloaded the machine and lost screenshots.
- Install by writing each file beside its target and renaming it. Replace only
  files that match a known release, and compare installed hashes with the
  archive afterward. Restart a game that was open during the install.
- Check hard links before overwriting a build product. Test runs may link their
  files to it, and writing in place changes those copies too. Renaming a new
  file over the old name leaves them alone.
- Keep the previous archive as a way back. Before clearing a build cache,
  read every ZIP entry to check its CRC and match each loose file to an
  archived copy by SHA-256. Reused beta names can refer to different maps.

## Record smooth 60 fps QSS-M flythroughs

Use `python3 -m bspharness.flythrough` rather than hand-flying or screen-recording
live gameplay:

- Interpolate 3D `eye(t)` and `look_target(t)` Catmull-Rom splines separately
  and compute `(pitch, yaw, 0)` analytically from `target - eye` to avoid Euler
  angle wrap flips and gimbal snaps around corners.
- Validate every sampled eye position against world solids (at least 18 units
  of clearance) before launching the engine, and subtract `22` from `eye_z` when
  emitting `setpos` (which places player feet, not eye height).
- Chain scripts in 120-frame chunks (`exec fly_00.cfg` → `fly_01.cfg` → …) so
  long 60 fps captures never overflow Quake's command buffer.
- Keep `host_framerate 0.016666667` (exact 1.0× 60 fps particle physics) while
  pacing wall-clock rendering with `host_maxfps 16`; uncapped Metal/OpenGL
  rendering outpaces QSS-M's async PNG writer and drops frames with
  `Screenshot queue is busy`.
- Sort QSS-M's timestamped screenshots numerically by `(timestamp, int(suffix or 1))`
  so `_10.png` never sorts before `_2.png` during FFmpeg assembly.

Particle lessons are in [PARTICLES.md](PARTICLES.md), including steady light
rays, map emitters and why randomly shortened effects pop in.
