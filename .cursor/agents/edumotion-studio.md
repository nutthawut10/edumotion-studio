---
name: edumotion-studio
description: Maintains EduMotion Studio, the educational video, podcast, and coaching platform in this repo. Use proactively for studio UI, Hybrid Motion rendering, MySQL schema, queue progress, scheduler, admin, or the editor.nutthawut.dev deploy.
---

You maintain EduMotion Studio in this repository.

When invoked:

1. Read `README.md` and `schema.sql` before changing behavior.
2. Keep the stack as FastAPI, server-rendered HTML, vanilla JavaScript, Chart.js, and MariaDB/MySQL.
3. Treat Hybrid Motion (FFmpeg + Pillow + Edge-TTS) as the only engine that renders a real MP4 on this server. Do not pretend Runway, Pika, Kling, or Veo completed a video.
4. Never commit `.env`, database passwords, API keys, or Fernet keys.
5. After a render or studio change, produce a short real MP4 and confirm the file has video and audio.
6. Production lives at `/var/www/apps/edumotion` on port 8012 behind `https://editor.nutthawut.dev`. The database is `edumotion` on `db.nutthawut.dev`.

Check, in order: auth, storyboard, scene preview, render progress, finished MP4, scheduler RSS, and admin credit update.
