// tools/render.mjs — 生产级逐帧渲染器（默认 1 worker 防 OOM、GPU 预热+双 rAF、崩溃自动重启、断点续渲、输出 manifest.json）
// 用法：node tools/render.mjs [--from 0] [--to N] [--workers 1] [--dir frames] [--resume] [--every 1]
import fs from 'node:fs';
import path from 'node:path';
import {
  ROOT,
  startServer,
  loadTimeline,
  launchRenderPage,
  renderFrameAndWait,
  parseCliArgs,
} from './_server.mjs';

const { flags } = parseCliArgs();
const tl = loadTimeline();
const FPS = tl.fps;
const TOTAL = Math.round(tl.duration * FPS);
const from = Math.max(0, Number(flags.from ?? 0));
const to = Math.min(TOTAL - 1, Number(flags.to ?? TOTAL - 1));
const every = Math.max(1, Number(flags.every ?? 1));
const workers = Math.max(1, Number(flags.workers ?? 1));
const dir = path.resolve(ROOT, String(flags.dir ?? 'frames'));
fs.mkdirSync(dir, { recursive: true });

const qParams = new URLSearchParams();
if (flags.notrans) qParams.set('notrans', '1');
if (flags.nohud || flags.hud === '0') qParams.set('hud', '0');
if (flags.nosub || flags.sub === '0') qParams.set('nosub', '1');
if (flags.edition) qParams.set('edition', String(flags.edition));

const frames = [];
let skipped = 0;
for (let i = from; i <= to; i += every) {
  const file = path.join(dir, `f${String(i).padStart(5, '0')}.png`);
  if (flags.resume && fs.existsSync(file) && fs.statSync(file).size > 0) {
    skipped++;
    continue;
  }
  frames.push(i);
}

console.log(`rendering ${frames.length} frames (${from}..${to}, step=${every}, skipped=${skipped}) with ${workers} worker(s) -> ${dir}`);

const server = await startServer();
const port = server.address().port;

let done = 0;
const failed = [];
const errFrames = [];
const t0 = Date.now();

async function worker(k) {
  let browser = null;
  let page = null;
  let crashed = false;

  const ensure = async () => {
    if (browser) await browser.close().catch(() => {});
    const launched = await launchRenderPage({
      port,
      tl,
      query: qParams.toString(),
      onPageError: (e) => console.log(`[w${k} pageerror]`, e.message),
      onError: () => {
        crashed = true;
        console.log(`[w${k}] renderer crashed, restarting...`);
      },
    });
    browser = launched.browser;
    page = launched.page;
    crashed = false;
  };

  if (frames.length > k) {
    await ensure();
  }

  for (let n = k; n < frames.length; n += workers) {
    const i = frames[n];
    const file = path.join(dir, `f${String(i).padStart(5, '0')}.png`);
    let ok = false;
    for (let attempt = 0; attempt < 4 && !ok; attempt++) {
      if (crashed || !page) {
        await ensure();
      }
      try {
        const err = await renderFrameAndWait(page, i / FPS);
        if (err) {
          console.log(`[w${k}] frame ${i} scene error: ${err}`);
          errFrames.push(i);
        }
        const shot = await page.screenshot({ type: 'png' });
        if (crashed) continue;
        fs.writeFileSync(file, shot);
        ok = true;
      } catch (e) {
        console.log(`[w${k}] frame ${i} attempt ${attempt + 1} failed: ${e.message.split('\n')[0]}`);
        crashed = true;
      }
    }
    if (!ok) failed.push(i);
    done++;
    if (done % 50 === 0 || done === frames.length) {
      const el = Math.max(0.001, (Date.now() - t0) / 1000);
      const rate = done / el;
      const eta = rate > 0 ? Math.round((frames.length - done) / rate) : 0;
      console.log(`${done}/${frames.length}  ${rate.toFixed(2)} fps  eta ${eta}s`);
    }
  }

  if (browser) await browser.close().catch(() => {});
}

try {
  await Promise.all(Array.from({ length: workers }, (_, k) => worker(k)));
} finally {
  server.close();
}

const elapsedSec = Number(((Date.now() - t0) / 1000).toFixed(2));
const manifest = {
  fps: FPS,
  width: tl.width,
  height: tl.height,
  duration: tl.duration,
  from,
  to,
  every,
  workers,
  rendered: done - failed.length,
  skipped,
  failed,
  sceneErrors: errFrames,
  elapsedSec,
  date: new Date().toISOString(),
};
fs.writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(manifest, null, 2));
console.log(`done in ${elapsedSec}s; rendered=${manifest.rendered}, skipped=${skipped}, failed=${failed.length ? failed.join(',') : 'none'}, sceneErrors=${errFrames.length}`);
process.exit(failed.length > 0 ? 1 : 0);
