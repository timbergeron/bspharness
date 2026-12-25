# Awoken FTE effects

`particles.py` adds FTE particles to the Awoken geometry bake. The complete
arena ships under one name, `awoken_b3`. The original map's brushes, collision and push triggers
are copied verbatim. Four silent, nonblocking stock `light_globe` entities
provide static emitter origins; `r_effect ... replace` substitutes their
sprites with particles. No custom `progs.dat` or CSQC is needed.

## Temple edition

With a temple source, the generator adds QSS-M `misc_emitter` sites
alongside the four globe anchors. `CASCADE` in `particles.py` lists them:

- Five jets leave the sculpted lip at Z = −246. Their centerlines reach
  the matching foam sites at Z = −574 after one second, two units above
  the grate. The water sheet uses eight 512 × 1024 external frames with a
  downward step of 128 rows. The indexed BSP fallback is unchanged.
- `veil` and `drop` follow the velocity of the accelerating water. The
  former widens toward the grate. The latter also draws the short spray
  arcs. The `froth` patches rotate independently at the contact line,
  `wash` spreads flat over the grate and `vapor` rises more slowly.
  Keep the final ribbon samples visible until contact. QSS-M holds the
  last ramp value during the final fraction of a particle's lifetime.
- Courts: soft light rays, tumbling leaves and drifting pollen. The rays use
  textured sparks with a fixed length along the baked `_sun_mangle`. Each beam
  holds one position. Four copies overlap in an 18-second cross-fade whose
  total brightness is constant.
- Canals: low vapor and flat `udecal` rings on the water. Drops from the
  vault emit their ring as they reach the surface; two runnels fall from the
  bridge into their own ripples.
- Teleporter and pads: a blue halo with rising arcs, and a light updraft
  through each vortex.
- Jumps: glowing motes with companion streaks fly the player's own path from
  each pad to its ledge (`flight_*` and `glint_*`). `JUMPS` records the four
  launches. Generation stops if a pad in the MAP no longer matches it.
- Exit gate: rising energy, short arcs and drifting motes in front of the film
  (`portal`, `arc` and `mote`).
- Both gates use 18 blue rays around each rim (`burst` and `flare`).
  Each fades independently over two to three seconds. B2 narrows these
  rays and limits peak opacity to 0.50 to keep the center dark. The rising
  wisps (`rift` and `portal`) share a seven-point fade over a fixed 0.62
  seconds. Check the frame from the front and at an angle in motion.
- Fireflies in the passage, gallery and flooded court.

The gravity and lifetime of the ribbons match the fall to the drain. Tests
check the ray direction against the lighting recipe, the drop timing against
the water height and the total population. Ramped effects use a fixed lifetime: QSS-M
starts a randomly shortened particle partway along its ramp, so it pops in
already bright. The emitter's origin must be near
the view for new particles to appear, so long-lived effects need a few
seconds to fill in. The pad lights are dimmer than in the previous release;
at the old level they washed out the vortex.
QSS-M loads the map descriptor automatically. Keep `r_part_mapemitters 1`
enabled for these sites. Clients without this extension may only see the
animated water texture and pad effects.

The 69 camera views include close-ups of the splash, gate, rays, drips,
jump arc and bridge runnels. Review every capture from the final BSP.

## Pad design

The effect is an original approximation of the supplied Awoken reference,
now tuned toward ancient machinery containing a miniature blue cyclone.
The uploaded `goal.png` is the current visual target: long electric-blue
filaments, a few white star-like knots, branching lightning and lifted sparks.
The earlier cyan dash treatment is preserved in the previous build bundles.
Nine layers share a roughly 96-unit footprint:

- Broad faint blue haze, further reduced so it does not conceal the filaments.
- Electric-blue core: overlapping, curved strokes with a sharp spine and
  faint glow sheath, continuing along finite six-step paths.
- Main ring: longer, irregular blue filaments with occasional offshoots.
- Rising wisps: finite eight-step paths rising about 22 units around the edge.
- Travelling hot spots: finite ten-step paths with a brightness envelope and
  original white-core/blue-halo star sprites; roughly six to seven paths alive.
- Interior energy snaps: approximately three live branching bolts on average,
  using soft blue → cyan → almost white → transparent ramps.
- Sparse blue point sparks lifting above the outside edge.
- Extremely faint center glow and a few outward-feeding motes.

Seventeen of twenty-four sectors per layer rotate clockwise when viewed from
above; opposing sectors are distributed around the circumference and offset
between layers for turbulence. Textured sparks align to their
world velocity, so the direction survives changes in camera angle. Hot spots
and rising wisps emit one successor at each short path step, changing velocity
to follow chords around the ring. The paths terminate rather than recirculate
or branch. There is no orbital force solver or custom game/engine code.
Frame timing and small random offsets keep the motion imperfect. Sparse
layers use invisible, phase-delayed seeds to prevent sector emissions from
arriving in synchronized batches. Each seed emits exactly one visible path
and dies before it can emit again; all paths remain finite.

The nine original 512 × 512 RGBA sprites are drawn analytically as sharp
filaments, branching bolts and star highlights. They are individual puffs and
strokes rather than a spinning ring decal. Everything is additive; center
particles remain very faint, and sparks are uncommon. The nominal budget, including path
continuations, is about 706 particles per second per visible pad. Static
emitters follow the engine's normal visibility culling. Actual occupancy and
appearance require in-engine review for each tuned bundle.

Continuations use native **`count 0 0 1`**, whose third argument supplies one
particle independently of density. Standalone `countextra` was silently ignored
inside native blocks, so the earlier continuation accents did not spawn. The
corrected recipe was checked in motion as well as in all four pad views. See
[the harness particle guide](../../docs/PARTICLES.md) for the reusable lessons,
including short named chains, emission timing, and reference comparisons.

The retained Q2 ornaments stand above three of the video-style pad markings.
Those emitters use the ornaments' visible tops, four units above Z=-728;
the grenade emitter uses its higher marking. Emitting from the buried
markings would hide most of the haze inside the opaque pad geometry.

## Checking awoken_b3

After the [temple bake and emitter pass](TEMPLE.md#building-awoken_b3), set
`ENGINE` to the absolute QSS-M executable path and `QUAKE` to a test base
containing id1. Each pass uses a fresh game directory.

```sh
bsp=out/awoken-b3/awoken_b3.bsp
python3 -m bspharness qa "$bsp" --engine "$ENGINE" --basedir "$QUAKE" \
  --routes src/awoken/awoken_b3.routes.json --gamedir aw3_m --timeout 1200
python3 -m bspharness qa "$bsp" --engine "$ENGINE" --basedir "$QUAKE" \
  --mode dm --gamedir aw3_d --timeout 180
python3 -m bspharness qa "$bsp" --engine "$ENGINE" --basedir "$QUAKE" \
  --cameras src/awoken/awoken_b3.cameras.json --gamedir aw3_c --timeout 1200
```

After reviewing the captures, record approvals and hashes as described in
the [Awoken guide](README.md). Package the reviewed BSP with the matching reports.

```sh
python3 maps/awoken/package.py --bsp "$bsp" --output dist/awoken_b3.zip \
  --movement "$QUAKE/aw3_m/qa.json" --deathmatch "$QUAKE/aw3_d/qa.json" \
  --cameras "$QUAKE/aw3_c/qa.json" --review out/aw3-review.json
```

`particle_build.py` uses absolute pinned qbsp paths with `-onlyents` on a
copy of the verified geometry bake. It requires the exact compiled source
plus the declared anchors, a nonempty reference PRT, and a verified
reference build. It compares all original entities, all fourteen other BSP
lumps, all BSPX payloads, and external LIT bytes before accepting the result.
The full VIS, lighting and collision bake is inherited and recorded in
`inherited-build.json`. BSP29, BSP2 and 2PSB preservation have compiler tests.
`--reference`, `--source`, and `--output` override the local defaults.

Install `maps/`, `textures/`, `gfx/` and `particles/` in the same game
directory. Set `r_part_mapemitters 1` in QSS-M and run `map awoken_b3`.
QSS-M loads `particles/map_awoken_b3.cfg`. Clients that require an explicit
descriptor can select `r_particledesc "classic map_awoken_b3"` before loading.

For an effect-only iteration, generate a new asset bundle with the same map
basename, then use `bspharness bind-assets` to snapshot it into a fresh build
directory. It verifies the exact compiled MAP hash and retains BSP/LIT bytes.
Collect fresh camera/motion evidence for every tuned bundle before packaging.

`particle_preview.py` uses a close, 70-degree camera for comparison with the
reference. It captures a 1448 × 1086 two-second engine loop with 24 frames, checks
the screenshot hashes, and uses FFmpeg to encode an MP4 and a standalone
offline HTML player. It takes a verified BSP, `--engine`, `--basedir`, and
fresh `--gamedir`/`--output` paths. On headless Linux use the same SDL offscreen
and Mesa environment settings as ordinary engine QA.

FTE's [particle specification](https://github.com/fte-team/fteqw/blob/master/specs/particles.txt)
documents the native effect chains, worldspace biases, alpha and sprite fields.
