// src/scenes/scene05_foursat.js — 第5幕：Blender晨昏三轨星座、穿云体积光柱与跨海大桥三维测速（92.0s–116.0s）
// 融合架构：底层无损加载 Blender 4.2 EEVEE Next 720帧一镜到底实景（星座全景 -> 柔雾霞光穿云俯冲 -> 跨海斜拉大桥与四轮智能车）
//          + 上层 Three.js 方向余弦观测矩阵多面体水晶误差椭球实时坍缩至 1-5 cm/s 光核 + 磨砂光学玻璃公式牌
import { clamp, progress, lerp } from '/src/kit.js';
import {
  PALETTE,
  FONTS,
  easeLuxury,
  drawGlassFormulaPlaque,
  drawRoundedRectPath,
} from '/src/studio/palette.js';
import {
  loadBlenderPlateFrame,
  loadImageCached,
  drawPlateCover,
} from '/src/studio/plateLoader.js';
import { loadBeatMarkers, getBeatPulse } from '/src/studio/beats.js';

export const manualRender = true;
export let scene = null;

let currentPlateImg = null;
let plateCanvas = null;
let plateCtx = null;
let plateTex = null;
let bgMat = null;

let ellipsoidGroup = null;
let outerEllipsoid = null;
let outerMat = null;
let wireEllipsoid = null;
let wireMat = null;
let coreOrb = null;
let coreRing = null;
let carrierRipples = [];

const PREVIEW_CANDIDATES = [
  { frame: 90, url: '/inputs/blender_renders/act05_bridge/_preview/f0090.jpg' },
  { frame: 315, url: '/inputs/blender_renders/act05_bridge/_preview/f0315.jpg' },
  { frame: 555, url: '/inputs/blender_renders/act05_bridge/_preview/f0555.jpg' },
];

export async function setup({ THREE, width, height }) {
  await loadBeatMarkers();
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#14254D');

  plateCanvas = document.createElement('canvas');
  plateCanvas.width = width;
  plateCanvas.height = height;
  plateCtx = plateCanvas.getContext('2d');
  plateTex = new THREE.CanvasTexture(plateCanvas);
  plateTex.colorSpace = THREE.NoColorSpace;
  plateTex.minFilter = THREE.LinearFilter;
  plateTex.magFilter = THREE.LinearFilter;
  plateTex.generateMipmaps = false;

  bgMat = new THREE.ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
    uniforms: {
      uMap: { value: plateTex },
      uHasMap: { value: 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.9999, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uMap;
      uniform float uHasMap;
      varying vec2 vUv;
      void main() {
        if (uHasMap > 0.5) {
          gl_FragColor = texture2D(uMap, vUv);
        } else {
          vec3 col = mix(vec3(0.08, 0.16, 0.36), vec3(0.88, 0.54, 0.28), smoothstep(0.62, 0.12, vUv.y));
          gl_FragColor = vec4(col, 1.0);
        }
      }
    `,
  });
  const bgMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgMat);
  bgMesh.frustumCulled = false;
  bgMesh.renderOrder = -100;
  scene.add(bgMesh);

  // 右侧悬浮三维水晶误差椭球坍缩可视化（展示四星联立方向余弦矩阵实时收敛至 1–5 cm/s 测速光核）
  ellipsoidGroup = new THREE.Group();
  ellipsoidGroup.position.set(4.15, 0.25, 0.0);

  outerMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    toneMapped: false,
    uniforms: {
      uAlpha: { value: 0 },
      uLock: { value: 0 },
    },
    vertexShader: `
      varying vec3 vN;
      varying vec3 vV;
      void main() {
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vN = normalize(normalMatrix * normal);
        vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: `
      uniform float uAlpha;
      uniform float uLock;
      varying vec3 vN;
      varying vec3 vV;
      void main() {
        float fres = pow(1.0 - max(dot(vN, vV), 0.0), 2.8);
        vec3 col = mix(vec3(0.98, 0.68, 0.28), vec3(0.24, 0.86, 1.0), uLock);
        gl_FragColor = vec4(col, (0.06 + fres * 0.30) * uAlpha);
      }
    `,
  });
  outerEllipsoid = new THREE.Mesh(new THREE.IcosahedronGeometry(1.55, 3), outerMat);
  ellipsoidGroup.add(outerEllipsoid);

  wireMat = new THREE.MeshBasicMaterial({
    color: '#FFBE3E',
    wireframe: true,
    transparent: true,
    opacity: 0.0,
    blending: THREE.NormalBlending,
    depthWrite: false,
    toneMapped: false,
  });
  wireEllipsoid = new THREE.Mesh(new THREE.SphereGeometry(1.58, 18, 12), wireMat);
  ellipsoidGroup.add(wireEllipsoid);

  coreOrb = new THREE.Mesh(
    new THREE.SphereGeometry(0.14, 24, 16),
    new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      toneMapped: false,
      uniforms: { uAlpha: { value: 0 } },
      vertexShader: `
        varying vec3 vN;
        varying vec3 vV;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vN = normalize(normalMatrix * normal);
          vV = normalize(-mv.xyz);
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform float uAlpha;
        varying vec3 vN;
        varying vec3 vV;
        void main() {
          float rim = pow(max(dot(vN, vV), 0.0), 1.6);
          gl_FragColor = vec4(vec3(0.45, 0.92, 1.0), (0.18 + rim * 0.55) * uAlpha);
        }
      `,
    })
  );
  ellipsoidGroup.add(coreOrb);

  coreRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.62, 0.025, 12, 64),
    new THREE.MeshBasicMaterial({
      color: '#FFBE3E',
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      toneMapped: false,
    })
  );
  ellipsoidGroup.add(coreRing);

  // 4条精巧方向余弦单位矢量轴（e_1 .. e_4 指向光核，视觉呼应左侧跨海大桥4道卫星光柱）
  const axisDirs = [
    new THREE.Vector3(-0.9, 1.25, 0.35),
    new THREE.Vector3(-0.3, 1.45, -0.4),
    new THREE.Vector3(0.55, 1.35, 0.3),
    new THREE.Vector3(1.15, 1.05, -0.25),
  ];
  axisDirs.forEach((dir, idx) => {
    const pts = [new THREE.Vector3(0, 0, 0), dir.clone().normalize().multiplyScalar(1.95)];
    const lGeo = new THREE.BufferGeometry().setFromPoints(pts);
    const lMat = new THREE.LineBasicMaterial({
      color: idx % 2 === 0 ? '#38BDF8' : '#FFBE3E',
      transparent: true,
      opacity: 0.85,
      toneMapped: false,
    });
    ellipsoidGroup.add(new THREE.Line(lGeo, lMat));
  });
  scene.add(ellipsoidGroup);

  // 19.03 cm 载波相位精细脉冲环（在跨海大桥段浮现于画面中下部与光柱交汇处）
  carrierRipples = [];
  for (let i = 0; i < 4; i++) {
    const rm = new THREE.MeshBasicMaterial({
      color: i % 2 === 0 ? '#38BDF8' : '#FFBE3E',
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    const m = new THREE.Mesh(new THREE.RingGeometry(0.94, 1.0, 64), rm);
    m.rotation.x = Math.PI * 0.36;
    scene.add(m);
    carrierRipples.push({ m, rm });
  }
}

export async function prepare(t, meta) {
  const local = clamp(t - meta.from, 0, meta.to - meta.from);
  const dur = meta.to - meta.from;

  // 优先读取完整 24 秒一镜到底 Cycles 60fps 序列 (1440 帧)，无 Cycles 时回退至 Blender 720 帧原版底板（彻底移除 Flow 硬切分支）
  let res = await loadBlenderPlateFrame({
    baseDir: '/inputs/cycles_plates/act05_bridge',
    localTime: local,
    duration: 24.0,
    totalFrames: 1440,
    prefix: 'f',
    digits: 4,
    ext: 'jpg',
    startIndex: 1,
  });

  if (!res.img) {
    res = await loadBlenderPlateFrame({
      baseDir: '/inputs/blender_renders/act05_bridge',
      localTime: local,
      duration: 24.0,
      totalFrames: 720,
      prefix: 'f',
      digits: 4,
      ext: 'jpg',
      startIndex: 1,
    });
  }

  if (res.img) {
    currentPlateImg = res.img;
    return;
  }

  const approxFrame = 1 + Math.floor((local / Math.max(0.001, dur)) * 719);
  let best = PREVIEW_CANDIDATES[0];
  let bestDist = Infinity;
  for (const cand of PREVIEW_CANDIDATES) {
    const d = Math.abs(cand.frame - approxFrame);
    if (d < bestDist) {
      bestDist = d;
      best = cand;
    }
  }
  currentPlateImg = await loadImageCached(best.url);
}

export function renderAt(ctx, local, globalT = local + 92.0) {
  const { renderer, camera, width: W, height: H } = ctx;
  const t = Math.max(0, local);
  const beatP = getBeatPulse(globalT, 0.28);

  if (currentPlateImg && currentPlateImg.naturalWidth > 0) {
    drawPlateCover(plateCtx, currentPlateImg, W, H, { zoom: 1.0 });
    plateTex.needsUpdate = true;
    bgMat.uniforms.uHasMap.value = 1.0;
  } else {
    bgMat.uniforms.uHasMap.value = 0.0;
  }

  camera.fov = 44;
  camera.position.set(0, 0, 12);
  camera.lookAt(0, 0, 0);
  camera.updateProjectionMatrix();

  // 误差椭球在 12.2s–23.5s（跨海大桥四星锁定时）优雅浮现于右侧并实时坍缩至厘米级测速光核！
  const ellShow = easeLuxury(progress(t, 12.2, 1.4)) * (1 - progress(t, 22.8, 1.0));
  const collapse = easeLuxury(progress(t, 14.0, 6.2));
  ellipsoidGroup.visible = ellShow > 0.01;
  if (ellShow > 0.01) {
    const sx = lerp(1.28, 0.24, collapse);
    const sy = lerp(0.86, 0.22, collapse);
    const sz = lerp(1.08, 0.24, collapse);
    outerEllipsoid.scale.set(sx, sy, sz);
    wireEllipsoid.scale.set(sx * 1.02, sy * 1.02, sz * 1.02);
    ellipsoidGroup.rotation.y = t * 0.55;
    ellipsoidGroup.rotation.x = 0.28 + Math.sin(t * 0.4) * 0.08;

    outerMat.uniforms.uAlpha.value = ellShow * 0.72;
    outerMat.uniforms.uLock.value = collapse;
    wireMat.opacity = ellShow * lerp(0.28, 0.42, collapse);
    wireMat.color.set(collapse > 0.65 ? '#38BDF8' : '#FFBE3E');

    coreOrb.material.uniforms.uAlpha.value = ellShow * (0.35 + collapse * 0.45);
    coreOrb.scale.setScalar(lerp(0.55, 1.05, collapse) * (1.0 + beatP * 0.14));
    coreRing.material.opacity = ellShow * collapse * (0.48 + beatP * 0.18);
    coreRing.rotation.x = t * 1.6;
    coreRing.rotation.y = t * 1.1;
  }

  // 19.03cm 载波相位轻柔涟漪（在跨海大桥阶段呼应智能车接收锁定）
  const ripShow = easeLuxury(progress(t, 13.0, 1.5)) * (1 - progress(t, 22.8, 1.0));
  for (let i = 0; i < carrierRipples.length; i++) {
    const p = ((t * 0.72 + i / carrierRipples.length) % 1);
    const r = 0.45 + p * 2.2;
    const item = carrierRipples[i];
    item.m.position.set(0.35, -1.65, 0.2);
    item.m.scale.setScalar(r);
    item.rm.opacity = ripShow * (1 - p) * 0.42;
  }

  const prevTone = renderer.toneMapping;
  renderer.toneMapping = 0; // 100% 保持 Blender AgX 电影色域
  renderer.render(scene, camera);
  renderer.toneMapping = prevTone;
}

export function renderOverlay(g, ctx, local) {
  const { width: W } = ctx;
  const t = Math.max(0, local);
  const dur = 24.0;

  // 左上角磨砂玻璃公式牌：方向余弦四星联立观测矩阵
  const fAlpha = easeLuxury(progress(t, 0.8, 1.0)) * (1 - progress(t, dur - 0.9, 0.8));
  drawGlassFormulaPlaque(
    g,
    [
      { t: 'z', italic: true, weight: 700, color: PALETTE.SHIFT_CYAN },
      ' = ',
      { t: 'H', italic: true, weight: 700, color: PALETTE.THEOREM_GOLD },
      ' · ',
      { t: 'x', italic: true, weight: 700 },
      { sub: 'v', italic: true },
      ' + ',
      { t: 'ε', italic: true },
      '   |   ',
      { t: 'x', italic: true },
      { sub: 'v', italic: true },
      ' = [',
      { t: 'v', italic: true },
      { sub: 'x' },
      ', ',
      { t: 'v', italic: true },
      { sub: 'y' },
      ', ',
      { t: 'v', italic: true },
      { sub: 'z' },
      ', ',
      { t: 'c·δf', italic: true, color: PALETTE.THEOREM_GOLD },
      ']',
      { sup: 'T' },
    ],
    420,
    108,
    {
      size: 21,
      theme: 'dark',
      alpha: fAlpha,
      hasFrac: false,
      caption: '四星联合加权最小二乘 · 实时解耦本地晶振频漂 δf',
    }
  );

  // 右上角厘米级测速收敛实测遥测微卡（随椭球坍缩动态从 ±1.20 m/s 收敛至 1.8 cm/s！）
  const cardAlpha = easeLuxury(progress(t, 12.2, 1.2)) * (1 - progress(t, dur - 0.9, 0.8));
  if (cardAlpha > 0.01) {
    const collapse = easeLuxury(progress(t, 14.0, 6.2));
    const sigmaCm = lerp(115.0, 1.8, collapse);
    const bx = W - 404;
    const by = 66;
    const bw = 340;
    const bh = 112;

    g.save();
    g.globalAlpha = cardAlpha;
    drawRoundedRectPath(g, bx, by, bw, bh, 10);
    g.fillStyle = 'rgba(16, 29, 66, 0.64)';
    g.fill();
    g.strokeStyle = collapse > 0.7 ? 'rgba(56, 189, 248, 0.65)' : 'rgba(255, 190, 62, 0.55)';
    g.lineWidth = 1.3;
    g.stroke();

    g.textAlign = 'left';
    g.font = `600 13px ${FONTS.MONO}`;
    g.fillStyle = PALETTE.THEOREM_GOLD;
    g.fillText('4-SAT CARRIER DOPPLER · λ = 19.03 CM', bx + 18, by + 26);

    g.font = `700 24px ${FONTS.MONO}`;
    g.fillStyle = collapse > 0.7 ? '#38BDF8' : '#FFFFFF';
    g.fillText(
      sigmaCm >= 10 ? `σ_v = ${(sigmaCm / 100).toFixed(2)} m/s` : `σ_v = ${sigmaCm.toFixed(1)} cm/s`,
      bx + 18,
      by + 62
    );

    // 收敛进度条
    const barW = bw - 36;
    g.fillStyle = 'rgba(255, 255, 255, 0.14)';
    g.fillRect(bx + 18, by + 84, barW, 8);
    const bGrad = g.createLinearGradient(bx + 18, 0, bx + 18 + barW, 0);
    bGrad.addColorStop(0, '#FFBE3E');
    bGrad.addColorStop(1, '#38BDF8');
    g.fillStyle = bGrad;
    g.fillRect(bx + 18, by + 84, barW * clamp(collapse), 8);
    g.restore();
  }
}
