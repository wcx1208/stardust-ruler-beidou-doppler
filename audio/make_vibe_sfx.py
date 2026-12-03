# audio/make_vibe_sfx.py — 基于 beat_markers.json 与 timeline.json 合成电影级卡点鼓点与物理转场音效轨（48kHz 立体声 WAV）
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


def add_beat_grid_hits(mix: np.ndarray, markers_path: pathlib.Path, rng: np.random.Generator) -> None:
    data = json.loads(markers_path.read_text(encoding="utf-8"))
    beats = data.get("beats", [])
    n = mix.shape[0]
    for b in beats:
        t0 = float(b["time"])
        i0 = int(t0 * SR)
        if i0 >= n:
            break
        # 第0幕静谧开场、第8幕余韵以及正天顶屏息驻留段不加额外鼓点
        if t0 < 6.0 or t0 >= 164.0 or (78.8 <= t0 <= 81.6):
            continue
        is_down = bool(b.get("downbeat", False))
        energy = float(b.get("energy", 0.5))

        # 1) 卡点低频 sub-kick（重拍强，其余拍轻点）
        if is_down or (116.0 <= t0 < 163.0):
            L = min(int(0.24 * SR), n - i0)
            tt = np.arange(L) / SR
            env = np.exp(-tt * 15.0) * (1.0 - np.exp(-tt * 240.0))
            freq = 45.0 + 32.0 * np.exp(-tt * 28.0)
            amp = (0.20 if is_down else 0.11) * (0.75 + 0.45 * energy)
            kick = np.sin(2.0 * np.pi * freq * tt) * env * amp
            mix[i0:i0 + L, 0] += kick
            mix[i0:i0 + L, 1] += kick

        # 2) 轻微质感刷片/瞬态点击
        if not is_down and 22.0 <= t0 < 162.0:
            L = min(int(0.045 * SR), n - i0)
            tt = np.arange(L) / SR
            tick = rng.standard_normal(L) * np.exp(-tt * 130.0) * 0.016
            tick = bandpass(tick[:, None], 2200.0, 7500.0, order=2)[:, 0]
            pL, pR = (0.6, 0.4) if (b["index"] % 2 == 0) else (0.4, 0.6)
            mix[i0:i0 + L, 0] += tick * pL * 1.4
            mix[i0:i0 + L, 1] += tick * pR * 1.4


def add_doppler_siren_act01(mix: np.ndarray) -> None:
    """第1幕（7.2s-17.2s）真实物理多普勒声波扫频"""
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
    cos_th = -x / dist
    doppler_ratio = 1.0 / (1.0 - (v_car / v_snd) * cos_th)

    f_base = 440.0 + 95.0 * np.sin(2.0 * np.pi * 1.15 * t)
    f_inst = f_base * doppler_ratio
    phase = 2.0 * np.pi * np.cumsum(f_inst) / SR
    sig = 0.72 * np.sin(phase) + 0.28 * np.sin(phase * 1.5)

    env_dist = (y_obs / dist) ** 1.15
    fade = np.ones(L)
    f_len = int(1.4 * SR)
    fade[:f_len] = np.linspace(0.0, 1.0, f_len)
    fade[-f_len:] = np.linspace(1.0, 0.0, f_len)

    pan = np.clip(0.5 + 0.42 * np.tanh((t - t_pass) * 0.45), 0.08, 0.92)
    siren = np.stack([sig * (1.0 - pan), sig * pan], axis=1) * (env_dist * fade)[:, None] * 0.082
    siren = lowpass(siren, 1900.0, order=2)
    mix[i0:i1] += siren


def add_transitions_and_physics_cues(mix: np.ndarray, timeline_path: pathlib.Path, rng: np.random.Generator) -> None:
    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    scenes = tl.get("scenes", [])
    n = mix.shape[0]

    for s in scenes[:-1]:
        b = float(s["to"])
        tr_type = s.get("transitionOut", {}).get("type", "crossfade")

        # 1) Riser + Whoosh [b - 0.65, b + 0.30]
        rs = max(0, int((b - 0.65) * SR))
        re_ = min(n, int((b + 0.30) * SR))
        if re_ > rs:
            Lr = re_ - rs
            tr = np.linspace(0.0, 1.0, Lr)
            peak_u = (b - rs / SR) / max(1e-4, (re_ - rs) / SR)
            env = np.where(tr < peak_u, (tr / max(1e-3, peak_u)) ** 2.4, ((1.0 - tr) / max(1e-3, 1.0 - peak_u)) ** 2.0)
            noise = np.stack([rng.standard_normal(Lr), rng.standard_normal(Lr)], axis=1)
            hi_cut = 3400.0 if tr_type == "flash" else 2200.0
            whoosh = bandpass(noise, 240.0, hi_cut, order=2) * env[:, None] * (0.22 if tr_type == "flash" else 0.16)
            pan = 0.5 + 0.35 * np.sin((tr - 0.5) * np.pi)
            whoosh[:, 0] *= (1.0 - pan) * 1.4
            whoosh[:, 1] *= pan * 1.4
            mix[rs:re_] += whoosh

        # 2) 转场 Sub-bass Drop [b, b + 0.55]
        is_ = max(0, int(b * SR))
        ie_ = min(n, int((b + 0.55) * SR))
        if ie_ > is_:
            Li = ie_ - is_
            ti = np.arange(Li) / SR
            drop = np.sin(2.0 * np.pi * (42.0 + 48.0 * np.exp(-ti * 18.0)) * ti) * np.exp(-ti * 7.8) * 0.28
            mix[is_:ie_, 0] += drop
            mix[is_:ie_, 1] += drop

        # 3) Match-Cut / Flash 高频谐波定音
        if tr_type in ("matchcut", "flash"):
            cs = max(0, int(b * SR))
            ce = min(n, int((b + 0.95) * SR))
            Lc = ce - cs
            tc = np.arange(Lc) / SR
            freq_c = 587.33 if tr_type == "matchcut" else 880.0
            chime = (np.sin(2.0 * np.pi * freq_c * tc) * 0.6 + np.sin(2.0 * np.pi * freq_c * 1.5 * tc) * 0.3) * np.exp(-tc * 4.0) * 0.075
            mix[cs:ce, 0] += chime
            mix[cs:ce, 1] += chime

    # 第3幕（45.0s-66.0s）星载原子钟精密晶振脉冲与微数据点击
    for k in range(28):
        tc0 = 45.2 + k * 0.75
        i0 = int(tc0 * SR)
        L = min(int(0.055 * SR), n - i0)
        if L <= 0:
            break
        tt = np.arange(L) / SR
        tick = np.sin(2.0 * np.pi * 1760.0 * tt) * np.exp(-tt * 75.0) * 0.042
        pL, pR = (0.72, 0.28) if (k % 2 == 0) else (0.28, 0.72)
        mix[i0:i0 + L, 0] += tick * pL
        mix[i0:i0 + L, 1] += tick * pR

    # 第4幕正天顶聚焦音(79.0s) / 第6幕二维捕获锁定金音(122.5s) / 第7幕拦截冲击(152.5s)
    cues = [
        (79.0, 659.25, 1.1, 0.085, "chime"),
        (122.5, 523.25, 1.3, 0.11, "lock"),
        (152.5, 440.00, 1.5, 0.14, "shield"),
    ]
    for t_fx, f_fx, dur_fx, amp_fx, kind in cues:
        i0 = int(t_fx * SR)
        i1 = min(n, int((t_fx + dur_fx) * SR))
        L = i1 - i0
        if L <= 0:
            continue
        tt = np.arange(L) / SR
        if kind == "chime":
            sig = (np.sin(2.0 * np.pi * f_fx * tt) * 0.65 + np.sin(2.0 * np.pi * f_fx * 1.5 * tt) * 0.35) * np.exp(-tt * 3.8) * amp_fx
        elif kind == "lock":
            sig = (
                np.sin(2.0 * np.pi * f_fx * tt) * 0.55
                + np.sin(2.0 * np.pi * f_fx * 1.25 * tt) * 0.30
                + np.sin(2.0 * np.pi * 65.0 * np.exp(-tt * 6.0) * tt) * 0.45
            ) * np.exp(-tt * 3.2) * amp_fx
        else:
            # 欺骗拦截先低沉冲击再明朗金盾和弦 (D-A-F#)
            sub = np.sin(2.0 * np.pi * (44.0 + 90.0 * np.exp(-tt * 14.0)) * tt) * np.exp(-tt * 6.0) * 0.9
            chord = (
                np.sin(2.0 * np.pi * 293.66 * tt) * 0.4
                + np.sin(2.0 * np.pi * 440.0 * tt) * 0.35
                + np.sin(2.0 * np.pi * 587.33 * tt) * 0.25
            ) * np.exp(-tt * 2.5)
            sig = (sub + chord * 0.6) * amp_fx
        mix[i0:i1, 0] += sig
        mix[i0:i1, 1] += sig

    # 第7幕前半段（142.2s-151.8s）1.8Hz 红色伪造信号微警脉冲
    t_p = 142.2
    while t_p < 151.8:
        i0 = int(t_p * SR)
        L = min(int(0.14 * SR), n - i0)
        if L > 0:
            tt = np.arange(L) / SR
            pls = np.sin(2.0 * np.pi * 310.0 * tt) * np.exp(-tt * 22.0) * 0.055
            mix[i0:i0 + L, 0] += pls * 0.4
            mix[i0:i0 + L, 1] += pls * 1.1  # 偏向右侧干扰塔方位
        t_p += 1.0 / 1.8


def main():
    n = int(round(DUR * SR))
    rng = np.random.default_rng(2026)
    mix = np.zeros((n, 2), dtype=np.float64)

    markers_path = ROOT / "audio" / "beat_markers.json"
    timeline_path = ROOT / "public" / "timeline.json"
    if markers_path.exists():
        add_beat_grid_hits(mix, markers_path, rng)
    add_doppler_siren_act01(mix)
    if timeline_path.exists():
        add_transitions_and_physics_cues(mix, timeline_path, rng)

    mix = np.tanh(mix * 1.05) * 0.88
    out_path = ROOT / "audio" / "vibe_sfx_track.wav"
    sf.write(str(out_path), mix.astype(np.float32), SR, subtype="PCM_16")
    print(f"saved {out_path} ({DUR:.2f}s, 48kHz stereo)")


if __name__ == "__main__":
    main()
