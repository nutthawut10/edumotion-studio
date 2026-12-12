const { api } = window.edumotion;
let current = null;
let engines = [];

const list = document.getElementById("project-list");
const scenesBox = document.getElementById("scenes");
const canvas = document.getElementById("canvas");
const errorBox = document.getElementById("studio-error");

function ratioClass(ratio) {
  return ratio === "9:16" ? "ratio-9-16" : ratio === "1:1" ? "ratio-1-1" : "ratio-16-9";
}

function showError(error) {
  errorBox.textContent = error?.message || "";
}

async function loadEngines() {
  const type = current?.content_type || "explainer";
  const duration = current?.content_type === "short_tip" ? 20 : 90;
  const data = await api(`/api/engines?content_type=${type}&duration=${duration}`);
  engines = data.engines;
  const select = document.getElementById("video-engine");
  select.innerHTML = engines.map((engine) => {
    const badge = engine.badge ? ` · ${engine.badge}` : "";
    return `<option value="${engine.id}">${engine.name} · $${engine.estimated_cost_usd}${badge}</option>`;
  }).join("");
  if (current) select.value = current.video_engine;
  describeEngine();
}

function describeEngine() {
  const id = document.getElementById("video-engine").value;
  const engine = engines.find((item) => item.id === id);
  const note = document.getElementById("engine-note");
  if (!engine) return;
  note.textContent = engine.renders_locally
    ? `${engine.description} เรนเดอร์บนเซิร์ฟเวอร์นี้ได้ทันที`
    : `${engine.description} ระบบคิดราคาให้แล้ว แต่การยิง API ของเจ้านี้ยังไม่เปิด จึงเรนเดอร์ไฟล์จริงได้กับ Hybrid Motion`;
}

async function refreshList() {
  const data = await api("/api/projects");
  list.innerHTML = data.projects.map((project) => `
    <button type="button" data-id="${project.id}" class="${current && current.id === project.id ? "active" : ""}">
      <strong>${project.title}</strong><br><span class="note">${project.content_type} · ${project.status}</span>
    </button>`).join("") || `<p class="note">ยังไม่มีโปรเจกต์</p>`;
  list.querySelectorAll("button").forEach((button) => {
    button.addEventListener("click", () => openProject(Number(button.dataset.id)));
  });
}

function renderScenes() {
  scenesBox.innerHTML = (current.scenes || []).map((scene, index) => `
    <article class="scene" data-index="${index}">
      <strong>ฉาก ${index + 1}</strong>
      <label>ข้อความบนจอ<input data-field="on_screen_text" value="${escapeAttr(scene.on_screen_text || "")}"></label>
      <label>บทพูด<textarea data-field="narration_text">${escapeText(scene.narration_text || "")}</textarea></label>
      <label>คำสั่งภาพ<textarea data-field="visual_prompt">${escapeText(scene.visual_prompt || "")}</textarea></label>
      <button class="ghost" type="button" data-preview="${scene.id || ""}">พรีวิวฉากนี้</button>
    </article>`).join("") || `<p class="note">กดสร้างบทจากเนื้อหาที่นำเข้า</p>`;
  scenesBox.querySelectorAll("[data-preview]").forEach((button) => {
    button.addEventListener("click", () => previewScene(button));
  });
}

function escapeAttr(value) {
  return String(value).replace(/"/g, "&quot;");
}
function escapeText(value) {
  return String(value).replace(/</g, "&lt;");
}

function collectScenes() {
  return [...scenesBox.querySelectorAll(".scene")].map((node) => ({
    narration_text: node.querySelector('[data-field="narration_text"]').value,
    on_screen_text: node.querySelector('[data-field="on_screen_text"]').value,
    visual_prompt: node.querySelector('[data-field="visual_prompt"]').value,
    duration_sec: 5,
  }));
}

async function openProject(id) {
  current = await api(`/api/projects/${id}`);
  document.getElementById("llm-provider").value = current.llm_provider || "local";
  document.getElementById("voice-id").value = current.voice_id || "th_female";
  document.getElementById("subtitle-style").value = current.subtitle_style || "minimal";
  setRatio(current.aspect_ratio || "16:9");
  await loadEngines();
  document.getElementById("video-engine").value = current.video_engine;
  describeEngine();
  renderScenes();
  paintCanvas(current.scenes?.[0]);
  const video = document.getElementById("result");
  if (current.output_video_url) {
    video.src = current.output_video_url;
    video.style.display = "block";
  } else {
    video.style.display = "none";
  }
  document.getElementById("bar").style.width = `${current.progress_percent || 0}%`;
  document.getElementById("step").textContent = current.current_step || current.status;
  await refreshList();
}

function paintCanvas(scene) {
  canvas.className = `canvas ${ratioClass(current?.aspect_ratio || "16:9")}`;
  if (scene?.asset_url) {
    canvas.innerHTML = `<img alt="" src="${scene.asset_url}">`;
    if (scene.audio_url) document.getElementById("voice").src = scene.audio_url;
    return;
  }
  canvas.innerHTML = `<div style="padding:18px"><strong>${scene?.on_screen_text || "ยังไม่มีภาพ"}</strong><p class="note">${scene?.narration_text || ""}</p></div>`;
}

function setRatio(ratio) {
  document.querySelectorAll("#ratio-seg button").forEach((button) => {
    button.classList.toggle("active", button.dataset.ratio === ratio);
  });
  if (current) current.aspect_ratio = ratio;
  canvas.className = `canvas ${ratioClass(ratio)}`;
}

async function saveSettings() {
  if (!current) return;
  current = await api(`/api/projects/${current.id}`, {
    method: "PATCH",
    body: JSON.stringify({
      llm_provider: document.getElementById("llm-provider").value,
      video_engine: document.getElementById("video-engine").value,
      aspect_ratio: document.querySelector("#ratio-seg button.active").dataset.ratio,
      voice_id: document.getElementById("voice-id").value,
      subtitle_style: document.getElementById("subtitle-style").value,
    }),
  });
}

document.getElementById("source-type").addEventListener("change", (event) => {
  const file = ["pdf", "audio"].includes(event.target.value);
  document.getElementById("file-label").hidden = !file;
});

document.getElementById("create-project").addEventListener("click", async () => {
  const form = document.getElementById("new-project");
  const data = new FormData(form);
  const sourceType = data.get("source_type");
  try {
    let project;
    if (sourceType === "pdf" || sourceType === "audio" || sourceType === "url" || sourceType === "text") {
      if (sourceType === "url") data.set("source_url", data.get("source_text"));
      project = await api("/api/projects/import", { method: "POST", body: data });
    } else {
      project = await api("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          title: data.get("title"),
          content_type: data.get("content_type"),
          source_type: "topic_prompt",
          source_content: data.get("source_text"),
        }),
      });
    }
    form.reset();
    await openProject(project.id);
  } catch (error) {
    document.getElementById("create-error").textContent = error.message;
  }
});

document.getElementById("make-script").addEventListener("click", async () => {
  if (!current) return;
  try {
    await saveSettings();
    current = await api(`/api/projects/${current.id}/script`, { method: "POST" });
    renderScenes();
    showError(current.warning ? new Error(current.warning) : null);
  } catch (error) {
    showError(error);
  }
});

document.getElementById("save-scenes").addEventListener("click", async () => {
  if (!current) return;
  try {
    await saveSettings();
    current = await api(`/api/projects/${current.id}/scenes`, {
      method: "PUT",
      body: JSON.stringify({ scenes: collectScenes() }),
    });
    renderScenes();
    showError();
  } catch (error) {
    showError(error);
  }
});

async function previewScene(button) {
  if (!current) return;
  try {
    await saveSettings();
    current = await api(`/api/projects/${current.id}/scenes`, {
      method: "PUT",
      body: JSON.stringify({ scenes: collectScenes() }),
    });
    const index = Number(button.closest(".scene").dataset.index);
    const scene = current.scenes[index];
    const made = await api(`/api/projects/${current.id}/scenes/${scene.id}/preview`, { method: "POST" });
    scene.asset_url = made.asset_url;
    scene.audio_url = made.audio_url;
    paintCanvas(scene);
    document.getElementById("voice").play().catch(() => {});
  } catch (error) {
    showError(error);
  }
}

document.getElementById("render-btn").addEventListener("click", async () => {
  if (!current) return;
  try {
    await saveSettings();
    current = await api(`/api/projects/${current.id}/scenes`, {
      method: "PUT",
      body: JSON.stringify({ scenes: collectScenes() }),
    });
    await api(`/api/projects/${current.id}/render`, { method: "POST" });
    watch(current.id);
  } catch (error) {
    showError(error);
  }
});

function watch(id) {
  const source = new EventSource(`/api/projects/${id}/stream`);
  source.onmessage = (event) => {
    const data = JSON.parse(event.data);
    document.getElementById("bar").style.width = `${data.progress_percent || 0}%`;
    document.getElementById("step").textContent = data.current_step || data.status;
    if (data.status === "completed" || data.status === "failed") {
      source.close();
      if (data.output_video_url) {
        const video = document.getElementById("result");
        video.src = data.output_video_url;
        video.style.display = "block";
      }
      if (data.error_message) showError(new Error(data.error_message));
      openProject(id);
    }
  };
}

document.getElementById("video-engine").addEventListener("change", describeEngine);
document.querySelectorAll("#ratio-seg button").forEach((button) => {
  button.addEventListener("click", () => setRatio(button.dataset.ratio));
});

async function bootStudio() {
  try {
    await loadEngines();
    await refreshList();
  } catch (error) {
    showError(error);
  }
}

bootStudio();
