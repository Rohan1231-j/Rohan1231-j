"""Original 100 BPM track for the Kashi reel, synced to kashi_timeline.py.
python3 make_music_kashi.py <uploads_dir> <full.wav> <sfx_only.wav>
Everything is synthesised except the real water / road sound taken from the trip clips."""
import importlib, os, subprocess, sys, wave
from pathlib import Path
import numpy as np
TL = importlib.import_module(os.environ.get("TIMELINE", "kashi_timeline"))
BEAT, BREAK, DROPS, DUR, OUTRO, SHOTS = TL.BEAT, TL.BREAK, TL.DROPS, TL.DUR, TL.OUTRO, TL.SHOTS

SR = 44100
N = round(DUR * SR)
rng = np.random.default_rng(8)
B = lambda b: b * BEAT
hz = lambda m: 440 * 2 ** ((m - 69) / 12)


def filt(x, lo=0, hi=0):
    X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if lo: m /= 1 + (lo / np.maximum(f, 1)) ** 4
    if hi: m /= 1 + (f / hi) ** 4
    return np.fft.irfft(X * m, len(x))


def put(buf, s, t):
    i = round(t * SR)
    if i < 0: s, i = s[-i:], 0
    j = min(N, i + len(s))
    if j > i: buf[i:j] += s[:j - i]


def tt(d): return np.arange(int(d * SR)) / SR


def reverb(x, decay, mix):
    t = tt(decay * 4)
    ir = filt(rng.standard_normal(len(t)) * np.exp(-t / decay), 250, 6000)
    ir /= np.sqrt((ir ** 2).sum())
    L = len(x) + len(t)
    return x * (1 - mix) + np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[:len(x)] * mix * 1.6


def bell(f=620, d=3.5):      # temple ghanta: inharmonic partials
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * r * t + r) * np.exp(-t * k) for r, a, k in
               [(.5, .5, .8), (1, 1, 1.1), (1.19, .6, 1.6), (1.51, .5, 2), (2.0, .6, 2.4), (2.74, .35, 4), (3.76, .25, 6), (5.1, .15, 9)]) * .3


def damru(f, l=1.):
    t = tt(.14)
    return (np.sin(2 * np.pi * np.cumsum(f * (1 + .5 * np.exp(-t * 60))) / SR) * np.exp(-t * 32) + filt(rng.standard_normal(len(t)), 1800, 6500) * np.exp(-t * 90) * .6) * .5 * l


def dhol(l=1.):
    t = tt(.5)
    return np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(58 + 95 * np.exp(-t * 28)) / SR) * np.exp(-t * 7)) * l


def tali(l=1.):              # bright dhol rim / clap
    t = tt(.3)
    return (filt(rng.standard_normal(len(t)), 900, 7000) * np.exp(-t * 26) + .5 * np.sin(2 * np.pi * 330 * t) * np.exp(-t * 35)) * .5 * l


def manjira(l=1.):
    t = tt(.35)
    return sum(np.sin(2 * np.pi * f * t) for f in (4210, 5330, 6870)) * np.exp(-t * 16) * .05 * l


def sub(m, d):
    t = tt(d)
    return np.tanh(2 * np.sin(2 * np.pi * hz(m) * t)) * np.exp(-t * 1.1) * np.minimum(1, t * 250) * np.minimum(1, (d - t) / .04) * .55


def flute(m, d, prev=None):  # bansuri-ish lead with slide + vibrato + breath
    t = tt(d + .12)
    mm = m + ((prev - m) * np.exp(-t * 22) if prev else 0) + .18 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / .4)
    ph = 2 * np.pi * np.cumsum(hz(mm)) / SR
    e = np.minimum(1, t / .05) * np.minimum(1, (d + .12 - t) / .12)
    return (np.sin(ph) + .28 * np.sin(2 * ph) + .1 * np.sin(3 * ph) + filt(rng.standard_normal(len(t)), 1500, 5000) * .06) * e * .3


def whoosh(d=.42):
    t = np.linspace(0, 1, int(d * SR)); n = rng.standard_normal(len(t))
    return (filt(n, 200, 1200) * (1 - t) + filt(n, 1200, 8000) * t) * np.sin(np.pi * t) ** 1.6 * .5


def boom(l=1.):
    t = tt(1.8)
    return (np.sin(2 * np.pi * np.cumsum(36 + 70 * np.exp(-t * 9)) / SR) * np.exp(-t * 2.4) + filt(rng.standard_normal(len(t)), 1500) * np.exp(-t * 24) * .4) * l


def riser(d):
    t = np.linspace(0, 1, int(d * SR))
    return (filt(rng.standard_normal(len(t)), 1000, 10000) * .5 + .25 * np.sin(2 * np.pi * np.cumsum(180 + 900 * t ** 2) / SR)) * t ** 2.4 * .5


def strings(ms, d, bright=1800):   # wide detuned ensemble
    t = tt(d + .4)
    x = sum(((t * hz(m + dt) + p) % 1) * 2 - 1 for m in ms for dt, p in ((-.09, .1), (-.03, .5), (.04, .8), (.1, .3)))
    vib = 1 + .06 * np.sin(2 * np.pi * 5.5 * t)
    return filt(x * vib, 120, bright) * np.minimum(1, t / .12) * np.minimum(1, (d + .4 - t) / .4) * .035


def choir(ms, d):                  # 'aah' = saw through vowel formants
    t = tt(d + .5)
    x = sum(((t * hz(m + dt + .12 * np.sin(2 * np.pi * 4.6 * 0)) + p) % 1) * 2 - 1 for m in ms for dt, p in ((-.12, 0), (0, .4), (.11, .7)))
    X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    X *= sum(g * np.exp(-((f - c) / w) ** 2) for c, w, g in ((700, 130, 1), (1150, 160, .6), (2700, 300, .25)))
    return np.fft.irfft(X, len(x)) * np.minimum(1, t / .3) * np.minimum(1, (d + .5 - t) / .5) * .14


def brass(ms, d):
    t = tt(d)
    x = sum(((t * hz(m + dt)) % 1) * 2 - 1 for m in ms for dt in (-.07, .06))
    return np.tanh(filt(x, 60, 1100) * .5) * np.minimum(1, t / .03) * np.exp(-t * 1.6) * .5


def taiko(l=1.):
    t = tt(1.1)
    return (np.sin(2 * np.pi * np.cumsum(62 + 60 * np.exp(-t * 22)) / SR) * np.exp(-t * 4.5) + filt(rng.standard_normal(len(t)), 150, 1500) * np.exp(-t * 30) * .5) * l


drop = lambda b: DROPS[0] <= b < BREAK[0] or DROPS[1] <= b < OUTRO
drone, lead, dr, bs, sfx = (np.zeros(N) for _ in range(5))
# tanpura: Pa-sa-sa-SA in D, each pluck with a slow harmonic shimmer (jivari)
for k in range(int(DUR / (BEAT)) + 1):
    m = (45, 50, 50, 38)[k % 4]
    t = tt(3.)
    s = sum(np.sin(2 * np.pi * hz(m) * h * t) * np.exp(-t * (.9 + .12 * h)) * (.5 + .5 * np.sin(2 * np.pi * (.4 * t - h * .11))) / h ** .7 for h in range(1, 16))
    put(drone, s * np.minimum(1, t * 120) * .11, B(k))
# melody in raag Bhairav (D Eb F# G A Bb C#)
MEL = [(0, 69, 1.5), (1.5, 70, .5), (2, 69, 1.5),
       (4, 74, 1.5), (5.5, 73, .5), (6, 70, 1), (7, 69, 1), (8, 66, 1), (9, 67, 1), (10, 69, 2),
       (12, 74, 1), (13, 75, .5), (13.5, 74, .5), (14, 73, 1), (15, 70, 1), (16, 69, 1), (17, 66, .75),
       (18, 62, 1.5), (19.5, 63, .5), (20, 66, 1.6),
       (22, 74, 1.5), (23.5, 75, .5), (24, 78, 1), (25, 75, 1), (26, 74, 1.5), (27.5, 73, .5), (28, 70, 1), (29, 69, 1), (30, 74, 2),
       (32, 70, 1), (33, 69, 1), (34, 66, .7), (34.7, 63, .4), (35.1, 62, .8)]
MEL = getattr(TL, "MEL", MEL)
pv = None
for b, m, d in MEL:
    put(lead, flute(m, B(d), pv), B(b)); pv = m
# dhol groove (16th grid), manjira, 808
for b in range(TL.BEATS):
    if not drop(b): continue
    p = b % 4
    for off, l in {0: [(0, 1), (.75, .6)], 1: [(.5, .8)], 2: [(.25, .55), (.5, .8)], 3: [(.5, .6), (.75, .7)]}[p]:
        put(dr, dhol(l), B(b + off))
    if p in (1, 3): put(dr, tali(), B(b))
    for q in range(4):
        put(dr, manjira((1, .4, .8, .4)[q]), B(b + q / 4))
        put(dr, damru(430 if q % 2 else 560, (.5, .22, .35, .22)[q]), B(b + q / 4))
    if p == 0: put(bs, sub(38, B(1.5)), B(b)); put(bs, sub(38, B(.9)), B(b + 2))
    if p == 3: put(bs, sub(39 if (b // 4) % 2 else 33, B(.95)), B(b))
# damru rolls into each drop, then the silent "blink"
for d in DROPS:
    n, st = 0, d - 2
    while st < d - .28:
        put(sfx, damru(560 if n % 2 else 430, .35 + .55 * (st - d + 2) / 2), B(st))
        st += .25 if st < d - 1 else .125
        n += 1
    put(sfx, riser(B(2) - .13), B(d - 2))
for a, b, _, _, tr in SHOTS:
    if tr.startswith("whip") or tr == "zoom": put(sfx, whoosh() * .8, B(a) - .25)
    if tr == "hit":
        big = a in DROPS
        put(sfx, boom(1 if big else .45), B(a))
        put(sfx, bell(620) * (.75 if big else .4), B(a))
    if tr == "dissolve": put(sfx, whoosh(1.) * .35, B(a) - .5)
for b, l in getattr(TL, "BELLS", ((0, .55), (18, .4), (24.5, .2), (32, .45), (34, .25))): put(sfx, bell(620 if b % 4 else 465) * l, B(b))
sfx = reverb(sfx, .5, .25)


def nat(prefix, ss, d, lvl, lo):
    f = next(Path(sys.argv[1]).glob(prefix + "*"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(d), "-i", str(f), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = filt(np.frombuffer(raw, np.float32).astype(float), lo, 9000)
    x *= lvl / (np.sqrt((x ** 2).mean()) + 1e-9)
    e = np.minimum(1, np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) / (.25 * SR))
    return np.clip(x, -5 * lvl, 5 * lvl) * e


amb = np.zeros(N)
put(amb, nat("0444cd79", 6.5, 2.7, .07, 250), B(BREAK[0]) - .15)
put(amb, nat("98933d12", .1, getattr(TL, "ROAD_SECS", 2.4), .045, 200), B(getattr(TL, "ROAD_BEAT", 4)))

T = np.arange(N) / SR / BEAT
orch = np.zeros(N)
if getattr(TL, "EPIC", False):
    CH = [(50, 57, 62, 66), (51, 55, 63, 67), (55, 58, 62, 67), (50, 57, 66, 69)]   # D  Eb  Gm  D
    for k in range(TL.BEATS // 4):
        b, ch = 4 * k, CH[k % 4]
        on = drop(b)
        put(orch, strings(ch, B(4), 3200 if on else 1100) * (1. if on else .7), B(b))
        put(orch, choir([m + 12 for m in ch[1:3]] if on else ch[1:3], B(4)) * (.9 if on else .55), B(b))
        if on:
            put(orch, brass([ch[0] - 12, ch[0], ch[1]], B(1.6)), B(b))
            put(orch, brass([ch[0], ch[2]], B(.7)) * .6, B(b + 2.5))
            for o, l in ((0, 1), (1.5, .6), (2, .8), (3, .5), (3.25, .6), (3.5, .75), (3.75, .9)):
                put(dr, taiko(l * .7), B(b + o))
            for q in range(8):                                                       # string ostinato
                put(orch, strings([ch[(0, 2, 3, 2)[q % 4]] + 12], B(.3), 4000) * 1.5, B(b + q / 2))
    orch = reverb(orch, .8, .3)
for b, ss, d in getattr(TL, "CROWD", []):
    put(amb, nat("a095b71f", ss, d, .035, 250), B(b))
gate = np.ones(N)
for d in DROPS: gate[(T > d - .22) & (T < d)] = 0
gate = np.convolve(gate, np.ones(200) / 200, "same")
duck = np.where(((T >= DROPS[0]) & (T < BREAK[0])) | ((T >= DROPS[1]) & (T < OUTRO)), 1 - .45 * np.exp(-(T % 1) * 5), 1)
music = (reverb(drone, .9, .3) * .8 * duck + reverb(lead, .8, .4) * .95 * duck + orch * .8 * duck + dr * .75 + bs * .9)
for out, x in ((sys.argv[2], (music + sfx * .85) * gate + amb), (sys.argv[3], sfx * .85 * gate + amb * 1.3)):
    x = x * np.minimum(1, (N - np.arange(N)) / (.35 * SR))      # short tail so the loop feels tight
    x = np.tanh(x * 1.15)
    side = filt(x, 400); d = int(.011 * SR)
    st = np.stack([x + .16 * side, x - .16 * np.concatenate([np.zeros(d), side[:-d]])], 1)
    st *= .95 / np.abs(st).max()
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
