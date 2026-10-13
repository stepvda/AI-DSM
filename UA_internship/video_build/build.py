#!/usr/bin/env python3
"""Build UA_papers.mp4: a narrated explainer of two CLiPS papers.

    python3 build.py [WORK_DIR] [--only render|tts|video]

Pipeline: slides.py -> HTML per narration beat -> PNG (Playwright, system
Chrome) -> one edge-tts clip per beat (en-US-BrianNeural, retried) -> per-slide
x264 segments with crossfades -> one re-encoded stream + one continuous WAV +
soft English subtitles (mov_text) + chapters.  Intermediates live in WORK_DIR
(default: ./work) and are reused on a re-run; delete a file to rebuild it.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from slides import SLIDES, SPOKEN  # noqa: E402

REPO = HERE.parents[1]
OUT = HERE.parent / "UA_papers.mp4"
WORK = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else HERE / "work"
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None

VOICE = "en-US-BrianNeural"
RATE = "+0%"
FPS = 30
SR = 48000
SLIDE_IN = 0.6      # crossfade from the previous slide, before the voice starts
REVEAL = 0.33       # crossfade when the next element appears inside a slide
GAP = 0.55          # pause after each beat
TAIL = 0.85         # extra pause at the end of a slide
FONT = "file:///Applications/LibreOffice.app/Contents/Resources/fonts/truetype/Carlito-{}.ttf"


def q(seconds: float) -> float:
    """Snap to whole frames so video and audio never drift apart."""
    return round(seconds * FPS) / FPS


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

CSS = """
@font-face{font-family:Carlito;src:url("%R")}
@font-face{font-family:Carlito;font-weight:700;src:url("%B")}
@font-face{font-family:Carlito;font-style:italic;src:url("%I")}
@font-face{font-family:Carlito;font-weight:700;font-style:italic;src:url("%BI")}
:root{--navy:#1b2450;--cream:#f8f5ee;--gold:#f2b84b;--goldd:#a87711;--body:#3a4263;--muted:#666d8e;
--line:#e7dcc2;--blue:#3f6fb5;--gold2:#d99a1e;--good:#2f7d4f;--bad:#b23a2e}
*{box-sizing:border-box}
html,body{margin:0;width:1920px;height:1080px;overflow:hidden;font-family:Carlito,sans-serif;-webkit-font-smoothing:antialiased}
.slide{position:relative;width:1920px;height:1080px;padding:92px 128px 0;background:var(--cream);color:var(--body)}
.eyebrow{margin:0 0 14px;font-size:24px;font-weight:700;letter-spacing:.22em;text-transform:uppercase;color:var(--goldd)}
h2{margin:0;font-size:64px;line-height:1.08;color:var(--navy);font-weight:700;max-width:1640px}
.sub{margin:16px 0 0;font-size:28px;color:var(--muted)}
.card{background:#fff;border:2px solid var(--line);border-radius:22px;padding:28px 34px}
.card h3{margin:0 0 10px;font-size:34px;line-height:1.15;color:var(--navy)}
.card p,.card li{margin:0;font-size:28px;line-height:1.38}
.card ul{margin:0;padding-left:26px}.card li{margin-bottom:10px}
.card b,.def b,.points b,.paper b{color:var(--navy)}
.card.hl{border-color:var(--gold)}.card.muted{background:#f2eee3}
.card.good{border-color:#9cc7ad}.card.bad{border-color:#e0a59e}
.card .num{display:inline-flex;width:52px;height:52px;border-radius:50%;background:var(--navy);color:#fff;font-style:normal;
font-weight:700;font-size:26px;align-items:center;justify-content:center;margin-bottom:16px}
.tech{display:block;margin-top:14px;font-size:21px;letter-spacing:.1em;text-transform:uppercase;color:var(--goldd);font-weight:700}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:40px}.grid2.wide-left{grid-template-columns:1.05fr 1fr}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:30px}
.stack{display:flex;flex-direction:column;gap:22px}
.band{position:absolute;left:128px;right:128px;bottom:128px;background:var(--navy);color:#e7ebf7;border-radius:20px;
padding:26px 40px;font-size:32px;line-height:1.35}
.band b{color:var(--gold)}.band.big{font-size:35px}.band span{display:block;margin-top:10px;font-size:27px;color:#b9c2de}
.def{margin-top:40px;background:#fff;border-left:8px solid var(--gold);border-radius:0 18px 18px 0;padding:22px 34px}
.def p{margin:6px 0;font-size:32px;line-height:1.4}
.foot{font-size:26px;color:var(--muted);margin-top:26px}
.tiles{display:grid;grid-template-columns:repeat(5,1fr);gap:20px;margin-top:44px}
.tiles.two{grid-template-columns:1fr 1fr}.tiles.three{grid-template-columns:repeat(3,1fr)}
.tile{background:#fff;border:2px solid var(--line);border-radius:20px;padding:24px 28px}
.tile b{display:block;font-size:54px;color:var(--navy);line-height:1.05;margin-bottom:10px}
.tile span{font-size:25px;color:var(--muted);line-height:1.3;display:block}
.paper{background:#fff;border:2px solid var(--line);border-top:8px solid var(--gold);border-radius:22px;padding:30px 36px}
.paper .kick{margin:0 0 10px;font-size:21px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--goldd)}
.paper h3{margin:0 0 10px;font-size:40px;line-height:1.15;color:var(--navy)}
.paper .who{font-size:26px;color:var(--muted);margin:0 0 14px}
.paper p{font-size:28px;line-height:1.4;margin:0}
.chat{display:flex;flex-direction:column;gap:18px}
.msg{max-width:90%;padding:20px 28px;border-radius:22px;font-size:32px;line-height:1.35}
.msg.user{align-self:flex-end;background:var(--navy);color:#fff;border-bottom-right-radius:6px}
.msg.bot{align-self:flex-start;background:#fff;border:2px solid var(--line);color:var(--navy);border-bottom-left-radius:6px}
.pill{display:inline-flex;align-items:center;gap:8px;padding:5px 16px;border-radius:999px;font-size:24px;font-weight:700;vertical-align:middle;white-space:nowrap}
.pill.bad{background:#f6dcd8;color:var(--bad)}.pill.good{background:#d9eee0;color:var(--good)}.pill.warn{background:#f5e6c2;color:#7d5a0c}
.hbars{margin-top:22px}
.hb-axis{position:relative;height:30px;margin-right:230px;font-size:22px;color:var(--muted)}
.hb-axis span{position:absolute;transform:translateX(-50%);bottom:4px}
.hb-group{font-size:21px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--goldd);margin:10px 0 2px}
.hb-row{display:flex;align-items:center;height:44px}
.hb-label{font-size:27px;color:var(--navy);padding-right:26px;text-align:right;flex:none}
.hb-track{position:relative;flex:1;height:100%;margin-right:230px}
.hb-track i{position:absolute;top:0;bottom:0;width:1px;background:#e2dbc9}
.hb-bar{position:absolute;left:0;top:50%;height:24px;transform:translateY(-50%);background:var(--blue);border-radius:0 4px 4px 0}
.hb-bar.ctrl{background:#a6aabb}
.hb-val{position:absolute;top:50%;transform:translateY(-50%);font-size:27px;font-weight:700;color:var(--navy);white-space:nowrap}
.hb-val em{font-style:normal;font-weight:400;color:var(--muted);margin-left:12px;font-size:24px}
.tw{margin-top:40px}
.tw-head{display:flex;justify-content:space-between;margin:0 230px 0 340px;font-size:21px;color:var(--muted);font-weight:700;
letter-spacing:.1em;text-transform:uppercase}
.tw-head .c{color:var(--goldd)}
.tw-row{display:grid;grid-template-columns:340px 1fr 230px;align-items:center;height:142px}
.tw-label{font-size:30px;color:var(--navy);line-height:1.2;padding-right:30px}
.tw-label small{font-size:24px;color:var(--muted)}
.tw-line{position:relative;height:14px;background:#e3ddcc;border-radius:7px}
.tw-half.left{position:absolute;left:0;width:50%;top:0;bottom:0;background:#efd6d0;border-radius:7px 0 0 7px}
.tw-mid{position:absolute;left:50%;top:-38px;bottom:-38px;width:3px;background:var(--goldd);transform:translateX(-50%)}
.tw-push{position:absolute;top:50%;height:8px;transform:translateY(-50%);background:#e07a2e}
.tw-dot{position:absolute;top:50%;width:30px;height:30px;border-radius:50%;transform:translate(-50%,-50%)}
.tw-dot.start{background:var(--navy);box-shadow:0 0 0 4px var(--cream)}
.tw-dot.end{background:var(--cream);border:6px solid var(--good)}.tw-dot.end.bad{border-color:var(--bad)}
.tw-num{position:absolute;top:-56px;transform:translateX(-50%);font-size:26px;font-weight:700;color:var(--navy)}
.tw-num.below{top:28px}
.tw-status{padding-left:34px}
.tw-note{font-size:22px;color:var(--muted);margin:6px 0 0 340px}
.charts{margin-top:18px}
.vb h4{margin:0;font-size:32px;color:var(--navy)}.vb-unit{margin:4px 0 0;font-size:24px;color:var(--muted)}
.vb-plot{position:relative;height:250px;margin:56px 40px 0;display:grid;grid-template-columns:1fr 1fr}
.vb-zero{position:absolute;left:0;right:0;height:2px;background:#bdb5a1;z-index:1}
.vb-col{position:relative;height:100%}
.vb-bar{position:absolute;left:50%;width:56px;transform:translateX(-50%);border-radius:4px 4px 0 0}
.vb-bar.neg{border-radius:0 0 4px 4px}
.vb-bar.base{background:var(--blue)}.vb-bar.it{background:var(--gold2)}
.vb-val{position:absolute;left:50%;transform:translateX(-50%);font-size:28px;font-weight:700;color:var(--navy)}
.vb-names{display:grid;grid-template-columns:1fr 1fr;margin:14px 40px 0;font-size:24px;color:var(--muted);text-align:center}
.key{display:inline-block;width:22px;height:22px;border-radius:4px;vertical-align:-3px;margin:0 8px 0 18px}
.key.base{background:var(--blue)}.key.it{background:var(--gold2)}
.status{background:#fff;border:2px solid var(--line);border-radius:22px;padding:24px 30px}
.status h3{display:flex;align-items:center;gap:14px;margin:0 0 12px;font-size:31px;color:var(--navy)}
.status .ico{flex:none;width:48px;height:48px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:28px;color:#fff}
.status.good .ico{background:var(--good)}.status.warn .ico{background:#b8840f}.status.bad .ico{background:var(--bad)}
.status ul{margin:0;padding-left:28px}.status li{font-size:28px;line-height:1.45}
.tbl{width:100%;margin-top:40px;border-collapse:collapse;font-size:30px}
.tbl th{text-align:left;font-size:21px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);padding:12px 20px;border-bottom:2px solid var(--line)}
.tbl td{padding:22px 20px;border-bottom:1px solid var(--line);color:var(--body)}
.tbl td:first-child{font-weight:700;color:var(--navy)}.tbl td:last-child{color:var(--navy)}
.points{margin:36px 0 0;padding:0;list-style:none;counter-reset:p}
.points li{counter-increment:p;position:relative;padding:17px 0 17px 84px;font-size:31px;line-height:1.36;border-bottom:1px solid var(--line)}
.points li::before{content:counter(p);position:absolute;left:0;top:15px;width:52px;height:52px;border-radius:50%;background:var(--navy);
color:#fff;font-weight:700;font-size:26px;display:flex;align-items:center;justify-content:center}
.axis-row{background:#fff;border:2px solid var(--line);border-radius:18px;padding:20px 28px;font-size:30px;display:flex;align-items:center;gap:22px}.axis-row .pill{min-width:150px;justify-content:center}
.axis-row b{color:var(--navy)}
.foot-bar{position:absolute;left:128px;right:128px;bottom:36px;display:flex;justify-content:space-between;align-items:center;font-size:22px;color:var(--muted)}
.foot-bar img{height:30px;margin-right:14px;vertical-align:middle}.foot-bar b{color:var(--navy)}
.progress{position:absolute;left:0;right:0;bottom:0;height:9px;background:#e9e3d3}.progress span{display:block;height:100%;background:var(--gold)}
.slide.title{background:radial-gradient(1200px 700px at 85% -10%,#2a3577 0%,rgba(42,53,119,0) 60%),linear-gradient(160deg,#1b2450 0%,#0c1027 100%);
color:#dfe4f2;padding:0 128px;display:flex;flex-direction:column;justify-content:center}
.slide.title .logo{position:absolute;top:80px;left:128px;height:78px}
.slide.title .eyebrow{color:var(--gold);font-size:26px}
.slide.title h1{margin:0;font-size:104px;line-height:1.04;color:#fff;font-weight:700}
.slide.title h1.smaller{font-size:66px;line-height:1.16;margin-bottom:26px;max-width:1560px}
.slide.title h1 em{font-style:normal;color:var(--gold)}
.slide.title .lede{margin:34px 0 0;font-size:38px;line-height:1.35;color:#c9d0ea;max-width:1400px}
.slide.title .meta{margin-top:40px;font-size:28px;color:var(--gold)}
.refs{margin-top:30px;font-size:24px;color:#98a1c4;line-height:1.55}.refs p{margin:0}
.slide.title .foot-bar{color:#8d96bb}.slide.title .foot-bar b{color:#fff}
.slide.title .progress{background:rgba(255,255,255,.1)}
""".replace("%R", FONT.format("Regular")).replace("%BI", FONT.format("BoldItalic")).replace(
    "%B", FONT.format("Bold")).replace("%I", FONT.format("Italic"))


def slide_html(index: int, slide: dict, step: int) -> str:
    total = len(SLIDES)
    visible = "".join(f'[data-s="{n}"]{{visibility:visible}}' for n in range(1, step + 1))
    logo = (REPO / "brand/logo/aidsm-lockup-compact-on-dark.svg").as_uri()
    mark = (REPO / "brand/logo/aidsm-mark-on-light.svg").as_uri() if slide["kind"] == "content" else \
        (REPO / "brand/logo/aidsm-mark-on-dark.svg").as_uri()
    title = slide["kind"] == "title"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}
[data-s]{{visibility:hidden}}{visible}</style></head><body>
<div class="slide {'title' if title else ''}">
{f'<img class="logo" src="{logo}" alt="">' if title else ''}
{slide['html']}
<div class="foot-bar"><span><img src="{mark}" alt="">Two CLiPS papers, explained</span>
<span><b>{slide['section']}</b> · {index + 1} / {total}</span></div>
<div class="progress"><span style="width:{(index + 1) / total * 100:.2f}%"></span></div>
</div></body></html>"""


def render() -> None:
    from playwright.sync_api import sync_playwright
    html_dir, png_dir = WORK / "html", WORK / "png"
    html_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        for i, slide in enumerate(SLIDES):
            for step in range(1, len(slide["beats"]) + 1):
                path = html_dir / f"s{i + 1:02d}_{step}.html"
                path.write_text(slide_html(i, slide, step), encoding="utf-8")
                page.goto(path.as_uri())
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(60)
                page.screenshot(path=str(png_dir / f"s{i + 1:02d}_{step}.png"))
        browser.close()
    print(f"rendered {sum(len(s['beats']) for s in SLIDES)} frames")


# --------------------------------------------------------------------------
# narration
# --------------------------------------------------------------------------

def spoken(text: str) -> str:
    for display, say in SPOKEN:
        text = re.sub(rf"(?<![\w-]){re.escape(display)}(?![\w])", say, text)
    return text


def displayed(text: str) -> str:
    for display, say in SPOKEN:
        text = text.replace(say, display)
    return text


async def tts_one(text: str, mp3: Path, meta: Path, sem: asyncio.Semaphore) -> None:
    import edge_tts
    async with sem:
        for attempt in range(8):
            try:
                communicate = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="SentenceBoundary")
                audio, marks = bytearray(), []
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio.extend(chunk["data"])
                    elif chunk["type"] in ("SentenceBoundary", "WordBoundary"):
                        marks.append({"offset": chunk["offset"] / 1e7, "duration": chunk["duration"] / 1e7,
                                      "text": chunk["text"]})
                if not audio:
                    raise RuntimeError("no audio")
                mp3.write_bytes(bytes(audio))
                meta.write_text(json.dumps(marks), encoding="utf-8")
                return
            except Exception as exc:  # edge-tts drops requests at random
                wait = 2 + attempt * 3
                print(f"  tts retry {attempt + 1} ({type(exc).__name__}) in {wait}s", flush=True)
                await asyncio.sleep(wait)
        raise RuntimeError(f"TTS failed: {text[:60]}")


def beat_files(text: str) -> tuple[Path, Path, Path]:
    key = hashlib.sha1(f"{VOICE}|{RATE}|{text}".encode()).hexdigest()[:16]
    base = WORK / "tts" / key
    return base.with_suffix(".mp3"), base.with_suffix(".json"), base.with_suffix(".wav")


async def tts_all() -> None:
    (WORK / "tts").mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(3)
    jobs = []
    for slide in SLIDES:
        for beat in slide["beats"]:
            say = spoken(beat)
            mp3, meta, _ = beat_files(say)
            if not (mp3.exists() and meta.exists()):
                jobs.append(tts_one(say, mp3, meta, sem))
    print(f"tts: {len(jobs)} clips to fetch")
    await asyncio.gather(*jobs)
    for slide in SLIDES:
        for beat in slide["beats"]:
            mp3, _, wav = beat_files(spoken(beat))
            if not wav.exists():
                run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", str(SR), "-ac", "1", str(wav)])


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


# --------------------------------------------------------------------------
# subtitles
# --------------------------------------------------------------------------

def chunks(text: str, limit: int = 84) -> list[str]:
    words, out, line = text.split(), [], ""
    if len(text) <= limit:
        return [text]
    n = -(-len(text) // limit)
    target = len(text) / n
    for word in words:
        if line and len(line) + 1 + len(word) > target * 1.12 and len(out) < n - 1:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    out.append(line)
    return out


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def beat_cues(beat: str, start: float, length: float, marks: list[dict]) -> list[tuple[float, float, str]]:
    sentences = [m for m in marks if m["text"].strip()]
    if not sentences:
        sentences = [{"offset": 0.0, "duration": length, "text": spoken(beat)}]
    cues = []
    for m in sentences:
        text = displayed(m["text"].strip())
        s0, s1 = start + m["offset"], start + min(m["offset"] + m["duration"], length)
        parts = chunks(text)
        total = sum(len(p) for p in parts)
        t = s0
        for part in parts:
            dt = (s1 - s0) * len(part) / total
            cues.append((t, t + dt, part))
            t += dt
    return cues


# --------------------------------------------------------------------------
# video
# --------------------------------------------------------------------------

def build_video() -> None:
    seg_dir = WORK / "seg"
    seg_dir.mkdir(parents=True, exist_ok=True)
    black = WORK / "black.png"
    if not black.exists():
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=1920x1080", "-frames:v", "1", str(black)])

    audio_parts: list[np.ndarray] = []
    cues: list[tuple[float, float, str]] = []
    chapters: list[tuple[float, str]] = []
    segments: list[Path] = []
    clock = 0.0
    prev_png = black
    slide_in = q(SLIDE_IN)
    reveal = q(REVEAL)

    for i, slide in enumerate(SLIDES):
        n = i + 1
        if not chapters or chapters[-1][1] != slide["section"]:
            chapters.append((clock, slide["section"]))
        pngs = [WORK / "png" / f"s{n:02d}_{k}.png" for k in range(1, len(slide["beats"]) + 1)]
        durs, waves = [], []
        for k, beat in enumerate(slide["beats"]):
            _, meta, wav = beat_files(spoken(beat))
            samples = read_wav(wav)
            length = len(samples) / SR
            dur = q(length + GAP + (TAIL if k == len(slide["beats"]) - 1 else 0))
            durs.append(dur)
            waves.append(samples)
            beat_start = clock + slide_in + sum(durs[:-1])
            cues += beat_cues(beat, beat_start, length, json.loads(meta.read_text()))

        # audio: silence during the slide-in, then each beat padded to its duration
        audio_parts.append(np.zeros(int(round(slide_in * SR)), np.float32))
        for samples, dur in zip(waves, durs):
            pad = int(round(dur * SR)) - len(samples)
            audio_parts.append(np.concatenate([samples, np.zeros(max(pad, 0), np.float32)])[: int(round(dur * SR))])

        seg = seg_dir / f"s{n:02d}.mp4"
        seg_len = slide_in + sum(durs)
        sig = hashlib.sha1(json.dumps([str(prev_png), [str(p) for p in pngs], durs, slide_in, reveal]).encode()).hexdigest()
        sig_file = seg.with_suffix(".sig")
        if not (seg.exists() and sig_file.exists() and sig_file.read_text() == sig):
            inputs = ["-loop", "1", "-t", f"{slide_in + 0.1:.3f}", "-framerate", str(FPS), "-i", str(prev_png)]
            for k, png in enumerate(pngs):
                length = durs[k] + (slide_in if k == 0 else 0) + (reveal if k < len(pngs) - 1 else 0)
                inputs += ["-loop", "1", "-t", f"{length:.3f}", "-framerate", str(FPS), "-i", str(png)]
            norm = "".join(f"[{j}]fps={FPS},format=yuv420p,settb=AVTB[i{j}];" for j in range(len(pngs) + 1))
            chain = f"[i0][i1]xfade=transition=fade:duration={slide_in:.3f}:offset=0[v1];"
            offset = slide_in
            for k in range(1, len(pngs)):
                offset += durs[k - 1]
                chain += f"[v{k}][i{k + 1}]xfade=transition=fade:duration={reveal:.3f}:offset={offset:.3f}[v{k + 1}];"
            graph = norm + chain + f"[v{len(pngs)}]trim=duration={seg_len:.3f}[out]"
            run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-tune", "stillimage",
                 "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)])
            sig_file.write_text(sig)
        segments.append(seg)
        clock += seg_len
        prev_png = pngs[-1]
        print(f"  slide {n:02d}  {seg_len:6.2f}s  (t={clock / 60:5.2f} min)", flush=True)

    # one continuous WAV
    audio = np.concatenate(audio_parts)
    wav_path = WORK / "narration.wav"
    with wave.open(str(wav_path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())

    # subtitles: keep cues apart and on screen long enough to read
    srt, fixed = [], []
    for j, (a, b, text) in enumerate(cues):
        nxt = cues[j + 1][0] if j + 1 < len(cues) else clock
        b = min(max(b + 0.15, a + 1.0), nxt - 0.04)
        fixed.append((a, b, text))
    for j, (a, b, text) in enumerate(fixed, 1):
        srt.append(f"{j}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n")
    srt_path = HERE.parent / "UA_papers.srt"
    (WORK / "UA_papers.srt").write_text("\n".join(srt), encoding="utf-8")

    # chapters
    meta = [";FFMETADATA1", "title=Two CLiPS papers, explained", "artist=AI-DSM Programme"]
    for j, (start, name) in enumerate(chapters):
        end = chapters[j + 1][0] if j + 1 < len(chapters) else clock
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(start * 1000)}", f"END={int(end * 1000)}", f"title={name}"]
    (WORK / "chapters.txt").write_text("\n".join(meta) + "\n", encoding="utf-8")

    concat = WORK / "concat.txt"
    concat.write_text("".join(f"file '{s}'\n" for s in segments), encoding="utf-8")
    fade_at = clock - 1.0
    run(["ffmpeg", "-y", "-v", "error",
         "-f", "concat", "-safe", "0", "-i", str(concat),
         "-i", str(wav_path),
         "-i", str(WORK / "UA_papers.srt"),
         "-i", str(WORK / "chapters.txt"),
         "-map", "0:v", "-map", "1:a", "-map", "2:s", "-map_metadata", "3", "-map_chapters", "3",
         "-vf", f"fade=t=out:st={fade_at:.3f}:d=1", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
         "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=out:st={fade_at:.3f}:d=1",
         "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2",
         "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", "-metadata:s:a:0", "language=eng",
         "-movflags", "+faststart", "-t", f"{clock:.3f}", str(OUT)])
    print(f"wrote {OUT}  ({clock / 60:.2f} min, {len(fixed)} subtitle cues, {len(chapters)} chapters)")
    del srt_path


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    if ONLY in (None, "render"):
        render()
    if ONLY in (None, "tts"):
        asyncio.run(tts_all())
    if ONLY in (None, "video"):
        build_video()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
