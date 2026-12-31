#!/usr/bin/env python3
"""Generate or edit an image with Qwen Token Plan and download the PNG files."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://token-plan.maas.qianwenaiapi.com"
DEFAULT_MODEL = "qwen-image-3.0-pro"
EDIT_MODEL = "qwen-image-3.5"
MODELS = (
    DEFAULT_MODEL,
    EDIT_MODEL,
    "qwen-image-2.0-pro",
    "qwen-image-2.0",
    "wan2.7-image",
    "wan2.7-image-pro",
)
IMAGE_EXT = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
IMAGE_LIMIT = 10 * 1024 * 1024
MIN_PIXELS = 512 * 512
MAX_PIXELS = 2048 * 2048


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def fail(message: str) -> None:
    raise SystemExit(message)


def api_key() -> str:
    key = os.environ.get("QWEN_TOKEN_PLAN_API_KEY")
    if not key:
        fail("Token Plan API Key not found. Set QWEN_TOKEN_PLAN_API_KEY.")
    return key


def base_url() -> str:
    return os.environ.get("QWEN_TOKEN_PLAN_BASE_URL", BASE_URL).rstrip("/")


def parse_size(value: str) -> str:
    width_text, sep, height_text = value.partition("*")
    if not sep or not width_text.isdigit() or not height_text.isdigit():
        fail("size must look like 1024*1024.")
    width, height = int(width_text), int(height_text)
    if width < 1 or height < 1:
        fail("size must look like 1024*1024.")
    pixels = width * height
    if not MIN_PIXELS <= pixels <= MAX_PIXELS:
        fail("total pixels must be between 512*512 and 2048*2048.")
    if max(width, height) / min(width, height) > 8:
        fail("aspect ratio must be between 1:8 and 8:1.")
    return f"{width}*{height}"


def is_remote(source: str) -> bool:
    return source.startswith(("https://", "http://", "data:"))


def check_local(source: str) -> None:
    path = Path(source).expanduser()
    if not path.is_file():
        fail(f"File not found: {source}")
    if path.suffix.lower() not in IMAGE_EXT:
        fail(f"{path.name} is not a supported image file.")
    if path.stat().st_size > IMAGE_LIMIT:
        fail(f"{path.name} exceeds the 10MB limit.")


def image_url(source: str) -> str:
    if is_remote(source):
        return source
    path = Path(source).expanduser()
    mime = IMAGE_EXT[path.suffix.lower()]
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    log(f"读取本地文件：{path}")
    return f"data:{mime};base64,{encoded}"


def request_json(url: str, api: str, payload: dict, timeout: int) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Authorization": f"Bearer {api}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as error:
        fail(f"Request failed: {error.reason}")


def parse_api_body(status: int, body: str) -> dict:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        fail(f"{status}: {body[:1000]}")
    if status != 200:
        code = data.get("code", status)
        message = data.get("message", body[:1000])
        fail(f"{code}: {message}")
    return data


def output_paths(requested: str, count: int) -> list[Path]:
    if count == 1:
        path = Path(requested).expanduser() if requested else Path(f"qwen_image_{time.strftime('%Y%m%d_%H%M%S')}.png")
        return [path]
    stamp = time.strftime("%Y%m%d_%H%M%S")
    if requested:
        base = Path(requested).expanduser()
        stem, suffix = base.stem, base.suffix or ".png"
        parent = base.parent
    else:
        stem, suffix, parent = f"qwen_image_{stamp}", ".png", Path(".")
    return [parent / f"{stem}-{index}{suffix}" for index in range(1, count + 1)]


def write_image(source: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        if source.startswith("data:"):
            _, _, encoded = source.partition(",")
            temporary.write_bytes(base64.b64decode(encoded))
        else:
            with urllib.request.urlopen(source, timeout=180) as response, temporary.open("wb") as handle:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    log(f"已下载：{destination}")


def collect_images(data: dict) -> list[str]:
    images: list[str] = []
    for choice in data.get("output", {}).get("choices", []):
        for item in choice.get("message", {}).get("content", []):
            image = item.get("image")
            if image:
                images.append(image)
    if not images:
        fail("Response has no image.")
    return images


def build_payload(args: argparse.Namespace, images: list[str]) -> dict:
    content = [{"image": image} for image in images]
    content.append({"text": args.prompt})
    parameters: dict = {"n": args.n, "prompt_extend": args.prompt_extend, "watermark": args.watermark}
    if args.size:
        parameters["size"] = args.size
    if args.negative_prompt:
        parameters["negative_prompt"] = args.negative_prompt
    if args.force_rgba:
        parameters["force_rgba"] = True
    if args.consistent_edit:
        parameters["consistent_edit"] = True
    if args.seed is not None:
        parameters["seed"] = args.seed
    return {
        "model": args.model,
        "input": {"messages": [{"role": "user", "content": content}]},
        "parameters": parameters,
    }


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Generate or edit an image with Qwen Token Plan.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  QWEN_TOKEN_PLAN_API_KEY   Required Token Plan API key (sk-sp- prefix).\n"
            f"  QWEN_TOKEN_PLAN_BASE_URL  Optional trusted HTTPS endpoint (default: {BASE_URL})."
        ),
    )
    cli.add_argument("--prompt", required=True)
    cli.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL, help=f"Default: {DEFAULT_MODEL}")
    cli.add_argument("--size", default="")
    cli.add_argument("--image", action="append", default=[], help="Repeat for reference images (up to 10 for 3.5, otherwise 3)")
    cli.add_argument("--n", type=int, default=1)
    cli.add_argument("--negative-prompt", default="", help="Not supported by qwen-image-3.5")
    edit = cli.add_mutually_exclusive_group()
    edit.add_argument("--force-rgba", action="store_true", help="Request transparent PNG output (3.5 only)")
    edit.add_argument("--consistent-edit", action="store_true", help="Continue editing a previous RGB result passed via --image (3.5 only)")
    cli.add_argument("--prompt-extend", action=argparse.BooleanOptionalAction, default=True)
    cli.add_argument("--watermark", action="store_true")
    cli.add_argument("--seed", type=int)
    cli.add_argument("--output", default="")
    cli.add_argument("--timeout", type=int, default=300)
    return cli


def main() -> None:
    cli = parser()
    args = cli.parse_args()
    if args.model == EDIT_MODEL:
        if args.negative_prompt:
            cli.error(f"{EDIT_MODEL} does not support --negative-prompt.")
        if args.consistent_edit and not args.image:
            cli.error("--consistent-edit requires a previous RGB result via --image.")
    elif args.force_rgba or args.consistent_edit:
        cli.error(f"--force-rgba and --consistent-edit require --model {EDIT_MODEL}.")
    if not args.prompt.strip():
        fail("Provide --prompt.")
    if len(args.negative_prompt) > 500:
        fail("negative prompt must be at most 500 characters.")
    if not 1 <= args.n <= 6:
        fail("n must be an integer from 1 to 6.")
    if args.seed is not None and not 0 <= args.seed <= 2147483647:
        fail("seed must be an integer from 0 to 2147483647.")
    max_images = 10 if args.model == EDIT_MODEL else 3
    if len(args.image) > max_images:
        fail(f"{args.model} accepts at most {max_images} input images.")
    if args.size:
        args.size = parse_size(args.size)
    elif not args.image and args.model != EDIT_MODEL:
        args.size = "1024*1024"
    for source in args.image:
        if not is_remote(source):
            check_local(source)

    payload = build_payload(args, [image_url(source) for source in args.image])
    status, body = request_json(
        f"{base_url()}/api/v1/services/aigc/multimodal-generation/generation",
        api_key(),
        payload,
        args.timeout,
    )
    images = collect_images(parse_api_body(status, body))
    destinations = output_paths(args.output, len(images))
    saved: list[str] = []
    for source, destination in zip(images, destinations):
        try:
            write_image(source, destination)
        except Exception as error:
            fail(f"Download failed: {error}")
        saved.append(str(destination))
    print(json.dumps({"model": args.model, "images": saved}, ensure_ascii=False))


if __name__ == "__main__":
    main()
