// src/studio/beats.js — 确定性音乐卡点脉冲模块（自动读取 /audio/beat_markers.json，缺省平滑回退 120 BPM 网格）
import { clamp } from '/src/kit.js';

let cachedBeats = null;
let loadPromise = null;

export async function loadBeatMarkers() {
  if (cachedBeats) return cachedBeats;
  if (!loadPromise) {
    loadPromise = fetch('/audio/beat_markers.json', { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && Array.isArray(data.beats) && data.beats.length > 0) {
          cachedBeats = {
            bpm: Number(data.estimated_bpm || data.bpm) || 75.95,
            beats: data.beats.map((x) => (typeof x === 'number' ? x : Number(x?.time ?? x?.t))).filter((x) => Number.isFinite(x)),
            downbeats: Array.isArray(data.downbeats)
              ? data.downbeats.map((x) => (typeof x === 'number' ? x : Number(x?.time ?? x?.t))).filter((x) => Number.isFinite(x))
              : [],
            impacts: Array.isArray(data.impacts)
              ? data.impacts.map((x) => (typeof x === 'number' ? x : Number(x?.time ?? x?.t))).filter((x) => Number.isFinite(x))
              : [],
          };
        } else {
          cachedBeats = { bpm: 120, beats: [], downbeats: [], impacts: [] };
        }
        return cachedBeats;
      })
      .catch(() => {
        cachedBeats = { bpm: 120, beats: [], downbeats: [], impacts: [] };
        return cachedBeats;
      });
  }
  return loadPromise;
}

/**
 * 返回全局时刻 t 的卡点衰减能量 [0..1]（在每个节拍瞬间跃升至 1，经 decaySec 指数回落）
 */
export function getBeatPulse(t, decaySec = 0.24) {
  const sec = Math.max(0, t);
  if (cachedBeats && cachedBeats.beats.length > 0) {
    const arr = cachedBeats.beats;
    let lo = 0;
    let hi = arr.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (arr[mid] <= sec) lo = mid;
      else hi = mid - 1;
    }
    const dt = sec - arr[lo];
    if (dt >= 0 && dt < decaySec * 3.5) {
      return Math.exp(-dt / Math.max(0.04, decaySec));
    }
    return 0;
  }
  const period = 60.0 / (cachedBeats?.bpm || 120);
  const dt = sec % period;
  return Math.exp(-dt / Math.max(0.04, decaySec));
}

/**
 * 返回强拍/转场冲击点能量 [0..1]（适配 9 幕切换与核心物理高潮爆发）
 */
export function getImpactPulse(t, decaySec = 0.42) {
  const sec = Math.max(0, t);
  const list = cachedBeats?.impacts?.length
    ? cachedBeats.impacts
    : cachedBeats?.downbeats?.length
      ? cachedBeats.downbeats
      : [0, 6, 14.5, 22, 32, 44, 56, 61, 68, 79, 92, 104.5, 116, 123, 128.5, 140, 152.5, 164];
  let best = 0;
  for (let i = 0; i < list.length; i++) {
    const dt = sec - list[i];
    if (dt >= 0 && dt < decaySec * 4.0) {
      best = Math.max(best, Math.exp(-dt / Math.max(0.08, decaySec)));
    }
  }
  return clamp(best);
}
