// src/scenes/scene06_acquisition.js — 第6幕：翡翠碧海流金焦散、水晶Sinc金峰与左星盘右羊皮纸Hatch平滑（116.0s–140.0s）
// 严格遵循《02-高颜值重构美学圣经与门禁》：零死黑（dark_pixel_ratio < 5%），mean_luma 60–90
import { clamp, lerp, smoothstep, progress, mulberry32, noise2d, ease } from '/src/kit.js';
import { PALETTE, FONTS, easeLuxury, easeReveal, easeDissolve, drawTrackedText } from '/src/studio/palette.js';
import { createRadialParticleTex, createSoftGlowSprite } from '/src/studio/particles.js';
import { drawMuseumGlassCard } from '/src/studio/overlays.js';

const NX = 92;
const NZ = 74;
const GRID_W = 16.5;
const GRID_D = 13.0;
const PEAK_X = -0.35;
const PEAK_Z = 0.55;
const BOKEH_COUNT = 160;
const CURVE_PTS = 220;

let bgScene, bgCamera, bgMat;
let scene, seaGroup, seaMesh, seaMat, scanBeamMesh, scanBeamMat, godRayGroup, lockRing, peakHalo;
let bokehPoints, bokehSeeds = [];
let basePositions, heightAttr;

let overlayScene, overlayCamera, overlayCanvas, overlayCtx, overlayTex, overlayQuad;
let rawCurvePts = [];

// ---------------------------------------------------------------------------
// 1. 全屏 GLSL 碧海极光与晨曦金雾焦散天海背景（零死黑、满画幅壁纸质感）
// ---------------------------------------------------------------------------
function createOceanSkyBackdropMat(THREE) {
  return new THREE.ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    uniforms: {
      uTime: { value: 0 },
      uPhase2: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uPhase2;
      varying vec2 vUv;

      float hash21(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
      }

      float vnoise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(
          mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
          mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
          u.y
        );
      }

      // 动态水面 Voronoi 焦散光网（对标《万物·锦鲤》翡翠焦散）
      float caustics(vec2 uv, float t) {
        vec2 p = uv * 6.5;
        float c1 = sin(p.x * 1.4 + t * 0.9 + sin(p.y * 1.7 - t * 0.7));
        float c2 = sin(p.y * 1.6 - t * 0.8 + cos(p.x * 1.3 + t * 0.6));
        float c3 = sin((p.x + p.y) * 1.15 + t * 0.65);
        float w = abs(c1 + c2 + c3 * 0.65);
        return pow(clamp(1.0 - w * 0.58, 0.0, 1.0), 3.6);
      }

      void main() {
        vec2 uv = vUv;

        // 阶段一：深邃碧海极光天际 + 晨曦金雾地平线（y=0.45 附近柔和绽放暖金晨光）
        vec3 skyTop = vec3(0.045, 0.21, 0.29);     // 深碧极光青 #0B364A
        vec3 skyMid = vec3(0.08, 0.34, 0.42);      // 孔雀天青 #14576B
        vec3 dawnGold = vec3(0.95, 0.68, 0.33);    // 晨曦琥珀金 #F2AD54
        vec3 seaDeep = vec3(0.035, 0.22, 0.25);    // 深海翡翠青 #093840
        vec3 seaTeal = vec3(0.075, 0.39, 0.43);    // 亮碧琉璃青 #13636E

        float horizon = 0.48;
        float skyFactor = smoothstep(horizon - 0.08, horizon + 0.38, uv.y);
        vec3 skyCol = mix(skyMid, skyTop, clamp((uv.y - horizon) / 0.52, 0.0, 1.0));

        // 极光碧金丝带
        float aurWave = sin(uv.x * 5.2 + uTime * 0.35 + vnoise(uv * 3.5) * 2.2) * 0.09;
        float aurBand = exp(-pow((uv.y - (0.76 + aurWave)) / 0.14, 2.0));
        vec3 aurCol = mix(vec3(0.24, 0.82, 0.76), vec3(0.96, 0.75, 0.36), 0.35 + 0.35 * sin(uv.x * 4.0 + uTime * 0.25));
        skyCol += aurCol * aurBand * 0.36;

        // 地平线晨曦金雾辉光（控峰防 p95 超 215）
        float horizGlow = exp(-pow((uv.y - horizon) / 0.14, 2.0));
        float sunBeam = exp(-pow((uv.x - 0.50) / 0.34, 2.0)) * horizGlow;
        skyCol += dawnGold * (horizGlow * 0.24 + sunBeam * 0.30);

        // 下半屏深青焦散水底
        vec3 baseSea = mix(seaDeep, seaTeal, smoothstep(0.0, horizon + 0.05, uv.y));
        float caust1 = caustics(uv * vec2(1.4, 2.2) + vec2(0.0, uTime * 0.06), uTime);
        baseSea += vec3(0.31, 0.84, 0.79) * caust1 * 0.20;
        baseSea += dawnGold * sunBeam * 0.20;

        vec3 phase1Col = mix(baseSea, skyCol, skyFactor);

        // 阶段二：满屏俯视翡翠琉璃水波与流金焦散网（无缝切换，绝不退回黑底）
        vec2 cUv = uv * vec2(1.78, 1.0);
        float cA = caustics(cUv + vec2(uTime * 0.03, -uTime * 0.02), uTime * 0.9);
        float cB = caustics(cUv * 1.45 - vec2(uTime * 0.025, uTime * 0.035), uTime * 0.7 + 1.8);
        float depthGrad = 0.5 + 0.5 * vnoise(cUv * 2.6 + vec2(uTime * 0.04, 0.0));
        vec3 phase2Col = mix(vec3(0.055, 0.27, 0.30), vec3(0.11, 0.45, 0.49), depthGrad);
        // 温润焦散亮青与鎏金反光波纹
        phase2Col += vec3(0.31, 0.80, 0.75) * cA * 0.28;
        phase2Col += vec3(0.92, 0.68, 0.34) * cB * 0.18;
        // 顶部温暖天光倒影泛晕
        float topLight = exp(-pow((uv.y - 0.92) / 0.45, 2.0)) * 0.12;
        phase2Col += vec3(0.90, 0.78, 0.52) * topLight;

        vec3 col = mix(phase1Col, phase2Col, uPhase2);
        // 柔和电影暗角与高光软限幅（保持边缘远高于 luma 28 且 p95 <= 205）
        float vig = 1.0 - 0.15 * dot(uv - 0.5, uv - 0.5) * 2.4;
        col = min(col * vig, vec3(0.80, 0.78, 0.72));
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

// ---------------------------------------------------------------------------
// 2. 三维翡翠琉璃能量海面 ＋ 熔金水晶 Sinc 主峰自定义 GLSL 着色器
// ---------------------------------------------------------------------------
function createGlazedSeaMaterial(THREE) {
  return new THREE.ShaderMaterial({
    transparent: true,
    side: THREE.DoubleSide,
    uniforms: {
      uTime: { value: 0 },
      uSweepZ: { value: -6.0 },
      uLockP: { value: 0 },
      uFade: { value: 1.0 },
    },
    vertexShader: /* glsl */ `
      attribute float aHeight;
      varying vec3 vWorldPos;
      varying float vHeight;
      varying vec2 vGridUv;
      void main() {
        vHeight = aHeight;
        vGridUv = uv;
        vec3 displaced = position;
        displaced.y = aHeight;
        vec4 wp = modelMatrix * vec4(displaced, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uSweepZ;
      uniform float uLockP;
      uniform float uFade;
      varying vec3 vWorldPos;
      varying float vHeight;
      varying vec2 vGridUv;

      void main() {
        // 用屏幕导数近似高精度动态海浪法线，呈现晶莹琉璃质感（含零向量防NaN保护）
        vec3 dx = dFdx(vWorldPos);
        vec3 dy = dFdy(vWorldPos);
        vec3 crossN = cross(dx, dy);
        vec3 N = length(crossN) > 1e-6 ? normalize(crossN) : vec3(0.0, 1.0, 0.0);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float fresnel = pow(clamp(1.0 - abs(dot(N, V)), 0.0, 1.0), 2.6);

        vec3 sunDir = normalize(vec3(0.15, 0.42, -0.88));
        vec3 H = normalize(sunDir + V);
        float spec = pow(max(0.0, dot(N, H)), 38.0);

        // 翡翠碧海基底 + 焦散波纹 + 精密时频网格微光（严守 #61 mean_luma 85-120、p95<=210、dark_ratio 0%）
        vec3 troughCol = vec3(0.075, 0.30, 0.35);
        vec3 crestCol  = vec3(0.16, 0.58, 0.62);
        vec3 caustCol  = vec3(0.36, 0.86, 0.82);
        vec3 dawnRefl  = vec3(0.94, 0.70, 0.36);

        float waveNorm = clamp((vHeight - 0.06) / 0.55, 0.0, 1.0);
        vec3 col = mix(troughCol, crestCol, waveNorm);

        // 精细水面焦散条纹
        float cWave = sin(vWorldPos.x * 2.8 + uTime * 1.4 + sin(vWorldPos.z * 2.4 - uTime)) *
                      cos(vWorldPos.z * 2.6 - uTime * 1.1);
        float caust = pow(clamp(1.0 - abs(cWave), 0.0, 1.0), 4.0);
        col += caustCol * caust * 0.32;

        // 柔和时频精密坐标网格纹（优雅融入海面，绝非粗糙黑底铁丝网）
        vec2 gScaled = vGridUv * vec2(32.0, 26.0);
        vec2 gCell = abs(fract(gScaled - 0.5) - 0.5) / max(fwidth(gScaled), vec2(1e-5));
        float gridLine = 1.0 - min(min(gCell.x, gCell.y), 1.0);
        col += mix(caustCol, dawnRefl, 0.35) * gridLine * 0.22;

        // 菲涅尔反射晨曦金光与海面太阳碎金高光（软限幅 15% 防 p95 超 215）
        col = mix(col, dawnRefl, fresnel * 0.34);
        col += vec3(0.92, 0.82, 0.60) * spec * 0.46;

        // NCO 扫描波掠过处泛起柔和鎏金辉光
        float scanProx = exp(-pow((vWorldPos.z - uSweepZ) / 0.55, 2.0)) * (1.0 - 0.55 * uLockP);
        col += vec3(0.92, 0.74, 0.36) * scanProx * 0.52;

        // 3D 水晶 Sinc 熔金主峰：温润熔金与受控日冕尖峰（硬锁 p95 <= 205！）
        float peakFactor = clamp((vHeight - 0.52) / 1.95, 0.0, 1.0);
        vec3 crystalAmber = vec3(0.84, 0.60, 0.22);
        vec3 moltenCore   = vec3(0.88, 0.79, 0.60);
        vec3 peakCol = mix(crystalAmber, moltenCore, pow(peakFactor, 1.25));
        peakCol += caustCol * fresnel * 0.25 * peakFactor;
        col = mix(col, peakCol, smoothstep(0.02, 0.75, peakFactor));
        col = min(col, vec3(0.83, 0.79, 0.68));

        // 边缘柔化融入背景碧海天际线，无生硬切边
        float edgeFade = smoothstep(0.0, 0.14, vGridUv.x) * smoothstep(1.0, 0.86, vGridUv.x) *
                         smoothstep(0.0, 0.14, vGridUv.y) * smoothstep(1.0, 0.88, vGridUv.y);
        float alpha = (0.86 + 0.14 * peakFactor) * edgeFade * uFade;
        gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.96));
      }
    `,
  });
}

function createSweepBeamMaterial(THREE) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: {
      uOpacity: { value: 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        float xFade = smoothstep(0.0, 0.20, vUv.x) * smoothstep(1.0, 0.80, vUv.x);
        float yBase = smoothstep(0.0, 0.10, vUv.y);
        float yTop  = pow(smoothstep(0.84, 0.06, vUv.y), 2.4);
        float core  = exp(-pow((vUv.y - 0.10) / 0.07, 2.0));
        vec3 col = mix(vec3(0.96, 0.68, 0.28), vec3(1.0, 0.96, 0.82), core * 0.65);
        float alpha = xFade * yBase * yTop * (0.38 + 0.62 * core) * uOpacity;
        gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.24));
      }
    `,
  });
}

function createGodRayMaterial(THREE) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: {
      uOpacity: { value: 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        float xBeam = exp(-pow((vUv.x - 0.5) / 0.22, 2.0));
        float yFade = smoothstep(0.0, 0.12, vUv.y) * pow(smoothstep(1.0, 0.08, vUv.y), 1.8);
        vec3 col = mix(vec3(1.0, 0.78, 0.36), vec3(1.0, 0.96, 0.82), 1.0 - vUv.y);
        gl_FragColor = vec4(col, xBeam * yFade * uOpacity);
      }
    `,
  });
}

// ---------------------------------------------------------------------------
// 3. 真下标/真分式/真积分 Canvas2D 数学排印 + 阶段二左深海星盘与右象牙羊皮纸视窗
// ---------------------------------------------------------------------------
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

function drawOverbarRho(g, x, y, size, color) {
  g.save();
  g.font = `italic 600 ${size}px ${FONTS.SERIF_EN}`;
  g.fillStyle = color;
  g.textAlign = 'left';
  g.textBaseline = 'alphabetic';
  g.fillText('ρ', x, y);
  const w = g.measureText('ρ').width;
  g.strokeStyle = color;
  g.lineWidth = Math.max(1.3, size * 0.06);
  g.beginPath();
  g.moveTo(x + w * 0.08, y - size * 0.62);
  g.lineTo(x + w * 0.96, y - size * 0.62);
  g.stroke();
  g.restore();
  return w;
}

function drawSubSym(g, mainChar, subChar, x, y, size, color, italic = true) {
  g.save();
  g.font = `${italic ? 'italic ' : ''}600 ${size}px ${FONTS.SERIF_EN}`;
  g.fillStyle = color;
  g.textAlign = 'left';
  g.textBaseline = 'alphabetic';
  g.fillText(mainChar, x, y);
  const mw = g.measureText(mainChar).width;
  const subSize = size * 0.62;
  g.font = `600 ${subSize}px ${FONTS.SERIF_EN}`;
  g.fillText(subChar, x + mw * 0.95, y + size * 0.24);
  const sw = g.measureText(subChar).width;
  g.restore();
  return mw * 0.95 + sw;
}

function drawStackedFrac(g, topStr, botStr, x, y, size, color) {
  g.save();
  const fSize = size * 0.72;
  g.font = `600 ${fSize}px ${FONTS.SERIF_EN}`;
  g.fillStyle = color;
  g.textAlign = 'center';
  g.textBaseline = 'alphabetic';
  const wTop = g.measureText(topStr).width;
  const wBot = g.measureText(botStr).width;
  const w = Math.max(wTop, wBot) + size * 0.28;
  const cx = x + w * 0.5;
  const midY = y - size * 0.30;
  g.fillText(topStr, cx, midY - size * 0.16);
  g.fillText(botStr, cx, midY + fSize * 0.94);
  g.strokeStyle = color;
  g.lineWidth = Math.max(1.3, size * 0.06);
  g.beginPath();
  g.moveTo(x + size * 0.06, midY);
  g.lineTo(x + w - size * 0.06, midY);
  g.stroke();
  g.restore();
  return w;
}

function drawGlassFormulaPlaque(g, cx, topY, w, h, alpha) {
  drawMuseumGlassCard(g, cx - w * 0.5, topY, w, h, {
    radius: 12,
    theme: 'dark',
    alpha,
    scale: 1,
  });
}

function drawSplitHatchStage(g, W, H, local, phase2In) {
  if (phase2In <= 0.01) return;
  const sweepU = easeLuxury(progress(local, 13.6, 7.6));

  g.save();
  g.globalAlpha = phase2In;

  // =========================================================================
  // 左侧视窗（x=76..690, y=184..848）：深海琉璃星盘多普勒时间积分仪
  // =========================================================================
  const lx = 76;
  const ly = 186;
  const lw = 606;
  const lh = 656;
  const lcx = lx + lw * 0.5;
  const lcy = ly + lh * 0.52;

  // 高透深碧光学玻璃容器＋鎏金细边框
  g.save();
  g.shadowColor = 'rgba(4, 24, 30, 0.55)';
  g.shadowBlur = 32;
  g.shadowOffsetY = 10;
  roundRectPath(g, lx, ly, lw, lh, 16);
  const leftGrad = g.createLinearGradient(lx, ly, lx + lw, ly + lh);
  leftGrad.addColorStop(0, 'rgba(9, 44, 54, 0.78)');
  leftGrad.addColorStop(1, 'rgba(13, 30, 56, 0.82)');
  g.fillStyle = leftGrad;
  g.fill();
  g.restore();

  roundRectPath(g, lx, ly, lw, lh, 16);
  g.strokeStyle = 'rgba(255, 190, 62, 0.46)';
  g.lineWidth = 1.4;
  g.stroke();

  // 左侧顶部标签
  g.font = `600 13px ${FONTS.MONO}`;
  g.fillStyle = '#FFBE3E';
  drawTrackedText(g, 'DOPPLER INTEGRAL ASTROLABE  ·  多普勒载波相位积分盘', lcx, ly + 36, 1.4, 'center');

  // 古典黄铜与亮青双层星盘刻度环
  const rOuter = 204;
  const rMid = 156;
  const rInner = 96;
  const rotSlow = (local - 12.0) * 0.22;

  // 径向微光托底
  const discGlow = g.createRadialGradient(lcx, lcy, 12, lcx, lcy, rOuter + 24);
  discGlow.addColorStop(0, 'rgba(79, 209, 197, 0.22)');
  discGlow.addColorStop(0.55, 'rgba(255, 190, 62, 0.08)');
  discGlow.addColorStop(1, 'rgba(7, 38, 46, 0)');
  g.fillStyle = discGlow;
  g.beginPath();
  g.arc(lcx, lcy, rOuter + 24, 0, Math.PI * 2);
  g.fill();

  // 外环黄铜圆周与 72 刻度线
  g.strokeStyle = 'rgba(228, 179, 84, 0.72)';
  g.lineWidth = 1.6;
  g.beginPath();
  g.arc(lcx, lcy, rOuter, 0, Math.PI * 2);
  g.stroke();

  for (let i = 0; i < 72; i++) {
    const a = (i / 72) * Math.PI * 2 + rotSlow * 0.3;
    const major = i % 6 === 0;
    const r0 = major ? rOuter - 15 : rOuter - 7;
    g.strokeStyle = major ? 'rgba(255, 208, 108, 0.85)' : 'rgba(79, 209, 197, 0.35)';
    g.lineWidth = major ? 1.8 : 1.0;
    g.beginPath();
    g.moveTo(lcx + Math.cos(a) * r0, lcy + Math.sin(a) * r0);
    g.lineTo(lcx + Math.cos(a) * rOuter, lcy + Math.sin(a) * rOuter);
    g.stroke();
  }

  // 内环经纬偏心黄铜星轨
  g.save();
  g.translate(lcx, lcy);
  g.rotate(rotSlow);
  g.strokeStyle = 'rgba(79, 209, 197, 0.45)';
  g.lineWidth = 1.2;
  g.beginPath();
  g.ellipse(0, 0, rMid, rMid * 0.46, 0.42, 0, Math.PI * 2);
  g.stroke();
  g.strokeStyle = 'rgba(228, 179, 84, 0.52)';
  g.beginPath();
  g.ellipse(0, 0, rMid, rMid * 0.46, -0.42, 0, Math.PI * 2);
  g.stroke();
  g.restore();

  // 动态多普勒积分推进扇弧（随 sweepU 0..1 亮起日冕金与亮青能量弧）
  const startA = -Math.PI * 0.5;
  const endA = startA + Math.PI * 2 * sweepU;
  g.strokeStyle = '#4FD1C5';
  g.lineWidth = 6.5;
  g.lineCap = 'round';
  g.beginPath();
  g.arc(lcx, lcy, rMid, startA, endA);
  g.stroke();

  g.strokeStyle = '#FEF08A';
  g.lineWidth = 2.4;
  g.beginPath();
  g.arc(lcx, lcy, rInner, startA, startA + Math.PI * 2 * clamp(sweepU * 1.12));
  g.stroke();

  // 星盘中心载波波前读数
  g.fillStyle = '#FFF8EB';
  g.font = `600 28px ${FONTS.SERIF_EN}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const curEpochs = Math.round(lerp(1, 100, sweepU));
  g.fillText(`M = ${curEpochs}`, lcx, lcy - 10);
  g.font = `500 13px ${FONTS.MONO}`;
  g.fillStyle = '#4FD1C5';
  g.fillText('CARRIER INTEGRAL', lcx, lcy + 18);

  // 左视窗底部指标解读（真下标无下划线）
  const lyBot = ly + lh - 46;
  g.font = `500 16px ${FONTS.SANS_ZH}`;
  g.fillStyle = '#E2F6F4';
  g.textAlign = 'center';
  g.fillText('噪声压缩因子 1/√M  ·  无整周模糊度风险', lcx, lyBot);

  // =========================================================================
  // 右侧视窗（x=714..1844, y=186..842）：温润象牙羊皮纸 Hatch 滤波流光丝带画卷
  // =========================================================================
  const rx = 714;
  const ry = 186;
  const rw = 1130;
  const rh = 656;

  g.save();
  g.shadowColor = 'rgba(4, 24, 30, 0.52)';
  g.shadowBlur = 34;
  g.shadowOffsetY = 12;
  roundRectPath(g, rx, ry, rw, rh, 16);
  const paperGrad = g.createRadialGradient(rx + rw * 0.45, ry + rh * 0.42, 60, rx + rw * 0.5, ry + rh * 0.5, rw * 0.72);
  paperGrad.addColorStop(0, '#D3C7B0');
  paperGrad.addColorStop(0.65, '#C9BB9F');
  paperGrad.addColorStop(1, '#BCA98A');
  g.fillStyle = paperGrad;
  g.fill();
  g.restore();

  // 双层复古黄铜画卷框线
  roundRectPath(g, rx, ry, rw, rh, 16);
  g.strokeStyle = '#B48A4E';
  g.lineWidth = 1.8;
  g.stroke();
  roundRectPath(g, rx + 10, ry + 10, rw - 20, rh - 20, 10);
  g.strokeStyle = 'rgba(180, 138, 78, 0.36)';
  g.lineWidth = 1.0;
  g.stroke();

  // 羊皮纸内部精密星图暗纹网格
  const padL = rx + 76;
  const padR = rx + rw - 54;
  const padT = ry + 96;
  const padB = ry + rh - 96;
  const plotW = padR - padL;
  const plotH = padB - padT;
  const midY = (padT + padB) * 0.5;

  g.strokeStyle = 'rgba(148, 114, 68, 0.18)';
  g.lineWidth = 1.0;
  for (let gx = 0; gx <= 10; gx++) {
    const x = padL + (gx / 10) * plotW;
    g.beginPath();
    g.moveTo(x, padT);
    g.lineTo(x, padB);
    g.stroke();
  }
  for (let gy = 0; gy <= 6; gy++) {
    const y = padT + (gy / 6) * plotH;
    g.beginPath();
    g.moveTo(padL, y);
    g.lineTo(padR, y);
    g.stroke();
  }

  // 古铜坐标主轴
  g.strokeStyle = '#5C3A21';
  g.lineWidth = 1.8;
  g.beginPath();
  g.moveTo(padL, padT - 10);
  g.lineTo(padL, padB);
  g.lineTo(padR + 12, padB);
  g.stroke();

  // 纸面右上标题与坐标说明
  g.textAlign = 'left';
  g.textBaseline = 'middle';
  g.font = `600 14px ${FONTS.MONO}`;
  g.fillStyle = '#8C5B2B';
  drawTrackedText(g, 'HATCH FILTERING OSCILLOSCOPE  ·  码伪距平滑演化', padL, ry + 48, 1.4, 'left');

  g.font = `500 14px ${FONTS.SANS_ZH}`;
  g.fillStyle = '#5C3A21';
  g.fillText('伪距误差 / m', padL + 10, padT - 20);
  g.textAlign = 'right';
  g.fillText('观测历元时间 t / s', padR, padB + 32);

  // 1) 原始珊瑚红剧烈抖动伪距立体波带（未扫过处剧烈米级震荡，扫过后柔和退居暗影参照）
  g.save();
  // 半透明珊瑚误差带填充
  g.beginPath();
  for (let i = 0; i < CURVE_PTS; i++) {
    const u = i / (CURVE_PTS - 1);
    const pt = rawCurvePts[i];
    const x = padL + u * plotW;
    const swept = clamp((sweepU - u) * 12.0);
    const amp = lerp(1.0, 0.28, swept);
    const y = midY - (pt.yBase + pt.jitter * amp) * (plotH * 0.24);
    if (i === 0) g.moveTo(x, y);
    else g.lineTo(x, y);
  }
  for (let i = CURVE_PTS - 1; i >= 0; i--) {
    const u = i / (CURVE_PTS - 1);
    const pt = rawCurvePts[i];
    const x = padL + u * plotW;
    const y = midY - pt.yBase * (plotH * 0.24);
    g.lineTo(x, y);
  }
  g.closePath();
  g.fillStyle = 'rgba(225, 29, 72, 0.14)';
  g.fill();

  // 珊瑚红折线本体
  g.beginPath();
  for (let i = 0; i < CURVE_PTS; i++) {
    const u = i / (CURVE_PTS - 1);
    const pt = rawCurvePts[i];
    const x = padL + u * plotW;
    const swept = clamp((sweepU - u) * 12.0);
    const damp = lerp(1.0, 0.24, swept);
    const wobble = Math.sin(local * 10.0 + i * 0.45) * 0.06 * (1 - swept);
    const y = midY - (pt.yBase + (pt.jitter + wobble) * damp) * (plotH * 0.24);
    if (i === 0) g.moveTo(x, y);
    else g.lineTo(x, y);
  }
  g.strokeStyle = 'rgba(218, 46, 78, 0.84)';
  g.lineWidth = 2.4;
  g.stroke();
  g.restore();

  // 2) 多普勒时间积分 Hatch 平滑流光金丝带（三层厚重日冕金叠绘，绝不单薄）
  const endIdx = Math.max(1, Math.floor(sweepU * (CURVE_PTS - 1)));
  g.save();
  g.lineCap = 'round';
  g.lineJoin = 'round';
  const drawSmoothPath = () => {
    g.beginPath();
    for (let i = 0; i <= endIdx; i++) {
      const u = i / (CURVE_PTS - 1);
      const pt = rawCurvePts[i];
      const x = padL + u * plotW;
      const y = midY - pt.yBase * (plotH * 0.24);
      if (i === 0) g.moveTo(x, y);
      else g.lineTo(x, y);
    }
  };
  // 外层翡翠金柔光晕
  drawSmoothPath();
  g.strokeStyle = 'rgba(245, 158, 11, 0.26)';
  g.lineWidth = 18.0;
  g.stroke();
  // 中层厚重赤铜鎏金带
  drawSmoothPath();
  g.strokeStyle = '#C87408';
  g.lineWidth = 6.5;
  g.stroke();
  // 内核耀眼日冕暖金高光丝
  drawSmoothPath();
  g.strokeStyle = '#FEF08A';
  g.lineWidth = 2.4;
  g.stroke();

  // 扫描融合能量波头（冰青与亮金交织的光柱）
  const headPt = rawCurvePts[endIdx];
  const hx = padL + (endIdx / (CURVE_PTS - 1)) * plotW;
  const hy = midY - headPt.yBase * (plotH * 0.24);
  if (sweepU > 0.01 && sweepU < 0.995) {
    const beamG = g.createLinearGradient(hx, padT, hx, padB);
    beamG.addColorStop(0, 'rgba(14, 165, 233, 0)');
    beamG.addColorStop(0.5, 'rgba(20, 184, 166, 0.36)');
    beamG.addColorStop(1, 'rgba(14, 165, 233, 0)');
    g.fillStyle = beamG;
    g.fillRect(hx - 14, padT, 28, plotH);

    const orb = g.createRadialGradient(hx, hy, 2, hx, hy, 34);
    orb.addColorStop(0, 'rgba(255, 252, 230, 1)');
    orb.addColorStop(0.35, 'rgba(20, 184, 166, 0.85)');
    orb.addColorStop(1, 'rgba(20, 184, 166, 0)');
    g.fillStyle = orb;
    g.beginPath();
    g.arc(hx, hy, 34, 0, Math.PI * 2);
    g.fill();
  }
  g.restore();

  // 右下清晰图例（深铜棕字 #3B2314，高对比清晰）
  const legY = ry + rh - 44;
  g.textAlign = 'left';
  g.textBaseline = 'middle';
  g.fillStyle = '#DA2E4E';
  g.fillRect(padL, legY - 3, 28, 5);
  g.font = `600 16px ${FONTS.SANS_ZH}`;
  g.fillStyle = '#3B2314';
  g.fillText('原始码伪距（米级噪声抖动）', padL + 38, legY);

  const leg2X = padL + 335;
  g.fillStyle = '#D97706';
  g.fillRect(leg2X, legY - 4, 30, 7);
  g.fillStyle = '#FEF08A';
  g.fillRect(leg2X, legY - 1.5, 30, 2);
  g.fillStyle = '#3B2314';
  g.fillText('Hatch 多普勒平滑（分米级精度，M = 50–100）', leg2X + 40, legY);

  g.restore();
}

function drawOverlayAll(local) {
  const g = overlayCtx;
  const W = overlayCanvas.width;
  const H = overlayCanvas.height;
  g.clearRect(0, 0, W, H);

  // 阶段一顶部磨砂光学公式牌（local 1.6s–11.8s）
  const p1 = easeLuxury(progress(local, 1.6, 0.9)) * (1 - easeDissolve(progress(local, 11.0, 1.0)));
  if (p1 > 0.01) {
    const cx = W * 0.5;
    drawGlassFormulaPlaque(g, cx, 46, 760, 92, p1);
    g.save();
    g.globalAlpha = p1;
    const baseSize = 27;
    const y = 88;
    let x = cx - 280;
    g.textBaseline = 'alphabetic';
    g.textAlign = 'left';

    const drawT = (str, col = '#FFF8EB', it = false) => {
      g.font = `${it ? 'italic ' : ''}600 ${baseSize}px ${FONTS.SERIF_EN}`;
      g.fillStyle = col;
      g.fillText(str, x, y);
      x += g.measureText(str).width;
    };

    drawT('|R(Δτ, Δ');
    x += drawSubSym(g, 'f', 'd', x, y, baseSize, '#4FD1C5', true);
    drawT(')|  =  A · Λ(Δτ) · |sinc(π Δ');
    x += drawSubSym(g, 'f', 'd', x, y, baseSize, '#4FD1C5', true);
    drawT(' ');
    x += drawSubSym(g, 'T', 'coh', x, y, baseSize, '#FFBE3E', true);
    drawT(')|');

    const lockGlow = easeReveal(progress(local, 5.2, 0.9));
    g.font = `600 13px ${FONTS.MONO}`;
    const subLabel = lockGlow > 0.25
      ? '-130 dBm EMERALD NOISE SEA  ·  SINC PEAK LOCKED  ·  5g MANEUVER -257.5 Hz/s'
      : '-130 dBm NOISE FLOOR  ·  2D CODE × DOPPLER (±5 kHz) PARALLEL SEARCH';
    g.fillStyle = lockGlow > 0.25 ? '#FFBE3E' : '#A7F3D0';
    drawTrackedText(g, subLabel, cx, y + 32, 1.5, 'center');
    g.restore();
  }

  // 阶段二：先绘双栏视窗，再绘顶部 Hatch 真分式公式磨砂铭牌
  const p2 = easeLuxury(progress(local, 12.2, 1.4));
  if (p2 > 0.01) {
    drawSplitHatchStage(g, W, H, local, p2);

    const cx = W * 0.5;
    drawGlassFormulaPlaque(g, cx, 42, 820, 110, p2);
    g.save();
    g.globalAlpha = p2;
    const baseSize = 27;
    const y = 96;
    let x = cx - 295;
    g.textBaseline = 'alphabetic';
    g.textAlign = 'left';

    const drawT = (str, col = '#FFF8EB', it = false) => {
      g.font = `${it ? 'italic ' : ''}600 ${baseSize}px ${FONTS.SERIF_EN}`;
      g.fillStyle = col;
      g.fillText(str, x, y);
      x += g.measureText(str).width;
    };

    const wRho = drawOverbarRho(g, x, y, baseSize, '#FFBE3E');
    g.font = `600 ${baseSize * 0.62}px ${FONTS.SERIF_EN}`;
    g.fillStyle = '#FFBE3E';
    g.fillText('k', x + wRho * 0.95, y + baseSize * 0.24);
    x += wRho * 0.95 + g.measureText('k').width;

    drawT('  =  ');
    x += drawStackedFrac(g, '1', 'M', x, y, baseSize, '#FFF8EB');
    drawT(' ');
    x += drawSubSym(g, 'ρ', 'c,k', x, y, baseSize, '#FB7185', true);
    drawT('  +  ');
    x += drawStackedFrac(g, 'M − 1', 'M', x, y, baseSize, '#FFF8EB');
    drawT(' ( ');

    const wRho2 = drawOverbarRho(g, x, y, baseSize, '#FFBE3E');
    g.font = `600 ${baseSize * 0.62}px ${FONTS.SERIF_EN}`;
    g.fillStyle = '#FFBE3E';
    g.fillText('k−1', x + wRho2 * 0.95, y + baseSize * 0.24);
    x += wRho2 * 0.95 + g.measureText('k−1').width;

    drawT(' − λ ');
    const intSize = baseSize * 1.48;
    g.font = `400 ${intSize}px ${FONTS.SERIF_EN}`;
    g.fillStyle = '#4FD1C5';
    g.fillText('∫', x, y + baseSize * 0.14);
    x += g.measureText('∫').width * 0.95;

    drawSubSym(g, 't', 'k', x + 2, y - baseSize * 0.60, baseSize * 0.56, '#4FD1C5', true);
    const subBoundW = drawSubSym(g, 't', 'k−1', x - 1, y + baseSize * 0.42, baseSize * 0.56, '#4FD1C5', true);
    x += subBoundW + 4;

    x += drawSubSym(g, 'f', 'd', x, y, baseSize, '#4FD1C5', true);
    drawT('(t) dt )');

    g.font = `600 13px ${FONTS.MONO}`;
    g.fillStyle = '#FDE68A';
    drawTrackedText(g, 'HATCH CARRIER-SMOOTHED PSEUDORANGE  ·  METER NOISE → DECIMETER PRECISION', cx, y + 38, 1.5, 'center');
    g.restore();
  }

  overlayTex.needsUpdate = true;
}

// ---------------------------------------------------------------------------
// 4. 二维相关海浪与水晶 Sinc 主峰数学高度场
// ---------------------------------------------------------------------------
function evalWaveHeight(nx, nz, local, lockP) {
  const xw = nx * (GRID_W * 0.5);
  const zw = nz * (GRID_D * 0.5);
  const swell = 0.18 * Math.sin(xw * 0.85 + local * 1.3) * Math.cos(zw * 0.72 - local * 1.1);
  const n1 = noise2d(nx * 5.2 + 4.1 + local * 0.18, nz * 5.2 + 7.3 - local * 0.14, 601);
  const n2 = noise2d(nx * 12.5 - local * 0.35, nz * 12.5 + local * 0.28, 602);
  const seaFloor = (0.14 + 0.24 * n1 + 0.15 * n2 + swell) * (1 - 0.32 * lockP);

  const dTau = (xw - PEAK_X) / 1.05;
  const dFreq = (zw - PEAK_Z) / 0.68;
  const tri = Math.max(0, 1 - Math.abs(dTau));
  const arg = Math.PI * dFreq;
  const sinc = Math.abs(arg) < 1e-4 ? 1.0 : Math.abs(Math.sin(arg) / arg);

  const peakAmp = 2.42 * lockP;
  const peakH = peakAmp * Math.pow(tri, 1.28) * Math.pow(sinc, 1.12);
  return seaFloor + peakH;
}

export default {
  mode: 'three',
  manualRender: true,

  setup(ctx) {
    const { THREE, width, height } = ctx;

    // 1. 满幅天海焦散着色器背景层
    bgScene = new THREE.Scene();
    bgCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    bgMat = createOceanSkyBackdropMat(THREE);
    bgScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgMat));

    // 2. 主 3D 透明合成层（叠加于满幅碧海天际之上，零纯黑背景）
    scene = this.scene = new THREE.Scene();
    seaGroup = new THREE.Group();
    scene.add(seaGroup);

    const planeGeo = new THREE.PlaneGeometry(GRID_W, GRID_D, NX, NZ);
    planeGeo.rotateX(-Math.PI / 2);
    const posAttr = planeGeo.attributes.position;
    basePositions = new Float32Array(posAttr.array);
    const hArr = new Float32Array(posAttr.count);
    heightAttr = new THREE.BufferAttribute(hArr, 1);
    planeGeo.setAttribute('aHeight', heightAttr);

    seaMat = createGlazedSeaMaterial(THREE);
    seaMesh = new THREE.Mesh(planeGeo, seaMat);
    seaGroup.add(seaMesh);

    // 双轴高斯柔化琥珀金扫描光带
    scanBeamMat = createSweepBeamMaterial(THREE);
    scanBeamMesh = new THREE.Mesh(new THREE.PlaneGeometry(GRID_W, 1.05), scanBeamMat);
    seaGroup.add(scanBeamMesh);

    // 熔金水晶主峰丁达尔斜射光束（3片交叉扇形柔光束）
    godRayGroup = new THREE.Group();
    godRayGroup.position.set(PEAK_X, 2.35, PEAK_Z);
    const rayMat = createGodRayMaterial(THREE);
    for (let k = 0; k < 3; k++) {
      const ray = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 3.8), rayMat);
      ray.position.y = 1.65;
      ray.rotation.y = (k * Math.PI) / 3;
      ray.rotation.z = (k - 1) * 0.24;
      godRayGroup.add(ray);
    }
    godRayGroup.userData.rayMat = rayMat;
    seaGroup.add(godRayGroup);

    // 破水金色冲击波环
    lockRing = new THREE.Mesh(
      new THREE.RingGeometry(0.90, 1.0, 72),
      new THREE.MeshBasicMaterial({
        color: new THREE.Color('#FFBE3E'),
        transparent: true,
        opacity: 0,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    lockRing.rotation.x = -Math.PI / 2;
    lockRing.position.set(PEAK_X, 0.22, PEAK_Z);
    seaGroup.add(lockRing);

    // 峰顶晶莹暖金光核（fog: false）
    peakHalo = createSoftGlowSprite(THREE, {
      color: 0xffe4a0,
      scale: 1.55,
      opacity: 0,
      inner: 'rgba(255,253,242,1)',
      mid: 'rgba(255,190,62,0.55)',
    });
    peakHalo.position.set(PEAK_X, 2.55, PEAK_Z);
    seaGroup.add(peakHalo);

    // 漫天升腾暖金与亮青景深光斑（Bokeh 径向光晕粒子，fog: false）
    const rnd = mulberry32(618);
    const bPos = new Float32Array(BOKEH_COUNT * 3);
    const bCol = new Float32Array(BOKEH_COUNT * 3);
    bokehSeeds = [];
    for (let i = 0; i < BOKEH_COUNT; i++) {
      const ang = rnd() * Math.PI * 2;
      const rad = 0.5 + rnd() * 6.8;
      const spdY = 0.35 + rnd() * 0.95;
      const warm = rnd() > 0.35;
      bokehSeeds.push({ ang, rad, spdY, y0: rnd() * 4.5, phase: rnd() * 6.28 });
      if (warm) {
        bCol[i * 3] = 1.0; bCol[i * 3 + 1] = 0.84; bCol[i * 3 + 2] = 0.46;
      } else {
        bCol[i * 3] = 0.34; bCol[i * 3 + 1] = 0.88; bCol[i * 3 + 2] = 0.82;
      }
    }
    const bGeo = new THREE.BufferGeometry();
    bGeo.setAttribute('position', new THREE.BufferAttribute(bPos, 3));
    bGeo.setAttribute('color', new THREE.BufferAttribute(bCol, 3));
    bokehPoints = new THREE.Points(
      bGeo,
      new THREE.PointsMaterial({
        size: 0.34,
        map: createRadialParticleTex(THREE, 64),
        vertexColors: true,
        transparent: true,
        opacity: 0.72,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      })
    );
    scene.add(bokehPoints);

    // 预生成 Hatch 滤波示波轨迹（确定性 mulberry32）
    const rndH = mulberry32(666);
    rawCurvePts = [];
    for (let i = 0; i < CURVE_PTS; i++) {
      const u = i / (CURVE_PTS - 1);
      const yBase = 0.72 * Math.sin(u * Math.PI * 2.1 - 0.35) + 0.36 * (u - 0.5) * 1.4;
      const jitter = (rndH() - 0.5) * 1.45 + 0.34 * Math.sin(u * 64.0);
      rawCurvePts.push({ u, yBase, jitter });
    }

    // 3. 正交 Canvas2D 叠加层（承载顶部磨砂公式牌与阶段二双栏视窗）
    overlayCanvas = document.createElement('canvas');
    overlayCanvas.width = width;
    overlayCanvas.height = height;
    overlayCtx = overlayCanvas.getContext('2d');
    overlayTex = new THREE.CanvasTexture(overlayCanvas);
    overlayTex.colorSpace = THREE.SRGBColorSpace;

    overlayScene = new THREE.Scene();
    overlayCamera = new THREE.OrthographicCamera(-width / 2, width / 2, height / 2, -height / 2, 0.1, 10);
    overlayCamera.position.z = 5;
    overlayQuad = new THREE.Mesh(
      new THREE.PlaneGeometry(width, height),
      new THREE.MeshBasicMaterial({
        map: overlayTex,
        transparent: true,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
      })
    );
    overlayScene.add(overlayQuad);
  },

  renderAt(ctx, local) {
    const { THREE, renderer, camera } = ctx;

    renderer.setRenderTarget(null);
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    camera.fov = 42;
    camera.near = 0.1;
    camera.far = 200;
    camera.up.set(0, 1, 0);
    camera.updateProjectionMatrix();

    // 1. 更新全屏天海焦散背景着色器
    const phase2Mix = easeLuxury(progress(local, 11.4, 2.2));
    bgMat.uniforms.uTime.value = local;
    bgMat.uniforms.uPhase2.value = phase2Mix;

    // 2. 更新阶段一三维翡翠琉璃海浪与水晶 Sinc 金峰（对齐 Vibe 节拍网格 BPM=75.95，120.75s 强拍锁定跃升！）
    const beatT = ((116.0 + local - 0.675) % 0.79 + 0.79) % 0.79;
    const beatPulse = Math.exp(-beatT / 0.16);

    const seaFade = 1 - phase2Mix;
    seaGroup.visible = seaFade > 0.01;
    if (seaGroup.visible) {
      const sweepZ = lerp(-GRID_D * 0.45, PEAK_Z, easeLuxury(progress(local, 0.55, 4.2)));
      const lockSpring = ease.spring(progress(local, 4.75, 1.35), { stiffness: 175, damping: 14 });
      const lockP = clamp(lockSpring);

      const hArr = heightAttr.array;
      for (let iz = 0; iz <= NZ; iz++) {
        const nz = (iz / NZ) * 2 - 1;
        for (let ix = 0; ix <= NX; ix++) {
          const nx = (ix / NX) * 2 - 1;
          const idx = iz * (NX + 1) + ix;
          hArr[idx] = evalWaveHeight(nx, nz, local, lockP);
        }
      }
      heightAttr.needsUpdate = true;

      seaMat.uniforms.uTime.value = local;
      seaMat.uniforms.uSweepZ.value = sweepZ;
      seaMat.uniforms.uLockP.value = lockP;
      seaMat.uniforms.uFade.value = seaFade;

      const scanFade = easeReveal(progress(local, 0.5, 0.5)) * (1 - progress(local, 4.9, 1.0)) * seaFade;
      scanBeamMesh.position.set(0, 0.52, sweepZ);
      scanBeamMat.uniforms.uOpacity.value = 0.22 * scanFade;

      const ringP = progress(local, 4.75, 2.8);
      const ringR = lerp(0.35, 6.2, ease.easeOutExpo(ringP));
      lockRing.scale.set(ringR, ringR, 1);
      lockRing.material.opacity = ringP > 0 && ringP < 1 ? (1 - ringP) * 0.78 * seaFade : 0;

      peakHalo.position.set(PEAK_X, 2.52, PEAK_Z);
      peakHalo.material.opacity = clamp((lockP - 0.3) * 1.6) * (0.64 + 0.08 * beatPulse) * seaFade;
      const hs = 1.38 + 0.18 * beatPulse + 0.08 * Math.sin(local * 4.5);
      peakHalo.scale.set(hs, hs, 1);

      godRayGroup.userData.rayMat.uniforms.uOpacity.value = clamp((lockP - 0.35) * 1.5) * (0.17 + 0.04 * beatPulse) * seaFade;
      godRayGroup.rotation.y = local * 0.14;
    }

    // 3. 持续上升的暖金与亮青景深光斑粒子（贯穿全幕增加流动生命力）
    const bp = bokehPoints.geometry.attributes.position.array;
    for (let i = 0; i < BOKEH_COUNT; i++) {
      const sd = bokehSeeds[i];
      const ang = sd.ang + local * 0.08;
      bp[i * 3] = Math.cos(ang) * sd.rad;
      bp[i * 3 + 1] = ((sd.y0 + local * sd.spdY) % 5.5) - 0.6;
      bp[i * 3 + 2] = Math.sin(ang) * sd.rad * 0.7;
    }
    bokehPoints.geometry.attributes.position.needsUpdate = true;
    bokehPoints.material.opacity = lerp(0.75, 0.42, phase2Mix);

    // 4. 运镜：低掠碧海滑行 → 优雅爬升展示水晶金峰与晨曦天际
    const camPosA = new THREE.Vector3(-4.0, 2.1, 9.6);
    const camPosB = new THREE.Vector3(2.4, 5.1, 10.9);
    const tgtA = new THREE.Vector3(-0.5, 0.55, 0.2);
    const tgtB = new THREE.Vector3(-0.2, 1.65, 0.2);

    const p1 = easeLuxury(progress(local, 0.2, 5.0));
    const p2 = easeLuxury(progress(local, 5.2, 6.2));
    const midPos = camPosA.clone().lerp(new THREE.Vector3(-0.8, 2.9, 10.1), p1);
    const midTgt = tgtA.clone().lerp(new THREE.Vector3(-0.3, 1.45, 0.3), p1);
    camera.position.copy(midPos.lerp(camPosB, p2));
    camera.lookAt(midTgt.lerp(tgtB, p2));

    // 5. 分层无损合成：1) 全屏碧海天际着色器 -> 2) 3D琉璃海浪与金峰 -> 3) 双栏视窗与磨砂公式层
    renderer.autoClear = true;
    renderer.render(bgScene, bgCamera);
    renderer.autoClear = false;
    renderer.clearDepth();
    renderer.render(scene, camera);

    drawOverlayAll(local);
    renderer.clearDepth();
    renderer.render(overlayScene, overlayCamera);
    renderer.autoClear = true;
  },
};
