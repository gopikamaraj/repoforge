// v1.9 Stage 8: block 1 "Create a task" (above Run it), and block 2's build and validate of a spec made here.
// Inputs are picked from fixed lists only (repo, chooser, validation mode): no free text reaches the generator.
"use strict";

let CREATE_ES = null;
const CREATE_KEYS = {};  // job -> cancel key: only the page that started a job can cancel it

function createStop() { if (CREATE_ES) { CREATE_ES.close(); CREATE_ES = null; } }

function gateTable(gates) {
  return h("table", { class: "t", id: "create-gates" }, h("thead", {}, h("tr", {}, h("th", {}, "Gate"), h("th", {}, "Verdict"), h("th", {}, "What it checks"))),
    h("tbody", {}, gates.map((g) => h("tr", { "data-gate": g.gate }, h("td", {}, g.gate),
      h("td", {}, h("span", { class: "pill " + (g.verdict === "passed" ? "pass" : g.verdict === "stopped" ? "fail" : "") }, g.verdict),
        g.reason ? h("div", { class: "small muted" }, g.reason) : ""),
      h("td", { class: "small" }, g.meaning)))));
}

function createResult(v) {
  if (!v) return h("p", { class: "nm" }, "No result.");
  const gap = v.gap || {};
  const who = v.decisions || {};
  const by = (x) => (x || v.chooser) ? "chosen by " + (x || v.chooser) : "nothing chosen";  // a stopped idea chose nothing
  const parts = [
    h("p", { id: "create-headline" }, h("b", {}, v.headline || "")),
    h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("tbody", {},
      h("tr", {}, h("td", {}, "gap"), h("td", {}, `${gap.name || "–"} `, h("code", {}, gap.gap_id || ""), h("div", { class: "small muted" },
        `peers: ${(gap.peers || []).join(", ")} · evidence: ${(gap.evidence || []).join(", ")}`)), h("td", { class: "small" }, by(who.gap))),
      h("tr", {}, h("td", {}, "attach point"), h("td", {}, v.attach_point || "–"), h("td", { class: "small" }, by(who.attach_point))),
      h("tr", {}, h("td", {}, "rules"), h("td", {}, (v.rules || []).join(", ") || "–"), h("td", { class: "small" }, by(who.rules))),
      h("tr", {}, h("td", {}, "spec, tests, code"), h("td", {}, "assembled by code"), h("td", { class: "small" }, "code"))))),
    h("h3", { class: "sub" }, "Gates"), gateTable(v.gates || []),
  ];
  if (v.trail && v.trail.length > 1) parts.push(h("details", { class: "small" }, h("summary", {}, `Earlier answers this idea (${v.trail.length - 1})`),
    h("ul", {}, v.trail.slice(0, -1).map((t) => h("li", {}, `${t.chooser} ${t.trial}: ${t.status} [${(t.rules || []).join(", ")}]`)))));
  if (v.status === "ready") {
    if (v.note) parts.push(h("p", { class: "pill accent", id: "create-note" }, v.note));
    else parts.push(h("p", { class: "small" }, "This spec now appears in block 2 under \"Made live on this page\" (not counted), where it can be built and validated."));
    parts.push(h("details", {}, h("summary", {}, "Instruction preview"), h("pre", { class: "code" }, v.instruction || "")),
      h("details", {}, h("summary", {}, `Expected answers (first ${(v.answers || []).length})`), h("pre", { class: "code" },
        (v.answers || []).map((a) => `${a.case}: ${JSON.stringify({ argv: a.argv, env: a.env, config: a.config })} -> ${JSON.stringify(a.expect)}`).join("\n"))),
      h("details", {}, h("summary", {}, "Spec (IR)"), h("pre", { class: "code" }, v.spec_text || "")));
  }
  return h("div", { id: "create-result" }, parts);
}

async function CREATE_BLOCK_IMPL(statik) {
  const box = h("div", { class: "card", id: "create-panel" });
  if (statik) { box.append(h("h2", { class: "sec" }, "1. Create a task"), h("p", { class: "muted small" }, "Live creation needs the running page (`repoforge ui`).")); return box; }
  let st;
  try { st = await api("create/state", {}); } catch (e) { box.append(h("p", { class: "err" }, e.message)); return box; }
  const pre = route().q;  // v2.0: "Use this gap" on the World engine page links here with repo and gap
  const repoSel = h("select", { id: "create-repo", "aria-label": "Repository" }, st.repos.map((r) => h("option", { value: r.name, disabled: !r.create,
    selected: r.name === pre.repo },
    `${r.name}${r.tag ? " " + r.tag : ""} (${(r.pin || "no pin").slice(0, 12)})${r.create ? "" : " · " + r.status}`)));
  // v2.0 Stage 4b: the shared model-source selector replaces the chooser menu ("code" stays first); the factory's
  // chooser runs on code or the local model, so the other sources show but cannot be picked here
  const src = window.SOURCE_SELECT ? await window.SOURCE_SELECT({ id: "create-source", allowed: ["code", "local"],
    note: "the factory's chooser runs on code or the local model" }) : null;
  const chooserOf = () => (src && src.value() === "local" ? "model" : "code");
  const gap = /^cap:[a-z0-9-]+:[a-z0-9-]+$/.test(pre.gap || "") ? pre.gap : "";
  const gapNote = gap ? h("p", { class: "pill accent", id: "create-gap" }, "Gap requested: " + gap + " (the chooser is offered only this gap when the repo model has it open)") : "";
  const cmd = h("pre", { class: "code", id: "create-command" });
  const showCmd = () => { cmd.textContent = ((st.plan[repoSel.value] || {})[chooserOf()] || "not supported yet").replace("ui-00000000T000000Z", "ui-<UTC timestamp>") + (gap ? " --gap " + gap : ""); };
  repoSel.addEventListener("change", showCmd); if (src) src.el.addEventListener("change", showCmd); showCmd();
  const go = h("button", { type: "button", class: "btn", id: "create-start" }, "Create a task");
  const cancel = h("button", { type: "button", class: "btn danger", id: "create-cancel" }, "Cancel");
  const show = (el, on) => { el.style.display = on ? "" : "none"; };  // .btn sets display, which beats [hidden]
  show(cancel, false);
  const busy = h("span", { class: "small muted", id: "create-busy" }, st.busy || "");
  const steps = h("ol", { class: "phases", id: "create-steps", "aria-live": "polite" });
  const log = h("pre", { class: "code log" });
  const out = h("div", { id: "create-out" });
  const lines = [];
  const watch = (job) => {
    createStop();
    out.replaceChildren(); steps.replaceChildren(); lines.length = 0;
    const es = new EventSource("/api/create/stream?job=" + encodeURIComponent(job));
    CREATE_ES = es;
    const on = (t, fn) => es.addEventListener(t, (ev) => fn(JSON.parse(ev.data)));
    on("start", (e) => steps.append(h("li", { class: "phase done" }, "$ " + e.command, h("div", { class: "small muted" }, "chooser: " + e.chooser))));
    on("step", (e) => steps.append(h("li", { class: "phase done", "data-step": e.step }, h("b", {}, e.step + ": "), e.detail)));
    on("trial", (e) => steps.append(h("li", { class: "phase " + (e.status === "ready" ? "done" : "active"), "data-step": "trial" },
      `${e.who} answer ${e.n}: ${e.status} ${e.rules}`)));
    on("log", (e) => { lines.push(e.line); log.textContent = lines.slice(-40).join("\n"); });
    on("result", (e) => out.replaceChildren(createResult(e.view)));
    on("end", (e) => {
      es.close(); CREATE_ES = null; show(cancel, false); go.disabled = false; busy.textContent = "";
      if (e.status === "endpoint-unavailable") {
        const use = h("button", { type: "button", class: "btn ghost", id: "create-use-code" }, "Use the code chooser");
        use.addEventListener("click", () => { const r = document.querySelector('#create-source input[value="code"]'); if (r) { r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); } showCmd(); });
        out.replaceChildren(h("p", { class: "err", id: "create-endpoint" }, e.message), use);
      } else if (e.status !== "done") out.replaceChildren(h("p", { class: "err", id: "create-error" }, `${e.status}: ${e.message || ""}`));
    });
  };
  go.addEventListener("click", async () => {
    go.disabled = true;
    try {
      const r = await post("create/start", { repo: repoSel.value, chooser: chooserOf(), ...(gap ? { gap } : {}) });
      if (r.busy) { busy.textContent = "busy: " + r.why; go.disabled = false; if (r.active) watch(r.active.job); return; }
      CREATE_KEYS[r.job] = r.cancel_key;
      show(cancel, true); cancel.disabled = false; cancel.onclick = async () => { cancel.disabled = true; try { await post("create/cancel", { job: r.job, cancel_key: CREATE_KEYS[r.job] }); } catch (e) { flash(e.message, true); } };
      watch(r.job);
    } catch (e) { flash(e.message, true); go.disabled = false; }
  });
  if (st.active) { busy.textContent = "busy: " + st.busy; watch(st.active.job); }
  box.append(h("h2", { class: "sec" }, "1. Create a task"),
    h("p", { class: "muted small" }, "One idea at a time: the chooser picks a gap, an attach point and rules; code assembles the spec, its tests and reference code, and each gate gives its verdict. Creating ends at a spec. One creation job runs at a time on this server."),
    h("div", { class: "filterbar" }, h("label", {}, "Repository ", repoSel), go, cancel, busy), src ? src.el : "", gapNote,
    h("div", { class: "muted small" }, "The exact command it runs:"), cmd, h("h3", { class: "sub" }, "Steps"), steps,
    h("details", { class: "small" }, h("summary", {}, "Output"), log), out);
  return box;
}

// v2.0 (V20-D38): the lineage of a spec made on the page: gap -> operations -> spec -> Lean certificates -> Harbor runs
function recheckView(r) {
  if (!r) return h("span", { class: "small muted", id: "lean-recheck-result" }, "not re-checked on this server yet");
  return h("span", { id: "lean-recheck-result", "data-status": r.status }, h("span", { class: "pill " + (r.status === "pass" ? "pass" : "fail") }, r.status === "pass" ? "re-check passed" : "re-check failed"),
    h("span", { class: "small" }, ` ${r.checked}/${r.certificates} certificates kernel-checked in ${r.seconds} s, ${r.agrees_with_record ? "same as the record" : "DIFFERENT from the record"}; ${r.lean || "Lean"}; ${r.time}`),
    r.error ? h("div", { class: "err small" }, r.error) : "", (r.failed || []).length ? h("div", { class: "err small" }, "failed: " + r.failed.join(", ")) : "");
}

async function lineagePanel(box, id) {
  let v;
  try { v = await api("made/lineage", { id }); } catch (e) { box.replaceChildren(h("p", { class: "err" }, "Lineage: " + e.message)); return; }
  const g = v.gap || {}, m = g.mapping || {}, ops = v.operations || {}, ln = v.lean || {}, hb = v.harbor;
  const fromGap = new Set((ops.mapping_ops_in_spec || []).map((k) => k.split("(")[0]));
  const recheckOut = h("span", {}, recheckView(ln.recheck));
  const btn = h("button", { type: "button", class: "btn ghost", id: "lean-recheck", disabled: !ln.present || !!ln.uncertified }, "Re-check in Lean");
  btn.addEventListener("click", async () => {
    btn.disabled = true; recheckOut.replaceChildren(h("span", { class: "small muted", id: "lean-recheck-busy" }, "kernel-checking the certificates with this server's Lean (about a minute)…"));
    try { const r = await post("made/lean-recheck", { id }); recheckOut.replaceChildren(r.busy ? h("span", { class: "err small", id: "lean-recheck-result", "data-status": "busy" }, "busy: " + r.why) : recheckView(r)); }
    catch (e) { recheckOut.replaceChildren(h("span", { class: "err small", id: "lean-recheck-result", "data-status": "error" }, e.message)); }
    btn.disabled = false;
  });
  const harbor = !hb ? h("span", { class: "muted", id: "lineage-harbor" }, "not built yet: use Build and validate above")
    : h("div", { id: "lineage-harbor" }, h("p", {}, h("span", { class: "pill " + (hb.accepted ? "pass" : "fail") }, hb.verdict || hb.stop || "?"), ` ${hb.validation || ""} validation`,
        hb.error ? h("div", { class: "err small" }, hb.error) : ""),
      (hb.runs || []).length ? h("table", { class: "t" }, h("thead", {}, h("tr", {}, h("th", {}, "Harbor run"), h("th", {}, "Reward"))),
        h("tbody", {}, hb.runs.map((r) => h("tr", { "data-run": r.label }, h("td", {}, r.label), h("td", { class: "mono" }, r.reward === null || r.reward === undefined ? "–" : Number(r.reward).toFixed(1)))))) : "",
      (hb.reasons || []).length ? h("div", { class: "small muted" }, hb.reasons.join("; ")) : "");
  const row = (k, ...cells) => h("tr", { "data-step": k }, h("td", {}, h("b", {}, k)), h("td", {}, ...cells));
  box.replaceChildren(h("h3", { class: "sub" }, "Lineage"),
    h("p", { class: "small muted" }, "Read from this run's own records and the active world version; not counted."),
    h("div", { class: "tablewrap" }, h("table", { class: "t", id: "lineage-table" }, h("tbody", {},
      row("gap", `${g.name || "–"} `, h("code", {}, g.gap_id || ""), h("div", { class: "small" }, `peers: ${(g.peers || []).join(", ")} · evidence: ${(g.evidence || []).join(", ")}`),
        h("div", { class: "small" }, m.capability ? [`world version ${m.world_version}: `, m.accepted ? `fits the catalogue through ${(m.operations || []).join(", ")} (rules: ${(m.rules || []).join(" or ")}) · ` : `not covered (${m.missing || "?"}) · `,
          h("a", { href: link("world/gaps", { repo: v.repo }) }, "World engine gaps")] : "not in the active world mapping")),
      row("operations", h("span", { id: "lineage-ops" }, (ops.answering || []).map((k) => h("span", { class: "pill " + (fromGap.has(k) ? "accent" : ""), title: fromGap.has(k) ? "answers the gap" : "from the chosen rules" }, k))),
        h("div", { class: "small muted" }, `chosen by ${(v.choice || {}).chooser || "?"} (model ${(v.choice || {}).model || "none"}): attach point ${(v.choice || {}).attach_point || "–"}, rules ${((v.choice || {}).rules || []).join(", ")}`),
        h("details", { class: "small" }, h("summary", {}, `All ${(ops.in_spec || []).length} operations in the spec`), h("table", { class: "t" }, h("tbody", {},
          (ops.in_spec || []).map((o) => h("tr", {}, h("td", { class: "mono" }, o.id), h("td", {}, o.op + (o.plumbing ? " (plumbing)" : "")), h("td", {}, o.param || ""), h("td", { class: "mono small" }, o.detail))))))),
      row("spec", h("code", { id: "lineage-spec" }, (v.spec || {}).path || "–"), h("div", { class: "small muted mono" }, "sha256 " + ((v.spec || {}).sha256 || "–")),
        h("details", { class: "small" }, h("summary", {}, "Spec (IR)"), h("pre", { class: "code" }, (v.spec || {}).text || ""))),
      row("Lean", h("span", { id: "lineage-lean" }, ln.present ? (ln.uncertified ? "uncertified: " + ln.uncertified : `${ln.checked}/${ln.count} certificates checked (${Object.entries(ln.by_kind || {}).map(([k, n]) => `${n} ${k}`).join(", ")})`) : "no certificates"),
        h("div", { class: "small muted" }, `${ln.stage || ""} · module ${ln.module || "–"}`),
        h("div", { class: "filterbar" }, btn, recheckOut),
        (ln.rows || []).length ? h("details", { class: "small" }, h("summary", {}, `Certificates (${ln.rows.length})`), h("table", { class: "t" }, h("tbody", {},
          ln.rows.map((c) => h("tr", {}, h("td", { class: "mono" }, c.id), h("td", {}, c.kind), h("td", { class: "mono" }, c.test || c.source || ""), h("td", {}, c.checked ? "checked" : "NOT checked")))))) : ""),
      row("Harbor", harbor)))));
}

// block 2: build and validate a spec made on this page (runner/start with a made: id)
function MADE_BLOCK_IMPL(out, entry) {
  const m = entry.made || {};
  const mode = h("select", { id: "made-validation", "aria-label": "Validation" }, h("option", { value: "quick" }, "quick (default)"), h("option", { value: "full" }, "full"));
  const go = h("button", { type: "button", class: "btn", id: "made-start", disabled: !!m.built }, "Build and validate");
  const panel = h("div", { id: "made-out" });
  const lin = h("div", { class: "card flat", id: "made-lineage" }, h("p", { class: "small muted" }, "Loading the lineage…"));
  lineagePanel(lin, entry.id);
  const shown = (v) => h("div", { id: "made-result" }, h("p", {}, h("b", {}, "Verdict: "), h("span", { class: "pill " + (v.verdict === "QUICK_OK" || v.verdict === "ACCEPTED" ? "pass" : "fail"), id: "made-verdict" }, v.verdict),
    " ", h("span", { class: "pill" }, "not counted")), harborSummary(v.harbor ? { verdict: v.harbor.verdict, oracle: (v.harbor.runs || []).find((r) => r.label === "oracle")?.reward,
      nop: (v.harbor.runs || []).find((r) => r.label === "nop")?.reward, repeat: (v.harbor.runs || []).find((r) => r.label === "oracle-repeat")?.reward, wrong: (v.harbor.runs || []).filter((r) => r.label.startsWith("wrong-")).map((r) => r.reward),
      wrong_ids: (v.harbor.runs || []).filter((r) => r.label.startsWith("wrong-")).map((r) => r.label.slice(6)) } : null),
    v.lean ? h("p", { class: "small" }, `Lean: ${v.lean.checked}/${v.lean.certificates} certificates checked`) : "");
  go.addEventListener("click", async () => {
    go.disabled = true;
    try {
      const r = await post("runner/start", { id: entry.id, kind: mode.value });
      if (r.busy) { flash("Busy: " + r.why, true); go.disabled = false; return; }
      const lines = [];
      const log = h("pre", { class: "code log" });
      panel.replaceChildren(h("p", { class: "small" }, "$ " + r.command), log);
      const es = new EventSource("/api/runner/stream?run=" + encodeURIComponent(r.run));
      es.addEventListener("log", (ev) => { lines.push(JSON.parse(ev.data).line); log.textContent = lines.slice(-60).join("\n"); });
      es.addEventListener("end", async () => { es.close(); try { const res = await api("runner/result", { run: r.run }); panel.append(res.view ? shown(res.view) : h("p", { class: "err" }, "No result: " + res.status)); } catch (e) { panel.append(h("p", { class: "err" }, e.message)); } lineagePanel(lin, entry.id); });
    } catch (e) { flash(e.message, true); go.disabled = false; }
  });
  out.replaceChildren(h("div", { class: "card flat" },
    h("p", { class: "small" }, `Spec made on this page (${m.chooser || "?"} chooser, rules ${(m.rules || []).join(", ")}). Quick validation runs the sanity and wrong-solution tests with local pytest and Harbor once (nop, oracle); its result is QUICK_OK, never ACCEPTED. Full runs Harbor's whole matrix.`),
    m.built ? h("p", {}, "Already built: ", h("span", { class: "pill" }, m.built)) : h("div", { class: "filterbar" }, h("label", {}, "Validation ", mode), go)), panel, lin);
}

window.CREATE_BLOCK = CREATE_BLOCK_IMPL;
window.MADE_BLOCK = MADE_BLOCK_IMPL;
window.CREATE_STOP = createStop;
