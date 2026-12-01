// Shared helpers used by every page.

// Escape text before putting it into HTML so database values can never
// run as code in the browser.
function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

// "13:05" -> "1:05 PM"
function formatTime(value) {
  if (!value) return "";
  const [h, m] = value.split(":").map(Number);
  const suffix = h >= 12 ? "PM" : "AM";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${hour}:${String(m).padStart(2, "0")} ${suffix}`;
}

function toMinutes(value) {
  const [h, m] = value.split(":").map(Number);
  return h * 60 + m;
}

function fromMinutes(total) {
  const h = Math.floor(total / 60);
  const m = total % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

// fetch() wrapper that always resolves to {ok, status, data} and never
// throws on an HTML error page or a network failure.
async function fetchJson(url, options = {}) {
  const init = { ...options };
  if (init.body && typeof init.body !== "string") {
    init.headers = { "Content-Type": "application/json", ...(init.headers || {}) };
    init.body = JSON.stringify(init.body);
  }
  try {
    const response = await fetch(url, init);
    let data = null;
    try { data = await response.json(); } catch (error) { data = null; }
    return { ok: response.ok, status: response.status, data };
  } catch (error) {
    return { ok: false, status: 0, data: { error: "Could not reach the server. Check your connection and try again." } };
  }
}

function errorText(result, fallback) {
  return (result.data && result.data.error) || fallback;
}

function showMessage(element, text, kind) {
  element.textContent = text;
  element.className = "message" + (kind ? ` ${kind}-message` : "");
  element.hidden = !text;
}

// Day name in campus time (San Diego), e.g. "Monday".
function campusToday() {
  return new Date().toLocaleDateString("en-US", { weekday: "long", timeZone: "America/Los_Angeles" });
}

function campusNowMinutes() {
  const parts = new Date().toLocaleTimeString("en-US", {
    hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "America/Los_Angeles",
  }).split(":").map(Number);
  return (parts[0] % 24) * 60 + parts[1];
}
