const { api } = window.edumotion;

async function load() {
  if (document.body.dataset.role !== "admin") {
    document.getElementById("admin-root").innerHTML = `<p class="note">หน้านี้สำหรับผู้ดูแลระบบ</p>`;
    return;
  }
  const [users, jobs, pricing] = await Promise.all([
    api("/api/admin/users"),
    api("/api/admin/jobs"),
    api("/api/admin/pricing"),
  ]);
  const userRows = users.users.map((user) => `
    <tr>
      <td>${user.full_name}<br><span class="note">${user.email}</span></td>
      <td>${user.role} · ${user.plan_tier}${user.is_active ? "" : " · ปิด"}</td>
      <td><input data-credit="${user.id}" value="${user.credits_balance}" style="width:90px"></td>
      <td><button class="ghost" type="button" data-save-credit="${user.id}">บันทึกเครดิต</button></td>
    </tr>`).join("");
  const jobRows = jobs.jobs.map((job) => `
    <tr><td>${job.title}<br><span class="note">${job.owner}</span></td><td>${job.status} ${job.progress_percent}%</td><td>${job.current_step || job.error_message || ""}</td></tr>
  `).join("");
  const priceRows = pricing.pricing.map((row) => `
    <tr>
      <td>${row.name}</td>
      <td><input data-sec="${row.engine_id}" value="${row.cost_per_sec_usd}" style="width:90px"></td>
      <td><input data-flat="${row.engine_id}" value="${row.flat_cost_usd}" style="width:90px"></td>
      <td><button class="ghost" type="button" data-price="${row.engine_id}">บันทึก</button></td>
    </tr>`).join("");
  document.getElementById("admin-root").innerHTML = `
    <article class="card"><h2>สมาชิก</h2><table><thead><tr><th>คน</th><th>สิทธิ์</th><th>เครดิต</th><th></th></tr></thead><tbody>${userRows}</tbody></table></article>
    <article class="card section"><h2>คิวงาน</h2><table><thead><tr><th>งาน</th><th>สถานะ</th><th>ขั้นตอน</th></tr></thead><tbody>${jobRows}</tbody></table></article>
    <article class="card section"><h2>ต้นทุนเอนจิน (USD)</h2><table><thead><tr><th>เอนจิน</th><th>ต่อวินาที</th><th>ต่อคลิป</th><th></th></tr></thead><tbody>${priceRows}</tbody></table></article>`;

  document.querySelectorAll("[data-save-credit]").forEach((button) => {
    button.addEventListener("click", async () => {
      const id = button.dataset.saveCredit;
      const value = document.querySelector(`[data-credit="${id}"]`).value;
      await api(`/api/admin/users/${id}/credits`, { method: "POST", body: JSON.stringify({ credits_balance: Number(value) }) });
    });
  });
  document.querySelectorAll("[data-price]").forEach((button) => {
    button.addEventListener("click", async () => {
      const id = button.dataset.price;
      await api(`/api/admin/pricing/${id}`, {
        method: "PUT",
        body: JSON.stringify({
          cost_per_sec_usd: Number(document.querySelector(`[data-sec="${id}"]`).value),
          flat_cost_usd: Number(document.querySelector(`[data-flat="${id}"]`).value),
        }),
      });
    });
  });
}

document.addEventListener("edumotion-ready", load);
