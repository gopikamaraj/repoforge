// RepoForge step debugger (the Debug tab). Uses app.js's helpers: h(), api(), link(), viewer(), lineDiff(),
// diffView(), lineNumbered(), artifactBlock(), helpBox(). All data goes into the page as text (h() uses
// textContent), never as markup. POSTs carry the per-launch token from <meta name="rf-token">.
"use strict";

const TOKEN = (document.querySelector('meta[name="rf-token"]') || {}).content || "";
const STATUS_GLYPH = { pass: "✓", fail: "✗", error: "!", skip: "–", cancelled: "⊘", start: "•", pending: "·", running: "…", "paused-model": "?", stale: "~" };
let POLL = null;
// append children, skipping null / undefined / false (Element.append would print them as text)
function put(el, ...kids) { el.append(...kids.flat(Infinity).filter((k) => k !== null && k !== undefined && k !== false)); return el; }
window.DEBUG_STOP = () => { if (POLL) { clearInterval(POLL); POLL = null; } };

async function post(name, body) {
  const r = await fetch("/api/" + name, { method: "POST", headers: { "Content-Type": "application/json", "X-RepoForge-Token": TOKEN }, body: JSON.stringify(body) });
  let j = {};
  try { j = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
function flash(msg, bad) {
  const el = document.getElementById("flash") || document.body.appendChild(h("div", { id: "flash" }));
  el.textContent = msg; el.className = bad ? "bad" : "";
  el.hidden = false;
  setTimeout(() => { el.hidden = true; }, bad ? 9000 : 3500);
}
async function act(name, body, after) {
  try { const r = await post(name, body); if (after) after(r); else render(); }
  catch (e) { flash(e.message, true); }
}

// ---------- state values (tagged JSON from the codec) ----------
function plain(v) {
  if (Array.isArray(v)) return v.map(plain);
  if (v && typeof v === "object") {
    if ("$bytes" in v) return v.$bytes;
    if ("$b64" in v) return "(binary, " + v.$b64.length + " base64 chars)";
    if ("$path" in v) return v.$path;
    if ("$tuple" in v) return v.$tuple.map(plain);
    if ("$set" in v) return v.$set.map(plain);
    if ("$fset" in v) return v.$fset.map(plain);
    if ("$items" in v) return v.$items.map(([k, x]) => ({ key: plain(k), value: plain(x) }));
    if ("$model" in v) return plain(v.v);
    if ("$dc" in v) return plain(v.v);
    if ("$tree" in v) return { root: v.$tree.root, changed: v.$tree.changed };
    const o = {};
    for (const [k, x] of Object.entries(v)) o[k] = plain(x);
    return o;
  }
  return v;
}
function typeOf(v) {
  if (v && typeof v === "object" && !Array.isArray(v)) {
    if (v.$model) return v.$model.split(":").pop();
    if (v.$dc) return v.$dc.split(":").pop();
    if (v.$tree) return "edit overlay";
    if ("$bytes" in v) return "bytes";
    if (v.$path) return "path";
    if (v.$tuple) return "tuple";
    if (v.$set) return "set";
  }
  if (Array.isArray(v)) return "list (" + v.length + ")";
  return typeof v;
}
function valueView(raw) {
  const p = plain(raw);
  if (typeof p === "string") {
    if (/^(diff --git|--- |\+\+\+ )/m.test(p.slice(0, 500))) return diffView(p);
    return p.includes("\n") ? lineNumbered(p) : h("pre", { class: "view" }, p);
  }
  if (p && typeof p === "object" && p.changed && p.root) {
    return h("div", {}, h("div", { class: "muted small" }, "overlay on " + p.root), Object.entries(p.changed).map(([f, t]) => h("details", {}, h("summary", {}, f), lineNumbered(t))));
  }
  return viewer({ kind: "json", name: "value.json" }, JSON.stringify(p, null, 1));
}

// ---------- landing: sessions, starts, compare ----------
async function viewDebug(main, q) {
  const [{ sessions }, st] = await Promise.all([api("debug/sessions", {}), api("debug/starts", {})]);
  put(main, h("h2", {}, "Step debugger"),
    h("p", { class: "muted" }, "Step through either pipeline one step at a time: see each step's inputs and outputs, who produced them (code, search, model, Harbor), its verdict and why. Pause at model calls, edit, re-run, fork and compare. Sessions live in .repoforge/sessions/ on this machine."));
  const gm = h("select", { name: "gate" }, ["pause", "auto", "recorded"].map((m) => h("option", { value: m }, m === "pause" ? "pause at every model call" : m === "auto" ? "auto-send live" : "test mode: recorded responses (trace starts only)")));
  const sv = h("input", { type: "checkbox", name: "skipv" });
  const common = () => ({ gate_mode: gm.value, skip_validation: sv.checked });
  put(main, h("div", { class: "box" }, h("b", {}, "Session options "), h("label", {}, " model gate ", gm), h("label", {}, " ", sv, " skip Harbor validation")));

  // (1) spec
  const groups = {};
  for (const s of st.specs) (groups[s.group] = groups[s.group] || []).push(s);
  const sel = h("select", {}, Object.entries(groups).map(([g, xs]) => h("optgroup", { label: g }, xs.map((s) => h("option", { value: s.path, selected: s.path.endsWith("golden/conflicts-with.ir.yaml") }, s.id + "  (" + s.path + ")")))));
  const model = h("input", { type: "checkbox" });
  const f1 = h("div", { class: "box" }, h("h3", {}, "1 · From a spec (spec-compiled flow)"),
    h("p", { class: "muted small" }, "The 11 accepted task specs, the excluded ones, dev specs, golden specs and replay commits' specs. The spec is copied into the session, so edits never touch the repository."),
    sel, " ", h("label", {}, model, " --model (Phase 3 model rung)"), " ",
    h("button", { type: "button", onclick: () => act("debug/create", { kind: "spec", spec: sel.value, model: model.checked, ...common() }, (r) => { location.hash = link("dsession", { sid: r.sid }); }) }, "start"));
  put(main, f1);

  // (2) grid cell or planner
  const g = st.grid || {};
  const cellSel = {};
  const axes = { task_type: ["feature", "change"], area: g.areas || [], rule_kind: [...new Set((g.cells || []).map((c) => c.rule_kind))], api_surface: [...new Set((g.cells || []).map((c) => c.api_surface))], rule_count: [1, 2, 3] };
  const nx = g.next && g.next.cell;
  for (const [k, vals] of Object.entries(axes)) cellSel[k] = h("select", {}, vals.map((v) => h("option", { value: v, selected: nx && String(nx[k]) === String(v) }, v)));
  const tun = h("select", {}, ["none", "cases", "all"].map((t) => h("option", { value: t, selected: t === "all" }, "tuning " + t)));
  const seed = h("input", { size: 4, value: "0" });
  const cellBody = () => { const c = {}; for (const [k, s] of Object.entries(cellSel)) c[k] = k === "rule_count" ? Number(s.value) : s.value; return c; };
  put(main, h("div", { class: "box" }, h("h3", {}, "2 · From a grid cell (local flow, one attempt)"),
    g.error ? h("p", { class: "err small" }, g.error) : null,
    h("p", { class: "muted small" }, "The planner's next choice: " + (nx ? Object.values(nx).join(" / ") : "–")),
    Object.entries(cellSel).map(([k, s]) => h("label", {}, " " + k + " ", s)), " ", tun, " ", h("label", {}, " seed ", seed), " ",
    h("button", { type: "button", onclick: () => act("debug/create", { kind: "cell", cell: cellBody(), tuning: tun.value, seed: Number(seed.value || 0), ...common() }, (r) => { location.hash = link("dsession", { sid: r.sid }); }) }, "start this cell"), " ",
    h("button", { type: "button", onclick: () => act("debug/create", { kind: "planner", tuning: tun.value, seed: Number(seed.value || 0), ...common() }, (r) => { location.hash = link("dsession", { sid: r.sid }); }) }, "start the planner's next choice")));

  // (3) trace unit
  const filt = h("input", { placeholder: "filter (run, cell, task, verdict)", size: 40 });
  const usel = h("select", { size: 8, class: "wide" });
  const fill = () => {
    const f = filt.value.toLowerCase();
    usel.replaceChildren(...st.units.filter((u) => !f || JSON.stringify(u).toLowerCase().includes(f)).slice(0, 400).map((u) =>
      h("option", { value: u.unit_id }, (u.verdict || "") + "  " + u.unit_id + "  " + (u.cell || u.label || "") + (u.stage ? "  (ended at " + u.stage + ")" : "") + (u.task_id ? "  " + u.task_id : ""))));
  };
  filt.oninput = fill; fill();
  put(main, h("div", { class: "box" }, h("h3", {}, "3 · From a past trace run's unit"),
    h("p", { class: "muted small" }, "A local-flow attempt (Step 3b/3c) or a Phase 3 spec. The session starts with the same inputs (brief, seed, tuning, contracts, clone of that run) and shows the recorded output of each step next to the new one. In test mode the gate answers with that attempt's recorded responses, in order."),
    st.units.length ? null : h("p", { class: "err small" }, "No trace index: run `repoforge trace import --all` first."),
    filt, h("br"), usel, h("br"),
    h("button", { type: "button", onclick: () => { if (!usel.value) return flash("pick a unit", true); act("debug/create", { kind: "trace", unit_id: usel.value, ...common() }, (r) => { location.hash = link("dsession", { sid: r.sid }); }); } }, "start from this unit")));

  // sessions + compare
  const a = h("select", {}, sessions.map((s) => h("option", { value: s.sid }, s.sid)));
  const b = h("select", {}, sessions.map((s, i) => h("option", { value: s.sid, selected: i === 1 }, s.sid)));
  put(main, h("h3", {}, "Sessions (" + sessions.length + ")"),
    sessions.length > 1 ? h("p", {}, "Compare ", a, " with ", b, " ", h("button", { type: "button", onclick: () => { location.hash = link("dcompare", { a: a.value, b: b.value }); } }, "compare")) : null,
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["session", "flow", "start", "created", "forked from"].map((x) => h("th", {}, x)))),
      h("tbody", {}, sessions.map((s) => h("tr", {}, h("td", {}, h("a", { href: link("dsession", { sid: s.sid }) }, s.sid)), h("td", {}, s.flow),
        h("td", { class: "small" }, startText(s.start)), h("td", { class: "small" }, s.created), h("td", { class: "small" }, s.parent ? s.parent.sid + " @ " + s.parent.checkpoint : "")))))));
}
function startText(st) {
  if (!st) return "";
  if (st.kind === "spec") return "spec " + st.spec + (st.model ? " --model" : "");
  if (st.kind === "cell") return "cell " + Object.values(st.cell || {}).join("/");
  if (st.kind === "planner") return "planner's next choice";
  if (st.kind === "trace") return "trace unit " + st.unit_id;
  return JSON.stringify(st);
}

// ---------- the session ----------
// the rung that produced a step's output: from its run's metrics when it ran, else what the step can use
function RUNG(s, flow, last) {
  const r = last && last.metrics && last.metrics.rung ? String(last.metrics.rung) : "";
  if (r) return r.includes("llm") ? "M" : r.includes("search") ? "S" : "C";
  if (s.harbor) return "H";
  if (flow === "spec_compiled" && s.id === "reference") return "S";
  return s.model ? "M" : "C";
}
function sig(v) { return JSON.stringify([v.status, v.position, v.timeline.length, v.timeline.filter((t) => t.stale).length, v.pending && [v.pending.id, v.pending.state], v.gate_mode, v.skip_validation, v.breakpoints]); }

async function viewSession(main, q) {
  const v = await api("debug/session", { sid: q.sid });
  const live = v.timeline.filter((t) => !t.stale && t.n > 0);
  const byStep = {};
  for (const t of v.timeline) if (t.n > 0 && !t.step.startsWith("edit-")) (byStep[t.step] = byStep[t.step] || []).push(t);
  const lastOf = (id) => { const xs = live.filter((t) => t.step === id); return xs.length ? xs[xs.length - 1].n : null; };
  const selN = q.n !== undefined ? Number(q.n) : q.step ? lastOf(q.step) : (live.length ? live[live.length - 1].n : null);
  const sel = v.timeline.find((t) => t.n === selN && t.n > 0) || null;
  const selStep = sel && !sel.step.startsWith("edit-") ? v.steps.find((s) => s.id === sel.step) : v.steps.find((s) => s.id === (q.step || v.position)) || null;
  const running = v.status === "running" || v.status === "paused-model";

  // top bar
  const ctl = (action, extra) => act("debug/control", { sid: v.sid, action, ...(extra || {}) }, () => render());
  const auto = h("input", { type: "checkbox", checked: v.gate_mode === "auto", disabled: v.gate_mode === "recorded" });
  auto.onchange = () => act("debug/option", { sid: v.sid, key: "gate_mode", value: auto.checked ? "auto" : "pause" });
  const skipv = h("input", { type: "checkbox", checked: v.skip_validation });
  skipv.onchange = () => act("debug/option", { sid: v.sid, key: "skip_validation", value: skipv.checked });
  const selId = selStep ? selStep.id : null;
  put(main, h("div", { class: "topbar" },
    h("button", { type: "button", disabled: running || !v.position, onclick: () => ctl("step"), tip: "run the next step (" + (v.position || "end") + ")" }, "Step"),
    h("button", { type: "button", disabled: running || !v.position, onclick: () => ctl("breakpoint") }, "Run to breakpoint"),
    h("button", { type: "button", disabled: running || !v.position, onclick: () => ctl("first_failure") }, "Run to first failure"),
    h("button", { type: "button", disabled: running || !selId || !byStep[selId], onclick: () => ctl("rerun", { step: selId }), tip: "go back to before the selected step and run it again (later steps become stale)" }, "Re-run step"),
    h("button", { type: "button", disabled: running || !sel, onclick: () => act("debug/fork", { sid: v.sid, checkpoint: sel.checkpoint }, (r) => { location.hash = link("dsession", { sid: r.sid }); }), tip: "a new session from the checkpoint after the selected step" }, "Fork here"),
    h("a", { class: "btn", href: v.parent ? link("dcompare", { a: v.parent.sid, b: v.sid }) : link("debug", {}), tip: v.parent ? "compare with the session this one was forked from" : "pick two sessions on the Debug page" }, "Compare"),
    h("button", { type: "button", disabled: !running, onclick: () => ctl("cancel") }, "Cancel"),
    h("label", { tip: "send every model call without pausing" }, auto, " auto-send live"),
    h("label", {}, skipv, " skip validation"),
    h("span", { class: "info" }, h("b", {}, v.sid), " · ", v.flow_name, " · ", startText(v.start),
      v.parent ? [v.parent.relation === "debug from here" ? " · debug from here: " : " · forked from ",
        h("a", { href: v.parent.relation === "debug from here" ? link("drun", { sid: v.parent.sid, cp: v.parent.checkpoint }) : link("dsession", { sid: v.parent.sid }) }, v.parent.sid + (v.parent.relation === "debug from here" ? " " + v.parent.checkpoint : ""))] : null,
      " · ", h("span", { class: "st st-" + v.status }, v.status), " · next: ", h("b", {}, v.position || "end"),
      " · elapsed " + fmt(v.elapsed_s, 1) + " s · model " + fmt(v.model_s, 1) + " s", v.exit_code !== null && v.exit_code !== undefined ? " · exit " + v.exit_code : "",
      v.gate_mode === "recorded" ? h("span", { class: "pill" }, "test mode") : null)));
  if (v.message) put(main, h("pre", { class: "view err" }, v.message));

  // left: steps
  const left = h("div", { class: "dleft" });
  const loopOf = {};
  for (const lp of v.loops) for (const s of lp.steps) (loopOf[s] = loopOf[s] || []).push(lp.label);
  for (const s of v.steps) {
    const runs = byStep[s.id] || [];
    const last = runs.filter((t) => !t.stale).pop();
    const status = v.running_step === s.id ? (v.status === "paused-model" ? "paused-model" : "running") : last ? last.status : runs.length ? "stale" : "pending";
    const bp = h("input", { type: "checkbox", checked: v.breakpoints.includes(s.id), tip: "breakpoint: Run to breakpoint stops before this step" });
    bp.onchange = () => { const b = new Set(v.breakpoints); if (bp.checked) b.add(s.id); else b.delete(s.id); act("debug/option", { sid: v.sid, key: "breakpoints", value: [...b] }); };
    const row = h("div", { class: "srow" + (s.id === selId ? " on" : "") + (s.id === v.position ? " next" : "") },
      bp, h("span", { class: "glyph g-" + status, tip: status }, STATUS_GLYPH[status] || "·"), h("span", { class: "rung", tip: "rung: C code, S search, M model, H Harbor" }, RUNG(s, v.flow, last)),
      h("a", { href: link("dsession", { sid: v.sid, step: s.id }) }, s.name), s.id === v.position ? h("span", { class: "pill" }, "next") : null,
      loopOf[s.id] ? h("span", { class: "muted small", tip: "inside loop: " + loopOf[s.id].join(", ") }, " ⟲") : null);
    put(left, row);
    if (runs.length) {
      const ul = h("div", { class: "runs" });
      for (const t of runs) put(ul, h("div", { class: (t.stale ? "stale " : "") + (t.n === selN ? "on" : "") },
        h("a", { href: link("dsession", { sid: v.sid, n: t.n }) }, "#" + t.n), " ", h("span", { class: "s-" + t.status }, t.status), t.stale ? " (stale)" : "", t.seconds ? h("span", { class: "muted small" }, " " + fmt(t.seconds, 1) + "s") : null,
        t.reason_code ? h("span", { class: "small" }, " " + t.reason_code) : null));
      put(left, ul);
    }
  }
  const edits = v.timeline.filter((t) => t.step && t.step.startsWith("edit-"));
  if (edits.length) put(left, h("div", { class: "muted small" }, "edits: ", edits.map((t) => "#" + t.n + " " + t.step.slice(5)).join(", ")));

  // centre
  const centre = h("div", { class: "dcentre" });
  // right
  const right = h("div", { class: "dright" });
  put(main, h("div", { class: "dgrid" }, left, centre, right));

  await drawStep(centre, v, selStep, sel);
  await drawGate(right, v, selStep, sel);

  window.DEBUG_STOP();
  if (running) {
    const s0 = sig(v);
    POLL = setInterval(async () => {
      try {
        const nv = await api("debug/session", { sid: v.sid });
        if (sig(nv) !== s0) { if (!document.querySelector(".dright textarea:focus, .dcentre textarea:focus")) render(); }
        else refreshLog(v);
      } catch (e) { /* keep polling */ }
    }, 1500);
  }
}

async function refreshLog(v) {
  const box = document.getElementById("logbox");
  if (!box) return;
  const n = box.dataset.n;
  const d = await api("debug/log", { sid: v.sid, n });
  box.replaceChildren(logView(d));
}
function logView(d) {
  return h("div", {}, d.log ? h("pre", { class: "view tail" }, d.log.split("\n").slice(-60).join("\n")) : h("div", { class: "muted small" }, "nothing printed yet"),
    d.files.map((f) => h("details", { open: true }, h("summary", { class: "small" }, f.path), h("pre", { class: "view tail" }, f.tail))));
}

async function drawStep(c, v, step, sel) {
  if (!step) {
    if (sel && sel.step.startsWith("edit-")) { put(c, h("h3", {}, "Edit #" + sel.n), h("p", {}, txt(sel.reason_text))); return; }
    put(c, h("p", { class: "muted" }, v.position ? "Select a step on the left." : "The flow has ended."));
    return;
  }
  put(c, h("h2", {}, step.name, " ", h("span", { class: "pill" }, step.canonical), " ", sel ? h("span", { class: "muted small" }, "run #" + sel.n + (sel.stale ? " (stale)" : "")) : h("span", { class: "muted small" }, "not run yet")),
    helpBox(step.canonical),
    h("div", { class: "help" }, h("b", {}, "This step: "), step.explain),
    h("details", {}, h("summary", {}, "contract"), h("dl", { class: "kv" },
      h("dt", {}, "wraps"), h("dd", {}, step.wraps.map((w) => h("code", {}, w)).reduce((a, x) => a.length ? [...a, ", ", x] : [x], [])),
      h("dt", {}, "reads"), h("dd", {}, step.reads.join(", ") || "–"), h("dt", {}, "writes"), h("dd", {}, step.writes.join(", ") || "–"),
      h("dt", {}, "calls a model"), h("dd", {}, step.model ? "yes (through the gate)" : "no"),
      h("dt", {}, "loops"), h("dd", {}, step.loops || "none"), h("dt", {}, "pass / fail"), h("dd", {}, step.passes))));
  if (sel) {
    put(c, h("dl", { class: "kv" },
      h("dt", {}, "status"), h("dd", { class: "s-" + sel.status }, h("b", {}, sel.status), sel.seconds !== null ? "  " + fmt(sel.seconds, 1) + " s" : ""),
      h("dt", {}, "reason"), h("dd", {}, sel.reason_code ? [h("b", {}, sel.reason_code), " — ", (META.reasons[sel.reason_code] || "")] : "–", sel.reason_text ? h("pre", { class: "view" }, sel.reason_text) : null),
      Object.keys(sel.metrics || {}).length ? [h("dt", {}, "metrics"), h("dd", {}, h("pre", { class: "view" }, JSON.stringify(sel.metrics, null, 1)))] : null,
      sel.not_stored.length ? [h("dt", {}, "not checkpointed"), h("dd", { class: "err" }, sel.not_stored.join(", "))] : null));
  }
  // inputs (checkpoint before this run, or the current state for the next step) and outputs
  const before = sel ? prevCheckpoint(v, sel) : v.timeline.filter((t) => !t.stale).pop();
  const [ksIn, ksOut] = await Promise.all([before ? api("debug/state", { sid: v.sid, checkpoint: before.checkpoint }) : null, sel ? api("debug/state", { sid: v.sid, checkpoint: sel.checkpoint }) : null]);
  const running = v.status === "running" || v.status === "paused-model";
  const inputs = h("div", {});
  if (step.editable.includes("spec_yaml")) put(inputs, await specEditor(v, step, running));
  for (const k of [...new Set([...step.reads, ...step.editable.filter((x) => x !== "spec_yaml")])]) {
    const sha = ksIn && ksIn.keys[k];
    put(inputs, valueBlock(v, step, k, sha, !running && step.editable.includes(k)));
  }
  put(c, h("h3", {}, "Inputs" + (before ? " (checkpoint " + before.checkpoint + ")" : "")), inputs);
  if (sel) {
    const outs = h("div", {});
    for (const k of step.writes) put(outs, valueBlock(v, step, k, ksOut && ksOut.keys[k], false, ksIn && ksIn.keys[k]));
    put(c, h("h3", {}, "Outputs (checkpoint " + sel.checkpoint + ")"), outs);
    const sub = await api("debug/substeps", { sid: v.sid, n: sel.n });
    if (sub.substeps.length) put(c, h("h3", {}, "Rounds and sub-steps (" + sub.substeps.length + ")"), substepTable(sub.substeps));
    put(c, h("h3", {}, "Capture"), await captureBlock(v.sid, sel.checkpoint));
  }
  if (step.long || (sel && v.running_step === step.id)) {
    const n = sel ? sel.n : (v.timeline.length ? Math.max(...v.timeline.map((t) => t.n)) + (v.running_step === step.id ? 0 : 1) : 1);
    const box = h("div", { id: "logbox", "data-n": v.running_step === step.id ? Math.max(...v.timeline.map((t) => t.n)) + 1 : n });
    put(c, h("h3", {}, "Log tail"), box);
    try { box.replaceChildren(logView(await api("debug/log", { sid: v.sid, n: box.dataset.n }))); } catch (e) { box.textContent = e.message; }
  }
  // recorded run, same canonical step
  if (v.recorded) {
    const rec = await api("debug/recorded", { sid: v.sid });
    const evs = rec.steps[step.canonical] || [];
    put(c, h("h3", {}, "Recorded run: " + step.canonical + " (" + evs.length + " event" + (evs.length === 1 ? "" : "s") + ")"),
      evs.length ? h("div", {}, evs.map((e) => h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", { class: "s-" + e.status }, e.status), " ", txt(e.substep), " ", h("span", { class: "pill" }, txt(e.rung))),
        h("div", { class: "bd" }, e.reason_code ? h("div", {}, h("b", {}, e.reason_code), " ", txt(e.reason_text)) : null, e.artifacts.map((a) => artifactBlock(a)))))) : h("p", { class: "muted" }, "the recorded run has no " + step.canonical + " step"));
  }
}
function prevCheckpoint(v, sel) {
  const live = v.timeline.filter((t) => t.n < sel.n && (!t.stale || sel.stale));
  return live.length ? live[live.length - 1] : null;
}
function substepTable(rows) {
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", "sub-step", "status", "why", "details"].map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((r, i) => h("tr", {}, h("td", { class: "num" }, i + 1), h("td", {}, txt(r.name)), h("td", { class: "s-" + r.status }, r.status),
      h("td", { class: "small" }, short(txt(r.reason_text), 300)), h("td", { class: "small" }, h("code", {}, short(JSON.stringify(r.metrics), 200))))))));
}
function valueBlock(v, step, key, sha, editable, shaBefore) {
  const body = h("div", {});
  const head = h("div", { class: "vhead" }, h("b", {}, key), " ", sha ? h("span", { class: "muted small" }, sha.slice(0, 10)) : h("span", { class: "muted small" }, "(not set)"),
    shaBefore !== undefined && sha && shaBefore === sha ? h("span", { class: "pill" }, "unchanged") : null);
  if (!sha) return h("div", { class: "vbox" }, head);
  const show = h("button", { type: "button" }, "show");
  let open = false, raw = null;
  show.onclick = async () => {
    if (open) { body.replaceChildren(); show.textContent = "show"; open = false; return; }
    const r = await api("debug/value", { sid: v.sid, sha });
    raw = r.value;
    body.replaceChildren(h("div", { class: "muted small" }, typeOf(raw) + " · " + fmt(r.chars) + " chars"), r.cut ? h("pre", { class: "view" }, r.text) : valueView(raw));
    show.textContent = "hide"; open = true;
  };
  head.append(" ", show);
  if (editable) {
    const ed = h("button", { type: "button", tip: "edit this value; the step (and every later step) will run again from here" }, "edit");
    ed.onclick = async () => {
      const r = await api("debug/value", { sid: v.sid, sha });
      if (r.cut) return flash("too large to edit here", true);
      const ta = h("textarea", { class: "code", rows: 16 }, JSON.stringify(r.value, null, 1));
      const save = h("button", { type: "button" }, "save edit (" + step.id + " becomes the next step)");
      save.onclick = () => { let val; try { val = JSON.parse(ta.value); } catch (e) { return flash("not valid JSON: " + e.message, true); } act("debug/edit", { sid: v.sid, step: step.id, key, value: val }); };
      body.replaceChildren(h("p", { class: "muted small" }, "JSON as the checkpoint stores it. Keys that start with $ are type tags ($model, $dc, $bytes, $path, $tuple, $set); keep them."), ta, save);
    };
    head.append(" ", ed);
  }
  return h("div", { class: "vbox" }, head, body);
}
async function specEditor(v, step, running) {
  const d = await api("debug/input", { sid: v.sid });
  if (!d.spec) return h("div", {});
  const ta = h("textarea", { class: "code", rows: 18, disabled: running }, d.spec);
  const save = h("button", { type: "button", disabled: running }, "save spec and go back to " + step.id);
  save.onclick = () => act("debug/edit", { sid: v.sid, step: step.id, key: "spec_yaml", value: ta.value });
  return h("details", {}, h("summary", {}, h("b", {}, "spec (" + d.path + ", the session's copy)")), ta, save);
}

// ---------- right column: the model gate ----------
async function drawGate(r, v, step, sel) {
  const p = v.pending;
  if (p && p.state === "pending") {
    const sys = h("textarea", { class: "code", rows: 8 }, p.system);
    const usr = h("textarea", { class: "code", rows: 16 }, p.prompt);
    const par = {};
    const prow = h("div", { class: "params" });
    for (const k of ["temperature", "seed", "num_predict", "num_ctx"]) { par[k] = h("input", { size: 7, value: p.params[k] === null || p.params[k] === undefined ? "" : p.params[k] }); prow.append(h("label", {}, k + " ", par[k])); }
    const paste = h("textarea", { class: "code", rows: 6, placeholder: "paste a response here" });
    const dec = (action, extra) => act("debug/decide", { sid: v.sid, call: p.id, action, ...(extra || {}) });
    put(r, h("h3", {}, "Paused at a model call"),
      h("div", { class: "small" }, h("b", {}, p.role), " · step ", p.step, " · call ", p.id, " · model ", txt(p.model), " · think ", txt(p.params.think), " · candidate ", txt(p.params.candidate)),
      h("div", { class: "small muted" }, "prompt hash " + p.prompt_sha256.slice(0, 16)),
      h("div", { class: "gbtn" },
        h("button", { type: "button", class: "primary", onclick: () => dec("live") }, "Send live"),
        h("button", { type: "button", onclick: () => dec("edit", { system: sys.value, prompt: usr.value, params: Object.fromEntries(Object.entries(par).map(([k, el]) => [k, el.value])) }) }, "Send edited"),
        h("button", { type: "button", disabled: !p.recorded, tip: p.recorded ? "from " + p.recorded.source : "no past run answered this exact prompt", onclick: () => dec("recorded") }, "Use recorded"),
        h("button", { type: "button", onclick: () => { if (!paste.value) return flash("paste a response first", true); dec("paste", { text: paste.value }); } }, "Use pasted"),
        h("button", { type: "button", onclick: () => dec("cancel") }, "Cancel step")),
      h("h3", {}, "Parameters"), prow,
      h("h3", {}, "System prompt"), sys, h("h3", {}, "User prompt"), usr,
      p.recorded ? h("details", {}, h("summary", {}, "recorded response (" + p.recorded.source + ")"), h("pre", { class: "view" }, p.recorded.response)) : null,
      h("h3", {}, "Paste a response"), paste);
    return;
  }
  if (p && p.state === "sending") { put(r, h("h3", {}, "Sending to the model…"), h("div", { class: "small" }, p.role + " · " + p.id)); return; }
  // calls of the selected step
  const { calls } = await api("debug/calls", { sid: v.sid });
  const mine = step ? calls.filter((c) => c.step === step.id) : calls;
  put(r, h("h3", {}, "Model calls" + (step ? " at " + step.id : "") + " (" + mine.length + ")"));
  if (!mine.length) { put(r, h("p", { class: "muted small" }, step && step.model ? "none yet" : "this step does not call a model")); return; }
  const list = h("div", { class: "calllist" });
  const detail = h("div", {});
  for (const c of mine.slice(-60)) {
    const ok = c.check ? c.check.ok : null;
    put(list, h("div", {}, h("a", { href: "#", onclick: async (e) => { e.preventDefault(); detail.replaceChildren(await callDetail(v, c.id)); } }, c.role + " #" + c.n),
      " ", h("span", { class: "small" }, txt(c.action)), " ", c.parsed === false ? h("span", { class: "s-fail small" }, "unparsed") : null,
      ok === true ? h("span", { class: "s-pass small" }, " checks ok") : ok === false ? h("span", { class: "s-fail small" }, " checks failed") : null,
      c.error ? h("span", { class: "s-fail small" }, " " + short(c.error, 80)) : null));
  }
  put(r, list, detail);
  detail.replaceChildren(await callDetail(v, mine[mine.length - 1].id));
}
async function callDetail(v, id) {
  const c = (await api("debug/call", { sid: v.sid, id })).call;
  return h("div", {}, h("h3", {}, c.role + " #" + c.n + " · " + txt(c.action) + " · " + txt(c.state)),
    h("dl", { class: "kv" },
      h("dt", {}, "model"), h("dd", {}, txt(c.model) + " · " + fmt(c.seconds, 1) + " s · " + fmt(c.tokens_in) + " in / " + fmt(c.tokens_out) + " out"),
      h("dt", {}, "sent"), h("dd", {}, h("code", {}, JSON.stringify(c.sent || c.params))),
      h("dt", {}, "parsed"), h("dd", {}, c.parsed === null || c.parsed === undefined ? "–" : c.parsed ? "yes" : h("b", { class: "s-fail" }, "no")),
      h("dt", {}, "code's checks"), h("dd", {}, c.check ? (c.check.ok ? h("span", { class: "s-pass" }, "passed") : h("div", {}, h("b", { class: "s-fail" }, "failed:"), h("ul", {}, (c.check.problems || []).map((x) => h("li", {}, x))))) : "–"),
      c.error ? [h("dt", {}, "error"), h("dd", { class: "err" }, c.error)] : null),
    h("details", {}, h("summary", {}, "system prompt"), lineNumbered(c.system)),
    h("details", {}, h("summary", {}, "user prompt"), lineNumbered(c.prompt)),
    h("h3", {}, "Response"), c.response === null ? h("p", { class: "muted" }, "none") : viewer({ name: "response", kind: "response" }, c.response));
}

// ---------- compare two sessions ----------
async function viewCompare(main, q) {
  const d = await api("debug/compare", { a: q.a, b: q.b });
  put(main, h("h2", {}, "Compare sessions"), h("p", {}, "A ", h("a", { href: link("dsession", { sid: d.a }) }, d.a), "  vs  B ", h("a", { href: link("dsession", { sid: d.b }) }, d.b)),
    h("p", { class: "muted" }, "Each step's latest live run in each session. A written value that differs can be diffed."));
  const tb = h("tbody", {});
  for (const r of d.rows) {
    const cellOf = (x) => x ? h("td", {}, h("span", { class: "s-" + x.status }, x.status + " #" + x.n), x.reason_code ? h("div", { class: "small" }, x.reason_code) : null, x.reason_text ? h("div", { class: "small muted" }, short(x.reason_text, 140)) : null) : h("td", { class: "muted" }, "not run");
    const diffs = h("td", {});
    for (const [k, same] of Object.entries(r.same)) {
      const out = h("div", {});
      const sa = r.a && r.a.values[k], sb = r.b && r.b.values[k];
      const btn = h("button", { type: "button", disabled: same || !sa || !sb }, same ? k + ": same" : k + ": diff");
      btn.onclick = async () => {
        const [x, y] = await Promise.all([api("debug/value", { sid: d.a, sha: sa }), api("debug/value", { sid: d.b, sha: sb })]);
        const ta = typeof plain(x.value) === "string" ? plain(x.value) : JSON.stringify(plain(x.value), null, 1);
        const tb2 = typeof plain(y.value) === "string" ? plain(y.value) : JSON.stringify(plain(y.value), null, 1);
        out.replaceChildren(lineDiff(ta, tb2));
      };
      put(diffs, h("div", {}, btn, out));
    }
    put(tb, h("tr", {}, h("td", {}, h("b", {}, r.step), h("div", { class: "small muted" }, r.name)), cellOf(r.a), cellOf(r.b), diffs));
  }
  put(main, h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["step", "A", "B", "written values"].map((x) => h("th", {}, x)))), tb)));
}

// -- complete capture: a step's tree (sub-steps, decisions, commands, model calls, files), blobs on demand -------
function blobLink(ref, label) {
  if (!ref || !ref.sha) return h("span", { class: "muted small" }, ref && ref.secret ? "secret file: not read" : "–");
  const box = h("div", {});
  const btn = h("button", { type: "button", class: "small" }, (label || "show") + " (" + fmt(ref.size) + " B" + (ref.redacted ? ", redacted" : "") + (ref.stored === false ? ", not stored" : "") + ")");
  btn.onclick = async () => {
    const d = await api("debug/blob", { sha: ref.sha });
    box.replaceChildren(d.found ? (d.binary ? h("span", { class: "muted" }, "binary, " + fmt(d.size) + " B") : h("pre", { class: "view" }, d.text + (d.truncated ? "\n… (truncated)" : ""))) : h("span", { class: "muted" }, "not stored"));
  };
  return h("span", {}, btn, " ", h("code", { class: "small" }, ref.sha.slice(0, 12)), box);
}
function valueOf(x) {
  if (x && typeof x === "object" && x.$blob) return blobLink(x.$blob, x.$json ? "JSON" : "text");
  if (x && typeof x === "object" && x.$state) return h("span", { class: "muted small" }, "state key " + x.$state + " (in the checkpoint)");
  if (typeof x === "string") return x.length > 300 ? h("details", {}, h("summary", {}, x.slice(0, 120) + "…"), h("pre", { class: "view" }, x)) : h("code", {}, x);
  return h("pre", { class: "view small" }, JSON.stringify(x, null, 1));
}
function eventView(e) {
  if (e.kind && e.events !== undefined) return nodeView(e, false);
  const t = e.type;
  if (t === "command") {
    return h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", {}, "command"), " ", h("code", {}, e.argv.join(" ").slice(0, 300)),
      " ", h("span", { class: e.exit_code === 0 ? "s-pass" : "s-fail" }, "exit " + txt(e.exit_code)), " ", h("span", { class: "muted small" }, fmt(e.seconds, 2) + " s · cwd " + txt(e.cwd))),
      h("div", { class: "bd small" }, e.image ? h("div", {}, "image ", h("code", {}, e.image), " ", h("code", {}, txt(e.image_id).slice(0, 19))) : null,
        e.tool_version ? h("div", { class: "muted" }, e.tool_version) : null,
        e.env_overrides && e.env_overrides.length ? h("div", {}, "env overrides (names only): " + e.env_overrides.join(", ")) : null,
        e.stdout ? h("div", {}, "stdout ", blobLink(e.stdout)) : h("div", { class: "muted" }, "stdout: " + e.stdout_mode),
        e.stderr ? h("div", {}, "stderr ", blobLink(e.stderr)) : null, e.error ? h("div", { class: "err" }, e.error) : null));
  }
  if (t === "model_call") {
    return h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", {}, "model call"), " " + txt(e.role) + "-" + txt(e.n) + " ", h("span", { class: e.status === "ok" ? "s-pass" : "s-fail" }, txt(e.status)),
      " ", h("span", { class: "muted small" }, txt(e.model) + " · " + fmt(e.seconds, 1) + " s · " + txt(e.tokens_in) + "→" + txt(e.tokens_out) + " tok"),
      e.sent === false ? [" ", h("span", { class: "pill", tip: "answered without calling the model" }, txt(e.cost_basis || "not sent"))] : null),
      h("div", { class: "bd small" }, h("div", {}, "prompt ", blobLink(e.prompt)), h("div", {}, "response ", blobLink(e.response)),
        h("div", {}, "parameters ", valueOf(e.params)), h("div", {}, "parse: " + txt(e.parse)), e.error ? h("div", { class: "err" }, e.error) : null,
        e.checks && e.checks.length ? h("div", {}, "checks: ", e.checks.map((c) => h("div", { class: c.ok ? "s-pass" : "s-fail" }, c.ok ? "ok" : "failed", " ", valueOf(c.problems)))) : null));
  }
  if (t === "decision") {
    return h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", {}, "decision"), " ", h("code", {}, txt(e.kind)), " ", h("span", { class: "muted small" }, txt(e.why))),
      h("div", { class: "bd small" }, h("div", {}, "candidates ", valueOf(e.candidates)), e.chosen !== null && e.chosen !== undefined ? h("div", {}, "chosen ", valueOf(e.chosen)) : null));
  }
  if (t === "tests") {
    return h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", {}, "tests"), " " + txt(e.source) + " ", h("code", {}, JSON.stringify(e.counts))), h("div", { class: "bd small" }, valueOf(e.results)));
  }
  const rest = Object.fromEntries(Object.entries(e).filter(([k]) => k !== "type" && k !== "at"));
  return h("div", { class: "ev" }, h("div", { class: "hd" }, h("b", {}, txt(t))), h("div", { class: "bd small" }, valueOf(rest)));
}
function nodeView(n, open) {
  const kinds = {};
  for (const e of n.events) { const k = e.kind && e.events !== undefined ? "sub-step" : e.type; kinds[k] = (kinds[k] || 0) + 1; }
  return h("details", { class: "cnode", open: !!open },
    h("summary", {}, h("span", { class: "glyph g-" + n.status }, STATUS_GLYPH[n.status] || "·"), " ", h("b", {}, txt(n.kind)), " ", txt(n.name), " ",
      h("span", { class: "muted small" }, fmt(n.seconds, 2) + " s · " + Object.entries(kinds).map(([k, c]) => c + " " + k).join(", ") + " · " + n.reads.length + " read, " + n.writes.length + " written"),
      n.reason_code ? h("span", { class: "small" }, " " + n.reason_code) : null),
    n.reason_text ? h("pre", { class: "view small" }, n.reason_text) : null,
    Object.keys(n.inputs || {}).length ? h("div", { class: "small" }, h("b", {}, "inputs "), Object.entries(n.inputs).map(([k, x]) => h("div", {}, k + ": ", valueOf(x)))) : null,
    Object.keys(n.outputs || {}).length ? h("div", { class: "small" }, h("b", {}, "outputs "), Object.entries(n.outputs).map(([k, x]) => h("div", {}, k + ": ", valueOf(x)))) : null,
    n.reads.length ? h("details", {}, h("summary", { class: "small" }, "files read (" + n.reads.length + ")"), n.reads.map((r) => h("div", { class: "small" }, h("code", {}, r.path), " ", blobLink(r)))) : null,
    n.writes.length ? h("details", {}, h("summary", { class: "small" }, "files written (" + n.writes.length + ")"), n.writes.map((r) => h("div", { class: "small" }, h("code", {}, r.path), r.deleted ? " (deleted after)" : "", " ", blobLink(r)))) : null,
    n.events.map((e) => eventView(e)));
}
async function captureBlock(sid, checkpoint) {
  const d = await api("debug/capture", { sid, checkpoint });
  if (!d.tree) return h("p", { class: "muted" }, "no capture tree for this step (captured before complete capture, or capture was off)");
  const m = d.manifest;
  return h("div", {}, m.rerun ? h("div", { class: "help small" }, h("b", {}, "Re-run this step alone: "), h("code", {}, m.rerun.cli), " (starts from checkpoint ", h("code", {}, txt(m.from)), ")") : null,
    nodeView(d.tree, true));
}

async function viewRunsCaptured(main, q) {
  const d = await api("debug/runs", {});
  const rows = d.runs.filter((r) => (q.all ? true : r.kind === "run"));
  put(main, h("h2", {}, "Captured runs"), h("p", { class: "muted" }, "Every CLI command and research script runs as a captured session. Open one, pick any step, and Debug from here. ",
    h("a", { href: link("druns", q.all ? {} : { all: 1 }) }, q.all ? "only batch runs" : "show debug sessions too")));
  const t = h("table", { class: "tbl" }, h("tr", {}, ["session", "run", "status", "exit", "seconds", "captured", "verify", "tags"].map((x) => h("th", {}, x))));
  for (const r of rows) {
    const c = r.capture || {};
    put(t, h("tr", {}, h("td", {}, h("a", { href: link("drun", { sid: r.sid }) }, r.sid)), h("td", {}, r.type), h("td", {}, txt(r.status)), h("td", {}, txt(r.exit_code)), h("td", {}, fmt(r.seconds, 1)),
      h("td", { class: "small" }, Object.keys(c).length ? c.commands + " cmd · " + c.model_calls + " model · " + c.decisions + " dec · " + c.reads + " read" : "–"),
      h("td", { class: "small" }, r.verify ? r.verify.captured + "/" + r.verify.steps + " cap · " + r.verify.rerunnable + " rerun · " + r.verify.reproducible + " repro" : "–"),
      h("td", {}, (r.tags || []).join(", "))));
  }
  put(main, rows.length ? t : h("p", { class: "muted" }, "no captured runs yet"));
}

// a run page step's tooltip: what the step does (the flow's own definition, or the command's help / the script's
// docstring for a one-step entry point), how it passes or fails, and how it went in this run
function runStepTip(s) {
  const hp = s.help;
  const lines = [];
  if (!hp) lines.push(s.step + ": no step definition for flow " + txt(s.flow));
  else if (hp.what) lines.push(hp.name, hp.what, "", "As a step: " + hp.explain);
  else {
    const purpose = META && META.help && META.help[hp.canonical];
    lines.push(hp.name + (purpose ? "  (" + hp.canonical + ": " + purpose.plain + ")" : ""), hp.explain);
    if (hp.loops) lines.push("Loops: " + hp.loops);
    lines.push("Calls a model: " + (hp.model ? "yes, through the gate" : "no") + (hp.harbor ? " · Harbor validation (a debug session can skip it)" : ""));
  }
  if (hp && hp.passes) lines.push("Pass / fail: " + hp.passes);
  lines.push("", "This run: " + txt(s.status) + (s.seconds !== null && s.seconds !== undefined ? ", " + fmt(s.seconds, 1) + " s" : "") +
    (s.reason_code ? " · " + s.reason_code + (s.reason_text ? ": " + short(s.reason_text, 160) : "") : ""));
  return lines.join("\n");
}

async function viewRunCaptured(main, q) {
  const d = await api("debug/run", { sid: q.sid });
  const m = d.meta;
  const e = d.environment || {};
  put(main, h("h2", {}, "Run ", h("code", {}, m.sid)), h("p", {}, txt((m.entry || {}).path || (m.entry || {}).command || m.flow), " ", h("code", {}, (m.argv || []).join(" ")), " · ", txt(m.status), " · exit ", txt(m.exit_code), " · ", fmt(m.seconds, 1), " s",
    m.parent ? [" · parent ", h("a", { href: link("drun", { sid: m.parent.sid }) }, m.parent.sid)] : null),
    h("details", {}, h("summary", {}, "environment"), h("pre", { class: "view small" }, JSON.stringify({ repoforge: e.repoforge, targets: e.targets, python: e.python, platform: e.platform, key_packages: (e.packages || {}).key, env_vars: e.env_vars, models: d.models, tools: d.tools }, null, 1))));
  const sel = q.cp || null;
  const gm = h("select", { name: "fromgate" }, ["pause", "auto", "recorded"].map((x) => h("option", { value: x }, x === "pause" ? "pause at every model call" : x === "auto" ? "auto-send live" : "test mode: this run's recorded responses")));
  put(main, h("p", { class: "small" }, h("label", {}, "Debug from here: model calls in the new session ", gm)));
  const left = h("div", { class: "dleft" });
  for (const s of d.steps) {
    const btn = h("button", { type: "button", class: "small", disabled: !s.rerunnable, tip: s.rerunnable ? "a new debug session positioned before this step" : s.why_not }, "Debug from here");
    btn.onclick = () => act("debug/from-here", { sid: m.sid, checkpoint: s.checkpoint, gate_mode: gm.value }, (r) => { location.hash = link("dsession", { sid: r.sid }); });
    put(left, h("div", { class: "srow" + (s.checkpoint === sel ? " on" : "") + (s.nested ? " nested" : ""), tip: runStepTip(s) },
      h("span", { class: "glyph g-" + s.status }, STATUS_GLYPH[s.status] || "·"), " ",
      h("a", { href: link("drun", { sid: m.sid, cp: s.checkpoint }) }, (s.nested ? s.flow + (s.scope ? " " + s.scope : "") + " · " : "") + s.step),
      s.reason_code ? h("span", { class: "small" }, " " + s.reason_code) : null, " ", btn));
  }
  const centre = h("div", { class: "dcentre" });
  put(main, h("div", { class: "dgrid two" }, left, centre));
  if (d.verify) put(centre, h("h3", {}, "verify"), h("pre", { class: "view small" }, JSON.stringify(d.verify.summary, null, 1)));
  if (sel) {
    const s = d.steps.find((x) => x.checkpoint === sel);
    if (s && s.reason_text) put(centre, h("pre", { class: "view" }, s.reason_text));
    put(centre, await captureBlock(m.sid, sel));
  } else put(centre, h("p", { class: "muted" }, "Pick a step on the left to see everything it captured."));
}

window.EXTRA_VIEWS = { debug: viewDebug, dsession: viewSession, dcompare: viewCompare, druns: viewRunsCaptured, drun: viewRunCaptured };
