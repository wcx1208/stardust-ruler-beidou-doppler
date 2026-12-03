# tools/qa.py — 帧质检与 MP4 成品流核查
# 用法：
#   python tools/qa.py [framesDir]   检查崩溃页(>250)/全黑(<0.5)/单色低方差/卡死静止段/剧烈跳变
#   python tools/qa.py <video.mp4>   调用 ffprobe 或 ffmpeg -i 核查分辨率/帧率/时长/色彩与音视频流
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import sys
import json
import shutil
import subprocess
import numpy as np
from PIL import Image


def find_bin(name: str):
    env_key = f"{name.upper()}_PATH"
    if os.environ.get(env_key) and os.path.exists(os.environ[env_key]):
        return os.environ[env_key]
    hf_key = f"HYPERFRAMES_{name.upper()}_PATH"
    if os.environ.get(hf_key) and os.path.exists(os.environ[hf_key]):
        return os.environ[hf_key]
    ext = f"{name}.exe" if os.name == "nt" else name
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    for cand in [
        os.path.join(root, "tools", ext),
    ]:
        if os.path.exists(cand):
            return cand
    return shutil.which(name)


def check_mp4(mp4_path: str) -> int:
    if not os.path.exists(mp4_path):
        print(f"[qa] MP4 not found: {mp4_path}")
        return 1
    size = os.path.getsize(mp4_path)
    if size <= 0:
        print(f"[qa] MP4 is empty: {mp4_path}")
        return 1

    ffprobe = find_bin("ffprobe")
    if ffprobe:
        cmd = [
            ffprobe,
            "-v", "error",
            "-show_format",
            "-show_streams",
            "-of", "json",
            mp4_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            print(f"[qa] ffprobe failed: {res.stderr}")
            return 1
        data = json.loads(res.stdout)
        fmt = data.get("format", {})
        streams = data.get("streams", [])
        v_streams = [s for s in streams if s.get("codec_type") == "video"]
        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        print(f"[qa] MP4: {mp4_path} ({size} bytes)")
        print(f"  duration: {fmt.get('duration', '?')}s  bitrate: {fmt.get('bit_rate', '?')}")
        for s in v_streams:
            print(
                f"  video: {s.get('codec_name')} {s.get('width')}x{s.get('height')} "
                f"fps={s.get('r_frame_rate')} pix_fmt={s.get('pix_fmt')} "
                f"color={s.get('color_space')}/{s.get('color_primaries')}/{s.get('color_transfer')} "
                f"profile={s.get('profile')}"
            )
        for s in a_streams:
            print(
                f"  audio: {s.get('codec_name')} {s.get('sample_rate')}Hz "
                f"ch={s.get('channels')} bitrate={s.get('bit_rate')}"
            )
        if not v_streams:
            print("[qa] ERROR: no video stream found")
            return 1
        return 0

    ffmpeg = find_bin("ffmpeg")
    if not ffmpeg:
        print("[qa] ERROR: neither ffprobe nor ffmpeg found")
        return 1
    res = subprocess.run([ffmpeg, "-hide_banner", "-i", mp4_path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    info = res.stderr or res.stdout
    print(f"[qa] MP4 (via ffmpeg -i): {mp4_path} ({size} bytes)")
    has_video = False
    for line in info.splitlines():
        s = line.strip()
        if s.startswith("Duration:") or "Stream #" in s:
            print(" ", s)
            if "Video:" in s:
                has_video = True
    return 0 if has_video else 1


def check_frames(frames_dir: str) -> int:
    if not os.path.isdir(frames_dir):
        print(f"[qa] directory not found: {frames_dir}")
        return 1
    files = sorted(f for f in os.listdir(frames_dir) if f.lower().endswith(".png"))
    if not files:
        print(f"[qa] no PNG frames found in {frames_dir}")
        return 1

    bad_luma = []
    bad_flat = []
    frozen_runs = []
    jumps = []

    prev = None
    run_start = None
    run_len = 0

    for idx, f in enumerate(files):
        path = os.path.join(frames_dir, f)
        arr = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
        mean = float(arr.mean())
        std = float(arr.std())

        if mean > 250.0 or mean < 0.5:
            bad_luma.append((f, round(mean, 2)))
        if std < 1.5:
            bad_flat.append((f, round(std, 2)))

        if prev is not None:
            diff = float(np.abs(arr - prev).mean())
            if diff < 0.05:
                if run_start is None:
                    run_start = files[idx - 1]
                    run_len = 2
                else:
                    run_len += 1
            else:
                if run_start is not None and run_len >= 3:
                    frozen_runs.append((run_start, files[idx - 1], run_len))
                run_start = None
                run_len = 0

            if diff > 85.0:
                jumps.append((files[idx - 1], f, round(diff, 2)))

        prev = arr

    if run_start is not None and run_len >= 3:
        frozen_runs.append((run_start, files[-1], run_len))

    print(
        f"[qa] {len(files)} frames checked | "
        f"luma_bad={len(bad_luma)} | flat_bad={len(bad_flat)} | "
        f"frozen_runs(>=3)={len(frozen_runs)} | big_jumps={len(jumps)}"
    )
    for f, m in bad_luma[:20]:
        print(f"  BAD_LUMA   {f} mean={m}")
    for f, s in bad_flat[:20]:
        print(f"  BAD_FLAT   {f} std={s}")
    for a, b, n in frozen_runs[:20]:
        print(f"  FROZEN_RUN {a}..{b} ({n} consecutive frames)")
    for a, b, d in jumps[:20]:
        print(f"  JUMP_WARN  {a}->{b} diff={d}")

    has_fail = bool(bad_luma or bad_flat or frozen_runs)
    return 1 if has_fail else 0


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if target.lower().endswith(".mp4"):
        sys.exit(check_mp4(target))
    sys.exit(check_frames(target))


if __name__ == "__main__":
    main()
