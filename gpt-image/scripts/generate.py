#!/usr/bin/env python3
"""GPT image relay client; status/models are read-only, generate is billed."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid


class Failure(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def setting(name, default=""):
    value = os.environ.get(name)
    if value is None and os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                value, _ = winreg.QueryValueEx(key, name)
        except OSError:
            pass
    return str(value).strip() if value is not None else default


def clean(text, secret=""):
    text = str(text)
    if secret:
        text = text.replace(secret, "[REDACTED]")
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", text)
    text = re.sub(r"[A-Za-z0-9+/=]{256,}", "[LONG_DATA_REDACTED]", text)
    return text[:1500]


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def root_url():
    url = setting("GPT_IMAGE_BASE_URL").rstrip("/")
    if not url:
        raise Failure("configuration", "GPT_IMAGE_BASE_URL is not configured in the local environment.")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username
            or parts.password or parts.query or parts.fragment or parts.path):
        raise Failure("configuration", "GPT_IMAGE_BASE_URL must be an HTTPS site root without /v1, credentials, query or fragment.")
    return url


def api_key():
    key = setting("GPT_IMAGE_API_KEY")
    if not key:
        raise Failure("configuration", "GPT_IMAGE_API_KEY is not configured in the local environment.")
    return key


def request_json(url, key, timeout, body=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = Request(url, data=data, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
        "Accept": "application/json", "User-Agent": "gpt-image-skill/1.0",
    })
    try:
        with build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            raw = response.read()
    except HTTPError as exc:
        detail = clean(exc.read(4096).decode("utf-8", errors="replace"), key)
        raise Failure("http_error", f"HTTP {exc.code}: {detail}. No automatic retry.") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise Failure("network_error", clean(f"Request failed: {exc}. If generating, completion/billing is unknown. No automatic retry.", key)) from None
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        raise Failure("invalid_response", "The server did not return JSON. No automatic retry.") from None
    if not isinstance(value, dict):
        raise Failure("invalid_response", "The JSON response is not an object. No automatic retry.")
    if value.get("error"):
        raise Failure("api_error", clean(json.dumps(value["error"], ensure_ascii=False), key))
    return value


def output_dir(value=None):
    return Path(value or str(Path.home() / "Desktop" / "gpt-images")).expanduser().resolve()


def read_prompt(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        prompt = stream.read()
    if not prompt.strip():
        raise Failure("input", "Prompt file is empty.")
    return prompt


def image_bytes(item):
    try:
        encoded = "".join(item["b64_json"].split())
        blob = base64.b64decode(encoded, validate=True)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Failure("image_data", "The returned image contains invalid Base64 data.") from None
    if blob.startswith(b"\x89PNG\r\n\x1a\n"):
        mime, ext = "image/png", ".png"
    elif blob.startswith(b"\xff\xd8\xff"):
        mime, ext = "image/jpeg", ".jpg"
    elif blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        mime, ext = "image/webp", ".webp"
    else:
        raise Failure("image_data", "Unsupported image signature.")
    if item.get("mime_type") and item["mime_type"] != mime:
        raise Failure("image_data", "Image signature does not match MIME type.")
    return blob, ext, mime


def save_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


def generate(args):
    model = args.model or "gpt-image-2"
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", model):
        raise Failure("input", "Invalid model ID.")
    if args.count < 1 or args.timeout <= 0:
        raise Failure("input", "Count and timeout must be positive.")
    prompt = read_prompt(args.prompt_file)
    body = {"model": model, "prompt": prompt, "n": 1, "size": args.size}
    endpoint = root_url() + "/v1/images/generations"
    destination = output_dir(args.out_dir)
    if args.dry_run:
        emit({"dry_run": True, "endpoint": endpoint, "model": model,
              "requested_images": args.count, "output_dir": str(destination), "body": body})
        return 0
    key = api_key()
    # Check the output directory before the first paid request.
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:10]
    record_path = destination / f"gpt-{stamp}.json"
    record = {"status": "running", "created_at": datetime.now(timezone.utc).isoformat(),
              "endpoint": endpoint, "model": model, "prompt": prompt,
              "requested_images": args.count, "size": args.size, "images": [], "responses": []}
    # Exclusive creation prevents overwrite and verifies write access.
    save_json(record_path, record)
    started = time.monotonic()
    failure = None
    try:
        for request_index in range(1, args.count + 1):
            result = request_json(endpoint, key, args.timeout, body)
            summary = {"request_index": request_index, "model": result.get("model"),
                       "usage": result.get("usage")}
            record["responses"].append(summary)
            items = result.get("data")
            if not isinstance(items, list) or not items:
                raise Failure("no_image", "No image data array returned. No automatic retry.")
            for item in items:
                if not isinstance(item, dict) or not item.get("b64_json"):
                    raise Failure("no_inline_image", "Expected b64_json image data. URL-only responses are not downloaded; no automatic retry.")
                blob, ext, mime = image_bytes(item)
                path = destination / f"gpt-{stamp}-{len(record['images']) + 1}{ext}"
                with path.open("xb") as stream:
                    stream.write(blob)
                record["images"].append({"path": str(path), "mime": mime, "bytes": len(blob),
                                         "reported_size": item.get("size"),
                                         "revised_prompt": clean(item.get("revised_prompt", ""), key)})
            if len(record["images"]) >= args.count:
                break
    except KeyboardInterrupt:
        failure = Failure("interrupted", "Interrupted; the last request may still complete at the server. No automatic retry.")
    except Failure as exc:
        failure = exc
    except Exception as exc:
        failure = Failure("processing_error", clean(f"Could not process/save the result: {exc}. No automatic retry.", key))
    record["seconds"] = round(time.monotonic() - started, 2)
    record["status"] = "error" if failure else "ok"
    if failure:
        record["error"] = {"code": failure.code, "message": clean(failure, key)}
    try:
        with record_path.open("w", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
    except OSError as exc:
        failure = Failure("metadata_write", clean(f"Could not update the metadata file: {exc}", key))
        record["status"] = "error"
        record["error"] = {"code": failure.code, "message": str(failure)}
    # Preserve images and partial outcomes even when a later request failed.
    emit({"status": record["status"], "model": model, "seconds": record["seconds"],
          "requested_images": args.count, "saved_images": len(record["images"]),
          "images": record["images"], "metadata_path": str(record_path),
          "error": record.get("error"), "automatic_retry": False})
    return 1 if failure else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Show local configuration without exposing the key.")
    commands.add_parser("models", help="Read the models visible to this API key; no generation.")
    gen = commands.add_parser("generate", help="Generate only after the user submits menu choices.")
    gen.add_argument("--prompt-file", required=True)
    gen.add_argument("--model")
    gen.add_argument("--size", choices=["1024x1024"], default="1024x1024")
    gen.add_argument("--count", type=int, default=1)
    gen.add_argument("--out-dir")
    gen.add_argument("--timeout", type=float, default=300)
    gen.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "status":
            emit({"base_url": root_url(), "api_key_configured": bool(setting("GPT_IMAGE_API_KEY")),
                  "default_model": "gpt-image-2",
                  "default_output_dir": str(output_dir()),
                  "supported_options": {"size": ["1024x1024"], "quality": ["API default"]}})
            return 0
        if args.command == "models":
            result = request_json(root_url() + "/v1/models", api_key(), 30)
            if not isinstance(result.get("data"), list):
                raise Failure("invalid_response", "Expected a data array in the model list.")
            models = [item["id"] for item in result["data"] if isinstance(item, dict) and isinstance(item.get("id"), str)]
            emit({"models": models, "image_candidates": [m for m in models if re.search(r"gpt.*image|image.*gpt", m, re.I)],
                  "note": "Listed models are visible to this key; generation capabilities are not verified by this query."})
            return 0
        return generate(args)
    except Failure as exc:
        emit({"status": "error", "code": exc.code, "message": clean(exc), "automatic_retry": False})
    except (OSError, ValueError) as exc:
        emit({"status": "error", "code": "local_error", "message": clean(exc), "automatic_retry": False})
    return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
