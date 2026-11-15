# NEURAL HORIZON — an animated AI documentary

`neural_horizon.mp4`: 7 min 10 s, 1920×1080, 30 fps, AAC stereo at −16 LUFS.

Nova is a beginner who works through eight chapters and goes from **Beginner → AI User → AI Builder → AI Problem Solver → AI Expert**.

| # | Chapter | Concept shown on screen |
|---|---------|-----------------------------|
| 1 | The Spark | Next-token prediction demo |
| 2 | Inside the Machine | Question → tokens/IDs → embeddings → transformer layers + attention → next-token scores → repeat; **knowledge check** |
| 3 | The Cost of Words | Side-by-side workflows: 18,400 vs 1,650 input tokens (−91%); techniques |
| 4 | Memory & Truth | RAG: chunk → embed/store → similarity search → augment prompt → cited answer |
| 5 | The Agents | Plan/act/observe loop, 4 cooperating agents with tools; **permissions challenge** |
| 6 | The Problem Solver | Bakery case study: problem → blueprint → 100-question eval → ship → before/after |
| 7 | Trust | **Spot-the-error** hallucination, safeguards (grounding, citations, evals, human review) |
| 8 | The Horizon | Recap and progression |

Cast: Nova (learner), Arjun (AI engineer), Dr. Lin (researcher), Kai (automation specialist), Maya (business owner), Sam (customer). Each has a separate voice and lip-sync driven by the audio.

## Rebuild

```bash
pip install kokoro-onnx soundfile numpy        # + kokoro-v1.0.onnx / voices-v1.0.bin from the kokoro-onnx GitHub release
python3 script.py <kokoro_dir> build           # voices + timeline.json / timeline.js
node render.mjs build/video.mp4 4              # Playwright renders doc.html frame by frame → 4 parts
ffmpeg -f concat -safe 0 -i build/video.mp4.txt -c copy build/video.mp4
python3 audio.py build                         # score, SFX, narration mix with ducking → build/mix.wav
ffmpeg -i build/video.mp4 -i build/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
       -af loudnorm=I=-16:TP=-1.5 -shortest -movflags +faststart neural_horizon.mp4
```

Open `doc.html` in a browser to preview (`?t=120` jumps to a time).

Files: `script.py` (narration + timeline), `engine.js` (characters, glass UI, HUD, subtitles, 7 transition types), `scenes.js` (one renderer per scene), `audio.py` (score/SFX/mix).

The case-study figures, prices, token IDs and probabilities are illustrative, and the video labels them that way.

## Social cutdowns (`shorts/`)

There are four native-vertical 1080×1920 clips for Reels, Shorts or TikTok. Each runs 37–42 s and is normalized to −14 LUFS:

1. `01_how_ai_answers.mp4`: What happens when you ask AI a question?
2. `02_token_optimization.mp4`: Same answer. 91% fewer tokens.
3. `03_rag_explained.mp4`: How AI answers from YOUR documents
4. `04_chatbot_vs_agent.mp4`: A chatbot answers. An agent acts.

The clips aren't crops of the finished video. `vertical.js` re-renders each scene at 2× resolution, and a keyframed virtual camera pans and zooms through it in step with the narration, so diagrams are shown at about 1:1. Each clip has a hook headline from the first frame, word-by-word captions drawn on canvas, a progress bar and an end card.

```bash
node render_vertical.mjs build/vertical 4      # writes clipN.partK.mp4 + clips.json (start/duration per clip)
# then concat each clip's parts and mux the matching slice of build/mix.wav (loudnorm I=-14)
```
Preview in a browser: `vertical.html?clip=0` (click to play).

`shorts.py` is the older letterboxed version, which crops the finished 16:9 video.
