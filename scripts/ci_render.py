"""Render driver for headless GitHub Actions runs.

Invoked as:
  blender -b scene.blend -P ci_render.py -- --frames 1 --out out/render ...
"""
import argparse
import os
import sys

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--frames", default="1",
                   help="single frame, comma list (1,3,5), or range (1-24)")
    p.add_argument("--engine", default="")
    p.add_argument("--samples", default="")
    p.add_argument("--resolution", default="")
    p.add_argument("--res-pct", default="")
    p.add_argument("--device", default="CPU")
    p.add_argument("--out", default="out/render")
    return p.parse_args(argv)


def parse_frames(spec, scene):
    spec = spec.strip()
    if not spec:
        return [scene.frame_current], False
    if "-" in spec and "," not in spec:
        a, b = spec.split("-", 1)
        return list(range(int(a), int(b) + 1)), True
    frames = [int(x) for x in spec.split(",") if x.strip()]
    return frames, len(frames) > 1


def main():
    args = parse_args()
    scene = bpy.context.scene

    if args.engine:
        scene.render.engine = args.engine
    if args.samples:
        scene.render.image_settings.file_format = "PNG"
        if scene.render.engine == "CYCLES":
            scene.cycles.samples = int(args.samples)
        else:
            try:
                scene.eevee.taa_render_samples = int(args.samples)
            except Exception:
                pass
    if args.resolution:
        w, h = args.resolution.lower().split("x")
        scene.render.resolution_x = int(w)
        scene.render.resolution_y = int(h)
    if args.res_pct:
        scene.render.resolution_percentage = int(args.res_pct)
    if scene.render.engine == "CYCLES":
        scene.cycles.device = args.device
        if args.device == "CPU":
            scene.cycles.use_denoising = True

    # Never write to a path that might be read-only: explicit absolute output.
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scene.render.filepath = out
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_file_extension = True

    frames, anim = parse_frames(args.frames, scene)
    print(f"[ci_render] engine={scene.render.engine} device={getattr(scene.cycles, 'device', None)} "
          f"samples={getattr(scene.cycles, 'samples', None)} "
          f"res={scene.render.resolution_x}x{scene.render.resolution_y}@{scene.render.resolution_percentage}% "
          f"frames={frames} out={out}", flush=True)

    if anim or len(frames) > 1:
        scene.frame_start = min(frames)
        scene.frame_end = max(frames)
        if frames != list(range(min(frames), max(frames) + 1)):
            # sparse list: render one by one
            for f in frames:
                scene.frame_set(f)
                scene.render.filepath = f"{out}_{f:04d}"
                bpy.ops.render.render(write_still=True)
        else:
            bpy.ops.render.render(animation=True)
    else:
        scene.frame_set(frames[0])
        scene.render.filepath = f"{out}_{frames[0]:04d}"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
