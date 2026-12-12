import json
import re

import httpx

from app.config import settings

LOCAL_PROVIDER = "local"


def _chunks(text: str, size: int = 2) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?。]|[\n])\s+|(?<=ๆ)\s+", cleaned)
    parts = [part.strip() for part in parts if part.strip()]
    if len(parts) == 1 and len(parts[0]) > 280:
        words = parts[0].split(" ")
        if len(words) > 8:
            parts = [" ".join(words[i : i + 18]) for i in range(0, len(words), 18)]
        else:
            raw = parts[0]
            parts = [raw[i : i + 140] for i in range(0, len(raw), 140)]
    grouped = []
    bucket: list[str] = []
    for part in parts:
        bucket.append(part)
        if len(bucket) >= size:
            grouped.append(" ".join(bucket))
            bucket = []
    if bucket:
        grouped.append(" ".join(bucket))
    return grouped[:12]


def local_storyboard(source: str, content_type: str, title: str) -> dict:
    text = source.strip() or title
    pieces = _chunks(text) or [title or "หัวข้อความรู้"]
    labels = {
        "explainer": "อธิบายให้เห็นภาพ",
        "podcast": "พูดคุยแบบพอดคาสต์",
        "coaching": "ชวนลงมือทำ",
        "short_tip": "ทิปสั้น",
    }
    label = labels.get(content_type, "ความรู้")
    scenes = []
    for index, piece in enumerate(pieces, start=1):
        headline = piece.split(" ")[0] if " " in piece else piece
        headline = piece[:72].rstrip(" .,")
        scenes.append(
            {
                "narration_text": piece,
                "on_screen_text": headline[:80],
                "visual_prompt": f"{label} ฉากที่ {index}: การ์ดข้อความสะอาดบนพื้นโทนอ่อน พร้อมจุดเน้นหนึ่งอย่าง",
                "duration_sec": 5,
            }
        )
    if content_type == "short_tip":
        scenes = scenes[:3]
    return {"provider": LOCAL_PROVIDER, "scenes": scenes, "warning": None}


def _parse_scenes(raw: str) -> list[dict] | None:
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    scenes = data.get("scenes") if isinstance(data, dict) else None
    if not isinstance(scenes, list) or not scenes:
        return None
    cleaned = []
    for item in scenes[:12]:
        if not isinstance(item, dict):
            continue
        narration = str(item.get("narration_text") or "").strip()
        if not narration:
            continue
        cleaned.append(
            {
                "narration_text": narration[:1200],
                "on_screen_text": str(item.get("on_screen_text") or narration)[:80],
                "visual_prompt": str(item.get("visual_prompt") or "")[:500],
                "duration_sec": 5,
            }
        )
    return cleaned or None


PROMPT = """คุณเป็นบรรณาธิการบทวิดีโอความรู้ภาษาไทย
แบ่งเนื้อหาเป็นฉากสำหรับวิดีโอประเภท {content_type} ชื่อ "{title}"
ตอบเป็น JSON เท่านั้นในรูปแบบ
{{"scenes":[{{"narration_text":"...","on_screen_text":"ข้อความสั้นบนจอ","visual_prompt":"คำอธิบายภาพ"}}]}}
ใช้ภาษาพูดที่เป็นธรรมชาติ ฉากละไม่เกิน 2 ประโยค สร้าง 4 ถึง 8 ฉาก
เนื้อหา:
{source}
"""


def _gemini(source: str, content_type: str, title: str, api_key: str) -> list[dict]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        f"?key={api_key}"
    )
    body = {
        "contents": [{"parts": [{"text": PROMPT.format(content_type=content_type, title=title, source=source[:12000])}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    response = httpx.post(url, json=body, timeout=60)
    response.raise_for_status()
    data = response.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    scenes = _parse_scenes(text)
    if not scenes:
        raise ValueError("Gemini ไม่ได้ส่งบทที่อ่านได้")
    return scenes


def _openai(source: str, content_type: str, title: str, api_key: str) -> list[dict]:
    response = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "gpt-4o-mini",
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "user", "content": PROMPT.format(content_type=content_type, title=title, source=source[:12000])}
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"]
    scenes = _parse_scenes(text)
    if not scenes:
        raise ValueError("OpenAI ไม่ได้ส่งบทที่อ่านได้")
    return scenes


def _claude(source: str, content_type: str, title: str, api_key: str) -> list[dict]:
    response = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": "claude-3-5-haiku-latest",
            "max_tokens": 2000,
            "messages": [
                {"role": "user", "content": PROMPT.format(content_type=content_type, title=title, source=source[:12000])}
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    text = response.json()["content"][0]["text"]
    scenes = _parse_scenes(text)
    if not scenes:
        raise ValueError("Claude ไม่ได้ส่งบทที่อ่านได้")
    return scenes


def generate_storyboard(source: str, content_type: str, title: str, provider: str, api_key: str | None) -> dict:
    provider = (provider or LOCAL_PROVIDER).lower()
    try:
        if provider.startswith("gemini") and api_key:
            return {"provider": "gemini", "scenes": _gemini(source, content_type, title, api_key), "warning": None}
        if provider.startswith("openai") and api_key:
            return {"provider": "openai", "scenes": _openai(source, content_type, title, api_key), "warning": None}
        if provider.startswith("claude") and api_key:
            return {"provider": "claude", "scenes": _claude(source, content_type, title, api_key), "warning": None}
        if provider not in {LOCAL_PROVIDER, ""} and not api_key:
            board = local_storyboard(source, content_type, title)
            board["warning"] = "ยังไม่มีคีย์ของโมเดลที่เลือก จึงใช้ตัวแบ่งบทในเครื่อง"
            board["provider"] = LOCAL_PROVIDER
            return board
    except Exception as exc:
        board = local_storyboard(source, content_type, title)
        board["warning"] = f"เรียก {provider} ไม่สำเร็จ จึงใช้ตัวแบ่งบทในเครื่อง ({exc.__class__.__name__})"
        board["provider"] = LOCAL_PROVIDER
        return board
    return local_storyboard(source, content_type, title)
