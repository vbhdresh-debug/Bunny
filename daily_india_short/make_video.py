#!/usr/bin/env python3
"""
Fast-paced, dynamic 1-minute Hindi animated short video generator (9:16, 1080x1920).
Tech, AI & Gadget Updates with AI-generated background visuals per scene.
Pure Devanagari on-screen text, casual human-like neural Hindi voiceover, and ambient music.
"""

import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import wave


def generate_ambient_music(output_wav: Path, duration: float, sr: int = 44100) -> Path:
    """Create a subtle, copyright-free modern tech lo-fi pad + soft pulse bed."""
    n_samples = int(duration * sr)
    chords = [
        [220.0, 261.63, 329.63, 392.0, 493.88],  # Am9
        [174.61, 220.0, 261.63, 329.63],         # Fmaj7
        [196.0, 246.94, 293.66, 392.0],          # Cmaj9
        [164.81, 246.94, 329.63, 392.0],         # Em7
    ]
    bar_len = 4.0
    beat_period = 60.0 / 115.0  # 115 BPM upbeat
    frames = bytearray()
    for i in range(n_samples):
        t = i / sr
        bar_idx = int(t / bar_len) % len(chords)
        bar_t = t % bar_len
        chord = chords[bar_idx]

        env_bar = min(1.0, bar_t / 0.35) * min(1.0, (bar_len - bar_t) / 0.35)
        pad = 0.0
        for j, freq in enumerate(chord):
            detune = 1.0 + (j - 2) * 0.0018
            pad += math.sin(2 * math.pi * freq * detune * t) * 0.16
            pad += math.sin(2 * math.pi * (freq * 0.5) * t) * 0.05
        pad *= env_bar * 0.45

        # Gentle kick thump on beats
        bt = t % beat_period
        kick_env = math.exp(-bt * 20.0)
        kick_freq = 55.0 + 75.0 * math.exp(-bt * 38.0)
        kick = math.sin(2 * math.pi * kick_freq * bt) * kick_env * 0.22

        # Soft airy hi-hat tick
        ht = t % (beat_period / 2.0)
        tick = math.sin(2 * math.pi * 2500.0 * ht) * math.exp(-ht * 90.0) * 0.026

        fade = min(1.0, t / 0.6) * min(1.0, (duration - t) / 1.0)
        sample = max(-0.95, min(0.95, (pad + kick + tick) * fade * 0.48))
        val = int(sample * 32767)
        frames.extend(struct.pack("<hh", val, val))

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    return output_wav


def probe_duration(path: Path) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
        return float(out)
    except Exception:
        return 0.0


async def _tts_async(text: str, out_mp3: Path, voice: str, rate: str):
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))


def synthesize_tts(text: str, out_wav: Path, voice: str = "hi-IN-MadhurNeural", rate: str = "+10%") -> float:
    mp3_tmp = out_wav.with_suffix(".mp3")
    try:
        asyncio.run(_tts_async(text, mp3_tmp, voice=voice, rate=rate))
        if mp3_tmp.exists() and mp3_tmp.stat().st_size > 500:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(mp3_tmp),
                    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                    str(out_wav),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            mp3_tmp.unlink(missing_ok=True)
            return probe_duration(out_wav)
    except Exception as exc:
        print(f"[make_video] edge-tts error ({exc}), trying gTTS fallback...")

    # Fallback to gTTS
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang="hi")
        tts.save(str(mp3_tmp))
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp3_tmp),
                "-filter:a", "atempo=1.12",
                "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        mp3_tmp.unlink(missing_ok=True)
        return probe_duration(out_wav)
    except Exception as exc2:
        print(f"[make_video] gTTS error ({exc2}), falling back to silence")

    # If all fails, silence based on word count
    words = len(text.split())
    dur = max(3.5, words * 0.28)
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo",
            "-t", f"{dur:.3f}",
            "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return dur


def render_overlay_cards(scenes: list[dict], workdir: Path) -> list[Path]:
    """Render crisp Devanagari overlay PNGs using Chromium headless."""
    from playwright.sync_api import sync_playwright

    png_paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--headless=new"],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)

        accents = ["#38bdf8", "#f59e0b", "#10b981", "#a855f7", "#ec4899", "#3b82f6", "#06b6d4"]

        for idx, sc in enumerate(scenes):
            sc_type = sc.get("type", "item")
            accent = accents[idx % len(accents)]
            badge = sc.get("category", "")
            title = sc.get("headline") or sc.get("title", "")
            fact = sc.get("fact") or sc.get("subtitle", "")
            date_str = sc.get("date", "")

            if sc_type == "intro":
                html = f"""<!DOCTYPE html>
<html lang="hi"><head><meta charset="UTF-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; background: transparent;
  font-family: 'Noto Sans Devanagari', 'Noto Sans', sans-serif;
  position: relative; overflow: hidden; color: #ffffff;
}}
.grad-top {{
  position: absolute; top: 0; left: 0; right: 0; height: 550px;
  background: linear-gradient(to bottom, rgba(3,7,18,0.85) 0%, rgba(3,7,18,0.4) 60%, rgba(3,7,18,0) 100%);
}}
.grad-bot {{
  position: absolute; bottom: 0; left: 0; right: 0; height: 750px;
  background: linear-gradient(to top, rgba(3,7,18,0.92) 0%, rgba(3,7,18,0.5) 65%, rgba(3,7,18,0) 100%);
}}
.top-pill {{
  position: absolute; top: 130px; left: 50%; transform: translateX(-50%);
  padding: 14px 38px; border-radius: 999px;
  background: rgba(15,23,42,0.85); border: 2.5px solid {accent};
  color: #f8fafc; font-size: 27px; font-weight: 800; letter-spacing: 1px;
  box-shadow: 0 10px 30px rgba(0,0,0,0.6);
  white-space: nowrap;
}}
.intro-box {{
  position: absolute; top: 380px; left: 75px; right: 75px; text-align: center;
}}
.main-title {{
  font-size: 64px; font-weight: 900; line-height: 1.25;
  color: #ffffff; text-shadow: 0 8px 32px rgba(0,0,0,0.9);
  margin-bottom: 30px;
}}
.main-title span {{ color: {accent}; }}
.sub-pill {{
  display: inline-block;
  padding: 16px 36px; border-radius: 20px;
  background: rgba(30, 41, 59, 0.88);
  border: 2px solid rgba(255,255,255,0.22);
  font-size: 34px; font-weight: 700; color: #f1f5f9;
  box-shadow: 0 12px 35px rgba(0,0,0,0.6);
}}
.watermark {{
  position: absolute; bottom: 180px; left: 50%; transform: translateX(-50%);
  padding: 10px 28px; border-radius: 999px;
  background: rgba(15, 23, 42, 0.75); border: 1.5px solid rgba(255,255,255,0.25);
  font-size: 24px; font-weight: 700; color: rgba(255,255,255,0.85);
  letter-spacing: 1px;
}}
</style></head><body>
<div class="grad-top"></div>
<div class="grad-bot"></div>
<div class="top-pill">{date_str}</div>
<div class="intro-box">
  <div class="main-title">{title}</div>
  <div class="sub-pill">{fact}</div>
</div>
<div class="watermark">डेली टेक अपडेट्स</div>
</body></html>"""

            elif sc_type == "outro":
                html = f"""<!DOCTYPE html>
<html lang="hi"><head><meta charset="UTF-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; background: transparent;
  font-family: 'Noto Sans Devanagari', 'Noto Sans', sans-serif;
  position: relative; overflow: hidden; color: #ffffff;
}}
.grad-top {{
  position: absolute; top: 0; left: 0; right: 0; height: 500px;
  background: linear-gradient(to bottom, rgba(3,7,18,0.85), rgba(3,7,18,0));
}}
.grad-bot {{
  position: absolute; bottom: 0; left: 0; right: 0; height: 750px;
  background: linear-gradient(to top, rgba(3,7,18,0.92), rgba(3,7,18,0));
}}
.outro-box {{
  position: absolute; top: 460px; left: 75px; right: 75px; text-align: center;
}}
.outro-title {{
  font-size: 58px; font-weight: 900; line-height: 1.3;
  color: #ffffff; text-shadow: 0 8px 30px rgba(0,0,0,0.9);
  margin-bottom: 45px;
}}
.outro-badges {{
  display: flex; justify-content: center; gap: 20px; margin-top: 25px;
}}
.action-pill {{
  padding: 16px 36px; border-radius: 999px;
  background: {accent}; color: #020617;
  font-size: 32px; font-weight: 900;
  box-shadow: 0 10px 30px rgba(0,0,0,0.5);
}}
.watermark {{
  position: absolute; bottom: 180px; left: 50%; transform: translateX(-50%);
  padding: 10px 28px; border-radius: 999px;
  background: rgba(15, 23, 42, 0.75); border: 1.5px solid rgba(255,255,255,0.25);
  font-size: 24px; font-weight: 700; color: rgba(255,255,255,0.85);
}}
</style></head><body>
<div class="grad-top"></div>
<div class="grad-bot"></div>
<div class="outro-box">
  <div class="outro-title">{title}</div>
  <div class="outro-badges">
    <div class="action-pill">लाइक • शेयर • फॉलो</div>
  </div>
</div>
<div class="watermark">डेली टेक डोज</div>
</body></html>"""

            else:
                num = sc.get("number", f"{idx:02d}")
                html = f"""<!DOCTYPE html>
<html lang="hi"><head><meta charset="UTF-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; background: transparent;
  font-family: 'Noto Sans Devanagari', 'Noto Sans', sans-serif;
  position: relative; overflow: hidden; color: #ffffff;
}}
.grad-top {{
  position: absolute; top: 0; left: 0; right: 0; height: 500px;
  background: linear-gradient(to bottom, rgba(3,7,18,0.88) 0%, rgba(3,7,18,0.45) 60%, rgba(3,7,18,0) 100%);
}}
.grad-bot {{
  position: absolute; bottom: 0; left: 0; right: 0; height: 750px;
  background: linear-gradient(to top, rgba(3,7,18,0.94) 0%, rgba(3,7,18,0.55) 65%, rgba(3,7,18,0) 100%);
}}
.top-pill {{
  position: absolute; top: 130px; left: 50%; transform: translateX(-50%);
  padding: 14px 38px; border-radius: 999px;
  background: rgba(15,23,42,0.88); border: 2.5px solid {accent};
  color: #f8fafc; font-size: 28px; font-weight: 800; letter-spacing: 1px;
  box-shadow: 0 10px 30px rgba(0,0,0,0.6);
  white-space: nowrap;
}}
.headline-box {{
  position: absolute; top: 270px; left: 75px; right: 75px; text-align: center;
}}
.headline {{
  font-size: 52px; font-weight: 900; line-height: 1.32;
  color: #ffffff; text-shadow: 0 6px 26px rgba(0,0,0,0.9);
}}
.fact-card {{
  position: absolute; bottom: 260px; left: 75px; right: 75px;
  padding: 30px 40px; border-radius: 28px;
  background: rgba(15, 23, 42, 0.88);
  border: 2px solid {accent};
  box-shadow: 0 16px 45px rgba(0,0,0,0.7);
  text-align: center;
}}
.fact-kicker {{
  display: inline-block; margin-bottom: 12px;
  font-size: 22px; font-weight: 800; letter-spacing: 2px;
  color: {accent}; text-transform: uppercase;
}}
.fact-text {{
  font-size: 36px; font-weight: 700; line-height: 1.38;
  color: #f8fafc;
}}
.watermark {{
  position: absolute; bottom: 170px; left: 50%; transform: translateX(-50%);
  padding: 8px 24px; border-radius: 999px;
  background: rgba(15, 23, 42, 0.7); border: 1px solid rgba(255,255,255,0.2);
  font-size: 22px; font-weight: 700; color: rgba(255,255,255,0.8);
}}
</style></head><body>
<div class="grad-top"></div>
<div class="grad-bot"></div>
<div class="top-pill">{num} • {badge}</div>
<div class="headline-box">
  <div class="headline">{title}</div>
</div>
<div class="fact-card">
  <div class="fact-kicker">मुख्य बिंदु</div>
  <div class="fact-text">{fact}</div>
</div>
<div class="watermark">डेली टेक डोज</div>
</body></html>"""

            html_file = workdir / f"overlay_{idx}.html"
            png_file = workdir / f"overlay_{idx}.png"
            html_file.write_text(html, encoding="utf-8")
            page.goto(html_file.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.screenshot(path=str(png_file), omit_background=True)
            png_paths.append(png_file)

        browser.close()
    return png_paths


def build_video(spec_path: Path, output_mp4: Path) -> Path:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="daily_short_") as tmpdir:
        workdir = Path(tmpdir)
        print(f"[make_video] Working directory: {workdir}")

        # Assemble scenes
        scenes: list[dict] = []

        # 1. Intro
        scenes.append({
            "type": "intro",
            "date": spec.get("date", "दिसंबर 2026"),
            "title": spec.get("title", "आज के टॉप टेक अपडेट्स"),
            "subtitle": spec.get("subtitle", "स्मार्टफोन, एआई और नए गैजेट्स"),
            "image": spec.get("intro_image"),
            "spoken": spec.get("intro_spoken", "भाई, आज टेक की दुनिया में कुछ बहुत बड़ा हुआ है!"),
        })

        # 2. Items
        for i, item in enumerate(spec.get("items", [])):
            scenes.append({
                "type": "item",
                "number": f"{i+1:02d}",
                "category": item.get("category", "टेक अपडेट"),
                "headline": item.get("headline", ""),
                "fact": item.get("fact", ""),
                "image": item.get("image_path"),
                "spoken": item.get("spoken", ""),
            })

        # 3. Outro
        scenes.append({
            "type": "outro",
            "title": spec.get("outro_title", "डेली टेक अपडेट्स के लिए अभी फॉलो करें"),
            "image": spec.get("outro_image") or spec.get("intro_image"),
            "spoken": spec.get("outro_spoken", "वीडियो पसंद आया तो लाइक करो और अभी फॉलो कर लो!"),
        })

        # Generate audio for each scene
        voice_files: list[Path] = []
        durations: list[float] = []
        for idx, sc in enumerate(scenes):
            wav_file = workdir / f"scene_{idx:02d}.wav"
            spoken_text = sc["spoken"]
            dur = synthesize_tts(spoken_text, wav_file, voice="hi-IN-MadhurNeural", rate="+10%")
            voice_files.append(wav_file)
            durations.append(dur)
            print(f"[make_video] Scene {idx} ({sc['type']}): {dur:.2f}s")

        total_speech_dur = sum(durations)
        print(f"[make_video] Total speech duration: {total_speech_dur:.2f}s")

        # Render overlay PNGs
        print("[make_video] Rendering overlay cards with Chromium...")
        overlays = render_overlay_cards(scenes, workdir)

        # Generate ambient music bed
        music_dur = total_speech_dur + 3.0
        music_wav = workdir / "music_bed.wav"
        print(f"[make_video] Generating ambient music bed ({music_dur:.2f}s)...")
        generate_ambient_music(music_wav, music_dur)

        # Render each video segment
        fps = 30
        seg_mp4s: list[Path] = []
        zoom_modes = [
            "min(zoom+0.0008,1.15)",
            "if(lte(zoom,1.0),1.14,max(1.0,zoom-0.0007))",
            "min(zoom+0.0007,1.14)",
            "if(lte(zoom,1.0),1.14,max(1.0,zoom-0.0007))",
            "min(zoom+0.0008,1.15)",
            "if(lte(zoom,1.0),1.14,max(1.0,zoom-0.0007))",
            "min(zoom+0.0007,1.14)",
        ]

        for idx, (sc, dur, wav_file, ov_png) in enumerate(zip(scenes, durations, voice_files, overlays)):
            seg_out = workdir / f"seg_{idx:02d}.mp4"
            img_path = Path(sc["image"]).resolve() if sc.get("image") else None
            if not img_path or not img_path.exists():
                print(f"[make_video] Warning: image {img_path} not found, generating solid background")
                img_path = workdir / f"fallback_{idx}.png"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-f", "lavfi",
                        "-i", "color=c=0x0f172a:s=1080x1920:d=1",
                        "-frames:v", "1", str(img_path),
                    ],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )

            seg_frames = int(math.ceil(dur * fps))
            z_expr = zoom_modes[idx % len(zoom_modes)]
            zp_filter = (
                f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
                f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={seg_frames}:s=1080x1920:fps={fps}"
            )

            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", str(img_path),
                "-loop", "1", "-i", str(ov_png),
                "-i", str(wav_file),
                "-filter_complex",
                (
                    f"[0:v]{zp_filter},eq=contrast=1.05:saturation=1.12,format=rgba[bg];"
                    f"[1:v]scale=1080:1920,format=rgba[ov];"
                    f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[v]"
                ),
                "-map", "[v]",
                "-map", "2:a",
                "-t", f"{dur:.3f}",
                "-r", str(fps),
                "-c:v", "libx264", "-preset", "fast", "-crf", "22",
                "-c:a", "pcm_s16le",
                str(seg_out),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            seg_mp4s.append(seg_out)
            print(f"[make_video] Rendered segment {idx:02d} ({dur:.2f}s)")

        # Concatenate segments
        concat_txt = workdir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_mp4s), encoding="utf-8")
        raw_concat = workdir / "raw_concat.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c", "copy", str(raw_concat),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        final_dur = probe_duration(raw_concat)
        print(f"[make_video] Concat video duration: {final_dur:.2f}s")

        # Mix with ambient music
        print("[make_video] Mixing final audio with ambient lo-fi music bed...")
        music_vol = 0.16
        final_cmd = [
            "ffmpeg", "-y",
            "-i", str(raw_concat),
            "-i", str(music_wav),
            "-filter_complex",
            (
                f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"highpass=f=80,volume=1.35,alimiter=limit=0.95,"
                f"apad=whole_dur={final_dur:.3f},atrim=0:{final_dur:.3f}[v];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"atrim=0:{final_dur:.3f},volume={music_vol},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.1, final_dur - 1.2):.3f}:d=1.2[m];"
                f"[v][m]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
                f"alimiter=limit=0.97,atrim=0:{final_dur:.3f}[a]"
            ),
            "-map", "0:v",
            "-map", "[a]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-t", f"{final_dur:.3f}",
            str(output_mp4),
        ]
        subprocess.run(final_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"[make_video] SUCCESS -> {output_mp4} ({probe_duration(output_mp4):.2f}s, {output_mp4.stat().st_size / 1e6:.2f} MB)")

    return output_mp4


def main():
    parser = argparse.ArgumentParser(description="Make Hindi Tech Animated Short Video")
    parser.add_argument("spec", help="Path to input JSON spec")
    parser.add_argument("output", help="Path to output MP4 video")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    out_mp4 = Path(args.output).resolve()

    if not spec_path.exists():
        print(f"Error: Spec file {spec_path} does not exist!", file=sys.stderr)
        sys.exit(1)

    build_video(spec_path, out_mp4)


if __name__ == "__main__":
    main()
