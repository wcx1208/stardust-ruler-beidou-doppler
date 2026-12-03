// tools/sheet.mjs — 单实例 Chrome 批量抽帧并调用 FFmpeg 拼接带时间戳的接触表
// 用法：
//   node tools/sheet.mjs [out.png] <t0> <t1> ...
//   node tools/sheet.mjs [--out sheet.png] [--count 6] [--cols 3] [--scale 640] [--notrans] [--nohud]
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ROOT,
  startServer,
  loadTimeline,
  findFfmpeg,
  launchRenderPage,
  renderFrameAndWait,
  parseCliArgs,
} from './_server.mjs';

const { flags, positional } = parseCliArgs();
const tl = loadTimeline();

let outRel = flags.out ? String(flags.out) : null;
let rawTimes = positional;
if (!outRel && positional.length > 0 && Number.isNaN(Number(positional[0]))) {
  outRel = positional[0];
  rawTimes = positional.slice(1);
}
const out = path.resolve(ROOT, outRel || 'sheet.png');
fs.mkdirSync(path.dirname(out), { recursive: true });

let times = rawTimes.map(Number).filter((x) => Number.isFinite(x));
if (times.length === 0 && typeof flags.times === 'string') {
  times = flags.times.split(',').map((s) => Number(s.trim())).filter((x) => Number.isFinite(x));
}
if (times.length === 0) {
  const count = Math.max(1, Number(flags.count ?? 6));
  const maxT = Math.max(0, tl.duration - 1 / tl.fps);
  times = Array.from({ length: count }, (_, i) =>
    count === 1 ? 0 : Number(((i / (count - 1)) * maxT).toFixed(2))
  );
}

const cols = Math.max(1, Number(flags.cols ?? Math.min(3, times.length)));
const rows = Math.ceil(times.length / cols);
const tileW = Math.max(160, Number(flags.scale ?? 640));
const tileH = Math.round((tileW * tl.height) / tl.width);

const qParams = new URLSearchParams();
if (flags.notrans) qParams.set('notrans', '1');
if (flags.nohud || flags.hud === '0') qParams.set('hud', '0');

const server = await startServer();
const port = server.address().port;
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'frames-sheet-'));

let browser;
try {
  const launched = await launchRenderPage({
    port,
    tl,
    query: qParams.toString(),
    onPageError: (e) => console.error('[sheet pageerror]', e.message),
  });
  browser = launched.browser;
  const { page } = launched;

  for (let i = 0; i < times.length; i++) {
    const t = times[i];
    const t0 = Date.now();
    const err = await renderFrameAndWait(page, t);
    if (err) console.error(`[sheet t=${t}] scene error:`, err);
    const frameFile = path.join(tmpDir, `${String(i).padStart(4, '0')}.png`);
    await page.screenshot({ path: frameFile, type: 'png' });
    console.log(`captured t=${t.toFixed(2)}s (${Date.now() - t0}ms)`);
  }

  await browser.close().catch(() => {});
  browser = null;
  server.close();

  const ff = findFfmpeg();
  const winFonts = [
    'C:/Windows/Fonts/consola.ttf',
    'C:/Windows/Fonts/arial.ttf',
    '/usr/local/share/fonts/beidou/consola.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
    '/System/Library/Fonts/Supplemental/Arial.ttf',
  ];
  const fontPath = winFonts.find((f) => fs.existsSync(f));
  const fontOpt = fontPath ? `fontfile='${fontPath.replace(':', '\\:')}':` : '';

  const inputs = times.flatMap((_, i) => ['-i', path.join(tmpDir, `${String(i).padStart(4, '0')}.png`)]);
  const filters = times.map((t, i) => {
    const fNum = Math.round(t * tl.fps);
    const label = `t=${t.toFixed(2)}s  f${String(fNum).padStart(5, '0')}`;
    return `[${i}:v]scale=${tileW}:${tileH},drawtext=${fontOpt}text='${label}':x=10:y=10:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=5[v${i}]`;
  });
  const concatInputs = times.map((_, i) => `[v${i}]`).join('');
  filters.push(`${concatInputs}concat=n=${times.length}:v=1:a=0,tile=${cols}x${rows}:padding=4:color=0x111318[out]`);

  execFileSync(
    ff,
    ['-y', '-v', 'error', ...inputs, '-filter_complex', filters.join(';'), '-map', '[out]', '-frames:v', '1', out],
    { stdio: ['ignore', 'inherit', 'inherit'] }
  );
  console.log(`wrote contact sheet: ${out} (${times.length} tiles, ${cols}x${rows})`);
} finally {
  if (browser) await browser.close().catch(() => {});
  if (server.listening) server.close();
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
process.exit(0);
