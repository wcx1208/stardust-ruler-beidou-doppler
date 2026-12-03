# audio/mix_vibe_master.py — 背景配乐 + 解说音轨 两遍精确 -14 LUFS 侧链母带脚本
import json
import os
import re
import shutil
import subprocess
import sys

WS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AUDIO_DIR = os.path.join(WS, "audio")
FFMPEG = os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg") or "ffmpeg"
VIBE_BGM = os.path.join(AUDIO_DIR, "vibe_bgm_180s.wav")
VOICE_WAV = os.path.join(AUDIO_DIR, "narration_track.wav")
OUT_VOICE = os.path.join(AUDIO_DIR, "audio_master_vibe_with_voice.wav")
OUT_BGM = os.path.join(AUDIO_DIR, "audio_master_vibe_bgm_only.wav")


def run_cmd(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print(res.stderr, file=sys.stderr)
        sys.exit(res.returncode)
    return res


def two_pass_loudnorm(in_wav, out_wav, target_i=-14.0, target_tp=-1.5, target_lra=7.0):
    p1 = run_cmd([
        FFMPEG, "-y", "-hide_banner", "-i", in_wav,
        "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-"
    ])
    m = re.findall(r"\{[^{}]+\}", p1.stderr, flags=re.S)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm pass1 json: {p1.stderr[-500:]}")
    stats = json.loads(m[-1])
    af2 = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:linear=true:"
        f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']},aformat=sample_rates=48000:channel_layouts=stereo"
    )
    run_cmd([
        FFMPEG, "-y", "-hide_banner", "-i", in_wav,
        "-af", af2,
        "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
        "-t", "180.0",
        out_wav
    ])


def measure_ebur128(wav_path):
    r = run_cmd([FFMPEG, "-hide_banner", "-nostats", "-i", wav_path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    lines = r.stderr.splitlines()
    idx = [i for i, l in enumerate(lines) if "Summary:" in l]
    return "\n".join(lines[idx[-1]:]) if idx else "\n".join(lines[-10:])


def main():
    for p in (VIBE_BGM, VOICE_WAV):
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing audio source: {p}")

    # 1. 混音预母带（Vibe 配乐暖色调中频微避让 + 人声激励清晰 + 灵敏侧链闪避）
    pre_voice = os.path.join(AUDIO_DIR, "_pre_vibe_voice.wav")
    fg = (
        "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        "volume=-6.0dB,equalizer=f=2400:t=q:w=1.4:g=-2.2[bgm_bed];"
        "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        "highpass=f=85,volume=+1.5dB,asplit=2[vox_sc][vox_mix];"
        "[bgm_bed][vox_sc]sidechaincompress=threshold=0.012:ratio=5.5:attack=35:release=520:makeup=1[bgm_duck];"
        "[bgm_duck][vox_mix]amix=inputs=2:normalize=0:duration=first:dropout_transition=0[mix]"
    )
    run_cmd([
        FFMPEG, "-y", "-hide_banner",
        "-i", VIBE_BGM, "-i", VOICE_WAV,
        "-filter_complex", fg,
        "-map", "[mix]",
        "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
        "-t", "180.0",
        pre_voice
    ])

    # 2. 两遍精确 -14.0 LUFS 母带标准化（双版本）
    two_pass_loudnorm(pre_voice, OUT_VOICE, target_i=-14.0, target_tp=-1.5, target_lra=7.0)
    two_pass_loudnorm(VIBE_BGM, OUT_BGM, target_i=-14.0, target_tp=-1.5, target_lra=7.0)

    if os.path.exists(pre_voice):
        os.remove(pre_voice)

    print("=== audio_master_vibe_with_voice.wav ===")
    print(measure_ebur128(OUT_VOICE))
    print("\n=== audio_master_vibe_bgm_only.wav ===")
    print(measure_ebur128(OUT_BGM))


if __name__ == "__main__":
    main()
