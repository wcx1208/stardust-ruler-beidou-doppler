// tools/serve.mjs — 本地实时预览服务器（带时间轴拖拽、播放/暂停、幕次跳转、帧号/秒数显示与 HUD/转场开关）
// 用法：node tools/serve.mjs [--port 8123]
import { startServer, loadTimeline, parseCliArgs } from './_server.mjs';

const { flags, positional } = parseCliArgs();
const port = Number(flags.port ?? positional[0] ?? 8123);
const host = String(flags.host ?? '127.0.0.1');

function renderPreviewHtml(tl) {
  const scenesJson = JSON.stringify(tl.scenes);
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Frames Live Preview</title>
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%;
    background: #0b0d12; color: #e5e7eb;
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    display: flex; flex-direction: column; overflow: hidden;
  }
  .viewport {
    flex: 1; display: flex; align-items: center; justify-content: center;
    padding: 16px; min-height: 0; background: #050608;
  }
  iframe {
    width: 100%; height: 100%; max-width: 100%; max-height: 100%;
    aspect-ratio: ${tl.width} / ${tl.height};
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 6px; background: #000;
  }
  .bar {
    background: #131722; border-top: 1px solid rgba(255,255,255,0.1);
    padding: 10px 18px; display: flex; flex-direction: column; gap: 8px;
  }
  .row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  button, label.toggle {
    background: #1f2636; color: #f1f5f9; border: 1px solid rgba(255,255,255,0.14);
    border-radius: 6px; padding: 6px 12px; font-size: 13px; cursor: pointer;
    user-select: none;
  }
  button:hover { background: #2c364d; }
  button.active { background: #d4af7a; color: #111827; border-color: #d4af7a; font-weight: 700; }
  input[type="range"] { flex: 1; min-width: 200px; accent-color: #d4af7a; cursor: pointer; }
  .readout {
    font-family: "Consolas", monospace; font-size: 13px; color: #cbd5e1;
    min-width: 240px; text-align: right;
  }
  .scenes { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .scenes-label { font-size: 12px; color: #94a3b8; margin-right: 4px; }
</style>
</head>
<body>
<div class="viewport">
  <iframe id="player" src="/index.html"></iframe>
</div>
<div class="bar">
  <div class="row">
    <button id="playBtn">播放</button>
    <button id="stepBack">-1帧</button>
    <button id="stepFwd">+1帧</button>
    <input id="scrubber" type="range" min="0" max="${tl.duration}" step="0.001" value="0">
    <label class="toggle"><input id="hudChk" type="checkbox" checked> HUD</label>
    <label class="toggle"><input id="transChk" type="checkbox" checked> 转场</label>
    <div class="readout" id="readout">f00000 | 0.00s / ${tl.duration.toFixed(2)}s</div>
  </div>
  <div class="scenes" id="sceneBar">
    <span class="scenes-label">幕次跳转:</span>
  </div>
</div>
<script>
const TL = { fps: ${tl.fps}, duration: ${tl.duration}, scenes: ${scenesJson} };
const iframe = document.getElementById('player');
const playBtn = document.getElementById('playBtn');
const scrubber = document.getElementById('scrubber');
const readout = document.getElementById('readout');
const sceneBar = document.getElementById('sceneBar');
const hudChk = document.getElementById('hudChk');
const transChk = document.getElementById('transChk');

let currentT = 0;
let playing = false;
let lastTs = 0;
let rendering = false;

function currentScene(t) {
  return TL.scenes.find(s => t >= s.from && t < s.to) || TL.scenes[TL.scenes.length - 1];
}

function updateUI(t) {
  const frame = Math.round(t * TL.fps);
  const sc = currentScene(t);
  const scTag = sc ? ('[' + sc.id + ':' + (sc.mode || 'three') + ']') : '';
  readout.textContent = 'f' + String(frame).padStart(5, '0') + ' | ' + t.toFixed(2) + 's / ' + TL.duration.toFixed(2) + 's ' + scTag;
  scrubber.value = String(t);
  document.querySelectorAll('.scene-btn').forEach(btn => {
    btn.classList.toggle('active', sc && btn.dataset.id === sc.id);
  });
}

async function seek(t) {
  currentT = Math.max(0, Math.min(TL.duration, t));
  updateUI(currentT);
  const win = iframe.contentWindow;
  if (!win || !win.__ready || typeof win.renderAt !== 'function') return;
  if (rendering) return;
  rendering = true;
  try { await win.renderAt(currentT); } finally { rendering = false; }
}

function reloadIframe() {
  const q = new URLSearchParams();
  if (!hudChk.checked) q.set('hud', '0');
  if (!transChk.checked) q.set('notrans', '1');
  const qs = q.toString();
  iframe.src = '/index.html' + (qs ? '?' + qs : '');
}

iframe.addEventListener('load', () => {
  const timer = setInterval(() => {
    const win = iframe.contentWindow;
    if (win && win.__ready) {
      clearInterval(timer);
      seek(currentT);
    }
  }, 50);
});

TL.scenes.forEach(s => {
  const btn = document.createElement('button');
  btn.className = 'scene-btn';
  btn.dataset.id = s.id;
  btn.textContent = s.id + ' (' + s.from + '-' + s.to + 's)';
  btn.onclick = () => { playing = false; playBtn.textContent = '播放'; seek(s.from + 0.01); };
  sceneBar.appendChild(btn);
});

playBtn.onclick = () => {
  playing = !playing;
  playBtn.textContent = playing ? '暂停' : '播放';
  lastTs = performance.now();
  if (playing) requestAnimationFrame(loop);
};

function loop(now) {
  if (!playing) return;
  const dt = (now - lastTs) / 1000;
  lastTs = now;
  let next = currentT + dt;
  if (next >= TL.duration) next = 0;
  seek(next);
  requestAnimationFrame(loop);
}

scrubber.oninput = (e) => {
  playing = false;
  playBtn.textContent = '播放';
  seek(parseFloat(e.target.value));
};
document.getElementById('stepBack').onclick = () => { playing = false; playBtn.textContent = '播放'; seek(currentT - 1 / TL.fps); };
document.getElementById('stepFwd').onclick = () => { playing = false; playBtn.textContent = '播放'; seek(currentT + 1 / TL.fps); };
hudChk.onchange = reloadIframe;
transChk.onchange = reloadIframe;
</script>
</body>
</html>`;
}

const server = await startServer({
  host,
  port,
  extraHandler(req, res, u) {
    if (u === '/' || u === '/preview') {
      const tl = loadTimeline();
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' });
      res.end(renderPreviewHtml(tl));
      return true;
    }
    return false;
  },
});

const addr = server.address();
console.log(`[serve] 实时预览已启动: http://${host}:${addr.port}/`);
console.log(`[serve] 纯净画布入口: http://${host}:${addr.port}/index.html`);
