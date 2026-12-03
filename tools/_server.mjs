// tools/_server.mjs — 共享静态服务器、安全路径校验、Vendor 映射与 Chrome/FFmpeg 探测
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const PUB = path.join(ROOT, 'public');

export const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf',
  '.otf': 'font/otf',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.mp4': 'video/mp4',
  '.srt': 'text/plain; charset=utf-8',
  '.glsl': 'text/plain; charset=utf-8',
};

const VENDOR_EXACT = {
  '/vendor/p5.min.js': path.join(ROOT, 'node_modules/p5/lib/p5.min.js'),
  '/vendor/p5.js': path.join(ROOT, 'node_modules/p5/lib/p5.js'),
  '/vendor/p5.esm.min.js': path.join(ROOT, 'node_modules/p5/lib/p5.esm.min.js'),
  '/vendor/p5.esm.js': path.join(ROOT, 'node_modules/p5/lib/p5.esm.js'),
  '/vendor/p5.brush.js': path.join(ROOT, 'node_modules/p5.brush/dist/p5.brush.js'),
  '/vendor/p5.brush.esm.js': path.join(ROOT, 'node_modules/p5.brush/dist/p5.brush.esm.js'),
};

const THREE_BUILD_DIR = path.resolve(ROOT, 'node_modules/three/build');
const THREE_ADDONS_DIR = path.resolve(ROOT, 'node_modules/three/examples/jsm');
export const INPUTS_DIR = path.resolve(ROOT, '..', '01-输入素材库(Inputs)');

export function isWithinDir(baseDir, targetPath) {
  const norm = (p) => (process.platform === 'win32' ? path.resolve(p).toLowerCase() : path.resolve(p));
  const b = norm(baseDir);
  const t = norm(targetPath);
  return t === b || t.startsWith(b + path.sep);
}

export function vendorResolve(urlPath) {
  if (VENDOR_EXACT[urlPath]) {
    return VENDOR_EXACT[urlPath];
  }
  if (urlPath.startsWith('/vendor/three-addons/')) {
    const rel = urlPath.slice('/vendor/three-addons/'.length);
    if (!rel || rel.includes('\0')) return null;
    const candidate = path.resolve(THREE_ADDONS_DIR, rel);
    return isWithinDir(THREE_ADDONS_DIR, candidate) ? candidate : null;
  }
  if (urlPath.startsWith('/vendor/three')) {
    const rel = urlPath.slice('/vendor/'.length);
    if (!rel || rel.includes('/') || rel.includes('\\') || rel.includes('\0')) return null;
    const candidate = path.resolve(THREE_BUILD_DIR, rel);
    return isWithinDir(THREE_BUILD_DIR, candidate) ? candidate : null;
  }
  return null;
}

export function resolveSafeStatic(urlPath) {
  if (!urlPath || urlPath.includes('\0')) return { status: 403, file: null };
  const vf = vendorResolve(urlPath);
  if (vf) return { status: 200, file: vf };

  const clean = urlPath === '/' ? '/index.html' : urlPath;
  if (clean.startsWith('/inputs/')) {
    const rel = clean.slice('/inputs/'.length);
    const candidate = path.resolve(INPUTS_DIR, rel);
    if (!isWithinDir(INPUTS_DIR, candidate)) return { status: 403, file: null };
    return { status: 200, file: candidate };
  }
  if (clean.startsWith('/src/') || clean.startsWith('/audio/')) {
    const candidate = path.resolve(ROOT, clean.slice(1));
    if (!isWithinDir(ROOT, candidate)) return { status: 403, file: null };
    return { status: 200, file: candidate };
  }

  const candidate = path.resolve(PUB, clean.replace(/^\/+/, ''));
  if (!isWithinDir(PUB, candidate)) return { status: 403, file: null };
  return { status: 200, file: candidate };
}

export function startServer({ host = '127.0.0.1', port = 0, extraHandler = null } = {}) {
  const server = http.createServer((req, res) => {
    try {
      const rawUrl = (req.url || '/').split('?')[0];
      const u = decodeURIComponent(rawUrl);
      if (extraHandler && extraHandler(req, res, u)) return;

      const { status, file } = resolveSafeStatic(u);
      if (status === 403 || !file) {
        res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' });
        res.end('Forbidden');
        return;
      }
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
        res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' });
        res.end('Not Found');
        return;
      }
      const ext = path.extname(file).toLowerCase();
      res.writeHead(200, {
        'content-type': MIME[ext] || 'application/octet-stream',
        'cache-control': 'no-store',
      });
      fs.createReadStream(file).pipe(res);
    } catch (err) {
      res.writeHead(400, { 'content-type': 'text/plain; charset=utf-8' });
      res.end('Bad Request');
    }
  });
  return new Promise((resolve) => {
    server.listen(port, host, () => resolve(server));
  });
}

export function loadTimeline() {
  const tlPath = path.join(PUB, 'timeline.json');
  const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
  const scenes = (tl.scenes || []).map((s, idx) => ({
    ...s,
    idx,
    from: Number(s.from ?? s.t0 ?? 0),
    to: Number(s.to ?? s.t1 ?? tl.duration ?? 4),
  }));
  const duration = Number(tl.duration ?? (scenes.length ? scenes[scenes.length - 1].to : 4));
  return { ...tl, scenes, duration, fps: Number(tl.fps || 24), width: Number(tl.width || 1920), height: Number(tl.height || 1080) };
}

export function findChrome() {
  const cands = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    process.env.LOCALAPPDATA ? path.join(process.env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe') : null,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/snap/bin/chromium',
  ];
  return cands.find((p) => p && fs.existsSync(p)) || null;
}

export function findFfmpeg() {
  const cands = [
    process.env.FFMPEG_PATH,
    process.env.HYPERFRAMES_FFMPEG_PATH,
    ...(process.platform === 'win32'
      ? [
          path.resolve(ROOT, 'tools/ffmpeg.exe'),
          path.resolve(ROOT, 'tools/ffmpeg'),
        ]
      : ['/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg']),
  ];
  return cands.find((p) => p && fs.existsSync(p)) || 'ffmpeg';
}

export function findFfprobe() {
  const cands = [
    process.env.FFPROBE_PATH,
    process.env.HYPERFRAMES_FFPROBE_PATH,
    ...(process.platform === 'win32'
      ? [
          path.resolve(ROOT, 'tools/ffprobe.exe'),
          path.resolve(ROOT, 'tools/ffprobe'),
        ]
      : ['/usr/bin/ffprobe', '/usr/local/bin/ffprobe']),
  ];
  return cands.find((p) => p && fs.existsSync(p)) || (process.platform === 'linux' ? 'ffprobe' : null);
}

function hasNvidiaEgl() {
  return (
    fs.existsSync('/usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0') ||
    fs.existsSync('/usr/lib/x86_64-linux-gnu/libGLX_nvidia.so.0') ||
    fs.existsSync('/dev/nvidia0')
  );
}

function buildChromeArgs(glMode) {
  if (process.platform !== 'linux') {
    return [
      '--use-angle=d3d11',
      '--ignore-gpu-blocklist',
      '--enable-gpu-rasterization',
      '--hide-scrollbars',
      '--force-device-scale-factor=1',
      '--disable-renderer-backgrounding',
      '--disable-background-timer-throttling',
    ];
  }
  const baseArgs = [
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-dev-shm-usage',
    '--disable-gpu-sandbox',
    '--ignore-gpu-blocklist',
    '--enable-webgl',
    '--hide-scrollbars',
    '--force-device-scale-factor=1',
    '--disable-renderer-backgrounding',
    '--disable-background-timer-throttling',
    '--disable-accelerated-2d-canvas',
  ];
  if (glMode === 'egl') {
    return [...baseArgs, '--use-gl=angle', '--use-angle=gl-egl', '--enable-gpu-rasterization'];
  }
  return [...baseArgs, '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
}

export async function launchRenderPage({ port, tl, query = '', onPageError = null, onError = null, onConsole = null } = {}) {
  const chrome = findChrome();
  if (!chrome) throw new Error('Chrome not found; please set CHROME_PATH');

  const reqGl = (process.env.CHROME_GL_MODE || '').toLowerCase();
  const glModes = process.platform === 'linux'
    ? (reqGl === 'swiftshader' ? ['swiftshader'] : reqGl === 'egl' ? ['egl', 'swiftshader'] : hasNvidiaEgl() ? ['egl', 'swiftshader'] : ['swiftshader'])
    : ['d3d11'];

  let lastErr = null;
  for (const mode of glModes) {
    let browser = null;
    try {
      browser = await puppeteer.launch({
        executablePath: chrome,
        headless: 'new',
        args: buildChromeArgs(mode),
        defaultViewport: { width: tl.width, height: tl.height, deviceScaleFactor: 1 },
      });
      const page = await browser.newPage();
      if (onPageError) page.on('pageerror', onPageError);
      if (onError) page.on('error', onError);
      if (onConsole) page.on('console', onConsole);

      const q = query ? (query.startsWith('?') ? query : `?${query}`) : '';
      await page.goto(`http://127.0.0.1:${port}/index.html${q}`, { waitUntil: 'domcontentloaded', timeout: 120000 });
      await page.waitForFunction('window.__ready === true', { timeout: 120000 });

      // GPU 预热 + 双 rAF 防首帧黑屏（Linux 下同时验证 WebGL 上下文未触发报错）
      await page.evaluate(async () => {
        if (typeof window.renderAt === 'function') {
          await window.renderAt(0);
        }
        await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      });
      const firstErr = await page.evaluate(() => window.__lastError);
      if (firstErr && process.platform === 'linux' && mode === 'egl' && glModes.includes('swiftshader')) {
        throw new Error(`EGL WebGL error: ${firstErr}`);
      }
      if (process.platform === 'linux' && !process.env.CHROME_GL_LOGGED) {
        process.env.CHROME_GL_LOGGED = '1';
        console.log(`[server] Linux Chromium launched with GL mode=${mode}`);
      }
      return { browser, page };
    } catch (err) {
      lastErr = err;
      if (browser) await browser.close().catch(() => {});
      if (process.platform === 'linux' && mode !== glModes[glModes.length - 1]) {
        console.warn(`[server] GL mode=${mode} failed (${err.message}), falling back to ${glModes[glModes.length - 1]}...`);
        continue;
      }
      throw lastErr;
    }
  }
  throw lastErr || new Error('Failed to launch Chromium');
}

export async function renderFrameAndWait(page, t) {
  await page.evaluate(async (tt) => {
    await window.renderAt(tt);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }, t);
  return page.evaluate(() => window.__lastError);
}

export function parseCliArgs(argv = process.argv.slice(2)) {
  const flags = {};
  const positional = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const eq = a.indexOf('=');
      if (eq >= 0) {
        flags[a.slice(2, eq)] = a.slice(eq + 1);
      } else {
        const key = a.slice(2);
        const next = argv[i + 1];
        if (next !== undefined && !next.startsWith('--')) {
          flags[key] = next;
          i++;
        } else {
          flags[key] = true;
        }
      }
    } else {
      positional.push(a);
    }
  }
  return { flags, positional };
}
