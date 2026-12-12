const root = document.documentElement;
const savedTheme = localStorage.getItem("edumotion-theme") || "light";
root.dataset.theme = savedTheme;

function toggleTheme() {
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  root.dataset.theme = next;
  localStorage.setItem("edumotion-theme", next);
}

async function api(url, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  const isForm = opts.body instanceof FormData;
  opts.headers = { ...(isForm ? {} : { "Content-Type": "application/json" }), ...(opts.headers || {}) };
  const response = await fetch(url, opts);
  const data = await response.json().catch(() => ({}));
  if (response.status === 401 && !document.body.dataset.public) {
    location.href = "/";
    throw new Error("กรุณาเข้าสู่ระบบ");
  }
  if (!response.ok) {
    const detail = data.detail;
    const message = typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : response.statusText;
    throw new Error(message || "คำขอไม่สำเร็จ");
  }
  return data;
}

async function bootShell() {
  const themeButton = document.querySelector("[data-theme-toggle]");
  if (themeButton) themeButton.addEventListener("click", toggleTheme);
  if (document.body.dataset.public) return;
  try {
    const me = await api("/api/auth/me");
    const slot = document.querySelector("[data-user]");
    if (slot) slot.textContent = me.full_name;
    document.querySelectorAll("[data-admin-link]").forEach((node) => {
      node.hidden = me.role !== "admin";
    });
    document.body.dataset.role = me.role;
  } catch (_error) {
    location.href = "/";
  }
    document.querySelector("[data-logout]")?.addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" });
    location.href = "/";
  });
  window.dispatchEvent(new Event("edumotion-ready"));
}

document.addEventListener("DOMContentLoaded", bootShell);
window.edumotion = { api, toggleTheme };
