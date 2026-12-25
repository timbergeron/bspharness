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

QuakeSpasm is the support base, so BSP2 and protocol 666 or 999 are allowed.
A face budget exists to catch accidents. When a jump comes from wanted detail,
raise the budget; when it comes from pieces cutting each other, fix the split.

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

## Textures

- Paint shallow damage, moss and cracks into flush cards at the wall's own
  texel density. Save geometry for shapes with a visible outline.
- Give each angled wall tangent axes, and spread the phase from the square
  walls through shared edges. See [MATERIALS.md](MATERIALS.md).
- Use a texture at one scale wherever its faces meet, or the seam audit fails.
- End a directional pattern on whole motifs, or cover the change with a border.

## Run releases safely

- Never edit a generator between the final bake and packaging. The packager
  compares its hash with the build. Register each new module in both places.
- Photograph a draft bake while iterating. Rerun movement, deathmatch and
  every camera on the final bake, for each edition.
- Give every version its own basename, set through the generator. The name
  selects texture folders and particle scripts, so renaming a BSP breaks them.
- Watch free space. Each QA folder holds a copy of the textures, and a full disk
  shows up as missing screenshots or a stale manifest instead of a clear error.
  Remove your own finished runs, and compare hashes with the archive first.
- Two engine runs side by side were reliable. Running the unit suite beside
  them overloaded the machine and lost screenshots.
- Install by writing each file beside its target and renaming it. Replace only
  files that match a known release, and compare installed hashes with the
  archive afterward. Restart a game that was open during the install.
- Keep the previous archive as a way back.

Particle lessons are in [PARTICLES.md](PARTICLES.md), including steady light
rays, map emitters and why randomly shortened effects pop in.
