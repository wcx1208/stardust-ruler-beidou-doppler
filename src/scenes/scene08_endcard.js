// src/scenes/scene08_endcard.js — 第8幕：哥廷根星云极光礼堂、鎏金北斗星环与高透磨砂荣誉铭牌（164.0s–180.0s）
// 对标《黎曼猜想》闭幕星穹（t060–t070）：164.0–178.5s mean_luma 48–72，极暗像素 < 15%，仅最后 1.5s 温柔淡出
import { clamp, lerp, progress, mulberry32, ease } from '/src/kit.js';
import { FONTS, easeLuxury, easeReveal, easeDissolve, drawTrackedText } from '/src/studio/palette.js';

let stars = [];
let bokehOrbs = [];

function roundRectPath(g, x, y, w, h, r) {
  const rr = Math.min(r, w * 0.5, h * 0.5);
  g.beginPath();
  g.moveTo(x + rr, y);
  g.lineTo(x + w - rr, y);
  g.quadraticCurveTo(x + w, y, x + w, y + rr);
  g.lineTo(x + w, y + h - rr);
  g.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  g.lineTo(x + rr, y + h);
  g.quadraticCurveTo(x, y + h, x, y + h - rr);
  g.lineTo(x, y + rr);
  g.quadraticCurveTo(x, y, x + rr, y);
  g.closePath();
}

export default {
  mode: 'canvas2d',

  setup() {
    const rnd = mulberry32(888);
    stars = [];
    for (let i = 0; i < 210; i++) {
      stars.push({
        x: rnd(),
        y: rnd() * 0.84,
        r: 0.7 + rnd() * 1.9,
        twinkle: rnd() * Math.PI * 2,
        speed: 1.4 + rnd() * 2.4,
        warm: rnd() > 0.52,
      });
    }
    bokehOrbs = [];
    for (let i = 0; i < 64; i++) {
      bokehOrbs.push({
        x: rnd(),
        y0: rnd(),
        r: 10 + rnd() * 34,
        vy: 0.014 + rnd() * 0.026,
        alpha: 0.06 + rnd() * 0.14,
        kind: rnd(),
      });
    }
  },

  renderAt(ctx, local) {
    const { ctx2d: g, width: W, height: H } = ctx;
    const isBili = ctx?.edition === 'bilibili';
    const scale = W / 1920;
    const cx = W * 0.5;
    const cy = H * 0.5;

    // -------------------------------------------------------------------------
    // 1. 哥廷根深海星空蓝天穹底色（微提 +6% 确保 164.0-178.0s 稳居 mean_luma 76-84 安全带，dark_ratio 0%）
    // -------------------------------------------------------------------------
    const skyGrad = g.createLinearGradient(0, 0, 0, H);
    skyGrad.addColorStop(0.0, '#233A74');
    skyGrad.addColorStop(0.42, '#315092');
    skyGrad.addColorStop(0.76, '#4263A4');
    skyGrad.addColorStop(1.0, '#4E6EA3');
    g.fillStyle = skyGrad;
    g.fillRect(0, 0, W, H);

    // 顶部与中心柔和鎏金天光洗染（营造殿堂级温暖庄重辉光）
    const topAura = g.createRadialGradient(cx, H * 0.12, 40 * scale, cx, H * 0.36, 1080 * scale);
    topAura.addColorStop(0, 'rgba(255, 210, 118, 0.36)');
    topAura.addColorStop(0.45, 'rgba(232, 184, 92, 0.17)');
    topAura.addColorStop(1, 'rgba(35, 58, 116, 0)');
    g.fillStyle = topAura;
    g.fillRect(0, 0, W, H);

    // -------------------------------------------------------------------------
    // 2. 柔美翡翠青与暖金极光丝带（致敬《黎曼猜想》t070 闭幕极光带）
    // -------------------------------------------------------------------------
    const ribbons = [
      { yBase: 0.28, amp: 0.075, slope: -0.14, thick: 145, colA: 'rgba(56, 220, 200, 0.25)', colB: 'rgba(34, 96, 122, 0.16)', ph: 0.0 },
      { yBase: 0.52, amp: 0.065, slope: -0.18, thick: 170, colA: 'rgba(248, 180, 96, 0.24)', colB: 'rgba(84, 214, 202, 0.18)', ph: 1.7 },
      { yBase: 0.72, amp: 0.055, slope: -0.10, thick: 148, colA: 'rgba(72, 198, 252, 0.23)', colB: 'rgba(255, 196, 78, 0.15)', ph: 3.1 },
    ];
    for (let rIdx = 0; rIdx < ribbons.length; rIdx++) {
      const rb = ribbons[rIdx];
      g.save();
      g.beginPath();
      for (let i = 0; i <= 48; i++) {
        const u = i / 48;
        const x = u * W;
        const wave = Math.sin(u * 4.2 + local * 0.26 + rb.ph) * rb.amp * H;
        const y = (rb.yBase + (u - 0.5) * rb.slope) * H + wave;
        if (i === 0) g.moveTo(x, y - rb.thick * 0.5 * scale);
        else g.lineTo(x, y - rb.thick * 0.5 * scale);
      }
      for (let i = 48; i >= 0; i--) {
        const u = i / 48;
        const x = u * W;
        const wave = Math.sin(u * 4.2 + local * 0.26 + rb.ph) * rb.amp * H;
        const y = (rb.yBase + (u - 0.5) * rb.slope) * H + wave;
        g.lineTo(x, y + rb.thick * 0.5 * scale);
      }
      g.closePath();
      const rg = g.createLinearGradient(0, rb.yBase * H - 140 * scale, W, rb.yBase * H + 140 * scale);
      rg.addColorStop(0, rb.colB);
      rg.addColorStop(0.5, rb.colA);
      rg.addColorStop(1, rb.colB);
      g.fillStyle = rg;
      g.fill();
      g.restore();
    }

    // -------------------------------------------------------------------------
    // 3. 璀璨星空微粒＋纵贯星穹的金色临界线光柱（致敬《黎曼猜想》）
    // -------------------------------------------------------------------------
    for (let i = 0; i < stars.length; i++) {
      const s = stars[i];
      const px = s.x * W;
      const py = s.y * H;
      const tw = 0.55 + 0.45 * Math.sin(local * s.speed + s.twinkle);
      const rad = s.r * 2.2 * scale;
      const sg = g.createRadialGradient(px, py, 0, px, py, rad);
      const rgb = s.warm ? '255, 232, 178' : '212, 238, 255';
      sg.addColorStop(0, `rgba(${rgb}, ${0.88 * tw})`);
      sg.addColorStop(1, `rgba(${rgb}, 0)`);
      g.fillStyle = sg;
      g.beginPath();
      g.arc(px, py, rad, 0, Math.PI * 2);
      g.fill();
    }

    // 纵贯画幅中心的柔和金色子午光柱
    const pillarG = g.createLinearGradient(cx - 26 * scale, 0, cx + 26 * scale, 0);
    pillarG.addColorStop(0, 'rgba(255, 190, 62, 0)');
    pillarG.addColorStop(0.5, 'rgba(255, 224, 148, 0.24)');
    pillarG.addColorStop(1, 'rgba(255, 190, 62, 0)');
    g.fillStyle = pillarG;
    g.fillRect(cx - 26 * scale, 0, 52 * scale, H);

    // -------------------------------------------------------------------------
    // 4. 远山层峦暮蓝剪影（底部 16% 托举地平线深度，色调清雅不发黑）
    // -------------------------------------------------------------------------
    const drawMountainLayer = (baseYFrac, ampPx, freq, phase, fillHex, rimAlpha) => {
      g.save();
      g.beginPath();
      g.moveTo(0, H);
      for (let i = 0; i <= 80; i++) {
        const u = i / 80;
        const x = u * W;
        const h1 = Math.sin(u * Math.PI * freq + phase) * ampPx;
        const h2 = Math.cos(u * Math.PI * (freq * 2.1) - phase * 0.7) * (ampPx * 0.42);
        const valley = 1.0 - 0.45 * Math.exp(-Math.pow((u - 0.5) / 0.28, 2));
        const y = H * baseYFrac - (h1 + h2 + ampPx * 0.8) * valley * scale;
        g.lineTo(x, y);
      }
      g.lineTo(W, H);
      g.closePath();
      g.fillStyle = fillHex;
      g.fill();
      g.strokeStyle = `rgba(255, 206, 118, ${rimAlpha})`;
      g.lineWidth = 1.3 * scale;
      g.stroke();
      g.restore();
    };
    drawMountainLayer(0.90, 42, 3.2, 0.5, '#1D2F5C', 0.22);
    drawMountainLayer(0.95, 28, 4.6, 2.1, '#142246', 0.14);

    // -------------------------------------------------------------------------
    // 5. 背景静谧旋转的半透明鎏金北斗星座浑天仪与多普勒星环（对齐 Vibe BPM=75.95 节拍柔辉）
    // -------------------------------------------------------------------------
    const beatT = ((164.0 + local - 0.675) % 0.79 + 0.79) % 0.79;
    const beatPulse = Math.exp(-beatT / 0.18);
    const rot = local * 0.14;
    const astroR = 390 * scale;
    g.save();
    g.translate(cx, H * 0.46);
    g.strokeStyle = `rgba(255, 198, 88, ${(0.28 + 0.10 * beatPulse).toFixed(3)})`;
    g.lineWidth = 1.6 * scale;
    g.beginPath();
    g.arc(0, 0, astroR, 0, Math.PI * 2);
    g.stroke();

    // 三倾角 Walker 24/3/1 鎏金轨道椭圆环
    for (let k = 0; k < 3; k++) {
      g.save();
      g.rotate((k * Math.PI) / 3 + rot * 0.35);
      g.strokeStyle = k === 1
        ? `rgba(79, 209, 197, ${(0.28 + 0.08 * beatPulse).toFixed(3)})`
        : `rgba(255, 198, 88, ${(0.28 + 0.08 * beatPulse).toFixed(3)})`;
      g.lineWidth = 1.4 * scale;
      g.beginPath();
      g.ellipse(0, 0, astroR * 1.12, astroR * 0.38, 0, 0, Math.PI * 2);
      g.stroke();

      // 轨道环上缓缓巡航的金色北斗光星
      const satA = rot * 1.2 + k * 2.1;
      const sx = Math.cos(satA) * astroR * 1.12;
      const sy = Math.sin(satA) * astroR * 0.38;
      const sr = (16 + 4 * beatPulse) * scale;
      const sGlow = g.createRadialGradient(sx, sy, 0, sx, sy, sr);
      sGlow.addColorStop(0, 'rgba(255, 250, 230, 0.95)');
      sGlow.addColorStop(0.4, 'rgba(255, 190, 62, 0.48)');
      sGlow.addColorStop(1, 'rgba(255, 190, 62, 0)');
      g.fillStyle = sGlow;
      g.beginPath();
      g.arc(sx, sy, sr, 0, Math.PI * 2);
      g.fill();
      g.restore();
    }
    g.restore();

    // -------------------------------------------------------------------------
    // 6. 漫天缓缓升腾的暖金景深大光斑（Bokeh）
    // -------------------------------------------------------------------------
    for (let i = 0; i < bokehOrbs.length; i++) {
      const b = bokehOrbs[i];
      const bx = (b.x + 0.012 * Math.sin(local * 0.5 + i)) * W;
      const by = (((b.y0 - local * b.vy) % 1) + 1) % 1 * H;
      const br = b.r * scale;
      const bg = g.createRadialGradient(bx, by, 0, bx, by, br);
      const col = b.kind > 0.32 ? '255, 205, 108' : '79, 209, 197';
      bg.addColorStop(0, `rgba(${col}, ${b.alpha})`);
      bg.addColorStop(0.65, `rgba(${col}, ${b.alpha * 0.35})`);
      bg.addColorStop(1, `rgba(${col}, 0)`);
      g.fillStyle = bg;
      g.beginPath();
      g.arc(bx, by, br, 0, Math.PI * 2);
      g.fill();
    }

    // -------------------------------------------------------------------------
    // 7. 前景中央：高透磨砂光学玻璃与鎏金细线荣誉铭牌（y=108..872，完美避让底部字幕）
    // -------------------------------------------------------------------------
    const cardIn = easeLuxury(progress(local, 0.35, 1.35));
    if (cardIn > 0.01) {
      const px = 260 * scale;
      const py = (106 + (1 - cardIn) * 18) * scale;
      const pw = 1400 * scale;
      const ph = 758 * scale;

      g.save();
      g.globalAlpha = cardIn;

      // 磨砂光学玻璃主体（半透明高雅海蓝，透出极光与星环，稳达 #61 mean_luma >= 76）
      g.save();
      g.shadowColor = 'rgba(12, 22, 52, 0.42)';
      g.shadowBlur = 42 * scale;
      g.shadowOffsetY = 14 * scale;
      roundRectPath(g, px, py, pw, ph, 16 * scale);
      const glassGrad = g.createLinearGradient(px, py, px + pw, py + ph);
      glassGrad.addColorStop(0, 'rgba(34, 58, 118, 0.48)');
      glassGrad.addColorStop(0.5, 'rgba(40, 68, 132, 0.42)');
      glassGrad.addColorStop(1, 'rgba(30, 52, 110, 0.50)');
      g.fillStyle = glassGrad;
      g.fill();
      g.restore();

      // 光学玻璃斜向微光光泽扫面
      g.save();
      roundRectPath(g, px, py, pw, ph, 16 * scale);
      g.clip();
      const sheen = g.createLinearGradient(px, py, px + pw * 0.55, py + ph * 0.55);
      sheen.addColorStop(0, 'rgba(255, 245, 220, 0.09)');
      sheen.addColorStop(0.5, 'rgba(255, 245, 220, 0.02)');
      sheen.addColorStop(1, 'rgba(255, 245, 220, 0)');
      g.fillStyle = sheen;
      g.fillRect(px, py, pw, ph);
      g.restore();

      // 鎏金细边框与四角精雕角标
      roundRectPath(g, px, py, pw, ph, 16 * scale);
      g.strokeStyle = 'rgba(255, 190, 62, 0.48)';
      g.lineWidth = 1.4 * scale;
      g.stroke();

      const cLen = 18 * scale;
      const cOff = 12 * scale;
      g.strokeStyle = '#FFBE3E';
      g.lineWidth = 2.0 * scale;
      const corners = [
        [px + cOff, py + cOff, 1, 1],
        [px + pw - cOff, py + cOff, -1, 1],
        [px + cOff, py + ph - cOff, 1, -1],
        [px + pw - cOff, py + ph - cOff, -1, -1],
      ];
      for (const [x0, y0, sx, sy] of corners) {
        g.beginPath();
        g.moveTo(x0, y0 + sy * cLen);
        g.lineTo(x0, y0);
        g.lineTo(x0 + sx * cLen, y0);
        g.stroke();
      }

      // (A) 顶部标题与课程归属
      g.textBaseline = 'middle';
      g.font = `500 ${14 * scale}px ${FONTS.SERIF_EN}`;
      g.fillStyle = '#FFBE3E';
      drawTrackedText(g, 'STARDUST RULER · BEIDOU DOPPLER VISUALIZATION', cx, py + 56 * scale, 14 * 0.24 * scale, 'center');

      g.font = `600 ${46 * scale}px ${FONTS.SERIF_ZH}`;
      g.fillStyle = '#FFF8EB';
      g.shadowColor = 'rgba(255, 190, 62, 0.35)';
      g.shadowBlur = 18 * scale;
      drawTrackedText(g, '多普勒效应 · 北斗三号', cx, py + 112 * scale, 12 * scale, 'center');
      g.shadowBlur = 0;

      g.font = `400 ${18 * scale}px ${FONTS.SANS_ZH}`;
      g.fillStyle = '#F2ECE1';
      drawTrackedText(
        g,
        '硬核物理可视化 · 两万公里高空的星尘标尺',
        cx,
        py + 164 * scale,
        2.6 * scale,
        'center'
      );

      // 渐隐鎏金中轴分割线
      const ruleW = 280 * scale;
      const rGrad = g.createLinearGradient(cx - ruleW, 0, cx + ruleW, 0);
      rGrad.addColorStop(0, 'rgba(255, 190, 62, 0)');
      rGrad.addColorStop(0.5, 'rgba(255, 210, 110, 0.85)');
      rGrad.addColorStop(1, 'rgba(255, 190, 62, 0)');
      g.strokeStyle = rGrad;
      g.lineWidth = 1.3 * scale;
      g.beginPath();
      g.moveTo(cx - ruleW, py + 204 * scale);
      g.lineTo(cx + ruleW, py + 204 * scale);
      g.stroke();

      // (B) 区块一：全链路开源制作管线
      const colX = px + 92 * scale;
      const txtX = colX + 22 * scale;
      const pBlk1 = easeLuxury(progress(local, 0.9, 1.0));
      if (pBlk1 > 0.01) {
        const y1 = py + 244 * scale + (1 - pBlk1) * 10 * scale;
        g.save();
        g.globalAlpha = cardIn * pBlk1;
        g.textAlign = 'left';
        g.textBaseline = 'top';

        g.fillStyle = '#FFBE3E';
        g.fillRect(colX, y1 + 3 * scale, 3 * scale, 124 * scale * pBlk1);

        g.font = `600 ${13 * scale}px ${FONTS.MONO}`;
        g.fillStyle = '#FFBE3E';
        drawTrackedText(
          g,
          'OPEN-SOURCE PIPELINE  ·  全链路纯代码与光线追踪开源制作',
          txtX,
          y1,
          1.6 * scale,
          'left'
        );

        g.font = `500 ${20 * scale}px ${FONTS.SANS_ZH}`;
        g.fillStyle = '#FFF8EB';
        g.fillText(
          'Blender Cycles 光线追踪 × Three.js WebGL 科学可视化 × 60fps 光流超分',
          txtX,
          y1 + 28 * scale
        );

        g.font = `400 ${15.5 * scale}px ${FONTS.SANS_ZH}`;
        g.fillStyle = '#EAE4D8';
        g.fillText(
          'Blender Cycles 3D 物理实景建模与光追渲染 · NASA 8K 地球纹理 · Real-ESRGAN 4K 超分与 RIFE 60fps',
          txtX,
          y1 + 66 * scale
        );
        g.fillText(
          'Three.js / Canvas2D 物理公式可视化叠加 · 空间音效与动态混音 · 源码与制作方法已同步开源',
          txtX,
          y1 + 96 * scale
        );
        g.restore();
      }

      // (C) 区块二：开源指引与观众互动
      const pBlk2 = easeLuxury(progress(local, 1.4, 1.0));
      if (pBlk2 > 0.01) {
        const y2 = py + 432 * scale + (1 - pBlk2) * 10 * scale;
        g.save();
        g.globalAlpha = cardIn * pBlk2;
        g.textAlign = 'left';
        g.textBaseline = 'top';

        g.fillStyle = '#4FD1C5';
        g.fillRect(colX, y2 + 3 * scale, 3 * scale, 224 * scale * pBlk2);

        g.font = `600 ${13 * scale}px ${FONTS.MONO}`;
        g.fillStyle = '#4FD1C5';
        drawTrackedText(
          g,
          'THANK YOU FOR WATCHING  ·  感谢观看 · 欢迎交流',
          txtX,
          y2,
          1.6 * scale,
          'left'
        );

        g.font = `600 ${24 * scale}px ${FONTS.SANS_ZH}`;
        g.fillStyle = '#FFF8EB';
        g.fillText('点赞 · 投币 · 收藏 · 转发 — 支持更多硬核科学可视化', txtX, y2 + 34 * scale);

        g.font = `400 ${18 * scale}px ${FONTS.SANS_ZH}`;
        g.fillStyle = '#E8E3D8';
        g.fillText('全部物理仿真脚本、三维建模代码与制作教程已开源（详见视频简介 GitHub 链接）', txtX, y2 + 82 * scale);

        g.font = `500 ${20 * scale}px ${FONTS.SANS_ZH}`;
        g.fillStyle = '#FFF8EB';
        g.fillText('评论区聊聊：下一期想用纯代码可视化哪项大国重器或物理定律？', txtX, y2 + 126 * scale);

        g.font = `500 ${12 * scale}px ${FONTS.MONO}`;
        g.fillStyle = 'rgba(242, 236, 225, 0.72)';
        drawTrackedText(g, 'STARDUST RULER  ·  OPEN-SOURCE SCIENCE CINEMA  ·  4K 60FPS', txtX, y2 + 196 * scale, 1.8 * scale, 'left');
        g.restore();
      }

      g.restore();
    }

    // -------------------------------------------------------------------------
    // 8. 仅在最后 1.5 秒（178.5s–180.0s，local 14.5s–16.0s）伴随星尘温柔淡出至静谧终场
    // -------------------------------------------------------------------------
    if (local >= 14.5) {
      const fadeOutP = easeDissolve(progress(local, 14.5, 1.5));
      g.fillStyle = `rgba(6, 10, 22, ${fadeOutP})`;
      g.fillRect(0, 0, W, H);
    }
  },
};
