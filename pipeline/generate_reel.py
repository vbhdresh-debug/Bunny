#!/usr/bin/env python3
"""
Reusable Hybrid Instagram Reel Generator (90s-ready).
Combines AI-image Ken Burns backdrops + Remotion-style Motion Graphics UI cards
+ per-scene synced casual Hindi neural voiceover + copyright-free ambient music.
"""
import argparse
import asyncio
import json
import math
import os
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
NEOBRUTALIST_TEMPLATE = PIPELINE_DIR / "neobrutalist_template.html"
HYBRID_TEMPLATE = PIPELINE_DIR / "hybrid_template.html"
TEMPLATE_HTML = NEOBRUTALIST_TEMPLATE  # Primary default editorial style


def generate_ambient_bed(output_wav: Path, duration: float, sr: int = 44100) -> Path:
    n_samples = int(math.ceil(duration * sr))
    chords = [
        [220.0, 261.63, 329.63, 392.0, 493.88],
        [174.61, 220.0, 261.63, 329.63],
        [196.0, 246.94, 293.66, 392.0],
        [164.81, 246.94, 329.63, 392.0],
    ]
    bar_len = 4.0
    beat_period = 60.0 / 110.0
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
        pad *= env_bar * 0.44
        bt = t % beat_period
        kick = math.sin(2 * math.pi * (52.0 + 70.0 * math.exp(-bt * 35.0)) * bt) * math.exp(-bt * 18.0) * 0.21
        ht = t % (beat_period / 2.0)
        tick = math.sin(2 * math.pi * 2400.0 * ht) * math.exp(-ht * 90.0) * 0.025
        fade = min(1.0, t / 0.6) * min(1.0, (duration - t) / 1.2)
        sample = max(-0.95, min(0.95, (pad + kick + tick) * fade * 0.46))
        val = int(sample * 32767)
        frames.extend(struct.pack("<hh", val, val))
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    return output_wav


def probe_duration(path: Path) -> float:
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


async def _tts_async(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    import edge_tts

    await edge_tts.Communicate(text=text, voice=voice, rate=rate).save(str(out_mp3))


def make_tts(text: str, out_mp3: Path, voice: str, rate: str) -> float:
    try:
        asyncio.run(_tts_async(text, out_mp3, voice=voice, rate=rate))
        if out_mp3.exists() and out_mp3.stat().st_size > 500:
            return probe_duration(out_mp3)
    except Exception as exc:
        print(f"[generate_reel] edge-tts unavailable ({exc})")
    return 0.0


def make_gemini_tts(text: str, out_wav: Path, voice: str) -> float:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return 0.0
    try:
        import base64
        import json
        import urllib.request
        import io
        import wave
        import av

        vname = "Puck" if "madhur" in voice.lower() or "male" in voice.lower() else "Kore"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": f"Speak naturally and clearly in Hindi: {text}"}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": vname
                        }
                    }
                }
            }
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.loads(resp.read())
            raw_pcm = base64.b64decode(res["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])

        raw_wav_io = io.BytesIO()
        with wave.open(raw_wav_io, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(raw_pcm)
        raw_wav_io.seek(0)

        in_c = av.open(raw_wav_io)
        resampler = av.AudioResampler(format="s16", layout="stereo", rate=44100)
        frames_bytes = bytearray()
        for frame in in_c.decode(audio=0):
            for r in resampler.resample(frame):
                frames_bytes.extend(bytes(r.planes[0]))
        in_c.close()

        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(44100)
            wf.writeframes(frames_bytes)

        if out_wav.exists() and out_wav.stat().st_size > 1000:
            return probe_duration(out_wav)
    except Exception as e:
        print(f"[generate_reel] Gemini TTS fallback error: {e}")
    return 0.0


def make_silence(out_wav: Path, duration: float = 0.20) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo",
            "-t", f"{duration:.3f}",
            "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_wav


def build_synced_audio(spec: dict, workdir: Path) -> tuple[Path, list[dict], float]:
    """Synthesize each scene's Hindi voiceover so captions & visuals stay 100% locked."""
    voice = spec.get("voice", "hi-IN-MadhurNeural")
    rate = spec.get("rate", "+8%")
    gap_s = float(spec.get("scene_gap", 0.18))
    tail_s = float(spec.get("tail_pad", 0.55))

    gap_wav = make_silence(workdir / "gap.wav", gap_s)
    concat_parts: list[Path] = []
    scenes_out: list[dict] = []
    cursor = 0.0

    for idx, sc in enumerate(spec["scenes"]):
        mp3 = workdir / f"scene_{idx:02d}.mp3"
        wav = workdir / f"scene_{idx:02d}.wav"
        narration = (sc.get("narration") or "").strip()
        dur = float(sc.get("duration", 0.0))
        tts_ok = False
        if narration:
            dur_tts = make_tts(narration, mp3, voice=voice, rate=rate)
            if dur_tts > 0 and mp3.exists() and mp3.stat().st_size > 500:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", str(mp3),
                        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                        str(wav),
                    ],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                dur = probe_duration(wav)
                tts_ok = True
            else:
                dur_gemini = make_gemini_tts(narration, wav, voice=voice)
                if dur_gemini > 0 and wav.exists() and wav.stat().st_size > 1000:
                    dur = dur_gemini
                    tts_ok = True

        if not tts_ok:
            if not dur:
                words = len(narration.split()) if narration else 0
                dur = max(4.0, round(words / 2.2, 2)) if words else 4.0
            make_silence(wav, dur)

        start = cursor
        end = cursor + dur + (gap_s if idx < len(spec["scenes"]) - 1 else tail_s)
        sc_copy = dict(sc)
        sc_copy["start"] = round(start, 3)
        sc_copy["end"] = round(end, 3)
        if sc.get("image"):
            img_path = Path(sc["image"]).expanduser()
            if not img_path.is_absolute():
                img_path = (workdir / img_path).resolve()
            sc_copy["image_uri"] = img_path.as_uri()
        scenes_out.append(sc_copy)

        concat_parts.append(wav)
        if idx < len(spec["scenes"]) - 1:
            concat_parts.append(gap_wav)
        cursor = end

    # Concatenate full voice track
    list_txt = workdir / "concat.txt"
    list_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in concat_parts), encoding="utf-8")
    voice_full = workdir / "voice_full.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt),
            "-c:a", "pcm_s16le", str(voice_full),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = max(cursor, probe_duration(voice_full) + tail_s)
    music_wav = generate_ambient_bed(workdir / "music_bed.wav", total_dur + 0.5)
    music_vol = float(spec.get("music_vol", 0.16))
    mixed_m4a = workdir / "mixed.m4a"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_full),
            "-i", str(music_wav),
            "-filter_complex",
            (
                f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"highpass=f=80,volume=1.35,alimiter=limit=0.95,"
                f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[v];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_dur:.3f},volume={music_vol},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.1, total_dur - 1.2):.3f}:d=1.2[m];"
                f"[v][m]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
                f"alimiter=limit=0.97,atrim=0:{total_dur:.3f}[a]"
            ),
            "-map", "[a]",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.3f}",
            str(mixed_m4a),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return mixed_m4a, scenes_out, total_dur


def render_hybrid_reel(spec_path: Path, out_mp4: Path, fps: int = 30, crf: int = 23) -> Path:
    from playwright.sync_api import sync_playwright

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    spec_dir = spec_path.resolve().parent

    # Resolve relative image paths relative to spec JSON before copying into workdir
    for sc in spec["scenes"]:
        if sc.get("image"):
            p = Path(sc["image"])
            if not p.is_absolute():
                sc["image"] = str((spec_dir / p).resolve())

    with tempfile.TemporaryDirectory(prefix="bunny_reel_") as tmp:
        workdir = Path(tmp)
        audio_m4a, scenes_out, total_dur = build_synced_audio(spec, workdir)
        config = {
            "badge": spec.get("badge", "TECH & AI DAILY"),
            "theme": spec.get("theme", "breaking_news"),
            "handle": spec.get("handle", "TechDoseDaily"),
            "total_duration": round(total_dur, 3),
            "scenes": scenes_out,
        }
        style = (spec.get("style") or "neobrutalist").lower()
        tpl_path = HYBRID_TEMPLATE if style == "hybrid" else NEOBRUTALIST_TEMPLATE
        tpl = tpl_path.read_text(encoding="utf-8")
        inject = f"<script>window.REEL_CONFIG = {json.dumps(config, ensure_ascii=False)};</script>\n"
        resolved_html = workdir / "resolved.html"
        resolved_html.write_text(tpl.replace("<script>", inject + "<script>", 1), encoding="utf-8")

        total_frames = int(round(total_dur * fps))
        print(f"[generate_reel] Rendering {total_dur:.2f}s ({total_frames} frames @ {fps}fps) -> {out_mp4}")

        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
            "-i", str(audio_m4a),
            "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ]
        proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )
        assert proc.stdin is not None

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu-sandbox",
                    "--headless=new",
                ],
            )
            page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            page.goto(resolved_html.as_uri(), wait_until="load")
            page.evaluate("() => Promise.all([document.fonts ? document.fonts.ready : Promise.resolve(), window.__imagesReady || Promise.resolve()])")
            page.wait_for_timeout(120)

            for idx in range(total_frames):
                t = idx / fps
                page.evaluate("(ts) => window.renderFrame(ts)", t)
                proc.stdin.write(page.screenshot(type="jpeg", quality=90))

            browser.close()

        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg failed ({rc}):\n{err[-1200:]}")

    size_mb = out_mp4.stat().st_size / 1e6
    print(f"[generate_reel] DONE: {out_mp4} ({total_dur:.2f}s, {size_mb:.2f} MB)")
    return out_mp4


def main():
    parser = argparse.ArgumentParser(description="Generate synced vertical Hindi tech Instagram Reel")
    parser.add_argument("--spec", required=True, help="Path to JSON reel specification")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=23)
    args = parser.parse_args()
    render_hybrid_reel(Path(args.spec), Path(args.out), fps=args.fps, crf=args.crf)


if __name__ == "__main__":
    main()
