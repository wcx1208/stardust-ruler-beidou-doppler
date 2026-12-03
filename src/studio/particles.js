// src/studio/particles.js — 确定性径向粒子贴图与星空粒子工厂（严禁方形点与未种子随机）
import { mulberry32, createRadialTexture, createGlowTexture } from '/src/kit.js';

export function createRadialParticleTex(THREE, size = 64) {
  const canvas = createRadialTexture(size, [
    [0, 'rgba(255,255,255,1)'],
    [0.25, 'rgba(255,255,255,0.72)'],
    [0.6, 'rgba(255,255,255,0.18)'],
    [1, 'rgba(255,255,255,0)'],
  ]);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

export function createSoftGlowSprite(THREE, {
  color = 0xd4af7a,
  scale = 1.0,
  opacity = 0.85,
  inner = 'rgba(255,250,240,1)',
  mid = 'rgba(212,175,122,0.45)',
} = {}) {
  const tex = new THREE.CanvasTexture(createGlowTexture(256, inner, mid, 'rgba(0,0,0,0)'));
  tex.needsUpdate = true;
  const mat = new THREE.SpriteMaterial({
    map: tex,
    color,
    transparent: true,
    opacity,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(scale, scale, 1);
  return sprite;
}

/**
 * 克制深空星尘粒子场（75%+暗部留白约束下，星点以钛银与极淡琥珀金点缀，绝不落入蓝紫星空俗套）
 */
export function createStarfieldPoints(THREE, {
  count = 1400,
  seed = 2026,
  minRadius = 28,
  maxRadius = 90,
  size = 0.18,
  opacity = 0.65,
} = {}) {
  const rnd = mulberry32(seed);
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);

  for (let i = 0; i < count; i++) {
    const u = rnd();
    const v = rnd();
    const theta = u * Math.PI * 2;
    const phi = Math.acos(2 * v - 1);
    const r = minRadius + rnd() * (maxRadius - minRadius);

    pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = r * Math.cos(phi);

    // 78% 钛银冷白，22% 极克制暖金恒星
    const isWarm = rnd() > 0.78;
    const bright = 0.35 + rnd() * 0.65;
    if (isWarm) {
      col[i * 3] = 0.92 * bright;
      col[i * 3 + 1] = 0.78 * bright;
      col[i * 3 + 2] = 0.56 * bright;
    } else {
      col[i * 3] = 0.88 * bright;
      col[i * 3 + 1] = 0.90 * bright;
      col[i * 3 + 2] = 0.94 * bright;
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));

  const mat = new THREE.PointsMaterial({
    size,
    map: createRadialParticleTex(THREE, 64),
    vertexColors: true,
    transparent: true,
    opacity,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false,
    sizeAttenuation: true,
  });

  return new THREE.Points(geo, mat);
}
