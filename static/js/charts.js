function chartColors() {
  const dark = document.documentElement.dataset.theme === "dark";
  return {
    text: dark ? "#f5f5f7" : "#1c1c1e",
    grid: dark ? "rgba(255,255,255,.08)" : "rgba(0,0,0,.06)",
    blue: "#007AFF",
    green: "#34C759",
    orange: "#FF9500",
  };
}

async function draw() {
  const data = await window.edumotion.api("/api/analytics/overview");
  const colors = chartColors();
  const metrics = document.getElementById("metrics");
  const cards = [
    ["เครดิตคงเหลือ", data.credits_balance.toFixed(2)],
    ["แพ็กเกจ", data.plan_tier],
    ["คลิปที่เสร็จ", data.completed],
    ["CPU", `${data.health.cpu_percent.toFixed(0)}%`],
  ];
  metrics.innerHTML = cards.map(([label, value]) => `<article class="card metric"><span class="note">${label}</span><b>${value}</b></article>`).join("");

  const typeLabels = { explainer: "อธิบาย", podcast: "พอดคาสต์", coaching: "โค้ชชิ่ง", short_tip: "ทิปสั้น" };
  new Chart(document.getElementById("type-chart"), {
    type: "bar",
    data: {
      labels: data.by_type.map((row) => typeLabels[row.type] || row.type),
      datasets: [{ label: "โปรเจกต์", data: data.by_type.map((row) => row.count), backgroundColor: colors.blue, borderRadius: 8 }],
    },
    options: { plugins: { legend: { labels: { color: colors.text } } }, scales: { x: { ticks: { color: colors.text }, grid: { color: colors.grid } }, y: { ticks: { color: colors.text }, grid: { color: colors.grid }, beginAtZero: true } } },
  });
  new Chart(document.getElementById("cost-chart"), {
    type: "bar",
    data: {
      labels: data.cost_vs_views.map((row) => row.label),
      datasets: [
        { label: "ต้นทุน USD", data: data.cost_vs_views.map((row) => row.cost), backgroundColor: colors.orange, borderRadius: 8 },
        { label: "วิว", data: data.cost_vs_views.map((row) => row.views), backgroundColor: colors.green, borderRadius: 8 },
      ],
    },
    options: { plugins: { legend: { labels: { color: colors.text } } }, scales: { x: { ticks: { color: colors.text }, grid: { display: false } }, y: { ticks: { color: colors.text }, grid: { color: colors.grid }, beginAtZero: true } } },
  });

  const apis = data.health.apis.map((api) => `<li>${api.name} — ${api.mode}</li>`).join("");
  document.getElementById("health").innerHTML = `<h2>สุขภาพเครื่อง</h2><p class="note">RAM ${data.health.ram_percent.toFixed(0)}% · ที่ว่าง ${data.health.disk_free_gb} GB · ดิสก์ใช้ไป ${data.health.disk_percent.toFixed(0)}%</p><ul class="list">${apis}</ul>`;
}

document.addEventListener("DOMContentLoaded", () => {
  setTimeout(draw, 50);
});
