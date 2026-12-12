from dataclasses import dataclass


@dataclass
class VideoEngineSpec:
    id: str
    name: str
    provider: str
    cost_per_sec_usd: float
    flat_cost_per_video_usd: float
    max_recommended_sec: int
    best_for: list[str]
    badge: str
    description: str
    renders_locally: bool


VIDEO_ENGINES: list[VideoEngineSpec] = [
    VideoEngineSpec(
        id="hybrid_motion",
        name="Hybrid Motion (FFmpeg + อินโฟกราฟิก + TTS)",
        provider="เครื่องในตัว",
        cost_per_sec_usd=0.0,
        flat_cost_per_video_usd=0.03,
        max_recommended_sec=1800,
        best_for=["explainer", "podcast", "coaching"],
        badge="ประหยัดและแม่นยำที่สุด (แนะนำ)",
        description="สไลด์อินโฟกราฟิก แพนกล้อง เสียงพากย์ และซับไตเติล ตัวอักษรไม่เพี้ยน",
        renders_locally=True,
    ),
    VideoEngineSpec(
        id="runway_turbo",
        name="Runway Gen-4 Turbo / Pika",
        provider="Runway / Pika",
        cost_per_sec_usd=0.04,
        flat_cost_per_video_usd=0.0,
        max_recommended_sec=30,
        best_for=["short_tip"],
        badge="คุ้มค่าสำหรับคลิปสั้น",
        description="B-roll สั้นสำหรับ TikTok, Reels และ Shorts",
        renders_locally=False,
    ),
    VideoEngineSpec(
        id="google_veo_lite",
        name="Google Veo 3.1 Lite",
        provider="Google Cloud",
        cost_per_sec_usd=0.06,
        flat_cost_per_video_usd=0.0,
        max_recommended_sec=60,
        best_for=["explainer", "short_tip"],
        badge="สมดุลคุณภาพและราคา",
        description="ภาพจำลองเหตุการณ์ 720p–1080p สำหรับฉากเปรียบเทียบ",
        renders_locally=False,
    ),
    VideoEngineSpec(
        id="kling_api",
        name="Kling AI",
        provider="Kling AI",
        cost_per_sec_usd=0.10,
        flat_cost_per_video_usd=0.0,
        max_recommended_sec=60,
        best_for=["coaching", "explainer"],
        badge="แอนิเมชันตัวละครสมจริง",
        description="เล่าเรื่องและจำลองสถานการณ์โค้ชชิ่ง",
        renders_locally=False,
    ),
    VideoEngineSpec(
        id="google_veo_standard",
        name="Google Veo 3.1 Fast / Standard",
        provider="Google Cloud",
        cost_per_sec_usd=0.35,
        flat_cost_per_video_usd=0.0,
        max_recommended_sec=30,
        best_for=["coaching"],
        badge="คุณภาพสูงสุดสำหรับ Intro",
        description="อินโทรรายการหรือทีเซอร์คอร์สความละเอียดสูง",
        renders_locally=False,
    ),
]

ENGINE_INDEX = {engine.id: engine for engine in VIDEO_ENGINES}


def recommend_engines(
    content_type: str,
    target_duration_sec: int,
    overrides: dict | None = None,
) -> list[dict]:
    results = []
    overrides = overrides or {}
    for engine in VIDEO_ENGINES:
        cost_per_sec = float(overrides.get(engine.id, {}).get("cost_per_sec_usd", engine.cost_per_sec_usd))
        flat_cost = float(overrides.get(engine.id, {}).get("flat_cost_usd", engine.flat_cost_per_video_usd))
        estimated = flat_cost + (cost_per_sec * target_duration_sec)
        recommended = content_type in engine.best_for and target_duration_sec <= engine.max_recommended_sec
        results.append(
            {
                "id": engine.id,
                "name": engine.name,
                "provider": engine.provider,
                "estimated_cost_usd": round(estimated, 3),
                "is_recommended": recommended,
                "badge": engine.badge if recommended else None,
                "description": engine.description,
                "renders_locally": engine.renders_locally,
                "cost_per_sec_usd": cost_per_sec,
                "flat_cost_usd": flat_cost,
            }
        )
    return sorted(results, key=lambda item: item["estimated_cost_usd"])


def estimate_cost(engine_id: str, duration_sec: float, overrides: dict | None = None) -> float:
    engine = ENGINE_INDEX.get(engine_id, VIDEO_ENGINES[0])
    row = (overrides or {}).get(engine.id, {})
    cost_per_sec = float(row.get("cost_per_sec_usd", engine.cost_per_sec_usd))
    flat_cost = float(row.get("flat_cost_usd", engine.flat_cost_per_video_usd))
    return round(flat_cost + cost_per_sec * duration_sec, 4)
