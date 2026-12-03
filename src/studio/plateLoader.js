// src/studio/plateLoader.js — 确定性 Blender 序列帧与 4K 纹理缓存加载器（零异步竞争）

const imageCache = new Map();
const MAX_CACHE_ENTRIES = 12;

export function loadImageCached(url) {
  if (imageCache.has(url)) {
    const val = imageCache.get(url);
    imageCache.delete(url);
    imageCache.set(url, val);
    return val;
  }
  const p = new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = url;
  });
  imageCache.set(url, p);
  if (imageCache.size > MAX_CACHE_ENTRIES) {
    const oldestKey = imageCache.keys().next().value;
    if (oldestKey !== undefined) imageCache.delete(oldestKey);
  }
  return p;
}

/**
 * 在场景 async prepare(t, meta, ctx) 中调用：
 * 根据 local 时间精准索引 1..totalFrames 的 Blender 序列帧，支持 15fps/30fps 映射到 30fps 时间轴。
 * 约定命名：`${baseDir}/${prefix}${pad(frame, digits)}.${ext}`（默认 f0001.jpg 或 f0001.png）
 */
export async function loadBlenderPlateFrame({
  baseDir,
  localTime,
  duration,
  totalFrames,
  prefix = 'f',
  digits = 4,
  ext = 'jpg',
  startIndex = 1,
}) {
  const safeDur = Math.max(0.001, duration);
  const ratio = Math.max(0, Math.min(1, localTime / safeDur));
  const idx = startIndex + Math.min(totalFrames - 1, Math.max(0, Math.round(ratio * totalFrames)));
  const name = `${prefix}${String(idx).padStart(digits, '0')}.${ext}`;
  const url = `${baseDir.replace(/\/+$/, '')}/${name}`;
  let img = await loadImageCached(url);
  if (!img && ext === 'jpg') {
    const pngUrl = `${baseDir.replace(/\/+$/, '')}/${prefix}${String(idx).padStart(digits, '0')}.png`;
    img = await loadImageCached(pngUrl);
  }
  return { img, idx, url };
}

/**
 * 将已加载的 Image 同步更新到 Three.js CanvasTexture 或直接返回 ImageTexture（支持 cover 满幅）
 */
export function ensurePlateTexture(THREE, holder, img) {
  if (!img) return null;
  if (!holder.plateTex) {
    const tex = new THREE.Texture(img);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = false;
    holder.plateTex = tex;
  } else {
    holder.plateTex.image = img;
  }
  holder.plateTex.needsUpdate = true;
  return holder.plateTex;
}

/**
 * 加载静态 4K/2K 贴图（如 NASA 地球日景/夜景/云层/法线贴图）为 Three.js Texture
 */
export async function loadThreeTexture(THREE, url, { srgb = true, repeatX = 1, repeatY = 1 } = {}) {
  const img = await loadImageCached(url);
  if (!img) return null;
  const tex = new THREE.Texture(img);
  tex.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  if (repeatX !== 1 || repeatY !== 1) {
    tex.repeat.set(repeatX, repeatY);
  }
  tex.needsUpdate = true;
  return tex;
}

/**
 * 2D 画布以 cover 方式铺满底板图像，支持微推拉呼吸感（zoom >= 1.0）
 */
export function drawPlateCover(ctx, img, W, H, { zoom = 1.0, offsetX = 0, offsetY = 0, alpha = 1.0 } = {}) {
  if (!img || !img.naturalWidth || !img.naturalHeight) return false;
  const iw = img.naturalWidth;
  const ih = img.naturalHeight;
  const scale = Math.max(W / iw, H / ih) * zoom;
  const dw = iw * scale;
  const dh = ih * scale;
  const dx = (W - dw) * 0.5 + offsetX;
  const dy = (H - dh) * 0.5 + offsetY;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.drawImage(img, dx, dy, dw, dh);
  ctx.restore();
  return true;
}
