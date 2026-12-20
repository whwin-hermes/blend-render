#!/usr/bin/env python3
"""Wait for sharded render runs, download PNG frames, assemble MP4."""
import json
import os
import shutil
import subprocess
import sys
import time

REPO = "whwin-hermes/blend-render"
ROOT = os.path.expanduser("~/blend-render")
SHARDS = [
    (50640292004, 1, 220, "shard01"),
    (50640295693, 221, 440, "shard02"),
    (50640299227, 441, 660, "shard03"),
    (50640302981, 661, 880, "shard04"),
    (50640306824, 881, 1100, "shard05"),
    (50640311024, 1101, 1320, "shard06"),
    (50640314951, 1321, 1540, "shard07"),
    (50640318765, 1541, 1759, "shard08"),
]
TOTAL = 1759
FPS = 120


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"gh {args}: {r.stderr.strip()}")
    return r


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


ids = {sid for sid, *_ in SHARDS}
while True:
    out = gh("run", "list", "-R", REPO, "--limit", "30",
             "--json", "databaseId,status,conclusion").stdout
    st = {x["databaseId"]: x for x in json.loads(out)}
    pending = [i for i in ids if st.get(i, {}).get("status") != "completed"]
    log(f"completed={len(ids)-len(pending)}/{len(ids)} pending={sorted(pending)}")
    if not pending:
        break
    time.sleep(30)

bad = [(i, st[i].get("conclusion")) for i in ids if st[i].get("conclusion") != "success"]
if bad:
    log("FAILED RUNS:", bad)
    sys.exit(2)

frames_dir = os.path.join(ROOT, "frames")
shutil.rmtree(frames_dir, ignore_errors=True)
os.makedirs(frames_dir, exist_ok=True)
shutil.rmtree(os.path.join(ROOT, "shards"), ignore_errors=True)
os.makedirs(os.path.join(ROOT, "shards"), exist_ok=True)

got = {}
for sid, a, b, tag in SHARDS:
    d = os.path.join(ROOT, "shards", tag)
    r = gh("run", "download", str(sid), "-R", REPO, "-D", d, check=False)
    if r.returncode != 0:
        log(f"download failed {tag} {sid}: {r.stderr.strip()}")
        sys.exit(3)
    pngs = []
    for dp, _, fs in os.walk(d):
        for f in fs:
            if f.lower().endswith(".png"):
                pngs.append(os.path.join(dp, f))
    log(f"{tag}: {len(pngs)} png (expected {b-a+1})")
    for p in pngs:
        base = os.path.basename(p)
        digits = "".join(ch for ch in os.path.splitext(base)[0] if ch.isdigit())
        num = int(digits[-4:])
        got[num] = p
    if len(pngs) != b - a + 1:
        log(f"count mismatch in {tag}")

missing = [n for n in range(1, TOTAL + 1) if n not in got]
log(f"frames collected={len(got)} missing={len(missing)}")
if missing or len(got) != TOTAL:
    log("MISSING (first 20):", missing[:20])
    sys.exit(4)

for n in range(1, TOTAL + 1):
    os.link(got[n], os.path.join(frames_dir, f"{n:04d}.png"))

out_mp4 = os.path.join(ROOT, "Last_Light_256x144_120fps.mp4")
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
       "-i", os.path.join(frames_dir, "%04d.png"),
       "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p",
       "-movflags", "+faststart", out_mp4]
log("ffmpeg:", " ".join(cmd))
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    log("ffmpeg failed:", r.stderr[-2000:])
    sys.exit(5)

probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,size:stream=width,height,r_frame_rate,nb_frames,codec_name",
                        "-of", "json", out_mp4], capture_output=True, text=True)
info = probe.stdout
log("MP4 ready:", out_mp4, os.path.getsize(out_mp4), info)
# preview stills for chat
prev = os.path.join(ROOT, "previews")
os.makedirs(prev, exist_ok=True)
for n in (1, 440, 880, 1320, 1759):
    shutil.copyfile(os.path.join(frames_dir, f"{n:04d}.png"), os.path.join(prev, f"frame_{n:04d}.png"))
with open(os.path.join(ROOT, "collect.done"), "w") as f:
    f.write(json.dumps({"mp4": out_mp4, "size": os.path.getsize(out_mp4),
                        "probe": probe.stdout, "frames": TOTAL}))
log("DONE")
