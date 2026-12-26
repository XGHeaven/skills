#!/usr/bin/env python3
"""Submit a Qwen Token Plan HappyWan video task, poll, and download the video."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.client import HTTPException
from pathlib import Path

# https://platform.qianwenai.com/docs/token-plan/best-practices/video-generation
BASE_URL = "https://token-plan.maas.qianwenaiapi.com"
API_ORIGINS = {
    BASE_URL,
    "https://token-plan.cn-beijing.maas.aliyuncs.com",
    "https://token-plan.maas.qwencloudapi.com",
    "https://token-plan.ap-southeast-1.maas.aliyuncs.com",
}
# https://platform.qianwenai.com/docs/api-reference/more/upload-file-get-temporary-url
OSS_HOST = re.compile(r"dashscope-(file|result)-[a-z0-9-]+\.oss-[a-z0-9-]+\.aliyuncs\.com")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward credentials or uploads to a different destination.
        return None


HTTP = urllib.request.build_opener(NoRedirect)
TASKS = ("auto", "reference", "edit", "extend")
MODELS = ("happywan", "happywan-prime")
RESOLUTIONS = ("480P", "720P", "1080P")
RATIOS = ("adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16")
FRAME_TYPES = {"first_frame", "last_frame"}
REFERENCE_TYPES = {"reference_image", "reference_video", "reference_audio"}
MEDIA_TYPES = FRAME_TYPES | REFERENCE_TYPES
IMAGE_EXT = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
AUDIO_EXT = {".wav": "audio/wav", ".mp3": "audio/mpeg"}
VIDEO_EXT = {".mp4": "video/mp4", ".mov": "video/quicktime"}
EMBED_LIMIT = 8 * 1024 * 1024
IMAGE_LIMIT = 30 * 1024 * 1024
VIDEO_LIMIT = 200 * 1024 * 1024
AUDIO_LIMIT = 15 * 1024 * 1024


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
    origin = os.environ.get("QWEN_TOKEN_PLAN_BASE_URL", BASE_URL).rstrip("/")
    if origin not in API_ORIGINS:
        fail("QWEN_TOKEN_PLAN_BASE_URL must be an approved Token Plan HTTPS origin.")
    return origin


def check_storage_url(url: str, kind: str) -> None:
    if not isinstance(url, str) or not url.startswith("https://") or any(c.isspace() for c in url):
        fail("Expected an HTTPS storage URL.")
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        fail("Invalid storage URL.")
    match = OSS_HOST.fullmatch(parsed.netloc)
    if not match or match.group(1) != kind:
        fail("Unapproved storage host.")
    if kind == "file" and (parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        fail("Expected an upload origin without a path or query.")


def parse_media(values: list[str]) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for value in values:
        media_type, sep, source = value.partition("=")
        if not sep or media_type not in MEDIA_TYPES or not source:
            fail(
                "Invalid --media. Use type=path-or-url. "
                f"type is one of: {', '.join(sorted(MEDIA_TYPES))}."
            )
        items.append((media_type, source))
    return items


def validate(args: argparse.Namespace, media: list[tuple[str, str]]) -> None:
    if args.model not in MODELS:
        fail(f"model must be {' or '.join(MODELS)}.")
    if args.resolution not in RESOLUTIONS:
        fail("resolution must be 480P, 720P, or 1080P.")
    if args.ratio not in RATIOS:
        fail(f"ratio must be one of: {', '.join(RATIOS)}.")
    if args.duration != -1 and not 2 <= args.duration <= 45:
        fail("duration must be -1 or an integer from 2 to 45.")
    if args.task not in TASKS:
        fail(f"task must be one of: {', '.join(TASKS)}.")

    types = [item[0] for item in media]
    if FRAME_TYPES.intersection(types) and REFERENCE_TYPES.intersection(types):
        fail("first_frame and last_frame cannot be combined with reference_image, reference_video, or reference_audio.")
    if types.count("first_frame") > 1 or types.count("last_frame") > 1:
        fail("first_frame and last_frame each accept one file.")
    if types.count("reference_image") > 50:
        fail("reference_image accepts at most 50 files.")
    if types.count("reference_video") > 10:
        fail("reference_video accepts at most 10 files.")
    if types.count("reference_audio") > 10:
        fail("reference_audio accepts at most 10 files.")

    if args.task == "auto":
        if any(item in REFERENCE_TYPES for item in types):
            fail("Text and frame tasks use --task auto. Reference media needs --task reference, edit, or extend.")
    elif args.task == "reference":
        if not media or any(item in FRAME_TYPES for item in types):
            fail("Reference tasks only accept reference_image, reference_video, and reference_audio.")
    elif args.task == "edit":
        if "reference_video" not in types or any(item in FRAME_TYPES for item in types):
            fail("Video edit needs at least one reference_video, plus optional reference images or audio.")
        if args.ratio != "adaptive" or args.duration != -1:
            fail("Video edit requires --ratio adaptive and --duration -1.")
    elif args.task == "extend":
        if not types or any(item != "reference_video" for item in types):
            fail("Video extend only accepts reference_video.")
        if args.ratio != "adaptive":
            fail("Video extend requires --ratio adaptive.")

    if not args.prompt and not media:
        fail("Provide --prompt, --media, or both.")
    if args.task in {"edit", "extend"} and not args.prompt:
        fail("Video edit and extend need --prompt to describe the change.")
    if args.prompt and len(args.prompt) > 25000:
        fail("prompt is longer than 25000 characters.")


def is_remote(source: str) -> bool:
    return source.startswith(("https://", "http://", "oss://", "data:"))


def media_kind(media_type: str, path: Path) -> str:
    ext = path.suffix.lower()
    expected = {
        "reference_video": ("video", VIDEO_EXT),
        "reference_audio": ("audio", AUDIO_EXT),
        "first_frame": ("image", IMAGE_EXT),
        "last_frame": ("image", IMAGE_EXT),
        "reference_image": ("image", IMAGE_EXT),
    }[media_type]
    kind, extensions = expected
    if ext not in extensions:
        fail(f"{path.name} is not a supported {kind} file for {media_type}.")
    return kind


def mime_for(path: Path, kind: str) -> str:
    ext = path.suffix.lower()
    table = {"image": IMAGE_EXT, "audio": AUDIO_EXT, "video": VIDEO_EXT}[kind]
    if ext in table:
        return table[ext]
    guessed, _ = mimetypes.guess_type(path.name)
    if guessed:
        return guessed
    fail(f"Unsupported file type: {path.name}")


def check_local(media_type: str, source: str) -> None:
    path = Path(source).expanduser()
    if not path.is_file():
        fail(f"File not found: {source}")
    kind = media_kind(media_type, path)
    limit = {"image": IMAGE_LIMIT, "audio": AUDIO_LIMIT, "video": VIDEO_LIMIT}[kind]
    if path.stat().st_size > limit:
        fail(f"{path.name} exceeds the {limit // (1024 * 1024)}MB limit for {kind}.")


def resolve_local(api: str, model: str, media_type: str, source: str) -> str:
    path = Path(source).expanduser()
    size = path.stat().st_size
    kind = media_kind(media_type, path)
    if kind == "video" or size > EMBED_LIMIT:
        log(f"上传本地文件：{path}")
        return upload_file(api, model, path)
    mime = mime_for(path, kind)
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    log(f"读取本地文件：{path}")
    return f"data:{mime};base64,{encoded}"


def upload_file(api: str, model: str, path: Path) -> str:
    policy = get_upload_policy(api, model)
    filename = f"{int(time.time())}-{uuid.uuid4().hex[:8]}{path.suffix.lower()}"
    key = f"{policy['upload_dir'].strip('/')}/{filename}"
    fields = [
        ("OSSAccessKeyId", policy_value(policy["oss_access_key_id"])),
        ("Signature", policy_value(policy["signature"])),
        ("policy", policy_value(policy["policy"])),
        ("x-oss-object-acl", policy_value(policy["x_oss_object_acl"])),
        ("x-oss-forbid-overwrite", policy_value(policy["x_oss_forbid_overwrite"])),
        ("key", key),
        ("success_action_status", "200"),
    ]
    status, _ = post_multipart(policy["upload_host"], fields, filename, path.read_bytes())
    if status != 200:
        fail(f"Upload failed (HTTP {status}).")
    return f"oss://{key}"


def policy_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def get_upload_policy(api: str, model: str) -> dict:
    query = urllib.parse.urlencode({"action": "getPolicy", "model": model})
    status, body = request_json(
        "GET",
        f"{base_url()}/api/v1/uploads?{query}",
        api,
        extra_headers={"Content-Type": "application/json"},
        timeout=60,
    )
    if status == 404:
        fail("Upload policy unavailable (HTTP 404). Use a supported media URL instead.")
    payload = parse_api_body(status, body)
    data = payload.get("data", payload)
    required = (
        "upload_dir",
        "upload_host",
        "oss_access_key_id",
        "signature",
        "policy",
        "x_oss_object_acl",
        "x_oss_forbid_overwrite",
    )
    missing = [name for name in required if name not in data]
    if missing:
        fail("Upload policy response is missing required fields.")
    check_storage_url(data["upload_host"], "file")
    return data


def post_multipart(url: str, fields: list[tuple[str, str]], filename: str, content: bytes) -> tuple[int, str]:
    boundary = f"----happywan{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields:
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
        )
    chunks.append(
        (
            f"--{boundary}\r\n"
            f"Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
    )
    chunks.append(content)
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(chunks)
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    return read_response(request, timeout=300)


def request_json(
    method: str,
    url: str,
    api: str,
    payload: dict | None = None,
    extra_headers: dict | None = None,
    timeout: int = 60,
) -> tuple[int, str]:
    headers = {"Authorization": f"Bearer {api}"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    return read_response(request, timeout)


def read_response(request: urllib.request.Request, timeout: int) -> tuple[int, str]:
    try:
        with HTTP.open(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")
    except (OSError, HTTPException, ValueError):
        fail("Request failed. Check the network and retry only if the task was not submitted.")


def build_payload(args: argparse.Namespace, media: list[dict]) -> dict:
    body_input: dict = {}
    if args.prompt:
        body_input["prompt"] = args.prompt
    if media:
        body_input["media"] = media
    parameters = {
        "reference_task_type": args.task,
        "resolution": args.resolution,
        "ratio": args.ratio,
        "duration": args.duration,
        "audio": args.audio,
        "output_format": args.format,
    }
    if args.last_frame is not None:
        parameters["return_last_frame"] = True
    if args.watermark:
        parameters["watermark"] = True
    return {"model": args.model, "input": body_input, "parameters": parameters}


def submit(api: str, payload: dict, resolve_oss: bool) -> str:
    headers = {"X-DashScope-Async": "enable"}
    if resolve_oss:
        headers["X-DashScope-OssResourceResolve"] = "enable"
    status, body = request_json(
        "POST",
        f"{base_url()}/api/v1/services/aigc/video-generation/video-synthesis",
        api,
        payload,
        headers,
        timeout=60,
    )
    data = parse_api_body(status, body)
    task_id = data.get("output", {}).get("task_id")
    if not isinstance(task_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", task_id):
        fail("Submit response has no valid task_id.")
    log(f"任务已提交：{task_id}")
    return task_id


def parse_api_body(status: int, body: str) -> dict:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        fail(f"Invalid response (HTTP {status}).")
    if not isinstance(data, dict):
        fail("Expected a JSON object.")
    if status != 200:
        fail(f"Token Plan request failed (HTTP {status}).")
    return data


def poll(api: str, task_id: str, timeout: int, interval: int) -> dict:
    deadline = time.monotonic() + timeout
    url = f"{base_url()}/api/v1/tasks/{urllib.parse.quote(task_id)}"
    while True:
        status, body = request_json("GET", url, api, timeout=60)
        data = parse_api_body(status, body)
        output = data.get("output", {})
        task_status = output.get("task_status", "")
        if task_status not in ("PENDING", "RUNNING", "SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"):
            fail("Unrecognized task status.")
        log(f"任务状态：{task_status}")
        if task_status == "SUCCEEDED":
            return data
        if task_status in {"FAILED", "CANCELED", "UNKNOWN"}:
            fail(f"Task ended with status {task_status}.")
        if time.monotonic() >= deadline:
            fail(f"Timed out after {timeout}s. Query later with --query {task_id}")
        time.sleep(interval)


def download(url: str, destination: Path) -> None:
    check_storage_url(url, "result")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with HTTP.open(url, timeout=300) as response, temporary.open("wb") as handle:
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


def finish(data: dict, video_path: Path, last_frame: str | None) -> None:
    output = data["output"]
    video_url = output.get("video_url")
    if not video_url:
        fail("Succeeded without video_url.")
    try:
        download(video_url, video_path)
    except Exception:
        fail("Video download failed. Resume with --query and the same task ID.")

    frame_path = None
    frame_url = output.get("last_frame_url")
    if last_frame is not None and not frame_url:
        log("接口未返回尾帧")
    if last_frame is not None and frame_url:
        frame_path = Path(last_frame) if last_frame != "auto" else video_path.with_suffix(".jpg")
        try:
            download(frame_url, frame_path)
        except Exception:
            fail("Last frame download failed. Resume with --query and the same task ID.")

    print(
        json.dumps(
            {
                "task_id": output.get("task_id"),
                "status": "SUCCEEDED",
                "video": str(video_path),
                "last_frame": str(frame_path) if frame_path else None,
            },
            ensure_ascii=False,
        )
    )


def default_output(video_format: str) -> str:
    return f"happywan_{time.strftime('%Y%m%d_%H%M%S')}.{video_format}"


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Generate a video with Qwen Token Plan HappyWan.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  QWEN_TOKEN_PLAN_API_KEY   Required Token Plan API key (sk-sp- prefix).\n"
            f"  QWEN_TOKEN_PLAN_BASE_URL  Optional approved Token Plan origin (default: {BASE_URL})."
        ),
    )
    cli.add_argument("--prompt", default="")
    cli.add_argument("--model", default="happywan")
    cli.add_argument("--task", default="auto", choices=TASKS)
    cli.add_argument("--resolution", default="720P")
    cli.add_argument("--ratio", default="adaptive")
    cli.add_argument("--duration", type=int, default=None)
    cli.add_argument("--audio", action=argparse.BooleanOptionalAction, default=True)
    cli.add_argument("--format", choices=("mp4", "mov"), default="mp4")
    cli.add_argument("--media", action="append", default=[])
    cli.add_argument("--output", default="")
    cli.add_argument("--last-frame", nargs="?", const="auto", default=None)
    cli.add_argument("--watermark", action="store_true")
    cli.add_argument("--query")
    cli.add_argument("--timeout", type=int, default=1800)
    cli.add_argument("--interval", type=int, default=15)
    return cli


def main() -> None:
    args = parser().parse_args()
    if args.duration is None:
        args.duration = -1 if args.task in {"edit", "extend"} else 5
    output = Path(args.output or default_output(args.format)).expanduser()
    if args.query:
        finish(poll(api_key(), args.query, args.timeout, args.interval), output, args.last_frame)
        return

    media_args = parse_media(args.media)
    validate(args, media_args)
    for media_type, source in media_args:
        if not is_remote(source):
            check_local(media_type, source)
    api = api_key()
    resolved = []
    for media_type, source in media_args:
        url = source if is_remote(source) else resolve_local(api, args.model, media_type, source)
        resolved.append({"type": media_type, "url": url})
    payload = build_payload(args, resolved)
    task_id = submit(api, payload, any(item["url"].startswith("oss://") for item in resolved))
    finish(poll(api, task_id, args.timeout, args.interval), output, args.last_frame)


if __name__ == "__main__":
    main()
