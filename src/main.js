// src/main.js — 多模式纯代码视频调度引擎（three | canvas2d | p5 + p5.brush 按需加载）
// 入口纯函数：window.renderAt(t)，集成高定光学转场（零烧白、微焦呼吸）、节拍时钟与安全区字幕/微HUD
import * as kit from '/src/kit.js';
import { renderMuseumHud, renderCinemaSubtitle } from '/src/studio/overlays.js';

function loadScriptOnce(src) {
  window.__loadedScripts = window.__loadedScripts || new Map();
  if (window.__loadedScripts.has(src)) return window.__loadedScripts.get(src);
  const p = new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error(`Failed to load script: ${src}`));
    document.head.appendChild(s);
  });
  window.__loadedScripts.set(src, p);
  return p;
}

function normalizeScenes(tl) {
  const list = Array.isArray(tl.scenes) ? tl.scenes : [];
  return list.map((s, idx) => ({
    ...s,
    idx,
    mode: s.mode || 'three',
    from: Number(s.from ?? s.t0 ?? 0),
    to: Number(s.to ?? s.t1 ?? tl.duration ?? 4),
  }));
}

function createPlaceholderScene(id) {
  return {
    mode: 'canvas2d',
    renderAt(ctx) {
      const { ctx2d, width, height } = ctx;
      if (!ctx2d) return;
      ctx2d.fillStyle = '#1b2b52';
      ctx2d.fillRect(0, 0, width, height);
      ctx2d.fillStyle = '#f8fafc';
      ctx2d.font = 'bold 48px "Microsoft YaHei", sans-serif';
      ctx2d.textAlign = 'center';
      ctx2d.textBaseline = 'middle';
      ctx2d.fillText(`Scene "${id}" not found`, width / 2, height / 2);
    },
  };
}

/**
 * 电影级高定光学转场渲染器（严格控峰防烧白、S曲线缓动与微焦变焦呼吸）
 * 覆盖 crossfade / matchcut / flash，同时对未知类型优雅回退至 kit.renderTransition
 */
function renderCinemaTransition(outCtx, canvasA, canvasB, rawP, type, opts = {}) {
  const p = kit.clamp(rawP);
  const W = outCtx.canvas.width;
  const H = outCtx.canvas.height;
  // 平滑电影 S 曲线缓动（ease-in-out cubic）
  const u = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) * 0.5;
  const bell = Math.sin(p * Math.PI);

  outCtx.save();
  outCtx.setTransform(1, 0, 0, 1, 0, 0);
  outCtx.clearRect(0, 0, W, H);

  if (type === 'crossfade') {
    // 光学微推溶切（出画微推 1.0 -> 1.018，入画轻落 1.014 -> 1.0）
    const sA = 1.0 + 0.018 * u;
    const sB = 1.014 - 0.014 * u;

    outCtx.save();
    outCtx.globalAlpha = 1;
    outCtx.translate(W * 0.5, H * 0.5);
    outCtx.scale(sA, sA);
    outCtx.drawImage(canvasA, -W * 0.5, -H * 0.5, W, H);
    outCtx.restore();

    outCtx.save();
    outCtx.globalAlpha = u;
    outCtx.translate(W * 0.5, H * 0.5);
    outCtx.scale(sB, sB);
    outCtx.drawImage(canvasB, -W * 0.5, -H * 0.5, W, H);
    outCtx.restore();
  } else if (type === 'matchcut') {
    // 同构图缩放匹配切（聚焦加速冲入 -> 丝滑落位 + 柔和香槟金光晕过渡，绝不烧白！）
    const sA = 1.0 + 0.065 * u;
    const sB = 0.955 + 0.045 * u;

    outCtx.save();
    outCtx.globalAlpha = 1;
    outCtx.translate(W * 0.5, H * 0.5);
    outCtx.scale(sA, sA);
    outCtx.drawImage(canvasA, -W * 0.5, -H * 0.5, W, H);
    outCtx.restore();

    outCtx.save();
    outCtx.globalAlpha = u;
    outCtx.translate(W * 0.5, H * 0.5);
    outCtx.scale(sB, sB);
    outCtx.drawImage(canvasB, -W * 0.5, -H * 0.5, W, H);
    outCtx.restore();

    if (bell > 0.01) {
      const flare = outCtx.createRadialGradient(W * 0.5, H * 0.5, 0, W * 0.5, H * 0.5, W * 0.58);
      flare.addColorStop(0, `rgba(255, 224, 152, ${(0.22 * bell).toFixed(3)})`);
      flare.addColorStop(0.55, `rgba(246, 173, 85, ${(0.09 * bell).toFixed(3)})`);
      flare.addColorStop(1, 'rgba(246, 173, 85, 0)');
      outCtx.fillStyle = flare;
      outCtx.fillRect(0, 0, W, H);
    }
  } else if (type === 'flash') {
    // 电影暖金光学漏光切（克制柔光峰值 <= 0.36，严禁纯白屏过曝！）
    outCtx.drawImage(u < 0.5 ? canvasA : canvasB, 0, 0, W, H);
    if (u > 0.25 && u < 0.75) {
      const mixP = kit.clamp((u - 0.25) / 0.5);
      outCtx.save();
      outCtx.globalAlpha = mixP;
      outCtx.drawImage(canvasB, 0, 0, W, H);
      outCtx.restore();
    }
    if (bell > 0.01) {
      const leak = outCtx.createRadialGradient(W * 0.5, H * 0.46, 0, W * 0.5, H * 0.46, W * 0.75);
      leak.addColorStop(0, `rgba(255, 232, 178, ${(0.34 * bell * bell).toFixed(3)})`);
      leak.addColorStop(0.6, `rgba(242, 188, 108, ${(0.16 * bell * bell).toFixed(3)})`);
      leak.addColorStop(1, 'rgba(242, 188, 108, 0)');
      outCtx.fillStyle = leak;
      outCtx.fillRect(0, 0, W, H);
    }
  } else {
    kit.renderTransition(outCtx, canvasA, canvasB, p, type, opts);
  }

  outCtx.restore();
}

export async function init() {
  const params = new URLSearchParams(location.search);
  const noTrans = params.has('notrans') && params.get('notrans') !== '0';
  const subOverride = params.has('sub')
    ? !['0', 'false', 'off'].includes((params.get('sub') || '').toLowerCase())
    : params.has('nosub')
      ? false
      : null;
  const hudOverride = params.has('hud')
    ? !['0', 'false', 'off'].includes((params.get('hud') || '').toLowerCase())
    : params.has('nohud')
      ? false
      : null;
  const edition = (params.get('edition') || '').trim();
  window.__edition = edition;

  const tl = await (await fetch('/timeline.json', { cache: 'no-store' })).json();
  const scenes = normalizeScenes(tl);
  if (!tl.duration && scenes.length > 0) {
    tl.duration = scenes[scenes.length - 1].to;
  }
  // 基准节拍对齐 Vibe 实录配乐（75.95 BPM，period=0.79s，offset=0.675s）
  const beatClock = {
    bpm: 75.95,
    period: 0.79,
    offset: 0.675,
    pulse(globalT, decay = 0.16) {
      const dt = (((globalT - 0.675) % 0.79) + 0.79) % 0.79;
      return Math.exp(-dt / decay);
    },
  };
  tl.bpm = tl.bpm || beatClock.bpm;
  window.__tl = { ...tl, scenes, beatClock };

  const hudEnabled = hudOverride !== null
    ? hudOverride
    : (typeof tl.hud === 'boolean' ? tl.hud : tl.hud?.enabled !== false);
  const subEnabled = subOverride !== null ? subOverride : true;

  // 按需判断本片真正需要的渲染后端
  const needsThree = scenes.some((s) => s.mode === 'three');
  const needsCanvas2d = scenes.some((s) => s.mode === 'canvas2d');
  const needsP5 = scenes.some((s) => s.mode === 'p5');
  const needsBrush = scenes.some((s) => s.mode === 'p5' && (s.brush === true || tl.brush === true));

  let THREE = null;
  let threeRenderer = null;
  let threeCamera = null;
  if (needsThree) {
    THREE = await import('three');
    threeRenderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, alpha: false });
    threeRenderer.setSize(tl.width, tl.height);
    threeRenderer.setPixelRatio(1);
    threeCamera = new THREE.PerspectiveCamera(60, tl.width / tl.height, 0.1, 2000);
  }

  let canvas2d = null;
  let ctx2d = null;
  if (needsCanvas2d) {
    canvas2d = document.createElement('canvas');
    canvas2d.width = tl.width;
    canvas2d.height = tl.height;
    ctx2d = canvas2d.getContext('2d');
  }

  let p5Runtime = null;
  if (needsP5) {
    await loadScriptOnce('/vendor/p5.min.js');
    if (needsBrush) {
      await loadScriptOnce('/vendor/p5.brush.js');
    }
    const p5Host = document.createElement('div');
    p5Host.style.cssText = 'position:fixed;left:-99999px;top:0;width:0;height:0;overflow:hidden;pointer-events:none;';
    document.body.appendChild(p5Host);

    const useWebGL = needsBrush || scenes.some((s) => s.mode === 'p5' && s.webgl !== false);
    let activeDrawFn = null;
    p5Runtime = await new Promise((resolve) => {
      new window.p5((p) => {
        p.setup = () => {
          p.pixelDensity(1);
          const rendererCanvas = p.createCanvas(tl.width, tl.height, useWebGL ? p.WEBGL : p.P2D);
          p.noLoop();
          if (needsBrush && window.brush) {
            window.brush.instance(p);
            window.brush.load();
          }
          resolve({
            p,
            canvas: rendererCanvas.elt || rendererCanvas.canvas || p.canvas,
            webgl: useWebGL,
            brush: window.brush || null,
            setDraw(fn) { activeDrawFn = fn; },
          });
        };
        p.draw = () => {
          if (activeDrawFn) activeDrawFn();
        };
      }, p5Host);
    });
  }

  // 主输出合成画布（统一承载 three / canvas2d / p5 + 光学转场 + 博物馆微HUD + 电影字幕）
  const outCanvas = document.getElementById('stage') || document.createElement('canvas');
  if (!outCanvas.parentElement) document.body.appendChild(outCanvas);
  outCanvas.width = tl.width;
  outCanvas.height = tl.height;
  const outCtx = outCanvas.getContext('2d');

  const makeSnap = () => {
    const c = document.createElement('canvas');
    c.width = tl.width;
    c.height = tl.height;
    return { canvas: c, ctx: c.getContext('2d') };
  };
  let snapA = null;
  let snapB = null;

  // 按需加载时间线中出现的场景模块
  const sceneModules = new Map();
  for (const s of scenes) {
    if (sceneModules.has(s.id)) continue;
    try {
      const mod = await import(`/src/scenes/${s.id}.js`);
      sceneModules.set(s.id, mod.default || mod);
    } catch (e) {
      console.warn(`[frames] failed to load scene "${s.id}":`, e.message);
      sceneModules.set(s.id, createPlaceholderScene(s.id));
    }
  }

  function makeSceneContext(meta) {
    const base = {
      width: tl.width,
      height: tl.height,
      fps: tl.fps,
      bpm: tl.bpm,
      beat: beatClock,
      timeline: tl,
      meta,
      mode: meta.mode,
      edition,
      kit,
    };
    if (meta.mode === 'three') {
      return { ...base, THREE, renderer: threeRenderer, camera: threeCamera };
    }
    if (meta.mode === 'canvas2d') {
      return { ...base, canvas: canvas2d, ctx2d };
    }
    if (meta.mode === 'p5') {
      return {
        ...base,
        p5: p5Runtime.p,
        brush: p5Runtime.brush,
        canvas: p5Runtime.canvas,
        webgl: p5Runtime.webgl,
      };
    }
    return base;
  }

  const sceneContexts = scenes.map((s) => makeSceneContext(s));
  for (let i = 0; i < scenes.length; i++) {
    const mod = sceneModules.get(scenes[i].id);
    if (mod?.setup) {
      await mod.setup(sceneContexts[i]);
    }
  }

  window.__engineInfo = {
    modes: Array.from(new Set(scenes.map((s) => s.mode))),
    loadedLibs: { three: needsThree, p5: needsP5, p5Brush: needsBrush, canvas2d: needsCanvas2d },
    width: tl.width,
    height: tl.height,
    fps: tl.fps,
    duration: tl.duration,
  };

  async function renderSingleScene(idx, t, targetCtx, includeHud) {
    const meta = scenes[idx];
    const mod = sceneModules.get(meta.id);
    const ctx = sceneContexts[idx];
    const local = t - meta.from;

    if (mod?.prepare) {
      await mod.prepare(t, meta, ctx);
    }

    let sourceCanvas = null;
    if (meta.mode === 'three') {
      // 跨幕 WebGL 状态干净重置，防止前一幕的 renderTarget/autoClear/toneMapping 泄漏
      threeRenderer.setRenderTarget(null);
      threeRenderer.autoClear = true;
      threeRenderer.toneMapping = THREE.NoToneMapping;
      threeRenderer.toneMappingExposure = 1.0;
      threeRenderer.outputColorSpace = THREE.SRGBColorSpace;
      mod.renderAt?.(ctx, local, t);
      if (mod.scene && !mod.manualRender) {
        threeRenderer.render(mod.scene, threeCamera);
      }
      sourceCanvas = threeRenderer.domElement;
    } else if (meta.mode === 'canvas2d') {
      ctx2d.save();
      ctx2d.setTransform(1, 0, 0, 1, 0, 0);
      ctx2d.clearRect(0, 0, tl.width, tl.height);
      mod.renderAt?.(ctx, local, t);
      ctx2d.restore();
      sourceCanvas = canvas2d;
    } else if (meta.mode === 'p5') {
      const p = p5Runtime.p;
      let drawErr = null;
      p5Runtime.setDraw(() => {
        try {
          p.push();
          if (p5Runtime.webgl) {
            p.translate(-tl.width / 2, -tl.height / 2);
          }
          p.clear();
          mod.renderAt?.(ctx, local, t);
          p.pop();
        } catch (err) {
          drawErr = err;
        }
      });
      await p.redraw();
      if (drawErr) throw drawErr;
      sourceCanvas = p5Runtime.canvas;
    }

    targetCtx.save();
    targetCtx.setTransform(1, 0, 0, 1, 0, 0);
    targetCtx.clearRect(0, 0, tl.width, tl.height);
    if (sourceCanvas) {
      targetCtx.drawImage(sourceCanvas, 0, 0, tl.width, tl.height);
    }
    targetCtx.restore();

    if (mod?.renderOverlay) {
      targetCtx.save();
      mod.renderOverlay(targetCtx, ctx, local, t);
      targetCtx.restore();
    }

    if (includeHud) {
      renderMuseumHud(targetCtx, local, meta, tl, hudEnabled);
    }
  }

  const defaultTransDur = Number(tl.transition?.duration ?? 0.6);

  window.renderAt = async (t) => {
    window.__lastError = null;
    try {
      if (scenes.length === 0) return;
      const tr = noTrans ? null : kit.resolveTransition(scenes, t, defaultTransDur);
      if (tr) {
        if (!snapA) snapA = makeSnap();
        if (!snapB) snapB = makeSnap();
        await renderSingleScene(tr.aIndex, t, snapA.ctx, false);
        await renderSingleScene(tr.bIndex, t, snapB.ctx, false);
        renderCinemaTransition(outCtx, snapA.canvas, snapB.canvas, tr.progress, tr.type, { color: tr.color });
      } else {
        let idx = scenes.findIndex((s) => t >= s.from && t < s.to);
        if (idx < 0) idx = t < scenes[0].from ? 0 : scenes.length - 1;
        await renderSingleScene(idx, t, outCtx, true);
      }
      renderCinemaSubtitle(outCtx, t, tl, subEnabled);
    } catch (e) {
      window.__lastError = String((e && e.stack) || e);
      console.error('[frames] renderAt error:', window.__lastError);
    }
  };
}
