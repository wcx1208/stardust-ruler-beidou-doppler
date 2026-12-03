// src/studio/overlays.js — 全片统一博物馆光学玻璃卡片、左下微HUD（深/浅双主题）与零遮挡安全区电影字幕
import { clamp, progress, ease } from '/src/kit.js';
import {
  PALETTE,
  FONTS,
  SAFE_MARGIN,
  easeLuxury,
  drawTrackedText,
  measureTrackedText,
  drawRoundedRectPath,
} from '/src/studio/palette.js';

/**
 * 全片统一博物馆光学玻璃卡片绘制器（统一圆角 12px、通透渐变、顶部微光高光与香槟金细框）
 */
export function drawMuseumGlassCard(g, x, y, w, h, opts = {}) {
  const {
    radius = 12,
    theme = 'dark',
    alpha = 1,
    scale = 1,
    borderColor = null,
  } = opts;
  const isLight = theme === 'light';
  const r = radius * scale;

  g.save();
  g.globalAlpha *= alpha;

  // 柔和光学悬浮阴影（深海蓝阴影绝非纯黑脏边）
  g.shadowColor = isLight ? 'rgba(59, 35, 20, 0.14)' : 'rgba(10, 18, 44, 0.42)';
  g.shadowBlur = 22 * scale;
  g.shadowOffsetY = 6 * scale;

  drawRoundedRectPath(g, x, y, w, h, r);
  const bgGrad = g.createLinearGradient(x, y, x, y + h);
  if (isLight) {
    bgGrad.addColorStop(0, 'rgba(249, 245, 236, 0.88)');
    bgGrad.addColorStop(1, 'rgba(241, 234, 219, 0.84)');
  } else {
    bgGrad.addColorStop(0, 'rgba(22, 38, 78, 0.60)');
    bgGrad.addColorStop(1, 'rgba(16, 29, 62, 0.52)');
  }
  g.fillStyle = bgGrad;
  g.fill();

  g.shadowBlur = 0;
  g.shadowOffsetY = 0;

  // 外围香槟金 / 古铜 1px 细边框
  g.lineWidth = Math.max(1, 1.1 * scale);
  g.strokeStyle = borderColor || (isLight ? 'rgba(148, 102, 48, 0.42)' : 'rgba(255, 204, 102, 0.38)');
  g.stroke();

  // 顶部光学玻璃镜面反光细线（营造高定仪器玻璃厚度感）
  const sheenGrad = g.createLinearGradient(x + r, y, x + w - r, y);
  sheenGrad.addColorStop(0, 'rgba(255, 255, 255, 0)');
  sheenGrad.addColorStop(0.5, isLight ? 'rgba(255, 255, 255, 0.72)' : 'rgba(255, 244, 218, 0.24)');
  sheenGrad.addColorStop(1, 'rgba(255, 255, 255, 0)');
  g.strokeStyle = sheenGrad;
  g.lineWidth = Math.max(1, 1.0 * scale);
  g.beginPath();
  g.moveTo(x + r, y + 1 * scale);
  g.lineTo(x + w - r, y + 1 * scale);
  g.stroke();

  g.restore();
}

/**
 * 博物馆级紧凑光学玻璃微HUD（位于左下安全区字幕带上方，绝不与居中字幕或顶部公式牌碰撞）
 */
export function renderMuseumHud(outCtx, local, meta, tl, hudEnabled) {
  if (!hudEnabled || !meta || meta.hud === false) return;
  const h = typeof meta.hud === 'object' && meta.hud !== null ? meta.hud : null;
  if (!h) return;

  const title = h.title || '';
  const en = h.en || h.subtitle || '';
  const tag = h.tag || '';
  if (!title && !en && !tag) return;

  const dur = Math.max(0.8, meta.to - meta.from);
  const fadeIn = easeLuxury(progress(local, h.delay ?? 0.28, 0.68));
  const fadeOut = dur > 1.4
    ? 1 - ease.easeInCubic(progress(local, dur - 0.78, 0.45))
    : 1;
  const alpha = clamp(Math.min(fadeIn, fadeOut));
  if (alpha <= 0.01) return;

  const W = tl.width;
  const H = tl.height;
  const scale = W / 1920;
  const marginX = (h.safeMargin ?? tl.hud?.safeMargin ?? SAFE_MARGIN) * scale;
  const isLight = h.theme === 'light';
  const accent = h.accent || (isLight ? PALETTE.MINE_OCHRE : PALETTE.THEOREM_GOLD);
  const corner = h.corner || tl.hud?.corner || 'bl';
  const isTop = corner.includes('t');
  const isRight = corner.includes('r');

  const tagSize = 11.5 * scale;
  const titleSize = 21 * scale;
  const enSize = 10.5 * scale;
  const barW = 3 * scale;
  const gapX = 12 * scale;
  const padX = 16 * scale;
  const padY = 12 * scale;
  const maxInnerW = 380 * scale;

  outCtx.save();
  outCtx.globalAlpha = alpha;

  let blockH = 0;
  if (tag) blockH += tagSize + 4 * scale;
  if (title) blockH += titleSize + (en ? 5 * scale : 0);
  if (en) blockH += enSize;

  let maxTextW = 0;
  if (tag) {
    outCtx.font = `600 ${tagSize}px ${FONTS.MONO}`;
    maxTextW = Math.max(maxTextW, measureTrackedText(outCtx, String(tag).toUpperCase(), 1.3 * scale));
  }
  if (title) {
    outCtx.font = `600 ${titleSize}px ${FONTS.SANS_ZH}`;
    maxTextW = Math.max(maxTextW, outCtx.measureText(String(title)).width);
  }
  if (en) {
    outCtx.font = `400 ${enSize}px ${FONTS.SERIF_EN}`;
    maxTextW = Math.max(maxTextW, measureTrackedText(outCtx, String(en).toUpperCase(), 1.4 * scale));
  }
  const clippedTextW = Math.min(maxTextW, maxInnerW);

  const cardW = padX * 2 + barW + gapX + clippedTextW + 4 * scale;
  const cardH = blockH + padY * 2;
  const slideY = (1 - fadeIn) * 12 * scale * (isTop ? -1 : 1);
  const cardX = isRight ? W - marginX - cardW : marginX;
  // 底部定位严守 y <= H - 114px，彻底错开底部居中电影字幕带（y = 988..1048px）！
  const cardY = isTop ? 44 * scale + slideY : H - 116 * scale - cardH + slideY;

  drawMuseumGlassCard(outCtx, cardX, cardY, cardW, cardH, {
    radius: 12,
    theme: isLight ? 'light' : 'dark',
    alpha: 1,
    scale,
  });

  const x0 = cardX + padX;
  const yTop = cardY + padY;

  // 左侧 3px 圆角主题仪仗竖条
  const barH = blockH * clamp(fadeIn * 1.15);
  drawRoundedRectPath(outCtx, x0, yTop, barW, Math.max(2, barH), 1.5 * scale);
  outCtx.fillStyle = accent;
  outCtx.fill();

  const tx = x0 + barW + gapX;
  let ty = yTop - 1 * scale;
  outCtx.textBaseline = 'top';
  outCtx.textAlign = 'left';

  if (tag) {
    outCtx.font = `600 ${tagSize}px ${FONTS.MONO}`;
    outCtx.fillStyle = accent;
    drawTrackedText(outCtx, String(tag).toUpperCase(), tx, ty, 1.3 * scale, 'left');
    ty += tagSize + 4 * scale;
  }
  if (title) {
    outCtx.font = `600 ${titleSize}px ${FONTS.SANS_ZH}`;
    outCtx.fillStyle = isLight ? PALETTE.INK_BRONZE : '#FFFDF8';
    outCtx.fillText(String(title), tx, ty, maxInnerW);
    ty += titleSize + (en ? 5 * scale : 0);
  }
  if (en) {
    outCtx.font = `400 ${enSize}px ${FONTS.SERIF_EN}`;
    outCtx.fillStyle = isLight ? 'rgba(59, 35, 20, 0.72)' : 'rgba(242, 236, 225, 0.80)';
    // 若英文超宽自动微缩字距，严防溢出卡片
    const enStr = String(en).toUpperCase();
    const rawW = measureTrackedText(outCtx, enStr, 1.4 * scale);
    const track = rawW > maxInnerW ? 0.4 * scale : 1.4 * scale;
    drawTrackedText(outCtx, enStr, tx, ty, track, 'left');
  }

  outCtx.restore();
}

/**
 * 底部安全区高定电影单行字幕（紧贴文字宽度的微透磨砂托底胶囊，绝不遮压主体、绝不增加死黑、自动缩字零截断）
 */
export function renderCinemaSubtitle(outCtx, t, tl, subEnabled = true) {
  if (!subEnabled || !Array.isArray(tl.subtitles) || tl.subtitles.length === 0) return;
  const cue = tl.subtitles.find((c) => t >= c.from && t <= c.to);
  if (!cue || !cue.text) return;

  const fadeIn = ease.easeOutCubic(progress(t, cue.from, 0.14));
  const fadeOut = 1 - ease.easeInCubic(progress(t, cue.to - 0.14, 0.14));
  const alpha = clamp(Math.min(fadeIn, fadeOut));
  if (alpha <= 0.01) return;

  const W = tl.width;
  const H = tl.height;
  const scale = W / 1920;
  const txt = String(cue.text).trim();
  const maxAllowedW = W - 260 * scale;

  outCtx.save();
  outCtx.globalAlpha = alpha;

  // 自适应字号，确保长句 100% 单行清晰呈现、绝不左右截断！
  let fontSize = 31 * scale;
  outCtx.font = `600 ${fontSize}px ${FONTS.SANS_ZH}`;
  let txtW = outCtx.measureText(txt).width;
  if (txtW > maxAllowedW) {
    fontSize = Math.max(22 * scale, fontSize * (maxAllowedW / txtW));
    outCtx.font = `600 ${fontSize}px ${FONTS.SANS_ZH}`;
    txtW = outCtx.measureText(txt).width;
  }

  const pillPadX = 28 * scale;
  const pillH = fontSize + 20 * scale;
  const pillW = txtW + pillPadX * 2;
  const pillX = (W - pillW) * 0.5;
  const pillY = H - 38 * scale - pillH;
  const textCy = pillY + pillH * 0.5 + 1 * scale;

  // 局部轻盈通透深海蓝磨砂胶囊（不铺全宽黑条、零死黑像素、在羊皮纸与夕照上皆清晰可读）
  outCtx.shadowColor = 'rgba(10, 18, 44, 0.34)';
  outCtx.shadowBlur = 16 * scale;
  outCtx.shadowOffsetY = 4 * scale;
  drawRoundedRectPath(outCtx, pillX, pillY, pillW, pillH, 12 * scale);
  outCtx.fillStyle = 'rgba(16, 28, 60, 0.58)';
  outCtx.fill();

  outCtx.shadowBlur = 0;
  outCtx.shadowOffsetY = 0;
  outCtx.lineWidth = Math.max(1, 1.0 * scale);
  outCtx.strokeStyle = 'rgba(255, 212, 128, 0.24)';
  outCtx.stroke();

  outCtx.textAlign = 'center';
  outCtx.textBaseline = 'middle';
  outCtx.lineJoin = 'round';
  outCtx.lineWidth = 3.2 * scale;
  outCtx.strokeStyle = 'rgba(10, 18, 42, 0.72)';
  outCtx.strokeText(txt, W * 0.5, textCy);

  outCtx.fillStyle = '#FFFDF8';
  outCtx.fillText(txt, W * 0.5, textCy);
  outCtx.restore();
}
