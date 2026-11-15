"""Vertical 1080x1920 social cutdowns (Reels / Shorts / TikTok) from NEURAL HORIZON.

Usage:  python3 shorts.py <neural_horizon.mp4> <mix.wav> <out_dir>

Each short = one chapter scene. Layout: hook headline on top (visible from
frame 0), the 16:9 scene in the middle (original small subtitles cropped off),
big word-by-word captions driven by the narration timeline, a progress bar
and an end card. Audio is the documentary mix, normalized to -14 LUFS.
"""
import json
import subprocess
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
SRC, MIX, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
TL = json.loads((HERE / "timeline.js").read_text().removeprefix("window.TIMELINE=").rstrip().rstrip(";"))

# woff2 -> ttf for libass
FONTDIR = OUT / "fonts"
FONTDIR.mkdir(exist_ok=True)
for f in (HERE / "fonts").glob("*.woff2"):
    t = FONTDIR / (f.stem + ".ttf")
    if not t.exists():
        ft = TTFont(f)
        ft.flavor = None
        ft.save(t)

SHORTS = [  # scene type, file, kicker, hook (2 lines), accent
    ("llm_journey", "01_how_ai_answers", "HOW AI ACTUALLY WORKS", "What happens when you|ask AI a question?", "#a68bff"),
    ("token_compare", "02_token_optimization", "AI COST HACK", "Same answer.|91% fewer tokens.", "#ffb547"),
    ("rag", "03_rag_explained", "RAG, EXPLAINED", "How AI answers from|YOUR documents", "#3df5b0"),
    ("agents", "04_chatbot_vs_agent", "CHATBOT VS AGENT", "A chatbot answers.|An agent acts.", "#ff5fa2"),
]
SPK_COL = {"N": "#ffffff", "NOVA": "#4de8ff", "ARJUN": "#ffb547", "LIN": "#3df5b0", "KAI": "#ff5fa2", "MAYA": "#ff8a5c", "SAM": "#3df5b0"}


def ass_col(hexc, a=0):
    h = hexc.lstrip("#")
    return f"&H{a:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ts(t):
    t = max(0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def chunks(words, maxc=20):
    out, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > maxc:
            out.append(cur)
            cur = []
        cur.append(w)
        if w.endswith((".", "?", "!", ":")) and len(" ".join(cur)) > 8:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def make_ass(sc, t0, dur, kicker, hook, acc, idx):
    A = ass_col(acc)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Kicker,JetBrains Mono,34,{A},{A},&H00000000,&H00000000,1,0,0,0,100,100,8,0,1,0,0,8,60,60,250,1
Style: Hook,Space Grotesk,86,&H00FFFFFF,&H00FFFFFF,&H64000000,&H00000000,1,0,0,0,100,100,0,0,1,0,6,8,50,50,320,1
Style: Cap,Inter,74,&H00FFFFFF,&H00FFFFFF,&H00080A12,&H96000000,1,0,0,0,100,100,0,0,1,5,4,5,70,70,0,1
Style: Spk,JetBrains Mono,30,{A},{A},&H00000000,&H00000000,1,0,0,0,100,100,6,0,1,0,0,5,60,60,0,1
Style: Foot,JetBrains Mono,28,&H00B5A08B,&H00B5A08B,&H00000000,&H00000000,0,0,0,0,100,100,4,0,1,0,0,2,60,60,70,1
Style: End,Space Grotesk,64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,6,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    endcard = dur - 3.2
    pop = r"{\fscx118\fscy118\t(0,280,\fscx100\fscy100)}"
    ev.append(f"Dialogue: 1,{ts(0)},{ts(endcard)},Kicker,,0,0,0,,{{\\fad(150,200)}}{kicker}")
    ev.append(f"Dialogue: 1,{ts(0)},{ts(endcard)},Hook,,0,0,0,,{{\\fad(0,200)}}{pop}{hook.replace('|', chr(92) + 'N')}")
    ev.append(f"Dialogue: 1,{ts(0)},{ts(dur)},Foot,,0,0,0,,NEURAL HORIZON  ·  PART {idx} / 4")
    # word-by-word captions
    for L in sc["lines"]:
        s, e = L["s"] - t0, L["e"] - t0
        if e < 0 or s > endcard:
            continue
        words = L["text"].split()
        cs = chunks(words)
        total = sum(len(w) + 1 for w in words)
        tcur = s
        col = ass_col(SPK_COL.get(L["who"], "#ffffff"))
        if L["who"] != "N":
            name = TL["speakers"][L["who"]]["name"].upper()
            ev.append(f"Dialogue: 2,{ts(s)},{ts(e)},Spk,,0,0,0,,{{\\pos(540,1325)\\c{col}}}{name}")
        for ch in cs:
            cl = sum(len(w) + 1 for w in ch)
            cd = (e - s) * cl / total
            wt = tcur
            for wi, w in enumerate(ch):
                wd = cd * (len(w) + 1) / cl
                txt = " ".join((f"{{\\c{A}}}{x}{{\\c&H00FFFFFF&}}" if j == wi else x) for j, x in enumerate(ch))
                fx = r"{\fscx108\fscy108\t(0,120,\fscx100\fscy100)}" if wi == 0 else ""
                ev.append(f"Dialogue: 3,{ts(wt)},{ts(min(wt + wd, endcard))},Cap,,0,0,0,,{{\\pos(540,1440)}}{fx}{txt}")
                wt += wd
            tcur += cd
    # end card
    ev.append(f"Dialogue: 4,{ts(endcard)},{ts(dur)},End,,0,0,0,,{{\\pos(540,1330)\\fad(250,0)}}{pop}Watch the full film")
    ev.append(f"Dialogue: 4,{ts(endcard + .3)},{ts(dur)},Kicker,,0,0,0,,{{\\pos(540,1420)\\an8\\fad(250,0)}}NEURAL HORIZON · 8 CHAPTERS")
    return head + "\n".join(ev) + "\n"


for idx, (stype, name, kicker, hook, acc) in enumerate(SHORTS, 1):
    sc = next(s for s in TL["scenes"] if s["type"] == stype)
    t0, t1 = sc["start"] + 0.45, sc["start"] + sc["dur"] - 0.45
    dur = t1 - t0
    local = {**sc, "lines": [{**L, "s": L["s"] + sc["start"], "e": L["e"] + sc["start"]} for L in sc["lines"]]}
    ass = OUT / f"{name}.ass"
    ass.write_text(make_ass(local, t0, dur, kicker, hook, acc, idx))
    h = acc.lstrip("#")
    fc = (
        "[0:v]split[a][b];"
        "[a]scale=-2:1920,crop=1080:1920,gblur=sigma=45,eq=brightness=-0.32:saturation=1.2[bg];"
        "[b]crop=1680:830:120:50,scale=1080:-2[fg];"
        "[bg][fg]overlay=0:610[v1];"
        f"color=c=0x{h}:s=1080x3:d={dur}[ln];[v1][ln]overlay=0:604[v2];"
        f"[v2]drawbox=x=0:y=1144:w=1080:h=3:color=0x{h}@0.6:t=fill[v3];"
        f"color=c=0x{h}:s=1080x10:d={dur}[pb];[v3][pb]overlay=x='-W+W*t/{dur:.3f}':y=1910[v4];"
        f"[v4]subtitles={ass}:fontsdir={FONTDIR}[v]"
    )
    out = OUT / f"{name}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", str(SRC),
           "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", str(MIX),
           "-filter_complex", fc, "-map", "[v]", "-map", "1:a",
           "-af", f"afade=t=in:d=0.25,afade=t=out:st={dur - 0.6:.3f}:d=0.6,loudnorm=I=-14:TP=-1.5:LRA=11",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-threads", "3", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    print(f"{out.name}: {dur:.1f}s")
