from app.services.video_router import recommend_engines


def test_engines_are_sorted_cheap_to_expensive():
    rows = recommend_engines("explainer", 60)
    costs = [row["estimated_cost_usd"] for row in rows]
    assert costs == sorted(costs)
    hybrid = next(row for row in rows if row["id"] == "hybrid_motion")
    assert hybrid["is_recommended"] is True
    assert hybrid["renders_locally"] is True


def test_short_tip_recommends_fast_broll():
    rows = recommend_engines("short_tip", 20)
    runway = next(row for row in rows if row["id"] == "runway_turbo")
    veo = next(row for row in rows if row["id"] == "google_veo_standard")
    assert runway["is_recommended"] is True
    assert veo["is_recommended"] is False
