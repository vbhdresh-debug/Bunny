import json
import os
import subprocess
import sys
from pathlib import Path
from common import ASSETS_DIR, BASE_DIR, OUT_DIR, get_audio_duration, render_html_to_mp4

ARTIFACT_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/4008e5ab-f56e-427e-b33b-8a4fdeb7c88c"
)

AI_IMAGES = [
    ARTIFACT_DIR / "ai_chip_macro_1798053244906.jpg",
    ARTIFACT_DIR / "smartphone_holo_ui_1798053243300.jpg",
    ARTIFACT_DIR / "neural_fiber_flow_1798053246490.jpg",
]


def _inject_duration_html(src_html: Path, duration: float, tmp_html: Path) -> Path:
    content = src_html.read_text(encoding="utf-8")
    marker = "window.TOTAL_DURATION = window.TOTAL_DURATION || 14.0;"
    replacement = f"window.TOTAL_DURATION = {duration:.3f};"
    assert marker in content, f"Duration marker missing in {src_html}"
    tmp_html.write_text(content.replace(marker, replacement), encoding="utf-8")
    return tmp_html


def _render_overlay_pngs(cards: list[dict], out_prefix: str) -> list[Path]:
    """Use headless Chromium so Hindi Devanagari conjuncts/matras render flawlessly."""
    from playwright.sync_api import sync_playwright

    paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--headless=new"],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        for i, card in enumerate(cards):
            html = f"""<!DOCTYPE html>
<html lang="hi"><head><meta charset="UTF-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; background: transparent;
  font-family: 'Noto Sans Devanagari', 'Noto Sans', sans-serif;
  position: relative; overflow: hidden;
}}
.top-pill {{
  position: absolute; top: 120px; left: 50%; transform: translateX(-50%);
  padding: 14px 36px; border-radius: 999px;
  background: rgba(15,23,42,0.72); border: 2px solid {card['accent']};
  color: #f8fafc; font-size: 25px; font-weight: 800; letter-spacing: 1px;
  white-space: nowrap;
  box-shadow: 0 8px 30px rgba(0,0,0,0.45);
}}
.grad-top {{
  position: absolute; top: 0; left: 0; right: 0; height: 500px;
  background: linear-gradient(to bottom, rgba(2,6,23,0.78), rgba(2,6,23,0));
}}
.grad-bot {{
  position: absolute; bottom: 0; left: 0; right: 0; height: 680px;
  background: linear-gradient(to top, rgba(2,6,23,0.92), rgba(2,6,23,0));
}}
.title {{
  position: absolute; top: 230px; left: 70px; right: 70px; text-align: center;
  color: #ffffff; font-size: 56px; font-weight: 900; line-height: 1.22;
  text-shadow: 0 6px 28px rgba(0,0,0,0.75);
}}
.title span {{ color: {card['accent']}; }}
.cap-box {{
  position: absolute; bottom: 250px; left: 72px; right: 72px;
  padding: 28px 38px; border-radius: 26px;
  background: rgba(9, 13, 24, 0.84);
  border: 2px solid rgba(255,255,255,0.22);
  text-align: center; color: #ffffff;
  font-size: 38px; font-weight: 700; line-height: 1.35;
  box-shadow: 0 12px 36px rgba(0,0,0,0.55);
}}
.wm {{
  position: absolute; top: 205px; right: 64px;
  font-size: 24px; font-weight: 700; color: rgba(255,255,255,0.75);
  display: { 'block' if card.get('watermark') else 'none' };
  padding: 8px 18px; border-radius: 999px; background: rgba(0,0,0,0.45);
}}
</style></head><body>
<div class="grad-top"></div>
<div class="grad-bot"></div>
<div class="top-pill">{card['badge']}</div>
<div class="wm">{card.get('watermark', '')}</div>
<div class="title">{card['title']}</div>
<div class="cap-box">{card['caption']}</div>
</body></html>"""
            html_file = ASSETS_DIR / f"{out_prefix}_{i}.html"
            png_file = ASSETS_DIR / f"{out_prefix}_{i}.png"
            html_file.write_text(html, encoding="utf-8")
            page.goto(html_file.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.screenshot(path=str(png_file), omit_background=True)
            paths.append(png_file)
        browser.close()
    return paths


def render_html_sample(key: str, src_html: Path, out_mp4: Path, fps: int = 30):
    audio = ASSETS_DIR / f"{key}_audio.m4a"
    dur = get_audio_duration(audio)
    tmp_html = ASSETS_DIR / f"{key}_resolved.html"
    _inject_duration_html(src_html, dur, tmp_html)
    print(f"[{key}] Rendering {dur:.2f}s @ {fps}fps -> {out_mp4.name}")
    render_html_to_mp4(tmp_html, audio, out_mp4, duration=dur, fps=fps)
    print(f"[{key}] DONE ({out_mp4.stat().st_size / 1e6:.2f} MB)")


def render_kenburns_sample(out_mp4: Path):
    """Style 4: AI Images + FFmpeg zoompan (Ken Burns) + xfade transitions + Hindi overlays."""
    audio = ASSETS_DIR / "04_kenburns_audio.m4a"
    dur = get_audio_duration(audio)
    fps = 30
    fade_d = 0.7
    # 3 segments with 2 overlapping xfades of 0.7s -> total = 3*seg - 2*fade_d = dur
    seg_d = (dur + 2 * fade_d) / 3.0
    seg_frames = int(round(seg_d * fps))

    print(f"[04_kenburns] Rendering {dur:.2f}s (3 AI images, seg={seg_d:.2f}s) -> {out_mp4.name}")

    # Render crisp Devanagari + English transparent overlays via Chromium
    cards = [
        {
            "badge": "STYLE 04 • AI IMAGES + KEN BURNS",
            "accent": "#22d3ee",
            "title": "Phone Ab <span>Offline</span> Bhi Smart!",
            "caption": "क्या तुम्हें पता है? अब तुम्हारा फोन<br>इंटरनेट के बिना भी स्मार्ट बन चुका है!",
        },
        {
            "badge": "STYLE 04 • AI IMAGES + KEN BURNS",
            "accent": "#a855f7",
            "title": "<span>On-Device</span> AI Chip ⚡",
            "caption": "नए AI chips फोटो, voice और translation<br>सीधे फोन के अंदर ही process करते हैं",
        },
        {
            "badge": "STYLE 04 • AI IMAGES + KEN BURNS",
            "accent": "#facc15",
            "title": "<span>Fast</span> + Full Privacy 🔒",
            "caption": "मतलब ज़बरदस्त speed, बिना server,<br>और तुम्हारी privacy भी 100% safe!",
        },
    ]
    overlays = _render_overlay_pngs(cards, "kb_ov")

    # Different smooth Ken Burns motions per image
    zoompan_filters = [
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='min(zoom+0.0009,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={seg_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='if(lte(zoom,1.0),1.16,max(1.0,zoom-0.0008))':x='(iw/2-(iw/zoom/2))+sin(on/55)*24':y='ih/2-(ih/zoom/2)':d={seg_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='min(zoom+0.0008,1.16)':x='iw/2-(iw/zoom/2)-on*0.08':y='ih/2-(ih/zoom/2)':d={seg_frames}:s=1080x1920:fps={fps}",
    ]

    seg_mp4s: list[Path] = []
    for i, (img, ov, zp) in enumerate(zip(AI_IMAGES, overlays, zoompan_filters)):
        seg_out = ASSETS_DIR / f"kb_seg_{i}.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(img),
            "-loop", "1", "-i", str(ov),
            "-filter_complex",
            f"[0:v]{zp},eq=contrast=1.06:saturation=1.10,format=rgba[bg];"
            f"[1:v]scale=1080:1920,format=rgba[ov];"
            f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[v]",
            "-map", "[v]",
            "-t", f"{seg_d:.3f}",
            "-r", str(fps),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            str(seg_out),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        seg_mp4s.append(seg_out)

    off1 = seg_d - fade_d
    off2 = 2 * seg_d - 2 * fade_d
    cmd = [
        "ffmpeg", "-y",
        "-i", str(seg_mp4s[0]),
        "-i", str(seg_mp4s[1]),
        "-i", str(seg_mp4s[2]),
        "-i", str(audio),
        "-filter_complex",
        f"[0:v][1:v]xfade=transition=smoothleft:duration={fade_d}:offset={off1:.3f}[x1];"
        f"[x1][2:v]xfade=transition=fade:duration={fade_d}:offset={off2:.3f},format=yuv420p[v]",
        "-map", "[v]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[04_kenburns] DONE ({out_mp4.stat().st_size / 1e6:.2f} MB)")


def render_ffmpeg_editing_sample(out_mp4: Path):
    """Style 5: FFmpeg Automation & Video Editing Showcase (split RAW vs AUTO-EDITED, auto-cut, merge, grade, watermark, subtitles)."""
    audio = ASSETS_DIR / "05_ffmpeg_audio.m4a"
    dur = get_audio_duration(audio)
    fps = 30
    print(f"[05_ffmpeg] Rendering {dur:.2f}s editing showcase -> {out_mp4.name}")

    # Build a crisp overlay UI showing RAW vs AUTO-EDITED pipeline badges + Hindi subtitles
    cards = [
        {
            "badge": "STYLE 05 • FFMPEG AUTOMATION",
            "accent": "#22c55e",
            "title": "<span>Before vs After</span> Auto-Edit",
            "caption": "1 Raw clip से Auto Cut, Merge, Transition,<br>Color Grade, Watermark और Subtitles!",
            "watermark": "@tech.reels.hi",
        },
        {
            "badge": "STYLE 05 • FFMPEG AUTOMATION",
            "accent": "#38bdf8",
            "title": "Auto <span>Cut • Grade • Brand</span>",
            "caption": "सिर्फ़ 1 command से Reel पूरी तरह<br>Instagram-ready 1080×1920 में तैयार! ⚡",
            "watermark": "@tech.reels.hi",
        },
    ]
    # Custom split-screen labels PNG
    from playwright.sync_api import sync_playwright

    ov_paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--headless=new"],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        for i, card in enumerate(cards):
            html = f"""<!DOCTYPE html>
<html lang="hi"><head><meta charset="UTF-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; background: transparent;
  font-family: 'Noto Sans Devanagari', 'Noto Sans', sans-serif;
  position: relative; overflow: hidden;
}}
.top-pill {{
  position: absolute; top: 96px; left: 50%; transform: translateX(-50%);
  padding: 13px 34px; border-radius: 999px;
  background: rgba(15,23,42,0.88); border: 2px solid {card['accent']};
  color: #f8fafc; font-size: 24px; font-weight: 800; letter-spacing: 1px;
  white-space: nowrap;
}}
.title {{
  position: absolute; top: 185px; left: 50px; right: 50px; text-align: center;
  color: #fff; font-size: 48px; font-weight: 900;
  text-shadow: 0 4px 18px rgba(0,0,0,0.8);
}}
.title span {{ color: {card['accent']}; }}
.split-line {{
  position: absolute; top: 280px; bottom: 440px; left: 537px; width: 6px;
  background: linear-gradient(to bottom, {card['accent']}, #facc15);
  box-shadow: 0 0 18px {card['accent']};
}}
.tag-left {{
  position: absolute; top: 310px; left: 54px;
  padding: 10px 24px; border-radius: 12px;
  background: rgba(239,68,68,0.88); color: #fff;
  font-size: 24px; font-weight: 800;
}}
.tag-right {{
  position: absolute; top: 310px; right: 54px;
  padding: 10px 24px; border-radius: 12px;
  background: rgba(34,197,94,0.9); color: #052e16;
  font-size: 24px; font-weight: 900;
}}
.wm {{
  position: absolute; top: 1385px; right: 48px;
  padding: 8px 20px; border-radius: 999px;
  background: rgba(0,0,0,0.65); border: 1.5px solid rgba(255,255,255,0.35);
  color: #fff; font-size: 23px; font-weight: 700;
}}
.checklist {{
  position: absolute; top: 1245px; left: 56px; right: 56px;
  display: flex; flex-wrap: wrap; gap: 12px; justify-content: center;
}}
.chip {{
  padding: 10px 20px; border-radius: 999px;
  background: rgba(15,23,42,0.85); border: 1.5px solid {card['accent']};
  color: #e2e8f0; font-size: 22px; font-weight: 700;
}}
.cap-box {{
  position: absolute; bottom: 215px; left: 60px; right: 60px;
  padding: 26px 34px; border-radius: 24px;
  background: rgba(9, 13, 24, 0.92);
  border: 2px solid rgba(255,255,255,0.22);
  text-align: center; color: #ffffff;
  font-size: 36px; font-weight: 700; line-height: 1.35;
}}
</style></head><body>
<div class="top-pill">{card['badge']}</div>
<div class="title">{card['title']}</div>
<div class="split-line"></div>
<div class="tag-left">RAW (UNEDITED)</div>
<div class="tag-right">AUTO-EDITED ✓</div>
<div class="checklist">
  <div class="chip">✂️ Auto Trim</div>
  <div class="chip">🔀 xfade Merge</div>
  <div class="chip">🎨 Color Grade</div>
  <div class="chip">💬 Subtitles</div>
  <div class="chip">💧 Watermark</div>
</div>
<div class="wm">{card['watermark']}</div>
<div class="cap-box">{card['caption']}</div>
</body></html>"""
            hp = ASSETS_DIR / f"ff_ov_{i}.html"
            pp = ASSETS_DIR / f"ff_ov_{i}.png"
            hp.write_text(html, encoding="utf-8")
            page.goto(hp.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.screenshot(path=str(pp), omit_background=True)
            ov_paths.append(pp)
        browser.close()

    # Build merged source reel from CLEAN uncaptioned AI tech images (3 cuts with xfade transitions)
    part_d = (dur + 1.2) / 3.0
    part_frames = int(round(part_d * fps))
    raw_segs: list[Path] = []
    zps = [
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='min(zoom+0.001,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={part_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='if(lte(zoom,1.0),1.16,max(1.0,zoom-0.0009))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={part_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='min(zoom+0.0009,1.16)':x='iw/2-(iw/zoom/2)-on*0.08':y='ih/2-(ih/zoom/2)':d={part_frames}:s=1080x1920:fps={fps}",
    ]
    for idx, (img, zp) in enumerate(zip(AI_IMAGES, zps)):
        sp = ASSETS_DIR / f"ff_clean_{idx}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(img),
                "-vf", f"{zp},format=yuv420p",
                "-t", f"{part_d:.3f}", "-r", str(fps),
                "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                str(sp),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        raw_segs.append(sp)

    merged = ASSETS_DIR / "ff_merged_src.mp4"
    cmd_merge = [
        "ffmpeg", "-y",
        "-i", str(raw_segs[0]),
        "-i", str(raw_segs[1]),
        "-i", str(raw_segs[2]),
        "-filter_complex",
        f"[0:v][1:v]xfade=transition=wipeleft:duration=0.6:offset={part_d - 0.6:.3f}[x1];"
        f"[x1][2:v]xfade=transition=circleopen:duration=0.6:offset={2 * part_d - 1.2:.3f},format=yuv420p[v]",
        "-map", "[v]", "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        str(merged),
    ]
    subprocess.run(cmd_merge, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    half = dur / 2.0
    # Split-screen: left half desaturated/dim RAW look, right half color-graded vibrant + crisp sharpen
    cmd_final = [
        "ffmpeg", "-y",
        "-i", str(merged),
        "-loop", "1", "-t", f"{half:.3f}", "-i", str(ov_paths[0]),
        "-loop", "1", "-t", f"{dur - half + 0.5:.3f}", "-i", str(ov_paths[1]),
        "-i", str(audio),
        "-filter_complex",
        f"[0:v]split=2[raw_in][ed_in];"
        f"[raw_in]crop=540:1920:0:0,eq=saturation=0.22:brightness=-0.10:contrast=0.82,gblur=sigma=1.1[left];"
        f"[ed_in]crop=540:1920:540:0,eq=saturation=1.28:contrast=1.12:brightness=0.02,unsharp=5:5:0.7[right];"
        f"[left][right]hstack=inputs=2,format=rgba[base];"
        f"[1:v][2:v]concat=n=2:v=1:a=0,format=rgba[ov];"
        f"[base][ov]overlay=0:0:shortest=1,"
        f"drawbox=x=90:y=1760:w=900:h=10:color=white@0.18:t=fill,"
        f"drawbox=x=90:y=1760:w='900*min(1,t/{dur:.3f})':h=10:color=0x22c55e@0.95:t=fill,"
        f"format=yuv420p[v]",
        "-map", "[v]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd_final, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[05_ffmpeg] DONE ({out_mp4.stat().st_size / 1e6:.2f} MB)")


def main():
    targets = set(sys.argv[1:]) if len(sys.argv) > 1 else {"1", "2", "3", "4", "5"}
    if "1" in targets:
        render_html_sample("01_manim", BASE_DIR / "01_manim_explainer.html", OUT_DIR / "01_manim_explainer.mp4")
    if "2" in targets:
        render_html_sample("02_motion", BASE_DIR / "02_motion_graphics.html", OUT_DIR / "02_motion_graphics.mp4")
    if "3" in targets:
        render_html_sample("03_chart_race", BASE_DIR / "03_chart_race.html", OUT_DIR / "03_chart_race.mp4")
    if "4" in targets:
        render_kenburns_sample(OUT_DIR / "04_ai_images_kenburns.mp4")
    if "5" in targets:
        render_ffmpeg_editing_sample(OUT_DIR / "05_ffmpeg_editing_demo.mp4")


if __name__ == "__main__":
    main()
