// src/scenes/scene00_manifesto.js — 第0幕：暖烛黄铜浑天星盘与古籍航天蓝图序幕（0.0s–6.0s）
// 对标《黎曼猜想》暖烛科学史诗：满幅暖木桌面+羊皮航天蓝图+旋转黄铜浑天仪+斜射丁达尔暖金光束+浮尘
import { clamp, progress, ease, lerp } from '/src/kit.js';
import {
  PALETTE,
  FONTS,
  easeLuxury,
  easeReveal,
  drawTrackedText,
  drawRoundedRectPath,
} from '/src/studio/palette.js';
import { loadBeatMarkers, getBeatPulse } from '/src/studio/beats.js';

let bgCanvas = null;
let dustMotes = [];

function seededRand(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function buildDeskBackdrop(W, H, isBili = false) {
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d');
  const rng = seededRand(20260501);

  // 1. 满幅暖胡桃木与烛光底色（严禁纯黑，全画幅温暖厚重质感）
  const baseGrad = g.createRadialGradient(W * 0.34, H * 0.24, 60, W * 0.52, H * 0.55, W * 0.85);
  baseGrad.addColorStop(0, '#5B3E28');
  baseGrad.addColorStop(0.32, '#3D2A1D');
  baseGrad.addColorStop(0.68, '#291D16');
  baseGrad.addColorStop(1, '#1E1815');
  g.fillStyle = baseGrad;
  g.fillRect(0, 0, W, H);

  // 细腻木纹斜向刷纹
  g.save();
  g.globalAlpha = 0.14;
  for (let i = 0; i < 160; i++) {
    const y = (i / 160) * H;
    g.strokeStyle = i % 3 === 0 ? '#734F33' : '#17110E';
    g.lineWidth = 1 + rng() * 3.2;
    g.beginPath();
    g.moveTo(0, y + (rng() - 0.5) * 18);
    g.bezierCurveTo(
      W * 0.33, y + (rng() - 0.5) * 28,
      W * 0.66, y + (rng() - 0.5) * 28,
      W, y + (rng() - 0.5) * 18
    );
    g.stroke();
  }
  g.restore();

  // 2. 铺展在桌面的大型古籍羊皮航天蓝图卷轴（微微倾斜，构图饱满）
  g.save();
  g.translate(W * 0.52, H * 0.53);
  g.rotate(-0.045);

  const pw = W * 0.78;
  const ph = H * 0.78;

  // 羊皮卷温暖投影
  g.shadowColor = 'rgba(14, 9, 6, 0.72)';
  g.shadowBlur = 46;
  g.shadowOffsetX = 14;
  g.shadowOffsetY = 20;

  const paperGrad = g.createLinearGradient(-pw * 0.5, -ph * 0.5, pw * 0.5, ph * 0.5);
  paperGrad.addColorStop(0, '#CCB387');
  paperGrad.addColorStop(0.42, '#BE9F70');
  paperGrad.addColorStop(0.78, '#A68558');
  paperGrad.addColorStop(1, '#8C6B42');
  drawRoundedRectPath(g, -pw * 0.5, -ph * 0.5, pw, ph, 8);
  g.fillStyle = paperGrad;
  g.fill();

  g.shadowBlur = 0;
  g.shadowOffsetX = 0;
  g.shadowOffsetY = 0;

  // 羊皮纸内框双细线与四角铜饰
  g.strokeStyle = 'rgba(89, 56, 30, 0.42)';
  g.lineWidth = 2;
  g.strokeRect(-pw * 0.47, -ph * 0.46, pw * 0.94, ph * 0.92);
  g.strokeStyle = 'rgba(89, 56, 30, 0.24)';
  g.lineWidth = 1;
  g.strokeRect(-pw * 0.46, -ph * 0.445, pw * 0.92, ph * 0.89);

  // 羊皮纸纤维颗粒
  for (let i = 0; i < 2400; i++) {
    const px = (rng() - 0.5) * pw * 0.96;
    const py = (rng() - 0.5) * ph * 0.94;
    const rad = 0.6 + rng() * 1.8;
    g.fillStyle = rng() > 0.5 ? 'rgba(255, 248, 232, 0.16)' : 'rgba(92, 60, 32, 0.10)';
    g.fillRect(px, py, rad, rad);
  }

  // 蓝图手绘精密经纬轨道图与古典批注（褐墨线条）
  g.strokeStyle = 'rgba(72, 46, 26, 0.18)';
  g.lineWidth = 1;
  for (let gx = -pw * 0.44; gx <= pw * 0.44; gx += 72) {
    g.beginPath();
    g.moveTo(gx, -ph * 0.43);
    g.lineTo(gx, ph * 0.43);
    g.stroke();
  }
  for (let gy = -ph * 0.42; gy <= ph * 0.42; gy += 72) {
    g.beginPath();
    g.moveTo(-pw * 0.44, gy);
    g.lineTo(pw * 0.44, gy);
    g.stroke();
  }

  // 三轨北斗轨道蓝图椭圆
  g.strokeStyle = 'rgba(59, 35, 20, 0.28)';
  g.lineWidth = 1.4;
  for (const ang of [-0.42, 0.0, 0.42]) {
    g.save();
    g.rotate(ang);
    g.setLineDash([7, 5]);
    g.beginPath();
    g.ellipse(0, 0, pw * 0.34, ph * 0.17, 0, 0, Math.PI * 2);
    g.stroke();
    g.restore();
  }
  g.setLineDash([]);

  // 古典天体测绘边注文字（手稿韵味）
  g.fillStyle = 'rgba(72, 44, 24, 0.46)';
  g.font = `italic 15px ${FONTS.SERIF_EN}`;
  g.textAlign = 'left';
  g.fillText('FIG. I — BDS-3 MEO ORBITAL GEOMETRY (h = 21,528 KM)', -pw * 0.44, -ph * 0.40);
  g.fillText('v_sat = 3.779 KM/S · r / R_E = 4.38 · B1C 1575.42 MHZ', -pw * 0.44, ph * 0.42);
  g.textAlign = 'right';
  g.fillText('BDS-3 CONSTELLATION · DOPPLER ARCHIVE', pw * 0.44, -ph * 0.40);
  g.fillText('RELATIVISTIC SHIFT: +39.48 US/DAY', pw * 0.44, ph * 0.42);

  g.restore();

  // 3. 右下与左下桌面温润黄铜绘尺/羽毛笔剪影意象（丰盈环境道具感）
  g.save();
  g.globalAlpha = 0.32;
  const edgeGlow = g.createRadialGradient(W * 0.14, H * 0.18, 12, W * 0.14, H * 0.18, 420);
  edgeGlow.addColorStop(0, '#FFDF9E');
  edgeGlow.addColorStop(0.4, '#D98A3A');
  edgeGlow.addColorStop(1, 'rgba(30, 24, 21, 0)');
  g.fillStyle = edgeGlow;
  g.fillRect(0, 0, W, H);
  g.restore();

  return c;
}

function drawBrassRing(ctx, cx, cy, rx, ry, rot, thickness, alpha, ticks = 0) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.globalAlpha = alpha;

  // 阴影
  ctx.save();
  ctx.translate(6, 10);
  ctx.strokeStyle = 'rgba(28, 16, 8, 0.34)';
  ctx.lineWidth = thickness + 3;
  ctx.beginPath();
  ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // 金属黄铜高光渐变环
  const grad = ctx.createLinearGradient(-rx, -ry, rx, ry);
  grad.addColorStop(0, '#FFF2C8');
  grad.addColorStop(0.22, '#E4B354');
  grad.addColorStop(0.5, '#8F6024');
  grad.addColorStop(0.76, '#F2C96B');
  grad.addColorStop(1, '#6E4618');

  ctx.strokeStyle = grad;
  ctx.lineWidth = thickness;
  ctx.beginPath();
  ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();

  // 内高光细丝
  ctx.strokeStyle = 'rgba(255, 247, 224, 0.55)';
  ctx.lineWidth = Math.max(1, thickness * 0.22);
  ctx.beginPath();
  ctx.ellipse(0, 0, Math.max(2, rx - thickness * 0.3), Math.max(2, ry - thickness * 0.3), 0, 0, Math.PI * 2);
  ctx.stroke();

  if (ticks > 0) {
    ctx.strokeStyle = 'rgba(62, 36, 14, 0.65)';
    ctx.lineWidth = 1.2;
    for (let i = 0; i < ticks; i++) {
      const a = (i / ticks) * Math.PI * 2;
      const major = i % 6 === 0;
      const rIn = major ? 0.93 : 0.965;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * rx * rIn, Math.sin(a) * ry * rIn);
      ctx.lineTo(Math.cos(a) * rx * 1.01, Math.sin(a) * ry * 1.01);
      ctx.stroke();
    }
  }
  ctx.restore();
}

export async function setup({ width, height, edition }) {
  await loadBeatMarkers();
  bgCanvas = buildDeskBackdrop(width, height, edition === 'bilibili');
  const rng = seededRand(20260999);
  dustMotes = [];
  for (let i = 0; i < 110; i++) {
    dustMotes.push({
      x: rng() * width,
      y: rng() * height,
      r: 1.4 + rng() * 4.2,
      vx: 12 + rng() * 22,
      vy: 6 + rng() * 14,
      phase: rng() * Math.PI * 2,
      alpha: 0.25 + rng() * 0.55,
      bokeh: rng() > 0.72,
    });
  }
}

export function renderAt(ctx, local) {
  const { ctx2d: g, width: W, height: H } = ctx;
  const t = Math.max(0, local);
  const cx = W * 0.5;
  const cy = H * 0.47;

  // 1. 满幅暖木古籍羊皮卷桌面（微微缓慢推镜，呼吸感强，t=0即饱满明亮无死黑）
  const zoom = 1.0 + 0.032 * easeLuxury(clamp(t / 6.0));
  g.save();
  g.translate(W * 0.5, H * 0.5);
  g.scale(zoom, zoom);
  g.translate(-W * 0.5, -H * 0.5);
  g.drawImage(bgCanvas, 0, 0, W, H);
  g.restore();

  // 2. 羊皮卷中央荡漾的多普勒鎏金波前纹路（动态呼应物理内核）
  const waveReveal = easeReveal(progress(t, 0.0, 2.2));
  g.save();
  for (let i = 0; i < 8; i++) {
    const phase = ((t * 0.42 + i / 8) % 1);
    const r = 46 + phase * 370;
    const shiftX = (1 - phase) * 58; // 模拟波源前移导致右侧波前压缩、左侧拉伸
    const a = (1 - phase) * 0.46 * waveReveal;
    const isFront = i % 2 === 0;
    g.strokeStyle = isFront
      ? `rgba(15, 61, 122, ${a})`
      : `rgba(180, 96, 28, ${a})`;
    g.lineWidth = 2.4 - phase * 1.1;
    g.beginPath();
    g.arc(cx - 26 + shiftX, cy, r, 0, Math.PI * 2);
    g.stroke();
  }
  g.restore();

  // 3. 精密旋转黄铜浑天星盘（四层倾斜金属环 + 经纬星针 + 北斗轨道金珠）
  const astroScale = lerp(0.92, 1.0, easeLuxury(progress(t, 0, 2.4)));
  g.save();
  g.translate(cx, cy);
  g.scale(astroScale, astroScale);
  g.translate(-cx, -cy);

  const spin = t * 0.16;
  drawBrassRing(g, cx, cy, 375, 375, spin * 0.25, 11, 0.92, 72);
  drawBrassRing(g, cx, cy, 336, 336, -spin * 0.35, 4.5, 0.78, 36);
  drawBrassRing(g, cx, cy, 355, 152, 0.38 + Math.sin(t * 0.35) * 0.06, 7.5, 0.88, 24);
  drawBrassRing(g, cx, cy, 355, 152, -0.58 - Math.cos(t * 0.30) * 0.05, 6.5, 0.82, 0);
  drawBrassRing(g, cx, cy, 224, 224, spin * 0.5, 3.5, 0.72, 24);

  // 星盘十字鎏金游标与两颗金色北斗星珠
  g.strokeStyle = 'rgba(138, 92, 42, 0.52)';
  g.lineWidth = 1.4;
  g.beginPath();
  g.moveTo(cx - 415, cy); g.lineTo(cx + 415, cy);
  g.moveTo(cx, cy - 395); g.lineTo(cx, cy + 395);
  g.stroke();

  const orbAngle = -0.7 + t * 0.55;
  const satX = cx + Math.cos(orbAngle) * 355;
  const satY = cy + Math.sin(orbAngle) * 152;
  g.save();
  g.translate(cx, cy);
  g.rotate(0.38);
  const bx = Math.cos(orbAngle) * 355;
  const by = Math.sin(orbAngle) * 152;
  const orbGlow = g.createRadialGradient(bx, by, 2, bx, by, 28);
  orbGlow.addColorStop(0, '#FFFDF5');
  orbGlow.addColorStop(0.35, '#FFBE3E');
  orbGlow.addColorStop(1, 'rgba(255, 190, 62, 0)');
  g.fillStyle = orbGlow;
  g.beginPath();
  g.arc(bx, by, 28, 0, Math.PI * 2);
  g.fill();
  g.restore();
  void satX;
  void satY;
  g.restore();

  // 4. 左上方暖烛与斜射丁达尔暖金体积光束（#F5E4C3，叠加音乐节拍微妙光晕呼吸）
  g.save();
  g.globalCompositeOperation = 'screen';
  const beatP = getBeatPulse(t, 0.28);
  const flicker = 0.92 + 0.06 * Math.sin(t * 7.3) * Math.cos(t * 3.1) + beatP * 0.14;

  // 三束斜射丁达尔体积光柱
  const beams = [
    { x0: -120, y0: -60, x1: 1220, y1: 1120, w: 320, a: 0.24 },
    { x0: 140, y0: -120, x1: 1620, y1: 1080, w: 260, a: 0.18 },
    { x0: -200, y0: 160, x1: 980, y1: 1180, w: 240, a: 0.16 },
  ];
  for (const b of beams) {
    const grad = g.createLinearGradient(b.x0, b.y0, b.x1, b.y1);
    grad.addColorStop(0, `rgba(255, 232, 184, ${b.a * flicker})`);
    grad.addColorStop(0.55, `rgba(245, 228, 195, ${b.a * 0.55 * flicker})`);
    grad.addColorStop(1, 'rgba(245, 228, 195, 0)');
    g.strokeStyle = grad;
    g.lineWidth = b.w;
    g.beginPath();
    g.moveTo(b.x0, b.y0);
    g.lineTo(b.x1, b.y1);
    g.stroke();
  }

  // 左上角烛火暖芒光晕
  const candle = g.createRadialGradient(W * 0.11, H * 0.15, 10, W * 0.11, H * 0.15, 480);
  candle.addColorStop(0, `rgba(255, 246, 214, ${0.58 * flicker})`);
  candle.addColorStop(0.28, `rgba(255, 190, 62, ${0.28 * flicker})`);
  candle.addColorStop(1, 'rgba(255, 190, 62, 0)');
  g.fillStyle = candle;
  g.fillRect(0, 0, W, H);

  // 漂浮丁达尔金尘与景深散景光斑
  for (const m of dustMotes) {
    const mx = (m.x + m.vx * t) % (W + 60) - 30;
    const my = (m.y + m.vy * t + Math.sin(t * 1.4 + m.phase) * 14) % (H + 60) - 30;
    const pulse = 0.65 + 0.35 * Math.sin(t * 2.4 + m.phase);
    const rad = m.bokeh ? m.r * 3.4 : m.r;
    const mg = g.createRadialGradient(mx, my, 0, mx, my, rad);
    mg.addColorStop(0, `rgba(255, 244, 212, ${m.alpha * pulse})`);
    mg.addColorStop(0.5, `rgba(245, 200, 110, ${m.alpha * 0.45 * pulse})`);
    mg.addColorStop(1, 'rgba(245, 200, 110, 0)');
    g.fillStyle = mg;
    g.beginPath();
    g.arc(mx, my, rad, 0, Math.PI * 2);
    g.fill();
  }
  g.restore();

  // 5. 中央高定博物馆级鎏金标题铭牌（清晰厚重，居中浮现，绝不遮挡底部字幕）
  const titleIn = easeLuxury(progress(t, 0.25, 1.45));
  const subIn = easeLuxury(progress(t, 0.85, 1.35));
  const titleY = cy - 12 + (1 - titleIn) * 18;

  g.save();
  // 温和暗胡桃木磨砂衬光，让金色主标题在明亮羊皮卷上极度锐利高级
  const plaqueW = 920;
  const plaqueH = 228;
  const px = cx - plaqueW * 0.5;
  const py = titleY - 108;

  g.globalAlpha = titleIn;
  g.shadowColor = 'rgba(24, 14, 8, 0.46)';
  g.shadowBlur = 36;
  g.shadowOffsetY = 10;
  drawRoundedRectPath(g, px, py, plaqueW, plaqueH, 14);
  const pFill = g.createLinearGradient(px, py, px, py + plaqueH);
  pFill.addColorStop(0, 'rgba(34, 24, 19, 0.78)');
  pFill.addColorStop(1, 'rgba(24, 18, 15, 0.84)');
  g.fillStyle = pFill;
  g.fill();
  g.shadowBlur = 0;
  g.shadowOffsetY = 0;

  // 双层鎏金细线装裱
  g.strokeStyle = 'rgba(245, 228, 195, 0.56)';
  g.lineWidth = 1.4;
  g.stroke();
  drawRoundedRectPath(g, px + 7, py + 7, plaqueW - 14, plaqueH - 14, 10);
  g.strokeStyle = 'rgba(228, 179, 84, 0.34)';
  g.lineWidth = 1;
  g.stroke();

  // 顶部英文小眉标
  g.font = `600 14px ${FONTS.SERIF_EN}`;
  g.fillStyle = PALETTE.THEOREM_GOLD;
  g.textBaseline = 'middle';
  drawTrackedText(g, 'STARDUST RULER · PROCEDURAL PHYSICS CINEMA', cx, py + 34, 4.0, 'center');

  // 主标题《多普勒效应 · 北斗三号》
  const tGrad = g.createLinearGradient(cx - 340, titleY - 30, cx + 340, titleY + 30);
  tGrad.addColorStop(0, '#FFF8E8');
  tGrad.addColorStop(0.5, '#F5DC9B');
  tGrad.addColorStop(1, '#FFF3D4');
  g.font = `700 64px ${FONTS.SERIF_ZH}`;
  g.fillStyle = tGrad;
  g.shadowColor = 'rgba(12, 8, 5, 0.75)';
  g.shadowBlur = 16;
  g.shadowOffsetY = 4;
  drawTrackedText(g, '多普勒效应 · 北斗三号', cx, titleY - 4, lerp(16, 8, titleIn), 'center');
  g.shadowBlur = 0;
  g.shadowOffsetY = 0;

  // 中央鎏金饰线与菱形
  const ruleW = 240 * subIn;
  g.strokeStyle = 'rgba(228, 179, 84, 0.72)';
  g.lineWidth = 1.2;
  g.beginPath();
  g.moveTo(cx - ruleW, titleY + 46);
  g.lineTo(cx - 12, titleY + 46);
  g.moveTo(cx + 12, titleY + 46);
  g.lineTo(cx + ruleW, titleY + 46);
  g.stroke();

  if (subIn > 0.05) {
    g.fillStyle = PALETTE.THEOREM_GOLD;
    g.beginPath();
    g.moveTo(cx, titleY + 41);
    g.lineTo(cx + 5, titleY + 46);
    g.lineTo(cx, titleY + 51);
    g.lineTo(cx - 5, titleY + 46);
    g.closePath();
    g.fill();
  }

  // 副标题
  g.globalAlpha = subIn;
  g.font = `500 20px ${FONTS.SANS_ZH}`;
  g.fillStyle = '#F5E9D6';
  drawTrackedText(
    g,
    '星尘标尺：两万公里高空的厘米级物理奇迹',
    cx,
    titleY + 80,
    2.2,
    'center'
  );
  g.restore();
}
