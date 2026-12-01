"""Pure message formatting and calendar-window helpers; no progress state."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json, os, re, uuid


ZONE = timezone(timedelta(hours=8))

CHUNK_CHARS = 36000

MONITOR_PATTERN = re.compile(r"^(正常|波动|故障|预热中)(?: ([0-9.]+)%)? \| (.+?) ×([0-9.]+)$")

def json_read(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default

def json_write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)

def parse_date(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, ZONE)
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return result.replace(tzinfo=ZONE) if result.tzinfo is None else result.astimezone(ZONE)

def window(now=None):
    end = now or datetime.now(ZONE)
    if end.tzinfo is None:
        end = end.replace(tzinfo=ZONE)
    end = end.astimezone(ZONE).replace(microsecond=0)
    start = end.replace(hour=0, minute=0, second=0)
    return start, end

def in_window(message, start, end):
    return start <= parse_date(message["date"]) <= end

def normalize_message(item, dialog):
    raw = item.get("raw") or {}
    message_id = int(item["id"])
    stamp = item.get("date", raw.get("Date"))
    if stamp is None:
        raise ValueError("消息缺少日期，无法确认读取范围。")
    username = (dialog.get("username") or "").lstrip("@")
    if username:
        link = f"https://t.me/{username}/{message_id}"
    elif (raw.get("PeerID") or {}).get("ChannelID"):
        link = f"https://t.me/c/{raw['PeerID']['ChannelID']}/{message_id}"
    else:
        link = None
    entities = raw.get("Entities") or []
    media = raw.get("Media")
    mime = ((media or {}).get("Document") or {}).get("MimeType")
    return {
        "id": message_id, "date": parse_date(stamp).isoformat(),
        "sender_id": (raw.get("FromID") or {}).get("UserID"),
        "text": item.get("text") or raw.get("Message") or "[无文字消息]",
        "url": link,
        "embedded_urls": list(dict.fromkeys(entity["URL"] for entity in entities if entity.get("URL"))),
        "reply_to": (raw.get("ReplyTo") or {}).get("ReplyToMsgID") or None,
        "has_media": media is not None,
        "media_type": "photo" if isinstance(media, dict) and "Photo" in media else mime,
    }

def monitor_rows(message):
    if not message["text"].startswith("分组状态监控"):
        return []
    found = [MONITOR_PATTERN.match(line.strip()) for line in message["text"].splitlines()]
    return [match.groups() for match in found if match]

def monitor_summary(messages):
    samples = defaultdict(list)
    other_text = {}
    included = []
    for message in messages:
        rows = monitor_rows(message)
        if len(rows) < 2:
            continue
        included.append(message["id"])
        for status, percent, name, multiplier in rows:
            samples[name].append({"id": message["id"], "date": message["date"],
                                  "status": status, "percent": float(percent) if percent else None,
                                  "multiplier": multiplier, "url": message["url"]})
        for line in message["text"].splitlines():
            line = line.strip()
            if (not line or line.startswith("分组状态监控") or MONITOR_PATTERN.match(line)
                    or all(char in "🟩🟨🟥⬛⬜ " for char in line)):
                continue
            other_text.setdefault(line, {"id": message["id"], "url": message["url"]})
    groups = []
    for name, entries in samples.items():
        numeric = [entry for entry in entries if entry["percent"] is not None]
        groups.append({"name": name, "sample_count": len(entries),
                       "status_counts": dict(Counter(entry["status"] for entry in entries)),
                       "lowest": min(numeric, key=lambda row: row["percent"]) if numeric else None,
                       "latest": entries[-1],
                       "prices": sorted(set(entry["multiplier"] for entry in entries))})
    return {"compressed_message_ids": included, "groups": groups, "other_text": other_text}

def message_markdown(message):
    link = f" · [原文]({message['url']})" if message["url"] else ""
    text = f"## {message['date']} · #{message['id']}{link}\n\n{message['text']}\n\n"
    if message["reply_to"]:
        text += f"回复消息：#{message['reply_to']}\n\n"
    if message["embedded_urls"]:
        text += "文字中的隐藏链接：\n\n" + "\n".join("- " + url for url in message["embedded_urls"]) + "\n\n"
    if message["has_media"]:
        text += "[含附件：本次仅处理文字说明，附件内容未识别。]\n\n"
    return text
