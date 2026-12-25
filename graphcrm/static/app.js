"use strict";

const $ = id => document.getElementById(id);
const escapeText = value => String(value).replace(/[&<>"']/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const initials = name => name.split(" ").map(word => word[0]).slice(0, 2).join("");
const title = s => s[0].toUpperCase() + s.slice(1);
const paths = {
  reset: "M4 11a8 8 0 1 1 2 7 M4 5v6h6",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2",
  add: "M5 12h14 M12 5v14",
  graph: "M14 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M7 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M21 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M11 7l-5 9 M13 7l5 9 M8 18h8",
  pricing: "M3 3h9l9 9-9 9-9-9z M9 7a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0",
  security: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M9 12l2 2 4-4",
  demo: "M4 5h16v16H4z M8 3v4 M16 3v4 M4 10h16 M9 15l2 2 4-4",
  docs: "M5 3h10l4 4v14H5z M14 3v5h5 M9 12h6 M9 16h5",
  webinar: "M3 5h13v14H3z M16 10l5-3v10l-5-3",
};
const labels = {pricing:"Pricing", security:"Security", demo:"Demo request", docs:"Docs", webinar:"Webinar"};
const decisions = {eligible:"Eligible", queued:"Queued", blocked:"Blocked", simulated:"Simulated", review:"Review needed"};
const icon = (name, size = 16) => `<svg class="icon" width="${size}" height="${size}"
  viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"
  stroke-linecap="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
document.querySelectorAll("[data-icon]").forEach(el => { el.innerHTML = icon(el.dataset.icon); });

let state, selected, focus, historyOpen = false, busy = false, noticeTimer;
const current = () => state.accounts.find(a => a.id === selected);
const narrow = window.matchMedia("(max-width: 520px)");

function notice(message) {
  clearTimeout(noticeTimer);
  $("notice").textContent = message;
  $("notice").hidden = false;
  noticeTimer = setTimeout(() => { $("notice").hidden = true; }, 4000);
}

function matches(a) {
  const q = $("search").value.trim().toLowerCase();
  if (!a.name.toLowerCase().includes(q)) return false;
  switch ($("preset").value) {
    case "active": return new Set(a.events.map(e => e.person_id).filter(Boolean)).size >= 2;
    case "pricing": return a.events.some(e => e.kind === "pricing" && !e.person_id);
    case "review": return a.people.some(p => p.link === "inferred");
    case "ready": return a.people.some(p => p.decision === "eligible");
    case "queued": return a.people.some(p => p.decision === "queued");
    default: return true;
  }
}

function listAccounts() {
  if (!state) return;
  const results = state.accounts.filter(matches);
  $("total").textContent = results.length;
  $("accounts").innerHTML = results.map(a => `
    <button type="button" class="account" data-account="${escapeText(a.id)}" aria-current="${a.id === selected}">
      <span class="mark tint${a.name.charCodeAt(0) % 5}">${escapeText(initials(a.name))}</span>
      <span class="label"><strong>${escapeText(a.name)}</strong><small>${escapeText(a.industry)}</small></span>
      <span class="score">${a.score}</span>
    </button>`).join("") || '<p class="empty">No matching accounts. Try another filter.</p>';
}

function diagram(account) {
  const compact = narrow.matches;
  const w = compact ? 410 : 760, h = compact ? 440 : 530;
  const cx = w / 2, cy = h / 2, radius = compact ? 55 : 70;
  let lines = "", nodes = "";
  const group = (id, label, x, y) => `<g tabindex="0" role="button"
    aria-label="${escapeText(label)}" aria-pressed="${focus === id}" data-node="${escapeText(id)}"
    class="node ${focus === id ? "selected" : ""}" transform="translate(${x} ${y})">`;
  const link = (x, y, stroke, inferred = false) => {
    const bend = cx + (x - cx) * 0.56;
    lines += `<path d="M${cx} ${cy} C${bend} ${cy} ${bend} ${y} ${x} ${y}" fill="none"
      stroke="${stroke}" stroke-width="2" ${inferred ? 'stroke-dasharray="6 6"' : ""}/>`;
  };
  const kinds = Object.keys(labels).filter(k => account.events.some(e => e.kind === k));
  kinds.forEach((kind, i) => {
    const delta = i - (kinds.length - 1) / 2;
    const x = compact ? 67 : 172 + delta * delta * 13;
    const y = cy + delta * (compact ? 84 : 94);
    const count = account.events.filter(e => e.kind === kind).length;
    link(x, y, "#92adce");
    nodes += group(kind, `${labels[kind]}, ${count} event${count === 1 ? "" : "s"}`, x, y) + `
      <rect x="${compact ? -65 : -156}" y="-25" width="${compact ? 130 : 182}" height="${compact ? 74 : 50}" fill="transparent"/>
      <circle class="halo" r="24" fill="#fff" stroke="#b5c8e1" stroke-width="1.6"/>
      <g transform="translate(-11 -11)" stroke="#446591" fill="none" stroke-width="1.8" stroke-linejoin="round">
        <path d="${paths[kind]}"/></g>
      <text x="${compact ? 0 : -36}" y="${compact ? 43 : 5}" text-anchor="${compact ? "middle" : "end"}">${labels[kind]}</text>
      ${count > 1 ? `<circle cx="19" cy="-19" r="12" fill="#d8e7fa"/><text x="19" y="-14" text-anchor="middle">${count}</text>` : ""}
      </g>`;
  });
  account.people.forEach((p, i) => {
    const delta = i - (account.people.length - 1) / 2;
    const x = compact ? 338 : 566 - delta * delta * 24;
    const y = cy + delta * (compact ? 105 : Math.min(154, 390 / account.people.length));
    const inferred = p.link === "inferred";
    link(x, y, inferred ? "#cb9139" : "#63a493", inferred);
    nodes += group(p.id, `${p.name}, ${p.link}`, x, y) + `
      <rect x="${compact ? -66 : -32}" y="-32" width="${compact ? 132 : 220}" height="${compact ? 90 : 64}" fill="transparent"/>
      <circle class="halo" r="32" fill="#f9fbfa" stroke="transparent"/>
      <circle r="26" fill="${inferred ? "#ffefce" : "#d3ece3"}"/>
      <text class="initials" text-anchor="middle" y="6">${escapeText(initials(p.name))}</text>
      <text x="${compact ? 0 : 40}" y="${compact ? 50 : -2}" text-anchor="${compact ? "middle" : "start"}">${escapeText(p.name)}</text>
      ${compact ? "" : `<text class="note" x="40" y="18">${escapeText(p.title)}</text>`}
      </g>`;
  });
  nodes += group("score", `Intent score ${account.score}, view scoring details`, cx, cy) + `
    <circle class="halo" r="${radius+9}" fill="#e2f1ec" stroke="#b3d7ca"/>
    <circle r="${radius}" fill="#124e43"/>
    <text class="hub" text-anchor="middle" y="5">${account.score}</text>
    <text class="caption" text-anchor="middle" y="27">INTENT</text>
    </g>`;
  return `<svg class="diagram" role="group" aria-label="Account relationships" viewBox="0 0 ${w} ${h}">
    ${lines}${nodes}</svg>`;
}

function activity(account, events, showActor = false) {
  const fmt = new Intl.DateTimeFormat("en", {month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hourCycle:"h23",timeZone:"UTC"});
  return events.map(e => {
    const actor = account.people.find(p => p.id === e.person_id)?.name || "Anonymous";
    return `<div class="activity">
      <span class="mark">${icon(e.kind)}</span>
      <span class="label"><strong>${labels[e.kind]}</strong><small>${fmt.format(new Date(e.at))} UTC</small></span>
      ${showActor ? `<span class="tag">${escapeText(actor)}</span>` : ""}</div>`;
  }).join("") || "<p>No verified activity for this contact.</p>";
}

const stat = (key, value) => `<div class="stat"><span>${key}</span><b>${escapeText(value)}</b></div>`;
function inspector(a) {
  const p = a.people.find(p => p.id === focus);
  if (p) {
    const action = p.decision === "eligible" ? '<button class="primary" data-action="queue">Queue follow-up</button>'
      : p.decision === "queued" ? '<button class="primary" data-action="simulate">Simulate delivery</button>' : "";
    return `<h3>Contact details</h3>
      <div class="identity"><span class="avatar">${escapeText(initials(p.name))}</span>
        <div><h2>${escapeText(p.name)}</h2><p>${escapeText(p.title)}</p></div></div>
      <span class="tag ${p.link === "inferred" ? "review" : ""}">${title(p.link)} contact</span>
      <div class="section"><h3>Evidence</h3>
        ${stat("Source", p.source)}
        ${p.link === "inferred" ? stat("Mock confidence", Math.round(p.confidence * 100) + "%") : ""}
        ${stat("Email permission", title(p.permission))}
        ${stat("Requested a demo", p.requested ? "Yes" : "No")}
      </div>
      <div class="section">
        <div class="stat"><h3>Follow-up</h3><span class="tag ${p.decision}">${decisions[p.decision]}</span></div>
        <p>${escapeText(p.reason)}</p>${action}
        ${p.permission === "granted" ? '<button class="subtle withdraw" data-action="withdraw">Withdraw permission</button>' : ""}
      </div>
      <div class="section"><h3>Contact activity</h3>
        ${activity(a, a.events.filter(e => e.person_id === p.id))}</div>`;
  }
  if (Object.hasOwn(labels, focus)) {
    const events = a.events.filter(e => e.kind === focus);
    return `<h3>Activity details</h3><div class="identity"><span class="avatar">${icon(focus,22)}</span>
      <h2>${labels[focus]}</h2></div><p>${events.length} recorded · ${events.filter(e => !e.person_id).length} anonymous</p>
      <div class="section"><h3>Activity history</h3>${activity(a, events, true)}</div>`;
  }
  return `<h3>Account details</h3>
    <div class="identity"><h2>${escapeText(a.name)}</h2></div>
    ${stat("Intent score", a.score + " / " + state.score_cap)}<p>${escapeText(a.score_detail)}</p>
    <div class="section"><h3>Engagement</h3>
      ${stat("Verified contacts", a.people.filter(p => p.link === "verified").length)}
      ${stat("Inferred contacts", a.people.filter(p => p.link === "inferred").length)}
      ${stat("Anonymous visits", a.events.filter(e => !e.person_id).length)}
      <p>Activity changes the account score. Each contact’s permission is checked separately.</p></div>
    <div class="section"><h3>Recent activity</h3>${activity(a, a.events.slice(0,5), true)}</div>`;
}

// An in-flight save owns the current revision. Navigation stays available.
function syncControls() {
  const atLimit = current().events.length >= state.event_limit;
  $("visit").disabled = busy || atLimit;
  $("visit").title = atLimit ? "Reset the demo to add more events" : "Simulate an anonymous visit";
  $("reset").disabled = busy;
  $("inspector").querySelectorAll("[data-action]").forEach(el => { el.disabled = busy; });
  $("saving").hidden = !busy;
}

function render() {
  if (!state) return;
  const a = current();
  $("backend").textContent = state.backend;
  $("name").textContent = a.name;
  $("stage").textContent = a.stage;
  $("company").textContent = `${a.industry}  ·  Owner ${a.owner}`;
  $("count").textContent = `${a.people.length} contacts · ${a.events.length} events`;
  listAccounts();
  $("map").setAttribute("aria-pressed", !historyOpen);
  $("log").setAttribute("aria-pressed", historyOpen);
  $("legend").hidden = historyOpen;
  $("surface").classList.toggle("grid", !historyOpen);
  $("surface").innerHTML = historyOpen ? `<div class="history">${activity(a, a.events, true)}</div>` : diagram(a);
  $("inspector").innerHTML = inspector(a);
  syncControls();
}

function selectAccount(id) {
  selected = id;
  focus = current().people[0]?.id || "score";
  $("inspector").scrollTop = $("surface").scrollTop = 0;
  render();
}

async function load() {
  const response = await fetch("/api/state");
  if (!response.ok) throw Error("Could not load the demo.");
  state = await response.json();
  selectAccount(state.accounts[0].id);
}

async function change(action) {
  if (!state || busy) return;
  busy = true;
  syncControls();
  const messages = {
    reset: "Demo restored.", visit: "Added an anonymous pricing visit.",
    withdraw: "Permission withdrawn. Follow-up blocked.",
    queue: "Queued locally. No email sent.", simulate: "Simulation complete. No email sent."
  };
  try {
    const response = await fetch("/api/action", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({revision:state.revision, action})});
    const next = await response.json();
    if (response.status === 409) await load();
    if (!response.ok) throw Error(next.error);
    state = next;
    if (action.type === "reset") {
      $("preset").value = "all";
      $("search").value = "";
      historyOpen = false;
      selectAccount(state.accounts[0].id);
      $("accounts").scrollTop = $("accounts").scrollLeft = 0;
    } else render();
    notice(messages[action.type]);
  } catch (err) { notice(err.message || "Please reload the demo."); }
  finally { busy = false; syncControls(); }
}

$("accounts").addEventListener("click", e => {
  const row = e.target.closest("[data-account]");
  if (row) selectAccount(row.dataset.account);
});
$("search").addEventListener("input", listAccounts);
$("preset").addEventListener("change", listAccounts);
$("map").onclick = () => { historyOpen = false; render(); };
$("log").onclick = () => { historyOpen = true; render(); };
$("reset").onclick = () => {
  $("confirm").returnValue = "cancel";
  $("confirm").showModal();
};
$("confirm").onclose = () => { if ($("confirm").returnValue === "ok") change({type:"reset"}); };
$("visit").onclick = () => change({type:"visit",account_id:selected});
$("inspector").onclick = e => {
  const action = e.target.closest("[data-action]");
  if (action) change({type:action.dataset.action,person_id:focus});
};

function selectNode(e) {
  const target = e.target.closest("[data-node]");
  if (!target) return;
  focus = target.dataset.node;
  $("inspector").scrollTop = 0;
  $("inspector").innerHTML = inspector(current());
  syncControls();
  $("surface").querySelectorAll("[data-node]").forEach(node => {
    node.setAttribute("aria-pressed", node === target);
    node.classList.toggle("selected", node === target);
  });
  if (window.matchMedia("(max-width:980px)").matches) $("inspector").scrollIntoView({block:"nearest"});
}
$("surface").onclick = selectNode;
$("surface").onkeydown = e => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    selectNode(e);
  }
};
narrow.addEventListener("change", render);
load().catch(() => { $("name").textContent = "Unable to load the demo. Reload to retry."; });
