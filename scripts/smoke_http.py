from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
home = client.get("/")
print("home", home.status_code, home.headers.get("content-type"))
assert home.status_code == 200
assert "EduMotion" in home.text

email = "smoke.user@edumotion.local"
password = "smoke-pass-123"
reg = client.post("/api/auth/register", json={"full_name": "ผู้ทดสอบ", "email": email, "password": password})
if reg.status_code == 409:
    reg = client.post("/api/auth/login", json={"email": email, "password": password})
print("auth", reg.status_code, reg.text[:180])
assert reg.status_code == 200

created = client.post(
    "/api/projects",
    json={
        "title": "จังหวะหายใจก่อนนอน",
        "content_type": "coaching",
        "source_type": "topic_prompt",
        "source_content": "หายใจเข้าสี่วินาที กลั้นไว้สั้น ๆ แล้วผ่อนออกหกวินาที ทำซ้ำสามรอบก่อนปิดตา",
        "llm_provider": "local",
        "video_engine": "hybrid_motion",
        "aspect_ratio": "16:9",
    },
)
print("project", created.status_code)
assert created.status_code == 200
project_id = created.json()["id"]
script = client.post(f"/api/projects/{project_id}/script")
print("script", script.status_code, "scenes", len(script.json().get("scenes", [])))
assert script.status_code == 200 and script.json()["scenes"]
render = client.post(f"/api/projects/{project_id}/render")
print("render", render.status_code, render.text[:200])
assert render.status_code == 200
dash = client.get("/dashboard")
studio = client.get("/studio")
print("pages", dash.status_code, studio.status_code)
assert dash.status_code == 200 and studio.status_code == 200
import time

for _ in range(40):
    row = client.get(f"/api/projects/{project_id}")
    body = row.json()
    print("status", body["status"], body["progress_percent"], body.get("current_step"))
    if body["status"] in {"completed", "failed"}:
        print("video", body.get("output_video_url"), body.get("error_message"))
        assert body["status"] == "completed" and body.get("output_video_url")
        break
    time.sleep(2)
else:
    raise SystemExit("render timed out")
