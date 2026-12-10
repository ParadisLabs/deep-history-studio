#!/usr/bin/env python3
"""Deep History Studio — produce a real episode from a stored script.

The shortest real route from source material to a finished MP4:

    episodes/<slug>/script.json  →  narration (edge-tts)  →  keyframes
        →  per-beat segments (ffmpeg)  →  concat + captions + SRT  →  validated MP4

Nothing here is faked:
  * the script is the topic research/writing stage's own JSON, read from disk;
  * narration is a real TTS track, or — when TTS is unreachable — an explicitly
    labelled synthetic tone (the receipt records `mode` per beat, and the run
    reports which mode was used);
  * keyframes are drawn locally with Pillow (this studio's stick-figure identity),
    and are labelled as locally rendered, never as an AI-generated image;
  * the MP4 goes through shared.production.render.validate, so a bad resolution,
    a missing audio track or a wrong duration fails the run instead of shipping.

Usage
  python produce_episode.py --episode episodes/ep001-a-day-in-the-life-of-a-roman-legionary
  python produce_episode.py --episode <dir> --limit 3 --out artifacts/production
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from shared.production import narration as narration_mod  # noqa: E402
from shared.production import render  # noqa: E402

WIDTH, HEIGHT = 1080, 1920
FPS = 30
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    str(HERE.parent / ".tools" / "fonts" / "DejaVuSans-Bold.ttf"),
]

PAPER = {"bg": (238, 230, 214), "ink": (28, 26, 24), "accent": (176, 68, 42), "ground": (120, 104, 84)}


def font(size: int):
    from PIL import ImageFont

    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def wrap(draw, text: str, fnt, max_width: int) -> List[str]:
    words = str(text or "").split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_keyframe(path: str, beat: Dict[str, Any], index: int, chapter: str) -> str:
    """Draw one vertical keyframe: paper, horizon, stick figures, caption band.

    Deterministic from the beat index so a re-run reproduces the same frame.
    """
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER["bg"])
    d = ImageDraw.Draw(img)
    ink = PAPER["ink"]

    # paper grain: sparse deterministic dots (no randomness seeded outside index)
    for i in range(0, 2600):
        x = (i * 7919 + index * 104729) % WIDTH
        y = (i * 6271 + index * 15485863) % HEIGHT
        d.point((x, y), fill=(226, 218, 202))

    ground_y = int(HEIGHT * 0.62)
    d.line([(0, ground_y), (WIDTH, ground_y)], fill=PAPER["ground"], width=6)
    d.ellipse([WIDTH - 300, 220, WIDTH - 140, 380], outline=PAPER["accent"], width=7)  # sun

    # stick figures: count varies with the beat so scenes differ
    count = min(4, 1 + (index % 3))
    for n in range(count):
        cx = int(WIDTH * (0.28 + 0.16 * n))
        scale = 1.0 + 0.12 * ((index + n) % 3)
        head_r = int(34 * scale)
        body_top = ground_y - int(300 * scale)
        d.ellipse([cx - head_r, body_top - head_r * 2, cx + head_r, body_top], outline=ink, width=6)
        d.line([(cx, body_top), (cx, ground_y - int(120 * scale))], fill=ink, width=6)
        d.line([(cx, body_top + int(80 * scale)), (cx - int(70 * scale), body_top + int(170 * scale))], fill=ink, width=6)
        d.line([(cx, body_top + int(80 * scale)), (cx + int(70 * scale), body_top + int(170 * scale))], fill=ink, width=6)
        d.line([(cx, ground_y - int(120 * scale)), (cx - int(56 * scale), ground_y)], fill=ink, width=6)
        d.line([(cx, ground_y - int(120 * scale)), (cx + int(56 * scale), ground_y)], fill=ink, width=6)
        if index % 2 == 0:  # a spear/line accent on alternate beats
            d.line([(cx + int(96 * scale), ground_y), (cx + int(96 * scale), body_top - int(40 * scale))],
                   fill=PAPER["accent"], width=5)

    # text bands: chapter (small) + the beat caption (large)
    f_small, f_big, f_foot = font(38), font(64), font(28)
    y = 560
    for line in wrap(d, chapter.upper(), f_small, WIDTH - 160)[:2]:
        d.text((80, y), line, font=f_small, fill=(96, 88, 76))
        y += 52

    y = int(HEIGHT * 0.70)
    for line in wrap(d, beat.get("caption") or "", f_big, WIDTH - 160)[:4]:
        d.text((80, y), line, font=f_big, fill=ink)
        y += 78

    foot = "locally rendered keyframe · deep-history-studio"
    d.text((80, HEIGHT - 90), foot, font=f_foot, fill=(140, 130, 116))

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    img.save(path, format="PNG")
    return path


def load_beats(episode_dir: Path, limit: int | None) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    script_path = episode_dir / "script.json"
    if not script_path.is_file():
        raise SystemExit(f"no script.json in {episode_dir}")
    script = json.loads(script_path.read_text())
    beats: List[Dict[str, Any]] = []
    for chapter in script.get("chapters", []):
        for beat in chapter.get("beats", []):
            if not str(beat.get("narration") or "").strip():
                continue
            beats.append({
                "chapter": chapter.get("chapter_title") or "",
                "narration": str(beat.get("narration")).strip(),
                "caption": str(beat.get("caption") or beat.get("narration"))[:180],
                "image_prompt": str(beat.get("image_prompt") or ""),
            })
    if not beats:
        raise SystemExit("script.json has no narratable beats")
    if limit:
        beats = beats[:limit]
    return script, beats


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="Render a Deep History episode from its stored script.")
    ap.add_argument("--episode", required=True, help="episode directory containing script.json")
    ap.add_argument("--out", default=str(HERE / "artifacts" / "production"), help="output directory")
    ap.add_argument("--limit", type=int, default=0, help="render only the first N beats")
    ap.add_argument("--voice", default=os.environ.get("TTS_VOICE") or "en-US-GuyNeural")
    ap.add_argument("--ken-burns", action="store_true", help="enable slow zoom on keyframes")
    args = ap.parse_args(argv)

    episode_dir = Path(args.episode)
    if not episode_dir.is_absolute():
        episode_dir = (HERE / episode_dir).resolve()
    script, beats = load_beats(episode_dir, args.limit or None)
    # A stored script written for another studio (for example Turkish) must not
    # be rendered as a Deep History episode.
    from writer import language_errors
    problems = language_errors(script)
    if problems:
        raise SystemExit("language gate: " + "; ".join(problems))
    slug = episode_dir.name
    out_dir = Path(args.out) if os.path.isabs(args.out) else (HERE / args.out)
    work = out_dir / "work" / slug
    work.mkdir(parents=True, exist_ok=True)

    render.ensure_tools()
    print(f"[produce] ffmpeg = {render.ffmpeg_bin()}")
    print(f"[produce] episode = {slug} · beats = {len(beats)}")

    scenes: List[Dict[str, Any]] = []
    modes: Dict[str, int] = {}
    for i, beat in enumerate(beats, start=1):
        audio = str(work / f"narration_{i:03d}.mp3")
        voice = narration_mod.synthesize(beat["narration"], audio, voice=args.voice)
        modes[voice["mode"]] = modes.get(voice["mode"], 0) + 1
        seconds = float(voice.get("seconds") or 0) or narration_mod.probe_seconds(audio)
        if seconds <= 0.3:
            raise SystemExit(f"beat {i}: narration produced no usable audio")
        image = draw_keyframe(str(work / f"keyframe_{i:03d}.png"), beat, i, beat["chapter"])
        scenes.append({
            "image": image,
            "audio": audio,
            "seconds": round(seconds + 0.25, 3),
            "caption": beat["caption"],
            "narration": beat["narration"],
        })
        print(f"[produce] beat {i:03d} {voice['mode']:<14} {seconds:6.2f}s  {beat['caption'][:56]}")

    out_mp4 = str(out_dir / f"{slug}.mp4")
    report = render.render_episode(
        scenes, out_mp4,
        width=WIDTH, height=HEIGHT, fps=FPS,
        ken_burns=args.ken_burns,
        workdir=str(work / "segments"),
    )

    receipt = {
        "studio": "deep-history",
        "episode_slug": slug,
        "title": script.get("title"),
        "beats": len(beats),
        "narration_modes": modes,
        "video": out_mp4,
        "srt": report.get("srt_path"),
        "thumbnail": report.get("thumbnail"),
        "validation": report,
        "width": WIDTH,
        "height": HEIGHT,
        "fps": FPS,
        "size_bytes": os.path.getsize(out_mp4) if os.path.isfile(out_mp4) else 0,
        "sha256": render.sha256_file(out_mp4) if os.path.isfile(out_mp4) else None,
    }
    receipt_path = os.path.splitext(out_mp4)[0] + ".receipt.json"
    Path(receipt_path).write_text(json.dumps(receipt, indent=2, sort_keys=True))
    print(json.dumps({k: receipt[k] for k in ("episode_slug", "beats", "narration_modes",
                                              "validation", "size_bytes", "sha256")}, indent=2))
    print(f"[produce] wrote {out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
