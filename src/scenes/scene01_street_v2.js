// src/scenes/scene01_street_v2.js — 精细车模与立体城市增强版；保留原声波物理、公式、字幕与时间轴
import { clamp, progress, ease, lerp, mulberry32 } from '/src/kit.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  PALETTE,
  FONTS,
  easeLuxury,
  drawGlassFormulaPlaque,
  drawRoundedRectPath,
} from '/src/studio/palette.js';
import { loadBeatMarkers, getBeatPulse } from '/src/studio/beats.js';
import { loadBlenderPlateFrame, ensurePlateTexture } from '/src/studio/plateLoader.js';

// nohud 同时用于 Seedance 输入底板：去除本幕公式、字幕与声波环，不改变正常交付渲染。
const CLEAN_PLATE = new URLSearchParams(window.location.search).get('hud') === '0';

export const manualRender = true;
export let scene = null;

let composer = null;
let bgScene = null;
let bgCamera = null;
let bgPlateMesh = null;
let bgPlateMat = null;
const plateHolder = { plateTex: null };
let hasActivePlate = false;
let legacyGroup = null;
let legacyBg = null;
let legacyFog = null;
let skyMat = null;
let roadMat = null;
let carGroup = null;
let carWheels = [];
let carWheelRadius = 0.34;
let carWheelSpin = 0;
let waveRings = [];
let rainGeo = null;
let rainBase = null;
let stationPulseMat = null;
let stationRing = null;
let bokehSprites = [];

function makeBuildingTexture(seed, styleVariant) {
  const rng = mulberry32(seed);
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 1024;
  const g = c.getContext('2d');

  // 暮蓝钢构混凝土外立面（绝非纯黑）
  const baseGrad = g.createLinearGradient(0, 0, 0, 1024);
  baseGrad.addColorStop(0, styleVariant % 2 === 0 ? '#1C2C4B' : '#223152');
  baseGrad.addColorStop(0.5, '#1A2742');
  baseGrad.addColorStop(1, '#26385C');
  g.fillStyle = baseGrad;
  g.fillRect(0, 0, 512, 1024);

  // 纵向建筑立柱线条
  g.fillStyle = 'rgba(130, 165, 220, 0.14)';
  for (let x = 0; x < 512; x += 64) {
    g.fillRect(x, 0, 4, 1024);
  }

  // 万家灯火暖琥珀/奶油/冰青窗格
  const cols = 8;
  const rows = 26;
  const padX = 10;
  const padY = 10;
  const cw = (512 - padX * (cols + 1)) / cols;
  const ch = (1024 - padY * (rows + 1)) / rows;

  for (let r = 0; r < rows; r++) {
    const floorLitProb = r > rows - 4 ? 0.85 : 0.48 + 0.22 * rng();
    for (let col = 0; col < cols; col++) {
      const wx = padX + col * (cw + padX);
      const wy = padY + r * (ch + padY);
      const roll = rng();
      if (roll < floorLitProb) {
        const wType = rng();
        if (wType < 0.62) {
          g.fillStyle = wType < 0.30 ? '#FFB347' : '#FFD485';
        } else if (wType < 0.84) {
          g.fillStyle = '#FFF0CC';
        } else {
          g.fillStyle = '#5EEAD4';
        }
        g.fillRect(wx, wy, cw, ch);
        // 窗帘/内室明暗层次
        g.fillStyle = 'rgba(22, 35, 59, 0.25)';
        g.fillRect(wx, wy, cw, ch * (0.2 + rng() * 0.35));
      } else {
        g.fillStyle = '#1D2F52';
        g.fillRect(wx, wy, cw, ch);
      }
    }
  }
  return c;
}

function makeNeonSignTexture(text, subText, bgHex, fgHex) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 512;
  const g = c.getContext('2d');
  g.fillStyle = bgHex;
  g.fillRect(0, 0, 256, 512);

  g.strokeStyle = fgHex;
  g.lineWidth = 10;
  g.strokeRect(14, 14, 228, 484);

  g.fillStyle = fgHex;
  g.shadowColor = fgHex;
  g.shadowBlur = 22;
  g.font = `700 62px ${FONTS.SANS_ZH}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';

  const chars = Array.from(text);
  const startY = 230 - ((chars.length - 1) * 76) * 0.5;
  chars.forEach((ch, idx) => {
    g.fillText(ch, 128, startY + idx * 76);
  });

  g.shadowBlur = 8;
  g.font = `600 22px ${FONTS.MONO}`;
  g.fillStyle = '#FFF8EB';
  g.fillText(subText, 128, 456);
  return c;
}

function makeBokehTexture(colorHex) {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 60);
  grad.addColorStop(0, '#FFFFFF');
  grad.addColorStop(0.28, colorHex);
  grad.addColorStop(0.70, colorHex + '55');
  grad.addColorStop(1, colorHex + '00');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return c;
}

export async function setup({ THREE, renderer, camera, width, height }) {
  await loadBeatMarkers();
  scene = new THREE.Scene();
  legacyBg = new THREE.Color('#111C30');
  legacyFog = new THREE.FogExp2('#182943', 0.0058);
  scene.background = legacyBg;
  scene.fog = legacyFog;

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

  // v2 低强度环境反射：让车身清漆、玻璃、轮胎与轮毂有真实明暗，而不是黑盒
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const envTarget = pmrem.fromScene(room, 0.04);
  scene.environment = envTarget.texture;
  scene.environmentIntensity = 0.52;
  room.dispose();
  pmrem.dispose();

  // 1. 全屏暮蓝晚霞雨云天穹着色器（零死黑，底部映射繁华城市暖金光雾）
  skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uTime: { value: 0 },
    },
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
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123); }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
      }
      float fbm(vec2 p) {
        float v = 0.0, a = 0.5;
        for (int i = 0; i < 4; i++) {
          v += a * noise(p);
          p = p * 2.04 + vec2(1.7, -1.2);
          a *= 0.5;
        }
        return v;
      }
      void main() {
        vec3 d = normalize(vDir);
        float h = clamp(d.y * 0.5 + 0.5, 0.0, 1.0);
        // 真实线性空间暮色天空（经 OutputPass sRGB 转换后稳落深暮蓝 #16233B -> 暖金微霞，绝不烧白！）
        vec3 zenith = vec3(0.014, 0.028, 0.072);
        vec3 midSky = vec3(0.032, 0.060, 0.135);
        vec3 horizonGlow = vec3(0.18, 0.088, 0.042);
        vec3 col = mix(horizonGlow, midSky, smoothstep(0.46, 0.72, h));
        col = mix(col, zenith, smoothstep(0.68, 0.98, h));

        // 沿街远方消失点克制暖金城市光雾
        float vanishGlow = pow(max(0.0, dot(normalize(vec3(d.x, max(d.y, -0.05), d.z)), normalize(vec3(0.0, 0.06, -1.0)))), 8.0);
        col += vec3(0.24, 0.12, 0.05) * vanishGlow;
        col += vec3(0.04, 0.16, 0.24) * pow(max(0.0, 1.0 - abs(d.y - 0.12) * 3.5), 2.0) * 0.25;

        // 流动暮色雨云
        vec2 uv = d.xz / (abs(d.y) + 0.28);
        float c1 = fbm(uv * 1.45 + vec2(uTime * 0.05, -uTime * 0.03));
        float c2 = fbm(uv * 2.8 - vec2(uTime * 0.04, uTime * 0.02));
        float clouds = smoothstep(0.34, 0.78, c1 * 0.65 + c2 * 0.35);
        vec3 cloudCol = mix(vec3(0.055, 0.095, 0.19), vec3(0.26, 0.16, 0.085), smoothstep(0.75, 0.48, h));
        col = mix(col, cloudCol, clouds * 0.46 * smoothstep(0.42, 0.62, h));

        // 圆形精细高空星点
        vec2 sUv = uv * 95.0;
        float starCell = hash(floor(sUv));
        float starDot = smoothstep(0.16, 0.02, length(fract(sUv) - 0.5)) * step(0.992, starCell) * smoothstep(0.65, 0.92, h);
        col += vec3(0.75, 0.85, 1.0) * starDot * 0.65;

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(240, 36, 24), skyMat));

  // v2 提高主体可读性，仍保持暮色冷暖关系
  scene.add(new THREE.HemisphereLight('#668CC8', '#9A6842', 0.82));
  const dirWarm = new THREE.DirectionalLight('#FFBA78', 0.88);
  dirWarm.position.set(-14, 24, -45);
  scene.add(dirWarm);
  const dirCool = new THREE.DirectionalLight('#75CFFF', 0.92);
  dirCool.position.set(18, 16, 15);
  scene.add(dirCool);
  const carRimLight = new THREE.DirectionalLight('#D6E9FF', 0.72);
  carRimLight.position.set(-8, 10, 22);
  scene.add(carRimLight);

  // 2. 湿润积水柏油路面镜面流光着色器（真实线性空间深暮蓝 #162642 湿沥青，精准控光绝不烧白！）
  roadMat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uCarZ: { value: -55 },
    },
    vertexShader: `
      varying vec3 vWorldPos;
      varying vec2 vUv;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uCarZ;
      varying vec3 vWorldPos;
      varying vec2 vUv;

      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
      }

      void main() {
        vec2 p = vWorldPos.xz;
        float n1 = noise(p * 0.42);
        float n2 = noise(p * 1.95 + vec2(0.0, uTime * 0.15));
        float wetness = smoothstep(0.28, 0.72, n1 * 0.7 + n2 * 0.3);

        // 深邃暮蓝湿润柏油基底（线性 0.012-0.032 -> sRGB #162642，层次高级绝不发白！）
        vec3 asphalt = mix(vec3(0.011, 0.022, 0.052), vec3(0.022, 0.044, 0.095), wetness);

        // 路缘石与双黄/白车道标线
        float centerLine = smoothstep(0.18, 0.06, abs(abs(p.x) - 0.24));
        float laneDash = smoothstep(0.14, 0.05, abs(abs(p.x) - 4.2)) * step(0.45, fract(p.y * 0.12));
        float curb = smoothstep(0.35, 0.0, abs(abs(p.x) - 9.8));
        asphalt = mix(asphalt, vec3(0.32, 0.20, 0.04), centerLine * 0.85);
        asphalt = mix(asphalt, vec3(0.22, 0.30, 0.42), laneDash * 0.55);
        asphalt = mix(asphalt, vec3(0.06, 0.11, 0.20), curb * 0.5);

        // 沿街周期路灯暖琥珀克制镜面倒影
        float lampPeriod = mod(p.y + 9.0, 18.0) - 9.0;
        float lampX = min(abs(p.x - 8.2), abs(p.x + 8.2));
        float lampRefl = exp(-lampX * 0.42) * exp(-abs(lampPeriod) * 0.28) * (0.45 + 0.55 * wetness);
        asphalt += vec3(0.34, 0.16, 0.035) * lampRefl;

        // 两侧霓虹招牌克制镜面流光反射
        float neonWave = sin(p.y * 0.18 + n2 * 2.2) * 0.5 + 0.5;
        float sideGlow = smoothstep(4.2, 9.6, abs(p.x)) * (0.35 + 0.45 * wetness);
        vec3 neonCol = mix(vec3(0.03, 0.20, 0.28), vec3(0.28, 0.04, 0.09), neonWave);
        asphalt += neonCol * sideGlow * 0.48;

        // 疾驰车身前照冰青光与绯红尾灯的清晰水面拉长倒影（不再冲白！）
        float dz = p.y - uCarZ;
        float carHeadRefl = exp(-abs(p.x) * 0.55) * exp(-max(0.0, dz) * 0.10) * step(-1.5, dz) * exp(-max(0.0, -dz) * 1.0);
        float carTailRefl = exp(-abs(p.x) * 0.58) * exp(-max(0.0, -dz) * 0.11) * step(-1.5, -dz) * exp(-max(0.0, dz) * 1.0);
        asphalt += vec3(0.06, 0.26, 0.38) * carHeadRefl;
        asphalt += vec3(0.32, 0.04, 0.07) * carTailRefl;

        // 积水雨滴细微涟漪高光
        vec2 cell = floor(p * 1.15);
        vec2 f = fract(p * 1.15) - 0.5;
        float tRip = fract(uTime * 1.6 + hash(cell) * 6.28);
        float ring = smoothstep(0.045, 0.0, abs(length(f) - tRip * 0.45)) * (1.0 - tRip) * wetness;
        asphalt += vec3(0.14, 0.24, 0.34) * ring * 0.35;

        // 远景柔雾融入（克制在柔和暖暮调，绝不发白）
        float fogDist = smoothstep(32.0, 148.0, -p.y);
        asphalt = mix(asphalt, vec3(0.14, 0.095, 0.085), fogDist * 0.55);

        gl_FragColor = vec4(asphalt, 1.0);
      }
    `,
  });
  const road = new THREE.Mesh(new THREE.PlaneGeometry(24, 260), roadMat);
  road.rotation.x = -Math.PI * 0.5;
  road.position.set(0, 0, -55);
  scene.add(road);

  // 两侧湿润人行道
  const walkMat = new THREE.MeshStandardMaterial({ color: '#243658', roughness: 0.32, metalness: 0.25 });
  for (const sx of [-13.5, 13.5]) {
    const sw = new THREE.Mesh(new THREE.BoxGeometry(6.5, 0.28, 260), walkMat);
    sw.position.set(sx, 0.14, -55);
    scene.add(sw);
  }

  // 3. v2 立体城市：真实窗框/楼层线/商铺玻璃/屋顶设备，实例化控制绘制开销
  const rng = mulberry32(20260101);
  const bldgMats = [];
  for (let i = 0; i < 6; i++) {
    const tex = new THREE.CanvasTexture(makeBuildingTexture(500 + i * 73, i));
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    bldgMats.push(new THREE.MeshStandardMaterial({
      map: tex,
      emissiveMap: tex,
      emissive: new THREE.Color('#F3C98B'),
      emissiveIntensity: 0.17,
      roughness: 0.52,
      metalness: 0.20,
    }));
  }

  const signSpecs = [
    ['声波共振', '440 HZ', '#0F2544', '#22D3EE'],
    ['多普勒', 'DOPPLER', '#341522', '#F43F5E'],
    ['不夜光澜', 'WAVEFRONT', '#2E2012', '#FFB347'],
    ['星尘标尺', 'BDS-3', '#102A3A', '#38BDF8'],
  ];
  const signMats = signSpecs.map(([t1, t2, bg, fg]) => {
    const tx = new THREE.CanvasTexture(makeNeonSignTexture(t1, t2, bg, fg));
    tx.colorSpace = THREE.SRGBColorSpace;
    return new THREE.MeshStandardMaterial({ map: tx, emissiveMap: tx, emissive: new THREE.Color(fg), emissiveIntensity: 0.26, roughness: 0.42 });
  });

  const boxBuckets = { fins: [], bands: [], curbs: [], studs: [], crosswalk: [] };
  const queueBox = (bucket, x, y, z, sx, sy, sz) => {
    const m = new THREE.Matrix4();
    m.compose(new THREE.Vector3(x, y, z), new THREE.Quaternion(), new THREE.Vector3(sx, sy, sz));
    bucket.push(m);
  };
  const flushBoxes = (bucket, material) => {
    if (!bucket.length) return;
    const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, bucket.length);
    bucket.forEach((m, i) => mesh.setMatrixAt(i, m));
    mesh.instanceMatrix.needsUpdate = true;
    scene.add(mesh);
  };
  const finMat = new THREE.MeshStandardMaterial({ color: '#344866', metalness: 0.58, roughness: 0.38 });
  const bandMat = new THREE.MeshStandardMaterial({ color: '#283A55', metalness: 0.34, roughness: 0.48 });
  const podiumMat = new THREE.MeshStandardMaterial({ color: '#17283D', metalness: 0.42, roughness: 0.38 });
  const shopMat = new THREE.MeshPhysicalMaterial({ color: '#24485D', emissive: '#2C8191', emissiveIntensity: 0.16, metalness: 0.25, roughness: 0.18, clearcoat: 0.9 });

  for (let row = 0; row < 22; row++) {
    const zPos = 42 - row * 11.5;
    for (const side of [-1, 1]) {
      const bw = 7.5 + rng() * 5.0;
      const bd = 8.2 + rng() * 3.0;
      const bh = 22 + rng() * 34;
      const bx = side * (12.8 + bw * 0.5);
      const mat = bldgMats[(row + (side > 0 ? 3 : 0)) % bldgMats.length];
      const b = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), mat);
      b.position.set(bx, bh * 0.5, zPos);
      scene.add(b);

      const podium = new THREE.Mesh(new THREE.BoxGeometry(bw + 0.24, 2.9, bd + 0.24), podiumMat);
      podium.position.set(bx, 1.45, zPos);
      scene.add(podium);
      const shopSide = new THREE.Mesh(new THREE.BoxGeometry(0.09, 2.35, bd * 0.80), shopMat);
      shopSide.position.set(side * 12.66, 1.42, zPos);
      scene.add(shopSide);
      const shopFront = new THREE.Mesh(new THREE.BoxGeometry(bw * 0.80, 2.35, 0.09), shopMat);
      shopFront.position.set(bx, 1.42, zPos + bd * 0.5 + 0.05);
      scene.add(shopFront);
      for (let sf = 0; sf < 6; sf++) {
        const sz = zPos - bd * 0.4 + sf * bd * 0.16;
        queueBox(boxBuckets.fins, side * 12.58, 1.42, sz, 0.12, 2.38, 0.055);
      }
      for (let sf = 0; sf < 6; sf++) {
        const sx = bx - bw * 0.4 + sf * bw * 0.16;
        queueBox(boxBuckets.fins, sx, 1.42, zPos + bd * 0.5 + 0.11, 0.055, 2.38, 0.12);
      }

      for (let f = 0; f < 8; f++) {
        const fz = zPos - bd * 0.5 + (f + 0.5) * bd / 8;
        queueBox(boxBuckets.fins, side * 12.70, bh * 0.52, fz, 0.15, bh * 0.90, 0.08);
      }
      for (let f = 0; f < 7; f++) {
        const fx = bx - bw * 0.5 + (f + 0.5) * bw / 7;
        queueBox(boxBuckets.fins, fx, bh * 0.52, zPos + bd * 0.5 + 0.055, 0.08, bh * 0.90, 0.15);
      }
      for (let fy = 3.25; fy < bh - 0.8; fy += 3.15) {
        queueBox(boxBuckets.bands, side * 12.68, fy, zPos, 0.14, 0.065, bd + 0.08);
        queueBox(boxBuckets.bands, bx, fy, zPos + bd * 0.5 + 0.06, bw, 0.065, 0.14);
      }

      const trimCol = (row + (side > 0 ? 1 : 0)) % 2 === 0 ? '#5DADBB' : '#C6955D';
      const trim = new THREE.Mesh(new THREE.BoxGeometry(bw + 0.12, 0.10, bd + 0.12), new THREE.MeshStandardMaterial({ color: trimCol, emissive: trimCol, emissiveIntensity: 0.22, roughness: 0.36 }));
      trim.position.set(bx, bh + 0.04, zPos);
      scene.add(trim);
      if (row % 3 === 0) {
        const roof = new THREE.Mesh(new THREE.BoxGeometry(bw * 0.34, 1.25, bd * 0.36), bandMat);
        roof.position.set(bx, bh + 0.63, zPos);
        scene.add(roof);
        const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.07, 3.2, 10), finMat);
        antenna.position.set(bx, bh + 2.2, zPos);
        scene.add(antenna);
      }

      if (row % 2 === 0 && row < 19) {
        const sm = signMats[(row / 2 + (side > 0 ? 2 : 0)) % signMats.length];
        const sign = new THREE.Mesh(new THREE.BoxGeometry(0.26, 5.8, 1.85), sm);
        sign.position.set(side * 11.55, 7.8 + (row % 3) * 3.2, zPos + 1.2);
        scene.add(sign);
      }
    }
  }

  for (let z = -142; z <= 54; z += 2.0) {
    for (const side of [-1, 1]) queueBox(boxBuckets.curbs, side * 10.12, 0.16, z, 0.34, 0.26, 1.88);
  }
  for (let z = -138; z <= 54; z += 6.0) {
    for (const side of [-1, 1]) queueBox(boxBuckets.studs, side * 4.2, 0.055, z, 0.13, 0.055, 0.24);
  }
  for (let x = -7.2; x <= 7.2; x += 1.6) queueBox(boxBuckets.crosswalk, x, 0.018, 6.0, 0.88, 0.018, 2.2);
  flushBoxes(boxBuckets.fins, finMat);
  flushBoxes(boxBuckets.bands, bandMat);
  flushBoxes(boxBuckets.curbs, new THREE.MeshStandardMaterial({ color: '#536075', roughness: 0.72, metalness: 0.08 }));
  flushBoxes(boxBuckets.studs, new THREE.MeshStandardMaterial({ color: '#C6EFFF', emissive: '#70DDF2', emissiveIntensity: 0.55, roughness: 0.24 }));
  flushBoxes(boxBuckets.crosswalk, new THREE.MeshStandardMaterial({ color: '#A9B6C4', roughness: 0.68, metalness: 0.04 }));

  // 高架连廊：细钢梁、玻璃栏板与克制灯带，不再是一根发光粗方块
  const bridgeMat = new THREE.MeshStandardMaterial({ color: '#304665', roughness: 0.34, metalness: 0.62 });
  const bridgeGlass = new THREE.MeshPhysicalMaterial({ color: '#6089A5', transparent: true, opacity: 0.30, roughness: 0.16, metalness: 0.18, depthWrite: false });
  for (const bz of [-36, -82]) {
    const br = new THREE.Mesh(new THREE.BoxGeometry(26, 1.35, 3.2), bridgeMat);
    br.position.set(0, 14.2, bz);
    scene.add(br);
    for (const rz of [-1.45, 1.45]) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(25.4, 1.05, 0.08), bridgeGlass);
      rail.position.set(0, 15.25, bz + rz);
      scene.add(rail);
      for (let x = -12; x <= 12; x += 2.0) {
        const post = new THREE.Mesh(new THREE.BoxGeometry(0.07, 1.25, 0.09), bridgeMat);
        post.position.set(x, 15.15, bz + rz);
        scene.add(post);
      }
    }
    const strip = new THREE.Mesh(new THREE.BoxGeometry(25.6, 0.08, 3.25), new THREE.MeshStandardMaterial({ color: bz === -36 ? '#62B7C7' : '#C79B61', emissive: bz === -36 ? '#22D3EE' : '#FFB347', emissiveIntensity: 0.35 }));
    strip.position.set(0, 13.54, bz);
    scene.add(strip);
  }

  // 街灯与低强度体积光锥
  const poleMat = new THREE.MeshStandardMaterial({ color: '#667A97', metalness: 0.78, roughness: 0.28 });
  const bulbMat = new THREE.MeshStandardMaterial({ color: '#FFE3AB', emissive: '#FFD080', emissiveIntensity: 1.1, roughness: 0.25 });
  const coneMat = new THREE.MeshBasicMaterial({
    color: '#FFB347', transparent: true, opacity: 0.025, depthWrite: false,
    blending: THREE.NormalBlending, side: THREE.DoubleSide,
  });
  for (let lz = 42; lz >= -126; lz -= 18) {
    for (const side of [-1, 1]) {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.12, 7.2, 16), poleMat);
      pole.position.set(side * 9.8, 3.6, lz);
      scene.add(pole);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.09, 0.09), poleMat);
      arm.position.set(side * 8.8, 7.1, lz);
      scene.add(arm);
      const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.20, 0.16, 18), poleMat);
      shade.position.set(side * 7.8, 7.08, lz);
      scene.add(shade);
      const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.17, 16, 10), bulbMat);
      bulb.position.set(side * 7.8, 6.98, lz);
      scene.add(bulb);
      const cone = new THREE.Mesh(new THREE.ConeGeometry(3.0, 7.0, 24, 1, true), coneMat);
      cone.position.set(side * 7.8, 3.5, lz);
      scene.add(cone);
    }
  }

  // 4. 远景城市柔焦散景大光斑（Bokeh Orbs，提升电影镜头感）
  bokehSprites = [];
  const bokehCols = ['#FFB347', '#22D3EE', '#F43F5E', '#FFE6B0'];
  const bokehTexs = bokehCols.map((c) => {
    const t = new THREE.CanvasTexture(makeBokehTexture(c));
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  });
  for (let i = 0; i < 24; i++) {
    const mat = new THREE.SpriteMaterial({
      map: bokehTexs[i % bokehTexs.length],
      transparent: true,
      opacity: 0.18 + rng() * 0.22,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const sp = new THREE.Sprite(mat);
    const sc = 1.6 + rng() * 4.2;
    sp.scale.set(sc, sc, 1);
    sp.position.set((rng() - 0.5) * 26, 2.2 + rng() * 22, -62 - rng() * 75);
    scene.add(sp);
    bokehSprites.push({ sp, baseY: sp.position.y, phase: rng() * Math.PI * 2 });
  }

  // 5. v2 完整 PBR 概念车：曲面车身/座舱/轮胎/轮毂/后视镜/雨刷，替换旧双盒体
  carGroup = new THREE.Group();
  const gltf = await new GLTFLoader().loadAsync('/inputs/vehicle_models/CarConcept/CarConcept.glb');
  const carModel = gltf.scene;
  // Car Concept 原车头即 +Z，与时间轴行驶方向一致；此前多转了 180°，导致头尾颠倒。
  carModel.rotation.y = 0;
  carWheels = [];
  carModel.traverse((obj) => {
    if (/License Plate|InteriorSteeringEmblem/i.test(obj.name || '')) obj.visible = false;
    if (/^Wheel(Front|Rear)(L|R)$/i.test(obj.name || '')) {
      carWheels.push({ node: obj, baseQ: obj.quaternion.clone() });
    }
    if (!obj.isMesh) return;
    obj.frustumCulled = false;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const mat of mats) {
      if (!mat) continue;
      const n = mat.name || '';
      if (/Paint 1/.test(n)) {
        mat.color.set('#8FAAC6'); mat.metalness = 0.68; mat.roughness = 0.23;
        if ('clearcoat' in mat) { mat.clearcoat = 1.0; mat.clearcoatRoughness = 0.08; }
      } else if (/Paint 2/.test(n)) {
        mat.color.set('#263B52'); mat.metalness = 0.58; mat.roughness = 0.28;
      } else if (/Interior 3/.test(n)) {
        mat.color.set('#243447'); mat.roughness = 0.48;
      } else if (/Glass/.test(n)) {
        mat.color.set('#52728B'); mat.metalness = 0.06; mat.roughness = 0.09;
        if ('transmission' in mat) { mat.transmission = 0.52; mat.thickness = 0.045; mat.ior = 1.48; }
      } else if (/Headlight/.test(n)) {
        mat.color.set('#D9F7FF'); mat.emissive = new THREE.Color('#BDEDFF'); mat.emissiveIntensity = 0.50;
      } else if (/Brakelight/.test(n)) {
        mat.color.set('#E63250'); mat.emissive = new THREE.Color('#FF264C'); mat.emissiveIntensity = 1.35;
      } else if (/Signallight/.test(n)) {
        mat.color.set('#E6A446'); mat.emissive = new THREE.Color('#FFAD42'); mat.emissiveIntensity = 0.45;
      } else if (/Tire/.test(n)) {
        mat.color.set('#171B22'); mat.metalness = 0.0; mat.roughness = 0.88;
      } else if (/Rim|Disc/.test(n)) {
        mat.metalness = 0.88; mat.roughness = 0.22;
      }
      mat.needsUpdate = true;
    }
  });

  let carBox = new THREE.Box3().setFromObject(carModel);
  const carSize = carBox.getSize(new THREE.Vector3());
  const carScale = 5.65 / carSize.z;
  carModel.scale.setScalar(carScale);
  carBox = new THREE.Box3().setFromObject(carModel);
  const carCenter = carBox.getCenter(new THREE.Vector3());
  carModel.position.x -= carCenter.x;
  carModel.position.z -= carCenter.z;
  carModel.position.y += 0.035 - carBox.min.y;
  carModel.updateMatrixWorld(true);
  const frontWheelMesh = carModel.getObjectByName('WheelFrontLRim');
  if (frontWheelMesh) {
    const ws = new THREE.Box3().setFromObject(frontWheelMesh).getSize(new THREE.Vector3());
    carWheelRadius = Math.max(0.18, ws.y * 0.5);
  }
  carGroup.add(carModel);
  carBox = new THREE.Box3().setFromObject(carModel);
  const roofY = carBox.max.y;

  // 低矮柔影让轮胎贴合湿地，不使用昂贵且易闪烁的整城动态阴影
  const shadowTex = new THREE.CanvasTexture(makeBokehTexture('#FFFFFF'));
  const contactShadow = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 7.0), new THREE.MeshBasicMaterial({ color: '#000000', map: shadowTex, transparent: true, opacity: 0.38, depthWrite: false }));
  contactShadow.rotation.x = -Math.PI * 0.5;
  contactShadow.position.y = 0.022;
  carGroup.add(contactShadow);

  // 车顶科学声源标识灯：小型独立底座，不遮挡天窗与座舱
  const sirenBase = new THREE.Mesh(new THREE.BoxGeometry(0.96, 0.065, 0.30), new THREE.MeshStandardMaterial({ color: '#152238', metalness: 0.62, roughness: 0.30 }));
  sirenBase.position.set(0, roofY + 0.045, -0.10);
  carGroup.add(sirenBase);
  const siren = new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.10, 0.22), new THREE.MeshStandardMaterial({ color: '#9BEFFF', emissive: '#55DFF5', emissiveIntensity: 0.95, roughness: 0.22 }));
  siren.position.set(0, roofY + 0.12, -0.10);
  carGroup.add(siren);

  // 两束低强度前照体积光，从真实车头位置向前，不再额外画一条白色假灯
  const headConeMat = new THREE.MeshBasicMaterial({ color: '#8EDCFF', transparent: true, opacity: 0.045, depthWrite: false, blending: THREE.NormalBlending, side: THREE.DoubleSide });
  for (const hx of [-0.64, 0.64]) {
    const hc = new THREE.Mesh(new THREE.ConeGeometry(1.55, 10.0, 24, 1, true), headConeMat);
    hc.rotation.x = -Math.PI * 0.5;
    hc.position.set(hx, 0.56, 7.65);
    carGroup.add(hc);
  }
  const frontGlow = new THREE.PointLight('#A8E8FF', 1.6, 8.0, 2.0);
  frontGlow.position.set(0, 0.62, 2.85);
  carGroup.add(frontGlow);
  const rearGlow = new THREE.PointLight('#FF365A', 3.2, 5.0, 2.0);
  rearGlow.position.set(0, 0.66, -2.75);
  carGroup.add(rearGlow);
  scene.add(carGroup);

  // 6. 路旁声学监测测站（x = 6.2, z = -12）
  const stGroup = new THREE.Group();
  stGroup.position.set(6.2, 0, -12);
  const stBase = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.42, 2.4, 16), poleMat);
  stBase.position.y = 1.2;
  stGroup.add(stBase);
  stationPulseMat = new THREE.MeshBasicMaterial({ color: '#22D3EE' });
  const stHead = new THREE.Mesh(new THREE.SphereGeometry(0.36, 16, 12), stationPulseMat);
  stHead.position.y = 2.65;
  stGroup.add(stHead);
  stationRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.95, 0.06, 12, 48),
    new THREE.MeshBasicMaterial({ color: '#38BDF8', transparent: true, opacity: 0.85 })
  );
  stationRing.rotation.x = Math.PI * 0.5;
  stationRing.position.y = 2.65;
  stGroup.add(stationRing);
  scene.add(stGroup);

  // 7. 10层受控Alpha晶莹立体声波多普勒折射光环（NormalBlending杜绝无限叠加烧白，清澈展现蓝移/红移与车身！）
  waveRings = [];
  const ringGeo = new THREE.TorusGeometry(1.0, 0.045, 16, 80);
  const domeGeo = new THREE.CylinderGeometry(1.0, 1.02, 1.1, 64, 1, true);
  for (let i = 0; i < 10; i++) {
    const grp = new THREE.Group();
    const rMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.NormalBlending,
      side: THREE.DoubleSide,
      uniforms: {
        uAlpha: { value: 0.45 },
        uFrontCol: { value: new THREE.Color('#22D3EE') },
        uBackCol: { value: new THREE.Color('#F43F5E') },
      },
      vertexShader: `
        varying vec3 vLocal;
        varying float vWorldZ;
        void main() {
          vLocal = normalize(position);
          vWorldZ = normalize((modelMatrix * vec4(position, 0.0)).xyz).z;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uAlpha;
        uniform vec3 uFrontCol;
        uniform vec3 uBackCol;
        varying vec3 vLocal;
        varying float vWorldZ;
        void main() {
          float f = smoothstep(-0.55, 0.55, vWorldZ);
          vec3 col = mix(uBackCol, uFrontCol, f) * 1.15;
          gl_FragColor = vec4(col, uAlpha);
        }
      `,
    });
    const torus = new THREE.Mesh(ringGeo, rMat);
    torus.rotation.x = Math.PI * 0.5;
    torus.position.y = 0.85;
    grp.add(torus);

    const wallMat = rMat.clone();
    const wall = new THREE.Mesh(domeGeo, wallMat);
    wall.position.y = 0.72;
    grp.add(wall);

    scene.add(grp);
    waveRings.push({ grp, rMat, wallMat });
  }

  // 8. v2 减少雨丝遮挡：细、短、低不透明度，保留雨夜感但不盖住车模
  const rainCount = 720;
  rainBase = new Float32Array(rainCount * 3);
  const rainPos = new Float32Array(rainCount * 6);
  for (let i = 0; i < rainCount; i++) {
    rainBase[i * 3 + 0] = (rng() - 0.5) * 34;
    rainBase[i * 3 + 1] = rng() * 28;
    rainBase[i * 3 + 2] = 48 - rng() * 175;
  }
  rainGeo = new THREE.BufferGeometry();
  rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
  const rainLines = new THREE.LineSegments(
    rainGeo,
    new THREE.LineBasicMaterial({
      color: '#A7D4E8', transparent: true, opacity: 0.24,
      blending: THREE.NormalBlending, depthWrite: false,
    })
  );
  scene.add(rainLines);

  // 9. MSAA + 低强度 Bloom，保证车漆、车轮和立面纹理可读
  const rt = new THREE.WebGLRenderTarget(width, height, { samples: 4, type: THREE.HalfFloatType });
  composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(width, height), 0.12, 0.30, 0.91);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  // 将旧建筑/路面/车辆/雨/天穹归组；Cycles 底板激活时仅隐藏这些旧实体，完整保留 10 层声波环+立体波墙、路旁测站 (stGroup) 与场景光源
  const keepSet = new Set([...waveRings.map((w) => w.grp), stGroup]);
  legacyGroup = new THREE.Group();
  for (const child of scene.children.slice()) {
    if (!keepSet.has(child) && !child.isLight) {
      legacyGroup.add(child);
    }
  }
  scene.add(legacyGroup);
}

export async function prepare(t, meta, ctx) {
  const dur = (meta?.to ?? 22.0) - (meta?.from ?? 6.0);
  const local = clamp(t - (meta?.from ?? 6.0), 0, dur);
  const { img } = await loadBlenderPlateFrame({
    baseDir: '/inputs/cycles_plates/act01_street',
    localTime: local,
    duration: 16.0,
    totalFrames: 960,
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

export function renderAt(ctx, local, globalT = local + 6.0) {
  const { THREE, renderer, camera } = ctx;
  const t = Math.max(0, local);
  const beatP = getBeatPulse(globalT, 0.26);
  skyMat.uniforms.uTime.value = t;
  roadMat.uniforms.uTime.value = t;

  // 车辆沿 +Z 方向匀速疾驰：local=0 时在 z=-62，local=7.2s 掠过路旁测站(z=-12)，local=15s 驶向 z=+42
  const vSrc = 6.95;
  const cSound = 14.8; // vSrc / cSound ≈ 0.47 视觉物理压缩比清晰震撼
  const carZ = -62.0 + t * vSrc;
  carGroup.position.set(0, 0, carZ);
  carWheelSpin = t * vSrc / carWheelRadius; // 沿 +Z 前进时，绕 +X 正转，轮胎接地点瞬时速度为零
  for (const wheel of carWheels) {
    wheel.node.quaternion.copy(wheel.baseQ);
    wheel.node.rotateX(carWheelSpin);
  }
  roadMat.uniforms.uCarZ.value = carZ;

  // 10层物理多普勒波前 + 立体声波幕墙：全程 16 秒严格锁死 carZ = -62.0 + t * 6.95，与 Cycles 光追底板 0.00px 对齐
  const period = 0.65;
  const maxAge = period * waveRings.length;
  for (let i = 0; i < waveRings.length; i++) {
    const rawAge = ((t + i * period) % maxAge);
    const emitZ = carZ - vSrc * rawAge;
    const rad = Math.max(0.4, rawAge * cSound);
    const fade = Math.pow(clamp(1.0 - rawAge / maxAge), 1.35) * smoothstepSimple(0.0, 0.25, rawAge);

    const w = waveRings[i];
    w.grp.visible = !CLEAN_PLATE;
    w.grp.position.set(0, 0, emitZ);
    w.grp.scale.set(rad, 1.0, rad);
    w.rMat.uniforms.uAlpha.value = fade * (hasActivePlate ? (0.48 + beatP * 0.08) : (0.34 + beatP * 0.06));
    w.wallMat.uniforms.uAlpha.value = fade * (hasActivePlate ? (0.042 + beatP * 0.010) : (0.028 + beatP * 0.008));
  }

  // 测站频率感知脉动（逼近高频冰青快闪 -> 远去低频绯红慢闪）
  const approaching = carZ < -12;
  const beatHz = approaching ? 5.8 : 2.2;
  const pulse = 0.5 + 0.5 * Math.sin(t * beatHz * Math.PI * 2);
  stationPulseMat.color.set(approaching ? '#22D3EE' : '#F43F5E');
  stationRing.material.color.set(approaching ? '#38BDF8' : '#FB7185');
  stationRing.scale.setScalar(0.85 + pulse * 0.75);
  stationRing.material.opacity = 0.35 + pulse * 0.6;

  // 散景微浮
  for (const b of bokehSprites) {
    b.sp.position.y = b.baseY + Math.sin(t * 0.9 + b.phase) * 0.35;
  }

  // 斜织雨丝更新
  const arr = rainGeo.attributes.position.array;
  for (let i = 0; i < rainBase.length / 3; i++) {
    const bx = rainBase[i * 3 + 0];
    const by = ((rainBase[i * 3 + 1] - t * 24.0) % 28 + 28) % 28;
    const bz = rainBase[i * 3 + 2];
    const k = i * 6;
    arr[k + 0] = bx;
    arr[k + 1] = by;
    arr[k + 2] = bz;
    arr[k + 3] = bx - 0.10;
    arr[k + 4] = by - 0.82;
    arr[k + 5] = bz;
  }
  rainGeo.attributes.position.needsUpdate = true;

  // 严格保持原三段式跟车运镜（与 Cycles build_street_cycles.py 逐帧锁定，不再走近似俯角）
  camera.fov = 46;
  if (t < 8.5) {
    const p = easeLuxury(t / 8.5);
    camera.position.set(lerp(2.4, 6.2, p), lerp(2.35, 4.2, p), lerp(11.5, 4.5, p));
    const focusZ = clamp(carZ + 1.4, -34.0, -2.0);
    camera.lookAt(0, 1.05, focusZ);
  } else if (t < 13.5) {
    const p = ease.easeInOutCubic((t - 8.5) / 5.0);
    camera.position.set(lerp(6.2, 8.6, p), lerp(4.2, 10.8, p), lerp(4.5, 18.0, p));
    camera.lookAt(0, lerp(1.05, 1.25, p), lerp(-2.0, 24.0, p));
  } else {
    const p = ease.easeInOutCubic((t - 13.5) / 2.5);
    camera.position.set(lerp(8.6, 0.0, p), lerp(10.8, 34.0, p), lerp(18.0, -24.0, p));
    camera.lookAt(0, lerp(1.25, 118.0, p), lerp(24.0, -90.0, p));
    camera.fov = lerp(46, 62, p);
  }
  camera.updateProjectionMatrix();

  if (hasActivePlate) {
    if (legacyGroup) legacyGroup.visible = false;
    scene.background = null;
    scene.fog = null;
    renderer.setRenderTarget(null);
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.autoClear = true;
    renderer.render(bgScene, bgCamera);
    renderer.autoClear = false;
    renderer.clearDepth();
    renderer.render(scene, camera);
    renderer.autoClear = true;
  } else {
    if (legacyGroup) legacyGroup.visible = true;
    scene.background = legacyBg;
    scene.fog = legacyFog;
    composer.render();
  }
}

function smoothstepSimple(e0, e1, x) {
  const v = clamp((x - e0) / (e1 - e0));
  return v * v * (3 - 2 * v);
}

export function renderOverlay(g, ctx, local) {
  if (CLEAN_PLATE) return;
  const { width: W } = ctx;
  const t = Math.max(0, local);
  const fAlpha = easeLuxury(progress(t, 0.8, 1.0)) * (1 - progress(t, 13.8, 0.9));

  // 右上角双层光学玻璃物理公式牌（绝不遮挡画面主体与底部字幕）
  drawGlassFormulaPlaque(
    g,
    [
      { t: 'f', italic: true, color: PALETTE.SHIFT_CYAN },
      { sub: 'obs', italic: true, color: PALETTE.SHIFT_CYAN },
      ' = ',
      { t: 'f', italic: true },
      { sub: 's', italic: true },
      ' · ',
      {
        frac: [
          [{ t: 'v', italic: true }, { sub: 's', italic: true }],
          [{ t: 'v', italic: true }, { sub: 's', italic: true }, ' ∓ ', { t: 'v', italic: true, color: PALETTE.LAMP_AMBER }, { sub: 'src', italic: true, color: PALETTE.LAMP_AMBER }],
        ],
      },
    ],
    W - 300,
    118,
    {
      size: 24,
      theme: 'dark',
      alpha: fAlpha,
      caption: '声波多普勒频移公式 · 逼近取减号（蓝移）',
    }
  );

  // 左上角精巧动态频谱示波微卡（随车逼近高频青波形 -> 越过低频红波形）
  const cardAlpha = easeLuxury(progress(t, 1.4, 1.0)) * (1 - progress(t, 13.5, 0.8));
  if (cardAlpha > 0.01) {
    const approaching = (-62.0 + t * 6.95) < -12.0;
    const bx = 64;
    const by = 66;
    const bw = 310;
    const bh = 96;

    g.save();
    g.globalAlpha = cardAlpha;
    drawRoundedRectPath(g, bx, by, bw, bh, 10);
    g.fillStyle = 'rgba(12, 22, 48, 0.86)';
    g.fill();
    g.strokeStyle = approaching ? 'rgba(34, 211, 238, 0.65)' : 'rgba(255, 107, 129, 0.72)';
    g.lineWidth = 1.4;
    g.stroke();

    g.font = `700 13.5px ${FONTS.MONO}`;
    g.fillStyle = approaching ? '#38BDF8' : '#FF7A90';
    g.textAlign = 'left';
    g.fillText(approaching ? 'APPROACHING · BLUE SHIFT (+Δf)' : 'RECEDING · RED SHIFT (-Δf)', bx + 16, by + 24);

    // 实时动态正弦波形
    const freqCycles = approaching ? 10.5 : 4.2;
    const waveCol = approaching ? '#22D3EE' : '#F43F5E';
    g.strokeStyle = waveCol;
    g.lineWidth = 2.4;
    g.shadowColor = waveCol;
    g.shadowBlur = 10;
    g.beginPath();
    for (let i = 0; i <= 100; i++) {
      const px = bx + 16 + (i / 100) * (bw - 32);
      const py = by + 62 + Math.sin((i / 100) * freqCycles * Math.PI * 2 - t * (approaching ? 12 : 5)) * 18;
      if (i === 0) g.moveTo(px, py);
      else g.lineTo(px, py);
    }
    g.stroke();
    g.restore();
  }
}
