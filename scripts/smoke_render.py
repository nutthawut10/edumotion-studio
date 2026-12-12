from pathlib import Path

from app.services.hybrid_engine import render_scenes

out = Path("static/media/smoke")
result = render_scenes(
    [
        {
            "narration_text": "หายใจเข้าสี่วินาที แล้วผ่อนออกหกวินาที นี่คือจังหวะที่ทำให้คลิปโค้ชชิ่งเริ่มได้ทันที",
            "on_screen_text": "หายใจเข้า 4 วินาที",
        }
    ],
    "16:9",
    "th_female",
    "minimal",
    out,
    lambda percent, step: print(percent, step),
)
print(result, result.stat().st_size)
