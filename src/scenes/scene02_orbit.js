// src/scenes/scene02_orbit.js — 第2幕：Blender轨道日出破晓、4K蔚蓝地球与北斗电磁波前（22.0s–44.0s）
// 融合架构：底层无损加载 Blender 4.2 EEVEE Next 1080p@30fps 实景序列（660帧，AgX色彩原样保留）
//          + 上层 Three.js 动态三维 L波段电磁波前（逼近高频冰青蓝移 / 越顶远去琥珀绯红红移）+ 磨砂光学玻璃公式牌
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
let waveMeshes = [];
let beamMesh = null;
let beamMat = null;
let fallbackStars = null;

const PREVIEW_CANDIDATES = [
  { frame: 75, url: '/inputs/blender_renders/act02_orbit/_preview/f0075.jpg' },
  { frame: 290, url: '/inputs/blender_renders/act02_orbit/_preview/f0290.jpg' },
  { frame: 560, url: '/inputs/blender_renders/act02_orbit/_preview/f0560.jpg' },
];

export async function setup({ THREE, width, height }) {
  await loadBeatMarkers();
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#0E1E42');

  // 离屏底板画布（NoColorSpace 避免 ShaderMaterial 裸采样二次 2.2 Gamma 压暗，100% 原样保留 Blender AgX！）
  plateCanvas = document.createElement('canvas');
  plateCanvas.width = width;
  plateCanvas.height = height;
  plateCtx = plateCanvas.getContext('2d');
  plateTex = new THREE.CanvasTexture(plateCanvas);
  plateTex.colorSpace = THREE.NoColorSpace;
  plateTex.minFilter = THREE.LinearFilter;
  plateTex.magFilter = THREE.LinearFilter;
  plateTex.generateMipmaps = false;

  // 背景满幅平面（depthWrite=false, toneMapped=false，100% 保留 Blender 4.2 AgX 实景影调）
  const bgGeo = new THREE.PlaneGeometry(2, 2);
  const bgMat = new THREE.ShaderMaterial({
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
          // 优雅深海破晓降级保底（仅在无序列帧时启用，绝不出现死黑）
          vec3 sky = mix(vec3(0.06, 0.14, 0.34), vec3(0.18, 0.44, 0.72), smoothstep(0.0, 0.85, 1.0 - vUv.y));
          sky += vec3(0.95, 0.65, 0.25) * pow(max(0.0, 1.0 - length(vUv - vec2(0.82, 0.72)) * 1.4), 3.0);
          gl_FragColor = vec4(sky, 1.0);
        }
      }
    `,
  });
  const bgMesh = new THREE.Mesh(bgGeo, bgMat);
  bgMesh.frustumCulled = false;
  bgMesh.renderOrder = -100;
  bgMesh.userData.bgMat = bgMat;
  scene.add(bgMesh);
  fallbackStars = bgMesh;

  // 9层轻薄柔羽化三维 L波段电磁多普勒波前（线宽减薄50%、受控透明度0.26-0.42，透出下方4K地球与北斗精模！）
  waveMeshes = [];
  const arcGeo = new THREE.TorusGeometry(1.0, 0.0085, 12, 96, Math.PI * 1.32);
  const shellGeo = new THREE.RingGeometry(0.955, 1.005, 84, 1, -Math.PI * 0.66, Math.PI * 1.32);
  for (let i = 0; i < 9; i++) {
    const grp = new THREE.Group();
    const wMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.NormalBlending,
      side: THREE.DoubleSide,
      toneMapped: false,
      uniforms: {
        uAlpha: { value: 0.0 },
        uPhase: { value: i / 9 },
      },
      vertexShader: `
        varying vec3 vP;
        void main() {
          vP = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uAlpha;
        uniform float uPhase;
        varying vec3 vP;
        void main() {
          // 右侧(+X)为卫星飞行前沿逼近测站 -> 冰青蓝移 #38BDF8；左侧(-X)为越顶远去 -> 珊瑚绯红红移 #F43F5E
          float side = smoothstep(-0.82, 0.82, normalize(vP).x);
          vec3 redShift = mix(vec3(0.96, 0.28, 0.40), vec3(0.98, 0.66, 0.24), 0.35);
          vec3 blueShift = mix(vec3(0.18, 0.82, 1.0), vec3(0.72, 0.96, 1.0), 0.32);
          vec3 col = mix(redShift, blueShift, side);
          float edgeSoft = smoothstep(0.0, 0.32, 1.0 - abs(normalize(vP).y + 0.15) * 0.48);
          gl_FragColor = vec4(col, uAlpha * edgeSoft);
        }
      `,
    });

    const ring = new THREE.Mesh(arcGeo, wMat);
    ring.rotation.z = -Math.PI * 0.78;
    grp.add(ring);

    const bandMat = wMat.clone();
    const band = new THREE.Mesh(shellGeo, bandMat);
    band.rotation.z = -Math.PI * 0.08;
    grp.add(band);

    scene.add(grp);
    waveMeshes.push({ grp, wMat, bandMat });
  }

  // 对地 L 波段导航下行柔光波束锥（从星体相控阵指向下方弧形地球测站）
  beamMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    toneMapped: false,
    uniforms: {
      uTime: { value: 0 },
      uAlpha: { value: 0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uAlpha;
      varying vec2 vUv;
      void main() {
        float pulse = 0.65 + 0.35 * sin(vUv.y * 26.0 + uTime * 7.5);
        float edge = sin(vUv.x * 3.14159265);
        float vertical = smoothstep(0.0, 0.18, vUv.y) * smoothstep(1.0, 0.15, vUv.y);
        vec3 col = mix(vec3(0.22, 0.78, 1.0), vec3(1.0, 0.82, 0.42), 0.28);
        gl_FragColor = vec4(col, uAlpha * vertical * pow(edge, 1.5) * pulse * 0.55);
      }
    `,
  });
  beamMesh = new THREE.Mesh(new THREE.ConeGeometry(2.2, 6.6, 36, 1, true), beamMat);
  scene.add(beamMesh);
}

export async function prepare(t, meta) {
  const local = clamp(t - meta.from, 0, meta.to - meta.from);
  const dur = meta.to - meta.from;

  // 优先加载 Blender Cycles GPU 光追 + RIFE 60fps 精修序列 (1320 帧)
  let res = await loadBlenderPlateFrame({
    baseDir: '/inputs/cycles_plates/act02_orbit',
    localTime: local,
    duration: dur || 22.0,
    totalFrames: 1320,
    prefix: 'f',
    digits: 4,
    ext: 'jpg',
    startIndex: 1,
  });

  if (res.img) {
    currentPlateImg = res.img;
    return;
  }

  // 保底回退至 Blender 660 帧实景序列
  res = await loadBlenderPlateFrame({
    baseDir: '/inputs/blender_renders/act02_orbit',
    localTime: local,
    duration: dur,
    totalFrames: 660,
    prefix: 'f',
    digits: 4,
    ext: 'jpg',
    startIndex: 1,
  });

  if (res.img) {
    currentPlateImg = res.img;
    return;
  }

  // 全量未出完时自动平滑衔接最邻近预览帧（确保抽帧初审零黑屏）
  const approxFrame = 1 + Math.floor((local / Math.max(0.001, dur)) * 659);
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

export function renderAt(ctx, local, globalT = local + 22.0) {
  const { renderer, camera, width: W, height: H } = ctx;
  const t = Math.max(0, local);
  const beatP = getBeatPulse(globalT, 0.28);
  const bgMat = fallbackStars.userData.bgMat;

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

  // 随 Blender/Cycles 相机视角同步定位卫星屏幕锚点（0..10s 中央微右巡航，10..22s 右上拉远展现全地球电磁波前）
  const pPull = easeLuxury(progress(t, 8.5, 11.5));
  const satAnchorX = lerp(0.15, 0.72, pPull);
  const satAnchorY = lerp(0.45, 1.55, pPull);

  // 对地波束在 2.0s–11.5s 柔和亮起，后半段融入全幅电磁波前
  const beamIn = easeLuxury(progress(t, 1.5, 1.5));
  const beamOut = 1 - progress(t, 10.5, 3.0) * 0.55;
  beamMat.uniforms.uTime.value = t;
  beamMat.uniforms.uAlpha.value = beamIn * beamOut * 0.85;
  beamMesh.position.set(satAnchorX + 0.15, satAnchorY - 3.25, 0.2);
  beamMesh.rotation.z = lerp(-0.14, -0.26, pPull);

  // 9.0s–22.0s：14层半透明三维 L 波段电磁多普勒波前壳（逼近前沿紧密压缩蓝移，尾迹宽阔拉伸红移！）
  const waveGlobal = easeLuxury(progress(t, 8.8, 2.2)) * (1 - progress(t, 21.0, 1.0));
  const vDriftX = 1.48; // 模拟波源向右高速运动导致的波前非对称压缩与拉伸
  const cWave = 2.65;
  const period = 0.48;
  const maxAge = period * waveMeshes.length;

  for (let i = 0; i < waveMeshes.length; i++) {
    const rawAge = (t * 0.95 + i * period) % maxAge;
    const normAge = rawAge / maxAge;
    const rad = 0.42 + rawAge * cWave * 0.65;
    const cx = satAnchorX - vDriftX * rawAge * 0.52;
    const cy = satAnchorY - rawAge * 0.24;
    const fade = Math.pow(clamp(1.0 - normAge), 1.25) * clamp(rawAge / 0.35);

    const w = waveMeshes[i];
    w.grp.position.set(cx, cy, 0.4 - normAge * 0.3);
    w.grp.scale.set(rad, rad * 0.78, 1.0);
    w.grp.rotation.set(0.32, -0.15, -0.18);
    w.wMat.uniforms.uAlpha.value = waveGlobal * fade * (0.34 + beatP * 0.08);
    w.bandMat.uniforms.uAlpha.value = waveGlobal * fade * (0.06 + beatP * 0.02);
  }

  // 直接渲染，避免二次 Tonemapping 改变 Blender AgX 精致影调
  const prevTone = renderer.toneMapping;
  renderer.toneMapping = 0; // NoToneMapping
  renderer.render(scene, camera);
  renderer.toneMapping = prevTone;
}

export function renderOverlay(g, ctx, local) {
  const { width: W } = ctx;
  const t = Math.max(0, local);
  const dur = 22.0;

  // 右上角光学玻璃公式牌（前半段展示轨道速度与轨径比，后半段切换为 L 波段多普勒电磁频移公式）
  const phase2 = easeLuxury(progress(t, 9.6, 1.2));
  const alpha1 = easeLuxury(progress(t, 0.8, 1.0)) * (1 - phase2);
  const alpha2 = phase2 * (1 - progress(t, dur - 1.0, 0.8));

  if (alpha1 > 0.01) {
    drawGlassFormulaPlaque(
      g,
      [
        { t: 'v', italic: true, color: PALETTE.RAYLEIGH_BLUE },
        { sub: 'sat', italic: true, color: PALETTE.RAYLEIGH_BLUE },
        ' = ',
        { t: '√', color: PALETTE.THEOREM_GOLD },
        '(',
        { frac: [[{ t: 'GM', italic: true }, { sub: 'E' }], [{ t: 'R', italic: true }, { sub: 'E' }, ' + ', { t: 'h', italic: true }]] },
        ') = ',
        { t: '3.779 km/s', color: PALETTE.THEOREM_GOLD, weight: 700 },
      ],
      W - 318,
      114,
      {
        size: 22,
        theme: 'dark',
        alpha: alpha1,
        caption: '北斗三号 MEO 轨道高度 h = 21,528 km · 轨径比 r/R_E = 4.38',
      }
    );
  }

  if (alpha2 > 0.01) {
    drawGlassFormulaPlaque(
      g,
      [
        { t: 'f', italic: true, color: PALETTE.SHIFT_CYAN },
        { sub: 'd', italic: true, color: PALETTE.SHIFT_CYAN },
        ' = − ',
        { frac: [[{ t: 'f', italic: true }, { sub: '0' }], [{ t: 'c', italic: true }]] },
        ' · ',
        { t: 'v', italic: true, color: PALETTE.THEOREM_GOLD },
        { sub: 'los', italic: true, color: PALETTE.THEOREM_GOLD },
        '   (',
        { t: 'B1C: 1575.42 MHz', color: PALETTE.TYNDALL_CREAM },
        ')',
      ],
      W - 332,
      114,
      {
        size: 22,
        theme: 'dark',
        alpha: alpha2,
        caption: '星地相对运动引发 L 波段电磁波前蓝移与红移',
      }
    );
  }

  // 左上角波前双色图例微标（仅在波前展开段浮现，极度克制不抢镜）
  if (alpha2 > 0.01) {
    const bx = 64;
    const by = 66;
    g.save();
    g.globalAlpha = alpha2;
    drawRoundedRectPath(g, bx, by, 332, 68, 10);
    g.fillStyle = 'rgba(16, 29, 66, 0.58)';
    g.fill();
    g.strokeStyle = 'rgba(255, 190, 62, 0.38)';
    g.lineWidth = 1.1;
    g.stroke();

    g.fillStyle = '#22D3EE';
    g.beginPath(); g.arc(bx + 22, by + 24, 5, 0, Math.PI * 2); g.fill();
    g.font = `600 13.5px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#E0F7FF';
    g.textAlign = 'left';
    g.fillText('逼近测站侧：电磁波前压缩 · 蓝移 (+Δf)', bx + 36, by + 29);

    g.fillStyle = '#F43F5E';
    g.beginPath(); g.arc(bx + 22, by + 48, 5, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#FFE4E6';
    g.fillText('越顶远去侧：电磁波前拉伸 · 红移 (-Δf)', bx + 36, by + 53);
    g.restore();
  }
}
