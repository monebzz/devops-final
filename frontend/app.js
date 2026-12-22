const TOKEN_KEY = "notes_jwt_token";
const THEME_KEY = "notes_theme";
let editingNoteId = null;
let currentPage = 1;
let totalPages = 1;
let toastTimer = null;

function initTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  const prefersDark =
    window.matchMedia &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
  const theme = saved || (prefersDark ? "dark" : "light");
  document.documentElement.setAttribute("data-theme", theme);
  updateThemeLabel(theme);
}

function updateThemeLabel(theme) {
  document.getElementById("theme-btn").textContent =
    theme === "dark" ? "Light" : "Dark";
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem(THEME_KEY, next);
  updateThemeLabel(next);
}

function toast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.className = isError ? "show error" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.className = "";
  }, 2800);
}

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

function authHeaders() {
  const token = getToken();
  return token
    ? { "Content-Type": "application/json", Authorization: `Bearer ${token}` }
    : { "Content-Type": "application/json" };
}

async function loadHealth() {
  const el = document.getElementById("api-status");
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    el.textContent = data.status === "ok" ? "Backend OK" : "Backend Error";
  } catch {
    el.textContent = "Backend unreachable";
  }
}

async function loadVisits() {
  const visitsEl = document.getElementById("visits");
  const hostEl = document.getElementById("host");
  try {
    const res = await fetch("/api/visits");
    const data = await res.json();
    visitsEl.textContent = `Total visits: ${data.visits}`;
    hostEl.textContent = `Served by container: ${data.host}`;
  } catch {
    visitsEl.textContent = "Total visits: DB not connected";
  }
}

async function loadStats() {
  const box = document.getElementById("stats-box");
  const chart = document.getElementById("category-chart");
  try {
    const res = await fetch("/api/stats");
    const s = await res.json();
    const cards = [
      ["Users", s.total_users],
      ["Notes", s.total_notes],
      ["Pinned", s.pinned || 0],
      ["Archived", s.archived || 0],
    ];
    box.innerHTML = cards
      .map(
        ([label, val]) =>
          `<div class="stat-card"><div class="stat-label">${label}</div><div class="stat-val">${val}</div></div>`
      )
      .join("");

    const entries = Object.entries(s.notes_per_category || {});
    const max = Math.max(1, ...entries.map(([, v]) => v));
    chart.innerHTML = entries
      .map(
        ([cat, count]) =>
          `<div class="bar-row"><span class="bar-label">${cat}</span>` +
          `<div class="bar-track"><div class="bar-fill" style="width:${Math.round(
            (count / max) * 100
          )}%"></div></div><span>${count}</span></div>`
      )
      .join("");
  } catch {
    box.innerHTML = "<p>Failed to load stats</p>";
  }
}

async function loadActivity() {
  if (!getToken()) return;
  const list = document.getElementById("activity-list");
  try {
    const res = await fetch("/api/activity", { headers: authHeaders() });
    if (!res.ok) return;
    const items = await res.json();
    if (!items.length) {
      list.innerHTML = "<li>No recent activity yet.</li>";
      return;
    }
    list.innerHTML = "";
    for (const item of items) {
      const li = document.createElement("li");
      li.textContent = `${item.action}: ${item.detail}`;
      list.appendChild(li);
    }
  } catch {
    list.innerHTML = "<li>Failed to load activity.</li>";
  }
}

function updateAuthUI() {
  const loggedIn = Boolean(getToken());
  document.getElementById("auth-section").classList.toggle("hidden", loggedIn);
  document.getElementById("notes-section").classList.toggle("hidden", !loggedIn);
  document.getElementById("logout-btn").classList.toggle("hidden", !loggedIn);
}

async function loadMeAndNotes() {
  if (!getToken()) {
    updateAuthUI();
    return;
  }
  const res = await fetch("/api/me", { headers: authHeaders() });
  if (!res.ok) {
    setToken(null);
    updateAuthUI();
    return;
  }
  updateAuthUI();
  await Promise.all([loadNotes(), loadActivity()]);
}

async function handleAuth(endpoint) {
  const username = document.getElementById("username").value.trim();
  const password = document.getElementById("password").value.trim();
  if (!username || !password) {
    toast("Username and password are required", true);
    return;
  }
  const res = await fetch(`/api/${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json();
  if (!res.ok) {
    toast(data.error || "Authentication failed", true);
    return;
  }
  setToken(data.token);
  updateAuthUI();
  toast(endpoint === "register" ? "Account created" : "Welcome back");
  await Promise.all([loadNotes(), loadStats(), loadActivity()]);
}

function logout() {
  setToken(null);
  editingNoteId = null;
  currentPage = 1;
  document.getElementById("notes-list").innerHTML = "";
  updateAuthUI();
  toast("Logged out");
}

async function loadNotes() {
  if (!getToken()) return;
  const q = encodeURIComponent(document.getElementById("search-input").value.trim());
  const cat = encodeURIComponent(document.getElementById("category-filter").value);
  const sort = encodeURIComponent(document.getElementById("sort-select").value);
  const archived = document.getElementById("archived-toggle").checked ? "true" : "false";
  const res = await fetch(
    `/api/notes?q=${q}&category=${cat}&sort=${sort}&archived=${archived}&page=${currentPage}&limit=6`,
    { headers: authHeaders() }
  );
  const listEl = document.getElementById("notes-list");
  if (!res.ok) {
    listEl.innerHTML = '<div class="empty">Failed to load notes.</div>';
    return;
  }
  const data = await res.json();
  const notes = data.items || [];
  totalPages = data.pages || 1;
  document.getElementById("page-info").textContent = `Page ${data.page} of ${totalPages}`;
  document.getElementById("page-prev").disabled = data.page <= 1;
  document.getElementById("page-next").disabled = data.page >= totalPages;

  listEl.innerHTML = "";
  if (!notes.length) {
    listEl.innerHTML = '<div class="empty">No notes yet. Create your first note above!</div>';
    return;
  }

  for (const note of notes) {
    const card = document.createElement("div");
    card.className = note.pinned ? "note-item pinned" : "note-item";

    const top = document.createElement("div");
    const meta = document.createElement("div");
    meta.className = "meta";

    const catBadge = document.createElement("span");
    catBadge.className = "badge";
    catBadge.textContent = note.category;
    meta.appendChild(catBadge);

    if (note.pinned) {
      const pBadge = document.createElement("span");
      pBadge.className = "badge accent";
      pBadge.textContent = "Pinned";
      meta.appendChild(pBadge);
    }
    if (note.tags) {
      for (const t of note.tags.split(",").map((s) => s.trim()).filter(Boolean)) {
        const tb = document.createElement("span");
        tb.className = "badge";
        tb.textContent = `#${t}`;
        meta.appendChild(tb);
      }
    }

    const h4 = document.createElement("h4");
    h4.textContent = note.title;
    const p = document.createElement("p");
    p.textContent = note.content;
    top.append(meta, h4, p);

    const actions = document.createElement("div");
    actions.className = "note-actions";

    const pinBtn = document.createElement("button");
    pinBtn.type = "button";
    pinBtn.className = "ghost sm pin-btn";
    pinBtn.textContent = note.pinned ? "Unpin" : "Pin";
    pinBtn.addEventListener("click", () => toggleNoteAction(note.id, "pin"));

    const archBtn = document.createElement("button");
    archBtn.type = "button";
    archBtn.className = "ghost sm archive-btn";
    archBtn.textContent = note.archived ? "Unarchive" : "Archive";
    archBtn.addEventListener("click", () => toggleNoteAction(note.id, "archive"));

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "ghost sm edit-btn";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => startEdit(note));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "danger sm delete-btn";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => deleteNote(note.id));

    actions.append(pinBtn, archBtn, editBtn, delBtn);
    card.append(top, actions);
    listEl.appendChild(card);
  }
}

async function toggleNoteAction(id, action) {
  const res = await fetch(`/api/notes/${id}/${action}`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (res.ok) {
    toast(action === "pin" ? "Pin updated" : "Archive updated");
    await Promise.all([loadNotes(), loadStats()]);
  }
}

function startEdit(note) {
  editingNoteId = note.id;
  document.getElementById("note-title").value = note.title;
  document.getElementById("note-content").value = note.content;
  document.getElementById("note-category").value = note.category;
  document.getElementById("note-tags").value = note.tags || "";
  document.getElementById("form-heading").textContent = "Edit Note";
  document.getElementById("add-note-btn").textContent = "Save Changes";
  document.getElementById("cancel-edit-btn").classList.remove("hidden");
}

function resetNoteForm() {
  editingNoteId = null;
  document.getElementById("note-title").value = "";
  document.getElementById("note-content").value = "";
  document.getElementById("note-category").value = "General";
  document.getElementById("note-tags").value = "";
  document.getElementById("form-heading").textContent = "Add Note";
  document.getElementById("add-note-btn").textContent = "Add Note";
  document.getElementById("cancel-edit-btn").classList.add("hidden");
}

async function saveNote() {
  const title = document.getElementById("note-title").value.trim();
  const content = document.getElementById("note-content").value.trim();
  const category = document.getElementById("note-category").value;
  const tags = document.getElementById("note-tags").value.trim();
  if (!title || !content) {
    toast("Title and content are required", true);
    return;
  }
  const url = editingNoteId ? `/api/notes/${editingNoteId}` : "/api/notes";
  const method = editingNoteId ? "PUT" : "POST";
  const res = await fetch(url, {
    method,
    headers: authHeaders(),
    body: JSON.stringify({ title, content, category, tags }),
  });
  const data = await res.json();
  if (!res.ok) {
    toast(data.error || "Could not save note", true);
    return;
  }
  toast(editingNoteId ? "Note updated" : "Note added");
  resetNoteForm();
  await Promise.all([loadNotes(), loadStats(), loadActivity()]);
}

async function deleteNote(id) {
  const res = await fetch(`/api/notes/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (res.ok) {
    toast("Note deleted");
    await Promise.all([loadNotes(), loadStats(), loadActivity()]);
  }
}

async function exportNotes() {
  const res = await fetch("/api/export", { headers: authHeaders() });
  if (!res.ok) {
    toast("Export failed", true);
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "notes.json";
  a.click();
  URL.revokeObjectURL(url);
  toast("Notes exported");
}

async function changePassword() {
  const old_password = document.getElementById("old-password").value.trim();
  const new_password = document.getElementById("new-password").value.trim();
  if (!old_password || !new_password) {
    toast("Enter current and new password", true);
    return;
  }
  const res = await fetch("/api/me/password", {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify({ old_password, new_password }),
  });
  const data = await res.json();
  if (!res.ok) {
    toast(data.error || "Password update failed", true);
    return;
  }
  document.getElementById("old-password").value = "";
  document.getElementById("new-password").value = "";
  toast("Password updated");
  loadActivity();
}

async function deleteAccount() {
  const res = await fetch("/api/me", {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (res.ok) {
    setToken(null);
    updateAuthUI();
    toast("Account deleted");
    loadStats();
  } else {
    toast("Could not delete account", true);
  }
}

function loadAll() {
  loadHealth();
  loadVisits();
  loadStats();
  loadMeAndNotes();
}

initTheme();
document.getElementById("theme-btn").addEventListener("click", toggleTheme);
document.getElementById("refresh-btn").addEventListener("click", loadAll);
document.getElementById("login-btn").addEventListener("click", () => handleAuth("login"));
document.getElementById("register-btn").addEventListener("click", () => handleAuth("register"));
document.getElementById("logout-btn").addEventListener("click", logout);
document.getElementById("add-note-btn").addEventListener("click", saveNote);
document.getElementById("cancel-edit-btn").addEventListener("click", resetNoteForm);
document.getElementById("search-input").addEventListener("input", () => {
  currentPage = 1;
  loadNotes();
});
document.getElementById("category-filter").addEventListener("change", () => {
  currentPage = 1;
  loadNotes();
});
document.getElementById("sort-select").addEventListener("change", () => {
  currentPage = 1;
  loadNotes();
});
document.getElementById("archived-toggle").addEventListener("change", () => {
  currentPage = 1;
  loadNotes();
});
document.getElementById("page-prev").addEventListener("click", () => {
  if (currentPage > 1) {
    currentPage -= 1;
    loadNotes();
  }
});
document.getElementById("page-next").addEventListener("click", () => {
  if (currentPage < totalPages) {
    currentPage += 1;
    loadNotes();
  }
});
document.getElementById("export-btn").addEventListener("click", exportNotes);
document.getElementById("change-password-btn").addEventListener("click", changePassword);
document.getElementById("delete-account-btn").addEventListener("click", deleteAccount);

loadAll();
