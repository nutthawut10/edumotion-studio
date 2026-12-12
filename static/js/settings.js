const { api } = window.edumotion;

async function loadKeys() {
  const data = await api("/api/settings/keys");
  document.getElementById("voice").value = data.voice_id;
  document.getElementById("key-status").innerHTML = data.keys.map((key) =>
    `<p class="note">${key.provider}: ${key.saved ? "บันทึกแล้ว" : "ยังไม่มี"} <button class="ghost" type="button" data-clear="${key.provider}" ${key.saved ? "" : "disabled"}>ลบ</button></p>`
  ).join("");
  document.querySelectorAll("[data-clear]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/settings/keys/${button.dataset.clear}`, { method: "DELETE" });
      loadKeys();
    });
  });
}

document.getElementById("key-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget).entries());
  try {
    await api("/api/settings/keys", { method: "PUT", body: JSON.stringify(data) });
    event.currentTarget.reset();
    document.getElementById("key-error").textContent = "";
    loadKeys();
  } catch (error) {
    document.getElementById("key-error").textContent = error.message;
  }
});

document.getElementById("password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget).entries());
  try {
    await api("/api/auth/password", { method: "POST", body: JSON.stringify(data) });
    document.getElementById("password-error").textContent = "เปลี่ยนรหัสผ่านแล้ว";
    event.currentTarget.reset();
  } catch (error) {
    document.getElementById("password-error").textContent = error.message;
  }
});

document.getElementById("save-voice").addEventListener("click", async () => {
  await api("/api/settings/voice", { method: "PUT", body: JSON.stringify({ voice_id: document.getElementById("voice").value }) });
});

document.addEventListener("DOMContentLoaded", loadKeys);
