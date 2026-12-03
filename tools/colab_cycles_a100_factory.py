"""A100-80GB Saturated Cycles Factory:
NVMe asset mirror -> Dual-Worker Parallel Blender 4.2 LTS Cycles (128 spp + GPU OIDN)
-> Batched Fused-TTA Practical-RIFE v4.25 (scale=1.0, exact 2.0x 30->60fps) -> BT.709 CRF12 masters.

Stages (run as: python3 colab_cycles_a100_factory.py <stage>):
  env      install Blender 4.2 LTS (linux-x64) + system libs, mirror assets to NVMe, probe Cycles GPU
  preview  render hero preview frames of all acts (parallel), build 2x2 contact sheets + luma stats on Drive
  render   dual-worker parallel 30fps Cycles frame render per act (resumable, async Drive sync)
  rife     batched GPU exact 2.0x RIFE v4.25 (scale=1.0 + fused bidirectional TTA) -> CRF12 BT.709 MP4
  verify   ffprobe every master (1920x1080, 60/1, exact frame count, bt709)
  status   print what already exists
"""
import concurrent.futures
import glob
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request

DRIVE_BASE = os.environ.get("DRIVE_BASE", "/content/drive/MyDrive/stardust_ruler")
FACTORY_DIR = os.environ.get("FACTORY_DIR", os.path.join(DRIVE_BASE, "cycles_factory"))
BLENDER_SCRIPT_DIR = os.environ.get("BLENDER_SCRIPT_DIR", os.path.join(FACTORY_DIR, "blender"))
SCRIPTS_OVERRIDE_DIR = os.environ.get("SCRIPTS_OVERRIDE_DIR", os.path.join(FACTORY_DIR, "scripts"))
ASSETS_DIR = os.environ.get("ASSETS_DIR", os.path.join(FACTORY_DIR, "assets"))
PREVIEW_DIR = os.path.join(FACTORY_DIR, "previews")
FRAMES_DRIVE = os.path.join(FACTORY_DIR, "frames")
OUT_60_DRIVE = os.environ.get("OUT_60_DRIVE", os.path.join(DRIVE_BASE, "cycles_60fps"))
LOCAL_ROOT = os.environ.get("LOCAL_ROOT", "/content/cycles_work")


def _pick_ram_work_root():
    override = os.environ.get("WORK_SHM_ROOT", "").strip()
    if override:
        return override
    if os.environ.get("USE_SHM", "1") != "0" and os.path.isdir("/dev/shm"):
        try:
            if shutil.disk_usage("/dev/shm").free >= 30 * (1024 ** 3):
                return "/dev/shm/cycles_work"
        except OSError:
            pass
    return LOCAL_ROOT


LOCAL_RAM_ROOT = _pick_ram_work_root()
LOCAL_FRAMES = os.environ.get("LOCAL_FRAMES_DIR", os.path.join(LOCAL_RAM_ROOT, "frames"))
LOCAL_CHUNKS = os.environ.get("LOCAL_CHUNKS_DIR", os.path.join(LOCAL_RAM_ROOT, "chunks"))
LOCAL_PREVIEW = os.environ.get("LOCAL_PREVIEW_DIR", os.path.join(LOCAL_ROOT, "preview"))
LOCAL_60 = os.environ.get("LOCAL_60_DIR", os.path.join(LOCAL_RAM_ROOT, "out60"))
LOCAL_INPUTS = os.path.join(LOCAL_ROOT, "inputs")
LOCAL_ASSETS = os.path.join(LOCAL_INPUTS, "assets")
LOCAL_SCRIPTS = os.path.join(LOCAL_ROOT, "blender_scripts")
BLENDER_ROOT = os.environ.get("BLENDER_ROOT", "/content/blender")

# act key -> spec. frames = 30fps Cycles frames, out60 = exact 2.0x target frame count
ACTS = {
    "act01_street": {
        "script": "build_street_cycles.py", "frames": 480, "out60": 960, "mp4": "act01_1080p60.mp4",
        "out_flags": ["--out"], "extra": [], "keys": ["act01", "street"],
    },
    "act02_orbit": {
        "script": "build_space_3d_cycles.py", "frames": 660, "out60": 1320, "mp4": "act02_1080p60.mp4",
        "out_flags": ["--out-dir", "--out"], "extra": ["--act", "2"], "keys": ["act02", "orbit"],
    },
    "act03_relativity": {
        "script": "build_atomic_clock_cycles.py", "frames": 720, "out60": 1440, "mp4": "act03_1080p60.mp4",
        "out_flags": ["--out"], "extra": [], "keys": ["act03", "clock", "relativity"],
    },
    "act05_bridge": {
        "script": "build_space_3d_cycles.py", "frames": 720, "out60": 1440, "mp4": "act05_1080p60.mp4",
        "out_flags": ["--out-dir", "--out"], "extra": ["--act", "5"], "keys": ["act05", "bridge"],
    },
    "act07_mine": {
        "script": "build_mine_3d_cycles.py", "frames": 720, "out60": 1440, "mp4": "act07_1080p60.mp4",
        "out_flags": ["--out", "--out-dir"], "extra": [], "keys": ["act07", "mine"],
    },
}
ACT_ORDER = ["act01_street", "act02_orbit", "act03_relativity", "act05_bridge", "act07_mine"]
FRAME_RE = re.compile(r"^f(\d{4,5})\.jpg$", re.IGNORECASE)


def sh(cmd, check=True, **kw):
    print("+", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    res = subprocess.run(cmd, shell=isinstance(cmd, str), text=True, **kw)
    if check and res.returncode != 0:
        raise RuntimeError(f"command failed ({res.returncode}): {cmd}")
    return res


def selected_acts():
    env = os.environ.get("ONLY_ACTS", "").strip()
    if not env:
        return list(ACT_ORDER)
    tokens = [x.strip() for x in env.split(",") if x.strip()]
    ordered = []
    for tok in tokens:
        for a in ACT_ORDER:
            if (a == tok or a.split("_")[0] == tok) and a not in ordered:
                ordered.append(a)
    return ordered


def get_gpu_vram_gb():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            text=True,
        ).strip().splitlines()[0]
        return float(out) / 1024.0
    except Exception:
        return 0.0


def pick_cycles_workers(vram_gb=None):
    override = os.environ.get("CYCLES_WORKERS", "").strip()
    if override:
        return max(1, int(override))
    if vram_gb is None:
        vram_gb = get_gpu_vram_gb()
    # A100-40GB / A100-80GB / G4-96GB: 2 concurrent Blender processes hide inter-frame CPU/BVH/OIDN/IO gaps
    return 2 if vram_gb >= 38.0 else 1


def pick_rife_batch(vram_gb=None):
    override = os.environ.get("RIFE_BATCH", "").strip()
    if override:
        return max(1, int(override))
    if vram_gb is None:
        vram_gb = get_gpu_vram_gb()
    if vram_gb >= 70.0:
        return 24
    if vram_gb >= 38.0:
        return 8
    if vram_gb >= 20.0:
        return 4
    return 1


# ---------------------------------------------------------------- NVMe mirror & bundle fallback
def find_bundle_tar():
    cands = [
        os.environ.get("BEIDOU_BUNDLE", "").strip(),
        os.path.join(FACTORY_DIR, "beidou_a100_cycles_bundle.tar.gz"),
        os.path.join(DRIVE_BASE, "cloud_render", "beidou_a100_cycles_bundle.tar.gz"),
        os.path.join(DRIVE_BASE, "beidou_a100_cycles_bundle.tar.gz"),
    ]
    return next((c for c in cands if c and os.path.exists(c)), None)


def _sync_tree_fast(src_dir, dst_dir):
    if not src_dir or not os.path.isdir(src_dir):
        return 0
    copied = 0
    for root, _, files in os.walk(src_dir):
        rel = os.path.relpath(root, src_dir)
        out_root = dst_dir if rel == "." else os.path.join(dst_dir, rel)
        os.makedirs(out_root, exist_ok=True)
        for fn in files:
            s = os.path.join(root, fn)
            d = os.path.join(out_root, fn)
            if (
                not os.path.exists(d)
                or os.path.getsize(d) != os.path.getsize(s)
                or os.path.getmtime(s) > os.path.getmtime(d) + 1.0
            ):
                shutil.copy2(s, d)
                copied += 1
    return copied


def ensure_local_scripts_and_assets():
    """Mirror Blender scripts, 8K Earth/PBR assets, and vehicle_models onto local NVMe for zero Drive FUSE stalls."""
    os.makedirs(LOCAL_SCRIPTS, exist_ok=True)
    os.makedirs(LOCAL_ASSETS, exist_ok=True)

    # 1. If bundle tar exists and either loose scripts or assets are missing on Drive, extract once to NVMe
    bundle = find_bundle_tar()
    bundle_dir = os.path.join(LOCAL_ROOT, "bundle_unpacked")
    b_scripts = os.path.join(bundle_dir, "02-工程中间产物(Workspace)", "blender")
    need_bundle = (
        any(not os.path.exists(os.path.join(BLENDER_SCRIPT_DIR, ACTS[a]["script"])) for a in ACT_ORDER)
        or not os.path.isdir(ASSETS_DIR)
        or len(os.listdir(ASSETS_DIR)) < 5
    )
    if bundle and need_bundle:
        marker = os.path.join(bundle_dir, ".extracted.json")
        st = os.stat(bundle)
        already = False
        if os.path.exists(marker):
            try:
                prev = json.load(open(marker, "r", encoding="utf-8"))
                already = (prev.get("size") == st.st_size and abs(prev.get("mtime", 0) - st.st_mtime) < 1.0)
            except Exception:
                pass
        if not already:
            os.makedirs(bundle_dir, exist_ok=True)
            t0 = time.time()
            print(f"[nvme] Extracting bundle {bundle} ({st.st_size / 1048576:.1f} MB) -> {bundle_dir}", flush=True)
            with tarfile.open(bundle, "r:gz") as tf:
                tf.extractall(bundle_dir)
            with open(marker, "w", encoding="utf-8") as f:
                json.dump({"size": st.st_size, "mtime": st.st_mtime}, f)
            print(f"[nvme] Bundle extracted in {time.time() - t0:.1f}s", flush=True)

        b_assets = os.path.join(bundle_dir, "01-输入素材库(Inputs)", "assets")
        b_vehicles = os.path.join(bundle_dir, "01-输入素材库(Inputs)", "vehicle_models")
        _sync_tree_fast(b_scripts, LOCAL_SCRIPTS)
        _sync_tree_fast(b_assets, LOCAL_ASSETS)
        if os.path.isdir(b_vehicles):
            _sync_tree_fast(b_vehicles, os.path.join(LOCAL_INPUTS, "vehicle_models"))

    # 2. Overlay any newer loose Drive scripts / assets onto NVMe (cycles_factory/scripts/ wins last)
    n_scr = _sync_tree_fast(BLENDER_SCRIPT_DIR, LOCAL_SCRIPTS)
    n_ovr = _sync_tree_fast(SCRIPTS_OVERRIDE_DIR, LOCAL_SCRIPTS)
    if os.path.isdir(b_scripts):
        _sync_tree_fast(BLENDER_SCRIPT_DIR, b_scripts)
        _sync_tree_fast(SCRIPTS_OVERRIDE_DIR, b_scripts)
    n_ast = _sync_tree_fast(ASSETS_DIR, LOCAL_ASSETS)
    drive_vehicles = os.path.join(os.path.dirname(ASSETS_DIR), "vehicle_models")
    if os.path.isdir(drive_vehicles):
        _sync_tree_fast(drive_vehicles, os.path.join(LOCAL_INPUTS, "vehicle_models"))
    if n_scr or n_ovr or n_ast:
        print(f"[nvme] Mirrored scripts={n_scr}, override_scripts={n_ovr}, assets={n_ast} -> {LOCAL_ROOT}", flush=True)
    return LOCAL_SCRIPTS, LOCAL_ASSETS


# ---------------------------------------------------------------- Blender / env
def blender_bin():
    cand = os.path.join(BLENDER_ROOT, "blender")
    return cand if os.path.exists(cand) else shutil.which("blender")


def ensure_blender():
    if blender_bin():
        print("Blender already installed:", blender_bin(), flush=True)
        return blender_bin()
    sh("apt-get -qq update && apt-get -qq install -y libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 "
       "libsm6 libxkbcommon0 libegl1 libxext6 xz-utils 2>&1 | tail -3", check=False)
    index = urllib.request.urlopen("https://download.blender.org/release/Blender4.2/", timeout=60).read().decode("utf-8", "ignore")
    vers = sorted(set(re.findall(r"blender-(4\.2\.\d+)-linux-x64\.tar\.xz", index)), key=lambda v: tuple(int(x) for x in v.split(".")))
    if not vers:
        raise RuntimeError("No Blender 4.2 linux-x64 tarball found at download.blender.org")
    ver = vers[-1]
    url = f"https://download.blender.org/release/Blender4.2/blender-{ver}-linux-x64.tar.xz"
    sh(f"wget -q -O /content/blender.tar.xz {url}")
    os.makedirs(BLENDER_ROOT, exist_ok=True)
    sh(f"tar -xf /content/blender.tar.xz -C {BLENDER_ROOT} --strip-components=1")
    os.remove("/content/blender.tar.xz")
    print("Blender installed:", ver, blender_bin(), flush=True)
    return blender_bin()


GPU_PROBE = r'''
import bpy
prefs = bpy.context.preferences.addons["cycles"].preferences
chosen = None
for dev_type in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev_type
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == dev_type]
        if gpus:
            chosen = dev_type
            for d in prefs.devices:
                d.use = (d.type == dev_type)
            break
    except Exception as exc:
        print("probe fail", dev_type, exc)
print("CYCLES_GPU_PROBE:", chosen, [(d.name, d.type, d.use) for d in prefs.devices])
'''


def probe_gpu(require_optix=False):
    b = blender_bin()
    probe_py = os.path.join(LOCAL_ROOT, "gpu_probe.py")
    os.makedirs(LOCAL_ROOT, exist_ok=True)
    with open(probe_py, "w", encoding="utf-8") as f:
        f.write(GPU_PROBE)
    res = subprocess.run([b, "-b", "-noaudio", "--python", probe_py], capture_output=True, text=True, check=False)
    out = (res.stdout or "") + "\n" + (res.stderr or "")
    for line in out.splitlines():
        if "CYCLES_GPU_PROBE:" in line or "probe fail" in line:
            print(line, flush=True)
    if require_optix and os.environ.get("ALLOW_CUDA_FALLBACK", "0") != "1":
        if "CYCLES_GPU_PROBE: OPTIX" not in out:
            raise RuntimeError(f"OPTIX backend required and must not degrade to CUDA/CPU! Probe output:\n{out[-1200:]}")
    return out


def stage_env():
    os.makedirs(LOCAL_ROOT, exist_ok=True)
    ensure_blender()
    probe_gpu()
    scripts_dir, assets_dir = ensure_local_scripts_and_assets()
    vram = get_gpu_vram_gb()
    sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", check=False)
    missing = [a for a in ACT_ORDER if not os.path.exists(os.path.join(scripts_dir, ACTS[a]["script"]))]
    print(f"NVMe scripts: {scripts_dir} | missing={sorted(set(ACTS[a]['script'] for a in missing))}", flush=True)
    print(f"NVMe assets: {assets_dir} ({len(os.listdir(assets_dir))} files)", flush=True)
    print(f"Auto-tuned A100 profile: vram={vram:.1f}GB | CYCLES_WORKERS={pick_cycles_workers(vram)} | RIFE_BATCH={pick_rife_batch(vram)}", flush=True)
    print("ENV_STAGE_DONE", flush=True)


# ---------------------------------------------------------------- Blender command building
def script_supports(script_path, flag):
    try:
        with open(script_path, "r", encoding="utf-8", errors="ignore") as f:
            return flag in f.read()
    except OSError:
        return False


def build_blender_cmd(act, out_target, samples, start=None, end=None, preview=False, scripts_dir=None, assets_dir=None):
    spec = ACTS[act]
    sdir = scripts_dir or LOCAL_SCRIPTS
    adir = assets_dir or LOCAL_ASSETS
    script = os.path.join(sdir, spec["script"])
    if not os.path.exists(script):
        script = os.path.join(BLENDER_SCRIPT_DIR, spec["script"])
    if not os.path.exists(script):
        raise FileNotFoundError(script)
    cmd = [blender_bin(), "-b", "-noaudio", "-P", script, "--"]
    cmd += spec["extra"]
    out_flag = next((f for f in spec["out_flags"] if script_supports(script, f)), spec["out_flags"][0])
    cmd += [out_flag, out_target]
    if script_supports(script, "--assets-dir"):
        cmd += ["--assets-dir", adir if os.path.isdir(adir) and os.listdir(adir) else ASSETS_DIR]
    if script_supports(script, "--device"):
        cmd += ["--device", os.environ.get("CYCLES_DEVICE", "OPTIX")]
    if script_supports(script, "--samples"):
        cmd += ["--samples", str(samples)]
    res_scale = os.environ.get("RES_SCALE", "").strip()
    if res_scale and script_supports(script, "--res-scale"):
        cmd += ["--res-scale", res_scale]
    if preview:
        cmd += ["--preview"]
    else:
        if start is not None and script_supports(script, "--start"):
            cmd += ["--start", str(start)]
        if end is not None and script_supports(script, "--end"):
            cmd += ["--end", str(end)]
    return cmd


def locate_frames_dir(root, spec, sub=None):
    """Find the directory under root that holds f####.jpg for this act (script naming may differ)."""
    best, best_n = None, 0
    if not os.path.isdir(root):
        return None
    for dirpath, _, filenames in os.walk(root):
        if sub is None and os.path.basename(dirpath) == "_preview":
            continue
        n = sum(1 for fn in filenames if FRAME_RE.match(fn))
        if sub == "_preview":
            if os.path.basename(dirpath) == "_preview" and any(fn.lower().endswith((".jpg", ".png")) for fn in filenames):
                return dirpath
            continue
        if n > best_n:
            best, best_n = dirpath, n
    return best


def frame_set(path):
    out = set()
    if path and os.path.isdir(path):
        for fn in os.listdir(path):
            m = FRAME_RE.match(fn)
            if m and os.path.getsize(os.path.join(path, fn)) > 4096:
                out.add(int(m.group(1)))
    return out


def missing_ranges(have, total, chunk):
    missing = [i for i in range(1, total + 1) if i not in have]
    ranges = []
    for i in missing:
        if ranges and i == ranges[-1][1] + 1 and (ranges[-1][1] - ranges[-1][0] + 1) < chunk:
            ranges[-1][1] = i
        else:
            ranges.append([i, i])
    return [(a, b) for a, b in ranges]


_COPY_LOCK = threading.Lock()


def copy_new(src_dir, dst_dir):
    if not src_dir or not os.path.isdir(src_dir):
        return 0
    os.makedirs(dst_dir, exist_ok=True)
    n = 0
    with _COPY_LOCK:
        for fn in os.listdir(src_dir):
            if not FRAME_RE.match(fn):
                continue
            s, d = os.path.join(src_dir, fn), os.path.join(dst_dir, fn)
            sz = os.path.getsize(s)
            if sz > 4096 and (not os.path.exists(d) or os.path.getsize(d) != sz):
                tmp = f"{d}.{os.getpid()}.{threading.get_ident()}.tmp"
                for attempt in range(3):
                    try:
                        shutil.copyfile(s, tmp)
                        os.replace(tmp, d)
                        n += 1
                        break
                    except OSError:
                        if os.path.exists(tmp):
                            try:
                                os.remove(tmp)
                            except OSError:
                                pass
                        if attempt == 2:
                            raise
                        time.sleep(0.3)
    return n


# ---------------------------------------------------------------- preview stage (parallel)
def luma_stats(img_bgr):
    import cv2
    import numpy as np
    g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    return {
        "mean_luma": round(float(g.mean()), 1),
        "dark_ratio_lt12": round(float((g < 12).mean()) * 100, 2),
        "p95": round(float(np.percentile(g, 95)), 1),
    }


def _run_preview_one(act, samples, scripts_dir, assets_dir):
    import cv2
    import numpy as np
    out_root = os.path.join(LOCAL_PREVIEW, act)
    shutil.rmtree(out_root, ignore_errors=True)
    os.makedirs(out_root, exist_ok=True)
    t0 = time.time()
    cmd = build_blender_cmd(act, out_root, samples, preview=True, scripts_dir=scripts_dir, assets_dir=assets_dir)
    res = sh(cmd, check=False)
    pdir = locate_frames_dir(out_root, ACTS[act], sub="_preview") or out_root
    imgs = sorted(glob.glob(os.path.join(pdir, "*.jpg")) + glob.glob(os.path.join(pdir, "*.png")))
    if res.returncode != 0 or not imgs:
        print(f"[preview] {act} FAILED rc={res.returncode} imgs={len(imgs)}", flush=True)
        return act, {"error": f"rc={res.returncode}", "images": len(imgs)}
    tiles, stats = [], []
    for p in imgs[:4]:
        im = cv2.imread(p)
        stats.append(dict(luma_stats(im), file=os.path.basename(p)))
        tiles.append(cv2.resize(im, (960, 540), interpolation=cv2.INTER_AREA))
    while len(tiles) < 4:
        tiles.append(np.zeros((540, 960, 3), np.uint8))
    sheet = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])])
    sheet_path = os.path.join(PREVIEW_DIR, f"{act}_preview_sheet.jpg")
    cv2.imwrite(sheet_path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 93])
    for p in imgs[:4]:
        shutil.copy2(p, os.path.join(PREVIEW_DIR, f"{act}_{os.path.basename(p)}"))
    dt = round(time.time() - t0, 1)
    sec_per_frame = round(dt / max(1, len(imgs[:4])), 2)
    info = {"sheet": sheet_path, "seconds": dt, "sec_per_frame_incl_startup": sec_per_frame, "stats": stats}
    print(f"[preview] {act} -> {sheet_path} ({dt}s, ~{sec_per_frame}s/f) {stats}", flush=True)
    return act, info


def stage_preview():
    scripts_dir, assets_dir = ensure_local_scripts_and_assets()
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    samples = int(os.environ.get("PREVIEW_SAMPLES", "48"))
    workers = pick_cycles_workers()
    acts = selected_acts()
    report = {}
    print(f"[preview] Running {len(acts)} acts with {workers} parallel Cycles worker(s) @ {samples} spp", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_run_preview_one, act, samples, scripts_dir, assets_dir) for act in acts]
        for fut in concurrent.futures.as_completed(futs):
            act, info = fut.result()
            report[act] = info
    ordered = {a: report[a] for a in acts if a in report}
    with open(os.path.join(PREVIEW_DIR, "preview_report.json"), "w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
    print("PREVIEW_STAGE_DONE (STOP HERE: wait for @qa-verifier aesthetic approval before the render stage)", flush=True)


# ---------------------------------------------------------------- render stage (dual-worker parallel + async Drive sync)
def stage_render():
    scripts_dir, assets_dir = ensure_local_scripts_and_assets()
    probe_gpu(require_optix=True)
    for act in selected_acts():
        sp = os.path.join(scripts_dir, ACTS[act]["script"])
        txt = open(sp, "r", encoding="utf-8", errors="ignore").read()
        if "volume_bounces" not in txt or "volume_step_rate" not in txt:
            raise RuntimeError(f"{sp}: missing OPTIX volume_bounces/volume_step_rate fast path")
    samples = int(os.environ.get("RENDER_SAMPLES", "64"))
    base_chunk = int(os.environ.get("RENDER_CHUNK", "180"))
    workers = pick_cycles_workers()
    os.makedirs(LOCAL_FRAMES, exist_ok=True)
    os.makedirs(LOCAL_CHUNKS, exist_ok=True)
    shm_free_gb = shutil.disk_usage(os.path.dirname(LOCAL_FRAMES)).free / (1024 ** 3)
    print(
        f"[render] A100 saturated config: samples={samples}, chunk={base_chunk}, parallel_workers={workers}, "
        f"ram_work={LOCAL_RAM_ROOT} (free={shm_free_gb:.1f}GB), optix=LOCKED",
        flush=True,
    )

    # Background Drive sync queue so GPU rendering never stalls on Google Drive FUSE writes
    sync_q = queue.Queue()
    sync_err = []

    def sync_worker():
        try:
            while True:
                item = sync_q.get()
                if item is None:
                    break
                src_d, dst_d, label = item
                t_s = time.time()
                n = copy_new(src_d, dst_d)
                if n:
                    print(f"  [drive-sync] {label}: synced {n} frames -> {dst_d} ({time.time() - t_s:.1f}s)", flush=True)
        except Exception as exc:
            sync_err.append(exc)

    sync_t = threading.Thread(target=sync_worker, daemon=True)
    sync_t.start()

    try:
        for act in selected_acts():
            spec = ACTS[act]
            total = spec["frames"]
            local_dir = os.path.join(LOCAL_FRAMES, act)
            drive_dir = os.path.join(FRAMES_DRIVE, act)
            os.makedirs(local_dir, exist_ok=True)

            # Resume any existing frames from NVMe or Drive into active working dir (LOCAL_FRAMES)
            nvme_dir = os.path.join(LOCAL_ROOT, "frames", act)
            if os.path.abspath(nvme_dir) != os.path.abspath(local_dir) and os.path.isdir(nvme_dir):
                restored_nvme = copy_new(nvme_dir, local_dir)
                if restored_nvme:
                    print(f"[render] {act}: resumed {restored_nvme} frames from NVMe -> {local_dir}", flush=True)
            if os.path.isdir(drive_dir):
                restored = copy_new(drive_dir, local_dir)
                if restored:
                    print(f"[render] {act}: resumed {restored} frames from Drive -> {local_dir}", flush=True)

            t_act = time.time()
            guard = 0
            while True:
                if sync_err:
                    raise sync_err[0]
                have = frame_set(local_dir)
                n_missing = total - len(have)
                if n_missing <= 0:
                    break
                guard += 1
                if guard > 30:
                    raise RuntimeError(f"{act}: render loop guard tripped, still missing {n_missing} frames")

                # Balance chunk across workers so dual Blender finishes simultaneously with minimal BVH rebuilds
                eff_chunk = min(base_chunk, max(60, math.ceil(n_missing / workers))) if workers > 1 else base_chunk
                ranges = missing_ranges(have, total, eff_chunk)
                batch_ranges = ranges[:workers]
                print(
                    f"[render] {act} have={len(have)}/{total} -> launching {len(batch_ranges)} parallel chunk(s): {batch_ranges}",
                    flush=True,
                )

                def run_chunk(rng):
                    a, b = rng
                    cdir = os.path.join(LOCAL_CHUNKS, f"{act}_{a:04d}_{b:04d}")
                    shutil.rmtree(cdir, ignore_errors=True)
                    os.makedirs(cdir, exist_ok=True)
                    t0 = time.time()
                    cmd = build_blender_cmd(
                        act, cdir, samples, start=a, end=b,
                        scripts_dir=scripts_dir, assets_dir=assets_dir,
                    )
                    sh(cmd)
                    fdir = locate_frames_dir(cdir, spec)
                    if not fdir:
                        raise RuntimeError(f"{act}: chunk {a}-{b} produced no f####.jpg under {cdir}")
                    n_new = copy_new(fdir, local_dir)
                    if n_new == 0:
                        raise RuntimeError(f"{act}: chunk {a}-{b} yielded 0 valid frames")
                    dt = max(0.1, time.time() - t0)
                    fps = n_new / dt
                    shutil.rmtree(cdir, ignore_errors=True)
                    print(f"  [chunk] {act} {a}-{b}: {n_new}f in {dt:.1f}s ({fps:.2f} fps)", flush=True)
                    return n_new

                with concurrent.futures.ThreadPoolExecutor(max_workers=len(batch_ranges)) as ex:
                    futs = [ex.submit(run_chunk, rng) for rng in batch_ranges]
                    for fut in concurrent.futures.as_completed(futs):
                        fut.result()

                # Queue async Drive backup after each parallel wave
                sync_q.put((local_dir, drive_dir, f"{act} wave-{guard}"))

            have = frame_set(local_dir)
            if len(have) != total or min(have) != 1 or max(have) != total:
                raise RuntimeError(f"{act}: expected frames 1..{total}, got {len(have)} (min={min(have) if have else None})")
            # Synchronous final Drive mirror & verification before cleaning /dev/shm cache
            n_final = copy_new(local_dir, drive_dir)
            drive_have = frame_set(drive_dir)
            if len(drive_have) != total or min(drive_have) != 1 or max(drive_have) != total:
                raise RuntimeError(f"{act}: Drive mirror incomplete ({len(drive_have)}/{total})")
            if n_final:
                print(f"  [drive-sync] {act} final verified ({len(drive_have)}/{total}, +{n_final} synced)", flush=True)
            if LOCAL_RAM_ROOT.startswith("/dev/shm") and os.path.isdir(local_dir):
                shutil.rmtree(local_dir, ignore_errors=True)
                shm_free_gb = shutil.disk_usage("/dev/shm").free / (1024 ** 3)
                print(f"[shm] Pruned archived {act} from /dev/shm (free={shm_free_gb:.1f}GB)", flush=True)
            elapsed = max(0.1, time.time() - t_act)
            print(
                f"[render] {act} COMPLETE {total} frames in {elapsed:.0f}s ({total / elapsed:.2f} eff fps, samples={samples})",
                flush=True,
            )
    finally:
        sync_q.put(None)
        sync_t.join()

    if sync_err:
        raise sync_err[0]
    print("RENDER_STAGE_DONE", flush=True)


# ---------------------------------------------------------------- rife stage (batched GPU fused TTA + fast CRF12)
def plan_output(n_src):
    """Exact 2.0x: for source i emit original, then midpoint(i, i+1); last source is held once more."""
    for i in range(n_src):
        yield ("src", i)
        yield ("mid", i) if i < n_src - 1 else ("src", i)


def stage_rife():
    import cv2
    import numpy as np
    import torch
    import torch.nn.functional as F
    sys.path.insert(0, os.environ.get("BASE_DIR", "/content"))
    import colab_a100_enhance_rife as base

    torch.backends.cudnn.benchmark = True
    use_tta = os.environ.get("RIFE_TTA", "1") != "0"
    scale = float(os.environ.get("RIFE_SCALE", "1.0"))
    rife_batch = pick_rife_batch()
    # Default OFF for native 1080p frames; auto-ON (100% Real-ESRGAN x4v3 85/15 -> Lanczos 1080p) when input < 1080p
    refine_on = os.environ.get("ESRGAN_REFINE", "0") == "1"
    blend = float(os.environ.get("ESRGAN_BLEND", "0.30"))
    esrgan_wdn = float(os.environ.get("ESRGAN_WDN_WEIGHT", "0.15"))
    soft_thresh = float(os.environ.get("SOFT_CUT_MAD") or os.environ.get("CUT_MAD_THRESHOLD") or "999.0")
    hard_thresh = float(os.environ.get("HARD_CUT_MAD", "999.0"))
    rife_preset = os.environ.get("RIFE_X264_PRESET", "medium")
    rife_crf = os.environ.get("RIFE_X264_CRF", "13")
    vram_gb = get_gpu_vram_gb()
    esrgan_batch = int(os.environ.get("ESRGAN_BATCH", "16" if vram_gb >= 70.0 else ("6" if vram_gb >= 38.0 else "2")))

    rife = base.load_rife()

    # Probe batched FP16 fused-TTA RIFE downward across safe A100-80GB VRAM limits
    if rife_batch > 1:
        candidates = sorted({x for x in (rife_batch, 32, 24, 16, 8, 4, 1) if x <= max(rife_batch, 32 if not os.environ.get("RIFE_BATCH") else rife_batch)}, reverse=True)
        chosen_batch = 1
        for cand in candidates:
            try:
                p0 = torch.rand((cand, 3, 1088, 1920), device="cuda", dtype=torch.float16)
                p1 = torch.rand((cand, 3, 1088, 1920), device="cuda", dtype=torch.float16)
                torch.cuda.synchronize()
                t_p = time.time()
                with torch.no_grad(), torch.amp.autocast("cuda", dtype=torch.float16):
                    if use_tta:
                        cat_a = torch.cat([p0, p1], dim=0)
                        cat_b = torch.cat([p1, p0], dim=0)
                        out = rife.inference(cat_a, cat_b, timestep=0.5, scale=scale)
                        _ = 0.5 * (out[:cand] + out[cand:])
                        del cat_a, cat_b, out, _
                    else:
                        out = rife.inference(p0, p1, timestep=0.5, scale=scale)
                        del out
                torch.cuda.synchronize()
                dt_p = time.time() - t_p
                del p0, p1
                torch.cuda.empty_cache()
                chosen_batch = cand
                print(
                    f"[rife-probe] Fused FP16 TTA OK: batch={cand} pairs ({cand * 2} 1088p imgs) "
                    f"in {dt_p:.3f}s ({cand / max(1e-4, dt_p):.1f} pairs/s)",
                    flush=True,
                )
                break
            except Exception as exc:
                torch.cuda.empty_cache()
                print(f"[rife-probe] batch={cand} skipped ({type(exc).__name__})", flush=True)
        rife_batch = chosen_batch

    esrgan = None

    def ensure_esrgan():
        nonlocal esrgan
        if esrgan is None:
            esrgan = base.load_esrgan_blended(denoise_weight=esrgan_wdn)
            print(
                f"[esrgan] Loaded Real-ESRGAN x4v3 (general={1.0 - esrgan_wdn:.2f}, wdn={esrgan_wdn:.2f}, batch={esrgan_batch})",
                flush=True,
            )
        return esrgan

    if refine_on:
        ensure_esrgan()

    os.makedirs(LOCAL_60, exist_ok=True)
    os.makedirs(OUT_60_DRIVE, exist_ok=True)

    def process_1080p_batch(rgb_list):
        if not rgb_list:
            return []
        h0, w0 = rgb_list[0].shape[:2]
        subscale = (h0, w0) != (1080, 1920)
        if not subscale and not refine_on:
            return rgb_list
        model = ensure_esrgan()
        eff_blend = 1.0 if subscale else blend
        out_list = []
        i = 0
        step = max(1, esrgan_batch)
        while i < len(rgb_list):
            sub = rgb_list[i:i + step]
            arr = np.stack(sub, axis=0)
            ten = torch.from_numpy(arr).to("cuda", dtype=torch.float16, non_blocking=True).permute(0, 3, 1, 2) / 255.0
            try:
                with torch.no_grad():
                    up = torch.clamp(model(ten), 0.0, 1.0)
                    down = base.lanczos3_resize_gpu(up, 1080, 1920)
                    if eff_blend >= 0.999:
                        mixed = down
                    else:
                        ref_1080 = ten.float() if not subscale else F.interpolate(ten.float(), size=(1080, 1920), mode="bicubic", align_corners=False)
                        mixed = (1.0 - eff_blend) * ref_1080 + eff_blend * down
                out_np = (mixed.clamp(0, 1).permute(0, 2, 3, 1) * 255.0 + 0.5).to(torch.uint8).cpu().numpy()
                del ten, up, down, mixed
                for k in range(out_np.shape[0]):
                    out_list.append(out_np[k])
                i += len(sub)
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache()
                if step > 1:
                    step = max(1, step // 2)
                    print(f"[esrgan] CUDA OOM; halving batch step -> {step}", flush=True)
                else:
                    raise
        return out_list

    def infer_mid_batch(prev_list, cur_list):
        b = len(prev_list)
        arr0 = np.stack(prev_list, axis=0)
        arr1 = np.stack(cur_list, axis=0)
        t0 = torch.from_numpy(arr0).pin_memory().to("cuda", dtype=torch.float16, non_blocking=True).permute(0, 3, 1, 2) / 255.0
        t1 = torch.from_numpy(arr1).pin_memory().to("cuda", dtype=torch.float16, non_blocking=True).permute(0, 3, 1, 2) / 255.0
        p0 = F.pad(t0, (0, 0, 0, 8))
        p1 = F.pad(t1, (0, 0, 0, 8))
        with torch.no_grad(), torch.amp.autocast("cuda", dtype=torch.float16):
            if use_tta:
                cat_a = torch.cat([p0, p1], dim=0)
                cat_b = torch.cat([p1, p0], dim=0)
                out = rife.inference(cat_a, cat_b, timestep=0.5, scale=scale)
                mid = 0.5 * (out[:b] + out[b:])
            else:
                mid = rife.inference(p0, p1, timestep=0.5, scale=scale)
        mid_u8 = (torch.clamp(mid[:, :, :1080, :1920].float(), 0.0, 1.0) * 255.0 + 0.5).to(torch.uint8)
        return mid_u8.permute(0, 2, 3, 1).contiguous().cpu().numpy()  # (B, 1080, 1920, 3) RGB

    for act in selected_acts():
        spec = ACTS[act]
        out_mp4 = os.path.join(OUT_60_DRIVE, spec["mp4"])
        local_dir = os.path.join(LOCAL_FRAMES, act)
        nvme_dir = os.path.join(LOCAL_ROOT, "frames", act)
        drive_dir = os.path.join(FRAMES_DRIVE, act)
        n = spec["frames"]

        # Prefer RAM/NVMe source frames if complete; otherwise fall back to Drive
        if len(frame_set(local_dir)) == n:
            src_dir = local_dir
        elif len(frame_set(nvme_dir)) == n:
            src_dir = nvme_dir
        elif len(frame_set(drive_dir)) == n:
            if LOCAL_RAM_ROOT.startswith("/dev/shm") and shutil.disk_usage("/dev/shm").free >= 2 * (1024 ** 3):
                copy_new(drive_dir, local_dir)
                src_dir = local_dir
            else:
                src_dir = drive_dir
        else:
            print(f"[rife] {act} SKIP: frames incomplete (nvme={len(frame_set(local_dir))}, drive={len(frame_set(drive_dir))}/{n})", flush=True)
            continue

        if base.is_valid_mp4(out_mp4, min_frames=spec["out60"], exact_fps="60/1", exact_size=(1920, 1080)) and os.environ.get("FORCE_RIFE", "0") != "1":
            print(f"[rife] {act} SKIP: valid master exists", flush=True)
            continue

        paths = [os.path.join(src_dir, f"f{i:04d}.jpg") for i in range(1, n + 1)]
        tmp_out = os.path.join(LOCAL_60, spec["mp4"] + ".tmp.mp4")
        # Gentle temporal anti-flicker + subtle CAS preserving Cycles micro-detail without halos
        vf = "atadenoise=0a=0.010:0b=0.022:1a=0.010:1b=0.022:2a=0.010:2b=0.022:s=5,cas=0.16"
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", "60",
            "-i", "-", "-vf", vf,
            "-c:v", "libx264", "-crf", str(rife_crf), "-preset", rife_preset, "-threads", "0",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", tmp_out,
        ]
        probe_im = cv2.imread(paths[0], cv2.IMREAD_COLOR)
        src_hw = probe_im.shape[:2] if probe_im is not None else (1080, 1920)
        print(
            f"[rife] START {act} ({n} -> {spec['out60']}f, src={src_dir}, src_res={src_hw[1]}x{src_hw[0]}, "
            f"esrgan_upscale={src_hw != (1080, 1920)}, batch={rife_batch}, tta={use_tta}, x264={rife_preset}/crf{rife_crf})",
            flush=True,
        )
        proc, write_q, writer_t, write_err = base.start_pipe_writer(cmd, q_maxsize=96)
        read_q = queue.Queue(maxsize=64)

        def reader():
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                def _load(p):
                    im = cv2.imread(p, cv2.IMREAD_COLOR)
                    if im is None:
                        return None
                    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
                for rgb in ex.map(_load, paths):
                    read_q.put(rgb)
            read_q.put(False)

        threading.Thread(target=reader, daemon=True).start()
        t0 = time.time()
        written, cuts, mads = 0, [], []

        def next_1080p_stream():
            chunk = []
            while True:
                item = read_q.get()
                if item is False or item is None:
                    if chunk:
                        for out in process_1080p_batch(chunk):
                            yield out
                        chunk.clear()
                    yield item
                    return
                chunk.append(item)
                if len(chunk) >= max(1, esrgan_batch):
                    for out in process_1080p_batch(chunk):
                        yield out
                    chunk.clear()

        stream_1080 = next_1080p_stream()

        def flush_pairs(pairs):
            nonlocal written
            if not pairs:
                return
            normal_idx = [k for k, p in enumerate(pairs) if not p["cut"]]
            mids_map = {}
            if normal_idx:
                prev_b = [pairs[k]["prev"] for k in normal_idx]
                cur_b = [pairs[k]["cur"] for k in normal_idx]
                mids_arr = infer_mid_batch(prev_b, cur_b)
                for pos, k in enumerate(normal_idx):
                    mids_map[k] = mids_arr[pos]
            for k, p in enumerate(pairs):
                if write_err:
                    raise write_err[0]
                write_q.put(p["prev"].tobytes())
                written += 1
                mid_rgb = p["prev"] if p["cut"] else mids_map[k]
                write_q.put(mid_rgb.tobytes())
                written += 1
                if written % 240 == 0:
                    print(f"  [rife] {act}: {written}/{spec['out60']} ({written / max(0.1, time.time() - t0):.1f} fps)", flush=True)
            pairs.clear()

        try:
            first = next(stream_1080, False)
            if first is None or first is False:
                raise RuntimeError(f"{act}: cannot read first frame")
            prev = first
            pair_buf = []
            idx = 0
            while True:
                nxt = next(stream_1080, False)
                if nxt is False:
                    flush_pairs(pair_buf)
                    # Final source frame emitted twice to hit exact 2.0x count
                    write_q.put(prev.tobytes())
                    write_q.put(prev.tobytes())
                    written += 2
                    break
                if nxt is None:
                    raise RuntimeError(f"{act}: unreadable frame after {idx + 1}")
                cur = nxt
                mad, is_cut, corr = base.compute_pair_mad_and_cut(prev, cur, soft_thresh, hard_thresh)
                mads.append((mad, idx))
                if is_cut:
                    cuts.append((idx, round(mad, 2), round(corr, 3)))
                pair_buf.append({"prev": prev, "cur": cur, "cut": is_cut})
                prev = cur
                idx += 1
                if len(pair_buf) >= rife_batch:
                    flush_pairs(pair_buf)
            write_q.put(None)
            writer_t.join()
            if write_err:
                raise write_err[0]
            if proc.wait() != 0:
                raise RuntimeError("ffmpeg encode failed")
        except Exception:
            try:
                write_q.put_nowait(None)
            except Exception:
                pass
            proc.kill()
            raise

        if written != spec["out60"]:
            raise RuntimeError(f"{act}: wrote {written} != {spec['out60']}")
        if not base.is_valid_mp4(tmp_out, min_frames=spec["out60"], exact_fps="60/1", exact_size=(1920, 1080)):
            raise RuntimeError(f"{act}: ffprobe verification of {tmp_out} failed")
        mv = [m for m, _ in mads] or [0.0]
        print(f"  [MAD-SUMMARY] {act}: mean={np.mean(mv):.2f} p95={np.percentile(mv, 95):.2f} max={max(mv):.2f} cut_guards={cuts}", flush=True)
        shutil.copy2(tmp_out, out_mp4 + ".tmp")
        os.replace(out_mp4 + ".tmp", out_mp4)
        os.remove(tmp_out)
        if src_dir.startswith("/dev/shm") and os.path.isdir(src_dir):
            shutil.rmtree(src_dir, ignore_errors=True)
        print(f"[rife] {act} DONE -> {out_mp4} ({os.path.getsize(out_mp4) / 1048576:.1f} MB, {time.time() - t0:.0f}s)", flush=True)
    print("RIFE_STAGE_DONE", flush=True)


# ---------------------------------------------------------------- verify / status
def stage_verify():
    ok_all = True
    for act in selected_acts():
        spec = ACTS[act]
        p = os.path.join(OUT_60_DRIVE, spec["mp4"])
        if not os.path.exists(p):
            print(f"MISSING {p}")
            ok_all = False
            continue
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate,nb_frames,duration,color_space", "-of", "json", p],
            capture_output=True, text=True, check=True)
        st = json.loads(res.stdout)["streams"][0]
        ok = (int(st["width"]) == 1920 and int(st["height"]) == 1080 and st["r_frame_rate"] == "60/1"
              and int(st["nb_frames"]) == spec["out60"] and st.get("color_space") == "bt709")
        print(f"{spec['mp4']}: {'PASS' if ok else 'FAIL'} | {os.path.getsize(p) / 1048576:.1f} MB | {st}")
        ok_all = ok_all and ok
    if not ok_all:
        raise RuntimeError("verify failed")
    print("CYCLES_60FPS_VERIFIED_OK", flush=True)


def stage_status():
    for act in ACT_ORDER:
        spec = ACTS[act]
        n_nvme = len(frame_set(os.path.join(LOCAL_FRAMES, act)))
        n_drv = len(frame_set(os.path.join(FRAMES_DRIVE, act)))
        mp4 = os.path.exists(os.path.join(OUT_60_DRIVE, spec["mp4"]))
        scr = (
            os.path.exists(os.path.join(LOCAL_SCRIPTS, spec["script"]))
            or os.path.exists(os.path.join(BLENDER_SCRIPT_DIR, spec["script"]))
        )
        print(f"{act}: script={scr} frames_nvme={n_nvme} frames_drive={n_drv}/{spec['frames']} master60={mp4}")


STAGES = {"env": stage_env, "preview": stage_preview, "render": stage_render,
          "rife": stage_rife, "verify": stage_verify, "status": stage_status}

if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "status"
    if stage not in STAGES:
        raise SystemExit(f"unknown stage {stage}; choose from {sorted(STAGES)}")
    STAGES[stage]()
