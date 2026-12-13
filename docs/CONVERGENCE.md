# Convergence — joining existing Quake maps

Convergence combined six deathmatch maps, dm1 through dm6, with new rooms
and corridors. These notes describe the author's offline build and review.
The project used custom geometry operations. The harness does not automate
this merge. Movement, lift timing and corridor pacing still need engine tests.

## Establish a baseline for each source

Keep originals untouched. For each input, save the compiler settings, entity
inventory, hull warnings, item routes and a few matching camera views. Keep
the transformation from source to merged coordinates with each map. Use it
to match warnings and camera positions across builds.

Measure the connected playable footprint before choosing offsets. Four remote
brushes inflated dm2's apparent width from roughly 1,900 to 5,200 units.
Grouping touching brushes and inspecting the largest group helped identify
the main structure. Review smaller groups before excluding them from the
bounds. Detached rooms and teleport destinations may be intentional.

Choose the main doorway in each map, align its floor to the hub, then fit
ramps to the remaining height changes. Check the full layout against the
target protocol's coordinate range, including moving objects. For classic
signed 16-bit coordinates in eighths of a unit, the range is -4096 through
4095.875. BSP format and network coordinate range are separate decisions.

## Preserve surfaces and entity links

- Convert legacy projections before using the harness's Valve 220
  [source reader](WORKFLOW.md#recover-brush-references). For a translated
  face with texture coordinate `u = dot(P, U) / scale + offset`, subtract
  `dot(delta, U) / scale` from the offset. Repeat for V with its own scale.
  When rotating, rotate both texture axes with the geometry. Compare a known
  point on a trim seam before and after the transform.
- Collect complete animation families in the WAD. A face naming `+0button`
  may depend on additional numbered frames and alternate lettered frames.
  Inspect the source WAD or BSP for the actual sequence. Preserve frame
  dimensions and compare physical trim repeats when remapping materials.
- Give each source a namespace. For example, rename a local `gate` to
  `dm4_gate` on its `targetname` and all matching `target`, `killtarget`
  and mod-specific references. Preserve deliberately shared links. Check
  for unresolved references and unintended cross-map matches.
- Reconcile worldspawn settings, exits, intermission cameras and start
  points. Count pickups by region and across the whole map. The initial
  inventory included three Quads, five red armors and ten megahealths.
  Check travel times after redistribution. When replacing a pickup, use
  the new class's bounds and origin convention. A straight classname swap
  left an ammo box embedded in geometry at a former powerup origin.

## Cut one doorway at a time

1. **Identify the boundary.** A compiled BSP can classify both outside void
   and wall as solid. For a dry, static join, sample the point hull and the
   original structural brushes in the same coordinate space. Open air marks
   the room. A solid point inside a structural brush marks material to cut.
   Treat unexplained solid as possible exterior fill and inspect it. Check
   liquids, clip brushes and moving models separately.
2. **Check the approach.** Sample the full opening and the route to the
   exterior. Require a supported floor, clear headroom, a clear corridor
   beyond the wall and no intersecting mover travel. Convergence used a
   96 by 112 unit clear approach as a candidate filter. Verify the actual
   player hull through the completed join in both directions.
3. **Split convex brushes.** For each of the six cut-box planes, save the
   outside fragment and pass only the inside remainder to the next plane.
   Discard the final interior. Remove redundant faces and reject unbounded
   or negligible-volume pieces before export. A zero-thickness frame at a
   room corner crashed qbsp during this build.
4. **Seal the perimeter.** Extend solid structure beneath the threshold and
   overlap the jambs and lintel with a structural collar. Old floors can end
   at the inside face of the wall. Omit the corridor end cap at the opening
   so the generator cannot wall it shut again. When building overlapping
   room shells, subtract adjoining open volumes from the shell walls.
5. **Compile and inspect.** Run a leak test after each join. Follow the
   compiler pointfile through the seam if it leaks. Both Convergence leaks
   occurred at doorways. Require a valid portal file, then test traversal.
   A sealed map can still have a blocked passage.

## Review the merged result

Convergence fit BSP29 at roughly 20,800 clipnodes. Measure the compiled
result against all target limits before changing formats. Preserve the
[format contract](WORKFLOW.md#compile-an-imported-map) for existing maps.
Count active edicts, static decorations and peak runtime use separately.
The entity lump alone cannot establish runtime headroom.

Compare new warnings to each source baseline. Two apparently isolated
spawns also appeared isolated in the original dm2 and dm6 checks. An
inherited warning still needs investigation. A static route finder may
miss a lift or button-operated door. In the engine, activate the mechanism,
ride it through a full cycle and verify the return route.

Compare old and new rooms with fixed render settings. Convergence's first
connectors looked much darker than dm3, and color grouping left mismatched
blue metal in dm4. Review materials by architectural role, then inspect
trim spacing and lighting from both sides of the threshold. Rebuild from
one script and repeat the same [movement probes](WORKFLOW.md#probe-movement-with-collision)
after a change.
