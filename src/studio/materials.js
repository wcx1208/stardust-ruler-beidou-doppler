// src/studio/materials.js — 《奔驰》清漆棚拍环境、多部件北斗MEO卫星构型与后处理Bloom工厂
import { mulberry32 } from '/src/kit.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';

let rectAreaInited = false;
export function ensureRectAreaLight() {
  if (!rectAreaInited) {
    RectAreaLightUniformsLib.init();
    rectAreaInited = true;
  }
}

/**
 * 程序化构建《奔驰》黑曜棚拍环境贴图（92%深黑底 + 3条锐利软箱扫光带）
 */
export function createDarkStudioEnv(THREE, renderer) {
  const w = 1024;
  const h = 512;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const g = canvas.getContext('2d');

  g.fillStyle = '#030304';
  g.fillRect(0, 0, w, h);

  // 顶部主条形冷白软箱（拉出车身/卫星 clearcoat 锐利高光带）
  const strip1 = g.createLinearGradient(0, 56, 0, 128);
  strip1.addColorStop(0, 'rgba(235, 240, 248, 0)');
  strip1.addColorStop(0.35, 'rgba(235, 240, 248, 0.96)');
  strip1.addColorStop(0.65, 'rgba(255, 255, 255, 1.0)');
  strip1.addColorStop(1, 'rgba(235, 240, 248, 0)');
  g.fillStyle = strip1;
  g.fillRect(90, 56, 840, 72);

  // 右侧斜掠暖琥珀金轮廓灯带（赋予MLI金箔金属暖调层次）
  const strip2 = g.createLinearGradient(620, 170, 920, 270);
  strip2.addColorStop(0, 'rgba(212, 175, 122, 0)');
  strip2.addColorStop(0.5, 'rgba(232, 198, 146, 0.85)');
  strip2.addColorStop(1, 'rgba(212, 175, 122, 0)');
  g.fillStyle = strip2;
  g.fillRect(620, 170, 300, 34);

  // 左侧冷冰青微弱边缘回光
  const strip3 = g.createLinearGradient(60, 250, 340, 290);
  strip3.addColorStop(0, 'rgba(56, 189, 248, 0)');
  strip3.addColorStop(0.5, 'rgba(180, 226, 252, 0.45)');
  strip3.addColorStop(1, 'rgba(56, 189, 248, 0)');
  g.fillStyle = strip3;
  g.fillRect(60, 250, 280, 26);

  const eqTex = new THREE.CanvasTexture(canvas);
  eqTex.mapping = THREE.EquirectangularReflectionMapping;
  eqTex.colorSpace = THREE.SRGBColorSpace;

  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envRT = pmrem.fromEquirectangular(eqTex);
  eqTex.dispose();
  pmrem.dispose();
  return envRT.texture;
}

function createGoldFoilBumpTex(THREE) {
  const size = 256;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const g = c.getContext('2d');
  const rnd = mulberry32(903);
  g.fillStyle = '#808080';
  g.fillRect(0, 0, size, size);

  for (let i = 0; i < 420; i++) {
    const x1 = rnd() * size;
    const y1 = rnd() * size;
    const ang = rnd() * Math.PI * 2;
    const len = 8 + rnd() * 28;
    const v = Math.floor(85 + rnd() * 95);
    g.strokeStyle = `rgb(${v},${v},${v})`;
    g.lineWidth = 1 + rnd() * 1.4;
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x1 + Math.cos(ang) * len, y1 + Math.sin(ang) * len);
    g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  return tex;
}

function createSolarGridTex(THREE) {
  const w = 512;
  const h = 256;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d');
  g.fillStyle = '#08111c';
  g.fillRect(0, 0, w, h);

  // 精细光伏栅格线（金属银微弱反光）
  g.strokeStyle = 'rgba(210, 224, 240, 0.24)';
  g.lineWidth = 1.2;
  for (let x = 0; x <= w; x += 32) {
    g.beginPath();
    g.moveTo(x, 0);
    g.lineTo(x, h);
    g.stroke();
  }
  for (let y = 0; y <= h; y += 24) {
    g.beginPath();
    g.moveTo(0, y);
    g.lineTo(w, y);
    g.stroke();
  }
  g.strokeStyle = 'rgba(212, 175, 122, 0.32)';
  g.lineWidth = 2.0;
  for (let x = 128; x < w; x += 128) {
    g.beginPath();
    g.moveTo(x, 0);
    g.lineTo(x, h);
    g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createSpacecraftMaterials(THREE) {
  const foilBump = createGoldFoilBumpTex(THREE);
  const solarTex = createSolarGridTex(THREE);

  return {
    obsidianPaint: new THREE.MeshPhysicalMaterial({
      color: new THREE.Color('#0B0C10'),
      metalness: 0.35,
      roughness: 0.24,
      clearcoat: 1.0,
      clearcoatRoughness: 0.045,
      reflectivity: 0.95,
      envMapIntensity: 1.15,
    }),
    chromeMetal: new THREE.MeshStandardMaterial({
      color: new THREE.Color('#D8DCE2'),
      metalness: 0.96,
      roughness: 0.12,
      envMapIntensity: 1.35,
    }),
    darkTitanium: new THREE.MeshStandardMaterial({
      color: new THREE.Color('#2B2F38'),
      metalness: 0.85,
      roughness: 0.28,
      envMapIntensity: 1.1,
    }),
    goldFoil: new THREE.MeshPhysicalMaterial({
      color: new THREE.Color('#E3B76B'),
      emissive: new THREE.Color('#3B270C'),
      emissiveIntensity: 0.42,
      metalness: 0.90,
      roughness: 0.22,
      clearcoat: 0.65,
      clearcoatRoughness: 0.12,
      bumpMap: foilBump,
      bumpScale: 0.032,
      envMapIntensity: 1.55,
    }),
    solarCell: new THREE.MeshPhysicalMaterial({
      map: solarTex,
      color: new THREE.Color('#132436'),
      metalness: 0.52,
      roughness: 0.16,
      clearcoat: 1.0,
      clearcoatRoughness: 0.048,
      reflectivity: 0.92,
      envMapIntensity: 1.3,
    }),
    emissiveCyan: new THREE.MeshStandardMaterial({
      color: new THREE.Color('#38BDF8'),
      emissive: new THREE.Color('#38BDF8'),
      emissiveIntensity: 2.2,
      roughness: 0.2,
    }),
    emissiveGold: new THREE.MeshStandardMaterial({
      color: new THREE.Color('#D4AF7A'),
      emissive: new THREE.Color('#D4AF7A'),
      emissiveIntensity: 2.0,
      roughness: 0.2,
    }),
    emissiveCrimson: new THREE.MeshStandardMaterial({
      color: new THREE.Color('#C83E37'),
      emissive: new THREE.Color('#C83E37'),
      emissiveIntensity: 2.1,
      roughness: 0.2,
    }),
  };
}

/**
 * 构建高精度多部件北斗三号 MEO 卫星模型（本地坐标：+Z指向地心天线面，±X为太阳翼展向，+Y为轨道切向或法向可外部调整）
 * 默认尺寸约跨度 3.8 单位（星体核心半径 ~0.42）
 */
export function buildBeidouSatellite(THREE, mats) {
  const root = new THREE.Group();

  // 1. 八角星体主舱（黑曜石清漆外壳 + 镀铬腰带框 + 金箔MLI隔热侧壁）
  const busGeo = new THREE.CylinderGeometry(0.42, 0.42, 0.72, 8);
  busGeo.rotateX(Math.PI / 2); // 沿 Z 轴朝向地球
  const bus = new THREE.Mesh(busGeo, mats.obsidianPaint);
  root.add(bus);

  // 上下钛银镀铬加固环（捕捉掠射边缘高光）
  for (const zOff of [-0.35, 0.0, 0.35]) {
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.425, 0.018, 12, 8),
      mats.chromeMetal
    );
    ring.rotation.z = Math.PI / 8;
    ring.position.z = zOff;
    root.add(ring);
  }

  // 四面嵌装琥珀金箔MLI热控模块
  for (let k = 0; k < 4; k++) {
    const ang = (k * Math.PI) / 2 + Math.PI / 4;
    const panel = new THREE.Mesh(
      new THREE.BoxGeometry(0.28, 0.04, 0.48),
      mats.goldFoil
    );
    panel.position.set(Math.cos(ang) * 0.38, Math.sin(ang) * 0.38, 0);
    panel.rotation.z = ang + Math.PI / 2;
    root.add(panel);
  }

  // 2. 面向地心（+Z）的 L波段相控阵导航天线平台
  const deck = new THREE.Mesh(
    new THREE.CylinderGeometry(0.36, 0.39, 0.06, 24),
    mats.darkTitanium
  );
  deck.rotation.x = Math.PI / 2;
  deck.position.z = 0.39;
  root.add(deck);

  const deckRim = new THREE.Mesh(
    new THREE.TorusGeometry(0.365, 0.014, 12, 36),
    mats.chromeMetal
  );
  deckRim.position.z = 0.41;
  root.add(deckRim);

  // 同心圆排布 1 + 6 + 12 枚精密螺旋辐射振子
  const feedGeo = new THREE.CylinderGeometry(0.018, 0.024, 0.08, 10);
  feedGeo.rotateX(Math.PI / 2);
  const centerFeed = new THREE.Mesh(feedGeo, mats.goldFoil);
  centerFeed.position.z = 0.45;
  root.add(centerFeed);

  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    const f = new THREE.Mesh(feedGeo, mats.goldFoil);
    f.position.set(Math.cos(a) * 0.13, Math.sin(a) * 0.13, 0.45);
    root.add(f);
  }
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const f = new THREE.Mesh(feedGeo, mats.chromeMetal);
    f.position.set(Math.cos(a) * 0.27, Math.sin(a) * 0.27, 0.445);
    root.add(f);
  }

  // 中心发射指示信标（触发高阈值 Bloom）
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.032, 16, 16), mats.emissiveCyan);
  beacon.position.z = 0.495;
  root.add(beacon);

  // 星敏仪光学遮光罩（-Z / 斜侧）
  for (const sgn of [-1, 1]) {
    const baffle = new THREE.Mesh(
      new THREE.CylinderGeometry(0.055, 0.038, 0.16, 16),
      mats.chromeMetal
    );
    baffle.position.set(0, sgn * 0.26, -0.38);
    baffle.rotation.x = -sgn * 0.65;
    root.add(baffle);
  }

  // 3. 双翼三折太阳翼阵列（沿 ±X 展开）
  for (const dir of [-1, 1]) {
    const wing = new THREE.Group();
    const yoke = new THREE.Mesh(
      new THREE.CylinderGeometry(0.022, 0.022, 0.34, 12),
      mats.chromeMetal
    );
    yoke.rotation.z = Math.PI / 2;
    yoke.position.x = dir * 0.56;
    wing.add(yoke);

    const hingeHub = new THREE.Mesh(
      new THREE.CylinderGeometry(0.042, 0.042, 0.08, 12),
      mats.goldFoil
    );
    hingeHub.rotation.z = Math.PI / 2;
    hingeHub.position.x = dir * 0.43;
    wing.add(hingeHub);

    for (let p = 0; p < 3; p++) {
      const px = dir * (0.94 + p * 0.58);
      const frame = new THREE.Mesh(
        new THREE.BoxGeometry(0.54, 0.68, 0.026),
        mats.chromeMetal
      );
      frame.position.x = px;
      wing.add(frame);

      const cell = new THREE.Mesh(
        new THREE.BoxGeometry(0.50, 0.64, 0.030),
        mats.solarCell
      );
      cell.position.x = px;
      wing.add(cell);

      if (p < 2) {
        const joint = new THREE.Mesh(
          new THREE.BoxGeometry(0.04, 0.14, 0.036),
          mats.goldFoil
        );
        joint.position.x = px + dir * 0.29;
        wing.add(joint);
      }
    }
    // 翼尖琥珀金姿态微光灯
    const tipLed = new THREE.Mesh(new THREE.SphereGeometry(0.022, 10, 10), mats.emissiveGold);
    tipLed.position.set(dir * 2.39, 0, 0);
    wing.add(tipLed);

    // 轻微偏转以最大程度迎合顶部条形光掠射
    wing.rotation.x = 0.28;
    root.add(wing);
  }

  return root;
}

/**
 * 创建带 WebGL2 MSAA + 高阈值 UnrealBloom + ACESFilmic ToneMapping 的电影级合成管线
 */
export function createBeidouComposer(THREE, renderer, scene, camera, width, height) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const rt = new THREE.WebGLRenderTarget(width, height, {
    type: THREE.HalfFloatType,
    samples: 4,
  });
  const composer = new EffectComposer(renderer, rt);
  const renderPass = new RenderPass(scene, camera);
  const bloomPass = new UnrealBloomPass(
    new THREE.Vector2(width, height),
    0.38, // 克制强度
    0.45, // 柔和半径
    0.84  // 《奔驰》级高阈值 0.84，仅高光与自发光泛光
  );
  const outputPass = new OutputPass();

  composer.addPass(renderPass);
  composer.addPass(bloomPass);
  composer.addPass(outputPass);
  return { composer, bloomPass, rt };
}
