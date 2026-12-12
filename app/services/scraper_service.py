import re
from io import BytesIO
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

ALLOWED_SCHEMES = {"http", "https"}


def _clean(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()[:20000]


def fetch_article(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ALLOWED_SCHEMES or not parsed.netloc:
        raise ValueError("ใช้ได้เฉพาะลิงก์ http หรือ https")
    host = parsed.netloc.lower()
    if host in {"localhost", "127.0.0.1"} or host.endswith(".local"):
        raise ValueError("ไม่ดึงข้อมูลจากเครื่องภายใน")
    if "youtube.com" in host or "youtu.be" in host:
        return fetch_youtube(url)
    response = httpx.get(
        url,
        timeout=25,
        follow_redirects=True,
        headers={"User-Agent": "EduMotionStudio/1.0"},
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "form"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    article = soup.find("article") or soup.find("main") or soup.body
    body = article.get_text("\n", strip=True) if article else ""
    return _clean(f"{title}\n\n{body}")


def fetch_youtube(url: str) -> str:
    title = url
    try:
        info = httpx.get(
            "https://www.youtube.com/oembed",
            params={"url": url, "format": "json"},
            timeout=15,
        )
        if info.status_code == 200:
            title = info.json().get("title") or title
    except httpx.HTTPError:
        title = url
    transcript = ""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        video_id = _youtube_id(url)
        if video_id:
            fetched = YouTubeTranscriptApi.get_transcript(video_id, languages=["th", "en"])
            transcript = " ".join(item["text"] for item in fetched)
    except Exception:
        transcript = ""
    if transcript:
        return _clean(f"{title}\n\n{transcript}")
    return _clean(f"{title}\n\nสรุปและอธิบายหัวข้อนี้ให้คนดูทั่วไปเข้าใจ เป็นขั้นตอนสั้น ๆ")


def _youtube_id(url: str) -> str | None:
    match = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{6,})", url)
    return match.group(1) if match else None


def read_pdf(payload: bytes) -> str:
    reader = PdfReader(BytesIO(payload))
    pages = []
    for page in reader.pages[:30]:
        pages.append(page.extract_text() or "")
    text = _clean("\n".join(pages))
    if not text:
        raise ValueError("อ่านข้อความจาก PDF ไม่ได้")
    return text


def read_text_file(payload: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp874", "latin-1"):
        try:
            return _clean(payload.decode(encoding))
        except UnicodeDecodeError:
            continue
    raise ValueError("อ่านไฟล์ข้อความไม่ได้")
