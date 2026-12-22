const skillsEl = document.getElementById("skills");
const selectedEl = document.getElementById("selected");
const resultsEl = document.getElementById("results");
const roleCards = document.getElementById("roleCards");
const bridgeSkills = document.getElementById("bridgeSkills");
const statusEl = document.getElementById("status");
const toastEl = document.getElementById("toast");
const chosen = new Set();

function toast(message) {
  toastEl.textContent = message;
  toastEl.classList.add("show");
  setTimeout(() => toastEl.classList.remove("show"), 2600);
}

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

function renderSelected() {
  selectedEl.textContent = chosen.size
    ? `${chosen.size} selected: ${[...chosen].join(", ")}`
    : "No skills selected yet.";
}

async function loadSkills() {
  try {
    const data = await api("/api/skills");
    skillsEl.innerHTML = data.map(s =>
      `<button class="chip" data-skill="${escapeHtml(s.name)}">${escapeHtml(s.name)}</button>`
    ).join("");
    skillsEl.querySelectorAll(".chip").forEach(btn => {
      btn.addEventListener("click", () => {
        const skill = btn.dataset.skill;
        if (chosen.has(skill)) {
          chosen.delete(skill);
          btn.classList.remove("active");
        } else {
          chosen.add(skill);
          btn.classList.add("active");
        }
        renderSelected();
      });
    });
  } catch (e) {
    skillsEl.innerHTML = `<p>Could not load skills. Check your database configuration.</p>`;
    toast(e.message);
  }
}

async function checkHealth() {
  try {
    const data = await api("/api/health");
    statusEl.textContent = data.ok ? "● Database connected" : "● Database unavailable";
    statusEl.style.color = data.ok ? "var(--success)" : "var(--muted)";
  } catch {
    statusEl.textContent = "● Database unavailable";
  }
}

document.getElementById("recommendBtn").addEventListener("click", async () => {
  if (!chosen.size) {
    toast("Select at least one skill.");
    return;
  }
  const btn = document.getElementById("recommendBtn");
  btn.disabled = true;
  btn.textContent = "Tracing graph…";
  try {
    const data = await api("/api/recommend", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({skills: [...chosen]})
    });
    renderRoles(data.roles);
    bridgeSkills.innerHTML = data.bridgeSkills.length
      ? data.bridgeSkills.map(x => `<span class="chip active">${escapeHtml(x.skill)} · ${x.roleCount} roles</span>`).join("")
      : "<p>No bridge skills found yet.";
    resultsEl.classList.remove("hidden");
    document.getElementById("count").textContent = `${data.roles.length} roles found`;
    resultsEl.scrollIntoView({behavior:"smooth", block:"start"});
  } catch (e) {
    toast(e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Find my roles →";
  }
});

function renderRoles(roles) {
  roleCards.innerHTML = roles.map(r => `
    <article class="card">
      <h3>${escapeHtml(r.role)}</h3>
      <p>${escapeHtml(r.description || "")}</p>
      <div class="meta">Matched skills: ${r.matchedSkills}</div>
      <div class="meta">Companies</div>
      <div class="company-list">
        ${(r.companies || []).filter(Boolean).map(c => `<span class="badge">${escapeHtml(c)}</span>`).join("") || "<span class='meta'>No company data</span>"}
      </div>
      <div class="meta">Required skills: ${(r.requiredSkills || []).filter(Boolean).join(", ")}</div>
    </article>
  `).join("");
}

document.getElementById("searchBtn").addEventListener("click", doSearch);
document.getElementById("searchInput").addEventListener("keydown", e => {
  if (e.key === "Enter") doSearch();
});

async function doSearch() {
  const q = document.getElementById("searchInput").value.trim();
  if (!q) return;
  try {
    const data = await api(`/api/search?q=${encodeURIComponent(q)}`);
    const el = document.getElementById("searchResults");
    el.innerHTML = data.length ? data.map(x => `
      <div class="search-item">
        <div><strong>${escapeHtml(x.name)}</strong><div class="meta">${escapeHtml(x.description || "")}</div></div>
        <span class="type">${escapeHtml(x.type)}</span>
      </div>
    `).join("") : "<p>No matches found.</p>";
  } catch (e) {
    toast(e.message);
  }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#039;"
  }[c]));
}

renderSelected();
loadSkills();
checkHealth();
