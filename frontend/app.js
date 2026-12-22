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

async function loadMessages() {
  const listEl = document.getElementById("msg-list");
  try {
    const res = await fetch("/api/messages");
    const messages = await res.json();
    listEl.innerHTML = "";
    for (const msg of messages) {
      const li = document.createElement("li");
      li.textContent = msg.text;
      listEl.appendChild(li);
    }
  } catch {
    listEl.innerHTML = "<li>Failed to load messages</li>";
  }
}

async function sendMessage() {
  const input = document.getElementById("msg-input");
  const text = input.value.trim();
  if (!text) return;
  const res = await fetch("/api/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (res.ok) {
    input.value = "";
    await loadMessages();
  }
}

function loadAll() {
  loadHealth();
  loadVisits();
  loadMessages();
}

document.getElementById("refresh-btn").addEventListener("click", loadAll);
document.getElementById("send-btn").addEventListener("click", sendMessage);

loadAll();
