import asyncio
import logging
import shutil
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import settings

logger = logging.getLogger("edumotion.tts")

VOICES = {
    "th_female": "th-TH-PremwadeeNeural",
    "th_male": "th-TH-NiwatNeural",
    "en_female": "en-US-JennyNeural",
    "en_male": "en-US-GuyNeural",
}

ASPECTS = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (1080, 1080),
}

PALETTES = [
    ((242, 242, 247), (255, 255, 255), (0, 122, 255), (28, 28, 30)),
    ((235, 244, 255), (255, 255, 255), (10, 132, 255), (22, 36, 58)),
    ((236, 246, 239), (255, 255, 255), (52, 199, 89), (20, 48, 32)),
    ((255, 244, 230), (255, 255, 255), (255, 149, 0), (62, 39, 16)),
    ((245, 236, 248), (255, 255, 255), (175, 82, 222), (48, 24, 64)),
]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(settings.font_path), size=size)
    try:
        font.set_variation_by_axes([100, 680 if bold else 450])
    except Exception:
        pass
    return font


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
    words = text.replace("\n", " ").split(" ")
    if len(words) == 1:
        raw = words[0]
        lines = []
        current = ""
        for char in raw:
            trial = current + char
            if draw.textlength(trial, font=font) <= width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = char
        if current:
            lines.append(current)
        return lines
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if draw.textlength(trial, font=font) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def render_slide(path: Path, headline: str, body: str, aspect: str, index: int, total: int) -> None:
    width, height = ASPECTS.get(aspect, ASPECTS["16:9"])
    bg, card, accent, ink = PALETTES[(index - 1) % len(PALETTES)]
    image = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(image)
    margin = int(width * 0.07)
    card_box = [margin, int(height * 0.12), width - margin, height - int(height * 0.12)]
    draw.rounded_rectangle(card_box, radius=28, fill=card)
    draw.rounded_rectangle([margin, card_box[1], margin + 8, card_box[3]], radius=4, fill=accent)

    brand = _font(max(18, width // 46), bold=True)
    kicker = _font(max(16, width // 52))
    title_font = _font(max(32, width // 22), bold=True)
    body_font = _font(max(20, width // 36))
    meta_font = _font(max(16, width // 50))

    inner_left = margin + 36
    inner_right = width - margin - 28
    y = card_box[1] + 28
    draw.text((inner_left, y), "EDUMOTION", font=brand, fill=accent)
    y += 36
    draw.text((inner_left, y), f"ฉาก {index} จาก {total}", font=kicker, fill=(120, 120, 128))
    y += 42
    title_lines = _wrap(draw, headline or "ความรู้", title_font, inner_right - inner_left)[:3]
    for line in title_lines:
        draw.text((inner_left, y), line, font=title_font, fill=ink)
        y += int(title_font.size * 1.25)
    y += 16
    body_lines = _wrap(draw, body or headline, body_font, inner_right - inner_left)[:8]
    for line in body_lines:
        draw.text((inner_left, y), line, font=body_font, fill=(60, 60, 67))
        y += int(body_font.size * 1.35)
    draw.text((inner_left, card_box[3] - 42), "วิดีโอความรู้ · พอดคาสต์ · โค้ชชิ่ง", font=meta_font, fill=(142, 142, 147))
    image.save(path, "PNG")


def _run(cmd: list[str]) -> None:
    completed = subprocess.run(cmd, capture_output=True, text=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "ffmpeg failed")[-800:]
        raise RuntimeError(detail)


def probe_duration(path: Path) -> float:
    cmd = [
        settings.ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=nokey=1:noprint_wrappers=1",
        str(path),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return max(float(completed.stdout.strip()), 1.0)
    except ValueError:
        return 4.0


def silent_audio(path: Path, seconds: float) -> None:
    _run(
        [
            settings.ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            f"{seconds:.2f}",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "7",
            str(path),
        ]
    )


async def _speak(text: str, audio_path: Path, srt_path: Path, voice: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    submaker = edge_tts.SubMaker()
    with audio_path.open("wb") as handle:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                handle.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                try:
                    submaker.feed(chunk)
                except Exception:
                    logger.exception("subtitle timing skipped")
    try:
        srt_path.write_text(submaker.get_srt(), encoding="utf-8")
    except Exception:
        srt_path.write_text("", encoding="utf-8")


def synthesize(text: str, audio_path: Path, srt_path: Path, voice_id: str) -> None:
    voice = VOICES.get(voice_id, VOICES["th_female"])
    spoken = text.strip() or " "
    try:
        asyncio.run(_speak(spoken, audio_path, srt_path, voice))
        if audio_path.stat().st_size < 200:
            raise RuntimeError("เสียงสั้นเกินไป")
        return
    except Exception:
        logger.exception("edge-tts failed")
    try:
        from gtts import gTTS

        lang = "th" if voice_id.startswith("th") else "en"
        gTTS(spoken, lang=lang).save(str(audio_path))
        if audio_path.stat().st_size > 200:
            return
    except Exception:
        logger.exception("gTTS failed")
    seconds = max(3.5, min(12.0, len(spoken) / 18))
    silent_audio(audio_path, seconds)
    srt_path.write_text(f"1\n00:00:00,000 --> 00:00:{int(seconds):02d},000\n{spoken[:80]}\n", encoding="utf-8")


def _subtitle_filter(srt_path: Path) -> str:
    escaped = srt_path.resolve().as_posix().replace(":", r"\:").replace("'", r"\'")
    style = "FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00111111,BorderStyle=3,Outline=1,Shadow=0,Alignment=2,MarginV=36"
    return f"subtitles='{escaped}':force_style='{style}'"


def make_clip(image: Path, audio: Path, srt: Path, output: Path, aspect: str, burn: bool) -> float:
    width, height = ASPECTS.get(aspect, ASPECTS["16:9"])
    duration = probe_duration(audio)
    frames = max(int(duration * 25), 25)
    zoom = (
        f"scale={width * 3}:{height * 3},"
        f"zoompan=z='min(1.0+0.0009*on,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={width}x{height}:fps=25"
    )
    silent_clip = output.with_name(output.stem + "-silent.mp4")
    _run(
        [
            settings.ffmpeg_bin,
            "-y",
            "-loop",
            "1",
            "-i",
            str(image),
            "-i",
            str(audio),
            "-vf",
            zoom,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            "-movflags",
            "+faststart",
            str(silent_clip if burn else output),
        ]
    )
    if burn and srt.exists() and srt.stat().st_size > 10:
        try:
            _run(
                [
                    settings.ffmpeg_bin,
                    "-y",
                    "-i",
                    str(silent_clip),
                    "-vf",
                    _subtitle_filter(srt),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(output),
                ]
            )
            silent_clip.unlink(missing_ok=True)
        except RuntimeError:
            shutil.move(str(silent_clip), output)
    elif burn:
        shutil.move(str(silent_clip), output)
    return duration


def concat_clips(clips: list[Path], output: Path) -> None:
    listing = output.with_suffix(".txt")
    lines = [f"file '{clip.resolve().as_posix()}'" for clip in clips]
    listing.write_text("\n".join(lines), encoding="utf-8")
    _run(
        [
            settings.ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(output),
        ]
    )


def render_scenes(
    scenes: list[dict],
    aspect: str,
    voice_id: str,
    subtitle_style: str,
    workdir: Path,
    on_progress,
) -> Path:
    workdir.mkdir(parents=True, exist_ok=True)
    if not settings.font_path.exists():
        raise RuntimeError("ไม่พบฟอนต์ภาษาไทยสำหรับเรนเดอร์สไลด์")
    if not shutil.which(settings.ffmpeg_bin) and not Path(settings.ffmpeg_bin).exists():
        raise RuntimeError("ไม่พบ FFmpeg บนเครื่องนี้")
    clips: list[Path] = []
    total = len(scenes)
    for index, scene in enumerate(scenes, start=1):
        on_progress(15 + int(70 * (index - 1) / max(total, 1)), f"กำลังทำฉาก {index}/{total}")
        slide = workdir / f"scene-{index:02d}.png"
        audio = workdir / f"scene-{index:02d}.mp3"
        srt = workdir / f"scene-{index:02d}.srt"
        clip = workdir / f"scene-{index:02d}.mp4"
        headline = (scene.get("on_screen_text") or scene["narration_text"])[:180]
        render_slide(slide, headline, scene["narration_text"], aspect, index, total)
        synthesize(scene["narration_text"], audio, srt, voice_id)
        duration = make_clip(slide, audio, srt, clip, aspect, burn=subtitle_style in {"minimal", "karaoke"})
        scene["duration_sec"] = round(duration, 2)
        scene["asset_path"] = slide
        scene["audio_path"] = audio
        clips.append(clip)
    output = workdir / "master.mp4"
    on_progress(90, "กำลังรวมไฟล์และฝังซับไตเติล")
    if len(clips) == 1:
        shutil.copyfile(clips[0], output)
    else:
        concat_clips(clips, output)
    if not output.exists() or output.stat().st_size < 1000:
        raise RuntimeError("ไฟล์วิดีโอที่รวมแล้วใช้ไม่ได้")
    return output


def preview_scene(scene: dict, aspect: str, voice_id: str, workdir: Path) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    slide = workdir / "preview.png"
    audio = workdir / "preview.mp3"
    srt = workdir / "preview.srt"
    headline = (scene.get("on_screen_text") or scene["narration_text"])[:180]
    render_slide(slide, headline, scene["narration_text"], aspect, 1, 1)
    synthesize(scene["narration_text"], audio, srt, voice_id)
    duration = probe_duration(audio)
    return {"slide": slide, "audio": audio, "duration": duration}


def placeholder_body(text: str) -> str:
    return textwrap.shorten(text, width=240, placeholder="…")
