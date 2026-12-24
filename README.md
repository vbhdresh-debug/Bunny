# Bunny — Automated Hindi Tech Instagram Reels

Daily automated pipeline generating vertical **1080×1920 (30 fps)** Instagram Reels in **casual Hindi (Hinglish tone)** with human-like neural voiceovers (`hi-IN-MadhurNeural` / `hi-IN-SwaraNeural`), copyright-free ambient music, and burned-in safe-zone captions.

## Daily Schedule (IST — `Asia/Kolkata`)
- **6:00 AM IST:** Latest **AI / Tech News** — 90s Informational Reel in **Neo-Brutalist Editorial** style (Cream dotted paper, chunky borders, yellow highlighter headlines, code/tool cards, kinetic karaoke pill, equalizer) + 1 bonus experimental style-mix sample (`15–20s`) + Instagram caption/hashtags.
- **6:00 PM IST:** **Mobile / Gadget Tips & Tricks** — 90s Informational Reel in **Neo-Brutalist Editorial** style + 1 bonus experimental style-mix sample (`15–20s`) + Instagram caption/hashtags.

## Initial 5 Style Samples
| # | Style | File | Duration | Voice |
|---|---|---|---|---|
| 01 | Manim / 3Blue1Brown Explainer | `samples/output/01_manim_explainer.mp4` | 18.8s | Madhur (Male) |
| 02 | Motion Graphics & Kinetic Type | `samples/output/02_motion_graphics.mp4` | 22.3s | Swara (Female) |
| 03 | Animated Bar-Chart Race | `samples/output/03_chart_race.mp4` | 19.6s | Madhur (Male) |
| 04 | AI Images + Ken Burns Story | `samples/output/04_ai_images_kenburns.mp4` | 17.6s | Swara (Female) |
| 05 | FFmpeg Auto-Edit (Before/After) | `samples/output/05_ffmpeg_editing_demo.mp4` | 14.5s | Madhur (Male) |
| 06 | **AI Images + Motion Graphics Hybrid (Daily Format Preview)** | `samples/output/06_hybrid_demo.mp4` | 23.5s | Madhur (Male) |

## Reusable Hybrid Pipeline
```bash
bash pipeline/setup.sh
python3 pipeline/generate_reel.py --spec path/to/spec.json --out path/to/reel.mp4
```

- `pipeline/hybrid_template.html` — 1080×1920 dark Canvas engine blending Ken Burns AI backdrops with spring-animated motion-graphics cards (`hero`, `bullets`, `stat`, `mini_chart`, `compare`, `cta`).
- `pipeline/neobrutalist_template.html` — 1080×1920 **Neo-Brutalist Editorial + Kinetic Karaoke** cream-paper card engine with hard shadows, yellow highlighter headlines, UI/code mockups, word-by-word karaoke captions & live equalizer (`"style": "neobrutalist"`).
- `pipeline/generate_reel.py` — per-scene synced Hindi TTS voiceover + non-truncating audio mixer + frame-accurate Playwright → FFmpeg encoder (`TechDoseDaily` watermark default).
- `pipeline/style_rotation.md` — rotating daily bonus style-mix suggestion guide.
- `reels/YYYY-MM-DD/morning/` & `reels/YYYY-MM-DD/evening/` — daily generated reels, bonus style samples, and `caption.txt`.
