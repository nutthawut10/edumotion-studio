const { api } = window.edumotion;

async function load() {
  const [projects, schedules] = await Promise.all([api("/api/projects"), api("/api/schedules")]);
  const select = document.getElementById("schedule-project");
  select.innerHTML = projects.projects.map((project) => `<option value="${project.id}">${project.title}</option>`).join("");
  document.getElementById("feed-line").innerHTML = `ฟีด RSS: <a href="${schedules.podcast_feed}">${schedules.podcast_feed}</a>`;
  const box = document.getElementById("calendar");
  box.innerHTML = schedules.schedules.map((item) => `
    <article class="cal-item">
      <div><strong>${item.scheduled_time}</strong><div class="note">${item.platform}</div></div>
      <div><strong>${item.post_title}</strong><div class="note">${item.publish_status}${item.status_note ? " · " + item.status_note : ""}</div></div>
      <button class="ghost" type="button" data-del="${item.id}">ลบ</button>
    </article>`).join("") || `<p class="note">ยังไม่มีคิว</p>`;
  box.querySelectorAll("[data-del]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/schedules/${button.dataset.del}`, { method: "DELETE" });
      load();
    });
  });
}

document.getElementById("schedule-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  data.project_id = Number(document.getElementById("schedule-project").value);
  data.scheduled_time = new Date(data.scheduled_time).toISOString();
  try {
    await api("/api/schedules", { method: "POST", body: JSON.stringify(data) });
    form.reset();
    document.getElementById("schedule-error").textContent = "";
    load();
  } catch (error) {
    document.getElementById("schedule-error").textContent = error.message;
  }
});

document.addEventListener("DOMContentLoaded", load);
