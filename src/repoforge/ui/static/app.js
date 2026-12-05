// RepoForge trace UI. Plain JS, no dependencies. All data goes into the DOM through textContent (h() below),
// never through innerHTML, so nothing from a trace can run as markup.
"use strict";

const RUNG_GLYPH = { code: "C", search: "S", model: "M", person: "P", harbor: "H" };
let META = null;

// ---------- tiny DOM helper ----------
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "tip") { el.dataset.tip = v; }
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
const txt = (v) => (v === null || v === undefined ? "" : String(v));
const fmt = (n, d = 0) => (n === null || n === undefined || Number.isNaN(n) ? "–" : Number(n).toLocaleString(undefined, { maximumFractionDigits: d }));
const pct = (x) => (x === null || x === undefined ? "–" : (100 * x).toFixed(0) + "%");
const short = (s, n = 80) => { s = txt(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; };

// ---------- routing ----------
function route() {
  const raw = location.hash.replace(/^#\/?/, "") || "factory";
  const [view, qs] = raw.split("?");
  return { view, q: Object.fromEntries(new URLSearchParams(qs || "")) };
}
function link(view, q) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(q || {})) if (v !== undefined && v !== null && v !== "") p.set(k, v);
  const s = p.toString();
  return "#/" + view + (s ? "?" + s : "");
}
function apiKey(name, q) {
  const p = new URLSearchParams();
  for (const k of Object.keys(q || {}).sort()) { const v = q[k]; if (v !== undefined && v !== null && v !== "") p.set(k, v); }
  return name + "?" + p.toString();
}
async function api(name, q) {
  if (window.RF_DATA) {  // static export: every response is baked into data.js
    const key = apiKey(name, q);
    if (key in window.RF_DATA) return window.RF_DATA[key];
    throw new Error("not in this static snapshot (" + name + "): run `repoforge ui` for the live version");
  }
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(q || {})) if (v !== undefined && v !== null && v !== "") p.set(k, v);
  const r = await fetch("/api/" + name + "?" + p.toString());
  const j = await r.json();
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}

// ---------- help text ----------
function helpBox(step) {
  const hp = META && META.help[step];
  if (!hp) return null;
  return h("div", { class: "help" }, h("b", {}, step + ": "), hp.plain, h("div", { class: "muted small" }, hp.detail));
}
function stepTip(step) { const hp = META.help[step]; return hp ? step + ": " + hp.plain + "\n" + hp.detail : step; }

// ---------- filters ----------
const FILTERS = {
  runs: ["flow", "source"], trace: ["run", "flow", "kind", "step", "rung", "status", "reason"],
  calls: ["run", "flow", "step", "role", "model", "accepted", "cap", "reason", "template"],
  templates: ["run", "flow", "step", "role"], breaks: ["run", "flow", "rung"], break_units: ["run", "flow", "rung", "step", "reason", "first"],
  coverage: ["run", "flow"],
};
function options(name) {
  switch (name) {
    case "flow": return META.flows;
    case "run": return META.runs;
    case "step": return META.steps;
    case "rung": return META.rungs;
    case "status": return META.statuses;
    case "reason": return Object.keys(META.reasons).sort();
    case "kind": return ["attempt", "idea", "spec", "commit", "task", "mutant"];
    case "source": return ["backfill", "live"];
    case "accepted": case "cap": case "first": return ["1", "0"];
    default: return null;
  }
}
function drawFilters(view, q) {
  const form = document.getElementById("filters");
  form.replaceChildren();
  const names = FILTERS[view];
  if (!names) { form.hidden = true; return; }
  form.hidden = false;
  for (const name of names) {
    const opts = options(name);
    let input;
    if (opts && name !== "run") {
      input = h("select", { name }, h("option", { value: "" }, "any"), opts.map((o) => h("option", { value: o, selected: q[name] === o }, o)));
    } else {
      input = h("input", { name, value: q[name] || "", list: name === "run" ? "runlist" : null, size: name === "run" ? 34 : 14, placeholder: name === "run" ? "run id (comma-separated)" : "" });
    }
    form.append(h("label", {}, name, input));
  }
  if (names.includes("run")) form.append(h("datalist", { id: "runlist" }, META.runs.map((r) => h("option", { value: r }))));
  form.append(h("button", { type: "submit" }, "apply"), h("a", { href: link(view, {}) }, "clear"));
  form.onsubmit = (e) => {
    e.preventDefault();
    const nq = { ...q };
    for (const el of form.querySelectorAll("select,input[name]")) nq[el.name] = el.value;
    delete nq.offset;
    location.hash = link(view, nq);
  };
  for (const el of form.querySelectorAll("select")) el.onchange = () => form.requestSubmit();
}

// ---------- tooltip ----------
document.addEventListener("mouseover", (e) => {
  const t = e.target.closest("[data-tip]");
  const tip = document.getElementById("tip");
  if (!t) { tip.hidden = true; return; }
  tip.textContent = t.dataset.tip;
  tip.hidden = false;
});
document.addEventListener("mousemove", (e) => {
  const tip = document.getElementById("tip");
  if (tip.hidden) return;
  const x = Math.min(e.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
  const y = Math.min(e.clientY + 14, window.innerHeight - tip.offsetHeight - 8);
  tip.style.left = x + "px"; tip.style.top = y + "px";
});

// ---------- viewers ----------
function lineNumbered(text) {
  const lines = txt(text).split("\n");
  const pre = h("pre", { class: "view" });
  const g = h("div", { class: "ln" });
  lines.forEach((l, i) => { g.append(h("span", { class: "n" }, i + 1), h("span", {}, l || " ")); });
  pre.append(g);
  return pre;
}
function diffView(text) {
  const pre = h("pre", { class: "view" });
  for (const l of txt(text).split("\n")) {
    const cls = l.startsWith("+++") || l.startsWith("---") ? "d-hunk" : l.startsWith("+") ? "d-add" : l.startsWith("-") ? "d-del" : l.startsWith("@@") ? "d-hunk" : "";
    pre.append(h("div", { class: cls }, l || " "));
  }
  return pre;
}
function tableOf(rows) {
  const keys = [];
  for (const r of rows) for (const k of Object.keys(r)) if (!keys.includes(k)) keys.push(k);
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, keys.map((k) => h("th", {}, k)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, keys.map((k) => {
      const v = r[k];
      return h("td", {}, typeof v === "object" && v !== null ? h("code", {}, JSON.stringify(v)) : txt(v));
    }))))));
}
function findCaseArray(obj) {
  if (Array.isArray(obj) && obj.length && obj.every((x) => x && typeof x === "object" && !Array.isArray(x))) return obj;
  if (obj && typeof obj === "object") {
    for (const k of ["cases", "rows", "items", "rules"]) if (Array.isArray(obj[k]) && obj[k].length && typeof obj[k][0] === "object") return obj[k];
  }
  return null;
}
function viewer(art, text) {
  const name = txt(art.name || art.original_path);
  const kind = art.kind || "";
  const wrap = h("div", {});
  const looksDiff = kind === "patch" || /\.diff$|\.patch$/.test(name) || /^(diff --git|--- |\+\+\+ )/m.test(text.slice(0, 400));
  if (looksDiff) { wrap.append(diffView(text)); return wrap; }
  if (kind === "json" || kind === "case_table" || /\.json$/.test(name) || /^\s*[\[{]/.test(text)) {
    try {
      const obj = JSON.parse(text);
      const arr = findCaseArray(obj);
      const pretty = h("pre", { class: "view" }, JSON.stringify(obj, null, 2));
      if (arr) {
        const tbl = tableOf(arr);
        const tabs = h("div", { class: "tabs" });
        const body = h("div", {}, tbl);
        const b1 = h("button", { type: "button", class: "on" }, "table (" + arr.length + ")");
        const b2 = h("button", { type: "button" }, "JSON");
        b1.onclick = () => { b1.className = "on"; b2.className = ""; body.replaceChildren(tbl); };
        b2.onclick = () => { b2.className = "on"; b1.className = ""; body.replaceChildren(pretty); };
        tabs.append(b1, b2);
        wrap.append(tabs, body);
      } else wrap.append(pretty);
      return wrap;
    } catch (e) { /* not JSON: fall through */ }
  }
  if (/\.(py|ya?ml|toml|txt|log|sh)$/.test(name) || ["test", "ir", "spec", "prompt", "response", "log"].includes(kind)) {
    wrap.append(lineNumbered(text)); return wrap;
  }
  wrap.append(h("pre", { class: "view" }, text));
  return wrap;
}
function artifactBlock(a) {
  const body = h("div", {});
  const btn = h("button", { type: "button" }, "show");
  let open = false;
  btn.onclick = async () => {
    if (open) { body.replaceChildren(); btn.textContent = "show"; open = false; return; }
    btn.textContent = "loading…";
    try {
      const r = await api("artifact", { sha: a.sha256 });
      body.replaceChildren(viewer(a, r.text), r.cut ? h("div", { class: "muted small" }, "(cut for display)") : null);
      btn.textContent = "hide"; open = true;
    } catch (e) { body.replaceChildren(h("span", { class: "err" }, e.message)); btn.textContent = "show"; }
  };
  return h("div", {}, h("span", { class: "pill" }, a.role || "out"), " ", h("b", {}, txt(a.name)), " ",
    h("span", { class: "muted small" }, txt(a.kind), " · ", fmt(a.size), " B", a.original_path ? " · " + a.original_path : "", " · sha ", txt(a.sha256).slice(0, 10)),
    " ", btn, body);
}

// ---------- views ----------
async function viewRuns(main, q) {
  const { runs } = await api("runs", q);
  main.append(h("h2", {}, "Runs (" + runs.length + ")"),
    h("p", { class: "muted" }, "Every past run imported from disk (backfill) and every traced run (live). Completeness is the share of expected step records that exist, scaled by what the run never saved."));
  const tb = h("tbody", {});
  for (const r of runs) {
    const c = r.completeness || 0;
    tb.append(h("tr", {},
      h("td", {}, h("a", { href: link("trace", { run: r.run_id }) }, r.run_id), r.notes ? h("div", { class: "muted small" }, r.notes) : null),
      h("td", {}, txt(r.flow)), h("td", { class: "small" }, short(r.prompt_doc, 40)),
      h("td", { class: "small" }, short(r.label || r.worktree, 50), r.branch ? h("div", { class: "muted" }, r.branch + " " + txt(r.commit_sha).slice(0, 8)) : null),
      h("td", { class: "small" }, txt(r.started).slice(0, 16)),
      h("td", { class: "small" }, (r.models || []).join(", ")),
      h("td", { class: "num" }, fmt(r.units_in)), h("td", { class: "num" }, fmt(r.units)),
      h("td", { class: "num" }, fmt(r.accepted)), h("td", { class: "num" }, fmt(r.model_calls)), h("td", { class: "num" }, fmt(r.failures)),
      h("td", { tip: "missing: " + ((r.missing || []).join("; ") || "nothing named") + "\nredactions: " + fmt(r.redactions) },
        h("span", { class: "bar" }, h("span", { style: null, "data-w": c })), " ", pct(c)),
      h("td", {}, h("a", { href: link("breaks", { run: r.run_id }) }, "breaks"), " · ", h("a", { href: link("calls", { run: r.run_id }) }, "calls"))));
  }
  main.append(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {},
    ["run", "flow", "prompt doc", "where", "started", "models", "units in", "units", "accepted", "calls", "failures", "completeness", ""].map((x) => h("th", {}, x)))), tb)));
  for (const s of main.querySelectorAll("[data-w]")) s.style.width = (100 * Number(s.dataset.w)) + "%";
}

function cellGlyph(c) { return c.rungs.map((r) => RUNG_GLYPH[r] || "?").join("") || "·"; }

async function viewTrace(main, q) {
  if (!q.run && !q.flow) {
    main.append(h("h2", {}, "Trace"), h("p", {}, "Choose a run in the filter bar, or open one from ", h("a", { href: "#/runs" }, "Runs"), "."));
    return;
  }
  const d = await api("trace", q);
  main.append(h("h2", {}, "Trace: " + d.runs.join(", ")),
    h("p", { class: "muted" }, d.total + " units. One row per unit, one column per step. Colour = status, letter = rung (C code, S search, M model, P person, H Harbor). Hover for the reason, click for the step detail."),
    h("div", { class: "legend" }, ["pass", "fail", "reject", "skip", "error"].map((s) => h("span", {}, h("i", { class: "sw c-" + s }), s))));
  const steps = d.steps.length ? d.steps : META.steps;
  const multi = d.runs.length > 1;
  const thead = h("thead", {}, h("tr", {}, multi ? h("th", {}, "run") : null, h("th", {}, "unit"), h("th", {}, "kind"),
    steps.map((s) => h("th", { class: "step", tip: stepTip(s) }, s)), h("th", {}, "verdict")));
  const tb = h("tbody", {});
  for (const u of d.units) {
    tb.append(h("tr", { class: u.parent_id ? "child" : "" },
      multi ? h("td", { class: "small" }, u.run_id) : null,
      h("td", { class: "lbl", tip: u.unit_id + (u.grid_cell ? "\ncell " + u.grid_cell : "") }, txt(u.label)),
      h("td", { class: "small muted" }, u.kind),
      steps.map((s) => {
        const c = u.cells[s];
        if (!c) return h("td", { class: "cell" });
        const tip = s + ": " + c.status + " (" + c.n + " event" + (c.n > 1 ? "s" : "") + ", rung " + (c.rungs.join("+") || "?") + ")" +
          (c.reason_code ? "\n" + c.reason_code + ": " + txt(c.reason_text) : "");
        return h("td", { class: "cell c-" + c.status, tip }, h("a", { href: link("cell", { unit: u.unit_id, step: s }) }, cellGlyph(c)));
      }),
      h("td", { class: "small" }, txt(u.verdict))));
  }
  main.append(h("div", { class: "scroll" }, h("table", { class: "grid" }, thead, tb)));
  if (d.total > d.units.length) main.append(h("p", { class: "muted" }, "showing " + d.units.length + " of " + d.total));
  const hb = h("details", {}, h("summary", {}, "What each step means"));
  for (const s of steps) hb.append(helpBox(s));
  main.append(hb);
}

// Debug from here, for a step of a traced (often backfilled) run. A backfilled step rarely has its full inputs, so
// the debugger can restart only the units whose start it can rebuild: a local-flow attempt (its brief.json) and a
// Phase 3 spec (its spec file). The session starts at that unit's start, in test mode (the run's recorded model
// answers); step it to this step. Captured runs (Captured runs tab) start at the step itself.
function debugFromTrace(d) {
  const flow = d.run.flow;
  let unit = null;
  if ((flow === "localflow" || flow === "localflow-tuned") && d.unit.kind === "attempt") unit = d.unit;
  else if ((flow === "localflow" || flow === "localflow-tuned") && d.parent && d.parent.kind === "attempt") unit = d.parent;
  else if (flow === "phase3" && d.unit.kind === "spec") unit = d.unit;
  if (!unit) return h("span", { class: "muted small" }, "not re-runnable: this backfilled run does not keep the step's inputs (only local-flow attempts and Phase 3 specs can be restarted)");
  const btn = h("button", { type: "button" }, "Debug from here");
  btn.onclick = () => act("debug/create", { kind: "trace", unit_id: unit.unit_id, gate_mode: flow === "phase3" ? "pause" : "recorded", breakpoints: [] },
    (r) => { location.hash = link("dsession", { sid: r.sid }); });
  return h("span", {}, btn, h("span", { class: "muted small" }, " re-runnable from the start of " + unit.kind + " " + txt(unit.label) + " (backfill: the step's own inputs are not stored); step to " + d.step));
}

async function viewCell(main, q) {
  const d = await api("cell", q);
  const u = d.unit;
  main.append(h("h2", {}, d.step + " · " + txt(u.label)),
    h("div", { class: "small muted" }, "run ", h("a", { href: link("trace", { run: d.run.run_id }) }, d.run.run_id), " · unit ", u.unit_id, " · ", u.kind,
      u.grid_cell ? " · cell " + u.grid_cell : "", d.parent ? [" · parent ", h("a", { href: link("cell", { unit: d.parent.unit_id, step: d.step }) }, d.parent.label)] : null),
    helpBox(d.step));
  const st = d.status;
  main.append(h("dl", { class: "kv" },
    h("dt", {}, "status"), h("dd", { class: "s-" + st.status }, st.status + "  (" + Object.entries(st.counts).map(([k, v]) => v + " " + k).join(", ") + ")"),
    h("dt", {}, "reason"), h("dd", {}, st.reason_code ? [h("b", {}, st.reason_code), " — ", META.reasons[st.reason_code] || ""] : "–"),
    h("dt", {}, "rungs"), h("dd", {}, st.rungs.join(", ") || "–"),
    h("dt", {}, "re-run (text only)"), h("dd", {}, h("code", { class: "cmd" }, d.rerun)),
    h("dt", {}, "debug"), h("dd", {}, debugFromTrace(d))));
  main.append(h("h3", {}, "Events in this cell (" + d.events.length + ")"));
  for (const e of d.events) {
    main.append(h("div", { class: "ev", id: e.step_id },
      h("div", { class: "hd" }, h("b", { class: "s-" + e.status }, e.status), h("span", {}, txt(e.substep) || e.step), h("span", { class: "pill" }, txt(e.rung) || "?"),
        e.round !== null ? h("span", { class: "muted small" }, "round " + e.round) : null,
        e.duration_ms ? h("span", { class: "muted small" }, fmt(e.duration_ms / 1000, 1) + " s") : null,
        h("span", { class: "muted small" }, e.step_id)),
      h("div", { class: "bd" },
        e.reason_code || e.reason_text ? h("div", {}, h("b", {}, txt(e.reason_code)), " ", h("span", {}, txt(e.reason_text))) : null,
        Object.keys(e.metrics || {}).length ? h("details", {}, h("summary", {}, "metrics"), h("pre", { class: "view" }, JSON.stringify(e.metrics, null, 2))) : null,
        e.artifacts.length ? h("div", {}, e.artifacts.map(artifactBlock)) : h("div", { class: "muted small" }, "no artefacts recorded"))));
  }
  main.append(h("h3", {}, "Model calls for this step (" + d.calls.length + ")"));
  if (d.calls.length) main.append(callsTable(d.calls, false)); else main.append(h("p", { class: "muted" }, "none"));
  main.append(h("h3", {}, "This unit's steps, in order"));
  const tl = h("ol", {});
  for (const t of d.timeline) {
    tl.append(h("li", {}, h("a", { href: link("cell", { unit: u.unit_id, step: t.step }) }, t.step), " ", h("span", { class: "muted" }, txt(t.substep)), " ",
      h("span", { class: "s-" + t.status }, t.status), " ", h("span", { class: "pill" }, txt(t.rung) || "?"), t.reason_code ? " " + t.reason_code : ""));
  }
  main.append(tl);
  if (d.children.length) {
    main.append(h("h3", {}, "Child units (" + d.children.length + ")"),
      h("ul", {}, d.children.map((c) => h("li", {}, h("a", { href: link("trace", { run: d.run.run_id, kind: c.kind }) }, c.kind), " ", c.label,
        " ", h("a", { href: link("cell", { unit: c.unit_id, step: c.kind === "mutant" ? "mutants" : d.step }) }, "detail")))));
  }
  if (u.data && Object.keys(u.data).length) main.append(h("details", {}, h("summary", {}, "unit data"), h("pre", { class: "view" }, JSON.stringify(u.data, null, 2))));
}

function pins() { try { return JSON.parse(sessionStorage.getItem("pins") || "[]"); } catch (e) { return []; } }
function togglePin(id) {
  let p = pins();
  p = p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-2);
  sessionStorage.setItem("pins", JSON.stringify(p));
  render();
}
function callsTable(rows, showRun) {
  const p = pins();
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["", showRun ? "run" : null, "call", "step", "substep", "role", "model", "round", "tok in", "tok out", "cap", "parse", "accepted", "reason"].filter((x) => x !== null).map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((c) => h("tr", {},
      h("td", {}, h("button", { type: "button", class: "pin", onclick: () => togglePin(c.call_id), title: "pin to compare (two at most)" }, p.includes(c.call_id) ? "★" : "☆")),
      showRun ? h("td", { class: "small" }, c.run_id) : null,
      h("td", { class: "small" }, h("a", { href: link("call", { id: c.call_id }) }, c.call_id.split(":").pop())),
      h("td", {}, txt(c.step)), h("td", { class: "small" }, short(c.substep, 40)), h("td", {}, txt(c.role)), h("td", { class: "small" }, txt(c.model)),
      h("td", { class: "num" }, txt(c.round)), h("td", { class: "num" }, fmt(c.tokens_in)), h("td", { class: "num" }, fmt(c.tokens_out)),
      h("td", { class: c.hit_output_cap ? "s-fail" : "" }, c.hit_output_cap === null ? "–" : c.hit_output_cap ? "cap" : ""),
      h("td", {}, c.parse_ok === null ? "–" : c.parse_ok ? "ok" : h("span", { class: "s-fail" }, "no")),
      h("td", {}, c.accepted === null ? "–" : c.accepted ? h("span", { class: "s-pass" }, "yes") : h("span", { class: "s-fail" }, "no")),
      h("td", { tip: txt(c.reason_text) }, txt(c.reason_code), c.reason_text ? h("span", { class: "muted small" }, " " + short(c.reason_text, 70)) : null))))));
}

async function viewCalls(main, q) {
  const d = await api("calls", { ...q, limit: q.limit || 300 });
  const p = pins();
  main.append(h("h2", {}, "Model calls (" + fmt(d.total) + ")"),
    q.step ? helpBox(q.step) : null,
    h("p", { class: "muted" }, "Every call recorded for the filter. Accepted = code accepted the answer (checks, tests or replay). Pin two calls to diff them. ",
      p.length === 2 ? h("a", { href: link("diff", { a: p[0], b: p[1] }) }, "compare pinned calls →") : "(" + p.length + "/2 pinned)",
      " · ", h("a", { href: link("templates", { run: q.run, flow: q.flow, step: q.step, role: q.role }) }, "group by prompt template")));
  main.append(callsTable(d.calls, true));
  const off = Number(q.offset || 0), lim = d.limit;
  main.append(h("p", {}, off > 0 ? h("a", { href: link("calls", { ...q, offset: Math.max(0, off - lim) }) }, "← previous") : null, " ",
    off + lim < d.total ? h("a", { href: link("calls", { ...q, offset: off + lim }) }, "next →") : null, " ",
    h("span", { class: "muted" }, (off + 1) + "–" + Math.min(off + lim, d.total) + " of " + d.total)));
}

async function viewCall(main, q) {
  const c = await api("call", q);
  main.append(h("h2", {}, "Model call " + c.call_id),
    c.step ? helpBox(c.step) : null,
    h("dl", { class: "kv" },
      h("dt", {}, "run / unit"), h("dd", {}, h("a", { href: link("trace", { run: c.run_id }) }, c.run_id), " · ", c.unit_id ? h("a", { href: link("cell", { unit: c.unit_id, step: c.step || "" }) }, c.unit_id) : "–"),
      h("dt", {}, "step"), h("dd", {}, txt(c.step) + " · " + txt(c.substep) + " · role " + txt(c.role) + " · round " + txt(c.round)),
      h("dt", {}, "model"), h("dd", {}, txt(c.model) + "  " + JSON.stringify(c.params)),
      h("dt", {}, "tokens"), h("dd", {}, fmt(c.tokens_in) + " in / " + fmt(c.tokens_out) + " out · " + (c.hit_output_cap ? "HIT OUTPUT CAP" : "below cap") + " · " + fmt((c.duration_ms || 0) / 1000, 1) + " s"),
      h("dt", {}, "validator"), h("dd", {}, txt(c.validator) || "–"),
      h("dt", {}, "verdict"), h("dd", {}, c.accepted === null ? "not judged / unknown" : c.accepted ? h("b", { class: "s-pass" }, "accepted") : h("b", { class: "s-fail" }, "rejected"),
        " · parse " + (c.parse_ok === null ? "–" : c.parse_ok ? "ok" : "failed") + " · status " + txt(c.status)),
      h("dt", {}, "failed check"), h("dd", {}, c.reason_code ? [h("b", {}, c.reason_code), " — ", txt(c.reason_help)] : "–", c.reason_text ? h("pre", { class: "view" }, c.reason_text) : null),
      h("dt", {}, "template"), h("dd", {}, h("a", { href: link("calls", { template: c.prompt_template_sha }) }, txt(c.prompt_template_sha).slice(0, 16))),
      h("dt", {}, "record"), h("dd", { class: "small" }, txt(c.record_path) || "–")),
    h("button", { type: "button", class: "pin", onclick: () => togglePin(c.call_id) }, pins().includes(c.call_id) ? "★ pinned" : "☆ pin to compare"));
  main.append(h("div", { class: "cols3" },
    h("div", {}, h("h3", {}, "System prompt"), c.system === null ? h("p", { class: "muted" }, "not recorded") : lineNumbered(c.system)),
    h("div", {}, h("h3", {}, "User prompt"), c.prompt === null ? h("p", { class: "muted" }, "not recorded") : lineNumbered(c.prompt)),
    h("div", {}, h("h3", {}, "Response"), c.response === null ? h("p", { class: "muted" }, "not recorded") : viewer({ name: "response", kind: "response" }, c.response))));
}

function lineDiff(a, b) {
  const A = txt(a).split("\n"), B = txt(b).split("\n");
  if (A.length * B.length > 4e6) return h("p", { class: "muted" }, "too long to diff in the browser");
  const n = A.length, m = B.length, L = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const pre = h("pre", { class: "view" });
  let i = 0, j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && A[i] === B[j]) { pre.append(h("div", {}, "  " + A[i])); i++; j++; }
    else if (j < m && (i === n || L[i][j + 1] >= L[i + 1][j])) { pre.append(h("div", { class: "d-add" }, "+ " + B[j])); j++; }
    else { pre.append(h("div", { class: "d-del" }, "- " + A[i])); i++; }
  }
  return pre;
}
async function viewDiff(main, q) {
  const [a, b] = await Promise.all([api("call", { id: q.a }), api("call", { id: q.b })]);
  main.append(h("h2", {}, "Compare calls"), h("p", {}, "− ", h("a", { href: link("call", { id: a.call_id }) }, a.call_id), "  vs  + ", h("a", { href: link("call", { id: b.call_id }) }, b.call_id)));
  for (const k of ["system", "prompt", "response"]) main.append(h("h3", {}, k), lineDiff(a[k], b[k]));
}

async function viewTemplates(main, q) {
  const d = await api("templates", q);
  main.append(h("h2", {}, "Prompt templates (" + d.templates.length + ")"),
    h("p", { class: "muted" }, "Calls grouped by template identity (role + system prompt + the user prompt's field tags + its answer-format text), per step, so a prompt change shows as a new row. Acceptance counts only calls whose verdict is known."));
  main.append(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["template", "role", "step", "flows", "models", "calls", "acceptance", "cap-hit", "mean tok in", "mean tok out", "first seen", "last seen"].map((x) => h("th", {}, x)))),
    h("tbody", {}, d.templates.map((t) => h("tr", {},
      h("td", {}, h("a", { href: link("calls", { template: t.template, role: t.role }) }, txt(t.template).slice(0, 12)), " ", h("a", { class: "small", href: link("call", { id: t.sample }) }, "sample")),
      h("td", {}, t.role), h("td", {}, txt(t.step)), h("td", { class: "small" }, txt(t.flows)), h("td", { class: "small" }, txt(t.models)),
      h("td", { class: "num" }, fmt(t.n)), h("td", { class: "num" }, pct(t.acceptance) + (t.judged ? " (" + t.accepted + "/" + t.judged + ")" : "")),
      h("td", { class: "num" }, pct(t.cap_rate)), h("td", { class: "num" }, fmt(t.mean_in)), h("td", { class: "num" }, fmt(t.mean_out)),
      h("td", { class: "small" }, txt(t.first_seen).slice(0, 16)), h("td", { class: "small" }, txt(t.last_seen).slice(0, 16))))))));
}

const PALETTE = ["#c62828", "#ef6c00", "#f9a825", "#6a1b9a", "#283593", "#00838f", "#2e7d32", "#ad1457", "#4e342e", "#546e7a"];
function colorFor(code) { let s = 0; for (const ch of txt(code)) s = (s * 31 + ch.charCodeAt(0)) >>> 0; return PALETTE[s % PALETTE.length]; }

async function viewBreaks(main, q) {
  const d = await api("breaks", q);
  main.append(h("h2", {}, "Where units break"),
    h("p", { class: "muted" }, "Per step: units that reached it, passed, and failed by reason (a cell's reason is its first failing event). Click a reason to list those units. " +
      d.units_with_failure + " units failed somewhere."));
  const tb = h("tbody", {});
  for (const f of d.funnel) {
    const stack = h("div", { class: "stack", tip: f.reasons.map(([r, n]) => n + "  " + r).join("\n") || "no failures" });
    const total = f.entered || 1;
    stack.append(h("span", { "data-w": f.passed / total, "data-c": "var(--pass)" }));
    for (const [r, n] of f.reasons) stack.append(h("span", { "data-w": n / total, "data-c": colorFor(r) }));
    stack.append(h("span", { "data-w": (f.rejected + f.skipped) / total, "data-c": "var(--skip)" }));
    tb.append(h("tr", {},
      h("td", { tip: stepTip(f.step) }, h("b", {}, f.step), h("div", { class: "muted small" }, short(META.help[f.step] && META.help[f.step].plain, 60))),
      h("td", { class: "num" }, fmt(f.entered)), h("td", { class: "num s-pass" }, fmt(f.passed)), h("td", { class: "num s-fail" }, fmt(f.failed)),
      h("td", { class: "num muted" }, fmt(f.rejected)), h("td", {}, stack),
      h("td", { class: "small" }, f.reasons.slice(0, 6).map(([r, n]) => h("div", {}, h("i", { class: "sw", "data-c": colorFor(r) }), " ",
        h("a", { href: link("break_units", { ...q, step: f.step, reason: r }) }, r), " " + n))),
      h("td", { class: "small" }, f.first_fail.slice(0, 4).map(([r, n]) => h("div", {}, h("a", { href: link("break_units", { ...q, step: f.step, reason: r, first: "1" }) }, r), " " + n)))));
  }
  main.append(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["step", "entered", "passed", "failed", "rejected", "", "failed by reason", "first failure of the unit"].map((x) => h("th", {}, x)))), tb)));
  main.append(h("h3", {}, "Code vs model: who produced each step's artefacts, and how many passed"));
  const rungs = META.rungs;
  main.append(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "step"), rungs.map((r) => h("th", { class: "num" }, r + " (passed / events)")))),
    h("tbody", {}, d.funnel.map((f) => h("tr", {}, h("td", {}, f.step), rungs.map((r) => {
      const x = f.rungs[r];
      return h("td", { class: "num" }, x ? fmt(x.passed) + " / " + fmt(x.events) + " (" + pct(x.passed / x.events) + ")" : "–");
    })))))));
  for (const s of main.querySelectorAll("[data-w]")) s.style.width = (100 * Number(s.dataset.w)) + "%";
  for (const s of main.querySelectorAll("[data-c]")) s.style.background = s.dataset.c;
}

async function viewBreakUnits(main, q) {
  const d = await api("break_units", q);
  main.append(h("h2", {}, "Units that failed at " + txt(q.step) + " for " + txt(q.reason) + (q.first === "1" ? " (first failure)" : "") + " — " + d.total),
    helpBox(q.step), q.reason ? h("p", { class: "muted" }, q.reason + ": " + (META.reasons[q.reason] || "")) : null);
  main.append(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["run", "unit", "reason", "text"].map((x) => h("th", {}, x)))),
    h("tbody", {}, d.units.map((u) => h("tr", {}, h("td", { class: "small" }, u.run_id),
      h("td", {}, h("a", { href: link("cell", { unit: u.unit_id, step: u.step }) }, txt(u.label) || u.unit_id)),
      h("td", {}, txt(u.reason_code)), h("td", { class: "small" }, short(u.reason_text, 160))))))));
}

async function viewCoverage(main, q) {
  const d = await api("coverage", q);
  main.append(h("h2", {}, "Coverage"), helpBox("replay"));
  main.append(h("h3", {}, "(d) What would unlock most"),
    h("p", { class: "muted" }, "Missing ops and bindings ranked by how many distinct non-encodable commits name them (latest record per commit). This is the to-do list for raising coverage."),
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", "kind", "item", "commits blocked", "failed specs using the op", "examples"].map((x) => h("th", {}, x)))),
      h("tbody", {}, d.unlock.map((u, i) => h("tr", {}, h("td", { class: "num" }, i + 1), h("td", {}, u.kind), h("td", {}, h("b", {}, u.item)), h("td", { class: "num" }, u.commits),
        h("td", { class: "num" }, txt(u.failed_specs_with_op)), h("td", { class: "small" }, u.examples.join(", "))))))));
  main.append(h("h3", {}, "(a) Ops × repository: how each op gets bound"),
    h("p", { class: "muted" }, "Per spec, every op of the spec is credited with the rung that compiled it (deterministic binding, search, model, or none)."),
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["op", "repo", "best", "deterministic", "search", "model", "none", "tasks", "commits", "anchors"].map((x) => h("th", {}, x)))),
      h("tbody", {}, d.matrix.map((m) => h("tr", {}, h("td", {}, h("b", {}, m.op)), h("td", {}, m.repo), h("td", {}, h("span", { class: "pill" }, m.best)),
        ["deterministic", "search", "model", "none"].map((k) => h("td", { class: "num" + (k === "none" && m[k] ? " s-fail" : "") }, m[k] || "")),
        h("td", { class: "num" }, m.tasks), h("td", { class: "num" }, m.commits), h("td", { class: "small" }, m.anchors.join(", "))))))));
  main.append(h("h3", {}, "(b) Replayed commits (" + d.replays.length + ")"),
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["commit", "era", "verdict", "faithful", "complete", "rung", "ops needed", "missing op", "missing binding", "class / note", "run"].map((x) => h("th", {}, x)))),
      h("tbody", {}, d.replays.map((r) => h("tr", {},
        h("td", {}, r.unit ? h("a", { href: link("cell", { unit: r.unit, step: "replay" }) }, txt(r.sha)) : txt(r.sha)), h("td", {}, txt(r.era)),
        h("td", { class: r.verdict === "encodable" ? "s-pass" : "" }, txt(r.verdict)), h("td", {}, r.faithful === undefined || r.faithful === null ? "–" : r.faithful ? "yes" : "no"),
        h("td", {}, r.complete === undefined || r.complete === null ? "–" : r.complete ? "yes" : "no"), h("td", {}, txt(r.rung)),
        h("td", { class: "small" }, (r.ops || []).join(", ")), h("td", { class: "small" }, (r.missing_ops || []).join(", ")), h("td", { class: "small" }, (r.missing_bindings || []).join(", ")),
        h("td", { class: "small" }, short([r.failure_class, r.note].filter(Boolean).join(": "), 120)), h("td", { class: "small muted" }, r.run_id)))))));
  main.append(h("h3", {}, "(c) Grid cells and accepted tasks"),
    h("p", { class: "muted" }, "Cells planned by the generation flows (task type / area / rule kind / API surface / rules), how many attempts targeted each and which were accepted."),
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["cell", "attempts", "accepted", "tasks"].map((x) => h("th", {}, x)))),
      h("tbody", {}, d.grid.map((g) => h("tr", {}, h("td", {}, g.cell), h("td", { class: "num" }, g.units), h("td", { class: "num" + (g.accepted ? " s-pass" : "") }, g.accepted), h("td", { class: "small" }, g.tasks.join(", "))))))));
  const accT = d.tasks.filter((t) => t.contract);
  main.append(h("p", { class: "muted" }, "Spec-compiled tasks with a contract: " + accT.length + " records (" + [...new Set(accT.map((t) => t.key))].join(", ") + ")."));
}

const VIEWS = { runs: viewRuns, trace: viewTrace, cell: viewCell, calls: viewCalls, call: viewCall, diff: viewDiff, templates: viewTemplates, breaks: viewBreaks, break_units: viewBreakUnits, coverage: viewCoverage };

async function render() {
  const { view, q } = route();
  const product = window.PRODUCT_VIEW && window.PRODUCT_VIEW(view);
  if (window.PRODUCT_CHROME) window.PRODUCT_CHROME(view, q);
  if (!product && !META) {
    try { META = await api("meta", {}); } catch (e) {
      document.getElementById("main").replaceChildren(h("p", { class: "err" }, "The developer views need the trace index (run `repoforge ui`): " + e.message));
      return;
    }
  }
  for (const a of document.querySelectorAll("#nav a")) a.classList.toggle("on", a.dataset.view === view || (view === "cell" && a.dataset.view === "trace") || (view === "call" && a.dataset.view === "calls") || (view.startsWith("d") && !["diff", "druns", "drun"].includes(view) && a.dataset.view === "debug") || (view === "drun" && a.dataset.view === "druns"));
  if (window.DEBUG_STOP) window.DEBUG_STOP();
  if (!product) drawFilters(view, q); else { const f = document.getElementById("filters"); f.hidden = true; f.replaceChildren(); }
  const main = document.getElementById("main");
  main.replaceChildren(h("p", { class: "muted" }, "Loading…"));
  const fn = VIEWS[view] || (window.EXTRA_VIEWS || {})[view];
  const out = h("div", {});
  try {
    if (!fn) throw new Error("no such view: " + view);
    await fn(out, q);
    main.replaceChildren(out);
    if (window.PRODUCT_AFTER) window.PRODUCT_AFTER(view, q, out);
  } catch (e) {
    main.replaceChildren(h("p", { class: "err" }, "Error: " + e.message));
  }
}

window.addEventListener("hashchange", render);
window.addEventListener("DOMContentLoaded", () => { render(); });
