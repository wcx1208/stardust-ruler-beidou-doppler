// src/kit.js — 公共视频开发套件（纯函数、零随机污染）
// 提供：确定性 PRNG、节拍引擎、电影级缓动曲线、径向粒子贴图生成器、幕间转场工具

export const clamp = (x, min = 0, max = 1) => Math.min(max, Math.max(min, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smoothstep = (edge0, edge1, x) => {
  const t = clamp((x - edge0) / (edge1 - edge0 || 1));
  return t * t * (3 - 2 * t);
};
export const progress = (t, start, duration) => clamp((t - start) / (duration || 1));
export const mapRange = (x, inMin, inMax, outMin, outMax, clamped = false) => {
  const u = (x - inMin) / (inMax - inMin || 1);
  return lerp(outMin, outMax, clamped ? clamp(u) : u);
};

// ---------------------------------------------------------------------------
// 1. 确定性随机与噪声（替代 Math.random）
// ---------------------------------------------------------------------------
export function mulberry32(seed = 67) {
  let a = seed | 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function hash2d(x, y, seed = 0) {
  const s = Math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453123;
  return s - Math.floor(s);
}

export function noise2d(x, y, seed = 0) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = x - xi;
  const yf = y - yi;
  const u = xf * xf * (3 - 2 * xf);
  const v = yf * yf * (3 - 2 * yf);
  return lerp(
    lerp(hash2d(xi, yi, seed), hash2d(xi + 1, yi, seed), u),
    lerp(hash2d(xi, yi + 1, seed), hash2d(xi + 1, yi + 1, seed), u),
    v
  );
}

// ---------------------------------------------------------------------------
// 2. 统一节拍引擎 beat(t, bpm)
// ---------------------------------------------------------------------------
export function beat(t, bpm = 120, beatsPerBar = 4) {
  const safeBpm = bpm > 0 ? bpm : 120;
  const beatSec = 60 / safeBpm;
  const continuous = Math.max(0, t) / beatSec;
  const index = Math.floor(continuous);
  const phase = continuous - index;
  const bar = Math.floor(index / beatsPerBar);
  const beatInBar = ((index % beatsPerBar) + beatsPerBar) % beatsPerBar;
  const barProgress = (continuous - bar * beatsPerBar) / beatsPerBar;
  const pulse = (decay = 6) => Math.exp(-phase * decay);
  const wave = 0.5 - 0.5 * Math.cos(phase * Math.PI * 2);

  return {
    bpm: safeBpm,
    beatSec,
    beat: continuous,
    index,
    phase,
    bar,
    beatInBar,
    barProgress,
    isDownbeat: beatInBar === 0,
    wave,
    pulse,
    valueOf() {
      return pulse(6);
    },
  };
}

// ---------------------------------------------------------------------------
// 3. 电影感与豪车级缓动曲线库
// ---------------------------------------------------------------------------
export const linear = (t) => clamp(t);
export const easeInQuad = (t) => { const u = clamp(t); return u * u; };
export const easeOutQuad = (t) => { const u = clamp(t); return 1 - (1 - u) * (1 - u); };
export const easeInOutQuad = (t) => {
  const u = clamp(t);
  return u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
};
export const easeInCubic = (t) => { const u = clamp(t); return u * u * u; };
export const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t), 3);
export const easeInOutCubic = (t) => {
  const u = clamp(t);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
};
export const easeOutQuart = (t) => 1 - Math.pow(1 - clamp(t), 4);
export const easeOutQuint = (t) => 1 - Math.pow(1 - clamp(t), 5);
export const easeInExpo = (t) => {
  const u = clamp(t);
  return u <= 0 ? 0 : Math.pow(2, 10 * u - 10);
};
export const easeOutExpo = (t) => {
  const u = clamp(t);
  return u >= 1 ? 1 : 1 - Math.pow(2, -10 * u);
};
export const easeInOutExpo = (t) => {
  const u = clamp(t);
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  return u < 0.5 ? Math.pow(2, 20 * u - 10) / 2 : (2 - Math.pow(2, -20 * u + 10)) / 2;
};
export const easeOutBack = (t, s = 1.70158) => {
  const u = clamp(t) - 1;
  return 1 + (s + 1) * u * u * u + s * u * u;
};

/**
 * 物理弹簧阻尼曲线（确定性解析解，t ∈ [0, 1] -> [0, 1]）
 */
export function spring(t, { stiffness = 180, damping = 18, mass = 1, duration = 0.9 } = {}) {
  const u = clamp(t);
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  const omega0 = Math.sqrt(Math.max(1e-4, stiffness / mass));
  const zeta = damping / (2 * Math.sqrt(Math.max(1e-4, stiffness * mass)));

  const evalAt = (tau) => {
    if (zeta < 1) {
      const wd = omega0 * Math.sqrt(1 - zeta * zeta);
      return 1 - Math.exp(-zeta * omega0 * tau) * (Math.cos(wd * tau) + ((zeta * omega0) / wd) * Math.sin(wd * tau));
    }
    if (Math.abs(zeta - 1) < 1e-4) {
      return 1 - Math.exp(-omega0 * tau) * (1 + omega0 * tau);
    }
    const s = Math.sqrt(zeta * zeta - 1);
    const r1 = -omega0 * (zeta - s);
    const r2 = -omega0 * (zeta + s);
    return 1 - (r2 * Math.exp(r1 * tau) - r1 * Math.exp(r2 * tau)) / (r2 - r1);
  };

  const endVal = evalAt(duration);
  const scale = Math.abs(endVal) > 0.2 ? 1 / endVal : 1;
  return evalAt(u * duration) * scale;
}

export const ease = {
  linear,
  easeInQuad,
  easeOutQuad,
  easeInOutQuad,
  easeInCubic,
  easeOutCubic,
  easeInOutCubic,
  easeOutQuart,
  easeOutQuint,
  easeInExpo,
  easeOutExpo,
  easeInOutExpo,
  easeOutBack,
  spring,
};

// ---------------------------------------------------------------------------
// 4. 粒子径向渐变贴图生成器（告别方形点）
// ---------------------------------------------------------------------------
export function createRadialTexture(
  size = 64,
  stops = [
    [0, 'rgba(255,255,255,1)'],
    [0.35, 'rgba(255,255,255,0.65)'],
    [1, 'rgba(255,255,255,0)'],
  ]
) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const g = canvas.getContext('2d');
  const half = size / 2;
  const grad = g.createRadialGradient(half, half, 0, half, half, half);
  for (const [offset, color] of stops) {
    grad.addColorStop(offset, color);
  }
  g.fillStyle = grad;
  g.fillRect(0, 0, size, size);
  return canvas;
}

export function createGlowTexture(
  size = 256,
  inner = 'rgba(255,240,210,1)',
  mid = 'rgba(255,190,120,0.55)',
  outer = 'rgba(0,0,0,0)'
) {
  return createRadialTexture(size, [
    [0, inner],
    [0.25, mid],
    [1, outer],
  ]);
}

// ---------------------------------------------------------------------------
// 5. 色彩与幕间转场工具（crossfade / flash / matchcut）
// ---------------------------------------------------------------------------
export function hexToRgb(hex) {
  const h = String(hex).replace('#', '');
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  return [
    parseInt(full.slice(0, 2), 16) || 0,
    parseInt(full.slice(2, 4), 16) || 0,
    parseInt(full.slice(4, 6), 16) || 0,
  ];
}

export function mixColor(a, b, t) {
  const [r1, g1, b1] = Array.isArray(a) ? a : hexToRgb(a);
  const [r2, g2, b2] = Array.isArray(b) ? b : hexToRgb(b);
  const u = clamp(t);
  return `rgb(${Math.round(lerp(r1, r2, u))},${Math.round(lerp(g1, g2, u))},${Math.round(lerp(b1, b2, u))})`;
}

function parseTransitionConfig(scA, scB, defaultDuration = 0.6) {
  const raw = scA?.transitionOut ?? scA?.transition ?? scB?.transitionIn ?? 'crossfade';
  if (typeof raw === 'string') {
    return { type: raw, duration: defaultDuration, color: '#fff8ea' };
  }
  return {
    type: raw?.type || 'crossfade',
    duration: Number(raw?.duration ?? defaultDuration),
    color: raw?.color || '#fff8ea',
  };
}

export function resolveTransition(scenes, t, defaultDuration = 0.6) {
  if (!Array.isArray(scenes) || scenes.length < 2) return null;
  for (let i = 0; i < scenes.length - 1; i++) {
    const a = scenes[i];
    const b = scenes[i + 1];
    const boundary = a.to;
    const cfg = parseTransitionConfig(a, b, defaultDuration);
    if (!cfg.type || cfg.type === 'cut' || cfg.duration <= 0) continue;
    const durA = Math.max(0.1, a.to - a.from);
    const durB = Math.max(0.1, b.to - b.from);
    const half = Math.min(cfg.duration / 2, durA * 0.35, durB * 0.35);
    if (half <= 1e-4) continue;
    if (t >= boundary - half && t <= boundary + half) {
      return {
        aIndex: i,
        bIndex: i + 1,
        progress: clamp((t - (boundary - half)) / (2 * half)),
        type: cfg.type,
        color: cfg.color,
        duration: 2 * half,
      };
    }
  }
  return null;
}

export function renderTransition(outCtx, canvasA, canvasB, p, type = 'crossfade', opts = {}) {
  const w = outCtx.canvas.width;
  const h = outCtx.canvas.height;
  const u = clamp(p);

  outCtx.save();
  outCtx.setTransform(1, 0, 0, 1, 0, 0);
  outCtx.clearRect(0, 0, w, h);

  if (type === 'flash') {
    // 曝光闪烁转场：前段推亮过曝，峰值 0.45 处切换画面并由豪车级 easeOutExpo 收拢
    const peak = 0.45;
    const flashColor = opts.color || '#fff8ea';
    if (u < peak) {
      const k = easeInQuad(u / peak);
      const s = 1 + 0.04 * k;
      outCtx.drawImage(canvasA, -w * (s - 1) * 0.5, -h * (s - 1) * 0.5, w * s, h * s);
    } else {
      const k = easeOutExpo((u - peak) / (1 - peak));
      const s = 1 + 0.03 * (1 - k);
      outCtx.drawImage(canvasB, -w * (s - 1) * 0.5, -h * (s - 1) * 0.5, w * s, h * s);
    }
    const bell = u < peak
      ? Math.pow(u / peak, 1.8)
      : Math.pow(1 - (u - peak) / (1 - peak), 2.2);
    outCtx.globalAlpha = clamp(bell * 0.96);
    outCtx.fillStyle = flashColor;
    outCtx.fillRect(0, 0, w, h);
    outCtx.restore();
    return;
  }

  if (type === 'matchcut') {
    // 精密几何 Match Cut：A 微幅推近隐出 + B 精密缩落定格 + 极细银白扫光
    const alphaB = easeInOutCubic(smoothstep(0.18, 0.82, u));
    const scaleA = 1 + 0.07 * easeInCubic(u);
    const scaleB = 1.07 - 0.07 * easeOutExpo(u);

    outCtx.globalAlpha = 1;
    outCtx.drawImage(
      canvasA,
      -w * (scaleA - 1) * 0.5,
      -h * (scaleA - 1) * 0.5,
      w * scaleA,
      h * scaleA
    );
    outCtx.globalAlpha = alphaB;
    outCtx.drawImage(
      canvasB,
      -w * (scaleB - 1) * 0.5,
      -h * (scaleB - 1) * 0.5,
      w * scaleB,
      h * scaleB
    );
    // 极克制的中心对焦光晕提示切换点
    const sheen = Math.sin(u * Math.PI) * 0.14;
    if (sheen > 0.005) {
      const grad = outCtx.createLinearGradient(0, 0, w, h);
      grad.addColorStop(0, 'rgba(255,255,255,0)');
      grad.addColorStop(0.5, `rgba(255,248,234,${sheen})`);
      grad.addColorStop(1, 'rgba(255,255,255,0)');
      outCtx.globalAlpha = 1;
      outCtx.fillStyle = grad;
      outCtx.fillRect(0, 0, w, h);
    }
    outCtx.restore();
    return;
  }

  // 默认 crossfade：电影感平滑交叉叠化（无中间暗坑）
  const e = easeInOutCubic(u);
  outCtx.globalAlpha = 1;
  outCtx.drawImage(canvasA, 0, 0, w, h);
  outCtx.globalAlpha = e;
  outCtx.drawImage(canvasB, 0, 0, w, h);
  outCtx.restore();
}

export default {
  clamp,
  lerp,
  smoothstep,
  progress,
  mapRange,
  mulberry32,
  hash2d,
  noise2d,
  beat,
  ease,
  linear,
  easeInQuad,
  easeOutQuad,
  easeInOutQuad,
  easeInCubic,
  easeOutCubic,
  easeInOutCubic,
  easeOutQuart,
  easeOutQuint,
  easeInExpo,
  easeOutExpo,
  easeInOutExpo,
  easeOutBack,
  spring,
  createRadialTexture,
  createGlowTexture,
  hexToRgb,
  mixColor,
  resolveTransition,
  renderTransition,
};
