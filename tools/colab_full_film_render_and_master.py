"""Colab A100-80GB NVMe cloud pipeline: unpack -> fonts -> Node/Chrome -> plates -> 10,800f render -> 1080p60 + zone-feathered 4K60 masters -> Drive."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import sys
import json
import math
import time
import glob
import queue
import shutil
import tarfile
import argparse
import threading
import subprocess
import concurrent.futures
import numpy as np
from PIL import Image


PLATE_MAP = {
    "act01": {"mp4": "act01_1080p60.mp4", "folder": "act01_street", "expected": 960},
    "act02": {"mp4": "act02_1080p60.mp4", "folder": "act02_orbit", "expected": 1320},
    "act03": {"mp4": "act03_1080p60.mp4", "folder": "act03_relativity", "expected": 1440},
    "act05": {"mp4": "act05_1080p60.mp4", "folder": "act05_bridge", "expected": 1440, "flow_expected": 900},
    "act07": {"mp4": "act07_1080p60.mp4", "folder": "act07_mine", "expected": 1440},
}

FONT_PROBE_FAMILIES = [
    "Noto Sans SC",
    "Noto Serif SC",
    "HarmonyOS Sans SC",
    "Microsoft YaHei",
    "Consolas",
    "Georgia",
]

ESRGAN_URLS = {
    "realesr-general-x4v3.pth": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth",
    "realesr-general-wdn-x4v3.pth": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-wdn-x4v3.pth",
}

TOTAL_FILM_FRAMES = 10800
PRE_FADEOUT_END = 10709  # 178.5s..180.0s (10710..10799) intentionally fades to #060a16


def run_cmd(cmd, cwd=None, env=None, check=True):
    print(f"[cmd] {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=cwd, env=env, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed (exit={res.returncode}): {' '.join(cmd)}")
    return res.returncode


def unpack_bundle(bundle_path, work_dir):
    if not os.path.exists(bundle_path):
        raise FileNotFoundError(f"Bundle not found: {bundle_path}")
    ws_dir = os.path.join(work_dir, "02-工程中间产物(Workspace)")
    marker = os.path.join(work_dir, ".bundle_unpacked.json")
    src_stat = os.stat(bundle_path)
    if os.path.exists(marker) and os.path.exists(ws_dir):
        try:
            prev = json.load(open(marker, "r", encoding="utf-8"))
            if prev.get("size") == src_stat.st_size and abs(prev.get("mtime", 0) - src_stat.st_mtime) < 1.0:
                print(f"[bundle] Already unpacked cleanly at {work_dir}")
                return ws_dir
        except Exception:
            pass

    os.makedirs(work_dir, exist_ok=True)
    t0 = time.time()
    print(f"[bundle] Extracting {bundle_path} ({src_stat.st_size / (1024**2):.1f} MB) -> {work_dir}")
    with tarfile.open(bundle_path, "r:gz") as tf:
        tf.extractall(work_dir)
    with open(marker, "w", encoding="utf-8") as f:
        json.dump({"size": src_stat.st_size, "mtime": src_stat.st_mtime}, f)
    print(f"[bundle] Extracted in {time.time() - t0:.1f}s")
    return ws_dir


def install_fonts(work_dir):
    src_fonts = os.path.join(work_dir, "fonts")
    if not os.path.isdir(src_fonts):
        print(f"[fonts] WARNING: bundled fonts dir not found at {src_fonts}")
        return
    dst_fonts = "/usr/local/share/fonts/beidou"
    os.makedirs(dst_fonts, exist_ok=True)
    copied = 0
    for fn in sorted(os.listdir(src_fonts)):
        if fn.lower().endswith((".ttf", ".otf", ".ttc")):
            shutil.copy2(os.path.join(src_fonts, fn), os.path.join(dst_fonts, fn))
            copied += 1
    run_cmd(["fc-cache", "-fv"], check=False)
    print(f"[fonts] Installed {copied} font files to {dst_fonts}")
    for fam in FONT_PROBE_FAMILIES:
        out = subprocess.run(["fc-match", fam], capture_output=True, text=True).stdout.strip()
        print(f"  fc-match {fam!r} -> {out}")


def find_linux_chrome():
    for cand in [
        os.environ.get("CHROME_PATH", ""),
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
    ]:
        if cand and os.path.exists(cand):
            return cand
    return None


def ensure_node_chrome_deps(ws_dir):
    # 1. Node >= 18
    need_node = True
    if shutil.which("node"):
        ver = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip().lstrip("v")
        major = int(ver.split(".")[0]) if ver and ver[0].isdigit() else 0
        if major >= 18:
            print(f"[env] Node v{ver} ready")
            need_node = False
    if need_node:
        run_cmd(["bash", "-c", "curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y -qq nodejs"])

    # 2. Chromium / Chrome + WebGL & fontconfig deps
    chrome = find_linux_chrome()
    if not chrome:
        run_cmd([
            "bash", "-c",
            "apt-get update -qq && apt-get install -y -qq "
            "fontconfig libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 "
            "libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 "
            "libegl1 libgles2 libgl1-mesa-dri libxshmfence1 && "
            "(apt-get install -y -qq chromium-browser || apt-get install -y -qq chromium || "
            "(wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb && "
            "apt-get install -y -qq /tmp/chrome.deb && rm -f /tmp/chrome.deb))"
        ])
        chrome = find_linux_chrome()
    if not chrome:
        raise RuntimeError("Failed to find or install Chromium/Google Chrome on Linux")
    os.environ["CHROME_PATH"] = chrome
    print(f"[env] Chrome ready: {chrome}")

    # 3. npm dependencies in Workspace
    if not os.path.isdir(os.path.join(ws_dir, "node_modules", "three")):
        run_cmd(["npm", "install", "--omit=dev", "--no-audit", "--no-fund"], cwd=ws_dir)
    else:
        print("[env] node_modules already present")


def extract_plates_nvme(plates_video_dir, work_dir, plate_root_name="cycles_plates"):
    plates_base = os.path.join(work_dir, "01-输入素材库(Inputs)", plate_root_name)
    os.makedirs(plates_base, exist_ok=True)
    for act, spec in PLATE_MAP.items():
        mp4 = os.path.join(plates_video_dir, spec["mp4"])
        if not os.path.exists(mp4):
            raise FileNotFoundError(f"Missing enhanced 60fps MP4 for {act}: {mp4}")
        expected = spec["flow_expected"] if (plate_root_name == "flow_plates" and "flow_expected" in spec) else spec["expected"]
        dst = os.path.join(plates_base, spec["folder"])
        os.makedirs(dst, exist_ok=True)
        existing = glob.glob(os.path.join(dst, "f*.jpg"))
        if len(existing) == expected:
            print(f"[plates] {act}: already extracted {len(existing)}/{expected} at {dst}")
            continue
        for old in existing:
            os.remove(old)
        t0 = time.time()
        run_cmd([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", mp4, "-q:v", "1", "-start_number", "1",
            os.path.join(dst, "f%04d.jpg"),
        ])
        count = len(glob.glob(os.path.join(dst, "f*.jpg")))
        if count != expected:
            raise RuntimeError(f"{act} extracted {count} != expected {expected} (mode={plate_root_name})")
        print(f"[plates] {act}: extracted {count} JPGs (-q:v 1) in {time.time() - t0:.1f}s")


def auto_probe_chrome_gl_mode(ws_dir):
    """Probe NVIDIA EGL hardware WebGL on Colab A100 first; gracefully fall back to swiftshader if container lacks EGL."""
    if os.environ.get("CHROME_GL_MODE", "").strip():
        print(f"[gl-probe] Using explicit CHROME_GL_MODE={os.environ['CHROME_GL_MODE']}")
        return os.environ["CHROME_GL_MODE"]
    probe_png = "/tmp/chrome_egl_probe.png"
    for mode in ("egl", "swiftshader"):
        if os.path.exists(probe_png):
            os.remove(probe_png)
        env = os.environ.copy()
        env["CHROME_GL_MODE"] = mode
        t0 = time.time()
        rc = run_cmd(["node", "tools/shot.mjs", "9.8", probe_png], cwd=ws_dir, env=env, check=False)
        if rc == 0 and os.path.exists(probe_png) and os.path.getsize(probe_png) > 30 * 1024:
            arr = np.asarray(Image.open(probe_png).convert("L"), dtype=np.float32)
            if arr.mean() > 15.0:
                os.environ["CHROME_GL_MODE"] = mode
                print(f"[gl-probe] Selected CHROME_GL_MODE={mode} (mean_luma={arr.mean():.1f}, {time.time() - t0:.2f}s)")
                return mode
        print(f"[gl-probe] CHROME_GL_MODE={mode} probe failed/dark -> trying fallback")
    os.environ["CHROME_GL_MODE"] = "swiftshader"
    return "swiftshader"


def run_smoke_sheet(ws_dir, drive_smoke_out):
    local_smoke = "/tmp/colab_smoke_sheet.png"
    run_cmd([
        "node", "tools/sheet.mjs",
        "--out", local_smoke,
        "--times", "2.5,9.8,32.2,55.5,109.0,152.5",
        "--cols", "3",
        "--scale", "640",
    ], cwd=ws_dir)
    os.makedirs(os.path.dirname(drive_smoke_out), exist_ok=True)
    shutil.copy2(local_smoke, drive_smoke_out)
    print(f"[smoke] Cross-act smoke sheet saved to {drive_smoke_out}")


def verify_rendered_frames(frames_dir):
    missing = []
    bad_small = []
    for i in range(TOTAL_FILM_FRAMES):
        p = os.path.join(frames_dir, f"f{i:05d}.png")
        if not os.path.exists(p):
            missing.append(i)
        elif i <= PRE_FADEOUT_END and os.path.getsize(p) < 30 * 1024:
            bad_small.append((i, os.path.getsize(p)))
    if missing:
        raise RuntimeError(f"Missing {len(missing)} frames (first 5: {missing[:5]})")
    if bad_small:
        raise RuntimeError(f"Found {len(bad_small)} suspicious small/black pre-fade frames: {bad_small[:5]}")

    sample_indices = list(range(0, PRE_FADEOUT_END + 1, 300))
    for idx in sample_indices:
        arr = np.asarray(Image.open(os.path.join(frames_dir, f"f{idx:05d}.png")).convert("L"), dtype=np.float32)
        if arr.mean() < 15.0:
            raise RuntimeError(f"Dark/black frame sampled at f{idx:05d}.png (mean={arr.mean():.2f})")
    print(f"[verify] All {TOTAL_FILM_FRAMES} rendered PNG frames verified cleanly (0 missing, 0 black).")


def encode_1080p60_masters(ws_dir, frames_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    voiced_wav = os.path.join(ws_dir, "audio", "master_flow_v3_voiced.wav")
    inst_wav = os.path.join(ws_dir, "audio", "master_flow_v3_instrumental.wav")
    if not os.path.exists(voiced_wav) or not os.path.exists(inst_wav):
        raise FileNotFoundError(f"Missing audio stems: {voiced_wav} / {inst_wav}")

    out_voiced = os.path.join(out_dir, "stardust_ruler_1080p60_voiced.mp4")
    out_inst = os.path.join(out_dir, "stardust_ruler_1080p60_instrumental.mp4")
    tmp_voiced = "/tmp/master_1080p60_voiced.mp4"
    tmp_inst = "/tmp/master_1080p60_inst.mp4"

    vf = (
        "gradfun=strength=1.4:radius=16,"
        "scale=out_color_matrix=bt709:out_range=tv,"
        "format=yuv420p,"
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    meta = [
        "-map_metadata", "-1",
        "-map_metadata:s:v", "-1",
        "-map_metadata:s:a", "-1",
        "-fflags", "+bitexact",
        "-flags:v", "+bitexact",
        "-flags:a", "+bitexact",
        "-metadata", "title=星尘标尺：多普勒效应在北斗卫星导航系统中的应用",
    ]
    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", "60", "-start_number", "0", "-i", os.path.join(frames_dir, "f%05d.png"),
        "-i", voiced_wav,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-maxrate", "42M", "-bufsize", "84M", "-tune", "film", "-threads", "0",
        "-profile:v", "high", "-level:v", "4.2", "-pix_fmt", "yuv420p",
        "-r", "60", "-g", "120",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest",
        "-movflags", "+faststart", *meta, tmp_voiced,
    ])
    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", tmp_voiced, "-i", inst_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-af", "volume=-1.50dB,alimiter=limit=0.89:level=disabled:attack=5:release=50",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest",
        "-movflags", "+faststart", *meta, tmp_inst,
    ])
    for src, dst in [(tmp_voiced, out_voiced), (tmp_inst, out_inst)]:
        run_cmd([sys.executable, os.path.join(ws_dir, "tools", "qa.py"), src])
        atomic_copy_to_drive(src, dst)
    return out_voiced, out_inst


def atomic_copy_to_drive(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)
    print(f"[drive] Wrote {dst} ({os.path.getsize(dst)} bytes)")


def ensure_esrgan_weights():
    wdir = "/content/weights"
    os.makedirs(wdir, exist_ok=True)
    for fn, url in ESRGAN_URLS.items():
        p = os.path.join(wdir, fn)
        if not os.path.exists(p) or os.path.getsize(p) < 1024 * 100:
            run_cmd(["curl", "-L", "-f", "-o", p, url])


def act_neural_weight(frame_idx):
    # Act 0 (0..359) & Act 8 (9840..10799): pure vector/typography -> 0.0 (crisp Lanczos-4)
    # Act 4 (4080..5519): S-curve parchment chart -> 0.35 subtle grain polish
    # Act 1, 2, 3, 5, 6, 7: full Real-ESRGAN x4v3 neural upscale inside main visual band y in [140, 880]
    if frame_idx < 360 or frame_idx >= 9840:
        return 0.0
    if 4080 <= frame_idx < 5520:
        return 0.35
    return 1.0


def build_4k_feather_mask(device):
    """Build (1, 1, 1560, 1) cosine feather weights covering 1080p crop y in [120, 900] -> 4K y in [240, 1800]."""
    import torch
    # 1080p [120, 900) => 4K [240, 1800) height=1560
    # [240, 280): 0.0 (outside [140, 880] safety margin)
    # [280, 360): cosine ramp 0 -> 1
    # [360, 1680): 1.0 (pure main visual zone)
    # [1680, 1760): cosine ramp 1 -> 0
    # [1760, 1800): 0.0
    y = np.arange(240, 1800, dtype=np.float32)
    w = np.ones_like(y)
    w[y < 280] = 0.0
    w[y >= 1760] = 0.0
    r_up = (y >= 280) & (y < 360)
    w[r_up] = 0.5 * (1.0 - np.cos(np.pi * (y[r_up] - 280.0) / 80.0))
    r_dn = (y >= 1680) & (y < 1760)
    w[r_dn] = 0.5 * (1.0 + np.cos(np.pi * (y[r_dn] - 1680.0) / 80.0))
    return torch.from_numpy(w.reshape(1, 1, 1560, 1)).to(device=device, dtype=torch.float32)


def _make_lanczos_matrix(in_len, out_len, a=3):
    scale = out_len / float(in_len)
    filter_scale = scale if scale < 1.0 else 1.0
    in_coords = np.arange(in_len, dtype=np.float32) + 0.5
    out_coords = (np.arange(out_len, dtype=np.float32) + 0.5) / scale
    dist = np.abs(out_coords[:, None] - in_coords[None, :])
    x = dist * filter_scale
    safe_x = np.where(x == 0.0, 1.0, x)
    sinc_x = np.sin(np.pi * safe_x) / (np.pi * safe_x)
    sinc_xa = np.sin(np.pi * safe_x / a) / (np.pi * safe_x / a)
    w = np.where(x == 0.0, 1.0, np.where(x < a, sinc_x * sinc_xa, 0.0))
    w /= np.sum(w, axis=1, keepdims=True)
    return w.astype(np.float32)


def probe_h264_nvenc():
    """Detect whether hardware h264_nvenc works on this GPU node (e.g. G4/L4; A100 compute nodes lack NVENC)."""
    if os.environ.get("FORCE_X264_4K", "0") == "1":
        return False
    res = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.05",
            "-c:v", "h264_nvenc", "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    return res.returncode == 0


def encode_4k60_masters(ws_dir, frames_dir, out_dir, batch_size=16):
    import cv2
    import torch
    import spandrel

    os.makedirs(out_dir, exist_ok=True)
    voiced_wav = os.path.join(ws_dir, "audio", "master_flow_v3_voiced.wav")
    inst_wav = os.path.join(ws_dir, "audio", "master_flow_v3_instrumental.wav")

    ensure_esrgan_weights()
    base_sd = torch.load("/content/weights/realesr-general-x4v3.pth", map_location="cpu", weights_only=True)
    wdn_sd = torch.load("/content/weights/realesr-general-wdn-x4v3.pth", map_location="cpu", weights_only=True)
    denoise_w = 0.28
    if "params" in base_sd:
        for k in base_sd["params"]:
            base_sd["params"][k] = (1.0 - denoise_w) * base_sd["params"][k] + denoise_w * wdn_sd["params"][k]
    else:
        for k in base_sd:
            base_sd[k] = (1.0 - denoise_w) * base_sd[k] + denoise_w * wdn_sd[k]
    torch.save(base_sd, "/tmp/realesr_4k_blend.pth")
    model = spandrel.ModelLoader().load_from_file("/tmp/realesr_4k_blend.pth").model.eval().cuda().half()
    torch.backends.cudnn.benchmark = True

    device = torch.device("cuda")
    feather = build_4k_feather_mask(device)
    # 100% ON-GPU separable Lanczos-3 matrices:
    # (1) full-frame 1080p -> 4K (zero CPU resize bottleneck!)
    wh_full = torch.from_numpy(_make_lanczos_matrix(1080, 2160)).to(device=device, dtype=torch.float32)
    ww_full = torch.from_numpy(_make_lanczos_matrix(1920, 3840)).to(device=device, dtype=torch.float32)
    # (2) ESRGAN 4x crop (3120x7680) -> 2x 4K main band (1560x3840)
    wh = torch.from_numpy(_make_lanczos_matrix(3120, 1560)).to(device=device, dtype=torch.float32)
    ww = torch.from_numpy(_make_lanczos_matrix(7680, 3840)).to(device=device, dtype=torch.float32)

    tmp_voiced_4k = "/tmp/master_4k60_voiced.mp4"
    tmp_inst_4k = "/tmp/master_4k60_inst.mp4"
    out_voiced_4k = os.path.join(out_dir, "stardust_ruler_4k60_voiced.mp4")
    out_inst_4k = os.path.join(out_dir, "stardust_ruler_4k60_instrumental.mp4")

    meta = [
        "-map_metadata", "-1",
        "-map_metadata:s:v", "-1",
        "-map_metadata:s:a", "-1",
        "-fflags", "+bitexact",
        "-flags:v", "+bitexact",
        "-flags:a", "+bitexact",
        "-metadata", "title=星尘标尺：多普勒效应在北斗卫星导航系统中的应用",
    ]
    vf_4k = (
        "gradfun=strength=1.2:radius=16,"
        "scale=out_color_matrix=bt709:out_range=tv,"
        "format=yuv420p,"
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    use_nvenc = probe_h264_nvenc()
    if use_nvenc:
        vcodec_args = [
            "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq",
            "-rc", "vbr", "-cq", "15", "-b:v", "0", "-maxrate", "90M", "-bufsize", "180M",
            "-profile:v", "high", "-level:v", "5.2", "-pix_fmt", "yuv420p",
        ]
    else:
        preset_4k = os.environ.get("X264_4K_PRESET", "medium")
        vcodec_args = [
            "-c:v", "libx264", "-preset", preset_4k, "-crf", "14", "-maxrate", "85M", "-bufsize", "170M", "-tune", "film", "-threads", "0",
            "-profile:v", "high", "-level:v", "5.2", "-pix_fmt", "yuv420p",
        ]
    print(f"[4K-ESRGAN] Encoder: {'h264_nvenc (p7/cq15)' if use_nvenc else 'libx264 (' + os.environ.get('X264_4K_PRESET', 'medium') + '/crf14)'} | batch={batch_size} | 100% GPU Lanczos+ESRGAN", flush=True)

    ff_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "3840x2160", "-r", "60", "-i", "-",
        "-i", voiced_wav,
        "-vf", vf_4k,
        *vcodec_args,
        "-r", "60", "-g", "120",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest",
        "-movflags", "+faststart", *meta, tmp_voiced_4k,
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)

    read_q = queue.Queue(maxsize=6)
    write_q = queue.Queue(maxsize=12)

    def _read_png_rgb(idx):
        bgr = cv2.imread(os.path.join(frames_dir, f"f{idx:05d}.png"), cv2.IMREAD_COLOR)
        if bgr is None:
            raise RuntimeError(f"Unreadable PNG frame f{idx:05d}.png")
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def reader_worker():
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
                for start in range(0, TOTAL_FILM_FRAMES, batch_size):
                    end = min(TOTAL_FILM_FRAMES, start + batch_size)
                    indices = list(range(start, end))
                    rgb_list = list(ex.map(_read_png_rgb, indices))
                    read_q.put((indices, np.stack(rgb_list, axis=0)))
            read_q.put(None)
        except Exception as exc:
            read_q.put(exc)

    def writer_worker():
        try:
            while True:
                item = write_q.get()
                if item is None:
                    break
                proc.stdin.write(item.tobytes())
        finally:
            if proc.stdin:
                proc.stdin.close()

    rt = threading.Thread(target=reader_worker, daemon=True)
    wt = threading.Thread(target=writer_worker, daemon=True)
    rt.start()
    wt.start()

    t0 = time.time()
    processed = 0
    while True:
        item = read_q.get()
        if item is None:
            break
        if isinstance(item, Exception):
            raise item
        indices, rgb_batch = item
        weights = [act_neural_weight(i) for i in indices]
        need_idx = [k for k, w in enumerate(weights) if w > 0.0]

        ten_full = torch.from_numpy(rgb_batch).pin_memory().to(
            device=device, dtype=torch.float32, non_blocking=True
        ).permute(0, 3, 1, 2) / 255.0

        with torch.no_grad():
            # Full-frame 1080p -> 4K crisp Lanczos-3 on A100 GPU (protects HUD & Chinese subtitles 100%)
            tmp_f = torch.einsum("xh,bchw->bcxw", wh_full, ten_full)
            out_4k = torch.clamp(torch.einsum("yw,bcxw->bcxy", ww_full, tmp_f), 0.0, 1.0)

            if need_idx:
                crops_t = ten_full[need_idx, :, 120:900, :]  # (Bn, 3, 780, 1920)
                with torch.amp.autocast("cuda", dtype=torch.float16):
                    up4 = model(crops_t.half())
                # Downsample 4x -> 2x cleanly in float32 using separable Lanczos-3
                tmp_n = torch.einsum("xh,bchw->bcxw", wh, up4.float())
                up2 = torch.clamp(torch.einsum("yw,bcxw->bcxy", ww, tmp_n), 0.0, 1.0)
                w_t = torch.tensor([weights[k] for k in need_idx], device=device, dtype=torch.float32).view(-1, 1, 1, 1)
                mask = feather * w_t  # (Bn, 1, 1560, 1)
                base_crops = out_4k[need_idx, :, 240:1800, :]
                out_4k[need_idx, :, 240:1800, :] = base_crops * (1.0 - mask) + up2 * mask

            out_u8 = (out_4k.clamp(0.0, 1.0).permute(0, 2, 3, 1) * 255.0 + 0.5).to(torch.uint8).cpu().numpy()

        write_q.put(np.ascontiguousarray(out_u8))
        processed += len(indices)
        if processed % 480 == 0 or processed == TOTAL_FILM_FRAMES:
            dt = max(0.01, time.time() - t0)
            fps_r = processed / dt
            eta = (TOTAL_FILM_FRAMES - processed) / max(0.01, fps_r)
            print(f"[4K-ESRGAN] {processed}/{TOTAL_FILM_FRAMES} ({fps_r:.1f} fps, eta {eta:.0f}s)", flush=True)

    write_q.put(None)
    wt.join()
    rt.join()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"4K FFmpeg encode failed with code {rc}")

    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", tmp_voiced_4k, "-i", inst_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-af", "volume=-1.50dB,alimiter=limit=0.89:level=disabled:attack=5:release=50",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest",
        "-movflags", "+faststart", *meta, tmp_inst_4k,
    ])
    for src, dst in [(tmp_voiced_4k, out_voiced_4k), (tmp_inst_4k, out_inst_4k)]:
        run_cmd([sys.executable, os.path.join(ws_dir, "tools", "qa.py"), src])
        atomic_copy_to_drive(src, dst)
    return out_voiced_4k, out_inst_4k


def export_subtitles_cover_and_sheets(ws_dir, mp4_1080, out_dir):
    # 1. Export .srt from timeline.json
    tl = json.load(open(os.path.join(ws_dir, "public", "timeline.json"), "r", encoding="utf-8"))
    def fmt_ts(sec):
        ms = int(round(sec * 1000))
        h, rem = divmod(ms, 3600000)
        m, rem = divmod(rem, 60000)
        s, rem = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"

    srt_tmp = "/tmp/subtitles_cycles.srt"
    with open(srt_tmp, "w", encoding="utf-8") as f:
        for idx, sub in enumerate(tl.get("subtitles", []), 1):
            f.write(f"{idx}\n{fmt_ts(sub['from'])} --> {fmt_ts(sub['to'])}\n{sub['text']}\n\n")
    atomic_copy_to_drive(srt_tmp, os.path.join(out_dir, "星尘标尺_Cycles60fps电影版_字幕.srt"))

    # 2. Cover still (t=152.5s --nosub)
    cover_tmp = "/tmp/cover_cycles.png"
    run_cmd(["node", "tools/shot.mjs", "152.5", cover_tmp, "--nosub"], cwd=ws_dir)
    atomic_copy_to_drive(cover_tmp, os.path.join(out_dir, "星尘标尺_Cycles60fps电影版_封面静帧.png"))

    # 3. Extract 5 critical full-res frames + 24-frame acceptance sheet from encoded MP4
    crit_times = [9.8, 32.2, 54.0, 109.0, 152.5]
    for ct in crit_times:
        ftmp = f"/tmp/mp4_key_{ct:.1f}s.png"
        run_cmd(["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-ss", str(ct), "-i", mp4_1080, "-frames:v", "1", ftmp])
        atomic_copy_to_drive(ftmp, os.path.join(out_dir, "qa_keyframes", f"key_{ct:.1f}s.png"))

    sheet_tiles = []
    for k in range(24):
        ts = 2.0 + k * 7.4
        tile = f"/tmp/mp4_tile_{k:02d}.png"
        run_cmd(["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-ss", f"{ts:.2f}", "-i", mp4_1080, "-frames:v", "1", "-vf", "scale=480:270", tile])
        sheet_tiles.append(Image.open(tile).convert("RGB"))
    grid = Image.new("RGB", (480 * 6, 270 * 4))
    for k, im in enumerate(sheet_tiles):
        grid.paste(im, ((k % 6) * 480, (k // 6) * 270))
    sheet_tmp = "/tmp/acceptance_24_sheet.png"
    grid.save(sheet_tmp)
    atomic_copy_to_drive(sheet_tmp, os.path.join(out_dir, "星尘标尺_Cycles60fps电影版_24帧验收接触表.png"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--drive-root", default=os.environ.get("BEIDOU_DRIVE_ROOT", os.environ.get("DRIVE_BASE", "/content/drive/MyDrive/stardust_ruler")))
    p.add_argument("--bundle", default=os.environ.get("BEIDOU_BUNDLE", ""))
    p.add_argument("--plates-video-dir", default=os.environ.get("PLATES_SRC_MP4_DIR", os.environ.get("BEIDOU_PLATES_VIDEO_DIR", "")))
    p.add_argument("--plate-folder", default=os.environ.get("PLATES_TARGET_SUBDIR", os.environ.get("BEIDOU_PLATE_FOLDER", "cycles_plates")))
    p.add_argument("--work-dir", default=os.environ.get("BEIDOU_WORK_DIR", "/content/beidou_render"))
    p.add_argument("--out-dir", default=os.environ.get("BEIDOU_OUT_DIR", ""))
    default_workers = min(10, max(4, (os.cpu_count() or 8) - 2))
    p.add_argument("--workers", type=int, default=int(os.environ.get("RENDER_WORKERS", str(default_workers))))
    default_esrgan_batch = os.environ.get("UPSCALE_BATCH", os.environ.get("ESRGAN_BATCH", "24"))
    p.add_argument("--upscale-batch", type=int, default=int(default_esrgan_batch))
    p.add_argument("--smoke-only", action="store_true", default=(os.environ.get("SMOKE_ONLY", "0") == "1"))
    p.add_argument("--skip-4k", action="store_true", default=(os.environ.get("SKIP_4K", "0") == "1"))
    args = p.parse_args()

    bundle_cands = [
        args.bundle,
        os.path.join(args.drive_root, "cycles_factory", "beidou_a100_cycles_bundle.tar.gz"),
        os.path.join(args.drive_root, "cloud_render", "beidou_a100_cycles_bundle.tar.gz"),
        os.path.join(args.drive_root, "cloud_render", "beidou_cloud_render_bundle.tar.gz"),
    ]
    bundle_path = next((c for c in bundle_cands if c and os.path.exists(c)), bundle_cands[1])
    plates_video_dir = args.plates_video_dir or os.path.join(args.drive_root, "cycles_60fps")
    out_dir = args.out_dir or os.path.join(args.drive_root, "Output_Cycles60fps")

    ws_dir = unpack_bundle(bundle_path, args.work_dir)
    install_fonts(work_dir=args.work_dir)
    ensure_node_chrome_deps(ws_dir)
    extract_plates_nvme(plates_video_dir, args.work_dir, plate_root_name=args.plate_folder)
    auto_probe_chrome_gl_mode(ws_dir)

    smoke_dst = os.path.join(args.drive_root, "cycles_factory", "colab_smoke_sheet.png")
    run_smoke_sheet(ws_dir, smoke_dst)
    if args.smoke_only:
        print("SMOKE_ONLY_DONE")
        return

    frames_dir = os.path.join(args.work_dir, "frames60_out")
    os.makedirs(frames_dir, exist_ok=True)
    run_cmd([
        "node", "tools/render.mjs",
        "--from", "0", "--to", str(TOTAL_FILM_FRAMES - 1),
        "--workers", str(args.workers),
        "--dir", frames_dir,
        "--resume",
    ], cwd=ws_dir)
    verify_rendered_frames(frames_dir)

    out_1080_v, out_1080_i = encode_1080p60_masters(ws_dir, frames_dir, out_dir)
    export_subtitles_cover_and_sheets(ws_dir, "/tmp/master_1080p60_voiced.mp4", out_dir)

    if not args.skip_4k:
        bs = args.upscale_batch
        try:
            import torch
            if torch.cuda.is_available() and "UPSCALE_BATCH" not in os.environ and "ESRGAN_BATCH" not in os.environ:
                vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
                bs = 24 if vram_gb >= 70.0 else (16 if vram_gb >= 38.0 else 8)
        except Exception:
            pass
        encode_4k60_masters(ws_dir, frames_dir, out_dir, batch_size=bs)

    print("COLAB_FULL_FILM_PIPELINE_DONE")


if __name__ == "__main__":
    main()
