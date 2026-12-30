"use strict";

const el = id => document.getElementById(id);
const views = [...document.querySelectorAll("[data-view]")];
let state, view = "referral", selected, busy = false;

function add(parent, tag, content, className = "") {
  const child = document.createElement(tag);
  child.textContent = content;
  child.className = className;
  parent.append(child);
  return child;
}

function notice(message, error = false) {
  el("status").classList.toggle("error", error);
  el("status").textContent = message;
}

function laneOf(p) {
  if (view === "all") return p.referral ? "referral" : "sales";
  return view === "review" ? "sales" : view;
}

function options(select, labels, title) {
  const previous = select.value;
  select.replaceChildren();
  if (title) select.add(new Option(title, ""));
  for (const label of labels) select.add(new Option(label, label));
  if (labels.includes(previous)) select.value = previous;
}

function detail(p, lane) {
  const card = el("detail");
  card.replaceChildren();
  if (!p) return add(card, "p", "No matches. Try changing the filters.");
  const track = p[lane];
  add(card, "h2", p.name);
  add(card, "p", [p.title, p.company, p.degree].filter(Boolean).join(" · "));
  if (p.blocked) add(card, "p", "On hold across both tracks. No outreach.", "warning");
  if (p.board) add(card, "p", "Network snapshot · " + p.board.stage + " · " + p.board.match);
  if (p.review) add(card, "p", "Sent activity found. Review the sales stage before following up.", "warning");
  if (p.introducers.length) add(card, "p", "Known through · " + p.introducers.join(", "));
  if (p.activity.length) {
    add(card, "h3", "Activity");
    for (const label of new Set(p.activity)) {
      const n = p.activity.filter(a => a === label).length;
      add(card, "p", label + (n > 1 ? " × " + n : ""));
    }
  }
  for (const [key, name] of [["referral", "Referral"], ["sales", "Sales"]]) {
    if (!p[key]) continue;
    const tab = add(card, "button", name + " · " + p[key].stage);
    tab.setAttribute("aria-pressed", String(key === lane));
    tab.onclick = () => { if (!busy) detail(p, key); };
  }
  if (!track) return;
  if (track.category) add(card, "h3", track.category);
  if (track.evidence) add(card, "p", track.evidence);
  if (track.note) add(card, "p", "Latest note · " + track.note);
  if (p.blocked) return;
  if (track.next) add(card, "p", (track.due || "Next") + " · " + track.next);
  if (!state.editable) return;
  const form = el("editor").content.firstElementChild.cloneNode(true);
  const fields = form.elements;
  options(fields.stage, state.stages[lane].filter(s => s !== "Hold"));
  fields.stage.value = track.stage;
  fields.next.value = track.next;
  fields.due.value = track.due;
  fields.stage.onchange = () => {
    const closed = ["Closed","Won","Lost","DoNotContact"].includes(fields.stage.value);
    fields.next.disabled = fields.due.disabled = closed;
  };
  fields.stage.onchange();
  form.onsubmit = async event => {
    event.preventDefault();
    if (busy) return;
    const action = {type: "stage", id: p.id, lane, ...Object.fromEntries(new FormData(form))};
    if (action.due && !action.next.trim()) return notice("Add a next step for the due date.", true);
    if (action.stage === "DoNotContact" && !confirm("Block both tracks for this person?")) return;
    await load(action);
  };
  card.append(form);
}

function render(reset = false) {
  el("mode").textContent = [state.backend, state.projection].filter(Boolean).join(" · ");
  const group = key => state.people.filter(p => key === "all" || p[key]);
  for (const button of views) {
    button.querySelector("b").textContent = group(button.dataset.view).length;
    button.setAttribute("aria-pressed", String(button.dataset.view === view));
  }
  const pool = group(view);
  const track = p => p[laneOf(p)];
  const stage = p => p.blocked ? "On hold" : track(p)?.stage || "No track";
  if (reset) {
    const labels = fn => [...new Set(pool.map(fn).filter(Boolean))].sort();
    options(el("category"), labels(p => track(p)?.category), "All categories");
    options(el("stage"), labels(stage), "All stages");
  }
  const query = el("query").value.trim().toLowerCase();
  const matches = pool.filter(p =>
    (!el("degree").value || p.degree === el("degree").value) &&
    (!el("category").value || track(p)?.category === el("category").value) &&
    (!el("stage").value || stage(p) === el("stage").value) &&
    [p.name, p.title, p.company, track(p)?.category].join(" ").toLowerCase().includes(query));
  const active = matches.find(p => p.id === selected) || matches[0];
  selected = active?.id;
  el("count").textContent = matches.length + " of " + pool.length + " people";
  el("list").replaceChildren();
  for (const p of matches) {
    const button = add(el("list"), "button", "", "contact");
    button.setAttribute("aria-pressed", String(p === active));
    const who = add(button, "span", "");
    add(who, "strong", p.name);
    add(who, "small", [p.degree, track(p)?.category, p.company].filter(Boolean).join(" · "));
    add(button, "span", stage(p), p.blocked ? "badge warning" : "badge");
    button.onclick = () => {
      if (busy) return;
      el("list").querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      selected = p.id;
      detail(p, laneOf(p));
    };
  }
  detail(active, active && laneOf(active));
}

async function load(action) {
  busy = true;
  const submit = document.querySelector(".primary");
  if (submit) submit.disabled = true;
  try {
    const response = await fetch(action ? "/api/action" : "/api/state", action ? {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({revision: state.revision, action})
    } : {});
    const data = await response.json();
    if (!response.ok) {
      // A stale revision would fail every retry. Show the saved state instead.
      if (action && response.status === 409) {
        const fresh = await fetch("/api/state");
        if (fresh.ok) {
          state = await fresh.json();
          render(true);
        }
      }
      return notice(data.error, true);
    }
    state = data;
    notice(action ? "Update saved · " + state.backend : "");
    if (!action && !data.people.some(p => p.referral)) view = "all";
    render(true);
  } catch {
    notice("Could not confirm the workspace state. Reload before retrying.", true);
  } finally {
    busy = false;
    if (submit) submit.disabled = false;
  }
}

for (const button of views) button.onclick = () => {
  if (!state || busy) return;
  view = button.dataset.view;
  for (const field of ["degree", "category", "stage", "query"]) el(field).value = "";
  render(true);
};
for (const field of ["degree", "category", "stage", "query"]) {
  el(field).oninput = () => { if (state && !busy) render(); };
}
load();
