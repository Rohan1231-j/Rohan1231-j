// Render the native-vertical shorts: node render_vertical.mjs <out_dir> [workers] [--stills clip:t,...]
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
const req = createRequire(import.meta.url);
let pw; try { pw = req('playwright'); } catch { pw = req(process.env.PLAYWRIGHT_PATH || '/opt/node-tools/node_modules/playwright'); }
const here = path.dirname(fileURLToPath(import.meta.url));
const url = 'file://' + path.join(here, 'vertical.html') + '?render';
const [outDir, wArg, flag, spec] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const browser = await pw.chromium.launch();
async function page() {
  const p = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('pageerror', e => console.error('PAGEERR', e.message));
  await p.goto(url); await p.evaluate(() => window.ready); return p;
}
const grab = (p, i, t) => p.evaluate(([i, t]) => { renderV(i, t); return document.getElementById('c').toDataURL('image/jpeg', 0.94).split(',')[1]; }, [i, t]);
if (flag === '--stills') {
  const p = await page();
  for (const s of spec.split(',')) { const [i, t] = s.split(':').map(Number); fs.writeFileSync(path.join(outDir, `c${i}_${t.toFixed(1).padStart(5, '0')}.jpg`), Buffer.from(await grab(p, i, t), 'base64')); }
  await browser.close(); process.exit(0);
}
const workers = +(wArg || 4);
const p0 = await page();
const clips = await p0.evaluate(() => [0, 1, 2, 3].map(i => clipInfoJSON(i)));
fs.writeFileSync(path.join(outDir, 'clips.json'), JSON.stringify(clips));
const jobs = []; // split every clip across workers
clips.forEach((c, i) => { const N = Math.round(c.dur * 30); const per = Math.ceil(N / workers); for (let w = 0; w < workers; w++) { const a = w * per, b = Math.min(N, a + per); if (a < b) jobs.push({ i, w, a, b }); } });
const pages = [p0, ...(await Promise.all(Array.from({ length: workers - 1 }, page)))];
let next = 0; const t0 = Date.now();
await Promise.all(pages.map(async p => {
  while (next < jobs.length) {
    const j = jobs[next++];
    const out = path.join(outDir, `clip${j.i}.part${j.w}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = j.a; f < j.b; f++) {
      const buf = Buffer.from(await grab(p, j.i, f / 30), 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
    console.log(`clip${j.i} part${j.w} done ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
}));
await browser.close();
