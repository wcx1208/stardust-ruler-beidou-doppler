# audio/make_narration_all.py — 全片16段解说合成、窗内自校准对齐与 .srt 字幕生成
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import asyncio
import json
import pathlib
import shutil
import subprocess
import edge_tts
import numpy as np
import soundfile as sf

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_PATH") or shutil.which("ffprobe") or "ffprobe"

VOICE = "zh-CN-YunxiNeural"
PITCH = "-2Hz"

SEGMENTS = [
    {"id": "0-1", "act": "第0幕 开场宣言", "start": 0.8, "win_end": 4.8,
     "text": "从日常声响到大国北斗，解码多普勒效应。",
     "subs": [(0.8, 4.8, "从日常声响到大国北斗，解码多普勒效应")]},
    {"id": "1-1", "act": "第1幕 声源逼近", "start": 7.0, "win_end": 13.5,
     "text": "当声源高速迎面驶来，前方波前被压缩，音调随之变尖。",
     "subs": [(7.0, 10.2, "声源高速逼近，前方波前受压变密"), (10.2, 13.5, "接收频率升高，听觉音调随之变尖")]},
    {"id": "1-2", "act": "第1幕 声源远离", "start": 14.5, "win_end": 20.8,
     "text": "而当它越过我们远去时，波前被拉宽，这一律动直通太空。",
     "subs": [(14.5, 17.6, "波源远离时波前拉伸，频率降低"), (17.6, 20.8, "同一物理规律，正主宰着浩瀚太空")]},
    {"id": "2-1", "act": "第2幕 北斗轨道参数", "start": 23.5, "win_end": 30.5,
     "text": "在两万一千五百二十八公里高空，北斗三号卫星以秒速三点七八公里巡航。",
     "subs": [(23.5, 27.0, "北斗高21528公里，轨径比4.38"), (27.0, 30.5, "星体正以3.78公里每秒高速巡航")]},
    {"id": "2-2", "act": "第2幕 太空电磁波前", "start": 32.0, "win_end": 41.5,
     "text": "高速相对运动使真空电磁波在逼近测站时产生蓝移，越过天顶远去时转为红移。",
     "subs": [(32.0, 36.8, "星地相对高速运动，挤压L波段电磁波前"), (36.8, 41.5, "逼近测站呈高频蓝移，越顶远去转红移")]},
    {"id": "3-1", "act": "第3幕 广义相对论蓝移", "start": 45.5, "win_end": 54.5,
     "text": "在爱因斯坦相对论时空里，高轨弱引力让星载原子钟每天快四十六点三五微秒。",
     "subs": [(45.5, 50.0, "高轨引力势较弱，原子钟发生引力蓝移"), (50.0, 54.5, "广义相对论效应使星钟每天快46.35微秒")]},
    {"id": "3-2", "act": "第3幕 狭义膨胀与日漂移", "start": 56.0, "win_end": 66.0,
     "text": "高速时间膨胀每天慢六点八七微秒，净快三十九点四八微秒，不校偏日差十一点八四公里。",
     "subs": [(56.0, 61.0, "狭义慢6.87微秒，净快39.48微秒"), (61.0, 66.0, "若不预调频偏，日差达11.84公里")]},
    {"id": "4-1", "act": "第4幕 过境S型演化", "start": 70.0, "win_end": 79.0,
     "text": "卫星从升起到落下的过境全程，多普勒频移沿反对称S型曲线流淌，正天顶精确过零。",
     "subs": [(70.0, 74.5, "卫星过境全程，频移沿反对称S型曲线演进"), (74.5, 79.0, "正天顶时刻视线垂直速度，频移精确过零")]},
    {"id": "4-2", "act": "第4幕 双频极值与斜率", "start": 80.5, "win_end": 90.0,
     "text": "B1C频段地面静态最大频移达正负四点五四千赫兹，过顶瞬时斜率每秒负零点七九七赫兹。",
     "subs": [(80.5, 85.2, "B1C静态最大频移±4.54千赫兹"), (85.2, 90.0, "过顶变化率达-0.797赫兹每秒")]},
    {"id": "5-1", "act": "第5幕 四星联立锁定", "start": 94.0, "win_end": 103.0,
     "text": "想要精确测定地面移动载体的三维速度，终端必须同时锁定至少四颗北斗卫星。",
     "subs": [(94.0, 98.5, "接收机需同步锁定至少四颗北斗卫星频移"), (98.5, 103.0, "本地晶振频漂与三维速度构成四元未知量")]},
    {"id": "5-2", "act": "第5幕 厘米每秒级测速", "start": 104.5, "win_end": 114.0,
     "text": "联立方向余弦矩阵实时解耦频漂误差，直接度量十九厘米载波，实现厘米每秒级瞬时测速。",
     "subs": [(104.5, 109.2, "联立方向余弦观测矩阵，实时解耦晶振频漂"), (109.2, 114.0, "直测19cm载波，实现厘米每秒级测速")]},
    {"id": "6-1", "act": "第6幕 二维时频捕获", "start": 118.0, "win_end": 127.0,
     "text": "北斗落地信号微弱至负一百三十分贝毫瓦，接收机必须在二维时频网格中搜索捕获主峰。",
     "subs": [(118.0, 122.5, "信号低至-130dBm，深埋噪声下"), (122.5, 127.0, "码相位与多普勒二维网格捕获峰值，精准剥离")]},
    {"id": "6-2", "act": "第6幕 Hatch滤波平滑", "start": 128.5, "win_end": 138.0,
     "text": "随后利用多普勒积分构建哈奇滤波，无需解算整周模糊度，即可将码伪距噪声压至分米级。",
     "subs": [(128.5, 133.2, "多普勒时间积分，构建Hatch滤波"), (133.2, 138.0, "无需整周模糊度解算，伪距噪声平滑至分米级")]},
    {"id": "7-1", "act": "第7幕 单天线欺骗识别", "start": 142.0, "win_end": 151.0,
     "text": "在复杂电磁对抗中，地面单天线欺骗源虽能伪造码延迟，却伪造不出星空多星立体方向。",
     "subs": [(142.0, 146.5, "地面单天线欺骗源，伪造信号皆来自同一方向"), (146.5, 151.0, "无法复现真实星座空间多普勒几何投影规律")]},
    {"id": "7-2", "act": "第7幕 矿区安全护航", "start": 152.5, "win_end": 162.0,
     "text": "比对多普勒新息残差即可毫秒级识别拦截欺骗，护航露天矿区无人装备精准安全巡航。",
     "subs": [(152.5, 157.2, "比对多普勒新息残差，毫秒拦截欺骗"), (157.2, 162.0, "精准护航矿区无人装备复杂遮挡下安全运行")]},
    {"id": "8-1", "act": "第8幕 总结与片尾致谢", "start": 165.5, "win_end": 175.0,
     "text": "从相对论时空校准到厘米级精密测速，经典多普勒定律正托举大国北斗护航数字时代。",
     "subs": [(165.5, 170.2, "从相对论校准到厘米测速，多普勒赋能北斗"), (170.2, 175.0, "经典物理托举大国重器，感谢观看")]},
]


def probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def to_pcm_48k_stereo(src: pathlib.Path, dst_wav: pathlib.Path) -> np.ndarray:
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", str(src), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav)],
        check=True,
    )
    data, sr = sf.read(str(dst_wav), dtype="float32")
    # 修剪首尾静音，确保时间起点与窗内余裕精准
    mag = np.max(np.abs(data), axis=1)
    nz = np.where(mag > 0.004)[0]
    if len(nz) > 0:
        i0 = max(0, int(nz[0]) - int(0.03 * sr))
        i1 = min(len(data), int(nz[-1]) + int(0.08 * sr))
        trimmed = data[i0:i1]
        sf.write(str(dst_wav), trimmed, sr, subtype="PCM_16")
        return trimmed
    return data


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    hh = ms // 3600000
    mm = (ms % 3600000) // 60000
    ss = (ms % 60000) // 1000
    mmm = ms % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{mmm:03d}"


def fmt_mmss(sec: float) -> str:
    mm = int(sec // 60)
    ss = sec % 60
    return f"{mm:02d}:{ss:05.2f}"


async def synth_all():
    clips_dir = ROOT / "audio" / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    sr = 48000
    total_samples = int(180.0 * sr)
    narration_track = np.zeros((total_samples, 2), dtype=np.float32)
    report_rows = []
    srt_blocks = []
    sub_idx = 1

    for seg in SEGMENTS:
        win = seg["win_end"] - seg["start"]
        target_max = win - 0.35
        mp3_path = clips_dir / f"seg_{seg['id']}.mp3"
        wav_path = clips_dir / f"seg_{seg['id']}.wav"

        chosen_rate = "+4%"
        chosen_audio = None
        chosen_dur = 0.0

        # 从自然微快 +4% 试探，确保严格在窗口前 >=0.35s 自然收尾
        for rate_pct in [2, 5, 8, 11, 14, 17, 20]:
            rate_str = f"+{rate_pct}%"
            comm = edge_tts.Communicate(seg["text"], VOICE, rate=rate_str, pitch=PITCH)
            await comm.save(str(mp3_path))
            trimmed = to_pcm_48k_stereo(mp3_path, wav_path)
            dur = len(trimmed) / sr
            chosen_rate = rate_str
            chosen_audio = trimmed
            chosen_dur = dur
            if dur <= target_max:
                break

        if chosen_dur > target_max:
            # 极端保底轻微时间压缩
            factor = chosen_dur / (target_max - 0.05)
            tmp_wav = clips_dir / f"seg_{seg['id']}_fit.wav"
            subprocess.run(
                [FFMPEG, "-y", "-v", "error", "-i", str(wav_path), "-af", f"atempo={min(1.25, factor):.4f}", "-ar", "48000", "-ac", "2", str(tmp_wav)],
                check=True,
            )
            chosen_audio, _ = sf.read(str(tmp_wav), dtype="float32")
            chosen_dur = len(chosen_audio) / sr

        # 轻微 RMS 归一化各段人声，保证全片音量一致饱满
        rms = float(np.sqrt(np.mean(chosen_audio ** 2))) + 1e-6
        chosen_audio = np.clip(chosen_audio * (0.14 / rms), -0.95, 0.95)

        i0 = int(round(seg["start"] * sr))
        i1 = min(total_samples, i0 + len(chosen_audio))
        narration_track[i0:i1] += chosen_audio[: i1 - i0]

        actual_end = seg["start"] + chosen_dur
        headroom = seg["win_end"] - actual_end
        print(f"[{seg['id']}] rate={chosen_rate} start={seg['start']:.2f}s end={actual_end:.2f}s (win={seg['win_end']:.2f}s, headroom={headroom:.2f}s)")

        report_rows.append({**seg, "rate": chosen_rate, "actual_dur": chosen_dur, "actual_end": actual_end, "headroom": headroom})
        for s_from, s_to, s_txt in seg["subs"]:
            srt_blocks.append(f"{sub_idx}\n{fmt_srt_time(s_from)} --> {fmt_srt_time(s_to)}\n{s_txt}\n")
            sub_idx += 1

    out_vox_wav = ROOT / "audio" / "narration_track.wav"
    sf.write(str(out_vox_wav), narration_track, sr, subtype="PCM_16")
    print(f"saved {out_vox_wav}")

    out_dir = ROOT / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    srt_path = out_dir / "stardust_ruler.srt"
    srt_path.write_text("\n".join(srt_blocks), encoding="utf-8")
    print(f"saved {srt_path} ({len(srt_blocks)} cues)")

    lines = [
        "《星尘标尺：多普勒效应在北斗卫星导航系统中的应用》配音台词本与精确时间码",
        "",
        "使用说明：全片共16段解说口播，已与画面内置字幕毫秒对齐。如需用真人实录替换AI配音，按下方起止时间码录制并与纯配乐音效母带混音即可。",
        "",
        "一、16段口播精确时间码与台词清单",
        "",
        "|段号|所属幕次|起点时间码|窗止时间码|参考配音结束|剩余呼吸余量|台词正文|",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report_rows:
        lines.append(
            f"|{r['id']}|{r['act']}|{fmt_mmss(r['start'])}|{fmt_mmss(r['win_end'])}|{fmt_mmss(r['actual_end'])}|{r['headroom']:.2f}s|{r['text']}|"
        )
    lines.append("")
    lines.append("二、快速无损换声命令参考（FFmpeg 侧链混音）")
    lines.append("1.按顺序将真人16段录音叠入纯配乐音效母带 audio_master_bgm_sfx_only.wav，或录制成整条 180.0s 对轨人声轨 real_voice_180s.wav。")
    lines.append("2.执行侧链闪避混音：ffmpeg -i instrumental.mp4 -i real_voice_180s.wav -filter_complex \"[0:a][1:a]sidechaincompress=threshold=0.02:ratio=4.5:attack=40:release=450[d];[d][1:a]amix=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]\" -map 0:v -map \"[a]\" -c:v copy -c:a aac -ar 48000 -b:a 192k -movflags +faststart voiced_master.mp4")

    script_md = out_dir / "narration_script.md"
    script_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"saved {script_md}")


if __name__ == "__main__":
    asyncio.run(synth_all())
