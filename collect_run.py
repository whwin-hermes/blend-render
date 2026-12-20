#!/usr/bin/env python3
"""Wait for one sharded workflow run, download all PNG frames, verify, encode MP4.

Usage: collect_run.py <run_id> <out_prefix> [--fps 120] [--total N]
Env: REPO (default whwin-hermes/blend-render), ROOT (default ~/blend-render)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

REPO = os.environ.get("REPO", "whwin-hermes/blend-render")
ROOT = os.environ.get("ROOT", os.path.expanduser("~/blend-render"))


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"gh {args}: {r.stderr.strip()}")
    return r


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("out_prefix")
    ap.add_argument("--fps", type=int, default=120)
    ap.add_argument("--total", type=int, default=1759)
    ap.add_argument("--crf", type=int, default=15)
    a = ap.parse_args()

    while True:
        try:
            js = gh("run", "view", a.run_id, "-R", REPO,
                    "--json", "status,conclusion,jobs").stdout
            d = json.loads(js)
            jobs = d.get("jobs", [])
        except Exception as e:  # transient gh/API EOF: retry instead of dying
            log(f"poll error: {e}")
            time.sleep(30)
            continue
        done = sum(1 for j in jobs if j.get("conclusion"))
        log(f"status={d['status']} jobs={done}/{len(jobs) or '?'} conclusion={d.get('conclusion')}")
        if d["status"] == "completed":
            break
        time.sleep(60)

    if d.get("conclusion") != "success":
        failed = [(j["name"], j.get("conclusion")) for j in jobs if j.get("conclusion") != "success"]
        log("RUN NOT SUCCESSFUL:", failed[:10])
        sys.exit(2)

    dl = os.path.join(ROOT, f"dl_{a.run_id}")
    shutil.rmtree(dl, ignore_errors=True)
    os.makedirs(dl, exist_ok=True)
    r = gh("run", "download", a.run_id, "-R", REPO, "-D", dl, check=False)
    if r.returncode != 0:
        log("download failed:", r.stderr.strip())
        sys.exit(3)

    got = {}
    for dp, _, fs in os.walk(dl):
        for f in fs:
            if not f.lower().endswith(".png"):
                continue
            base = os.path.splitext(f)[0]
            digits = "".join(ch for ch in base if ch.isdigit())
            if len(digits) < 4:
                continue
            got[int(digits[-4:])] = os.path.join(dp, f)

    missing = [n for n in range(1, a.total + 1) if n not in got]
    log(f"png={len(got)} unique={len(set(got.values()))} missing={len(missing)} {missing[:15]}")
    if len(got) != a.total or missing:
        sys.exit(4)

    frames_dir = os.path.join(ROOT, f"frames_{a.out_prefix}")
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    for n in range(1, a.total + 1):
        os.link(got[n], os.path.join(frames_dir, f"{n:04d}.png"))

    out_mp4 = os.path.join(ROOT, f"{a.out_prefix}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps),
           "-i", os.path.join(frames_dir, "%04d.png"),
           "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf),
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    log("ffmpeg:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("ffmpeg failed:", r.stderr[-2000:])
        sys.exit(5)

    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration,size:stream=width,height,r_frame_rate,nb_frames,codec_name",
                            "-of", "json", out_mp4], capture_output=True, text=True)
    log("MP4 ready:", out_mp4, os.path.getsize(out_mp4))
    log(probe.stdout)
    with open(os.path.join(ROOT, f"{a.out_prefix}.done"), "w") as f:
        f.write(json.dumps({"mp4": out_mp4, "size": os.path.getsize(out_mp4),
                            "probe": probe.stdout, "frames": a.total}))
    log("DONE")


if __name__ == "__main__":
    main()
