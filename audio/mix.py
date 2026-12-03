# 一键混音母带脚本（sidechaincompress 自动压低 BGM + -14 LUFS 响度标准化，输出 48kHz 立体声 WAV）
# 用法：
#   python audio/mix.py --bgm audio/bgm.wav --out audio/master.wav --voice audio/v1.mp3:1000 --voice audio/v2.mp3:5200
#   python audio/mix.py audio/bgm.wav audio/master.wav [voice.mp3@1000 ...]
import argparse
import os
import re
import shutil
import subprocess
import sys
import time


def find_ffmpeg() -> str:
    for env_key in ("FFMPEG_PATH", "HYPERFRAMES_FFMPEG_PATH"):
        if os.environ.get(env_key) and os.path.exists(os.environ[env_key]):
            return os.environ[env_key]
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    for cand in (
        os.path.join(root, "tools", exe),
    ):
        if os.path.exists(cand):
            return cand
    return shutil.which("ffmpeg") or "ffmpeg"


def parse_voice_spec(spec: str):
    # 兼容 Windows 盘符 C:\foo\bar.mp3:1500 或 path@1500
    m = re.match(r"^(.+?)[@:](\d+(?:\.\d+)?)$", spec)
    if m and not (len(m.group(1)) == 1 and spec[1:3] in (":\\", ":/")):
        return m.group(1), int(round(float(m.group(2))))
    return spec, 0


def parse_args():
    argv = sys.argv[1:]
    if argv and not argv[0].startswith("-"):
        bgm = argv[0]
        out = argv[1] if len(argv) > 1 else "audio/master.wav"
        voices = argv[2:]
        return argparse.Namespace(bgm=bgm, out=out, voice=voices, ratio=4.5, threshold=0.02, target_lufs=-14.0)

    p = argparse.ArgumentParser(description="混音母带：BGM+可选SFX叠加 + Sidechain 自动闪避 + -14 LUFS 标准化")
    p.add_argument("--bgm", required=True, help="背景音乐路径")
    p.add_argument("--sfx", default=None, help="可选卡点与转场音效轨路径")
    p.add_argument("--out", required=True, help="输出 48kHz 立体声 WAV 路径")
    p.add_argument("--voice", action="append", default=[], help="配音轨道 path[:delay_ms] 或 path@delay_ms（可多次传入）")
    p.add_argument("--bgm-gain", type=float, default=0.78, help="BGM与SFX混音前的音乐增益系数")
    p.add_argument("--ratio", type=float, default=4.5, help="sidechaincompress 压缩比（约 4至6dB 闪避）")
    p.add_argument("--threshold", type=float, default=0.02, help="sidechain 触发阈值")
    p.add_argument("--target-lufs", type=float, default=-14.0, help="目标响度 LUFS")
    return p.parse_args(argv)


def run_ffmpeg_with_retry(cmd):
    for attempt in range(5):
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode == 0:
            return res
        if ("Permission denied" in res.stderr or "being used by another process" in res.stderr) and attempt < 4:
            time.sleep(1.0)
            continue
        print(res.stderr, file=sys.stderr)
        sys.exit(res.returncode)


def main():
    args = parse_args()
    bgm_abs = os.path.abspath(args.bgm)
    out_abs = os.path.abspath(args.out)
    if not os.path.exists(bgm_abs):
        print(f"[mix] BGM not found: {bgm_abs}", file=sys.stderr)
        sys.exit(1)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    voices = [parse_voice_spec(v) for v in (args.voice or [])]
    for vp, _ in voices:
        if not os.path.exists(vp):
            print(f"[mix] voice file not found: {vp}", file=sys.stderr)
            sys.exit(1)

    ff = find_ffmpeg()
    cmd = [ff, "-y", "-i", bgm_abs]
    next_idx = 1
    sfx_idx = None
    if getattr(args, "sfx", None):
        sfx_abs = os.path.abspath(args.sfx)
        if not os.path.exists(sfx_abs):
            print(f"[mix] SFX not found: {sfx_abs}", file=sys.stderr)
            sys.exit(1)
        cmd.extend(["-i", sfx_abs])
        sfx_idx = next_idx
        next_idx += 1

    for vp, _ in voices:
        cmd.extend(["-i", os.path.abspath(vp)])

    bgm_gain = getattr(args, "bgm_gain", 0.78)
    parts = []
    if sfx_idx is not None:
        parts.append(f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={bgm_gain}[bgm0]")
        parts.append(f"[{sfx_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[sfx0]")
        parts.append("[bgm0][sfx0]amix=inputs=2:normalize=0:duration=first:dropout_transition=0[bgm]")
    else:
        parts.append(f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={bgm_gain}[bgm]")

    if not voices:
        parts.append(f"[bgm]loudnorm=I={args.target_lufs}:TP=-1.5:LRA=11[out]")
        fg = ";".join(parts)
    else:
        v_labels = []
        for idx, (_, delay_ms) in enumerate(voices, start=next_idx):
            lbl = f"v{idx}"
            if delay_ms > 0:
                parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[{lbl}]")
            else:
                parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[{lbl}]")
            v_labels.append(f"[{lbl}]")

        if len(v_labels) == 1:
            parts.append(f"{v_labels[0]}asplit=2[vox_sc][vox_mix]")
        else:
            parts.append(f"{''.join(v_labels)}amix=inputs={len(v_labels)}:normalize=0:dropout_transition=0,asplit=2[vox_sc][vox_mix]")

        parts.append(
            f"[bgm][vox_sc]sidechaincompress=threshold={args.threshold}:ratio={args.ratio}:attack=40:release=450:makeup=1[bgm_duck]"
        )
        parts.append(
            f"[bgm_duck][vox_mix]amix=inputs=2:normalize=0:duration=first:dropout_transition=0,"
            f"loudnorm=I={args.target_lufs}:TP=-1.5:LRA=11[out]"
        )
        fg = ";".join(parts)

    cmd.extend([
        "-filter_complex", fg,
        "-map", "[out]",
        "-c:a", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        out_abs,
    ])
    run_ffmpeg_with_retry(cmd)
    print(f"saved {out_abs} (48kHz stereo, sidechain={len(voices)} voice(s), {args.target_lufs} LUFS)")


if __name__ == "__main__":
    main()
