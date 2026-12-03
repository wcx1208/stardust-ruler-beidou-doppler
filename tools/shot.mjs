// tools/shot.mjs — 单帧快速预览：node tools/shot.mjs <t秒> [out.png] [--notrans] [--nohud]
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

const { flags, positional } = parseCliArgs();
const t = Number(flags.t ?? positional[0] ?? 0);
const out = path.resolve(ROOT, String(flags.out ?? positional[1] ?? 'shot.png'));
fs.mkdirSync(path.dirname(out), { recursive: true });

const qParams = new URLSearchParams();
if (flags.notrans) qParams.set('notrans', '1');
if (flags.nohud || flags.hud === '0') qParams.set('hud', '0');
if (flags.nosub || flags.sub === '0') qParams.set('nosub', '1');
if (flags.edition) qParams.set('edition', String(flags.edition));

const tl = loadTimeline();
const server = await startServer();
const port = server.address().port;

let browser;
try {
  const launched = await launchRenderPage({
    port,
    tl,
    query: qParams.toString(),
    onPageError: (e) => console.error('[shot pageerror]', e.message),
  });
  browser = launched.browser;
  const { page } = launched;

  const t0 = Date.now();
  const err = await renderFrameAndWait(page, t);
  if (err) console.error('[shot scene error]', err);
  await page.screenshot({ path: out, type: 'png' });
  console.log(`saved ${out} (t=${t}s, ${Date.now() - t0}ms)`);
} finally {
  if (browser) await browser.close().catch(() => {});
  server.close();
}
process.exit(0);
