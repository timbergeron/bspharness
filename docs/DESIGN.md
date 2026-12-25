# Building high-quality Quake maps

The harness should let us work at the level of routes, spaces, architectural
kits, materials, light, and gameplay. Python generates repeatable geometry;
the mapper still makes the design decisions. Deterministic builds and engine
evidence make those decisions easier to iterate.

## Quality targets

- **Layout:** connected routes, useful verticality, clear destinations,
  sightline control, and deliberate movement choices. Define the game mode
  and player experience before adding decoration.
- **Architecture:** strong silhouette and proportions, repeated modules,
  coherent transitions, readable support structures, and detail density that
  serves the space. Avoid decorating an untested layout.
- **Materials:** per-zone palettes, consistent scale, intentional trim,
  controlled accents, and previews selected by appearance. Stock textures
  are a supported starting point; Makkon assets are deferred.
- **Lighting:** contrast without hiding gameplay, a clear direction for sun,
  plausible fixtures, warm/cool separation where useful, bounce, and bounded
  minimum light. Compare fixed cameras after each lighting change.
- **Gameplay:** adequate clearance and headroom, useful spawn orientation,
  safe item placement, intentional combat/puzzle flow, and mod-correct
  entity behavior. Single-player progression and multiplayer item economy
  need different design passes.
- **Reliability:** sealed structural geometry, valid hulls, complete VIS and
  lighting, sane format budgets, preserved originals, and matching asset
  credits. Engine QA and playtesting are part of completion.

[LESSONS.md](LESSONS.md) records what many revisions of one dense arena taught
about meeting these targets.

## Current building blocks

`Map.room` declares AABB air volumes. Their union is subtracted from a solid
world with 64-unit padding. Adjoining volumes form openings. Structural
solids are split at room boundaries before adjacency chooses face textures,
so a sky well and a wall can receive separate materials.

`box`, `ramp`, and custom convex `Brush`/`Face` geometry add details. Every
face is oriented against an interior point, and brush construction rejects
degenerate/nonconvex input. Valve 220 UV axes align to world directions.
`Map.entity`, `Map.light`, and brush-entity lists handle Quake entities.
Valve 220 source import retains Q2 face flags and source UVs until mapping.
`Map(shell="explicit")` uses recovered structural solids without adding a
room shell. Awoken exercises this path with stock Q1 materials and entities.

`stairs`, `arch`, `column`, `beam`, and `trim_profile` supply modular
architecture. Structural walking surfaces and partitions are explicit;
compiler detail, wall, fence, and illusionary modes control decorative
geometry and collision. Visible fixture lights and a daylight/bounce/AO
recipe provide a reviewable starting point. Build budgets limit compiled
faces and clipnodes. See [ARCHITECTURE.md](ARCHITECTURE.md).

`Material` adds physical texel density or repeat sizes, shared anchors and
phase, compatible-image families, and tangent projection for slopes.
`Map.wall_run` unrolls vertical paths around corners. `TransitionRule` and
explicit room transitions generate doorway frames and flush floor trim.
The final BSP is checked for shared-edge phase, repeat density, declared
corner wraps, and the expected WAD dimensions. Source-bound material
contracts and seam reports are hashed into build/package evidence. See
[MATERIALS.md](MATERIALS.md) for usage and limits.

Compilation uses explicit profiles and format choices. Each run retains
logs, tool hashes, source hashes, artifact hashes, and a validation report.
QSS-M uses a post-connect script to capture fixed cameras, audit spawned
entities in XYZ, and traverse authored walking/jump probes with collision
and health checks. Camera comparisons preserve screenshot hashes and show
view/render differences. Ember Cloister combines these features in a stock
architectural reference area. WAD and BSP readers catch malformed texture data before
engine testing. Stock PAK extraction stays local.

The air-volume shell seals structural geometry; arbitrary details or brush
entities can still create blocked routes, bad contents, or gameplay mistakes.
The compiler and runtime checks remain necessary.

## Next capabilities

1. **More architectural kits:** vaults, window assemblies, and curved wall
   segments with shared dimensions and material roles. Keep each kit
   deterministic and inspectable in `.map`.
2. **Layout specifications:** a room/route graph with dimensions, elevation,
   encounter/item intent, and a material/lighting theme, compiled into the
   existing Python API. Add clearance and connectivity checks before detail.
3. **Terrain and organic spaces:** convex decomposition for rock/cliff kits,
   caves, terrain, and asymmetric exterior silhouettes. Budget BSP splits
   and clipnodes from the start.
4. **Broader gameplay verification:** turning route sequences, connectivity
   analysis, teleporter/push-trigger checks, mod-specific expectations, and
   populated multiplayer matches. Current probes cover authored samples
   with stock SP physics, and a separate DM pass audits its initial spawn
   and items. Awoken includes push-trigger and teleporter landing probes.
5. **Surgical map edits:** broader MAP syntax and exact scoped transforms
   for relighting, void safety, and geometry repairs. Valve 220 brush import
   is available; preserve originals and compare bounds against references.
6. **Visual iteration:** exposure variants, automated asset staging, and
   custom skybox/mod packaging. Separate
   automatic collection from a human visual review.

The original manual supplies recipes and earlier observations for several
of these. Treat them as references until implemented and tested in this repo.
