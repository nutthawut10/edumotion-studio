# EduMotion Studio

สตูดิโอทำวิดีโอความรู้ พอดคาสต์ คลิปโค้ชชิ่ง และแอนิเมชันอธิบายในที่เดียว  
เว็บที่รันจริง: [https://editor.nutthawut.dev](https://editor.nutthawut.dev)

Hybrid Motion เรนเดอร์ MP4 บนเซิร์ฟเวอร์ด้วยสไลด์อินโฟกราฟิก เสียง Edge-TTS และ FFmpeg ตัวอักษรอยู่ในการ์ดจึงไม่วิ่งเพี้ยนแบบวิดีโอ generative เอนจิน Runway, Pika, Kling และ Veo ถูกจัดอันดับจากถูกไปแพงสำหรับวางแผนต้นทุน

## ภาพจากระบบจริง

| หน้าแรก | สตูดิโอ |
| --- | --- |
| ![หน้าแรก EduMotion](docs/images/landing.png) | ![สตูดิโอสามช่อง](docs/images/studio.png) |

| ภาพรวม | คลิปที่เรนเดอร์ได้ |
| --- | --- |
| ![แดชบอร์ด Chart.js](docs/images/dashboard.png) | ![เฟรมจากคลิปตัวอย่าง](docs/images/frame.png) |

## สิ่งที่ทำให้ได้

- สมัครและเข้าสู่ระบบ แพ็กเกจ Free / Creator / Pro และเครดิต
- นำเข้าหัวข้อ ลิงก์บทความ PDF ข้อความ หรือไฟล์เสียง
- แบ่งบทด้วยตัวประมวลในเครื่อง หรือ Gemini, Claude, OpenAI เมื่อใส่คีย์
- แก้ฉาก เลือกสัดส่วน 16:9, 9:16, 1:1 พรีวิวภาพกับเสียง แล้วเรนเดอร์ MP4
- แถบความคืบหน้าแบบสดผ่าน Server-Sent Events
- ตารางเผยแพร่ และฟีด RSS สำหรับพอดคาสต์
- แดชบอร์ด Chart.js เทียบจำนวนงาน ต้นทุน และยอดวิวที่บันทึกไว้
- หน้าผู้ดูแลสำหรับเครดิต สมาชิก คิวงาน และราคาเอนจิน
- คีย์ API ส่วนตัวถูกเข้ารหัสก่อนเก็บ

โซเชียล YouTube, TikTok, Facebook และ Instagram ยังไม่ยิงโพสต์แทนผู้ใช้จนกว่าจะมีการเชื่อมบัญชี ระบบจะบอกเหตุผลในคิวแทนการขึ้นสถานะว่าเผยแพร่แล้ว

## เทคโนโลยี

Python 3.10+, FastAPI, SQLAlchemy, MariaDB/MySQL, Celery + Redis เมื่อมี broker, FFmpeg, Edge-TTS, Pillow, Chart.js, HTML/CSS

## ติดตั้งบน Ubuntu

```bash
sudo apt update
sudo apt install -y python3-venv ffmpeg redis-server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

ใส่ `DATABASE_URL`, `SECRET_KEY`, `FERNET_KEY` และ `ADMIN_PASSWORD` ใน `.env` แล้วรัน

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8012
```

ตารางถูกสร้างตอนแอปสตาร์ต สคีมาอ้างอิงอยู่ที่ `schema.sql`  
ถ้าตั้ง `REDIS_URL` ให้รัน worker คู่กัน

```bash
celery -A app.tasks.worker.celery_app worker --loglevel=info --concurrency=1
```

ถ้าไม่ตั้ง Redis แอปจะเรนเดอร์ในเธรดพื้นหลังของโปรเซสเว็บเอง ไฟล์หน่วย systemd และ Nginx อยู่ใน `deploy/`

## ตัวแปรสภาพแวดล้อม

ดูชื่อตัวแปรทั้งหมดใน `.env.example` ไม่ต้องคอมมิตไฟล์ `.env`

## โครงสร้าง

```
app/            FastAPI, โมเดล, เราเตอร์, เอนจินเรนเดอร์, คิว
templates/      หน้าเว็บ
static/         CSS โทน iOS, JavaScript, ฟอนต์, ไฟล์สื่อที่สร้างขึ้น
schema.sql      โครงสร้าง MariaDB
deploy/         systemd และ Nginx
```

รายละเอียดเส้นทางของงานอยู่ที่ `docs/architecture.md`
