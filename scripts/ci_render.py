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
    cy = scene.cycles
    print(f"[ci_render] cycles: samples={cy.samples} adaptive={cy.use_adaptive_sampling} "
          f"thresh={cy.adaptive_threshold} min_samples={cy.adaptive_min_samples} "
          f"bounces max={cy.max_bounces} diff={cy.diffuse_bounces} glossy={cy.glossy_bounces} "
          f"trans={cy.transmission_bounces} denoise={cy.use_denoising} denoiser={cy.denoiser} "
          f"persistent={scene.render.use_persistent_data}", flush=True)
    print(f"[ci_render] scene={scene.name!r} range={scene.frame_start}-{scene.frame_end} "
          f"fps={scene.render.fps}/{scene.render.fps_base} camera={getattr(scene.camera, 'name', None)!r} "
          f"objects={len(bpy.data.objects)} format={scene.render.image_settings.file_format}", flush=True)
    for img in bpy.data.images:
        if img.source in {"FILE", "SEQUENCE", "MOVIE"} or img.filepath:
            fp = bpy.path.abspath(img.filepath) if img.filepath else ""
            packed = img.packed_file is not None
            exists = os.path.exists(fp) if fp else False
            print(f"[ci_render] image {img.name!r} src={img.source} packed={packed} "
                  f"exists={exists} path={img.filepath!r} size={tuple(img.size)}", flush=True)
    for lib in bpy.data.libraries:
        print(f"[ci_render] library {lib.name!r} path={lib.filepath!r} "
              f"exists={os.path.exists(bpy.path.abspath(lib.filepath))}", flush=True)
    missing = [img.name for img in bpy.data.images
               if img.packed_file is None and img.source in {"FILE", "SEQUENCE", "MOVIE"}
               and img.filepath and not os.path.exists(bpy.path.abspath(img.filepath))]
    if missing:
        print(f"[ci_render] WARNING missing images: {missing}", flush=True)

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
