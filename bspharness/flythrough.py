"""Capture collision-checked, Catmull-Rom smooth QSS-M flythrough MP4 previews."""

import argparse
import json
from math import atan2, degrees, hypot
from pathlib import Path
import re
import shutil
import subprocess
import sys

from .geometry import dot, normalize, vector
from .pipeline import verified_build
from .source import read

EYE_HEIGHT = 22.0
CHUNK_FRAMES = 120
DEFAULT_PACE_FPS = 16


def catmull_rom(p0, p1, p2, p3, t):
    """Uniform Catmull-Rom interpolation across four 3D control points."""
    t2 = t * t
    t3 = t2 * t
    return tuple(
        0.5 * (
            (2.0 * p1[i])
            + (-p0[i] + p2[i]) * t
            + (2.0 * p0[i] - 5.0 * p1[i] + 4.0 * p2[i] - p3[i]) * t2
            + (-p0[i] + 3.0 * p1[i] - 3.0 * p2[i] + p3[i]) * t3
        )
        for i in range(3)
    )


def look_angles(eye, target):
    """Return Quake (pitch, yaw, roll) looking from eye toward target."""
    dx, dy, dz = target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]
    yaw = degrees(atan2(dy, dx)) % 360.0
    pitch = -degrees(atan2(dz, hypot(dx, dy)))
    return (pitch, yaw, 0.0)


def sample_waypoints(waypoints, fps=60):
    """Sample a list of {"eye", "target", "seconds"} waypoints into smooth frames.

    Interpolating 3D eye and look-target splines separately avoids Euler wrap
    artifacts and gimbal snaps around corners.
    """
    if len(waypoints) < 2:
        raise ValueError("Flythrough requires at least two waypoints")
    if fps < 1:
        raise ValueError("fps must be positive")
    pts = [tuple(map(float, w["eye"])) for w in waypoints]
    tgts = [tuple(map(float, w["target"])) for w in waypoints]
    durs = [float(w.get("seconds", 1.5)) for w in waypoints[:-1]]
    n = len(pts)

    frames = []
    for seg in range(n - 1):
        count = max(1, round(durs[seg] * fps))
        p0, p1 = pts[max(0, seg - 1)], pts[seg]
        p2, p3 = pts[seg + 1], pts[min(n - 1, seg + 2)]
        q0, q1 = tgts[max(0, seg - 1)], tgts[seg]
        q2, q3 = tgts[seg + 1], tgts[min(n - 1, seg + 2)]
        for k in range(count):
            t = k / count
            eye = catmull_rom(p0, p1, p2, p3, t)
            tgt = catmull_rom(q0, q1, q2, q3, t)
            frames.append((eye, look_angles(eye, tgt), tgt))
    frames.append((pts[-1], look_angles(pts[-1], tgts[-1]), tgts[-1]))
    return frames


def _brush_planes(brushes):
    compiled = []
    for brush in brushes:
        xs = [p[0] for p in brush.vertices]
        ys = [p[1] for p in brush.vertices]
        zs = [p[2] for p in brush.vertices]
        planes = [(normalize(f.normal), dot(normalize(f.normal), f.points[1])) for f in brush.faces]
        compiled.append((min(xs), min(ys), min(zs), max(xs), max(ys), max(zs), planes))
    return compiled


def _point_inside(point, compiled):
    x, y, z = point
    for x0, y0, z0, x1, y1, z1, planes in compiled:
        if x0 - 1e-3 <= x <= x1 + 1e-3 and y0 - 1e-3 <= y <= y1 + 1e-3 and z0 - 1e-3 <= z <= z1 + 1e-3:
            if all(dot(n, point) - d <= 1e-3 for n, d in planes):
                return True
    return False


def check_clearance(frames, brushes, clearance=18.0):
    """Return list of (frame_index, eye_xyz) where eye is within clearance of solids."""
    compiled = _brush_planes(brushes)
    offsets = [(0.0, 0.0, 0.0)]
    if clearance > 0:
        for d in (clearance, clearance * 0.5):
            for axis in range(3):
                for sign in (-1.0, 1.0):
                    v = [0.0, 0.0, 0.0]
                    v[axis] = d * sign
                    offsets.append(tuple(v))
    hits = []
    for index, (eye, _, _) in enumerate(frames):
        if any(_point_inside((eye[0] + ox, eye[1] + oy, eye[2] + oz), compiled)
               for ox, oy, oz in offsets):
            hits.append((index, eye))
    return hits


def world_solids(map_path):
    """Load non-trigger/non-water worldspawn solids from a .map source."""
    entities = read(Path(map_path))
    ignored = {"trigger", "clip", "skip"}
    return [
        sb.mapped(lambda f: f.texture)
        for sb in entities[0].brushes
        if not any(f.texture in ignored or f.texture.startswith("*") for f in sb.faces)
    ]


def build_configs(frames, fps=60, pace_fps=DEFAULT_PACE_FPS, warmup_seconds=3.0,
                  chunk_frames=CHUNK_FRAMES, fov=90):
    """Build chained QSS-M configs so large flythroughs never overflow Cbuf.

    Uses fixed host_framerate=1/fps for exact 1.0x real-time particle physics
    while pacing wall-clock rendering via host_maxfps=pace_fps so QSS-M's
    asynchronous PNG screenshot queue never drops frames.
    """
    if not frames:
        raise ValueError("Cannot build flythrough configs for zero frames")
    warmup_frames = max(0, round(warmup_seconds * fps))
    e0, a0, _ = frames[0]
    init_lines = [
        f"host_maxfps {int(pace_fps)}",
        f"host_framerate {1.0 / fps:.9f}",
        "host_timescale 0",
        "sensitivity 0",
        f"fov {fov}",
        "fov_adapt 1",
        "gamma 1",
        "contrast 1",
        "gl_texturemode GL_LINEAR_MIPMAP_LINEAR",
        "viewsize 120",
        "crosshair 0",
        "r_drawviewmodel 0",
        "r_fullbright 0",
        "r_drawflat 0",
        "r_lightmap 0",
        "gl_overbright 1",
        "gl_load24bit 1",
        "gl_max_size 0",
        "gl_picmip 0",
        "r_fastturb 0",
        "r_fastsky 0",
        "r_part_mapemitters 1",
        "con_notifytime 0",
        "con_notifylines 0",
        "scr_showfps 0",
        "cl_bob 0",
        "cl_rollangle 0",
        "god 1",
        "noclip 1",
        'alias fw10 "wait;wait;wait;wait;wait;wait;wait;wait;wait;wait"',
        f"setpos {e0[0]:.2f} {e0[1]:.2f} {e0[2] - EYE_HEIGHT:.2f} {a0[0]:.3f} {a0[1]:.3f} 0",
    ]
    tens, ones = divmod(warmup_frames, 10)
    init_lines += ["fw10"] * tens + ["wait"] * ones
    init_lines.append("exec fly_00.cfg")

    configs = {"fly_init.cfg": "\n".join(init_lines) + "\n"}
    num_chunks = (len(frames) + chunk_frames - 1) // chunk_frames
    for idx in range(num_chunks):
        chunk = frames[idx * chunk_frames:(idx + 1) * chunk_frames]
        lines = []
        for eye, ang, _ in chunk:
            lines.append(
                f"setpos {eye[0]:.2f} {eye[1]:.2f} {eye[2] - EYE_HEIGHT:.2f} "
                f"{ang[0]:.3f} {ang[1]:.3f} 0"
            )
            lines.append("wait")
            lines.append("screenshot png")
        if idx + 1 < num_chunks:
            lines.append(f"exec fly_{idx + 1:02d}.cfg")
        else:
            lines.append("wait")
            lines.append("echo FLYTHROUGH_COMPLETE")
            lines.append("quit")
        configs[f"fly_{idx:02d}.cfg"] = "\n".join(lines) + "\n"
    return configs


_SHOT_RE = re.compile(r"(\d{2}-\d{2}-\d{4}-\d{6})(?:_(\d+))?\.png$")


def sort_screenshots(shot_dir):
    """Sort QSS-M timestamped screenshots numerically (preventing _10 before _2)."""
    def key(path):
        match = _SHOT_RE.search(path.name)
        if match:
            return (0, match.group(1), int(match.group(2) or "1"))
        return (1, str(path.stat().st_mtime_ns), path.name)
    return sorted(Path(shot_dir).glob("*.png"), key=key)


def capture_and_encode(bsp, waypoints, basedir, engine, gamedir, output_mp4,
                       fps=60, width=1280, height=720, pace_fps=DEFAULT_PACE_FPS,
                       clearance=18.0, map_source=None, timeout=900, keep_frames=False):
    """Collision-check, capture in QSS-M, and encode a smooth H.264 MP4 preview."""
    bsp = Path(bsp).resolve()
    manifest = verified_build(bsp)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to encode flythrough MP4")
    frames = sample_waypoints(waypoints, fps=fps)
    source = Path(map_source) if map_source else Path(manifest["source"])
    if clearance > 0 and source.is_file():
        hits = check_clearance(frames, world_solids(source), clearance=clearance)
        if hits:
            idx, eye = hits[0]
            raise ValueError(
                f"Flythrough path hits world solids on {len(hits)} frame(s); "
                f"first at frame {idx} ({eye[0]:.1f}, {eye[1]:.1f}, {eye[2]:.1f})"
            )

    game_dir = Path(basedir).resolve() / gamedir
    if game_dir.exists():
        raise ValueError(f"Flythrough gamedir already exists: {game_dir}")
    (game_dir / "maps").mkdir(parents=True)
    (game_dir / "configs").mkdir()
    for suffix in (".bsp", ".lit"):
        src = bsp.with_suffix(suffix)
        if src.exists():
            shutil.copy2(src, game_dir / "maps" / src.name)
    runtime_root = bsp.parent / "runtime"
    if runtime_root.is_dir():
        for sub in ("textures", "gfx", "particles"):
            src = runtime_root / sub
            if src.exists():
                (game_dir / sub).symlink_to(src.resolve())

    for name, body in build_configs(frames, fps=fps, pace_fps=pace_fps).items():
        (game_dir / name).write_text(body, encoding="ascii")
    (game_dir / "configs/connect.cfg").write_text("exec fly_init.cfg\n", encoding="ascii")

    command = [
        str(Path(engine).resolve()),
        "-basedir", str(Path(basedir).resolve()),
        "-game", gamedir,
        "-window", "-width", str(width), "-height", str(height),
        "-condebug", "-nomouse", "-nosound",
        "+gl_load24bit", "1", "+gl_max_size", "0", "+gl_picmip", "0",
        "+r_fastturb", "0", "+r_fastsky", "0", "+r_part_mapemitters", "1",
        "+map", bsp.stem,
    ]
    if sys.platform == "darwin":
        command += ["-ApplePersistenceIgnoreState", "YES"]
    subprocess.run(command, cwd=game_dir, check=True, timeout=timeout)

    shots = sort_screenshots(game_dir / "screenshots")
    if len(shots) != len(frames):
        raise RuntimeError(
            f"Expected {len(frames)} screenshots, captured {len(shots)} "
            "(lower --pace-fps if QSS-M's PNG queue dropped frames)"
        )
    seq_dir = game_dir / "seq"
    seq_dir.mkdir(exist_ok=True)
    for i, shot in enumerate(shots):
        (seq_dir / f"frame_{i:05d}.png").symlink_to(shot.resolve())

    output_mp4 = Path(output_mp4).resolve()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    duration = len(frames) / fps
    fade_out = max(0.0, duration - 0.9)
    vf = f"fade=t=in:st=0:d=0.6,fade=t=out:st={fade_out:.2f}:d=0.9"
    subprocess.run([
        ffmpeg, "-y", "-v", "error",
        "-framerate", str(fps),
        "-i", str(seq_dir / "frame_%05d.png"),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output_mp4),
    ], check=True)
    if not keep_frames:
        shutil.rmtree(game_dir)
    return output_mp4


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bsp", type=Path, help="Verified BSP to preview")
    parser.add_argument("--waypoints", type=Path, required=True, help="JSON waypoint list")
    parser.add_argument("--engine", type=Path, required=True, help="Absolute QSS-M executable path")
    parser.add_argument("--basedir", type=Path, required=True, help="Isolated Quake basedir with id1/")
    parser.add_argument("--gamedir", default="flythrough_preview", help="Fresh temporary gamedir")
    parser.add_argument("--output", type=Path, required=True, help="Output MP4 path")
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--pace-fps", type=int, default=DEFAULT_PACE_FPS)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--clearance", type=float, default=18.0)
    parser.add_argument("--keep-frames", action="store_true")
    args = parser.parse_args(argv)
    waypoints = json.loads(args.waypoints.read_text(encoding="utf-8"))
    out = capture_and_encode(
        args.bsp, waypoints, args.basedir, args.engine, args.gamedir, args.output,
        fps=args.fps, width=args.width, height=args.height, pace_fps=args.pace_fps,
        clearance=args.clearance, keep_frames=args.keep_frames,
    )
    print(out)


if __name__ == "__main__":
    main()
