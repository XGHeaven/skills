#!/usr/bin/env python3
"""Synthesize speech with Qwen Token Plan and save the audio locally."""

import argparse
import json
import os
import shutil
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_URL = "https://token-plan.maas.qianwenaiapi.com"
MODEL = "qwen-audio-3.0-tts-plus"
SAMPLE_RATES = (8000, 12000, 16000, 22050, 24000, 44100, 48000)


def parse_args():
    cli = argparse.ArgumentParser(
        description="Synthesize speech with Qwen Token Plan.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  QWEN_TOKEN_PLAN_API_KEY   Required Token Plan API key (sk-sp- prefix).\n"
            f"  QWEN_TOKEN_PLAN_BASE_URL  Optional trusted HTTPS endpoint (default: {BASE_URL})."
        ),
    )
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--text-file", type=Path, help="UTF-8 text file")
    cli.add_argument("--model", default=MODEL)
    cli.add_argument("--voice", default="longanhuan_v3.6")
    cli.add_argument("--format", choices=("mp3", "wav", "pcm", "opus"), default="mp3")
    cli.add_argument("--sample-rate", type=int, choices=SAMPLE_RATES)
    cli.add_argument("--rate", type=float, default=1.0, help="Speech speed from 0.5 to 2.0")
    cli.add_argument("--output", type=Path)
    cli.add_argument("--timeout", type=int, default=300)
    args = cli.parse_args()
    if args.sample_rate is None:
        args.sample_rate = 24000 if args.format == "opus" else 22050
    if args.format == "opus" and args.sample_rate in (22050, 44100):
        cli.error("Opus supports 8000, 12000, 16000, 24000 or 48000 Hz.")
    if not 0.5 <= args.rate <= 2.0:
        cli.error("--rate must be between 0.5 and 2.0.")
    if args.timeout <= 0:
        cli.error("--timeout must be positive.")
    if args.text_file:
        args.text = args.text_file.expanduser().read_text(encoding="utf-8-sig")
    if not args.text.strip() or not args.voice.strip() or not args.model.strip():
        cli.error("Text, voice and model must be non-empty.")
    if args.output is None:
        args.output = Path(f"speech_{datetime.now():%Y%m%d_%H%M%S_%f}.{args.format}")
    args.output = args.output.expanduser()
    if args.output.suffix.lower() != f".{args.format}":
        cli.error("The output extension must match --format.")
    if args.output.exists():
        cli.error(f"Output already exists: {args.output}")
    return args


def synthesize(args, key):
    base = os.environ.get("QWEN_TOKEN_PLAN_BASE_URL", BASE_URL).rstrip("/")
    payload = {
        "model": args.model,
        "input": {
            "text": args.text,
            "voice": args.voice,
            "format": args.format,
            "sample_rate": args.sample_rate,
            "rate": args.rate,
        },
    }
    request = urllib.request.Request(
        f"{base}/api/v1/services/audio/tts/SpeechSynthesizer",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Speech synthesis failed: HTTP {error.code}") from None
    if not isinstance(result, dict):
        raise SystemExit("Unexpected speech synthesis response.")
    if result.get("code"):
        raise SystemExit(f"Speech synthesis failed: {result['code']}")
    try:
        url = result["output"]["audio"]["url"]
    except (KeyError, TypeError):
        raise SystemExit("Response has no audio URL.") from None
    if not isinstance(url, str) or urllib.parse.urlsplit(url).scheme not in ("https", "http"):
        raise SystemExit("Invalid audio URL.")
    return url


def download(url, destination, timeout):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        partial = Path(directory) / "audio.part"
        with urllib.request.urlopen(url, timeout=timeout) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        if not partial.stat().st_size:
            raise SystemExit("Downloaded audio is empty.")
        # Publish only completed downloads, without overwriting a concurrent result.
        os.link(partial, destination)


def main():
    args = parse_args()
    key = os.environ.get("QWEN_TOKEN_PLAN_API_KEY")
    if not key:
        raise SystemExit("Set QWEN_TOKEN_PLAN_API_KEY before running this script.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    url = synthesize(args, key)
    try:
        download(url, args.output, args.timeout)
    except OSError as error:
        raise SystemExit(f"Audio download failed: {error}") from None
    print(json.dumps({"model": args.model, "voice": args.voice, "audio": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from None
