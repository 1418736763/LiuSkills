#!/usr/bin/env python3
"""Build an occurrence-level manifest for local images referenced by Markdown."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import mimetypes
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlparse


ATX_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
SETEXT_RE = re.compile(r"^\s{0,3}(=+|-+)\s*$")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
REFERENCE_DEF_RE = re.compile(
    r"^\s{0,3}\[([^\]]+)\]:\s*(?:<([^>]+)>|(\S+))(?:\s+.*)?$"
)
HTML_IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
HTML_ATTR_RE = re.compile(
    r"\b(src|alt)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
    re.IGNORECASE,
)
WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
LIST_MARKER_RE = re.compile(r"^(\s*)((?:[-+*]|\d+[.)]))\s+")


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def strip_inline_markdown(value: str) -> str:
    value = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"[`*_~]", "", value)
    value = re.sub(r"^\s*(?:[-+*]|\d+[.)])\s+", "", value)
    return normalize_space(html.unescape(value))


def container_context(lines: list[str], masked: list[bool], line_index: int) -> dict[str, object]:
    """Infer the nearest enclosing Markdown list item for an image line."""
    line = lines[line_index]
    own_match = LIST_MARKER_RE.match(line)
    own_indent = len(line) - len(line.lstrip(" \t"))
    if own_match:
        return {
            "line_indent": own_indent,
            "list_marker": own_match.group(2),
            "list_item_line": line_index + 1,
            "list_item_text": strip_inline_markdown(line[own_match.end() :])[:180],
            "list_item_indent": len(own_match.group(1)),
        }

    if own_indent == 0:
        return {
            "line_indent": own_indent,
            "list_marker": None,
            "list_item_line": None,
            "list_item_text": "",
            "list_item_indent": None,
        }

    index = line_index - 1
    while index >= 0:
        if masked[index]:
            index -= 1
            continue
        previous = lines[index]
        if not previous.strip():
            index -= 1
            continue
        previous_indent = len(previous) - len(previous.lstrip(" \t"))
        match = LIST_MARKER_RE.match(previous)
        if match and previous_indent < own_indent:
            return {
                "line_indent": own_indent,
                "list_marker": match.group(2),
                "list_item_line": index + 1,
                "list_item_text": strip_inline_markdown(previous[match.end() :])[:180],
                "list_item_indent": previous_indent,
            }
        if previous_indent < own_indent and not match:
            break
        index -= 1

    return {
        "line_indent": own_indent,
        "list_marker": None,
        "list_item_line": None,
        "list_item_text": "",
        "list_item_indent": None,
    }


def unescape_markdown_path(value: str) -> str:
    return re.sub(r"\\([\\`*{}\[\]()#+\-.!_<> ])", r"\1", value)


def split_destination(payload: str) -> str:
    """Return the destination portion of `(destination optional-title)`."""
    payload = payload.strip()
    if not payload:
        return ""
    if payload.startswith("<"):
        end = payload.find(">", 1)
        return payload[1:end] if end >= 0 else payload[1:]

    escaped = False
    chars: list[str] = []
    for char in payload:
        if escaped:
            chars.extend(("\\", char))
            escaped = False
        elif char == "\\":
            escaped = True
        elif char.isspace():
            break
        else:
            chars.append(char)
    if escaped:
        chars.append("\\")
    return "".join(chars)


def find_closing(text: str, start: int, opener: str, closer: str) -> int:
    depth = 1
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
    return -1


def resolve_local_target(value: str, base_dir: Path) -> tuple[Path | None, str]:
    value = html.unescape(unescape_markdown_path(value.strip()))
    if not value or value.startswith(("#", "//")):
        return None, "non-local"

    if value.lower().startswith("file:"):
        parsed = urlparse(value)
        decoded = unquote(parsed.path)
        if parsed.netloc:
            decoded = f"//{parsed.netloc}{decoded}"
        if re.match(r"^/[A-Za-z]:/", decoded):
            decoded = decoded[1:]
        return Path(decoded).resolve(strict=False), "local"

    if SCHEME_RE.match(value) and not WINDOWS_ABS_RE.match(value):
        return None, "non-local"

    value = unquote(value.split("#", 1)[0].split("?", 1)[0])
    if os.name == "nt":
        value = value.replace("/", "\\")
    path = Path(value)
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve(strict=False), "local"


def markdown_images(line: str, references: dict[str, str]) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    index = 0
    while index < len(line) - 1:
        start = line.find("![", index)
        if start < 0:
            break
        if start > 0 and line[start - 1] == "\\":
            index = start + 2
            continue

        alt_end = find_closing(line, start + 2, "[", "]")
        if alt_end < 0:
            break
        alt = line[start + 2 : alt_end]
        cursor = alt_end + 1

        if cursor < len(line) and line[cursor] == "(":
            target_end = find_closing(line, cursor + 1, "(", ")")
            if target_end >= 0:
                target = split_destination(line[cursor + 1 : target_end])
                found.append(
                    {"column": start + 1, "alt": alt, "target": target, "syntax": "inline"}
                )
                index = target_end + 1
                continue

        label: str | None = None
        end = alt_end + 1
        if cursor < len(line) and line[cursor] == "[":
            label_end = find_closing(line, cursor + 1, "[", "]")
            if label_end >= 0:
                label = line[cursor + 1 : label_end] or alt
                end = label_end + 1
        elif normalize_space(alt).casefold() in references:
            label = alt

        if label is not None:
            target = references.get(normalize_space(label).casefold())
            if target:
                found.append(
                    {"column": start + 1, "alt": alt, "target": target, "syntax": "reference"}
                )
        index = max(end, start + 2)
    return found


def html_images(line: str) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    for match in HTML_IMG_RE.finditer(line):
        attributes: dict[str, str] = {}
        for attribute in HTML_ATTR_RE.finditer(match.group(0)):
            attributes[attribute.group(1).lower()] = (
                attribute.group(2) or attribute.group(3) or attribute.group(4) or ""
            )
        if "src" in attributes:
            found.append(
                {
                    "column": match.start() + 1,
                    "alt": attributes.get("alt", ""),
                    "target": attributes["src"],
                    "syntax": "html",
                }
            )
    return found


def image_dimensions(path: Path) -> tuple[int | None, int | None, str | None]:
    try:
        with path.open("rb") as handle:
            head = handle.read(4096)
            svg_text = head.decode("utf-8-sig", errors="ignore")
            if re.search(r"<svg\b", svg_text, re.IGNORECASE):
                width_match = re.search(
                    r"\bwidth\s*=\s*['\"]\s*([0-9]+(?:\.[0-9]+)?)",
                    svg_text,
                    re.IGNORECASE,
                )
                height_match = re.search(
                    r"\bheight\s*=\s*['\"]\s*([0-9]+(?:\.[0-9]+)?)",
                    svg_text,
                    re.IGNORECASE,
                )
                if width_match and height_match:
                    return (
                        round(float(width_match.group(1))),
                        round(float(height_match.group(1))),
                        "svg",
                    )
                viewbox_match = re.search(
                    r"\bviewBox\s*=\s*['\"]\s*[-+0-9.eE]+[ ,]+[-+0-9.eE]+[ ,]+"
                    r"([0-9.eE+-]+)[ ,]+([0-9.eE+-]+)",
                    svg_text,
                    re.IGNORECASE,
                )
                if viewbox_match:
                    return (
                        round(float(viewbox_match.group(1))),
                        round(float(viewbox_match.group(2))),
                        "svg",
                    )
                return None, None, "svg"

            if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
                width, height = struct.unpack(">II", head[16:24])
                return width, height, "png"
            if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
                width, height = struct.unpack("<HH", head[6:10])
                return width, height, "gif"
            if head.startswith(b"BM") and len(head) >= 26:
                width, height = struct.unpack("<ii", head[18:26])
                return abs(width), abs(height), "bmp"
            if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
                kind = head[12:16]
                if kind == b"VP8X" and len(head) >= 30:
                    width = 1 + int.from_bytes(head[24:27], "little")
                    height = 1 + int.from_bytes(head[27:30], "little")
                    return width, height, "webp"
                if kind == b"VP8L" and len(head) >= 25:
                    bits = int.from_bytes(head[21:25], "little")
                    return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1, "webp"

            if head.startswith(b"\xff\xd8"):
                handle.seek(2)
                while True:
                    marker_start = handle.read(1)
                    if not marker_start:
                        break
                    if marker_start != b"\xff":
                        continue
                    marker_byte = handle.read(1)
                    while marker_byte == b"\xff":
                        marker_byte = handle.read(1)
                    if not marker_byte:
                        break
                    marker = marker_byte[0]
                    if marker in (0xD8, 0xD9):
                        continue
                    length_bytes = handle.read(2)
                    if len(length_bytes) != 2:
                        break
                    length = struct.unpack(">H", length_bytes)[0]
                    if marker in {
                        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
                    }:
                        payload = handle.read(5)
                        if len(payload) == 5:
                            height, width = struct.unpack(">HH", payload[1:5])
                            return width, height, "jpeg"
                        break
                    handle.seek(max(length - 2, 0), 1)
                return None, None, "jpeg"
    except OSError:
        return None, None, None
    return None, None, None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_fence_mask(lines: list[str]) -> list[bool]:
    masked: list[bool] = []
    fence_char: str | None = None
    fence_len = 0
    for line in lines:
        match = FENCE_RE.match(line)
        if fence_char is None:
            if match:
                token = match.group(1)
                fence_char, fence_len = token[0], len(token)
                masked.append(True)
            else:
                masked.append(False)
        else:
            masked.append(True)
            if re.match(rf"^\s{{0,3}}{re.escape(fence_char)}{{{fence_len},}}\s*$", line):
                fence_char = None
                fence_len = 0
    return masked


def heading_context(lines: list[str], masked: list[bool]) -> list[list[dict[str, object]]]:
    contexts: list[list[dict[str, object]]] = []
    stack: list[dict[str, object]] = []
    for index, line in enumerate(lines):
        if not masked[index]:
            level: int | None = None
            text: str | None = None
            match = ATX_HEADING_RE.match(line)
            if match:
                level, text = len(match.group(1)), strip_inline_markdown(match.group(2))
            elif (
                index + 1 < len(lines)
                and not masked[index + 1]
                and SETEXT_RE.match(lines[index + 1])
            ):
                level = 1 if lines[index + 1].lstrip().startswith("=") else 2
                text = strip_inline_markdown(line)
            if level and text:
                stack = [item for item in stack if int(item["level"]) < level]
                stack.append({"level": level, "text": text})
        contexts.append([dict(item) for item in stack])
    return contexts


def nearby_text(lines: list[str], masked: list[bool], line_index: int, direction: int) -> str:
    index = line_index + direction
    while 0 <= index < len(lines):
        raw = lines[index]
        stripped = raw.strip()
        if not masked[index] and stripped and not ATX_HEADING_RE.match(raw):
            if not SETEXT_RE.match(raw) and not stripped.startswith("![") and not HTML_IMG_RE.fullmatch(stripped):
                return strip_inline_markdown(raw)[:180]
        index += direction
    return ""


def build_manifest(markdown_path: Path, include_hashes: bool) -> dict[str, object]:
    source_bytes = markdown_path.read_bytes()
    text = source_bytes.decode("utf-8-sig")
    lines = text.splitlines()
    masked = code_fence_mask(lines)

    references: dict[str, str] = {}
    for index, line in enumerate(lines):
        if masked[index]:
            continue
        match = REFERENCE_DEF_RE.match(line)
        if match:
            references[normalize_space(match.group(1)).casefold()] = match.group(2) or match.group(3)

    contexts = heading_context(lines, masked)
    raw_occurrences: list[dict[str, object]] = []
    for index, line in enumerate(lines):
        if masked[index] or REFERENCE_DEF_RE.match(line):
            continue
        candidates = markdown_images(line, references) + html_images(line)
        container = container_context(lines, masked, index)
        for candidate in sorted(candidates, key=lambda item: int(item["column"])):
            raw_target = str(candidate["target"])
            path, locality = resolve_local_target(raw_target, markdown_path.parent)
            if locality != "local":
                continue
            raw_occurrences.append(
                {
                    "column": candidate["column"],
                    "alt": candidate["alt"],
                    "syntax": candidate["syntax"],
                    "raw_target": raw_target,
                    "line": index + 1,
                    "heading_path": contexts[index],
                    **container,
                    "context_before": nearby_text(lines, masked, index, -1),
                    "context_after": nearby_text(lines, masked, index, 1),
                    "absolute_path": str(path) if path else "",
                }
            )

    section_counts: Counter[str] = Counter()
    path_counts: Counter[str] = Counter()
    file_cache: dict[str, dict[str, object]] = {}
    occurrences: list[dict[str, object]] = []
    for ordinal, raw in enumerate(raw_occurrences, 1):
        heading_key = " > ".join(str(item["text"]) for item in raw["heading_path"])
        path_key = str(raw["absolute_path"])
        section_counts[heading_key] += 1
        path_counts[path_key] += 1

        if path_key not in file_cache:
            path = Path(path_key)
            exists = path.is_file()
            readable = False
            size: int | None = None
            digest: str | None = None
            width: int | None = None
            height: int | None = None
            detected_format: str | None = None
            error: str | None = None
            if exists:
                try:
                    size = path.stat().st_size
                    with path.open("rb") as handle:
                        handle.read(1)
                    readable = True
                    width, height, detected_format = image_dimensions(path)
                    digest = sha256_file(path) if include_hashes else None
                except OSError as exc:
                    error = str(exc)
            mime = mimetypes.guess_type(path.name)[0]
            image_like = detected_format is not None
            file_cache[path_key] = {
                "exists": exists,
                "readable": readable,
                "image_like": image_like,
                "bytes": size,
                "sha256": digest,
                "mime": mime,
                "format": detected_format,
                "width": width,
                "height": height,
                "aspect_ratio": round(width / height, 6) if width and height else None,
                "error": error,
            }

        occurrences.append(
            {
                "occurrence_id": f"img-{ordinal:04d}",
                "ordinal": ordinal,
                "section_occurrence": section_counts[heading_key],
                "path_occurrence": path_counts[path_key],
                "state": "pending",
                **raw,
                **file_cache[path_key],
            }
        )

    duplicate_paths: dict[str, list[str]] = defaultdict(list)
    for occurrence in occurrences:
        duplicate_paths[str(occurrence["absolute_path"])].append(str(occurrence["occurrence_id"]))
    duplicates = {path: ids for path, ids in duplicate_paths.items() if len(ids) > 1}
    invalid = [
        str(item["occurrence_id"])
        for item in occurrences
        if not item["exists"] or not item["readable"] or not item["image_like"]
    ]
    unique_files = {str(item["absolute_path"]) for item in occurrences}

    return {
        "schema_version": 1,
        "source_markdown": str(markdown_path),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "summary": {
            "occurrences": len(occurrences),
            "unique_files": len(unique_files),
            "invalid_local_images": len(invalid),
            "duplicate_path_count": len(duplicates),
            "total_unique_bytes": sum(
                int(file_cache[path]["bytes"] or 0) for path in unique_files if path in file_cache
            ),
        },
        "invalid_occurrence_ids": invalid,
        "duplicate_paths": duplicates,
        "occurrences": occurrences,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create an occurrence-level manifest of local Markdown images for WPS repair."
    )
    parser.add_argument("markdown", type=Path, help="Source Markdown file")
    parser.add_argument("--output", type=Path, help="Write JSON to this path instead of stdout")
    parser.add_argument("--no-hash", action="store_true", help="Skip SHA-256 hashing")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    markdown_path = args.markdown.expanduser().resolve(strict=False)
    if not markdown_path.is_file():
        print(f"Source Markdown file not found: {markdown_path}", file=sys.stderr)
        return 2

    try:
        manifest = build_manifest(markdown_path, include_hashes=not args.no_hash)
    except UnicodeDecodeError as exc:
        print(f"Markdown is not valid UTF-8: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        output = args.output.expanduser().resolve(strict=False)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        print(json.dumps({"manifest": str(output), **manifest["summary"]}, ensure_ascii=False))
    else:
        sys.stdout.write(rendered)

    summary = manifest["summary"]
    if summary["occurrences"] == 0:
        return 3
    return 2 if summary["invalid_local_images"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
