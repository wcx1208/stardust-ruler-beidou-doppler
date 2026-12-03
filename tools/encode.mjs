// tools/encode.mjs — RTX 5060 h264_nvenc 优先硬编 + BT.709 色彩/封装 + 自动 CPU 回退 + 可选 -14 LUFS 响度标准化
// 用法：node tools/encode.mjs <framesDir> <out.mp4> [audio.wav|mp3] [--cq 19] [--crf 18] [--cpu] [--loudnorm]
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { ROOT, findFfmpeg, loadTimeline, parseCliArgs } from './_server.mjs';

const { flags, positional } = parseCliArgs();
const tl = loadTimeline();

const dir = path.resolve(ROOT, String(flags.dir ?? positional[0] ?? 'frames'));
const out = path.resolve(ROOT, String(flags.out ?? positional[1] ?? 'out.mp4'));
const audioArg = flags.audio ?? positional[2] ?? null;
const audio = audioArg ? path.resolve(ROOT, String(audioArg)) : null;
const fps = Number(flags.fps ?? tl.fps ?? 24);
const cq = String(flags.cq ?? '19');
const crf = String(flags.crf ?? '18');
const forceCpu = Boolean(flags.cpu);
const useLoudnorm = Boolean(flags.loudnorm);

if (!fs.existsSync(dir)) {
  console.error(`[encode] frames directory not found: ${dir}`);
  process.exit(1);
}
const frameFiles = fs.readdirSync(dir).filter((f) => /^f\d+\.png$/i.test(f)).sort();
if (frameFiles.length === 0) {
  console.error(`[encode] no f*.png frames found in: ${dir}`);
  process.exit(1);
}
const startMatch = frameFiles[0].match(/^f(\d+)\.png$/i);
const startNumber = startMatch ? Number(startMatch[1]) : 0;

fs.mkdirSync(path.dirname(out), { recursive: true });
const ff = findFfmpeg();

function sleepSync(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function runFfmpeg(args) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      execFileSync(ff, args, { stdio: ['ignore', 'inherit', 'inherit'] });
      return;
    } catch (err) {
      const code = err?.code || '';
      if ((code === 'EBUSY' || code === 'EACCES') && attempt < 4) {
        console.log(`[encode] ffmpeg busy (${code}), retrying in 1s...`);
        sleepSync(1000);
        continue;
      }
      throw err;
    }
  }
}

function buildArgs(useNvenc) {
  const args = [
    '-y',
    '-framerate', String(fps),
    '-start_number', String(startNumber),
    '-i', path.join(dir, 'f%05d.png'),
  ];
  const hasAudio = audio && fs.existsSync(audio);
  if (hasAudio) {
    args.push('-i', audio);
  }
  args.push(
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709',
    '-color_primaries', 'bt709',
    '-color_trc', 'bt709',
    '-colorspace', 'bt709'
  );
  if (useNvenc) {
    args.push('-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', cq, '-b:v', '0', '-profile:v', 'high');
  } else {
    args.push('-c:v', 'libx264', '-threads', '2', '-preset', 'medium', '-crf', crf, '-profile:v', 'high');
  }
  args.push('-r', String(fps), '-movflags', '+faststart');

  if (hasAudio) {
    if (useLoudnorm) {
      args.push('-af', 'loudnorm=I=-14:TP=-1.5:LRA=11');
    }
    args.push('-c:a', 'aac', '-ar', '48000', '-b:a', '192k', '-ac', '2', '-shortest');
  }
  args.push(out);
  return args;
}

console.log(`[encode] ffmpeg=${ff}`);
console.log(`[encode] frames=${frameFiles.length} @ ${fps}fps (start=${startNumber})${audio && fs.existsSync(audio) ? ` + audio=${audio}` : ''}`);

let usedEncoder = forceCpu ? 'libx264' : 'h264_nvenc';
if (!forceCpu) {
  try {
    console.log(`[encode] trying GPU encoder: h264_nvenc (-preset p5 -cq ${cq})...`);
    runFfmpeg(buildArgs(true));
  } catch (err) {
    console.warn(`[encode] h264_nvenc failed, falling back to CPU libx264 -threads 2...`);
    usedEncoder = 'libx264';
    runFfmpeg(buildArgs(false));
  }
} else {
  console.log(`[encode] using CPU encoder: libx264 -threads 2 (-crf ${crf})...`);
  runFfmpeg(buildArgs(false));
}

const bytes = fs.statSync(out).size;
console.log(`[encode] done (${usedEncoder}): ${out} (${bytes} bytes)`);
