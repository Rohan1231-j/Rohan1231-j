// NEURAL HORIZON — native vertical (1080x1920) renderer for social cutdowns.
// Each short = one documentary scene, drawn at 2x into an offscreen buffer and
// framed by a keyframed virtual camera (pan + zoom) that follows the narration,
// so diagrams are shown near 1:1 instead of letterboxed at 56%.
'use strict';
const VW = 1080, VH = 1920;
const PANEL = { y: 560, h: 980 };           // camera viewport on the vertical canvas
const SS = 2;                                // supersampling of the scene buffer

// camera keys: [time (fn of line starts), centerX, centerY, zoom]  (zoom = output px per scene px)
const SHORTS = [
  { type: 'llm_journey', kicker: 'HOW AI ACTUALLY WORKS', hook: ['What happens when you', 'ask AI a question?'],
    cam: S => [[0, 840, 520, .85], [S.at(1) + .3, 900, 520, .85], [S.at(2) + .3, 580, 560, 1], [S.at(2) + 3, 1400, 560, 1],
      [S.at(3) + .3, 640, 560, .95], [S.at(3) + 4, 1490, 545, 1], [S.at(4) + .3, 540, 545, 1], [S.at(4) + 3.2, 1385, 520, 1]] },
  { type: 'token_compare', kicker: 'AI COST HACK', hook: ['Same answer.', '91% fewer tokens.'],
    cam: S => [[0, 1075, 540, .78], [S.at(1) + .1, 960, 520, .66], [S.at(2) + .3, 540, 515, 1], [S.at(3) + .3, 1380, 515, 1],
      [S.at(4) + .6, 540, 515, 1], [S.at(4) + 2.9, 1380, 500, 1], [S.at(5) - .3, 900, 600, .75]] },
  { type: 'rag', kicker: 'RAG, EXPLAINED', hook: ['How AI answers from', 'YOUR documents'],
    cam: S => [[0, 1040, 540, .75], [S.at(1) + .2, 580, 560, .95], [S.at(2) + .2, 980, 520, 1], [S.at(3) + .2, 1255, 520, .8],
      [S.at(4) + .2, 1500, 610, 1], [S.at(5) - .3, 960, 640, .72]] },
  { type: 'agents', kicker: 'CHATBOT VS AGENT', hook: ['A chatbot answers.', 'An agent acts.'],
    cam: S => [[0, 1075, 540, .76], [S.at(1) + .2, 960, 520, .95], [S.at(2) + .2, 800, 540, 1], [S.at(3) + .2, 1170, 540, .8],
      [S.at(4) - .2, 1000, 560, .67]] },
];
const MOVE = 1.3; // seconds per camera move

const SB = document.createElement('canvas'); SB.width = W * SS; SB.height = H * SS;
const sbc = SB.getContext('2d');
const vc = document.getElementById('c'); vc.width = VW; vc.height = VH;
const v = vc.getContext('2d');
let VVIG;
function vVignette() {
  VVIG = document.createElement('canvas'); VVIG.width = VW; VVIG.height = VH; const g = VVIG.getContext('2d');
  const r = g.createRadialGradient(VW / 2, VH / 2, VW * .45, VW / 2, VH / 2, VH * .72);
  r.addColorStop(0, 'rgba(0,0,0,0)'); r.addColorStop(1, 'rgba(0,0,0,0.6)'); g.fillStyle = r; g.fillRect(0, 0, VW, VH);
}

function camAt(keys, t) {
  let k = 0; while (k + 1 < keys.length && t >= keys[k + 1][0]) k++;
  const a = keys[k], b = keys[k + 1];
  if (!b) return a.slice(1);
  // hold a, then move to b over MOVE seconds ending at b's time
  const p = E.io(P(t, b[0] - MOVE, b[0]));
  const lz = lerp(Math.log(a[3]), Math.log(b[3]), p);
  return [lerp(a[1], b[1], p), lerp(a[2], b[2], p), Math.exp(lz)];
}
// first key applies from t=0; shift every key so the move *ends* at its time (except first)
function clipInfo(i) {
  const cfg = SHORTS[i]; const sc = TL.scenes.find(s => s.type === cfg.type);
  const t0 = .45, dur = sc.dur - .9;
  const S = ctxFor(sc, 0);
  const keys = cfg.cam(S).map((k, j) => j ? [k[0] + MOVE * .55, k[1], k[2], k[3]] : k);
  return { cfg, sc, t0, dur, keys };
}
window.clipDuration = i => clipInfo(i).dur;

function wordsTimed(sc) {
  const out = [];
  for (const L of sc.lines) {
    const words = L.text.split(' '); const tot = words.reduce((s, w) => s + w.length + 1, 0);
    let t = L.s; const chunks = []; let cur = [];
    words.forEach(w => { if (cur.length && (cur.join(' ') + ' ' + w).length > 20) { chunks.push(cur); cur = []; } cur.push(w); if (/[.?!:]$/.test(w) && cur.join(' ').length > 8) { chunks.push(cur); cur = []; } });
    if (cur.length) chunks.push(cur);
    for (const ch of chunks) {
      const ws = ch.map(w => { const d = (L.e - L.s) * (w.length + 1) / tot; const o = { w, s: t, e: t + d }; t += d; return o; });
      out.push({ who: L.who, s: ws[0].s, e: ws[ws.length - 1].e, ws, line: L });
    }
  }
  return out;
}

function renderV(i, ct) {
  const { cfg, sc, t0, dur, keys } = clipInfo(i);
  const t = t0 + ct; const gt = sc.start + t; const acc = ACC[sc.ch];
  // ---- scene into supersampled buffer
  sbc.setTransform(SS, 0, 0, SS, 0, 0);
  drawScene(sbc, sc, t, gt);
  // ---- vertical background
  v.setTransform(1, 0, 0, 1, 0, 0);
  const [a, b] = BGC[sc.ch];
  const g = v.createLinearGradient(0, 0, 0, VH); g.addColorStop(0, a); g.addColorStop(.5, b); g.addColorStop(1, a);
  v.fillStyle = g; v.fillRect(0, 0, VW, VH);
  v.save(); v.globalCompositeOperation = 'lighter';
  glowDot(v, VW * .5 + Math.sin(gt * .2) * 200, 300, 700, acc, .10); glowDot(v, VW * .3, 1650, 600, acc, .07);
  for (let k = 0; k < 70; k++) { const x = hash(k) * VW, y = (hash(k + 50) * VH - gt * 10 * (.3 + hash(k + 9))) % VH; v.fillStyle = hexA(acc, .25 * hash(k + 3)); v.fillRect(x, (y + VH) % VH, 2, 2); }
  v.restore();
  // ---- camera viewport (feathered, full-bleed)
  const [cx, cy, z] = camAt(keys, t);
  let sw = VW / z, sh = PANEL.h / z;
  let sx = clamp(cx - sw / 2, 0, Math.max(0, W - sw)), sy = cy - sh / 2;
  if (sh <= H) sy = clamp(sy, 0, H - sh);
  // when the viewport is taller than the scene, draw only the scene part
  const dy0 = PANEL.y + Math.max(0, -sy) * z, syc = Math.max(0, sy), shc = Math.min(H, sy + sh) - syc;
  v.save(); v.beginPath(); v.rect(0, PANEL.y, VW, PANEL.h); v.clip();
  v.drawImage(SB, sx * SS, syc * SS, sw * SS, shc * SS, 0, dy0, VW, shc * z);
  v.restore();
  // feather top/bottom of the viewport + scene edges
  const fe = (y0, y1) => { const f = v.createLinearGradient(0, y0, 0, y1); f.addColorStop(0, hexA(a, 1)); f.addColorStop(1, hexA(a, 0)); v.fillStyle = f; v.fillRect(0, Math.min(y0, y1), VW, Math.abs(y1 - y0)); };
  const top = Math.max(PANEL.y, dy0), bot = Math.min(PANEL.y + PANEL.h, dy0 + shc * z);
  fe(top - 1, top + 90); fe(bot + 1, bot - 110);
  if (top > PANEL.y) { v.fillStyle = a; } // (area above is already background)
  // ---- hook
  const endc = dur - 3.2; const hookA = 1 - P(ct, endc - .3, endc);
  const pop = 1 + .14 * (1 - E.out(P(ct, 0, .35)));
  txt(v, cfg.kicker, VW / 2, 210, { size: 32, w: 700, f: F.mono, ls: 8, align: 'center', color: acc, a: hookA });
  v.save(); v.translate(VW / 2, 330); v.scale(pop, pop);
  cfg.hook.forEach((l, k) => txt(v, l, 0, k * 100, { size: 84, w: 700, f: F.head, align: 'center', a: hookA, glow: 18, glowColor: 'rgba(0,0,0,0.6)' }));
  v.restore();
  // ---- captions
  const caps = wordsTimed(sc);
  const cur = caps.find(c => t >= c.s && t < c.e + .25 && t < sc.dur);
  if (cur && ct < endc) {
    const o = { size: 70, w: 800, f: F.ui };
    const words = cur.ws.map(x => x.w); const full = words.join(' '); const tw = measure(v, full, o);
    const lines = tw > VW - 140 ? [words.slice(0, Math.ceil(words.length / 2)), words.slice(Math.ceil(words.length / 2))] : [words];
    const base = 1660; const sp = measure(v, ' ', o);
    let idx = 0;
    if (cur.who !== 'N') txt(v, TL.speakers[cur.who].name.toUpperCase(), VW / 2, base - 100, { size: 28, w: 700, f: F.mono, ls: 6, align: 'center', color: PEOPLE[cur.who].acc });
    const ap = E.out(P(t, cur.s, cur.s + .15));
    lines.forEach((ln, li) => {
      const lw = measure(v, ln.join(' '), o); let x = VW / 2 - lw / 2; const y = base + li * 86;
      ln.forEach(w => {
        const ww = cur.ws[idx]; const on = t >= ww.s; const now = on && t < ww.e;
        const s = now ? 1 + .08 * (1 - E.out(P(t, ww.s, ww.s + .12))) : 1;
        const cw = measure(v, w, o);
        v.save(); v.translate(x + cw / 2, y - 25); v.scale(s, s);
        txt(v, w, -cw / 2, 25, { ...o, stroke: 'rgba(5,7,14,0.9)', lw: 10, a: ap });
        txt(v, w, -cw / 2, 25, { ...o, color: now ? acc : on ? '#ffffff' : 'rgba(255,255,255,0.55)', a: ap });
        v.restore();
        x += cw + sp; idx++;
      });
    });
  }
  // ---- footer + progress
  txt(v, `NEURAL HORIZON  ·  PART ${i + 1} / ${SHORTS.length}`, VW / 2, 1850, { size: 24, w: 600, f: F.mono, ls: 5, align: 'center', color: '#8b97b5' });
  v.fillStyle = 'rgba(255,255,255,0.1)'; v.fillRect(0, VH - 12, VW, 12);
  v.fillStyle = acc; v.fillRect(0, VH - 12, VW * clamp(ct / dur), 12);
  // ---- end card
  const ea = P(ct, endc, endc + .4);
  if (ea > 0) {
    v.fillStyle = `rgba(3,4,8,${.78 * ea})`; v.fillRect(0, 0, VW, VH - 12);
    const s = 1 + .12 * (1 - E.out(ea));
    v.save(); v.translate(VW / 2, 900); v.scale(s, s);
    txt(v, 'NEURAL HORIZON', 0, 0, { size: 84, w: 700, f: F.head, ls: 10, align: 'center', a: ea });
    txt(v, 'A JOURNEY INTO ARTIFICIAL INTELLIGENCE', 0, 64, { size: 24, w: 600, f: F.mono, ls: 5, align: 'center', color: acc, a: ea });
    v.restore();
    pill(v, 'WATCH THE FULL FILM  →', VW / 2, 1100, acc, { size: 30, align: 'center', solid: true, a: P(ct, endc + .4, endc + .8) });
    for (let k = 0; k < 5; k++) { v.globalAlpha = P(ct, endc + .6 + k * .1, endc + .9 + k * .1); v.fillStyle = STAGE_COL[k]; v.beginPath(); v.arc(VW / 2 - 120 + k * 60, 1230, 8, 0, 7); v.fill(); glowDot(v, VW / 2 - 120 + k * 60, 1230, 26, STAGE_COL[k], 1); v.globalAlpha = 1; }
  }
  // ---- fades, vignette, grain
  const f = Math.max(1 - P(ct, 0, .25), P(ct, dur - .5, dur));
  v.drawImage(VVIG, 0, 0);
  const gr = GRAIN[Math.round(gt * 30) % 4];
  v.save(); v.globalCompositeOperation = 'overlay'; for (let x = 0; x < VW; x += 256) for (let y = 0; y < VH; y += 256) v.drawImage(gr, x, y); v.restore();
  if (f > 0) { v.fillStyle = `rgba(0,0,0,${f})`; v.fillRect(0, 0, VW, VH); }
}
window.renderV = renderV;
window.clipInfoJSON = i => { const c = clipInfo(i); return { start: c.sc.start + c.t0, dur: c.dur, type: c.cfg.type }; };
