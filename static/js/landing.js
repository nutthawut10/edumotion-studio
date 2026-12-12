const frames = [
  { title: "หายใจเข้า 4 วินาที", copy: "เปิดคลิปโค้ชชิ่งด้วยคำสั่งที่ทำตามได้ทันที", kind: "โค้ชชิ่ง · 9:16", bg: "#e8f1ff" },
  { title: "สามจุดที่ต้องจำ", copy: "การ์ดอินโฟกราฟิกถือตัวเลขไว้ครบ ไม่ให้ภาพ generative เขียนเลขมั่ว", kind: "วิดีโออธิบาย · 16:9", bg: "#e7f6ef" },
  { title: "ช่วงพูดของแขกรับเชิญ", copy: "พอดคาสต์ถูกตัดเป็นฉาก พร้อมซับไตเติลด้านล่าง", kind: "พอดคาสต์ · 1:1", bg: "#f7e8ee" },
];
let frame = 0;
const stage = document.getElementById("demo-stage");
setInterval(() => {
  frame = (frame + 1) % frames.length;
  const item = frames[frame];
  document.getElementById("demo-title").textContent = item.title;
  document.getElementById("demo-copy").textContent = item.copy;
  document.getElementById("demo-kind").textContent = item.kind;
  stage.style.background = item.bg;
}, 3200);

const modal = document.getElementById("auth-modal");
const form = document.getElementById("auth-form");
const nameField = document.getElementById("full-name");
let mode = "login";

function setMode(next) {
  mode = next;
  const register = mode === "register";
  document.getElementById("auth-title").textContent = register ? "สมัครใช้งาน" : "เข้าสู่ระบบ";
  document.getElementById("auth-submit").textContent = register ? "สร้างบัญชี" : "เข้าสู่ระบบ";
  document.getElementById("auth-switch").textContent = register ? "มีบัญชีแล้ว? เข้าสู่ระบบ" : "ยังไม่มีบัญชี? สมัคร";
  nameField.parentElement.hidden = !register;
  nameField.required = register;
  document.getElementById("auth-error").textContent = "";
  modal.classList.add("open");
}

document.querySelectorAll("[data-open-auth]").forEach((button) => {
  button.addEventListener("click", () => setMode(button.dataset.openAuth));
});
document.getElementById("auth-switch").addEventListener("click", () => setMode(mode === "login" ? "register" : "login"));
modal.addEventListener("click", (event) => {
  if (event.target === modal) modal.classList.remove("open");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form).entries());
  const path = mode === "register" ? "/api/auth/register" : "/api/auth/login";
  try {
    await window.edumotion.api(path, { method: "POST", body: JSON.stringify(data) });
    location.href = "/studio";
  } catch (error) {
    document.getElementById("auth-error").textContent = error.message;
  }
});

window.edumotion.api("/api/auth/me").then(() => {
  location.href = "/studio";
}).catch(() => {});
