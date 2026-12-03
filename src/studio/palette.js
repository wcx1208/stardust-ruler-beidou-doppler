// src/studio/palette.js — 五色高定契约、电影级缓动与宽字距排印工具
import { clamp } from '/src/kit.js';

export const PALETTE = Object.freeze({
  // 兼容旧键（严禁再作为全屏死黑背景使用）
  OBSIDIAN: '#101D42',
  OBSIDIAN_DEEP: '#0D173D',
  SLATE: '#16233B',
  STEEL: '#4B5568',
  SILVER_DIM: '#B8C4D4',
  TITANIUM: '#F2ECE1',
  GOLD: '#E4B354',
  CYAN: '#38BDF8',
  CRIMSON: '#C83E37',
  CRIMSON_DEEP: '#8C2320',
  WHITE_SOFT: '#FFFFFF',

  // 一、暖烛星盘与哥廷根科学史诗盘（《黎曼猜想》）
  WALNUT_DARK: '#1E1815',
  TYNDALL_CREAM: '#F5E4C3',
  GOTTINGEN_NAVY: '#101D42',
  GOTTINGEN_DEEP: '#0D173D',
  AURORA_TEAL: '#2E6B7E',
  NEBULA_VIOLET: '#59387D',
  THEOREM_GOLD: '#FFBE3E',
  FOIL_GOLD: '#E4B354',
  PARCHMENT: '#F3EDE0',
  PARCHMENT_EDGE: '#DFD3BE',
  INK_PRUSSIAN: '#0F3D7A',
  INK_BRONZE: '#3B2314',
  AMBER_GOLD: '#D97706',

  // 二、暮色霓虹与暖城流光盘（《万物·不夜城》）
  DUSK_INDIGO: '#16233B',
  LAMP_AMBER: '#FFB347',
  WET_BLUE: '#1E3A5F',
  SHIFT_CYAN: '#22D3EE',
  SHIFT_CRIMSON: '#F43F5E',

  // 三、破晓苍穹与星辰鎏金盘（《万物·行星/云海》）
  OCEAN_DEEP: '#0B3B68',
  RAYLEIGH_BLUE: '#38BDF8',
  DAWN_AMBER: '#F59E0B',
  CORONA_WHITE: '#FFF7ED',

  // 四、碧海焦散与夕照赤金矿山盘（《万物·锦鲤》/《神龙·黄昏》）
  SEA_EMERALD: '#083A3E',
  CAUSTIC_CYAN: '#4FD1C5',
  BEACON_GOLD: '#F6AD55',
  MINE_OCHRE: '#8C4A27',
  SUNSET_GOLD: '#F2A950',
  DUSK_SKY: '#1E325C',
});

export const FONTS = Object.freeze({
  SERIF_EN: '"Georgia", "Times New Roman", "Noto Serif SC", serif',
  SERIF_ZH: '"Noto Serif SC", "SimSun", "Georgia", serif',
  SANS_ZH: '"Noto Sans SC", "HarmonyOS Sans SC", "Microsoft YaHei", sans-serif',
  MONO: '"Consolas", "SF Mono", "Courier New", monospace',
});

export const SAFE_MARGIN = 64;

/**
 * 精确解析 cubic-bezier(p1x, p1y, p2x, p2y) 求值器（牛顿-拉夫逊 + 二分回退）
 */
export function cubicBezier(p1x, p1y, p2x, p2y) {
  const cx = 3 * p1x;
  const bx = 3 * (p2x - p1x) - cx;
  const ax = 1 - cx - bx;

  const cy = 3 * p1y;
  const by = 3 * (p2y - p1y) - cy;
  const ay = 1 - cy - by;

  const sampleX = (u) => ((ax * u + bx) * u + cx) * u;
  const sampleY = (u) => ((ay * u + by) * u + cy) * u;
  const derivX = (u) => (3 * ax * u + 2 * bx) * u + cx;

  return function evalBezier(t) {
    const x = clamp(t);
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let u = x;
    for (let i = 0; i < 6; i++) {
      const dx = sampleX(u) - x;
      const d = derivX(u);
      if (Math.abs(dx) < 1e-6) break;
      if (Math.abs(d) < 1e-6) break;
      u = clamp(u - dx / d);
    }
    let lo = 0;
    let hi = 1;
    if (Math.abs(sampleX(u) - x) > 1e-4) {
      u = x;
      for (let i = 0; i < 12; i++) {
        const sx = sampleX(u);
        if (Math.abs(sx - x) < 1e-5) break;
        if (x > sx) lo = u;
        else hi = u;
        u = 0.5 * (lo + hi);
      }
    }
    return sampleY(u);
  };
}

// 《奔驰》高定长尾减速 / 浮现 / 交叉叠化曲线
export const easeLuxury = cubicBezier(0.16, 1, 0.3, 1);
export const easeReveal = cubicBezier(0.22, 1, 0.36, 1);
export const easeDissolve = cubicBezier(0.4, 0, 0.2, 1);

/**
 * 确定性宽字距文本绘制（不依赖实验性 canvas letterSpacing 兼容性，居中零偏移）
 */
export function measureTrackedText(ctx, text, trackingPx = 0) {
  const chars = Array.from(String(text || ''));
  if (chars.length === 0) return 0;
  let total = 0;
  for (let i = 0; i < chars.length; i++) {
    total += ctx.measureText(chars[i]).width;
    if (i < chars.length - 1) total += trackingPx;
  }
  return total;
}

export function drawTrackedText(ctx, text, x, y, trackingPx = 0, align = 'center') {
  const chars = Array.from(String(text || ''));
  if (chars.length === 0) return;
  const totalW = measureTrackedText(ctx, text, trackingPx);
  let cursor = x;
  if (align === 'center') cursor = x - totalW * 0.5;
  else if (align === 'right') cursor = x - totalW;

  const prevAlign = ctx.textAlign;
  ctx.textAlign = 'left';
  for (let i = 0; i < chars.length; i++) {
    const ch = chars[i];
    ctx.fillText(ch, cursor, y);
    cursor += ctx.measureText(ch).width + trackingPx;
  }
  ctx.textAlign = prevAlign;
}

/**
 * 真排版物理公式绘制器（支持斜体数学变量、真下标 sub、真上标 sup、横线分式 frac，杜绝代码风下划线）
 * token 格式：字符串 | { t, italic, color, weight } | { sub, sup, italic } | { frac: [numTokens, denTokens] }
 */
function resolveTokenFont(tok, baseSize, serifFont, zhFont) {
  if (typeof tok === 'string') {
    const hasCjk = /[\u4e00-\u9fff]/.test(tok);
    return `${hasCjk ? 400 : 400} ${baseSize}px ${hasCjk ? zhFont : serifFont}`;
  }
  const size = tok.sub || tok.sup ? baseSize * 0.66 : baseSize;
  const weight = tok.weight || 400;
  const style = tok.italic ? 'italic ' : '';
  const fam = tok.zh ? zhFont : serifFont;
  return `${style}${weight} ${size}px ${fam}`;
}

export function measureRichFormula(ctx, tokens, baseSize = 22, serifFont = FONTS.SERIF_EN, zhFont = FONTS.SANS_ZH) {
  let w = 0;
  ctx.save();
  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i];
    if (typeof tok === 'string') {
      ctx.font = resolveTokenFont(tok, baseSize, serifFont, zhFont);
      w += ctx.measureText(tok).width;
    } else if (tok.frac) {
      const nw = measureRichFormula(ctx, tok.frac[0], baseSize * 0.86, serifFont, zhFont);
      const dw = measureRichFormula(ctx, tok.frac[1], baseSize * 0.86, serifFont, zhFont);
      w += Math.max(nw, dw) + baseSize * 0.45;
    } else if (tok.sub !== undefined || tok.sup !== undefined) {
      const txt = tok.sub !== undefined ? tok.sub : tok.sup;
      ctx.font = resolveTokenFont(tok, baseSize, serifFont, zhFont);
      w += ctx.measureText(String(txt)).width + baseSize * 0.04;
    } else {
      ctx.font = resolveTokenFont(tok, baseSize, serifFont, zhFont);
      w += ctx.measureText(String(tok.t ?? '')).width;
    }
  }
  ctx.restore();
  return w;
}

export function drawRichFormula(
  ctx,
  tokens,
  x,
  y,
  {
    size = 22,
    color = PALETTE.TITANIUM,
    align = 'center',
    serifFont = FONTS.SERIF_EN,
    zhFont = FONTS.SANS_ZH,
  } = {}
) {
  const totalW = measureRichFormula(ctx, tokens, size, serifFont, zhFont);
  let cursor = x;
  if (align === 'center') cursor = x - totalW * 0.5;
  else if (align === 'right') cursor = x - totalW;

  ctx.save();
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';

  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i];
    if (typeof tok === 'string') {
      ctx.font = resolveTokenFont(tok, size, serifFont, zhFont);
      ctx.fillStyle = color;
      ctx.fillText(tok, cursor, y);
      cursor += ctx.measureText(tok).width;
    } else if (tok.frac) {
      const subSize = size * 0.86;
      const nw = measureRichFormula(ctx, tok.frac[0], subSize, serifFont, zhFont);
      const dw = measureRichFormula(ctx, tok.frac[1], subSize, serifFont, zhFont);
      const boxW = Math.max(nw, dw) + size * 0.28;
      const cxFrac = cursor + boxW * 0.5 + size * 0.08;
      drawRichFormula(ctx, tok.frac[0], cxFrac, y - size * 0.56, { size: subSize, color: tok.color || color, align: 'center', serifFont, zhFont });
      ctx.strokeStyle = tok.color || color;
      ctx.lineWidth = Math.max(1, size * 0.055);
      ctx.beginPath();
      ctx.moveTo(cxFrac - boxW * 0.5, y);
      ctx.lineTo(cxFrac + boxW * 0.5, y);
      ctx.stroke();
      drawRichFormula(ctx, tok.frac[1], cxFrac, y + size * 0.58, { size: subSize, color: tok.color || color, align: 'center', serifFont, zhFont });
      cursor += boxW + size * 0.17;
    } else if (tok.sub !== undefined) {
      const txt = String(tok.sub);
      ctx.font = resolveTokenFont(tok, size, serifFont, zhFont);
      ctx.fillStyle = tok.color || color;
      ctx.fillText(txt, cursor, y + size * 0.26);
      cursor += ctx.measureText(txt).width + size * 0.04;
    } else if (tok.sup !== undefined) {
      const txt = String(tok.sup);
      ctx.font = resolveTokenFont(tok, size, serifFont, zhFont);
      ctx.fillStyle = tok.color || color;
      ctx.fillText(txt, cursor, y - size * 0.30);
      cursor += ctx.measureText(txt).width + size * 0.04;
    } else {
      const txt = String(tok.t ?? '');
      ctx.font = resolveTokenFont(tok, size, serifFont, zhFont);
      ctx.fillStyle = tok.color || color;
      ctx.fillText(txt, cursor, y);
      cursor += ctx.measureText(txt).width;
    }
  }
  ctx.restore();
}

export function drawRoundedRectPath(ctx, x, y, w, h, r = 10) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.lineTo(x + w - rad, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
  ctx.lineTo(x + w, y + h - rad);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  ctx.lineTo(x + rad, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
  ctx.lineTo(x, y + rad);
  ctx.quadraticCurveTo(x, y, x + rad, y);
  ctx.closePath();
}

/**
 * 双层光学玻璃微衬底物理公式牌（严格遵守02美学圣经文字可读性托底门禁）
 */
export function drawGlassFormulaPlaque(
  ctx,
  tokens,
  cx,
  cy,
  {
    size = 24,
    theme = 'dark',
    padX = 44,
    padY = 18,
    hasFrac = true,
    alpha = 1,
    caption = '',
    captionSize = 13,
    serifFont = FONTS.SERIF_EN,
    zhFont = FONTS.SANS_ZH,
  } = {}
) {
  if (alpha <= 0.01) return;
  const fW = measureRichFormula(ctx, tokens, size, serifFont, zhFont);
  let capW = 0;
  if (caption) {
    ctx.save();
    ctx.font = `500 ${captionSize}px ${FONTS.SANS_ZH}`;
    capW = measureTrackedText(ctx, caption, 1.4);
    ctx.restore();
  }
  const boxW = Math.max(fW, capW) + padX * 2;
  const fH = hasFrac ? size * 2.35 : size * 1.35;
  const boxH = fH + padY * 2 + (caption ? captionSize + 10 : 0);
  const canvasW = ctx.canvas ? ctx.canvas.width : 1920;
  const safeCx = clamp(cx, boxW * 0.5 + 36, canvasW - boxW * 0.5 - 36);
  const bx = safeCx - boxW * 0.5;
  const by = cy - boxH * 0.5;

  ctx.save();
  ctx.globalAlpha = alpha;

  const isLight = theme === 'light';
  const isWarm = theme === 'warm';

  ctx.shadowColor = isLight ? 'rgba(59, 35, 20, 0.16)' : 'rgba(6, 12, 28, 0.55)';
  ctx.shadowBlur = isLight ? 18 : 24;
  ctx.shadowOffsetY = 5;

  drawRoundedRectPath(ctx, bx, by, boxW, boxH, 10);
  if (isLight) {
    ctx.fillStyle = 'rgba(218, 204, 178, 0.90)';
  } else if (isWarm) {
    ctx.fillStyle = 'rgba(30, 24, 21, 0.68)';
  } else {
    ctx.fillStyle = 'rgba(14, 24, 54, 0.72)';
  }
  ctx.fill();

  ctx.shadowBlur = 0;
  ctx.shadowOffsetY = 0;

  // 顶部微妙光学反射高光
  const sheen = ctx.createLinearGradient(bx, by, bx, by + boxH * 0.45);
  sheen.addColorStop(0, isLight ? 'rgba(235, 224, 202, 0.35)' : 'rgba(245, 228, 195, 0.11)');
  sheen.addColorStop(1, 'rgba(255, 255, 255, 0)');
  ctx.fillStyle = sheen;
  ctx.fill();

  ctx.lineWidth = 1.1;
  ctx.strokeStyle = isLight
    ? 'rgba(122, 80, 36, 0.52)'
    : isWarm
      ? 'rgba(245, 228, 195, 0.42)'
      : 'rgba(255, 190, 62, 0.42)';
  ctx.stroke();

  // 四角微鎏金饰线
  const corner = 10;
  ctx.strokeStyle = isLight ? 'rgba(122, 80, 36, 0.82)' : 'rgba(255, 190, 62, 0.78)';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(bx + 1, by + corner); ctx.lineTo(bx + 1, by + 1); ctx.lineTo(bx + corner, by + 1);
  ctx.moveTo(bx + boxW - corner, by + 1); ctx.lineTo(bx + boxW - 1, by + 1); ctx.lineTo(bx + boxW - 1, by + corner);
  ctx.moveTo(bx + 1, by + boxH - corner); ctx.lineTo(bx + 1, by + boxH - 1); ctx.lineTo(bx + corner, by + boxH - 1);
  ctx.moveTo(bx + boxW - corner, by + boxH - 1); ctx.lineTo(bx + boxW - 1, by + boxH - 1); ctx.lineTo(bx + boxW - 1, by + boxH - corner);
  ctx.stroke();

  const textColor = isLight ? PALETTE.INK_BRONZE : PALETTE.WHITE_SOFT;
  const formulaY = caption ? cy - (captionSize + 8) * 0.42 : cy;
  drawRichFormula(ctx, tokens, safeCx, formulaY, { size, color: textColor, align: 'center', serifFont, zhFont });

  if (caption) {
    ctx.font = `500 ${captionSize}px ${FONTS.SANS_ZH}`;
    ctx.fillStyle = isLight ? 'rgba(59, 35, 20, 0.82)' : 'rgba(245, 228, 195, 0.90)';
    ctx.textBaseline = 'middle';
    drawTrackedText(ctx, caption, safeCx, by + boxH - padY * 0.72, 1.3, 'center');
  }

  ctx.restore();
}
