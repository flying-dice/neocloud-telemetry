const detailPage = `<div class="page" data-name="detail">
  <div class="navbar"><div class="navbar-bg"></div><div class="navbar-inner"><div class="left"><a href="#" class="link back">Back</a></div><div class="title">Log</div></div></div>
  <div class="page-content details-view"></div></div>`;
const f7 = new Framework7({ el: "#app", theme: "ios", darkMode: "auto", routes: [{ path: "/log/", content: detailPage }] });
const view = f7.views.create(".view-main", { url: "/" });
const $ = selector => document.querySelector(selector);
const escape = text => String(text ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
const logs = new Map();
const cursors = new Map();
let selected = null;
let inFlight = false;
const maximum = 300;

async function readControl(path) {
  const response = await fetch(path, { method: "GET", credentials: "same-origin", cache: "no-store" });
  if (response.status === 401 || response.status === 403) throw new Error("This operator session cannot read the control API.");
  if (!response.ok) throw new Error("The node couldn’t return its logs.");
  return response.json();
}

function dayTime(value) {
  const d = new Date(value);
  return Number.isNaN(d.valueOf()) ? "" : d.toLocaleString();
}
function ordered() {
  return [...logs.values()].sort((a,b) => new Date(b.at).valueOf() - new Date(a.at).valueOf() || b.id - a.id);
}
function render() {
  const search = $("#search").value.trim().toLowerCase();
  const writer = $("#writer").value;
  const level = $("#level").value;
  const candidates = ordered().filter(line => (
    (!writer || writer === line.writer) &&
    (!level || level === line.level.toUpperCase()) &&
    `${line.message} ${line.writer} ${line.level}`.toLowerCase().includes(search)
  ));
  const items = candidates.map(line => `<li><a href="#" class="item-link item-content" data-key="${escape(line.key)}">
    <span class="item-inner"><span class="item-title-row"><span class="item-title">${escape(line.message)}</span>
      <span class="item-after">${escape(line.level.toUpperCase())}</span></span>
      <span class="item-text">${escape(line.writer)} · ${escape(dayTime(line.at))}</span>
    </span></a></li>`).join("");
  $(".logs-count").textContent = `Showing ${candidates.length} of ${logs.size} loaded logs`;
  $(".logs-list").innerHTML = items ? `<ul>${items}</ul>` : '<div class="block">No matching logs.</div>';
  for (const detail of document.querySelectorAll(".details-view")) {
    const key = selected?.key || "";
    if (detail.dataset.logKey === key) continue;
    detail.dataset.logKey = key;
    detail.innerHTML = selected ? `<div class="block-title block-title-large">${escape(selected.writer)}</div>
      <div class="list list-strong-ios list-inset-ios"><ul>
        <li class="item-content"><div class="item-inner"><div class="item-title">Level</div><div class="item-after">${escape(selected.level)}</div></div></li>
        <li class="item-content"><div class="item-inner"><div class="item-title">Time</div><div class="item-after">${escape(dayTime(selected.at))}</div></div></li>
        <li class="item-content"><div class="item-inner"><div class="item-title">Node</div><div class="item-after">${escape(selected.node)}</div></div></li>
      </ul></div>
      <div class="block-title">Message</div><div class="block block-strong block-inset"><code class="log-detail-code">${escape(selected.message)}</code></div>
      <div class="block"><button type="button" class="button button-tonal" data-action="copy-details">Copy Details</button><span class="details-state" role="status"></span></div>`
      : '<div class="empty"><h2>Select a Log</h2><p>Choose a log to inspect its details.</p></div>';
  }
}
async function refresh() {
  if (inFlight || document.hidden) return;
  inFlight = true;
  try {
    const source = await readControl("/api/apps");
    const writers = Object.keys(source.apps || {}).sort();
    const active = $("#writer").value;
    $("#writer").innerHTML = '<option value="">All apps</option>' + writers.map(name => `<option value="${escape(name)}">${escape(name)}</option>`).join("");
    $("#writer").value = writers.includes(active) ? active : "";
    let refused = 0;
    for (let start = 0; start < writers.length; start += 6) {
      await Promise.all(writers.slice(start,start+6).map(async writer => {
        try {
          const after = cursors.get(writer) || 0;
          const response = await readControl(`/api/apps/${encodeURIComponent(writer)}/logs?after=${after}&limit=300`);
          for (const line of response.lines || []) {
            const key = `${writer}:${line.id}`;
            logs.set(key, { ...line, writer, key });
            cursors.set(writer, Math.max(cursors.get(writer) || 0, line.id));
          }
        } catch (error) { refused++; }
      }));
    }
    for (const line of ordered().slice(maximum)) logs.delete(line.key);
    $(".logs-error").textContent = refused ? `Couldn’t read logs from ${refused} ${refused === 1 ? "app" : "apps"}.` : "";
    $("#retry").hidden = !refused;
  } catch (error) {
    $(".logs-error").textContent = error.message;
    $("#retry").hidden = false;
  } finally {
    inFlight = false;
    render();
  }
}
$("#search").addEventListener("input", render);
$("#writer").addEventListener("change", render);
$("#level").addEventListener("change", render);
$("#retry").addEventListener("click", refresh);
document.addEventListener("click", async event => {
  const link = event.target.closest("[data-key]");
  if (link) {
    event.preventDefault();
    selected = logs.get(link.dataset.key);
    if (matchMedia("(max-width:899px)").matches) view.router.navigate("/log/");
    render();
  }
  const copy = event.target.closest('[data-action="copy-details"]');
  if (copy && selected) {
    const feedback = copy.parentElement.querySelector(".details-state");
    try {
      await navigator.clipboard.writeText(JSON.stringify(selected, null, 2));
      feedback.textContent = "Copied details.";
    } catch (error) {
      feedback.textContent = "Couldn’t copy details.";
    }
  }
});
f7.on("pageAfterIn", render);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(refresh, 5000);
refresh();
