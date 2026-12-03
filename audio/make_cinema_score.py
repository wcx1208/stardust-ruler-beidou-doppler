# audio/make_cinema_score.py — 120 BPM 太空极简大提琴/电声配乐 ＋ 第1幕物理多普勒警笛声波 ＋ 8转场SFX
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import json
import pathlib
import numpy as np
import soundfile as sf
from scipy.signal import butter, lfilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
DUR = 180.0
BPM = 120.0


def lowpass(sig: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    wn = min(0.95, max(1e-4, cutoff / (0.5 * SR)))
    b, a = butter(order, wn, btype="low")
    return lfilter(b, a, sig, axis=0)


def bandpass(sig: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    nyq = 0.5 * SR
    w0 = min(0.90, max(1e-4, lo / nyq))
    w1 = min(0.98, max(w0 + 1e-3, hi / nyq))
    b, a = butter(order, [w0, w1], btype="band")
    return lfilter(b, a, sig, axis=0)


def synth_chord_pad(t: np.ndarray) -> np.ndarray:
    n = len(t)
    # 随9幕情绪流动的和声进行 (Dmin9 -> Bbmaj7 -> Csus4 -> Amin7 -> Gmin9 -> Fmaj9 -> Dadd9)
    sections = [
        (0.0, 6.0, [36.71, 73.42, 110.0, 220.0], 380.0, 0.24),                # Act 00 屏息宣言
        (6.0, 22.0, [36.71, 73.42, 110.0, 146.83, 174.61], 520.0, 0.30),       # Act 01 雨夜声波
        (22.0, 44.0, [36.71, 73.42, 110.0, 164.81, 261.63, 329.63], 820.0, 0.42), # Act 02 轨道初显
        (44.0, 68.0, [49.00, 98.00, 146.83, 196.00, 233.08, 349.23], 760.0, 0.40), # Act 03 相对论悬置
        (68.0, 92.0, [43.65, 87.31, 130.81, 174.61, 220.00, 329.63], 900.0, 0.44), # Act 04 S型流淌
        (92.0, 116.0, [58.27, 116.54, 174.61, 220.00, 293.66, 392.00], 980.0, 0.46), # Act 05 四星交会
        (116.0, 140.0, [36.71, 73.42, 110.00, 130.81, 174.61, 261.63], 680.0, 0.38), # Act 06 噪声搜星
        (140.0, 164.0, [58.27, 87.31, 130.81, 196.00, 261.63, 349.23], 950.0, 0.45), # Act 07 反欺骗→矿山
        (164.0, 180.0, [36.71, 73.42, 110.00, 146.83, 220.00, 329.63], 560.0, 0.32), # Act 08 静谧余韵
    ]

    pad = np.zeros((n, 2), dtype=np.float64)
    for t0, t1, freqs, cutoff, gain in sections:
        i0 = int(t0 * SR)
        i1 = min(n, int(t1 * SR))
        L = i1 - i0
        if L <= 0:
            continue
        ts = t[i0:i1]
        seg = np.zeros((L, 2), dtype=np.float64)
        for k, f in enumerate(freqs):
            detune = 1.0 + (0.0024 if k % 2 == 0 else -0.0024)
            lfo = 1.0 + 0.0018 * np.sin(2.0 * np.pi * (0.09 + 0.02 * k) * ts + k)
            # 融合温暖大提琴偶次谐波与丝绒基频
            wl = np.sin(2.0 * np.pi * f * lfo * ts + k * 0.6)
            wr = np.sin(2.0 * np.pi * f * detune * lfo * ts + k * 1.1)
            wl = 0.82 * wl + 0.14 * np.sin(4.0 * np.pi * f * lfo * ts + k) + 0.04 * np.sin(6.0 * np.pi * f * lfo * ts)
            wr = 0.82 * wr + 0.14 * np.sin(4.0 * np.pi * f * detune * lfo * ts + k) + 0.04 * np.sin(6.0 * np.pi * f * detune * lfo * ts)
            w = 1.0 / (k + 1.35)
            seg[:, 0] += wl * w
            seg[:, 1] += wr * w

        seg = lowpass(seg, cutoff, order=2) * gain
        # 交叉淡入淡出 1.2s 保证各幕和声无缝接力
        fade = min(int(1.2 * SR), L // 3)
        if fade > 0:
            seg[:fade] *= np.linspace(0.0, 1.0, fade)[:, None]
            seg[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
        pad[i0:i1] += seg

    return pad


def synth_rhythm_and_motifs(n: int, rng: np.random.Generator) -> np.ndarray:
    beat_sec = 60.0 / BPM
    out = np.zeros((n, 2), dtype=np.float64)
    num_beats = int(DUR / beat_sec)

    for k in range(num_beats):
        t0 = k * beat_sec
        i0 = int(t0 * SR)
        if i0 >= n:
            break

        # 第0幕静谧屏息、第8幕归于无节奏余韵
        if t0 < 6.0 or t0 >= 164.0:
            continue

        # 正天顶慢动作驻留（79.0s–81.5s）暂停鼓点营造屏息感
        if 79.0 <= t0 <= 81.5:
            continue

        # 克制豪华低频脉冲 Kick（每两拍一次，68–164s 每拍轻量递进）
        if k % 2 == 0 or (116.0 <= t0 < 162.0):
            L = min(int(0.28 * SR), n - i0)
            tt = np.arange(L) / SR
            env = np.exp(-tt * 14.0) * (1.0 - np.exp(-tt * 220.0))
            freq = 44.0 + 26.0 * np.exp(-tt * 24.0)
            amp = 0.24 if t0 < 68.0 else 0.28
            kick = np.sin(2.0 * np.pi * freq * tt) * env * amp
            out[i0:i0 + L, 0] += kick
            out[i0:i0 + L, 1] += kick

        # 第3幕（44–68s）原子钟精密晶振微滴答（仅在强拍轻点）
        if 44.0 <= t0 < 66.0 and k % 2 == 1:
            Lt = min(int(0.05 * SR), n - i0)
            tt = np.arange(Lt) / SR
            tick = np.sin(2.0 * np.pi * 1760.0 * tt) * np.exp(-tt * 85.0) * 0.035
            pan_l, pan_r = (0.7, 0.3) if (k % 4 == 1) else (0.3, 0.7)
            out[i0:i0 + Lt, 0] += tick * pan_l
            out[i0:i0 + Lt, 1] += tick * pan_r

        # 极轻刷片节奏颗粒
        h0 = int((t0 + beat_sec * 0.5) * SR)
        if h0 < n and 22.0 <= t0 < 162.0:
            Lh = min(int(0.055 * SR), n - h0)
            th = np.arange(Lh) / SR
            hat = rng.standard_normal(Lh) * np.exp(-th * 120.0) * 0.018
            pL, pR = (0.62, 0.38) if (k % 2 == 0) else (0.38, 0.62)
            out[h0:h0 + Lh, 0] += hat * pL * 2.0
            out[h0:h0 + Lh, 1] += hat * pR * 2.0

    return out


def add_doppler_siren_act01(mix: np.ndarray) -> None:
    """第1幕（7.5s–16.5s）融入柔和真实的物理多普勒警笛声波扫频（不喧宾夺主）"""
    i0 = int(7.2 * SR)
    i1 = int(17.2 * SR)
    L = i1 - i0
    t = np.arange(L) / SR + 7.2

    t_pass = 11.4
    v_car = 26.0
    v_snd = 120.0
    y_obs = 22.0
    x = v_car * (t - t_pass)
    dist = np.sqrt(x * x + y_obs * y_obs)
    cos_th = -x / dist  # >0 逼近, <0 远离
    doppler_ratio = 1.0 / (1.0 - (v_car / v_snd) * cos_th)

    # 双音温和合成警笛，避免刺耳蜂鸣
    f_base = 440.0 + 95.0 * np.sin(2.0 * np.pi * 1.15 * t)
    f_inst = f_base * doppler_ratio
    phase = 2.0 * np.pi * np.cumsum(f_inst) / SR
    sig = 0.72 * np.sin(phase) + 0.28 * np.sin(phase * 1.5)

    # 距离反比包络 + 头尾平滑淡入淡出
    env_dist = (y_obs / dist) ** 1.15
    fade = np.ones(L)
    f_len = int(1.4 * SR)
    fade[:f_len] = np.linspace(0.0, 1.0, f_len)
    fade[-f_len:] = np.linspace(1.0, 0.0, f_len)

    # 立体声左到右平滑平移
    pan = np.clip(0.5 + 0.42 * np.tanh((t - t_pass) * 0.45), 0.08, 0.92)
    siren = np.stack([sig * (1.0 - pan), sig * pan], axis=1) * (env_dist * fade)[:, None] * 0.068
    siren = lowpass(siren, 1800.0, order=2)
    mix[i0:i1] += siren


def add_transitions_and_peaks(mix: np.ndarray, timeline_path: pathlib.Path, rng: np.random.Generator) -> None:
    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    scenes = tl.get("scenes", [])
    n = mix.shape[0]

    for idx, s in enumerate(scenes[:-1]):
        b = float(s["to"])
        tr_type = s.get("transitionOut", {}).get("type", "crossfade")

        # 1) Riser + Whoosh [b - 0.60, b + 0.28]
        rs = max(0, int((b - 0.60) * SR))
        re_ = min(n, int((b + 0.28) * SR))
        if re_ > rs:
            Lr = re_ - rs
            tr = np.linspace(0.0, 1.0, Lr)
            peak_u = (b - rs / SR) / max(1e-4, (re_ - rs) / SR)
            env = np.where(tr < peak_u, (tr / max(1e-3, peak_u)) ** 2.4, ((1.0 - tr) / max(1e-3, 1.0 - peak_u)) ** 2.0)
            noise = np.stack([rng.standard_normal(Lr), rng.standard_normal(Lr)], axis=1)
            hi_cut = 3200.0 if tr_type == "flash" else 2100.0
            whoosh = bandpass(noise, 260.0, hi_cut, order=2) * env[:, None] * (0.20 if tr_type == "flash" else 0.14)
            pan = 0.5 + 0.35 * np.sin((tr - 0.5) * np.pi)
            whoosh[:, 0] *= (1.0 - pan) * 1.4
            whoosh[:, 1] *= pan * 1.4
            mix[rs:re_] += whoosh

        # 2) 转场落点低频 Impact [b, b + 0.50]
        is_ = max(0, int(b * SR))
        ie_ = min(n, int((b + 0.50) * SR))
        if ie_ > is_:
            Li = ie_ - is_
            ti = np.arange(Li) / SR
            imp = np.sin(2.0 * np.pi * (40.0 + 44.0 * np.exp(-ti * 18.0)) * ti) * np.exp(-ti * 8.5) * 0.26
            mix[is_:ie_, 0] += imp
            mix[is_:ie_, 1] += imp

        # 3) Match-Cut 与 Flash 附加清脆谐波共鸣音
        if tr_type in ("matchcut", "flash"):
            cs = max(0, int(b * SR))
            ce = min(n, int((b + 0.9) * SR))
            Lc = ce - cs
            tc = np.arange(Lc) / SR
            freq_c = 587.33 if tr_type == "matchcut" else 880.0
            chime = (np.sin(2.0 * np.pi * freq_c * tc) * 0.6 + np.sin(2.0 * np.pi * freq_c * 1.5 * tc) * 0.3) * np.exp(-tc * 4.2) * 0.065
            mix[cs:ce, 0] += chime
            mix[cs:ce, 1] += chime

    # 关键视觉爆发微效：Sinc 主峰喷发 (121.5s) & 反欺骗激光切割 (149.2s)
    for t_fx, f_fx, amp_fx in [(121.5, 196.0, 0.12), (149.2, 146.83, 0.16)]:
        i0 = int(t_fx * SR)
        i1 = min(n, int((t_fx + 0.75) * SR))
        L = i1 - i0
        if L > 0:
            tt = np.arange(L) / SR
            boom = np.sin(2.0 * np.pi * (f_fx * np.exp(-tt * 3.5) + 42.0) * tt) * np.exp(-tt * 6.5) * amp_fx
            mix[i0:i1, 0] += boom
            mix[i0:i1, 1] += boom


def main():
    n = int(round(DUR * SR))
    t = np.arange(n) / SR
    rng = np.random.default_rng(67)

    pad = synth_chord_pad(t)
    rhythm = synth_rhythm_and_motifs(n, rng)
    air_raw = np.stack([rng.standard_normal(n), rng.standard_normal(n)], axis=1)
    air = lowpass(air_raw, 820.0, order=1) * 0.022

    mix = pad + rhythm + air
    add_doppler_siren_act01(mix)
    add_transitions_and_peaks(mix, ROOT / "public" / "timeline.json", rng)

    # 片头 0.8s 淡入，片尾 1.6s 静谧淡出
    f_in = int(0.8 * SR)
    f_out = int(1.6 * SR)
    mix[:f_in] *= np.linspace(0.0, 1.0, f_in)[:, None]
    mix[-f_out:] *= np.linspace(1.0, 0.0, f_out)[:, None]

    mix = np.tanh(mix * 1.1) * 0.85
    out_path = ROOT / "audio" / "bgm_sfx_raw.wav"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), mix.astype(np.float32), SR, subtype="PCM_16")
    print(f"saved {out_path} ({DUR:.2f}s, 48kHz stereo)")


if __name__ == "__main__":
    main()
