// src/scenes/scene07_antispoof.js — 第7幕：Blender夕照露天智慧矿山实景 ＋ 北斗四星多普勒几何反欺骗穹顶（140.0s–164.0s）
// 严格对齐 blender/build_mine_3d.py 相机与世界坐标系：Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b)
import { clamp, lerp, smoothstep, progress, mulberry32, ease } from '/src/kit.js';
import { PALETTE, FONTS, easeLuxury, easeReveal, easeDissolve, drawTrackedText } from '/src/studio/palette.js';
import { createRadialParticleTex, createSoftGlowSprite } from '/src/studio/particles.js';
import { loadBlenderPlateFrame, ensurePlateTexture } from '/src/studio/plateLoader.js';
import { drawMuseumGlassCard } from '/src/studio/overlays.js';

const TOTAL_PLATE_FRAMES = 1440;
const SCENE_DURATION = 24.0;
// 与 Blender 28mm / 36mm 水平传感器 16:9 画幅精确一致的垂直 FOV（39.7594°）
const CAM_FOV_DEG = (2 * Math.atan((36.0 / (16.0 / 9.0)) / (2.0 * 28.0)) * 180.0) / Math.PI;

const SPOOF_ARC_COUNT = 14;
const FEATHER_COUNT = 640;

// 天际 4 颗北斗星光体积光柱起点（精准落于画面上方深暮蓝星穹区，穿云直锁露天矿坑主矿卡）
const SAT_SKY_BLENDER = [
  [-36.0, 62.0, 29.0],
  [-11.0, 68.0, 32.0],
  [12.0, 68.0, 31.0],
  [34.0, 60.0, 28.0],
];

// ---------------------------------------------------------------------------
// 1. 与 blender/build_mine_3d.py 逐浮点一致的地形、运矿道路与相机数学函数
// ---------------------------------------------------------------------------
function easeCubicInOut(t) {
  const u = clamp(t);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) * 0.5;
}

function ridgeNoise(x, y) {
  let v = 0;
  v += 1.05 * Math.sin(x * 0.075 + 0.4) * Math.cos(y * 0.068 - 0.6);
  v += 0.62 * Math.sin(x * 0.145 - y * 0.11 + 1.3);
  v += 0.34 * Math.cos(x * 0.24 + y * 0.21 - 0.8);
  v += 0.18 * Math.sin(x * 0.44 - y * 0.39 + 2.1);
  return v;
}

function roadPointB(s) {
  const u = clamp(s);
  const ang = -2.35 + u * 4.55;
  const rEll = lerp(24.5, 11.2, u);
  const x = rEll * 1.18 * Math.cos(ang);
  const y = rEll * 0.92 * Math.sin(ang);
  const tR = clamp((rEll - 7.0) / 27.0);
  const z = -8.2 + tR * 14.5 + 0.15;
  return [x, y, z];
}

const ROAD_SAMPLES = Array.from({ length: 181 }, (_, i) => roadPointB(i / 180));

function cragRidge(x, y) {
  const r1 = 1.0 - Math.abs(Math.sin(x * 0.042 + y * 0.028 + 0.7));
  const r2 = 1.0 - Math.abs(Math.sin(x * 0.088 - y * 0.065 + 1.9));
  const r3 = 1.0 - Math.abs(Math.cos(x * 0.165 + y * 0.145 - 0.4));
  return r1 * r1 * 0.58 + r2 * r2 * 0.28 + r3 * r3 * 0.14;
}

function evalMineZBase(x, y) {
  const ang = Math.atan2(y, x);
  const rEll = Math.hypot(x / 1.18, y / 0.92);
  const rOrg = rEll + 1.10 * Math.sin(ang * 3.0 + 0.55) + 0.55 * Math.cos(ang * 5.0 - 0.9) + 0.38 * ridgeNoise(x, y);

  if (rOrg <= 7.0) {
    return -8.5 + 0.22 * Math.sin(x * 0.32) * Math.cos(y * 0.32);
  }
  if (rOrg <= 33.0) {
    const t = (rOrg - 7.0) / 26.0;
    const stepU = t * 8.0;
    const idx = Math.floor(stepU);
    const frac = stepU - idx;
    const riser = smoothstep(0.62, 0.96, frac);
    const hStair = (idx + riser) / 8.0;
    const zPit = -8.5 + hStair * 14.5;
    const wallRough = 0.16 * ridgeNoise(x * 1.4, y * 1.4) * smoothstep(0.50, 0.96, frac);
    return zPit + wallRough;
  }
  const tRim = clamp((rOrg - 33.0) / 72.0);
  const northMask = smoothstep(-10.0, 22.0, y);
  const passDip = 1.0 - 0.52 * Math.exp(-Math.pow((x + 24.0) / 20.0, 2)) * smoothstep(25.0, 62.0, y);
  const ridge = 0.35 + 0.78 * cragRidge(x, y) + 0.22 * ridgeNoise(x * 0.52, y * 0.52);
  return (6.0 + Math.pow(tRim, 1.20) * 16.5 * ridge * passDip) * northMask + (6.0 - 2.2 * tRim) * (1.0 - northMask);
}

function evalMineZWithRoad(x, y) {
  const z0 = evalMineZBase(x, y);
  const rEll = Math.hypot(x / 1.18, y / 0.92);
  if (rEll > 8.5 && rEll < 28.5) {
    let minD2 = 1e9;
    let bestZ = z0;
    for (let i = 0; i < ROAD_SAMPLES.length; i++) {
      const p = ROAD_SAMPLES[i];
      const dx = x - p[0];
      const dy = y - p[1];
      const d2 = dx * dx + dy * dy;
      if (d2 < minD2) {
        minD2 = d2;
        bestZ = p[2];
      }
    }
    const d = Math.sqrt(minD2);
    if (d < 3.6) {
      const w = 1.0 - smoothstep(1.7, 3.6, d);
      return lerp(z0, bestZ, w);
    }
  }
  return z0;
}

function toThree(THREE, xb, yb, zb) {
  return new THREE.Vector3(xb, zb, -yb);
}

function evalCameraPoseThree(THREE, u) {
  const pA = [-14.0, -29.5, 12.6];
  const pB = [2.5, -31.5, 14.2];
  const pC = [-14.5, -45.0, 20.6];
  const tA = [4.0, 14.0, 7.2];
  const tB = [2.4, 15.0, 6.8];
  const tC = [0.5, 14.0, 7.8];

  let posB, tgtB;
  if (u < 0.54) {
    const k = easeCubicInOut(u / 0.54);
    posB = [lerp(pA[0], pB[0], k), lerp(pA[1], pB[1], k), lerp(pA[2], pB[2], k)];
    tgtB = [lerp(tA[0], tB[0], k), lerp(tA[1], tB[1], k), lerp(tA[2], tB[2], k)];
  } else {
    const k = easeCubicInOut((u - 0.54) / 0.46);
    posB = [lerp(pB[0], pC[0], k), lerp(pB[1], pC[1], k), lerp(pB[2], pC[2], k)];
    tgtB = [lerp(tB[0], tC[0], k), lerp(tB[1], tC[1], k), lerp(tB[2], tC[2], k)];
  }
  return {
    pos: toThree(THREE, posB[0], posB[1], posB[2]),
    tgt: toThree(THREE, tgtB[0], tgtB[1], tgtB[2]),
  };
}

// ---------------------------------------------------------------------------
// 2. 自定义 GLSL 着色器：六边形蜂窝菲涅尔几何护盾穹顶 + 体积星光柱 + 夕照保底着色器
// ---------------------------------------------------------------------------
function createHexShieldMaterial(THREE) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: {
      uTime: { value: 0 },
      uOpacity: { value: 0 },
      uImpactDir: { value: new THREE.Vector3(1, 0, 0) },
      uImpactPulse: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 vNormalW;
      varying vec3 vWorldPos;
      varying vec3 vLocalPos;
      void main() {
        vLocalPos = position;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vNormalW = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uOpacity;
      uniform vec3 uImpactDir;
      uniform float uImpactPulse;
      varying vec3 vNormalW;
      varying vec3 vWorldPos;
      varying vec3 vLocalPos;

      // 程序化六边形晶格距离场
      float hexDist(vec2 p) {
        p = abs(p);
        return max(dot(p, normalize(vec2(1.0, 1.73205))), p.x);
      }

      float hexEdge(vec2 uv) {
        vec2 r = vec2(1.0, 1.73205);
        vec2 h = r * 0.5;
        vec2 a = mod(uv, r) - h;
        vec2 b = mod(uv - h, r) - h;
        vec2 gv = dot(a, a) < dot(b, b) ? a : b;
        float d = 0.5 - hexDist(gv);
        return smoothstep(0.055, 0.012, d);
      }

      void main() {
        vec3 nL = normalize(vLocalPos);
        // 球面六边形蜂窝投影
        vec2 sphUv = vec2(atan(nL.z, nL.x) * 4.2, asin(clamp(nL.y, -1.0, 1.0)) * 5.6);
        float hexLine = hexEdge(sphUv + vec2(uTime * 0.18, 0.0));

        vec3 V = normalize(cameraPosition - vWorldPos);
        float fresnel = pow(clamp(1.0 - abs(dot(normalize(vNormalW), V)), 0.0, 1.0), 2.1);

        // 迎击赤绯欺骗波前处亮起鎏金能量冲击波纹
        float impAlign = max(0.0, dot(nL, normalize(uImpactDir)));
        float impRing = exp(-pow((impAlign - 0.82) / 0.14, 2.0)) * uImpactPulse;

        vec3 colCyan = vec3(0.22, 0.78, 0.98);
        vec3 colGold = vec3(1.00, 0.78, 0.28);
        vec3 col = mix(colCyan, colGold, clamp(0.35 * fresnel + impRing * 0.9, 0.0, 1.0));

        float scanWave = 0.72 + 0.28 * sin(nL.y * 14.0 - uTime * 5.2);
        float groundFade = smoothstep(-0.08, 0.18, nL.y);
        float alpha = (0.14 + 0.78 * hexLine + 0.65 * fresnel + 0.75 * impRing) * scanWave * groundFade * uOpacity;
        gl_FragColor = vec4(col * 1.25, clamp(alpha, 0.0, 0.88));
      }
    `,
  });
}

function createVolumetricBeamMaterial(THREE, colorHex) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: {
      uTime: { value: 0 },
      uColor: { value: new THREE.Color(colorHex) },
      uOpacity: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying vec3 vNormalV;
      varying vec3 vViewPos;
      void main() {
        vUv = uv;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vViewPos = -mv.xyz;
        vNormalV = normalize(normalMatrix * normal);
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      varying vec3 vNormalV;
      varying vec3 vViewPos;
      void main() {
        float edge = pow(abs(dot(normalize(vNormalV), normalize(vViewPos))), 1.75);
        float endFade = smoothstep(0.0, 0.12, vUv.y) * smoothstep(1.0, 0.82, vUv.y);
        float pulse = 0.68 + 0.32 * sin(vUv.y * 28.0 + uTime * 7.5);
        gl_FragColor = vec4(uColor * (1.0 + 0.45 * pulse), edge * endFade * pulse * uOpacity);
      }
    `,
  });
}

function createSunsetFallbackMaterial(THREE) {
  return new THREE.ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    uniforms: { uTime: { value: 0 } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      varying vec2 vUv;
      void main() {
        vec3 top = vec3(0.11, 0.19, 0.36);
        vec3 mid = vec3(0.68, 0.32, 0.28);
        vec3 gold = vec3(0.95, 0.66, 0.31);
        vec3 canyon = vec3(0.55, 0.29, 0.15);
        float h = smoothstep(0.32, 0.56, vUv.y);
        vec3 sky = mix(gold, mix(mid, top, smoothstep(0.55, 0.96, vUv.y)), smoothstep(0.46, 0.80, vUv.y));
        vec3 col = mix(canyon, sky, h);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

// ---------------------------------------------------------------------------
// 3. 顶部高定磨砂玻璃真下标数学铭牌（无框死黑彻底废除，高对比清晰）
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

function drawSubSupMath(g, x, y, size, color, main, sub = '', sup = '', italic = true) {
  g.save();
  g.font = `${italic ? 'italic ' : ''}600 ${size}px ${FONTS.SERIF_EN}`;
  g.fillStyle = color;
  g.textAlign = 'left';
  g.textBaseline = 'alphabetic';
  g.fillText(main, x, y);
  const mw = g.measureText(main).width;
  let maxExtra = 0;
  if (sub) {
    g.font = `600 ${size * 0.62}px ${FONTS.SERIF_EN}`;
    g.fillText(sub, x + mw * 0.95, y + size * 0.24);
    maxExtra = Math.max(maxExtra, g.measureText(sub).width);
  }
  if (sup) {
    g.font = `600 ${size * 0.62}px ${FONTS.SERIF_EN}`;
    g.fillText(sup, x + mw * 0.95, y - size * 0.36);
    maxExtra = Math.max(maxExtra, g.measureText(sup).width);
  }
  g.restore();
  return mw * 0.95 + maxExtra;
}

function drawPlaque(g, cx, topY, w, h, alpha) {
  const x = cx - w * 0.5;
  g.save();
  g.globalAlpha = alpha;
  // 高对比深海蓝磨砂底（rgba(14,24,52,0.84)），在明亮夕照晚霞前始终清晰锐利！
  g.shadowColor = 'rgba(8, 16, 38, 0.45)';
  g.shadowBlur = 22;
  g.shadowOffsetY = 6;
  roundRectPath(g, x, topY, w, h, 12);
  g.fillStyle = 'rgba(14, 24, 52, 0.84)';
  g.fill();
  g.shadowBlur = 0;
  g.shadowOffsetY = 0;
  g.lineWidth = 1.25;
  g.strokeStyle = 'rgba(255, 204, 102, 0.56)';
  g.stroke();

  const sheen = g.createLinearGradient(x + 12, topY, x + w - 12, topY);
  sheen.addColorStop(0, 'rgba(255,255,255,0)');
  sheen.addColorStop(0.5, 'rgba(255,244,218,0.26)');
  sheen.addColorStop(1, 'rgba(255,255,255,0)');
  g.strokeStyle = sheen;
  g.lineWidth = 1.0;
  g.beginPath();
  g.moveTo(x + 12, topY + 1);
  g.lineTo(x + w - 12, topY + 1);
  g.stroke();
  g.restore();
}

let bgScene, bgCamera, bgPlateMesh, bgPlateMat, bgFallbackMesh, bgFallbackMat;
let plateHolder = { plateTex: null };
let hasActivePlate = false;

let scene;
let spoofDome, spoofDomeMat, spoofArcs = [], spooferHalo;
let satBeams = [], satStars = [];
let hexShield, hexShieldMat;
let featherPoints, featherSeeds = [];
let roadRibbon, truckHalos = [];
let towerTipThree;

let overlayScene, overlayCamera, overlayCanvas, overlayCtx, overlayTex, overlayQuad;

function drawOverlayText(local, isBili = false) {
  const g = overlayCtx;
  const W = overlayCanvas.width;
  const H = overlayCanvas.height;
  g.clearRect(0, 0, W, H);
  const cx = W * 0.5;

  // 阶段一A：单天线欺骗共线矢量 e_sp（对齐 146.03s 强拍切入护盾，确保 local=7.0s 时横幅 100% 满不透明！）
  const pA = easeLuxury(progress(local, 0.9, 0.7)) * (1 - easeDissolve(progress(local, 5.4, 0.5)));
  if (pA > 0.01) {
    drawPlaque(g, cx, 44, 720, 86, pA);
    g.save();
    g.globalAlpha = pA;
    const y = 84;
    const size = 24;
    g.textBaseline = 'alphabetic';
    g.textAlign = 'left';
    g.font = `600 ${size}px ${FONTS.SANS_ZH}`;
    const s1 = '山脊单天线欺骗共线矢量 ';
    const s2 = '  ·  伪造波前同向入侵';
    const w1 = g.measureText(s1).width;
    const w2 = g.measureText(s2).width;
    let x = cx - (w1 + 36 + w2) * 0.5;
    g.fillStyle = '#FFFFFF';
    g.fillText(s1, x, y);
    x += w1;
    x += drawSubSupMath(g, x, y, size + 2, '#FF6B81', 'e', 'sp', '', true);
    g.font = `600 ${size}px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#FFF8EB';
    g.fillText(s2, x, y);

    g.font = `600 13px ${FONTS.MONO}`;
    g.fillStyle = '#FFB3C1';
    drawTrackedText(g, 'SINGLE-ANTENNA SDR SPOOFER  ·  COLLINEAR DOPPLER SIGNATURE', cx, y + 30, 1.6, 'center');
    g.restore();
  }

  // 阶段一B：T_d > χ² 几何一致性护盾截断（卡点 local=6.03s 展开，6.6s 起满不透明清晰锐利）
  const pB = easeLuxury(progress(local, 6.03, 0.55)) * (1 - easeDissolve(progress(local, 13.4, 0.7)));
  if (pB > 0.01) {
    drawPlaque(g, cx, 44, 760, 86, pB);
    g.save();
    g.globalAlpha = pB;
    const y = 84;
    const size = 24;
    g.textBaseline = 'alphabetic';
    g.textAlign = 'left';
    g.font = `600 ${size}px ${FONTS.SANS_ZH}`;
    const s1 = 'WLS 多普勒新息残差  ';
    const sMid = '  >  ';
    const s2 = '  ·  北斗几何护盾凌空击碎';
    const w1 = g.measureText(s1).width;
    const wMid = g.measureText(sMid).width;
    const w2 = g.measureText(s2).width;
    let x = cx - (w1 + 32 + wMid + 28 + w2) * 0.5;
    g.fillStyle = '#FFFFFF';
    g.fillText(s1, x, y);
    x += w1;
    x += drawSubSupMath(g, x, y, size + 2, '#38BDF8', 'T', 'd', '', true);
    g.font = `600 ${size}px ${FONTS.SERIF_EN}`;
    g.fillStyle = '#FFBE3E';
    g.fillText(sMid, x, y);
    x += wMid;
    x += drawSubSupMath(g, x, y, size + 2, '#FFBE3E', 'χ', '', '2', false);
    g.font = `600 ${size}px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#FFFFFF';
    g.fillText(s2, x, y);

    g.font = `600 13px ${FONTS.MONO}`;
    g.fillStyle = '#7DD3FC';
    drawTrackedText(g, '4-SATELLITE DIRECTION COSINE SHIELD  ·  MILLISECOND INTERCEPTION', cx, y + 30, 1.6, 'center');
    g.restore();
  }

  // 阶段二：露天智慧矿山全天候护航
  const pC = easeLuxury(progress(local, 14.2, 1.0)) * (1 - easeDissolve(progress(local, 22.8, 1.0)));
  if (pC > 0.01) {
    drawPlaque(g, cx, 44, 740, 74, pC);
    g.save();
    g.globalAlpha = pC;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.font = `500 22px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#FFF8EB';
    g.fillText('露天智慧矿山全天候护航 · 北斗/惯导紧组合精准制导', cx, 72);
    g.font = `600 12px ${FONTS.MONO}`;
    g.fillStyle = '#FFBE3E';
    drawTrackedText(
      g,
      'SMART OPEN-PIT CANYON  ·  BDS-3 / INS TIGHTLY COUPLED CONVOY',
      cx,
      100,
      1.7,
      'center'
    );
    g.restore();
  }

  overlayTex.needsUpdate = true;
}

export default {
  mode: 'three',
  manualRender: true,

  async prepare(t, meta, ctx) {
    const local = Math.max(0, t - (meta?.from ?? 140));
    let { img } = await loadBlenderPlateFrame({
      baseDir: '/inputs/cycles_plates/act07_mine',
      localTime: local,
      duration: SCENE_DURATION,
      totalFrames: TOTAL_PLATE_FRAMES,
      prefix: 'f',
      digits: 4,
      ext: 'jpg',
      startIndex: 1,
    });
    if (!img) {
      ({ img } = await loadBlenderPlateFrame({
        baseDir: '/inputs/blender_renders/act07_mine',
        localTime: local,
        duration: SCENE_DURATION,
        totalFrames: 720,
        prefix: 'f',
        digits: 4,
        ext: 'jpg',
        startIndex: 1,
      }));
    }
    if (img) {
      const tex = ensurePlateTexture(ctx.THREE, plateHolder, img);
      if (bgPlateMat && tex) {
        bgPlateMat.map = tex;
        bgPlateMat.needsUpdate = true;
        hasActivePlate = true;
      }
    } else {
      hasActivePlate = false;
    }
  },

  setup(ctx) {
    const { THREE, width, height } = ctx;

    // 1. 全屏 Blender 实景底板（严格 toneMapped: false 保持 Blender AgX 原生夕照色彩！）
    bgScene = new THREE.Scene();
    bgCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    bgFallbackMat = createSunsetFallbackMaterial(THREE);
    bgFallbackMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgFallbackMat);
    bgScene.add(bgFallbackMesh);

    bgPlateMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
    });
    bgPlateMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgPlateMat);
    bgPlateMesh.visible = false;
    bgScene.add(bgPlateMesh);

    // 2. 与 Blender 相机精准同步的三维全息反欺骗特效层
    scene = this.scene = new THREE.Scene();

    // 右侧山脊钢桁架欺骗塔精确世界坐标（与 build_mine_3d.py v2 100% 锁死）
    const tzBase = evalMineZWithRoad(22.8, 15.0);
    towerTipThree = toThree(THREE, 22.8, 15.0, tzBase + 9.20);

    // 塔顶猩红脉动光核
    spooferHalo = createSoftGlowSprite(THREE, {
      color: 0xf43f5e,
      scale: 4.5,
      opacity: 0.9,
      inner: 'rgba(255,225,230,1)',
      mid: 'rgba(244,63,94,0.6)',
    });
    spooferHalo.position.copy(towerTipThree);
    scene.add(spooferHalo);

    // 单天线赤绯欺骗脉冲穹顶（围绕右侧山脊发射塔脉动扩张）
    spoofDomeMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color('#F43F5E'),
      transparent: true,
      opacity: 0.22,
      wireframe: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    spoofDome = new THREE.Mesh(new THREE.SphereGeometry(1.0, 28, 18), spoofDomeMat);
    spoofDome.position.copy(towerTipThree);
    scene.add(spoofDome);

    // 14 道赤绯共线虚假波前环（沿塔顶 -> 主矿卡 e_sp 推进）
    spoofArcs = [];
    const arcGeo = new THREE.TorusGeometry(1.15, 0.055, 8, 48);
    for (let i = 0; i < SPOOF_ARC_COUNT; i++) {
      const m = new THREE.MeshBasicMaterial({
        color: new THREE.Color('#FB7185'),
        transparent: true,
        opacity: 0.85,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const mesh = new THREE.Mesh(arcGeo, m);
      scene.add(mesh);
      spoofArcs.push({ mesh, mat: m });
    }

    // 天际 4 颗北斗星体与穿透夕照云层的 4 道宽幅体积星光光柱
    satBeams = [];
    satStars = [];
    const beamGeo = new THREE.CylinderGeometry(0.18, 1.35, 1.0, 20, 1, true);
    const beamColors = ['#38BDF8', '#FFBE3E', '#4FD1C5', '#F6AD55'];
    for (let i = 0; i < 4; i++) {
      const pos3 = toThree(THREE, SAT_SKY_BLENDER[i][0], SAT_SKY_BLENDER[i][1], SAT_SKY_BLENDER[i][2]);
      const star = createSoftGlowSprite(THREE, {
        color: i % 2 === 0 ? 0x7dd3fc : 0xffd57e,
        scale: 3.6,
        opacity: 0.92,
        inner: 'rgba(255,253,245,1)',
        mid: i % 2 === 0 ? 'rgba(56,189,248,0.55)' : 'rgba(255,190,62,0.55)',
      });
      star.position.copy(pos3);
      scene.add(star);
      satStars.push({ sprite: star, pos: pos3 });

      const bMat = createVolumetricBeamMaterial(THREE, beamColors[i]);
      const bMesh = new THREE.Mesh(beamGeo, bMat);
      scene.add(bMesh);
      satBeams.push({ mesh: bMesh, mat: bMat, startPos: pos3 });
    }

    // 六边形蜂窝菲涅尔几何护盾穹顶（包裹主无人矿卡）
    hexShieldMat = createHexShieldMaterial(THREE);
    hexShield = new THREE.Mesh(new THREE.SphereGeometry(5.2, 40, 28, 0, Math.PI * 2, 0, Math.PI * 0.62), hexShieldMat);
    scene.add(hexShield);

    // 欺骗红波凌空击碎后爆散的 640 片漫天金色/冰青光羽粒子（fog: false）
    const rndF = mulberry32(747);
    const fPos = new Float32Array(FEATHER_COUNT * 3);
    const fCol = new Float32Array(FEATHER_COUNT * 3);
    featherSeeds = [];
    for (let i = 0; i < FEATHER_COUNT; i++) {
      const ang = rndF() * Math.PI * 2;
      const spd = 1.4 + rndF() * 6.8;
      const vy = 0.8 + rndF() * 5.2;
      featherSeeds.push({
        ox: (rndF() - 0.5) * 3.2,
        oy: (rndF() - 0.5) * 2.2,
        oz: (rndF() - 0.5) * 3.2,
        vx: Math.cos(ang) * spd,
        vy,
        vz: Math.sin(ang) * spd,
        swirl: (rndF() - 0.5) * 1.4,
      });
      const isGold = rndF() > 0.24;
      if (isGold) {
        fCol[i * 3] = 1.0; fCol[i * 3 + 1] = 0.82; fCol[i * 3 + 2] = 0.36;
      } else {
        fCol[i * 3] = 0.25; fCol[i * 3 + 1] = 0.84; fCol[i * 3 + 2] = 0.98;
      }
    }
    const fGeo = new THREE.BufferGeometry();
    fGeo.setAttribute('position', new THREE.BufferAttribute(fPos, 3));
    fGeo.setAttribute('color', new THREE.BufferAttribute(fCol, 3));
    featherPoints = new THREE.Points(
      fGeo,
      new THREE.PointsMaterial({
        size: 0.52,
        map: createRadialParticleTex(THREE, 64),
        vertexColors: true,
        transparent: true,
        opacity: 0,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      })
    );
    scene.add(featherPoints);

    // 螺旋运矿公路鎏金安全航迹丝带（精准贴合 Blender 路面，阶段二全景璀璨显现）
    const rPts3 = [];
    for (let i = 0; i <= 180; i++) {
      const p = ROAD_SAMPLES[i];
      const zR = evalMineZWithRoad(p[0], p[1]) + 0.32;
      rPts3.push(toThree(THREE, p[0], p[1], zR));
    }
    const roadCurve = new THREE.CatmullRomCurve3(rPts3);
    const tubeGeo = new THREE.TubeGeometry(roadCurve, 180, 0.14, 6, false);
    roadRibbon = new THREE.Mesh(
      tubeGeo,
      new THREE.MeshBasicMaterial({
        color: new THREE.Color('#FDE047'),
        transparent: true,
        opacity: 0,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    scene.add(roadRibbon);

    // 3 辆重型无人矿卡顶部 BDS/INS 紧组合导航护航光环
    truckHalos = [];
    const hGeo = new THREE.RingGeometry(1.75, 2.05, 42);
    for (let k = 0; k < 3; k++) {
      const hm = new THREE.MeshBasicMaterial({
        color: new THREE.Color(k === 0 ? '#38BDF8' : '#FFBE3E'),
        transparent: true,
        opacity: 0,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const mesh = new THREE.Mesh(hGeo, hm);
      mesh.rotation.x = -Math.PI * 0.5;
      scene.add(mesh);
      truckHalos.push({ mesh, mat: hm });
    }

    // 3. 顶部磨砂公式叠加层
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

    // 1. 精确同步 Blender 相机（fov=39.7594°, 位置与目标逐帧锁死）
    const u = clamp(local / SCENE_DURATION);
    const { pos: camPos, tgt: camTgt } = evalCameraPoseThree(THREE, u);
    camera.fov = CAM_FOV_DEG;
    camera.near = 0.2;
    camera.far = 400;
    camera.up.set(0, 1, 0);
    camera.position.copy(camPos);
    camera.lookAt(camTgt);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);

    // 同步底板可见性（有 Blender 实景则优先展示，否则夕照着色器无缝保底）
    bgPlateMesh.visible = hasActivePlate;
    bgFallbackMesh.visible = !hasActivePlate;
    bgFallbackMat.uniforms.uTime.value = local;

    // 2. 计算 3 辆矿卡与欺骗塔当前精确三维世界坐标（与 Cycles build_mine_3d_cycles.py / Blender 数学合约 0.00px 锁死！）
    const beatT = ((140.0 + local - 0.675) % 0.79 + 0.79) % 0.79;
    const beatPulse = Math.exp(-beatT / 0.16);
    const truckRanges = [
      [0.76, 0.96],
      [0.56, 0.74],
      [0.42, 0.58],
    ];
    const activeTowerTip = towerTipThree;
    const truckPos3 = truckRanges.map(([s0, s1]) => {
      const s = lerp(s0, s1, u);
      const p = roadPointB(s);
      const z = evalMineZWithRoad(p[0], p[1]) + 1.45;
      return toThree(THREE, p[0], p[1], z);
    });
    const leadPos = truckPos3[0];

    // 3. 欺骗塔赤绯脉冲穹顶与共线伪波前（local 0.4–11.5s）
    const spoofPhaseFade = easeReveal(progress(local, 0.3, 0.8)) * (1 - easeDissolve(progress(local, 10.6, 1.8)));
    const cutP = easeLuxury(progress(local, 7.2, 2.0));
    const eSp = leadPos.clone().sub(activeTowerTip).normalize();
    const beamDist = leadPos.distanceTo(activeTowerTip);
    const shieldRadius = 5.2;
    const stopRatio = clamp((beamDist - shieldRadius) / Math.max(0.1, beamDist));

    spooferHalo.position.copy(activeTowerTip);
    spooferHalo.material.opacity = (0.84 + 0.14 * beatPulse) * (1 - 0.55 * cutP) * spoofPhaseFade;
    spooferHalo.scale.setScalar(3.7 + 1.25 * beatPulse + 0.55 * Math.sin(local * 9.0));

    const domePulse = ((local * 0.55) % 1 + 1) % 1;
    spoofDome.position.copy(activeTowerTip);
    spoofDome.scale.setScalar(1.2 + domePulse * 7.5);
    spoofDomeMat.opacity = Math.sin(domePulse * Math.PI) * 0.24 * (1 - 0.72 * cutP) * spoofPhaseFade;

    const spoofQuat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), eSp);
    for (let i = 0; i < SPOOF_ARC_COUNT; i++) {
      const arc = spoofArcs[i];
      const ph = ((local * 0.44 + i / SPOOF_ARC_COUNT) % 1 + 1) % 1;
      if (cutP > 0.12 && ph > stopRatio) {
        arc.mesh.visible = false;
        continue;
      }
      arc.mesh.visible = spoofPhaseFade > 0.01;
      arc.mesh.position.copy(activeTowerTip).addScaledVector(eSp, ph * beamDist);
      arc.mesh.quaternion.copy(spoofQuat);
      arc.mesh.scale.setScalar(0.45 + ph * 2.15);
      arc.mat.opacity = Math.sin(ph * Math.PI) * 0.84 * spoofPhaseFade * (1 - 0.48 * cutP);
    }

    // 4. 苍穹 4 道北斗体积星光柱锁定主矿卡（local 1.2–23.2s，随节拍柔闪呼吸）
    const beamsFade = easeReveal(progress(local, 1.2, 1.4)) * (1 - progress(local, 22.8, 1.2));
    for (let i = 0; i < 4; i++) {
      const bm = satBeams[i];
      const delta = leadPos.clone().sub(bm.startPos);
      const len = delta.length();
      const dir = delta.clone().normalize();
      bm.mesh.position.copy(bm.startPos).addScaledVector(dir, len * 0.5);
      bm.mesh.scale.set(1, len, 1);
      bm.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
      bm.mat.uniforms.uTime.value = local;
      bm.mat.uniforms.uOpacity.value = (0.15 + 0.13 * cutP + 0.04 * beatPulse) * beamsFade * (1 - 0.45 * progress(local, 14.5, 4.0));
      satStars[i].sprite.material.opacity = (0.82 + 0.14 * beatPulse) * beamsFade;
    }

    // 5. 六边形蜂窝菲涅尔几何护盾穹顶（精准卡点 146.03s 强拍 local=6.03s 展开！）
    const shieldIn = ease.spring(progress(local, 6.03, 1.15), { stiffness: 195, damping: 16 });
    const shieldOut = 1 - easeDissolve(progress(local, 14.8, 2.2));
    const shieldVis = clamp(shieldIn) * shieldOut;
    hexShield.visible = shieldVis > 0.01;
    hexShield.position.copy(leadPos).add(new THREE.Vector3(0, -0.8, 0));
    hexShield.scale.setScalar(0.35 + 0.65 * clamp(shieldIn));
    hexShieldMat.uniforms.uTime.value = local;
    hexShieldMat.uniforms.uOpacity.value = (0.76 + 0.12 * beatPulse) * shieldVis;
    hexShieldMat.uniforms.uImpactDir.value.copy(activeTowerTip).sub(leadPos).normalize();
    hexShieldMat.uniforms.uImpactPulse.value = Math.sin(clamp(progress(local, 6.4, 3.2)) * Math.PI);

    // 6. 凌空击碎的 640 片漫天金色/冰青光羽（local 6.5–12.5s）
    const impactCenter = leadPos.clone().addScaledVector(eSp, -shieldRadius);
    const fP = progress(local, 6.5, 5.8);
    if (fP > 0 && fP < 1) {
      const arr = featherPoints.geometry.attributes.position.array;
      const age = fP * 2.8;
      for (let i = 0; i < FEATHER_COUNT; i++) {
        const sd = featherSeeds[i];
        const driftX = Math.sin(age * 1.8 + sd.swirl) * 0.9;
        arr[i * 3] = impactCenter.x + sd.ox + sd.vx * age + driftX;
        arr[i * 3 + 1] = impactCenter.y + sd.oy + sd.vy * age - 0.42 * age * age;
        arr[i * 3 + 2] = impactCenter.z + sd.oz + sd.vz * age;
      }
      featherPoints.geometry.attributes.position.needsUpdate = true;
      featherPoints.material.opacity = Math.sin(fP * Math.PI) * 0.94;
    } else {
      featherPoints.material.opacity = 0;
    }

    // 7. 阶段二起重机俯瞰（卡点 152.35s 强拍 local=12.35s 展开鎏金航道丝带与 3 车护航光环）
    const convoyIn = easeReveal(progress(local, 12.35, 2.2)) * (1 - progress(local, 23.0, 1.0));
    roadRibbon.material.opacity = 0.46 * convoyIn;
    for (let k = 0; k < 3; k++) {
      const hl = truckHalos[k];
      hl.mesh.position.copy(truckPos3[k]).add(new THREE.Vector3(0, -1.05, 0));
      const pulse = 1.0 + 0.16 * Math.sin(local * 4.5 + k * 2.1);
      hl.mesh.scale.set(pulse, pulse, 1);
      hl.mat.opacity = 0.72 * convoyIn;
      hl.mat.color.set(k === 0 ? '#38BDF8' : '#FFBE3E');
    }

    // 8. 无损分层渲染：1) Blender原生AgX夕照矿山底板 -> 2) 同步3D护盾与体积星光 -> 3) 磨砂公式牌
    renderer.autoClear = true;
    renderer.render(bgScene, bgCamera);
    renderer.autoClear = false;
    renderer.clearDepth();
    renderer.render(scene, camera);

    drawOverlayText(local, ctx?.edition === 'bilibili');
    renderer.clearDepth();
    renderer.render(overlayScene, overlayCamera);
    renderer.autoClear = true;
  },
};
