# Egyptra II — Eclipse

A Quake Rocket Arena map can preserve the opening of a favorite arena while
changing almost everything a player sees. Eclipse kept Egyptra's back-to-back
starts under a bridge and its original texture palette. The new layout added
two raised terraces, a running jump from the bridge to either terrace and
lower gates leading to opposite high perches.

This case study comes from an independent build using ericw-tools and Windows
QSS-M x64 Release. The checks below describe what to verify when adapting
the [harness workflow](WORKFLOW.md). The custom capture scripts and CRMod 7
checks were separate from the stock harness QA modes.

## Verify every camera pose

Continue using the post-signon `configs/connect.cfg` workflow. In a custom
capture script, print a unique shot ID, issue `setpos`, allow the camera to
settle, record `viewpos`, and capture the PNG. Match the requested XYZ to
**Player pos**. **Camera pos** includes the eye offset. Check angles with
wraparound and allow for the precision printed by the engine.

An early manual reference capture produced three valid PNGs with three different
view angles. All three player origins stayed at `0 -784 -392`. Removing an extra
console toggle restored the requested positions. A file-count check alone would
have passed. A useful regression test feeds the auditor a complete set of
filenames with a repeated, incorrect position.

## Collect the right Windows log

In the Windows QSS-M build tested here, logging starts before filesystem
initialization applies the command-line `-basedir`. The engine appends to
`qconsole.log` beside the executable. The harness currently checks stdout and a
console log under the game directory. If expected markers are missing, check the
executable directory too.

Keep the approved executable in place and isolate game files and configs per
run. Record the log offset before launch. Use unique begin and end markers,
handle rotation, and retain only the current run's evidence. Serialize launches
sharing the log if their output cannot be separated. A stale success line must
never pass a later run.

## Recover the exact texture set of one reference map

For a user-supplied reference map, identify its PAK entry and extract just that
BSP's embedded miptex records. An old worldspawn WAD path is a provenance clue.
It cannot establish that the entire original library is available. A merged
PAK-wide extraction can also replace same-named textures from the chosen map.

Once you have the standalone BSP, use the existing
[import workflow](WORKFLOW.md#compile-an-imported-map) to run
`python3 -m bspharness extract-wad /path/to/egyptra.bsp assets/wads/egyptra.wad`.
Check the recovered animation families before substituting any textures.

Read fixed-width PAK and miptex names through the first NUL before decoding.
Original files can contain unrelated bytes in the padding. Validate dimensions
and all mip offsets. Compare the rebuilt map's used textures with the reference
by name, dimensions and all four mip levels. Report any compiler-only aliases
separately.

Eclipse recovered 22 textures from `ramaps.pak → maps/egyptra.bsp`. The editor
WAD also contains a compiler-only `skip` alias of `clip`. The full historical
`qedmain.wad` was unavailable. Keep extraction examples reproducible from local
assets.

## Identify the actual duel starts before scoring a layout

State the ruleset first. In classic duel analyses, RA often means red armor.
Spell out Rocket Arena when describing the mode. The mod can supply loadouts and
select an opening pair independently of normal deathmatch spawns.

Eclipse contains four ordinary DM starts. CRMod 7 used two configured starts
under the bridge, 112 units apart and facing away from each other. Scoring only
the four DM starts misses the opening entirely. Preserve the normal duel checks
for classic duel. For a scripted Rocket Arena opening, record the actual pair,
their facing, time to first sight, choices on each side and routes to cover or
height. Check the risks of an immediate turn-around in a two-player test.

For CRMod 7 versions supporting virtual submaps, the following entries in
`configs/ra_submaps.cfg` define the opening pair. Use these coordinates only
with this BSP.

```text
map eclipse egyptra2
spawn eclipse 0 56 28 90
spawn eclipse 0 -56 28 270
```

With Rocket Arena already enabled, load the virtual name `eclipse` through the
mod. Verify the active alias, physical BSP, eligible spawn count and actual
positions. The local test confirmed two eligible starts and one observed player
placement. The other player's placement and opening balance still need a live
match.

## Check teleport exits after the mod initializes them

Track the authored entity position, the initialized player destination and the
settled position separately. CRMod 7 raises `info_teleport_destination` by 27
units during initialization. Other mods can use different rules. Apply that
adjustment only to entities handled by that code path.

| Eclipse east exit | Z | Interpretation |
|---|---:|---|
| Perch surface | 304 | Walkable floor |
| Authored marker | 308 | A player hull queried here overlaps the floor |
| Initialized destination | 335 | Clear for the player hull |
| Settled player | 328 | Feet on the perch, 24 units below the origin |

Walk through the actual trigger with collision enabled. Check exit facing,
forward travel and landing on both sides. A clear starting hull alone cannot
detect an exit that carries the player off a ledge.

## Make the visual review follow the routes

For a mirrored arena, compare the same player-height view facing each end.
Include the underside of bridges, both exits and the approach to each jump. In
Eclipse, the aerial view hid a dark lower lane and the original sun discs
disappeared against the sky. Local fill under the bridge revealed the lower
lane. Grouping the rims and dark centers into separate `func_detail` entities
let each use its own `_minlight` and `_minlight_color`. The centers used
`_lightignore 1` to keep the surrounding lights from washing out the silhouette.
Gold and turquoise identify opposite ends without changing the route dimensions.
Check recognition at normal gameplay settings and with color reduced.

Record run-up, controls, physics and endpoints for signature jumps. The 176-unit
crossing here worked from the center bridge toward both terraces in QSS-M. It is
a map-specific result. Repeat it in the intended mod before drawing conclusions
about match play.

## Package the tested combination

Keep the runtime ZIP small. Pair the BSP with its matching LIT and include
a clean in-engine capture at `id1/levelshots/egyptra2.png` for the QSS-M menu.
Keep the CRMod fragment separate so installing the map preserves existing
server settings. Document which files the [package command](WORKFLOW.md#package)
includes and stage any extras separately. Test a clean install before sharing.
Keep extracted art local and check redistribution permissions before publishing
a map or its source bundle.
