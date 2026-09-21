#!/usr/bin/env python3
"""Render the cartoon that goes with the promoted story.

    python3 website/scripts/build_story_film.py [--force] [--only SCENE ...] [--no-voice]

The film is generated, not edited: every frame comes from ``story_scenes.py``,
the narration is spoken per scene by the system voice and measured, and the
score is synthesised as a quiet pad under it.  Scene lengths follow the spoken
narration, so editing a line in ``site_data.STORY["scenes"]`` re-times the
whole cartoon: the article's transcript, the captions burned into the picture
and the spoken track all come from that one list.

Outputs
    A_Future_We_Can_Avoid_Today.mp4          the master, in the repository root
    website/assets/img/posters/film-future-we-can-avoid.jpg   (build_story_assets.py)

The master is 1920 x 1080, 12 fps, H.264 with AAC audio and faststart, sized to
sit well under the repository's 90 MB rule.
"""

from __future__ import annotations

import argparse
import inspect
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_data as D  # noqa: E402
import story_art as A  # noqa: E402
import story_scenes as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FPS = A.FPS
W, H = S.W, S.H
SAMPLE_RATE = 44100
LEAD_IN = 0.45
TAIL = 0.95
MUSIC_LEVEL = 0.16
DUCK_LEVEL = 0.55


# --------------------------------------------------------------------------
# voice
# --------------------------------------------------------------------------

def narrate(text: str, path: Path, voice: str, rate: str | int) -> None:
    """Speak one scene.

    Microsoft neural voices (``en-US-BrianNeural`` and friends, listed with
    ``edge-tts --list-voices``) go through edge-tts; anything else is treated as
    a macOS ``say`` voice, where ``rate`` is words per minute.
    """
    if "Neural" in voice:
        media = path.with_suffix(".mp3")
        command = ["edge-tts", "--voice", voice, "--rate", str(rate), "--text", text,
                   "--write-media", str(media)]
        for attempt in (1, 2, 3):
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode == 0 and media.exists() and media.stat().st_size > 1024:
                break
            if attempt == 3:
                raise SystemExit(f"edge-tts failed for {voice}: {result.stderr.strip()[:400]}")
            subprocess.run(["sleep", "3"], check=False)
        source = media
    else:
        media = path.with_suffix(".aiff")
        subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", str(media), text], check=True)
        source = media
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-ac", "1",
                    "-ar", str(SAMPLE_RATE), str(path)], check=True)
    media.unlink(missing_ok=True)


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as handle:
        frames = handle.readframes(handle.getnframes())
        channels = handle.getnchannels()
        width = handle.getsampwidth()
    dtype = {1: np.int8, 2: np.int16, 4: np.int32}[width]
    data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
    if width == 2:
        data /= 32768.0
    elif width == 4:
        data /= 2147483648.0
    else:
        data /= 128.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(round(seconds * SAMPLE_RATE)), dtype=np.float32)


# --------------------------------------------------------------------------
# score
# --------------------------------------------------------------------------

def chord_notes(root: float, minor: bool) -> list[float]:
    third = 3 if minor else 4
    return [root, root * 2 ** (third / 12), root * 2 ** (7 / 12)]


def score(total_seconds: float, seed: int = 4) -> np.ndarray:
    """A slow four-chord pad with a low drone and occasional bells."""
    length = int(round(total_seconds * SAMPLE_RATE))
    t = np.arange(length, dtype=np.float32) / SAMPLE_RATE
    out = np.zeros(length, dtype=np.float32)
    bar = 8.0
    progression = [(73.42, True), (58.27, False), (87.31, False), (65.41, False)]
    for index, (root, minor) in enumerate(progression * (int(total_seconds / (bar * 4)) + 2)):
        start = index * bar
        if start > total_seconds:
            break
        window = (t >= start) & (t < start + bar + 1.4)
        local = t[window] - start
        attack = np.clip(local / 2.6, 0, 1)
        release = np.clip((bar + 1.4 - local) / 1.4, 0, 1)
        envelope = (attack * release) ** 1.4
        for harmonic, gain in enumerate((0.5, 0.28, 0.16, 0.09), start=1):
            for note in chord_notes(root, minor):
                out[window] += gain * np.sin(2 * np.pi * note * harmonic * local
                                             + index) * envelope
    drone = 0.16 * np.sin(2 * np.pi * 36.71 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 24))
    out += drone
    rng = np.random.default_rng(seed)
    for start in np.arange(6.0, total_seconds - 2.0, 17.0):
        note = float(rng.choice([587.33, 880.0, 440.0, 698.46]))
        window = (t >= start) & (t < start + 4.0)
        local = t[window] - start
        out[window] += 0.14 * np.sin(2 * np.pi * note * local) * np.exp(-local * 1.1)
    peak = float(np.max(np.abs(out)))
    return (out / peak * MUSIC_LEVEL).astype(np.float32)


def duck(music: np.ndarray, voice: np.ndarray) -> np.ndarray:
    """Lower the music under the narration, gently and without clicks."""
    window = int(0.12 * SAMPLE_RATE)
    kernel = np.ones(window, dtype=np.float32) / window
    envelope = np.convolve(np.abs(voice), kernel, mode="same")
    if len(envelope) < len(music):
        envelope = np.pad(envelope, (0, len(music) - len(envelope)))
    else:
        envelope = envelope[:len(music)]
    threshold = 0.02
    gain = 1.0 - DUCK_LEVEL * np.clip(envelope / threshold, 0.0, 1.0)
    smooth_kernel = np.ones(int(0.25 * SAMPLE_RATE), dtype=np.float32) / int(0.25 * SAMPLE_RATE)
    smooth = np.convolve(gain, smooth_kernel, mode="same")[:len(music)]
    return (music * smooth).astype(np.float32)


# --------------------------------------------------------------------------
# captions
# --------------------------------------------------------------------------

def caption_pages(text: str, max_chars: int = 168) -> list[str]:
    """Split narration into caption pages that end where a sentence ends."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    pages: list[str] = []
    for sentence in sentences:
        if not sentence:
            continue
        if pages and len(pages[-1]) + len(sentence) + 1 <= max_chars:
            pages[-1] = f"{pages[-1]} {sentence}"
        elif len(sentence) <= max_chars:
            pages.append(sentence)
        else:  # a long sentence gets its own pages, split on commas where possible
            clause = ""
            for part in re.split(r"(?<=,)\s+", sentence):
                candidate = f"{clause} {part}".strip()
                if len(candidate) > max_chars and clause:
                    pages.append(clause)
                    clause = part
                else:
                    clause = candidate
            if clause:
                pages.append(clause)
    return pages


def schedule(pages: list[str], start: float, end: float) -> list[tuple[float, float, str]]:
    total = sum(len(page) for page in pages) or 1
    cursor = start
    plan = []
    for page in pages:
        share = (end - start) * len(page) / total
        plan.append((cursor, cursor + share, page))
        cursor += share
    return plan


# --------------------------------------------------------------------------
# frames
# --------------------------------------------------------------------------

def supports_caption_tag(renderer) -> bool:
    return "caption_tag" in inspect.signature(renderer).parameters


def render_scene(renderer, t: float, duration: float, tag: str, watermark: bool) -> Image.Image:
    kwargs = {"caption_tag": tag.upper()} if supports_caption_tag(renderer) else {}
    image = renderer(t, duration, **kwargs)
    if watermark:
        draw = ImageDraw.Draw(image)
        draw.text((W - 62, H - 44), "ai.stepvda.com · fiction", font=A.sans(24),
                  fill=A.MUTED, anchor="ra")
    return image


def encode(ffmpeg_cmd: list[str], frames, audio: np.ndarray, audio_path: Path) -> None:
    process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    for frame in frames:
        process.stdin.write(frame.tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise SystemExit("ffmpeg failed to encode the film")


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="rebuild even if the master exists")
    parser.add_argument("--only", nargs="*", default=None, help="render only these scene ids")
    parser.add_argument("--voice", default=None, help="system voice for the narration")
    parser.add_argument("--rate", default=None, help="speaking rate: wpm for `say`, +n%% for edge-tts")
    parser.add_argument("--keep-voice", action="store_true", help="keep the per-scene narration wavs")
    parser.add_argument("--crf", type=int, default=24, help="x264 quality (lower is bigger)")
    args = parser.parse_args()

    film = D.STORY["film"]
    master = ROOT / film["src"]
    if master.exists() and not args.force and not args.only:
        print(f"{master.relative_to(ROOT)} exists · use --force to rebuild")
        return 0

    voice = args.voice or film["voice"]
    rate = args.rate or film["rate"]
    scenes = D.STORY["scenes"]
    preview = bool(args.only)
    if preview:
        wanted = set(args.only)
        scenes = [scene for scene in scenes if scene["id"] in wanted]
        if not scenes:
            raise SystemExit(f"no scene matches {sorted(wanted)}")
    work = Path(tempfile.mkdtemp(prefix="ai-dsm-story-film-"))
    print(f"story film · {len(scenes)} scenes · voice {voice} at {rate}")

    try:
        # 1. narration, scene by scene
        timeline = []
        voice_track = []
        for index, scene in enumerate(scenes):
            wav = work / f"scene-{index:02d}.wav"
            narrate(scene["narration"], wav, voice, rate)
            speech = read_wav(wav)
            speech_seconds = len(speech) / SAMPLE_RATE
            duration = LEAD_IN + speech_seconds + TAIL
            timeline.append({"scene": scene, "duration": duration, "speech": speech_seconds,
                             "start": 0.0, "audio": speech})
            print(f"  {index + 1:02d} {scene['id']:<12} {speech_seconds:5.1f}s speech "
                  f"→ {duration:5.1f}s scene")

        # 2. the audio track
        total = 0.0
        blocks = []
        narration_only = []
        for entry in timeline:
            entry["start"] = total
            lead = silence(LEAD_IN)
            tail = silence(TAIL)
            blocks.extend([lead, entry["audio"], tail])
            narration_only.extend([lead, entry["audio"], tail])
            total += entry["duration"]
        voice_track = np.concatenate(narration_only)
        target = int(round(total * SAMPLE_RATE))
        if len(voice_track) < target:
            voice_track = np.pad(voice_track, (0, target - len(voice_track)))
        else:
            voice_track = voice_track[:target]
        mixed = voice_track + duck(score(total), voice_track)
        peak = float(np.max(np.abs(mixed))) or 1.0
        mixed = (mixed / peak * 0.94).astype(np.float32)
        audio_path = work / "narration.wav"
        with wave.open(str(audio_path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            handle.writeframes((mixed * 32767.0).astype(np.int16).tobytes())

        # 3. frames, straight into x264
        plan = []
        for entry in timeline:
            pages = caption_pages(entry["scene"]["narration"])
            plan.append(schedule(pages, entry["start"] + LEAD_IN,
                                 entry["start"] + entry["duration"] - 0.35))
        total_frames = int(round(total * FPS))
        print(f"  audio {total / 60:.1f} min · {total_frames} frames at {FPS} fps")

        def frames():
            for index, entry in enumerate(timeline):
                scene = entry["scene"]
                renderer = S.SCENES[scene["id"]]
                duration = entry["duration"]
                count = int(round(duration * FPS))
                first = index == 0
                last = index == len(timeline) - 1
                for frame_index in range(count):
                    t = frame_index / FPS
                    image = render_scene(renderer, t, duration, scene["tag"],
                                         watermark=not (first or last))
                    if first:
                        image = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), image,
                                            min(1.0, (t + 0.05) / 1.1))
                    if last:
                        remain = duration - t
                        image = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), image,
                                            min(1.0, remain / 1.6))
                    caption = None
                    absolute = entry["start"] + t
                    for start, end, page in plan[index]:
                        if start <= absolute < end:
                            caption = page
                            break
                    if caption:
                        A.caption_card(image, caption)
                    yield image

        output = work / "master.mp4"
        command = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(audio_path),
            "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-level", "4.0", "-g", str(FPS * 4), "-tune", "animation",
            "-c:a", "aac", "-b:a", "128k", "-ar", str(SAMPLE_RATE), "-ac", "1",
            "-shortest", "-movflags", "+faststart", str(output),
        ]
        encode(command, frames(), mixed, audio_path)
        if preview:
            shutil.copy2(output, work / "preview.mp4")
            preview_path = Path("/tmp") / f"ai-dsm-story-preview-{'-'.join(args.only)}.mp4"
            shutil.copy2(output, preview_path)
            print(f"  preview only · {preview_path}")
        else:
            shutil.copy2(output, master)
            size_mb = master.stat().st_size / (1024 * 1024)
            print(f"  wrote {master.relative_to(ROOT)} · {total / 60:.1f} min · {size_mb:.1f} MB")
        if args.keep_voice:
            keep = ROOT / "website" / "content" / "media" / D.STORY["slug"]
            keep.mkdir(parents=True, exist_ok=True)
            shutil.copy2(audio_path, keep / "narration.wav")
            print(f"  kept narration at {keep.relative_to(ROOT)}/narration.wav")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
