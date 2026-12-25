"""Kashi trip reel, 1080x1920 30 fps.  python3 make_kashi.py <uploads_dir> <out.mp4> [frame,frame,... for stills]"""
import importlib, os, subprocess, sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TL = importlib.import_module(os.environ.get("TIMELINE", "kashi_timeline"))
BEAT, BEATS, BREAK, DROPS, OUTRO, SHOTS = TL.BEAT, TL.BEATS, TL.BREAK, TL.DROPS, TL.OUTRO, TL.SHOTS

cv2.setNumThreads(1)
W, H, FPS = 1080, 1920, 30
NF = round(BEATS * BEAT * FPS)
A = Path(sys.argv[1])
FONTS = Path(__file__).parent / "fonts"
BIG, SMALL = str(FONTS / "RozhaOne-Regular.ttf"), str(FONTS / "Poppins-SemiBold.ttf")
IMGS = dict(shiva="00d93168", flag="2d0006a6", damru="2f322caf", courtyard="2f935ac8", shivling="55e98ca3",
            gold="6fa6dc49", bell="7f30066d", durga="a56884f1", lane="a8091b2a", white="bebd1d2e",
            pillars="c8e7c091", drapes="eb88359b",
            gate="23097b6b", door="8ba124fc", screen="ba6ee1fe", selfie="510f5431", lotus="eb53932f")
VIDS = dict(road="98933d12", pond="0444cd79", night="31dc64b4", gods="7b137cdd", lion="c31635c8", dham="a095b71f")


def load_img(k):
    im = cv2.imread(str(next(A.glob(IMGS[k] + "*"))))
    if k == "shiva":  # clean up the JPEG softness a touch, it is on screen the longest
        im = cv2.addWeighted(im, 1.35, cv2.GaussianBlur(im, (0, 0), 2.5), -.35, 0)
    return im


ME = Path(__file__).parent / "me_assets"       # stills of Rohan + subject masks


def load_vid(k, st, speed, secs):
    """Frames resampled so one list item = one output frame (motion-interpolated when slowed)."""
    f = next(A.glob(VIDS[k] + "*"))
    vf = f"setpts=(PTS-STARTPTS)/{speed}"
    vf += f",minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1" if speed < 1 else f",fps={FPS}"
    vf += ",unsharp=5:5:0.7"
    cmd = ["ffmpeg", "-v", "error", "-ss", str(st), "-t", str(secs * speed + .3), "-i", str(f), "-an", "-vf", vf]
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                        "stream=width,height:stream_side_data=rotation", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(p[0]), int(p[1])
    if len(p) > 2 and p[2] and abs(int(p[2])) == 90:
        w, h = h, w
    raw = subprocess.run(cmd + ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


PAD = .4
SRC = []
for a, b, s, m, tr in SHOTS:
    if s[0] == "img":
        SRC.append(load_img(s[1]))
    elif s[0] == "me":
        SRC.append(cv2.imread(str(ME / f"{s[1]}.jpg")))
    elif s[0] == "vid":
        SRC.append(load_vid(s[1], s[2], s[3], (b - a) * BEAT + PAD))
    else:  # triptych: three landscape night shots stacked
        d = (b - a) * BEAT + PAD
        if len(s) > 1:
            SRC.append([load_img(k) for k, _, _ in s[1]])
            continue
        SRC.append([load_vid("lion", 3.0, .7, d), load_img("courtyard"), load_vid("lion", 7.0, .9, d)])


def load_mask(k):
    return cv2.imread(str(ME / f"{k}_m.png"), 0)


def back_plate(im, m):
    """Background with the subject painted out, so the two can move at different speeds."""
    h, w = m.shape
    sm = cv2.resize(im, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    k = cv2.dilate(cv2.resize(m, (w // 4, h // 4)), np.ones((9, 9))) > 20
    fill = cv2.resize(cv2.inpaint(sm, k.astype(np.uint8), 5, cv2.INPAINT_TELEA), (w, h), interpolation=cv2.INTER_CUBIC)
    a = cv2.GaussianBlur(cv2.dilate(m, np.ones((25, 25))), (0, 0), 5)[..., None] / 255.
    return (im * (1 - a) + fill * a).astype(np.uint8)


DEPTH = {}
for _i, _s in enumerate(SHOTS):
    if "depth" in _s[3]:
        _m = load_mask(_s[2][1])
        DEPTH[_i] = (back_plate(SRC[_i], _m), _m)
MASK = {x[8]: cv2.imread(str(ME / f"{SHOTS[x[8]][2][1]}_m.png"), 0) for x in getattr(TL, "TEXT", []) if len(x) > 8}


def window(img, z, c, rot=0., jit=(0, 0), size=(W, H)):
    ow, oh = size
    h, w = img.shape[:2]
    s = max(ow / w, oh / h) * z
    cx = ow / 2 / s + (w - ow / s) * c[0] + jit[0]
    cy = oh / 2 / s + (h - oh / s) * c[1] + jit[1]
    if not rot:
        cx, cy = np.clip(cx, ow / 2 / s, w - ow / 2 / s), np.clip(cy, oh / 2 / s, h - oh / 2 / s)
    M = cv2.getRotationMatrix2D((float(cx), float(cy)), rot, s)
    M[0, 2] += ow / 2 - cx
    M[1, 2] += oh / 2 - cy
    return cv2.warpAffine(img, M, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


def smooth(u):
    u = min(1, max(0, u))
    return u * u * (3 - 2 * u)


def triptych(i, t):
    a = SHOTS[i][0] * BEAT
    out = np.zeros((H, W, 3), np.uint8)
    ph, g = 632, 12
    dt = t - a
    cs = [((.36, .5), 1.05), ((.55, .5), 1.0), ((.6, .5), 1.05)]
    if len(SHOTS[i][2]) > 1:
        cs = [(c, z) for _, z, c in SHOTS[i][2][1]]
    for k, s in enumerate(SRC[i]):
        d = dt - k * BEAT / 4
        if d < 0:
            continue
        im = s if s.ndim == 3 else s[min(len(s) - 1, int(max(0, dt) * FPS))]
        p = window(im, cs[k][1] + .05 * dt, cs[k][0], size=(W, ph))
        off = 0 if k == 0 else int(W * np.exp(-d * 24)) * (1 if k % 2 else -1)
        y = k * (ph + g)
        x0, x1 = max(0, off), min(W, W + off)
        if x1 > x0:
            out[y:y + ph, x0:x1] = p[:, x0 - off:x1 - off]
    return out


def shot(i, t, src=None):
    a, b, s, m, _ = SHOTS[i]
    a, b = a * BEAT, b * BEAT
    if s[0] == "trip":
        return triptych(i, t).astype(np.float32) / 255
    u, dt = (t - a) / (b - a), max(0, t - a)
    e = 1 - np.exp(-dt * 5) if m.get("ramp") else (min(1, max(0, u)) if b - a < 1 else .5 * min(1, max(0, u)) + .5 * smooth(u))
    if m.get("tilt"):                           # slow reveal that settles before the cut
        e = smooth(dt / ((b - a) * .62))
    z = m["z"][0] + (m["z"][1] - m["z"][0]) * e
    c0, c1 = m.get("c", ((.5, .5), (.5, .5)))
    c = (c0[0] + (c1[0] - c0[0]) * e, c0[1] + (c1[1] - c0[1]) * e)
    # beat pulse inside the drops
    bt = t / BEAT
    if DROPS[0] <= bt < BREAK[0] or DROPS[1] <= bt < OUTRO:
        z *= 1 + .035 * np.exp(-(bt % 1) * 5)
    im = SRC[i] if src is None else src
    if s[0] == "vid":
        im = im[min(len(im) - 1, int(round(dt * FPS)))]
        j = (0, 0)
    else:
        j = (2.5 * np.sin(3.8 * t + i), 2 * np.sin(3.1 * t + 2 * i)) if 0 < i < len(SHOTS) - 1 else (0, 0)
    if i in DEPTH:
        bg, mk = DEPTH[i]
        zf = max(1., z) * (1 + m["depth"] * (.35 + .65 * smooth(u)))
        k = window(mk, zf, c, 0, j)
        if src is not None:
            return k.astype(np.float32) / 255
        k = np.clip((k[..., None].astype(np.float32) / 255 - .12) / .76, 0, 1)
        o = (window(bg, max(1., z), c, 0, j) * (1 - k) + window(im, zf, c, 0, j) * k).astype(np.float32) / 255
    else:
        o = window(im, max(1., z), c, m.get("rot", 0), j).astype(np.float32) / 255
    if src is not None:
        return o
    if i in getattr(TL, "COOL", ()):
        lum = o.mean(2, keepdims=True)
        o = np.clip((lum + (o - lum) * .68) * np.array([.98, .84, .74], np.float32), 0, 1)
    wm = getattr(TL, "WARM", {}).get(s[1], 0)
    if wm:
        o = np.clip(o * (1 + wm * np.array([-.20, -.02, .09], np.float32)), 0, 1)
    return dehaze(o, s[1]) if s[1] in HAZE else o


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - .38 * np.clip(np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - .55, 0, 1) ** 1.4)[..., None]
_r = np.random.default_rng(5)
GRAIN = [cv2.resize(_r.standard_normal((H // 2, W // 2)).astype(np.float32) * .022, (W, H))[..., None] for _ in range(6)]


def grade(a):
    """Rich saffron film look: contrast curve, teal-ish shadows, warm highlights, soft glow. (BGR)"""
    lum = (a @ np.array([.114, .587, .299], np.float32))[..., None]
    a = np.clip(lum + (a - lum) * 1.16, 0, 1)
    a = a + .32 * (a * a * (3 - 2 * a) - a)
    a = a + (1 - lum) ** 2 * np.array([.03, .006, -.02], np.float32) + lum ** 2 * np.array([-.045, .015, .05], np.float32)
    a = np.clip(.015 + a * .985, 0, 1)
    sm = cv2.resize(a, (W // 6, H // 6), interpolation=cv2.INTER_AREA)
    hi = np.clip((sm.max(2, keepdims=True) - .72) / .28, 0, 1) * sm
    gl = cv2.resize(cv2.GaussianBlur(hi, (0, 0), 9), (W, H))
    return 1 - (1 - a) * (1 - .38 * gl * np.array([.45, .75, 1], np.float32))


HAZE = {}
for _k, (_lo, _g) in dict(road=(.10, 1.12), pond=(.12, 1.22)).items():
    # dehaze + sunrise wash (strong at the top of frame, fading down) for the foggy morning clips
    _w = np.linspace(1, .25, H, dtype=np.float32)[:, None, None]
    HAZE[_k] = (_lo, _g, 1 + _w * np.array([-.20, -.09, .15], np.float32))


def dehaze(a, k):
    lo, g, wash = HAZE[k]
    a = np.clip((a - lo) / (1 - lo) * g, 0, 1)
    lum = a.mean(2, keepdims=True)
    return np.clip((lum + (a - lum) * 1.35) * wash, 0, 1)


_d = np.random.default_rng(3)
DP = _d.uniform(0, 1, (75, 6))


def dust(a, t):
    """Golden dust / diya sparks drifting up through the frame."""
    lay = np.zeros((H // 2, W // 2), np.float32)
    for x, y, sp, sz, ph, br in DP:
        px = (x + .035 * np.sin(1.3 * t + 6 * ph)) * W / 2
        py = ((y - t * (.03 + .09 * sp)) % 1) * H / 2
        rad = .8 + 5.5 * sz ** 5
        cv2.circle(lay, (int(px * 8), int(py * 8)), int(rad * 8), float((.35 + .65 * br) * (.6 + .4 * np.sin(4 * t + 9 * ph)) / (1 + .25 * rad)), -1, cv2.LINE_AA, 3)
    lay = lay + 1.6 * cv2.GaussianBlur(lay, (0, 0), 4)
    g = cv2.resize(lay, (W, H))[..., None] * np.array([.25, .68, 1], np.float32)
    return 1 - (1 - np.clip(a, 0, 1)) * (1 - np.clip(g * .9, 0, 1))


def streak(a, k):
    """Anamorphic lens streak off the bright areas, on the big hits."""
    sm = cv2.resize(np.clip(a, 0, 1), (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    hi = np.clip((sm.mean(2) - .7) / .3, 0, 1)
    s_ = cv2.resize(cv2.blur(hi, (91, 1)), (W, H))[..., None] * np.array([.55, .8, 1], np.float32)
    return 1 - (1 - np.clip(a, 0, 1)) * (1 - np.clip(s_ * k, 0, 1))


def hblur(a, n):
    return cv2.blur(a, (max(1, int(n)), 1), borderType=cv2.BORDER_REFLECT)


def zoomblur(a, k):
    acc = a.copy()
    for j in range(1, 7):
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1 + k * j / 6)
        acc += cv2.warpAffine(a, M, (W, H))
    return acc / 7


def split(a, px):
    px = int(px)
    if px:
        a = a.copy()
        a[..., 2] = np.roll(a[..., 2], px, 1)
        a[..., 0] = np.roll(a[..., 0], -px, 1)
    return a


# ---------------------------------------------------------------- text
SAFFRON, WHITE = (255, 176, 32), (255, 250, 240)


def text_img(txt, font, size, col, track=0):
    f = ImageFont.truetype(font, size, layout_engine=ImageFont.Layout.RAQM)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    parts = list(txt) if track else [txt]
    w = sum(probe.textlength(p, font=f) + track for p in parts)
    p = 50
    im = Image.new("RGBA", (int(w) + 2 * p, int(size * 1.7) + 2 * p))
    d, x = ImageDraw.Draw(im), p
    for q in parts:
        d.text((x, p), q, font=f, fill=col + (255,), stroke_width=round(size / 55) if font == BIG else 0, stroke_fill=col + (255,))
        x += probe.textlength(q, font=f) + track
    al = im.getchannel("A")
    sh = Image.new("RGBA", im.size)
    sh.putalpha(al.filter(ImageFilter.GaussianBlur(22)).point(lambda v: min(200, int(v * 1.9))))
    ed = Image.new("RGBA", im.size)
    ed.putalpha(al.filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(190, int(v * 1.5))))
    return Image.alpha_composite(Image.alpha_composite(sh, ed), im)


# (in beat, out beat, y centre, text, font, size, colour, tracking)
TEXT = [
    (-1, 3.75, 330, "काशीला आपण", BIG, 150, WHITE, 0),
    (1, 3.75, 500, "जात नाही…", BIG, 150, WHITE, 0),
    (4, 7.9, 560, "काशी", BIG, 330, SAFFRON, 0),
    (5, 7.9, 830, "बोलावते.", BIG, 190, WHITE, 0),
    (5.5, 7.9, 985, "VARANASI", SMALL, 38, WHITE, 16),
    (14, 15.95, 1290, "गर्दी आहे.", BIG, 170, WHITE, 0),
    (16, 17.95, 1290, "गोंगाट आहे.", BIG, 170, WHITE, 0),
    (18.6, 21.7, 380, "तरी मन", BIG, 170, WHITE, 0),
    (19.4, 21.7, 580, "शांत.", BIG, 220, SAFFRON, 0),
    (24, 27.9, 1270, "रात्रीची काशी", BIG, 160, SAFFRON, 0),
    (25, 27.9, 1435, "वेगळीच असते.", BIG, 120, WHITE, 0),
    (30, 31.9, 1330, "हर हर महादेव", BIG, 165, SAFFRON, 0),
    (32.5, 35.6, 330, "तुला काशीने", BIG, 140, SAFFRON, 0),
    (33, 35.6, 495, "कधी बोलावलं?", BIG, 150, WHITE, 0),
    (33.8, 35.6, 625, "comment मध्ये सांग", SMALL, 46, WHITE, 0),
]
if hasattr(TL, "TEXT"):
    TEXT = [(*x[:4], BIG if x[4] == "BIG" else SMALL, *x[5:]) for x in TL.TEXT]
TIM = [np.asarray(text_img(*x[3:8]), np.float32) / 255 for x in TEXT]


def draw_text(a, t, behind=None):
    bt = t / BEAT
    for (b0, b1, yc, *rest), im in zip(TEXT, TIM):
        if not b0 <= bt < b1 or (rest[5] if len(rest) > 5 else None) != behind:
            continue
        dt, rem = (bt - b0) * BEAT, (b1 - bt) * BEAT
        e = 1 - np.exp(-dt * 14)
        s = 1 + .35 * (1 - e) + .012 * dt           # slam in, then drift
        al = min(1, dt / .08 + .3) * min(1, rem / .12)
        h, w = im.shape[:2]
        s = min(s, 1060 / (w - 90)) if e > .9 else s
        M = np.float32([[s, 0, W / 2 - w * s / 2], [0, s, yc - h * s / 2]])
        # work only in the text's band
        y0, y1 = max(0, int(yc - h * s / 2)), min(H, int(yc + h * s / 2) + 1)
        M[1, 2] -= y0
        o = cv2.warpAffine(im, M, (W, y1 - y0), flags=cv2.INTER_LINEAR)
        k = o[..., 3:] * al
        a[y0:y1] = a[y0:y1] * (1 - k) + o[..., 2::-1] * k
    return a


WW = .13


def frame(fi):
    t = fi / FPS
    bt = t / BEAT + 1e-6
    i = max(k for k, s in enumerate(SHOTS) if s[0] <= bt)
    tr, n = SHOTS[i][4], i + 1 if i + 1 < len(SHOTS) else None
    since = t - SHOTS[i][0] * BEAT
    left = SHOTS[n][0] * BEAT - t if n else 9
    ntr = SHOTS[n][4] if n else ""
    a = shot(i, t)
    if ntr == "dissolve" and left < .25:
        k = .5 - left / .5
        a = a * (1 - k) + shot(n, t) * k
    elif tr == "dissolve" and since < .25:
        k = .5 + since / .5
        a = shot(i - 1, t) * (1 - k) + a * k
    for on, name, p in ((left < WW, ntr, 1 - left / WW), (since < WW, tr, 1 - since / WW)):
        if on and name.startswith("whip"):
            sgn = (-1 if name == "whipL" else 1) * (1 if name == ntr and left < WW else -1)
            a = hblur(np.roll(a, int(sgn * W * .4 * p * p), 1), 10 + 260 * p)
        elif on and name == "zoom":
            a = zoomblur(a, .35 * p)
    a = grade(a)
    if tr == "hit" and since < .5:
        big = SHOTS[i][0] in DROPS
        k = np.exp(-since * 9)
        a = a + (1 - a) * (.85 if big else .4) * max(0, 1 - since / .14) ** 2
        a = split(a, (22 if big else 10) * k)
        if big:
            a = np.roll(a, (int(18 * k * np.sin(fi * 2.3)), int(14 * k * np.cos(fi * 1.9))), (0, 1))
    elif i and since < .1 and tr in ("cut", "zoom"):
        a = split(a, 7)
    if any(p <= bt < q for p, q in getattr(TL, "DUST", ())):
        a = dust(a, t)
    if getattr(TL, "EPIC", 0) and tr == "hit" and since < .7:
        a = streak(a, 1.1 * np.exp(-since * 4))
    if i in MASK:                              # title sits behind the subject
        m = shot(i, t, MASK[i])[..., None]
        m = np.clip((m - .15) / .7, 0, 1)
        a = np.clip(a, 0, 1)
        a = draw_text(a.copy(), t, i) * (1 - m) + a * m
    # blink to black right before each drop (matches the gap in the music)
    for d in DROPS:
        if 0 < d - bt < .22:
            a = a * .12
    a = np.clip(a * VIG + GRAIN[fi % 6], 0, 1)
    bar = int(TL.BARS(bt)) if hasattr(TL, "BARS") else 0
    if bar:
        a[:bar] = a[H - bar:] = 0
    a = draw_text(a, t)
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)


if __name__ == "__main__":
    if len(sys.argv) > 3:
        fs = [int(x) for x in sys.argv[3].split(",")]
        with Pool(4) as p:
            ims = [cv2.resize(f, (360, 640), interpolation=cv2.INTER_AREA) for f in p.map(frame, fs)]
        ims += [np.zeros_like(ims[0])] * (-len(ims) % 7)
        cv2.imwrite(sys.argv[2], np.vstack([np.hstack(ims[k:k + 7]) for k in range(0, len(ims), 7)]))
        sys.exit()
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "14M", "-bufsize", "20M",
                           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                           "-movflags", "+faststart", sys.argv[2]], stdin=subprocess.PIPE)
    with Pool(4) as p:
        for f in p.imap(frame, range(NF), chunksize=4):
            ff.stdin.write(f.tobytes())
    ff.stdin.close()
    sys.exit(ff.wait())
