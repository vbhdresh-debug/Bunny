import math
import os
import struct
import subprocess
import wave
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
OUT_DIR = BASE_DIR / "output"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


def generate_ambient_music(output_wav: Path, duration: float = 16.0, sr: int = 44100) -> Path:
    """Create a subtle, copyright-free modern tech lo-fi pad + soft pulse bed."""
    n_samples = int(duration * sr)
    # Warm minor-9th progression chords (Hz): Am9 -> Fmaj7 -> Cmaj9 -> G6
    chords = [
        [220.0, 261.63, 329.63, 392.0, 493.88],
        [174.61, 220.0, 261.63, 329.63],
        [196.0, 246.94, 293.66, 392.0],
        [164.81, 246.94, 329.63, 392.0],
    ]
    bar_len = 4.0
    frames = bytearray()
    for i in range(n_samples):
        t = i / sr
        bar_idx = int(t / bar_len) % len(chords)
        bar_t = t % bar_len
        chord = chords[bar_idx]

        # Smooth chord envelope
        env_bar = min(1.0, bar_t / 0.35) * min(1.0, (bar_len - bar_t) / 0.35)
        pad = 0.0
        for j, freq in enumerate(chord):
            detune = 1.0 + (j - 2) * 0.0018
            pad += math.sin(2 * math.pi * freq * detune * t) * 0.16
            pad += math.sin(2 * math.pi * (freq * 0.5) * t) * 0.05
        pad *= env_bar * 0.45

        # Gentle 110 BPM subtle tech pulse (kick-ish soft thump on beats)
        beat_period = 60.0 / 110.0
        bt = t % beat_period
        kick_env = math.exp(-bt * 18.0)
        kick_freq = 52.0 + 70.0 * math.exp(-bt * 35.0)
        kick = math.sin(2 * math.pi * kick_freq * bt) * kick_env * 0.22

        # Soft airy shimmer tick on eighth notes
        ht = t % (beat_period / 2.0)
        tick = math.sin(2 * math.pi * 2400.0 * ht) * math.exp(-ht * 90.0) * 0.025

        # Master fade in/out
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


async def _edge_tts_save(text: str, out_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def synthesize_hindi_voice(
    text: str,
    out_mp3: Path,
    voice: str = "hi-IN-MadhurNeural",
    rate: str = "+6%",
) -> bool:
    """Try Edge Neural Hindi TTS. Returns True on success, False if offline/blocked."""
    import asyncio

    try:
        asyncio.run(_edge_tts_save(text, out_mp3, voice=voice, rate=rate))
        if out_mp3.exists() and out_mp3.stat().st_size > 1000:
            return True
    except Exception as exc:
        print(f"[TTS] edge-tts failed ({exc})")
    return False


def get_audio_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def mix_voice_and_music(
    voice_path: Path | None,
    music_path: Path,
    out_m4a: Path,
    duration: float,
    music_vol: float = 0.22,
) -> Path:
    """Mix optional voiceover with ducked ambient music bed."""
    if voice_path and voice_path.exists():
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_path),
            "-i",
            str(music_path),
            "-filter_complex",
            (
                f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"highpass=f=80,volume=1.35,alimiter=limit=0.95,"
                f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}[v];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"atrim=0:{duration:.3f},volume={music_vol},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.1, duration - 1.2):.3f}:d=1.2[m];"
                f"[v][m]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
                f"alimiter=limit=0.97,atrim=0:{duration:.3f}[a]"
            ),
            "-map",
            "[a]",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{duration:.3f}",
            str(out_m4a),
        ]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(music_path),
            "-af",
            f"atrim=0:{duration},volume=0.65,afade=t=in:st=0:d=0.5,afade=t=out:st={max(0.1, duration - 1.2)}:d=1.2",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{duration:.2f}",
            str(out_m4a),
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_m4a


def render_html_to_mp4(
    html_path: Path,
    audio_path: Path,
    output_mp4: Path,
    duration: float,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    """Drive window.renderFrame(t) via headless Chromium and pipe JPEG frames into FFmpeg."""
    from playwright.sync_api import sync_playwright

    total_frames = int(round(duration * fps))
    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_mp4),
    ]
    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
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
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(html_path.as_uri(), wait_until="load")
        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
        page.wait_for_timeout(120)

        for idx in range(total_frames):
            t = idx / fps
            page.evaluate("(ts) => window.renderFrame(ts)", t)
            buf = page.screenshot(type="jpeg", quality=92)
            proc.stdin.write(buf)

        browser.close()

    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg failed ({rc}):\n{stderr_out[-1200:]}")
    return output_mp4
