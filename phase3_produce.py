#!/usr/bin/env python3
"""Phase 3 production entrypoint (vendored shared pipeline).

Each studio repo runs this file. It never publishes, never enables billing and
never sends a credential anywhere except the provider it belongs to.

  python phase3_produce.py --topic "AI agents" --out artifacts/production
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from shared.production import runner  # noqa: E402
from shared.production.providers.chain import ProviderChain  # noqa: E402
from shared.production.providers.gemini import GeminiProvider  # noqa: E402
from shared.production.providers.groq import GroqProvider  # noqa: E402
from shared.production.providers.internet_archive import InternetArchiveProvider  # noqa: E402
from shared.production.providers.pixabay import PixabayProvider  # noqa: E402
from shared.production.providers.wikimedia import WikimediaProvider  # noqa: E402
from shared.production.render import ensure_tools  # noqa: E402
from shared.production.synthetic import SyntheticLLM  # noqa: E402
from shared.production.usage import UsageLedger  # noqa: E402
from shared.production.jobclient import JobClient  # noqa: E402
from free_video import search_free_videos, download_video  # noqa: E402

STUDIO_BY_DIR = {
    "faceless-studio": "trendscope",
    "faceless-turkce-studio": "true-crime",
    "deep-history-studio": "deep-history",
}


def studio_name() -> str:
    forced = os.environ.get("OPSHUB_STUDIO", "").strip()
    if forced in runner.STUDIOS:
        return forced
    return STUDIO_BY_DIR.get(os.path.basename(HERE), "trendscope")


def build_llm(env: Dict[str, str], mode: str, topic: str) -> Any:
    if mode == "synthetic":
        return SyntheticLLM(topic)
    providers = []
    # Gemini is first so research can use Google Search grounding; Groq remains
    # the fast fallback for drafting when Gemini is rate-limited.
    if str(env.get("GEMINI_API_KEY", "")).strip():
        providers.append(GeminiProvider(env))
    if str(env.get("GROQ_API_KEY", "")).strip():
        providers.append(GroqProvider(env))
    if not providers:
        raise RuntimeError("live production requires GEMINI_API_KEY or GROQ_API_KEY; synthetic fallback is disabled")
    return ProviderChain(providers)


def main(argv: List[str]) -> int:
    studio = studio_name()
    parser = argparse.ArgumentParser(description=f"Phase 3 production: {studio}")
    parser.add_argument("--topic", default="")
    parser.add_argument("--out", default=os.path.join("artifacts", "production"))
    parser.add_argument("--mode", default="live", choices=["auto", "synthetic", "live"])
    parser.add_argument("--language", default=os.environ.get("OPSHUB_LANGUAGE", ""))
    parser.add_argument("--format", default="", choices=["", "short", "documentary"])
    parser.add_argument("--short-seconds", type=float,
                        default=float(os.environ.get("SHORT_SECONDS", "42")))
    parser.add_argument("--short-fps", type=int,
                        default=int(os.environ.get("SHORT_FPS", "30")))
    parser.add_argument("--landscape-seconds", type=float,
                        default=float(os.environ.get("LANDSCAPE_SECONDS", "480")))
    parser.add_argument("--landscape-fps", type=int,
                        default=int(os.environ.get("LANDSCAPE_FPS", "24")))
    parser.add_argument("--no-tts", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    ensure_tools()
    env = dict(os.environ)
    outdir = os.path.abspath(args.out)
    os.makedirs(outdir, exist_ok=True)
    ledger = UsageLedger(os.path.join(outdir, "usage.json"))

    # Synthetic test runs never touch the network. Real runs try Pixabay (when
    # keyed), then Wikimedia Commons, then the Internet Archive, then a visibly
    # labelled synthetic card.
    asset_sources: List[Any] = []
    if args.mode != "synthetic":
        pixabay = PixabayProvider(env, cache_path=os.path.join(outdir, "pixabay-cache.json"),
                                  ledger=ledger)
        if pixabay.configured():
            asset_sources.append(pixabay)
        asset_sources.extend([WikimediaProvider(env), InternetArchiveProvider(env)])

    ctx: Dict[str, Any] = {
        "llm": build_llm(env, args.mode, args.topic),
        "ledger": ledger,
        "asset_sources": asset_sources,
        "outdir": outdir,
        "allow_tts": not args.no_tts,
        "ken_burns": True,
        "short_seconds": args.short_seconds,
        "short_fps": args.short_fps,
        "landscape_seconds": args.landscape_seconds,
        "landscape_fps": args.landscape_fps,
        "production_mode": "test" if args.mode == "synthetic" else "live",
        "require_real_tts": args.mode != "synthetic",
        "require_durable_storage": args.mode != "synthetic",
        "require_grounded_research": args.mode != "synthetic",
        "require_assets": args.mode != "synthetic" and studio != "deep-history",
        "visual_engine": "stickman" if studio == "deep-history" else "licensed-stock",
        "video_broll": args.mode != "synthetic" and studio == "trendscope",
        "free_video_search": search_free_videos,
        "free_video_download": download_video,
        "video_cache_dir": os.path.join(outdir, "free-video-cache"),
        "voice": env.get("TTS_VOICE", "en-US-GuyNeural"),
        "voice_tr": env.get("TTS_VOICE_TR", "tr-TR-AhmetNeural"),
    }

    language = args.language or {"trendscope": "en", "true-crime": "tr", "deep-history": "en"}[studio]
    job_id = os.environ.get("OPSHUB_JOB_ID") or None
    client = JobClient(env.get("HUB_URL") or env.get("OPSHUB_URL", ""),
                       env.get("HUB_WEBHOOK_SECRET", ""))

    def progress(event: Dict[str, Any]) -> None:
        if not job_id or not client.configured():
            return
        try:
            client.update(job_id, status="running", stage=event["stage"],
                          progress=event["progress"], detail=event.get("detail", ""))
        except Exception as exc:  # telemetry failure must not abort rendering
            print(f"[opshub] progress update unavailable: {type(exc).__name__}", file=sys.stderr)

    chosen_format = args.format or ("documentary" if studio == "deep-history" else "short")
    summary = runner.run_all(
        ctx, topic=args.topic, studios_to_run=[studio], dedupe=True,
        job_id=job_id, language=language, format=chosen_format,
        requested_by=env.get("OPSHUB_REQUESTED_BY", "opshub-dashboard"),
        on_progress=progress,
    )
    print(json.dumps(summary, indent=1, default=str) if args.json
          else f"{studio}: {summary['statuses']}")
    return 1 if summary["failed_or_cancelled"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
