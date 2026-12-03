// src/scenes/scene03_relativity.js — 第3幕：哥廷根星云极光天穹、鎏金引力漏斗与黄铜双原子钟（44.0s–68.0s）
// 对标《黎曼猜想》科学史诗：满幅哥廷根深海星云极光+顶部斜射丁达尔暖金光束+鎏金引力井+4K地球+精密黄铜蓝宝石双原子钟
import { clamp, progress, ease, lerp } from '/src/kit.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import {
  PALETTE,
  FONTS,
  easeLuxury,
  drawGlassFormulaPlaque,
  drawRoundedRectPath,
  drawTrackedText,
} from '/src/studio/palette.js';
import { loadThreeTexture, loadBlenderPlateFrame, ensurePlateTexture } from '/src/studio/plateLoader.js';
import { drawMuseumGlassCard } from '/src/studio/overlays.js';
import { loadBeatMarkers, getBeatPulse } from '/src/studio/beats.js';

export const manualRender = true;
export let scene = null;

let composer = null;
let bgScene = null;
let bgCamera = null;
let bgPlateMesh = null;
let bgPlateMat = null;
const plateHolder = { plateTex: null };
let hasActivePlate = false;
let skyMat = null;
let funnelMat = null;
let earthMesh = null;
let orbitSat = null;
let errorRing = null;
let errorRingMat = null;
let calibWave = null;
let calibWaveMat = null;

let groundClock = null;
let satClock = null;
let groundDialCtx = null;
let groundDialTex = null;
let satDialCtx = null;
let satDialTex = null;

function buildBrassAtomicClock(THREE, labelColorHex) {
  const group = new THREE.Group();

  const brassMat = new THREE.MeshPhysicalMaterial({
    color: '#E4B354',
    metalness: 0.92,
    roughness: 0.22,
    clearcoat: 0.6,
    emissive: '#5C3B10',
    emissiveIntensity: 0.22,
  });
  const darkBrass = new THREE.MeshStandardMaterial({
    color: '#7A541C',
    metalness: 0.88,
    roughness: 0.34,
  });

  // 双层台阶精密黄铜表壳外圈
  const outerRim = new THREE.Mesh(new THREE.TorusGeometry(2.08, 0.16, 20, 72), brassMat);
  group.add(outerRim);
  const innerRim = new THREE.Mesh(new THREE.TorusGeometry(1.88, 0.06, 16, 72), darkBrass);
  innerRim.position.z = 0.08;
  group.add(innerRim);

  // 12颗立体黄铜表圈卯钉
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const lug = new THREE.Mesh(new THREE.SphereGeometry(0.068, 10, 8), brassMat);
    lug.position.set(Math.cos(a) * 2.08, Math.sin(a) * 2.08, 0.14);
    group.add(lug);
  }

  // 旋转精密机械黄铜齿环（透出经典钟表机械感）
  const gearGroup = new THREE.Group();
  gearGroup.position.z = -0.05;
  const gearRing = new THREE.Mesh(new THREE.TorusGeometry(1.56, 0.05, 10, 48), brassMat);
  gearGroup.add(gearRing);
  for (let i = 0; i < 24; i++) {
    const a = (i / 24) * Math.PI * 2;
    const tooth = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.18, 0.06), brassMat);
    tooth.position.set(Math.cos(a) * 1.65, Math.sin(a) * 1.65, 0);
    tooth.rotation.z = a - Math.PI * 0.5;
    gearGroup.add(tooth);
  }
  group.add(gearGroup);

  // 动态高分辨蓝宝石表盘画布纹理
  const dialCanvas = document.createElement('canvas');
  dialCanvas.width = 512;
  dialCanvas.height = 512;
  const dialCtx = dialCanvas.getContext('2d');
  const dialTex = new THREE.CanvasTexture(dialCanvas);
  dialTex.colorSpace = THREE.SRGBColorSpace;

  const dialFace = new THREE.Mesh(
    new THREE.CircleGeometry(1.94, 64),
    new THREE.MeshBasicMaterial({ map: dialTex })
  );
  dialFace.position.z = 0.02;
  group.add(dialFace);

  // 柔和蓝宝石表镜边缘光环
  const halo = new THREE.Mesh(
    new THREE.RingGeometry(2.20, 2.48, 64),
    new THREE.MeshBasicMaterial({
      color: labelColorHex,
      transparent: true,
      opacity: 0.42,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  halo.position.z = -0.08;
  group.add(halo);

  return { group, gearGroup, dialCtx, dialTex, halo };
}

function drawClockDial(g, { title, valueStr, accentHex, handAngle, subAngle, calibrated = false }) {
  const S = 512;
  const cx = S * 0.5;
  const cy = S * 0.5;
  g.clearRect(0, 0, S, S);

  // 深邃蓝宝石渐变表盘底色（满幅亮透宝石蓝，暗角严守 > RGB 20 绝不死黑）
  const bg = g.createRadialGradient(cx - 50, cy - 60, 24, cx, cy, 250);
  bg.addColorStop(0, '#284B8C');
  bg.addColorStop(0.55, '#193064');
  bg.addColorStop(1, '#142652');
  g.fillStyle = bg;
  g.beginPath();
  g.arc(cx, cy, 254, 0, Math.PI * 2);
  g.fill();

  // 内部微雕同心鎏金纹
  g.strokeStyle = 'rgba(228, 179, 84, 0.35)';
  g.lineWidth = 2;
  g.beginPath();
  g.arc(cx, cy, 224, 0, Math.PI * 2);
  g.stroke();
  g.beginPath();
  g.arc(cx, cy, 172, 0, Math.PI * 2);
  g.stroke();

  // 60格精密刻度 + 12小时鎏金主刻度
  for (let i = 0; i < 60; i++) {
    const a = (i / 60) * Math.PI * 2 - Math.PI * 0.5;
    const major = i % 5 === 0;
    const r0 = major ? 196 : 210;
    const r1 = 224;
    g.strokeStyle = major ? '#FFBE3E' : 'rgba(242, 236, 225, 0.42)';
    g.lineWidth = major ? 4.5 : 1.8;
    g.beginPath();
    g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
    g.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
    g.stroke();
  }

  // 顶部蓝宝石弧光玻璃反光
  const glass = g.createLinearGradient(cx - 160, cy - 220, cx + 80, cy + 40);
  glass.addColorStop(0, 'rgba(255, 255, 255, 0.22)');
  glass.addColorStop(0.45, 'rgba(255, 255, 255, 0.04)');
  glass.addColorStop(1, 'rgba(255, 255, 255, 0)');
  g.fillStyle = glass;
  g.beginPath();
  g.arc(cx, cy, 240, Math.PI * 0.95, Math.PI * 1.95);
  g.fill();

  // 副谐振小表盘
  g.strokeStyle = 'rgba(56, 189, 248, 0.5)';
  g.lineWidth = 2;
  g.beginPath();
  g.arc(cx, cy + 88, 42, 0, Math.PI * 2);
  g.stroke();
  g.strokeStyle = accentHex;
  g.lineWidth = 3;
  g.beginPath();
  g.moveTo(cx, cy + 88);
  g.lineTo(cx + Math.cos(subAngle) * 32, cy + 88 + Math.sin(subAngle) * 32);
  g.stroke();

  // 标题与高精度数值窗
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.font = `600 22px ${FONTS.SANS_ZH}`;
  g.fillStyle = '#F5E4C3';
  g.fillText(title, cx, cy - 102);

  g.font = `700 32px ${FONTS.MONO}`;
  g.fillStyle = calibrated ? '#4FD1C5' : accentHex;
  g.fillText(valueStr, cx, cy - 52);

  // 精密鎏金时针/秒针
  const aMain = handAngle - Math.PI * 0.5;
  g.save();
  g.shadowColor = accentHex;
  g.shadowBlur = 16;
  g.strokeStyle = accentHex;
  g.lineWidth = 6.5;
  g.lineCap = 'round';
  g.beginPath();
  g.moveTo(cx - Math.cos(aMain) * 34, cy - Math.sin(aMain) * 34);
  g.lineTo(cx + Math.cos(aMain) * 168, cy + Math.sin(aMain) * 168);
  g.stroke();
  g.restore();

  // 中心红宝石轴承帽
  g.fillStyle = '#FFBE3E';
  g.beginPath();
  g.arc(cx, cy, 13, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = '#FFFFFF';
  g.beginPath();
  g.arc(cx, cy, 5, 0, Math.PI * 2);
  g.fill();
}

export async function setup({ THREE, renderer, camera, width, height }) {
  await loadBeatMarkers();
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#101D42');

  bgScene = new THREE.Scene();
  bgCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  bgPlateMat = new THREE.MeshBasicMaterial({
    color: 0xffffff,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
  });
  bgPlateMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgPlateMat);
  bgScene.add(bgPlateMesh);

  // 1. 全屏哥廷根深海星云极光天穹 + 顶部暖金丁达尔体积光束（严禁黑底！）
  skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: { uTime: { value: 0 } },
    vertexShader: `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      varying vec3 vDir;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
      }
      float fbm(vec2 p) {
        float v = 0.0, a = 0.5;
        for (int i = 0; i < 5; i++) {
          v += a * noise(p);
          p = p * 2.02 + vec2(2.1, -1.4);
          a *= 0.5;
        }
        return v;
      }
      void main() {
        vec3 d = normalize(vDir);
        vec2 uv = vec2(atan(d.x, -d.z) * 0.85, d.y * 2.2);

        // 真实线性空间哥廷根深海星云藏青蓝 (#182B56 -> #2E4878，经 OutputPass sRGB 转换后稳落 mean_luma 95-115，绝不发白！)
        vec3 baseCol = mix(vec3(0.015, 0.032, 0.095), vec3(0.028, 0.062, 0.165), smoothstep(-0.5, 0.7, d.y));

        // 翠青极光与暮紫星云丝带（线性值精准控亮）
        float n1 = fbm(uv * 1.35 + vec2(uTime * 0.035, 0.0));
        float n2 = fbm(uv * 2.25 - vec2(uTime * 0.025, uTime * 0.015));
        float ribbonA = smoothstep(0.32, 0.78, sin(uv.y * 3.0 + n1 * 4.2) * 0.5 + 0.5);
        float ribbonB = smoothstep(0.38, 0.82, cos(uv.x * 2.1 + uv.y * 2.6 - n2 * 3.8) * 0.5 + 0.5);

        vec3 tealAurora = vec3(0.036, 0.128, 0.185);
        vec3 plumNebula = vec3(0.092, 0.048, 0.168);
        vec3 col = baseCol;
        col = mix(col, tealAurora, ribbonA * 0.54);
        col = mix(col, plumNebula, ribbonB * 0.42);

        // 顶部柔和斜射暖金丁达尔光束（克制线性强度防过曝，避免 pow(0.0) 在 D3D11 HalfFloat 下产生 NaN）
        float beamAxis = d.x * 0.78 - d.y * 0.52;
        float b1a = (beamAxis + 0.12) * 3.8;
        float b2a = (beamAxis - 0.34) * 5.2;
        float b1 = exp(-(b1a * b1a)) * smoothstep(-0.35, 0.55, d.y);
        float b2 = exp(-(b2a * b2a)) * smoothstep(-0.25, 0.65, d.y);
        float shimmer = 0.85 + 0.15 * sin(uTime * 0.9 + n1 * 5.0);
        col += vec3(0.42, 0.30, 0.10) * (b1 * 0.24 + b2 * 0.16) * shimmer;

        // 真实针尖圆形星点（使用 fract 径向距离，100% 彻底消灭原 floor() 整格白色长方形色块！）
        vec2 stGrid = uv * 62.0;
        vec2 cellF = fract(stGrid) - 0.5;
        float sc = hash(floor(stGrid));
        float dotMask = smoothstep(0.11, 0.02, length(cellF));
        float st = step(0.976, sc) * dotMask * (0.65 + 0.35 * sin(uTime * 2.5 + sc * 50.0));
        col += vec3(0.95, 0.88, 0.72) * st * 0.78;

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(220, 36, 24), skyMat));

  // 丰盈冷暖双光环境
  scene.add(new THREE.HemisphereLight('#7DD3FC', '#E4B354', 1.45));
  const keyWarm = new THREE.DirectionalLight('#FFE4A8', 2.4);
  keyWarm.position.set(12, 18, 14);
  scene.add(keyWarm);
  const rimCool = new THREE.DirectionalLight('#38BDF8', 1.6);
  rimCool.position.set(-14, 10, -8);
  scene.add(rimCool);

  // 2. 鎏金与天青色三维曲面时空引力漏斗（绝非黑底细白线，带宝石蓝透光薄膜与鎏金能量流！）
  const fGeo = new THREE.PlaneGeometry(34, 34, 110, 110);
  fGeo.rotateX(-Math.PI * 0.5);
  const pos = fGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    const r = Math.sqrt(x * x + z * z);
    const y = -5.6 / (r + 1.35) + 0.32;
    pos.setY(i, y);
  }
  fGeo.computeVertexNormals();

  funnelMat = new THREE.ShaderMaterial({
    transparent: true,
    side: THREE.DoubleSide,
    depthWrite: false,
    uniforms: {
      uTime: { value: 0 },
      uCalib: { value: 0 },
    },
    vertexShader: `
      varying vec3 vPos;
      varying float vRad;
      void main() {
        vPos = position;
        vRad = length(position.xz);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uCalib;
      varying vec3 vPos;
      varying float vRad;
      void main() {
        float ang = atan(vPos.z, vPos.x);
        // 极坐标等势环 + 径向测地线
        float ring = smoothstep(0.08, 0.0, abs(fract(vRad * 0.58) - 0.5));
        float spoke = smoothstep(0.05, 0.0, abs(fract(ang / 6.283185 * 24.0) - 0.5)) * smoothstep(1.2, 2.5, vRad);
        float grid = max(ring, spoke * 0.85);

        // 向内汇聚的克制鎏金引力势能流动脉冲（线性空间控亮，杜绝网格过曝泛白与 pow(0.0) NaN）
        float flowBase = max(0.0001, sin(vRad * 1.4 + uTime * 2.6) * 0.5 + 0.5);
        float flow = flowBase * flowBase * flowBase * flowBase;
        vec3 membrane = mix(vec3(0.018, 0.055, 0.145), vec3(0.036, 0.115, 0.185), smoothstep(14.0, 2.0, vRad));
        vec3 goldLine = mix(vec3(0.45, 0.30, 0.06), vec3(0.09, 0.38, 0.52), smoothstep(2.0, 12.0, vRad));
        goldLine = mix(goldLine, vec3(0.10, 0.46, 0.42), uCalib * 0.45);

        vec3 col = membrane * 0.65 + goldLine * (grid * 0.78 + flow * 0.18);
        float edgeFade = smoothstep(17.0, 11.0, vRad) * smoothstep(0.8, 1.8, vRad);
        float alpha = (0.34 + grid * 0.48 + flow * 0.12) * edgeFade;
        gl_FragColor = vec4(col, alpha);
      }
    `,
  });
  const funnelMesh = new THREE.Mesh(fGeo, funnelMat);
  funnelMesh.position.y = -2.2;
  scene.add(funnelMesh);

  // 3. 引力井中央 4K 真实纹理蔚蓝地球 + 瑞利大气辉光
  const earthTex = await loadThreeTexture(THREE, '/inputs/assets/earth_day_4k.jpg', { srgb: true });
  const earthMat = new THREE.MeshPhysicalMaterial({
    map: earthTex || null,
    color: earthTex ? '#FFFFFF' : '#2563EB',
    roughness: 0.42,
    metalness: 0.08,
    clearcoat: 0.55,
    emissive: '#103468',
    emissiveIntensity: 0.32,
  });
  earthMesh = new THREE.Mesh(new THREE.SphereGeometry(1.78, 64, 48), earthMat);
  earthMesh.position.set(0, -2.55, 0);
  scene.add(earthMesh);

  // 地球大气蔚蓝发光外圈
  const atmoHalo = new THREE.Mesh(
    new THREE.SphereGeometry(1.94, 48, 32),
    new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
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
        varying vec3 vN;
        varying vec3 vV;
        void main() {
          float rim = max(0.0001, 1.0 - clamp(dot(normalize(vN), normalize(vV)), 0.0, 0.9999));
          float f = pow(rim, 2.8);
          gl_FragColor = vec4(vec3(0.28, 0.78, 1.0), f * 0.85);
        }
      `,
    })
  );
  atmoHalo.position.copy(earthMesh.position);
  scene.add(atmoHalo);

  // 4. 高轨北斗鎏金轨道圈 + 巡航精模小星
  const orbRing = new THREE.Mesh(
    new THREE.TorusGeometry(6.2, 0.042, 16, 128),
    new THREE.MeshBasicMaterial({ color: '#FFBE3E', transparent: true, opacity: 0.82 })
  );
  orbRing.rotation.x = Math.PI * 0.5;
  orbRing.position.y = -1.65;
  scene.add(orbRing);

  orbitSat = new THREE.Group();
  const satBus = new THREE.Mesh(
    new THREE.CylinderGeometry(0.22, 0.22, 0.34, 8),
    new THREE.MeshStandardMaterial({ color: '#E4B354', metalness: 0.9, roughness: 0.25, emissive: '#6E4614', emissiveIntensity: 0.4 })
  );
  orbitSat.add(satBus);
  const satWing = new THREE.Mesh(
    new THREE.BoxGeometry(1.55, 0.04, 0.36),
    new THREE.MeshStandardMaterial({ color: '#1E5BB8', metalness: 0.7, roughness: 0.18, emissive: '#1D4ED8', emissiveIntensity: 0.45 })
  );
  orbitSat.add(satWing);
  scene.add(orbitSat);

  // 5. 11.84 km/d 误差漂移绯红环 & 出厂预调校准鎏金脉冲环
  errorRingMat = new THREE.MeshBasicMaterial({
    color: '#F43F5E',
    transparent: true,
    opacity: 0.0,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  errorRing = new THREE.Mesh(new THREE.RingGeometry(2.6, 3.15, 96), errorRingMat);
  errorRing.rotation.x = -Math.PI * 0.5;
  errorRing.position.y = -2.25;
  scene.add(errorRing);

  calibWaveMat = new THREE.MeshBasicMaterial({
    color: '#4FD1C5',
    transparent: true,
    opacity: 0.0,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  calibWave = new THREE.Mesh(new THREE.RingGeometry(2.8, 3.25, 96), calibWaveMat);
  calibWave.rotation.x = -Math.PI * 0.5;
  calibWave.position.y = -2.18;
  scene.add(calibWave);

  // 6. 上方双座精密黄铜蓝宝石三维原子钟表盘
  const gClk = buildBrassAtomicClock(THREE, '#38BDF8');
  groundClock = gClk;
  groundDialCtx = gClk.dialCtx;
  groundDialTex = gClk.dialTex;
  gClk.group.position.set(-5.6, 2.35, -0.4);
  gClk.group.rotation.y = 0.22;
  scene.add(gClk.group);

  const sClk = buildBrassAtomicClock(THREE, '#FFBE3E');
  satClock = sClk;
  satDialCtx = sClk.dialCtx;
  satDialTex = sClk.dialTex;
  sClk.group.position.set(5.6, 2.35, -0.4);
  sClk.group.rotation.y = -0.22;
  scene.add(sClk.group);

  // 7. MSAA + 克制 UnrealBloom 合成器（严格控 p95 <= 205）
  const rt = new THREE.WebGLRenderTarget(width, height, { samples: 4, type: THREE.HalfFloatType });
  composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(width, height), 0.16, 0.36, 0.90));
  composer.addPass(new OutputPass());
}

export async function prepare(t, meta, ctx) {
  const dur = (meta?.to ?? 68.0) - (meta?.from ?? 44.0);
  const local = clamp(t - (meta?.from ?? 44.0), 0, dur);
  const { img } = await loadBlenderPlateFrame({
    baseDir: '/inputs/cycles_plates/act03_relativity',
    localTime: local,
    duration: 24.0,
    totalFrames: 1440,
    prefix: 'f',
    digits: 4,
    ext: 'jpg',
    startIndex: 1,
  });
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
}

export function renderAt(ctx, local, globalT = local + 44.0) {
  const { THREE, renderer, camera } = ctx;
  if (hasActivePlate) {
    renderer.setRenderTarget(null);
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.autoClear = true;
    renderer.render(bgScene, bgCamera);
    return;
  }
  const t = Math.max(0, local);
  const beatP = getBeatPulse(globalT, 0.28);
  skyMat.uniforms.uTime.value = t;
  funnelMat.uniforms.uTime.value = t;

  earthMesh.rotation.y = 1.6 + t * 0.14;

  // 卫星沿轨道环巡航
  const orbAng = -0.4 + t * 0.38;
  orbitSat.position.set(Math.cos(orbAng) * 6.2, -1.65, Math.sin(orbAng) * 6.2);
  orbitSat.rotation.y = -orbAng;

  // 相对论演进阶段：
  // 0..10s: 广义相对论引力蓝移 +46.35 μs/d
  // 10..15s: 叠加狭义相对论 -6.87 μs/d -> 净快 +39.48 μs/d
  // 15..19.5s: 未校准日误差扩张 11.84 km/d 绯红环
  // 19.5..24s: 出厂预调 -4.57×10^-10 鎏金/翠青精准校准归零！
  const calibProg = easeLuxury(progress(t, 19.2, 2.2));
  funnelMat.uniforms.uCalib.value = calibProg;

  let satValStr = '+46.35 μs/d';
  let satAccent = '#38BDF8';
  let satSpeedMul = 1.38;
  if (t >= 10.5 && t < 19.2) {
    satValStr = '+39.48 μs/d';
    satAccent = '#FFBE3E';
    satSpeedMul = 1.28;
  } else if (t >= 19.2) {
    satValStr = '0.00 μs/d';
    satAccent = '#4FD1C5';
    satSpeedMul = 1.0;
  }

  // 双原子钟表盘动态绘制 + 齿轮精密啮合旋转
  groundClock.gearGroup.rotation.z = -t * 0.35;
  satClock.gearGroup.rotation.z = -t * 0.35 * satSpeedMul;
  groundClock.group.position.y = 2.35 + Math.sin(t * 0.9) * 0.08 + beatP * 0.04;
  satClock.group.position.y = 2.35 + Math.cos(t * 0.9) * 0.08 + beatP * 0.04;
  groundClock.halo.material.opacity = 0.16 + beatP * 0.10;
  satClock.halo.material.opacity = 0.18 + beatP * 0.10;

  drawClockDial(groundDialCtx, {
    title: '地面基准原子钟',
    valueStr: '0.00 μs/d',
    accentHex: '#38BDF8',
    handAngle: t * 0.65,
    subAngle: t * 3.2,
    calibrated: false,
  });
  groundDialTex.needsUpdate = true;

  drawClockDial(satDialCtx, {
    title: '北斗三号星载原子钟',
    valueStr: satValStr,
    accentHex: satAccent,
    handAngle: t * 0.65 * satSpeedMul,
    subAngle: t * 3.2 * satSpeedMul,
    calibrated: t >= 19.2,
  });
  satDialTex.needsUpdate = true;

  // 11.84 km/d 误差环显现与校准坍缩
  const errIn = easeLuxury(progress(t, 14.5, 1.5));
  const errFade = 1 - calibProg;
  errorRingMat.opacity = errIn * errFade * 0.78;
  const errScale = lerp(1.0, 1.85, errIn) * lerp(1.0, 0.58, calibProg);
  errorRing.scale.setScalar(errScale);

  calibWaveMat.opacity = calibProg * (0.45 + 0.35 * Math.sin(t * 4.5));
  calibWave.scale.setScalar(lerp(1.9, 1.0, calibProg));

  // 沉稳优雅环绕推镜（始终将双黄铜钟表与鎏金引力漏斗稳居视觉黄金区）
  const camAng = Math.sin(t * 0.14) * 0.18;
  const camR = lerp(14.8, 13.6, easeLuxury(clamp(t / 24.0)));
  camera.fov = 46;
  camera.position.set(Math.sin(camAng) * camR, lerp(3.4, 2.8, clamp(t / 24.0)), Math.cos(camAng) * camR);
  camera.lookAt(0, 0.15, 0);
  camera.updateProjectionMatrix();

  composer.render();
}

export function renderOverlay(g, ctx, local) {
  const { width: W } = ctx;
  const t = Math.max(0, local);
  const fAlpha = easeLuxury(progress(t, 0.6, 1.0)) * (1 - progress(t, 22.8, 0.9));

  // 顶部中央双层磨砂光学玻璃相对论公式牌
  drawGlassFormulaPlaque(
    g,
    [
      '(',
      { frac: [['Δ', { t: 'f', italic: true }], [{ t: 'f', italic: true }, { sub: '0' }]] },
      ')',
      { sub: 'rel', italic: true },
      ' = − ',
      { frac: [[{ t: 'v', italic: true }, { sup: '2' }], ['2', { t: 'c', italic: true }, { sup: '2' }]] },
      ' + ',
      { frac: [[{ t: 'GM', italic: true, color: PALETTE.THEOREM_GOLD }, { sub: 'E', color: PALETTE.THEOREM_GOLD }], [{ t: 'c', italic: true }, { sup: '2' }]] },
      '(',
      { frac: [['1'], [{ t: 'R', italic: true }, { sub: 'E' }]] },
      ' − ',
      { frac: [['1'], [{ t: 'r', italic: true }]] },
      ')',
    ],
    W * 0.5,
    92,
    {
      size: 22,
      theme: 'dark',
      alpha: fAlpha,
      caption: '广义引力蓝移 +46.35 μs/d  ·  狭义动钟变慢 -6.87 μs/d  ·  净快 +39.48 μs/d',
    }
  );

  // Flow 实景底板模式：用两张高定通透磨砂玻璃数字原子钟遥测卡替代旧3D黄铜圆表，保留顶部公式牌
  if (hasActivePlate) {
    const cardAlpha = easeLuxury(progress(t, 0.8, 0.9)) * (1 - progress(t, 23.0, 0.9));
    if (cardAlpha <= 0.01) return;

    const calibProg = easeLuxury(progress(t, 19.2, 2.2));
    const isCalib = t >= 19.2;
    const isNet = t >= 10.5 && t < 19.2;
    const isErrStage = t >= 14.5;

    let satValStr = '+46.35 μs/d';
    let satAccent = '#38BDF8';
    let driftDisplayKm = 11.84;
    if (isNet) {
      satValStr = '+39.48 μs/d';
      satAccent = '#FFBE3E';
    } else if (isCalib) {
      satValStr = '0.00 μs/d';
      satAccent = '#4FD1C5';
      driftDisplayKm = lerp(11.84, 0.0, calibProg);
    }

    // (1) 左侧：地面基准原子钟磨砂玻璃数显卡
    const lx = 64;
    const ly = 216;
    const lw = 356;
    const lh = 178;
    drawMuseumGlassCard(g, lx, ly, lw, lh, {
      radius: 12,
      theme: 'dark',
      alpha: cardAlpha,
      borderColor: 'rgba(56, 189, 248, 0.52)',
    });
    g.save();
    g.globalAlpha = cardAlpha;
    g.fillStyle = '#38BDF8';
    drawRoundedRectPath(g, lx + 16, ly + 18, 3.5, 42, 2);
    g.fill();
    g.textAlign = 'left';
    g.textBaseline = 'top';
    g.font = `600 11.5px ${FONTS.MONO}`;
    g.fillStyle = '#7DD3FC';
    drawTrackedText(g, 'GROUND REFERENCE · 10.23 MHZ', lx + 30, ly + 18, 1.3, 'left');
    g.font = `600 18px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#FFF8EB';
    g.fillText('地面基准原子钟', lx + 30, ly + 38);

    g.font = `700 34px ${FONTS.MONO}`;
    g.fillStyle = '#38BDF8';
    g.fillText('0.00 μs/d', lx + 30, ly + 74);

    // 基准参考稳定脉冲条
    const refBarW = lw - 60;
    g.fillStyle = 'rgba(255, 255, 255, 0.12)';
    drawRoundedRectPath(g, lx + 30, ly + 128, refBarW, 7, 3.5);
    g.fill();
    const refScan = ((t * 0.42) % 1 + 1) % 1;
    const refGrad = g.createLinearGradient(lx + 30, 0, lx + 30 + refBarW, 0);
    refGrad.addColorStop(0, 'rgba(56, 189, 248, 0.25)');
    refGrad.addColorStop(clamp(refScan), '#38BDF8');
    refGrad.addColorStop(1, 'rgba(56, 189, 248, 0.25)');
    g.fillStyle = refGrad;
    drawRoundedRectPath(g, lx + 30, ly + 128, refBarW, 7, 3.5);
    g.fill();

    g.font = `500 12px ${FONTS.MONO}`;
    g.fillStyle = 'rgba(242, 236, 225, 0.78)';
    g.fillText('PROPER TIME BASELINE · 1.0000000000', lx + 30, ly + 146);
    g.restore();

    // (2) 右侧：北斗三号星载原子钟磨砂玻璃数显卡（含频率相位条与 11.84 -> 0.00 km/d 校准状态）
    const rw = 408;
    const rh = 248;
    const rx = W - 64 - rw;
    const ry = 216;
    drawMuseumGlassCard(g, rx, ry, rw, rh, {
      radius: 12,
      theme: 'dark',
      alpha: cardAlpha,
      borderColor: isCalib
        ? 'rgba(79, 209, 197, 0.65)'
        : isErrStage
          ? 'rgba(244, 63, 94, 0.62)'
          : 'rgba(255, 190, 62, 0.56)',
    });
    g.save();
    g.globalAlpha = cardAlpha;
    g.fillStyle = satAccent;
    drawRoundedRectPath(g, rx + 16, ry + 18, 3.5, 42, 2);
    g.fill();
    g.textAlign = 'left';
    g.textBaseline = 'top';
    g.font = `600 11.5px ${FONTS.MONO}`;
    g.fillStyle = PALETTE.THEOREM_GOLD;
    drawTrackedText(g, 'BDS-3 ONBOARD ATOMIC CLOCK · 21,528 KM', rx + 30, ry + 18, 1.2, 'left');
    g.font = `600 18px ${FONTS.SANS_ZH}`;
    g.fillStyle = '#FFF8EB';
    g.fillText('北斗三号星载原子钟', rx + 30, ry + 38);

    g.font = `700 34px ${FONTS.MONO}`;
    g.fillStyle = satAccent;
    g.fillText(satValStr, rx + 30, ry + 72);

    g.font = `500 13px ${FONTS.MONO}`;
    g.fillStyle = '#EAE4D8';
    g.fillText(
      isNet || isCalib
        ? 'GR +46.35 μs/d  ·  SR −6.87 μs/d  ·  NET +39.48 μs/d'
        : 'GR GRAVITATIONAL BLUESHIFT  +46.35 μs/d',
      rx + 30,
      ry + 114
    );

    // 频率相位偏移指示条（校准前频率超前漂移 -> 校准后锁定归零对齐）
    const pBarX = rx + 30;
    const pBarY = ry + 146;
    const pBarW = rw - 60;
    g.font = `600 11px ${FONTS.MONO}`;
    g.fillStyle = 'rgba(242, 236, 225, 0.72)';
    g.fillText('FREQUENCY PHASE SHIFT BAR', pBarX, pBarY - 14);
    g.fillStyle = 'rgba(255, 255, 255, 0.14)';
    drawRoundedRectPath(g, pBarX, pBarY, pBarW, 9, 4.5);
    g.fill();

    // 零点中线刻度
    const midX = pBarX + pBarW * 0.5;
    g.fillStyle = 'rgba(255, 255, 255, 0.55)';
    g.fillRect(midX - 1, pBarY - 3, 2, 15);

    const leadNorm = isCalib ? lerp(0.84, 0.0, calibProg) : isNet ? 0.84 : 0.96;
    const fillW = Math.max(8, pBarW * 0.48 * leadNorm);
    const pGrad = g.createLinearGradient(midX, 0, midX + fillW, 0);
    pGrad.addColorStop(0, isCalib ? '#4FD1C5' : '#38BDF8');
    pGrad.addColorStop(1, isCalib ? '#4FD1C5' : satAccent);
    g.fillStyle = pGrad;
    if (isCalib && calibProg > 0.85) {
      drawRoundedRectPath(g, pBarX, pBarY, pBarW, 9, 4.5);
    } else {
      drawRoundedRectPath(g, midX, pBarY, fillW, 9, 4.5);
    }
    g.fill();

    // 底部集成定位日漂移与出厂预调状态条（11.84 km/d -> 0.00 km/d）
    drawRoundedRectPath(g, pBarX, ry + 172, pBarW, 56, 8);
    g.fillStyle = isCalib
      ? 'rgba(20, 83, 85, 0.42)'
      : isErrStage
        ? 'rgba(136, 19, 55, 0.42)'
        : 'rgba(30, 50, 96, 0.45)';
    g.fill();
    g.strokeStyle = isCalib
      ? 'rgba(79, 209, 197, 0.65)'
      : isErrStage
        ? 'rgba(244, 63, 94, 0.65)'
        : 'rgba(255, 190, 62, 0.40)';
    g.lineWidth = 1.1;
    g.stroke();

    g.font = `700 14.5px ${FONTS.SANS_ZH}`;
    g.fillStyle = isCalib ? '#4FD1C5' : isErrStage ? '#FB7185' : '#FFBE3E';
    g.fillText(
      isCalib
        ? '✓ 出厂预调校准锁定 · 定位误差归零'
        : isErrStage
          ? '⚠ 未校准相对论定位日漂移'
          : '若未预调频偏 · 累计日漂移量',
      pBarX + 12,
      ry + 181
    );

    g.font = `700 16px ${FONTS.MONO}`;
    g.fillStyle = isCalib ? '#FFBE3E' : '#FFFFFF';
    g.fillText(
      isCalib
        ? `Δf/f₀ = −4.57×10⁻¹⁰  ·  ${driftDisplayKm.toFixed(2)} km/d`
        : 'Δd = c·Δt = 11.84 km/d',
      pBarX + 12,
      ry + 203
    );
    g.restore();
    return;
  }

  // 右侧动态相对论校准状态卡片（无Flow底板时保留回退样式，避开底部安全区与双钟本体）
  const tagAlpha = easeLuxury(progress(t, 14.8, 1.0)) * (1 - progress(t, 23.0, 0.8));
  if (tagAlpha > 0.01) {
    const isCalib = t >= 19.2;
    const bx = W - 438;
    const by = 782;
    const bw = 374;
    const bh = 96;
    g.save();
    g.globalAlpha = tagAlpha;
    drawRoundedRectPath(g, bx, by, bw, bh, 10);
    g.fillStyle = 'rgba(16, 29, 66, 0.72)';
    g.fill();
    g.strokeStyle = isCalib ? 'rgba(79, 209, 197, 0.65)' : 'rgba(244, 63, 94, 0.65)';
    g.lineWidth = 1.4;
    g.stroke();

    g.textAlign = 'left';
    g.font = `700 16px ${FONTS.SANS_ZH}`;
    g.fillStyle = isCalib ? '#4FD1C5' : '#FB7185';
    g.fillText(isCalib ? '✓ 出厂预调频偏校准已锁定' : '⚠ 未校准相对论定位日偏差', bx + 18, by + 30);

    g.font = `700 22px ${FONTS.MONO}`;
    g.fillStyle = isCalib ? '#FFBE3E' : '#FFFFFF';
    g.fillText(isCalib ? 'Δf / f₀ = -4.57 × 10⁻¹⁰' : 'Δd = c·Δt = 11.84 km/day', bx + 18, by + 64);
    g.restore();
  }
}
