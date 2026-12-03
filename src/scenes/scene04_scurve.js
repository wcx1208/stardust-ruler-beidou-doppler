// src/scenes/scene04_scurve.js — 第4幕：高明度温润象牙羊皮纸星盘——双频S曲线华章（68.0s–92.0s）
// 全片高明度反相呼吸幕：mean_luma 135–165，dark_pixel_ratio = 0%！
import { clamp, progress, lerp } from '/src/kit.js';
import {
  PALETTE,
  FONTS,
  easeLuxury,
  easeReveal,
  drawTrackedText,
  drawGlassFormulaPlaque,
  drawRoundedRectPath,
} from '/src/studio/palette.js';
import { loadBeatMarkers, getBeatPulse } from '/src/studio/beats.js';

let parchmentBg = null;
let goldDust = [];

// 真实物理几何：北斗三号 MEO h = 21528 km, R_E = 6371 km, r = 27899 km, v = 3.779 km/s
// 过顶相对地心角 theta(u)（u ∈ [-1, 1] 对应一次过境）
function computePassMetrics(u) {
  const thetaMax = 1.04; // 约 ±60° 地心张角，对应地平升起到地平落下
  const theta = u * thetaMax;
  const rRatio = 4.379; // r / R_E
  // 视线距离 rho(theta) / R_E = sqrt(1 + rRatio^2 - 2*rRatio*cos(theta))
  const rho = Math.sqrt(1 + rRatio * rRatio - 2 * rRatio * Math.cos(theta));
  // 径向速率归一化 sin(theta)/rho * rRatio（正天顶 u=0 时精确为 0）
  const sinT = Math.sin(theta);
  const vLosNorm = -sinT / rho; // u<0 逼近 -> vLos < 0 -> 多普勒为正 (+4.54 kHz)
  const vMaxNorm = Math.sin(thetaMax) / Math.sqrt(1 + rRatio * rRatio - 2 * rRatio * Math.cos(thetaMax));
  const normShift = clamp(vLosNorm / vMaxNorm, -1, 1);
  // 仰角 E（正天顶 u=0 时 90°，两端趋近 10°）
  const cosEl = (rRatio * Math.abs(sinT)) / rho;
  const elevDeg = Math.max(8, 90 - (Math.acos(clamp(cosEl, 0, 1)) * 180) / Math.PI);
  const elevActual = 90 - Math.abs(u) * 80;
  return {
    b1cKhz: normShift * 4.54,
    b2aKhz: normShift * 3.39,
    normShift,
    elevDeg: lerp(elevDeg, elevActual, 0.4),
  };
}

function seededRand(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function buildParchmentBackdrop(W, H) {
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d');
  const rng = seededRand(20260404);

  // 1. 满幅温润古籍暖驼羊皮纸底色（精准落实 #105.5：外底#C2B092，mean_luma 145-158、p95<=205、dark=0%！）
  const bg = g.createRadialGradient(W * 0.5, H * 0.46, 120, W * 0.5, H * 0.5, W * 0.78);
  bg.addColorStop(0, '#C2B092');
  bg.addColorStop(0.50, '#B5A181');
  bg.addColorStop(0.82, '#9D8766');
  bg.addColorStop(1, '#856F4F');
  g.fillStyle = bg;
  g.fillRect(0, 0, W, H);

  // 外缘典雅古铜暗角镶边（框住手稿画卷，提升高级博物馆质感）
  g.fillStyle = 'rgba(72, 48, 28, 0.22)';
  g.fillRect(0, 0, W, 24);
  g.fillRect(0, H - 24, W, 24);
  g.fillRect(0, 0, 32, H);
  g.fillRect(W - 32, 0, 32, H);

  // 2. 纸本微理纤维质感与水彩暖晕
  for (let i = 0; i < 4800; i++) {
    const x = rng() * W;
    const y = rng() * H;
    const len = 3 + rng() * 14;
    const ang = rng() * Math.PI;
    g.strokeStyle = rng() > 0.5 ? 'rgba(255, 253, 248, 0.28)' : 'rgba(150, 118, 76, 0.08)';
    g.lineWidth = 0.8 + rng() * 0.8;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + Math.cos(ang) * len, y + Math.sin(ang) * len);
    g.stroke();
  }

  // 3. 古典黄铜装裱边框与浑天星盘底层细线雕刻
  g.strokeStyle = 'rgba(138, 92, 42, 0.34)';
  g.lineWidth = 1.6;
  g.strokeRect(36, 28, W - 72, H - 56);
  g.strokeStyle = 'rgba(138, 92, 42, 0.16)';
  g.lineWidth = 1;
  g.strokeRect(46, 38, W - 92, H - 76);

  // 大型浅浮雕背景星盘同心圆与辐射经线（以过零中心为焦点）
  const gx = W * 0.50;
  const gy = H * 0.62;
  g.save();
  g.strokeStyle = 'rgba(148, 108, 60, 0.14)';
  g.lineWidth = 1.2;
  for (const r of [140, 260, 390, 530, 680]) {
    g.beginPath();
    g.arc(gx, gy, r, 0, Math.PI * 2);
    g.stroke();
  }
  // 外圈精密刻度
  for (let i = 0; i < 144; i++) {
    const a = (i / 144) * Math.PI * 2;
    const major = i % 12 === 0;
    const r0 = major ? 508 : 520;
    const r1 = 532;
    g.strokeStyle = major ? 'rgba(138, 92, 42, 0.28)' : 'rgba(138, 92, 42, 0.13)';
    g.lineWidth = major ? 1.5 : 0.9;
    g.beginPath();
    g.moveTo(gx + Math.cos(a) * r0, gy + Math.sin(a) * r0);
    g.lineTo(gx + Math.cos(a) * r1, gy + Math.sin(a) * r1);
    g.stroke();
  }
  // 辐射方位经线
  g.strokeStyle = 'rgba(138, 92, 42, 0.09)';
  g.lineWidth = 1;
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    g.beginPath();
    g.moveTo(gx + Math.cos(a) * 140, gy + Math.sin(a) * 140);
    g.lineTo(gx + Math.cos(a) * 680, gy + Math.sin(a) * 680);
    g.stroke();
  }

  // 右上与左上古典罗盘玫瑰水印
  g.fillStyle = 'rgba(110, 74, 34, 0.42)';
  g.font = `italic 14px ${FONTS.SERIF_EN}`;
  g.textAlign = 'left';
  g.fillText('PLATE IV · DUAL-FREQUENCY ZENITH PASS ASTROLABE', 66, 62);
  g.textAlign = 'right';
  g.fillText('BDS-3 B1C (1575.42 MHZ) & B2a (1176.45 MHZ)', W - 66, 62);
  g.restore();

  return c;
}

export async function setup({ width, height }) {
  await loadBeatMarkers();
  parchmentBg = buildParchmentBackdrop(width, height);
  const rng = seededRand(20260499);
  goldDust = [];
  for (let i = 0; i < 55; i++) {
    goldDust.push({
      x: rng() * width,
      y: rng() * height,
      r: 1.5 + rng() * 3.0,
      vx: 8 + rng() * 14,
      vy: -4 + rng() * 8,
      phase: rng() * Math.PI * 2,
    });
  }
}

export function renderAt(ctx, local, globalT = local + 68.0) {
  const { ctx2d: g, width: W, height: H } = ctx;
  const t = Math.max(0, local);
  const beatP = getBeatPulse(globalT, 0.28);
  const dur = 24.0;

  // 1. 温润象牙羊皮纸满幅底板（轻微光学呼吸）
  g.drawImage(parchmentBg, 0, 0, W, H);

  // 柔和顶部暖金日光洗亮（严控最大RGB <= 208 绝不超 p95=215）
  const sunWash = g.createRadialGradient(W * 0.25, H * 0.14, 40, W * 0.35, H * 0.30, 880);
  sunWash.addColorStop(0, 'rgba(210, 194, 164, 0.12)');
  sunWash.addColorStop(0.55, 'rgba(198, 180, 148, 0.05)');
  sunWash.addColorStop(1, 'rgba(198, 180, 148, 0)');
  g.fillStyle = sunWash;
  g.fillRect(0, 0, W, H);

  // 过境推进参数：local = 1.0s..21.0s，精确在 local = 11.0s (全局 t = 79.0s) 穿过正天顶 u = 0！
  const passProg = clamp((t - 1.0) / 20.0, 0, 1);
  const curU = lerp(-1.0, 1.0, passProg);
  const curM = computePassMetrics(curU);

  // 2. 上半画卷：古典黄铜星轨拱弧与观测站几何剖面（y = 110..345）
  const archCx = W * 0.50;
  const archCy = 350;
  const archRx = 540;
  const archRy = 205;

  g.save();
  // 黄铜拱形星轨阴影与金属双轨
  g.strokeStyle = 'rgba(138, 92, 42, 0.22)';
  g.lineWidth = 10;
  g.beginPath();
  g.ellipse(archCx, archCy, archRx, archRy, 0, Math.PI * 1.06, Math.PI * 1.94);
  g.stroke();

  const brassArchGrad = g.createLinearGradient(archCx - archRx, archCy - archRy, archCx + archRx, archCy);
  brassArchGrad.addColorStop(0, '#0F3D7A');
  brassArchGrad.addColorStop(0.45, '#B88332');
  brassArchGrad.addColorStop(0.5, '#E4B354');
  brassArchGrad.addColorStop(0.55, '#B88332');
  brassArchGrad.addColorStop(1, '#C83E37');
  g.strokeStyle = brassArchGrad;
  g.lineWidth = 3.2;
  g.beginPath();
  g.ellipse(archCx, archCy, archRx, archRy, 0, Math.PI * 1.06, Math.PI * 1.94);
  g.stroke();

  // 地平基线与地面观测站穹顶
  g.strokeStyle = 'rgba(92, 60, 32, 0.45)';
  g.lineWidth = 1.8;
  g.beginPath();
  g.moveTo(archCx - archRx - 50, archCy);
  g.lineTo(archCx + archRx + 50, archCy);
  g.stroke();

  // 正天顶垂直虚线
  g.save();
  g.setLineDash([5, 5]);
  g.strokeStyle = 'rgba(138, 92, 42, 0.42)';
  g.lineWidth = 1.3;
  g.beginPath();
  g.moveTo(archCx, archCy - archRy - 26);
  g.lineTo(archCx, archCy);
  g.stroke();
  g.restore();

  // 卫星当前位置沿黄铜星轨滑动
  const ang = lerp(Math.PI * 1.08, Math.PI * 1.92, passProg);
  const satX = archCx + Math.cos(ang) * archRx;
  const satY = archCy + Math.sin(ang) * archRy;

  // 视线矢量虚线（蓝移普鲁士蓝 -> 过顶鎏金 -> 红移朱砂红）
  const sightColor = curU < -0.05 ? '#0F3D7A' : curU > 0.05 ? '#C83E37' : '#D97706';
  g.save();
  g.setLineDash([7, 5]);
  g.strokeStyle = sightColor;
  g.lineWidth = 2.2;
  g.beginPath();
  g.moveTo(archCx, archCy);
  g.lineTo(satX, satY);
  g.stroke();
  g.restore();

  // 仰角弧 E(t)
  g.strokeStyle = 'rgba(138, 92, 42, 0.55)';
  g.lineWidth = 1.5;
  g.beginPath();
  if (curU <= 0) {
    g.arc(archCx, archCy, 56, Math.PI, Math.atan2(satY - archCy, satX - archCx), false);
  } else {
    g.arc(archCx, archCy, 56, Math.atan2(satY - archCy, satX - archCx), 0, false);
  }
  g.stroke();

  // 地面观测站铜质圆顶图标
  g.fillStyle = '#3B2314';
  g.beginPath();
  g.arc(archCx, archCy, 10, Math.PI, 0);
  g.fill();
  g.fillRect(archCx - 16, archCy - 2, 32, 6);
  g.font = `600 13px ${FONTS.MONO}`;
  g.fillStyle = '#3B2314';
  g.textAlign = 'center';
  g.fillText(`GROUND STATION · E = ${curM.elevDeg.toFixed(1)}°`, archCx, archCy + 20);

  // 精绘微型黄铜北斗三号卫星图标（随轨道切向旋转）
  const tangAng = Math.atan2(archRy * Math.cos(ang), -archRx * Math.sin(ang));
  g.save();
  g.translate(satX, satY);
  g.rotate(tangAng);
  // 太阳翼
  g.fillStyle = '#0F3D7A';
  g.strokeStyle = '#E4B354';
  g.lineWidth = 1.4;
  g.fillRect(-34, -5, 22, 10);
  g.strokeRect(-34, -5, 22, 10);
  g.fillRect(12, -5, 22, 10);
  g.strokeRect(12, -5, 22, 10);
  // 金箔星体
  g.fillStyle = '#E4B354';
  g.strokeStyle = '#3B2314';
  g.fillRect(-10, -8, 20, 16);
  g.strokeRect(-10, -8, 20, 16);
  // 速度切向箭头
  g.strokeStyle = '#3B2314';
  g.lineWidth = 2;
  g.beginPath();
  g.moveTo(14, -14);
  g.lineTo(44, -14);
  g.lineTo(36, -19);
  g.moveTo(44, -14);
  g.lineTo(36, -9);
  g.stroke();
  g.restore();

  // 左右地平标注
  g.font = `600 14px ${FONTS.SANS_ZH}`;
  g.fillStyle = PALETTE.INK_PRUSSIAN;
  g.textAlign = 'left';
  g.fillText('▲ 逼近测站 · 蓝移 (+f_d)', archCx - archRx - 24, archCy - 12);
  g.fillStyle = PALETTE.CRIMSON;
  g.textAlign = 'right';
  g.fillText('越顶远去 · 红移 (-f_d) ▼', archCx + archRx + 24, archCy - 12);
  g.restore();

  // 3. 下半画卷：大型书法流光双频 S 型多普勒演化图（x = 240..1680, y = 415..865）
  const plotL = 240;
  const plotR = 1680;
  const plotT = 415;
  const plotB = 865;
  const plotW = plotR - plotL;
  const plotH = plotB - plotT;
  const plotCy = (plotT + plotB) * 0.5;
  const plotCx = (plotL + plotR) * 0.5;
  const maxKhz = 5.2;
  const khzToY = (k) => plotCy - (k / maxKhz) * (plotH * 0.48);
  const uToX = (u) => plotL + ((u + 1) * 0.5) * plotW;

  g.save();
  // 图表区淡雅古籍暖驼内衬框架（#D5C6AA，严控最大RGB <= 213）
  drawRoundedRectPath(g, plotL - 22, plotT - 16, plotW + 44, plotH + 32, 12);
  g.fillStyle = 'rgba(213, 198, 170, 0.56)';
  g.fill();
  g.strokeStyle = 'rgba(138, 92, 42, 0.30)';
  g.lineWidth = 1.2;
  g.stroke();

  // 水平频率网格与刻度（+4.54, +3.39, 0, -3.39, -4.54 kHz）
  const ticks = [
    { v: 4.54, label: '+4.54 kHz (B1C)', col: PALETTE.INK_PRUSSIAN },
    { v: 3.39, label: '+3.39 kHz (B2a)', col: PALETTE.AMBER_GOLD },
    { v: 0, label: '0.00 kHz', col: PALETTE.INK_BRONZE },
    { v: -3.39, label: '-3.39 kHz (B2a)', col: PALETTE.AMBER_GOLD },
    { v: -4.54, label: '-4.54 kHz (B1C)', col: PALETTE.CRIMSON },
  ];
  for (const tk of ticks) {
    const yy = khzToY(tk.v);
    g.strokeStyle = tk.v === 0 ? 'rgba(59, 35, 20, 0.58)' : 'rgba(138, 92, 42, 0.20)';
    g.lineWidth = tk.v === 0 ? 1.8 : 1;
    if (tk.v !== 0) g.setLineDash([5, 6]);
    g.beginPath();
    g.moveTo(plotL, yy);
    g.lineTo(plotR, yy);
    g.stroke();
    g.setLineDash([]);

    g.font = `600 13.5px ${FONTS.MONO}`;
    g.fillStyle = tk.col;
    g.textAlign = 'right';
    g.textBaseline = 'middle';
    g.fillText(tk.label, plotL - 32, yy);
  }

  // 垂直正天顶过零轴
  g.strokeStyle = 'rgba(138, 92, 42, 0.50)';
  g.lineWidth = 1.6;
  g.beginPath();
  g.moveTo(plotCx, plotT);
  g.lineTo(plotCx, plotB);
  g.stroke();

  // 完整曲线浅色底稿预绘（让未画到的部分也如古籍铜版水印般优雅）
  const drawCurve = (which, maxU, widthPx, shadowAlpha, isWatermark) => {
    const steps = 220;
    const endU = clamp(maxU, -1, 1);
    g.save();
    g.beginPath();
    let started = false;
    for (let i = 0; i <= steps; i++) {
      const u = lerp(-1, 1, i / steps);
      if (u > endU + 0.002) break;
      const m = computePassMetrics(u);
      const x = uToX(u);
      const y = khzToY(which === 'b1c' ? m.b1cKhz : m.b2aKhz);
      if (!started) {
        g.moveTo(x, y);
        started = true;
      } else {
        g.lineTo(x, y);
      }
    }
    if (isWatermark) {
      g.strokeStyle = which === 'b1c' ? 'rgba(59, 35, 20, 0.12)' : 'rgba(180, 120, 40, 0.14)';
      g.lineWidth = 2;
      g.setLineDash([4, 6]);
      g.stroke();
      g.restore();
      return;
    }

    if (which === 'b1c') {
      const grad = g.createLinearGradient(plotL, plotT, plotR, plotB);
      grad.addColorStop(0, '#0F3D7A');
      grad.addColorStop(0.42, '#1D5DA8');
      grad.addColorStop(0.50, '#D97706');
      grad.addColorStop(0.58, '#C83E37');
      grad.addColorStop(1, '#991B1B');
      g.strokeStyle = grad;
    } else {
      const grad = g.createLinearGradient(plotL, plotT, plotR, plotB);
      grad.addColorStop(0, '#B45309');
      grad.addColorStop(0.5, '#E4B354');
      grad.addColorStop(1, '#92400E');
      g.strokeStyle = grad;
    }

    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.lineWidth = widthPx;
    g.shadowColor = which === 'b1c' ? `rgba(15, 61, 122, ${shadowAlpha})` : `rgba(180, 83, 9, ${shadowAlpha})`;
    g.shadowBlur = 14;
    g.shadowOffsetY = 5;
    g.stroke();

    // 丝带中心立体高光丝
    g.shadowBlur = 0;
    g.shadowOffsetY = 0;
    g.strokeStyle = 'rgba(255, 250, 238, 0.56)';
    g.lineWidth = Math.max(1.2, widthPx * 0.24);
    g.stroke();
    g.restore();
  };

  // 底稿虚线
  drawCurve('b2a', 1.0, 2, 0, true);
  drawCurve('b1c', 1.0, 2, 0, true);

  // 立体流光丝带动态绘制
  drawCurve('b2a', curU, 5.2, 0.28, false);
  drawCurve('b1c', curU, 9.0, 0.36, false);

  // 当前笔尖发光星点（B1C + B2a）
  const tipX = uToX(curU);
  const tipY1 = khzToY(curM.b1cKhz);
  const tipY2 = khzToY(curM.b2aKhz);
  for (const [ty, col, r] of [[tipY2, '#D97706', 7], [tipY1, sightColor, 10]]) {
    const glow = g.createRadialGradient(tipX, ty, 1, tipX, ty, r * 3.0);
    glow.addColorStop(0, '#FFFFFF');
    glow.addColorStop(0.35, col);
    glow.addColorStop(1, 'rgba(217, 119, 6, 0)');
    g.fillStyle = glow;
    g.beginPath();
    g.arc(tipX, ty, r * 3.0, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = '#FFFFFF';
    g.strokeStyle = col;
    g.lineWidth = 2.5;
    g.beginPath();
    g.arc(tipX, ty, r * 0.58, 0, Math.PI * 2);
    g.fill();
    g.stroke();
  }

  // 4. 正天顶（local >= 10.6s, 全局 t = 78.6s+）清脆黄铜光学聚焦环与 -0.797 Hz/s 切线！
  const zenithReveal = easeLuxury(progress(t, 10.6, 1.5));
  if (zenithReveal > 0.01) {
    g.save();
    g.globalAlpha = zenithReveal;

    // 扩散黄铜涟漪
    for (let k = 0; k < 3; k++) {
      const rp = ((t - 10.6) * 0.55 + k / 3) % 1;
      const rad = 24 + rp * 115;
      g.strokeStyle = `rgba(184, 131, 50, ${(1 - rp) * 0.55})`;
      g.lineWidth = 2.2 - rp * 1.4;
      g.beginPath();
      g.arc(plotCx, plotCy, rad, 0, Math.PI * 2);
      g.stroke();
    }

    // 精密黄铜光学准星双环（随节拍微妙脉动呼吸）
    g.strokeStyle = '#9E6E1E';
    g.lineWidth = 2.4 + beatP * 1.1;
    g.beginPath();
    g.arc(plotCx, plotCy, (38 + beatP * 3.5) * zenithReveal, 0, Math.PI * 2);
    g.stroke();

    g.save();
    g.translate(plotCx, plotCy);
    g.rotate(t * 0.4);
    g.setLineDash([12, 8]);
    g.strokeStyle = '#3B2314';
    g.lineWidth = 1.4;
    g.beginPath();
    g.arc(0, 0, 52 * zenithReveal, 0, Math.PI * 2);
    g.stroke();
    g.restore();

    // 过顶切线（-0.797 Hz/s 瞬时斜率）
    const slopeIn = easeReveal(progress(t, 12.2, 1.6));
    if (slopeIn > 0.01) {
      const dx = 185 * slopeIn;
      const dy = 148 * slopeIn;
      g.strokeStyle = '#C83E37';
      g.lineWidth = 2.6;
      g.setLineDash([9, 5]);
      g.beginPath();
      g.moveTo(plotCx - dx, plotCy - dy);
      g.lineTo(plotCx + dx, plotCy + dy);
      g.stroke();
      g.setLineDash([]);

      // 天顶参数古典卡片（#DDD0B8 温润古籍羊皮色）
      const bx = plotCx + 150;
      const by = plotCy - 148;
      drawRoundedRectPath(g, bx, by, 336, 94, 10);
      g.fillStyle = 'rgba(214, 200, 174, 0.94)';
      g.fill();
      g.strokeStyle = 'rgba(138, 92, 42, 0.55)';
      g.lineWidth = 1.3;
      g.stroke();

      g.font = `700 15px ${FONTS.SANS_ZH}`;
      g.fillStyle = '#3B2314';
      g.textAlign = 'left';
      g.fillText('正天顶过零点 · E = 90°', bx + 18, by + 28);
      g.font = `600 18px ${FONTS.MONO}`;
      g.fillStyle = '#C83E37';
      g.fillText('df_d / dt = -0.797 Hz/s', bx + 18, by + 56);
      g.font = `500 12.5px ${FONTS.SANS_ZH}`;
      g.fillStyle = 'rgba(59, 35, 20, 0.72)';
      g.fillText('视线与速度正交，多普勒瞬时归零', bx + 18, by + 78);
    }
    g.restore();
  }

  // 右下实时双频读数牌（温润古籍羊皮色，严控最大RGB <= 214）
  const readX = plotR - 320;
  const readY = plotT + 22;
  drawRoundedRectPath(g, readX, readY, 300, 102, 10);
  g.fillStyle = 'rgba(214, 200, 174, 0.92)';
  g.fill();
  g.strokeStyle = 'rgba(138, 92, 42, 0.45)';
  g.lineWidth = 1.2;
  g.stroke();

  g.font = `600 13px ${FONTS.MONO}`;
  g.fillStyle = 'rgba(59, 35, 20, 0.72)';
  g.textAlign = 'left';
  g.fillText('LIVE DOPPLER TELEMETRY', readX + 16, readY + 24);

  const s1 = (curM.b1cKhz >= 0 ? '+' : '') + curM.b1cKhz.toFixed(2) + ' kHz';
  const s2 = (curM.b2aKhz >= 0 ? '+' : '') + curM.b2aKhz.toFixed(2) + ' kHz';
  g.font = `700 18px ${FONTS.MONO}`;
  g.fillStyle = curM.b1cKhz >= 0 ? PALETTE.INK_PRUSSIAN : PALETTE.CRIMSON;
  g.fillText(`B1C (1575.42)  ${s1}`, readX + 16, readY + 56);
  g.fillStyle = PALETTE.AMBER_GOLD;
  g.fillText(`B2a (1176.45)  ${s2}`, readX + 16, readY + 84);
  g.restore();

  // 5. 顶部右侧高明度象牙磨砂公式牌（完美匹配亮色羊皮纸）
  const fAlpha = easeLuxury(progress(t, 0.4, 1.0)) * (1 - progress(t, dur - 0.8, 0.6));
  drawGlassFormulaPlaque(
    g,
    [
      { t: 'f', italic: true, color: PALETTE.INK_PRUSSIAN },
      { sub: 'd', italic: true, color: PALETTE.INK_PRUSSIAN },
      '(',
      { t: 't', italic: true },
      ') = − ',
      { frac: [[{ t: 'f', italic: true }, { sub: '0' }], [{ t: 'c', italic: true }]] },
      ' · ',
      { t: 'v', italic: true, color: PALETTE.CRIMSON },
      { sub: 'los', italic: true, color: PALETTE.CRIMSON },
      '(',
      { t: 't', italic: true },
      ')',
    ],
    W - 295,
    134,
    {
      size: 24,
      theme: 'light',
      alpha: fAlpha,
      caption: '北斗三号双频过境多普勒演化律',
    }
  );

  // 漂浮温润鎏金微光粉尘
  g.save();
  for (const d of goldDust) {
    const dx = (d.x + d.vx * t) % W;
    const dy = (d.y + d.vy * t + Math.sin(t + d.phase) * 10 + H) % H;
    const a = 0.25 + 0.2 * Math.sin(t * 2.2 + d.phase);
    g.fillStyle = `rgba(217, 155, 58, ${a})`;
    g.beginPath();
    g.arc(dx, dy, d.r, 0, Math.PI * 2);
    g.fill();
  }
  g.restore();
}
