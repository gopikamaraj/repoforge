// Package view of the Code Factory: one page per shipped package with five tabs, one per package part (Stage 1 of the
// package runner). Extends the existing UI: uses h(), api(), link() of app.js and md(), srcChip(), codeDiff(), pageHead()
// of product.js. All text goes in through textContent; nothing is shown as markup.
"use strict";

const PKG_TABS = [
  ["instruction", "instruction.md"], ["solution", "solution/"], ["tests", "tests/"],
  ["environment", "environment/"], ["toml", "task.toml"],
];

function shaLine(path, sha, extra) {
  return h("div", { class: "pkg-id" },
    h("span", { class: "muted small" }, "path "), h("code", {}, path),
    h("span", { class: "muted small" }, " · SHA-256 "), h("code", { class: "sha", title: sha }, sha),
    h("button", { type: "button", class: "btn ghost small", onclick: (e) => { navigator.clipboard && navigator.clipboard.writeText(sha); e.target.textContent = "Copied"; setTimeout(() => { e.target.textContent = "Copy"; }, 1200); } }, "Copy"),
    extra || "");
}

function fileTable(files) {
  return h("div", { class: "tablewrap" }, h("table", { class: "t" },
    h("thead", {}, h("tr", {}, h("th", {}, "File"), h("th", {}, "Bytes"), h("th", {}, "SHA-256"), h("th", {}, "Equals the build record"))),
    h("tbody", {}, files.map((f) => h("tr", {}, h("td", { class: "mono" }, f.path), h("td", {}, String(f.bytes)),
      h("td", { class: "mono small" }, f.sha256), h("td", {}, f.in_build_record ? "yes" : "no"))))));
}

function tabInstruction(p) {
  return h("div", {},
    shaLine(p.instruction.path.replace(/^/, p.path + "/"), p.instruction.sha256),
    h("p", { class: "callout" }, h("b", {}, "The only file the evaluated agent sees."), " The solution, the tests and the verifier are not given to it."),
    h("div", { class: "card" }, md(p.instruction.text, { cls: "instr" })));
}

function tabSolution(p) {
  const s = p.solution;
  return h("div", {},
    shaLine(s.path, s.tree_sha256, h("span", { class: "muted small" }, " (hash of the folder: the sorted `path NUL file-hash` lines)")),
    fileTable(s.files),
    h("p", { class: "muted small" }, "This is the reference solution that Harbor's ", h("code", {}, "-a oracle"), " run applies (",
      h("code", {}, "solve.sh"), " runs ", h("code", {}, "git apply /solution/patch.diff"), " on the pinned checkout)."),
    h("h3", { class: "sub" }, "solution/patch.diff"), codeDiff(s.diff),
    h("h3", { class: "sub" }, "solution/solve.sh"), h("pre", { class: "code" }, s.solve_sh));
}

function testList(title, ids, cls) {
  return h("details", { class: "card flat" },
    h("summary", {}, h("b", {}, title), " ", h("span", { class: "pill " + (cls || "") }, String(ids.length))),
    h("pre", { class: "code small" }, ids.join("\n") || "(none)"));
}

function tabTests(p) {
  const t = p.tests;
  const groups = h("div", { class: "tablewrap" }, h("table", { class: "t" },
    h("thead", {}, h("tr", {}, h("th", {}, "click test file"), h("th", {}, "Tests"), h("th", {}, "List"))),
    h("tbody", {}, t.groups.map((g) => h("tr", {}, h("td", { class: "mono" }, g.file), h("td", {}, String(g.count)),
      h("td", {}, h("details", {}, h("summary", { class: "small" }, "show"), h("pre", { class: "code small" }, g.tests.join("\n")))))))));
  return h("div", {},
    shaLine(t.path, t.tree_sha256, h("span", { class: "muted small" }, " (folder hash)")),
    h("div", { class: "grid g3" },
      h("div", { class: "tile" }, h("div", { class: "big" }, String(t.feature.length)), h("div", { class: "muted small" }, "feature tests (", h("code", {}, "fail_to_pass.json"), "): fail at the pin, must pass")),
      h("div", { class: "tile" }, h("div", { class: "big" }, String(t.regression_count)), h("div", { class: "muted small" }, "regression tests: click's own suite at the pin, must keep passing")),
      h("div", { class: "tile" }, h("div", { class: "big" }, String(t.guards.length)), h("div", { class: "muted small" }, "guard tests: feature-file tests that already pass at the pin"))),
    h("p", { class: "muted small" }, `pass-to-pass = ${t.regression_count} regression + ${t.guards.length} guard = ${t.pass_to_pass_total} tests (`, h("code", {}, "pass_to_pass.json"), "). Reward rule (rule 6) is in ", h("code", {}, "tests/score.py"), "."),
    h("h3", { class: "sub" }, "Feature tests"), testList("fail_to_pass.json", t.feature, "pass"),
    h("h3", { class: "sub" }, "Guard tests ", h("span", { class: "pill accent" }, "guard")), testList("guards", t.guards, "accent"),
    h("h3", { class: "sub" }, `Regression tests, grouped by click test file (${t.groups.length} files)`), groups,
    h("h3", { class: "sub" }, "Files"), fileTable(t.files),
    h("h3", { class: "sub" }, "tests/test.sh ", h("span", { class: "muted small mono" }, t.test_sh.sha256)), h("pre", { class: "code" }, t.test_sh.text));
}

function tabEnvironment(p) {
  const e = p.environment;
  return h("div", {}, shaLine(p.path + "/" + e.dockerfile.path, e.dockerfile.sha256),
    h("p", { class: "muted small" }, "Folder hash of ", h("code", {}, "environment/"), ": ", h("code", {}, e.tree_sha256)),
    h("pre", { class: "code" }, e.dockerfile.text));
}

function tomlHighlight(p) {
  const hl = p.task_toml.highlight, pv = p.task_toml.provenance;
  const row = (k, v) => h("tr", {}, h("th", { scope: "row" }, k), h("td", { class: "mono" }, v === null || v === undefined ? "–" : Array.isArray(v) ? v.join(", ") : String(v)));
  return h("div", { class: "card" }, h("table", { class: "t kvt" }, h("tbody", {},
    row("base_commit", hl.base_commit), row("license", hl.license), row("repo (licence of the repository)", `${hl.repo_url} @ ${hl.repo_tag} (${hl.repo_license})`),
    row("tier", pv.tier), row("origin (provenance)", pv.origin), row("task_type", hl.task_type), row("adapter", hl.adapter),
    row("contract_sha256", hl.contract_sha256), row("repoforge_snapshot_id", hl.repoforge_snapshot_id),
    row("feature_tests / regression_tests", `${hl.feature_tests} / ${hl.regression_tests}`), row("base_image", hl.base_image))));
}

function tabToml(p) {
  return h("div", {}, shaLine(p.path + "/task.toml", p.task_toml.sha256), tomlHighlight(p),
    h("h3", { class: "sub" }, "task.toml"), h("pre", { class: "code" }, p.task_toml.text));
}

const PKG_RENDER = { instruction: tabInstruction, solution: tabSolution, tests: tabTests, environment: tabEnvironment, toml: tabToml };

async function viewFactoryPackage(main, q) {
  await loadBase();
  const p = await api("p/package", { id: q.id });
  const tab = PKG_RENDER[q.tab] ? q.tab : "instruction";
  const body = h("div", { id: "pkg-body", role: "tabpanel", tabindex: "0", "aria-labelledby": "pkgtab-" + tab }, PKG_RENDER[tab](p));
  const runArea = h("div", { id: "run-area" });
  const bar = h("div", { class: "tabs sub-tabs", role: "tablist", "aria-label": "Package parts" },
    PKG_TABS.map(([id, lab]) => h("a", { href: link("factory/package", { id: p.id, tab: id }), role: "tab", id: "pkgtab-" + id,
      "aria-selected": id === tab ? "true" : "false", "data-pkg-tab": id }, lab)));
  main.append(
    h("div", { class: "tags" }, h("a", { href: link("factory/task", { id: p.id }) }, "← Task detail"), " ", h("a", { href: "#/factory/tasks" }, "Tasks"),
      p.has_spec ? h("a", { class: "btn", id: "to-interp", href: link("factory/interp", { id: p.id }) }, "Spec interpreter, node by node") : ""),
    h("h1", { class: "page-title mono" }, p.id, " ", h("span", { class: "pill" }, p.tier || ""), " ", p.counted ? h("span", { class: "pill pass" }, "counted") : h("span", { class: "pill" }, "reference, not counted")),
    h("p", { class: "muted small" }, "Package ", h("code", {}, p.path), " · package SHA-256 ", h("code", {}, p.package_sha256 || "–"), " · every file equals the build record: ", p.files_checked_against_build_record ? "yes" : "NO"),
    bar, body, runArea);
  if (window.RUNNER_MOUNT) await window.RUNNER_MOUNT(runArea, p, q);
}

Object.assign(window.EXTRA_VIEWS, { "factory/package": viewFactoryPackage });

// ---------- run a package: live (Harbor, streamed) or replay (saved evidence, no Docker) ----------
// "oracle" means only Harbor's -a oracle run. Phases, the per-test table and the reward panel are the same for both.

const PHASE_LIVE = [["building", "building image"], ["starting", "starting container"], ["agent", "applying patch (nop: none)"],
  ["tests", "running tests"], ["reward", "writing reward"]];
let RUN_ES = null;
window.addEventListener("hashchange", () => { if (RUN_ES) { RUN_ES.close(); RUN_ES = null; } });

const fmtS = (s) => (s === null || s === undefined ? "–" : s >= 60 ? `${Math.floor(s / 60)}m ${Math.round(s % 60)}s` : `${s}s`);

function phaseTable(v) {
  const marks = v.live_marks || null;
  const harbor = h("div", { class: "tablewrap" }, h("table", { class: "t" },
    h("thead", {}, h("tr", {}, h("th", {}, "Phase (Harbor's own timing, result.json)"), h("th", {}, "Time"))),
    h("tbody", {}, v.phases.map((p) => h("tr", {}, h("td", {}, p.label), h("td", {}, fmtS(p.seconds)))))));
  const live = marks ? h("div", { class: "tablewrap" }, h("table", { class: "t" },
    h("thead", {}, h("tr", {}, h("th", {}, "Phase (seen while it ran)"), h("th", {}, "Started at"))),
    h("tbody", {}, PHASE_LIVE.map(([id, lab]) => h("tr", {}, h("td", {}, lab), h("td", {}, marks[id] === undefined ? "–" : fmtS(marks[id])))))) ) : "";
  return h("div", {}, h("h3", { class: "sub" }, "Phases"), live, harbor,
    h("p", { class: "muted small" }, "Harbor reports the image build and container start as one span, and the test run and the reward as one."));
}

function rewardPanel(v) {
  const r = v.reward_panel;
  return h("div", { class: "card", id: "reward-panel" },
    h("h3", { class: "sub" }, "Reward, by rule 6 of the Participant Guide"),
    h("ol", { class: "steps-rule" }, r.steps.map((s) => h("li", {}, h("span", { class: "glyph " + (s.ok ? "pass" : "fail") }, s.ok ? "✓" : "✗"), " ", h("b", {}, s.label), ": ", s.text))),
    h("p", { class: "reward-line" }, "Computed reward: ", h("b", { id: "reward-computed" }, String(r.reward)),
      " · recorded by Harbor: ", h("b", { id: "reward-recorded" }, r.recorded === null ? "none" : String(r.recorded)), " · ",
      h("span", { class: "pill " + (r.equal ? "pass" : "fail"), id: "reward-equal" }, r.equal ? "equal" : "NOT equal")));
}

function testsTable(v) {
  const rows = v.tests.rows;
  const lst = h("select", { "aria-label": "List" }, ["all", "feature", "guard", "regression"].map((x) => h("option", { value: x }, x === "all" ? "all lists" : x)));
  const res = h("select", { "aria-label": "Result" }, ["all", "passed", "failed", "error", "skipped", "missing"].map((x) => h("option", { value: x }, x === "all" ? "all results" : x)));
  const txt = h("input", { type: "search", placeholder: "filter by test id", "aria-label": "Filter by test id" });
  const body = h("tbody", {});
  const info = h("div", { class: "muted small", "aria-live": "polite" });
  const more = h("button", { type: "button", class: "btn ghost" }, "Show more");
  let shown = 100, cur = [];
  const draw = () => {
    body.replaceChildren(...cur.slice(0, shown).map((r) => h("tr", {}, h("td", { class: "mono small" }, r[0]),
      h("td", {}, h("span", { class: "pill " + (r[1] === "guard" ? "accent" : "") }, r[1])),
      h("td", {}, h("span", { class: "pill " + (r[2] === "passed" ? "pass" : "fail") }, r[2])), h("td", {}, r[3].toFixed(3) + " s"))));
    info.textContent = `${cur.length} of ${rows.length} tests match; showing ${Math.min(shown, cur.length)}`;
    more.hidden = cur.length <= shown;
  };
  const apply = () => { shown = 100; const q = txt.value.trim().toLowerCase();
    cur = rows.filter((r) => (lst.value === "all" || r[1] === lst.value) && (res.value === "all" || r[2] === res.value) && (!q || r[0].toLowerCase().includes(q))); draw(); };
  more.addEventListener("click", () => { shown += 400; draw(); });
  [lst, res].forEach((e) => e.addEventListener("change", apply)); txt.addEventListener("input", apply);
  apply();
  const c = v.tests.counts, rs = v.tests.results;
  return h("div", { id: "tests-table" }, h("h3", { class: "sub" }, "Tests"),
    h("p", { class: "muted small" }, `${c.feature} feature · ${c.guard} guard · ${c.regression} regression. Passed ${rs.passed}, failed ${rs.failed + rs.error}, skipped ${rs.skipped}, missing ${rs.missing}.`),
    h("div", { class: "filterbar" }, h("label", {}, "List ", lst), h("label", {}, "Result ", res), txt), info,
    h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Test id", "List", "Result", "Duration"].map((x) => h("th", {}, x)))), body)), more);
}

function filesList(v) {
  const src = v.mode === "live" ? { mode: "live", run: v.run } : { mode: "replay", id: v.task, kind: v.kind };
  return h("div", {}, h("h3", { class: "sub" }, "Raw Harbor output"),
    h("p", { class: "muted small" }, "Served as saved; only your home folder is replaced by <HOME>."),
    h("ul", { class: "small" }, v.files.map((f) => h("li", {}, h("a", { href: "/api/runner/file?" + new URLSearchParams({ ...src, path: f }).toString(), target: "_blank", rel: "noopener" }, f)))));
}

function renderResult(v) {
  return h("div", { id: "run-result" },
    h("div", { class: "tags" }, h("span", { class: "pill " + (v.mode === "live" ? "badge-live" : "badge-rec") }, v.mode === "live" ? "live" : "replay"), h("span", { class: "muted" }, v.label),
      v.source ? h("span", { class: "muted small mono" }, v.source) : ""),
    h("p", {}, h("b", {}, "Command: "), h("code", { id: "run-command" }, v.command)),
    v.exception ? h("p", { class: "err" }, "Harbor reported an exception: " + JSON.stringify(v.exception).slice(0, 300)) : "",
    rewardPanel(v), phaseTable(v), testsTable(v), filesList(v));
}

async function RUNNER_MOUNT_IMPL(area, p, q) {
  const mode = q.mode === "live" || q.run ? "live" : "replay";
  const kind = q.kind || "oracle";
  const plan = await api("runner/plan", { id: p.id, kind });
  const go = (extra) => { location.hash = link("factory/package", { id: p.id, tab: q.tab, ...extra }); };
  const kinds = h("div", { class: "kinds", role: "group", "aria-label": "Run kind" }, plan.kinds.map((k) => h("button", {
    type: "button", class: "btn " + (k === kind ? "" : "ghost") + " kind", "aria-pressed": k === kind ? "true" : "false", "data-kind": k,
    onclick: () => go({ kind: k, mode: q.mode }) }, k.startsWith("wrong:") ? "wrong: " + k.slice(6) : k)));
  const startBtn = h("button", { type: "button", class: "btn", id: "start-live", disabled: !!plan.busy }, "Start live run");
  const replayBtn = h("button", { type: "button", class: "btn ghost", id: "show-replay" }, "Show replay");
  replayBtn.addEventListener("click", () => go({ kind, mode: "replay" }));
  startBtn.addEventListener("click", async () => {
    startBtn.disabled = true;
    try {
      const r = await post("runner/start", { id: p.id, kind });
      if (r.busy) { flash("Busy: " + r.why, true); startBtn.disabled = false; return; }
      go({ kind, mode: "live", run: r.run });
    } catch (e) { flash(e.message, true); startBtn.disabled = false; }
  });
  const out = h("div", { id: "run-out" });
  area.replaceChildren(h("h2", { class: "sec" }, "Run this package"),
    h("p", { class: "muted small" }, "nop gives the package no solution; oracle is Harbor's ", h("code", {}, "-a oracle"), " run, which applies ",
      h("code", {}, "solution/"), "; a wrong solution is a plausible mistake that must score below 1.0. Live runs need Docker; replay needs nothing."),
    kinds,
    h("div", { class: "card flat" }, h("div", { class: "muted small" }, "Command that a live run executes (repository-relative paths):"), cmdBox(plan.command),
      h("div", { class: "muted small" }, plan.note),
      h("div", { class: "filterbar" }, startBtn, replayBtn,
        plan.busy ? h("span", { class: "pill fail", id: "busy" }, "busy") : h("span", { class: "pill pass" }, "Docker free"), h("span", { class: "muted small" }, plan.busy || ""))), out);
  if (q.run) return liveView(out, q.run, p, kind);
  try { out.replaceChildren(renderResult(await api("runner/replay", { id: p.id, kind }))); }
  catch (e) { out.replaceChildren(h("p", { class: "nm" }, "No saved run for this choice: " + e.message)); }
}

async function liveView(out, run, p, kind) {
  const state = { phases: {}, lines: [], t: 0, status: "running" };
  const phaseList = h("ol", { class: "phases", "aria-label": "Phases" });
  const logPre = h("pre", { class: "code log", "aria-live": "off" });
  const cancelBtn = h("button", { type: "button", class: "btn danger", id: "cancel-run" }, "Cancel");
  const clock = h("span", { class: "mono", id: "run-clock" }, "0s");
  const head = h("div", { class: "tags" }, h("span", { class: "pill badge-live", id: "live-pill" }, "live · running"), h("span", { class: "mono small" }, run), clock, cancelBtn);
  const result = h("div", { id: "run-result-slot" });
  out.replaceChildren(head, h("h3", { class: "sub" }, "Phases"), phaseList, h("h3", { class: "sub" }, "Output"), logPre, result);
  const t0 = Date.now();
  const tick = setInterval(() => { if (state.status === "running") clock.textContent = fmtS(Math.round((Date.now() - t0) / 1000)); }, 1000);
  const drawPhases = () => phaseList.replaceChildren(...PHASE_LIVE.map(([id, lab], i) => {
    const at = state.phases[id], nxt = PHASE_LIVE[i + 1] ? state.phases[PHASE_LIVE[i + 1][0]] : undefined;
    const st = at === undefined ? "pending" : nxt !== undefined || state.status !== "running" ? "done" : "active";
    return h("li", { class: "phase " + st, "data-phase": id }, h("span", { class: "glyph " + (st === "done" ? "pass" : st === "active" ? "running" : "pending") }, st === "done" ? "✓" : st === "active" ? "…" : "·"),
      " ", lab, " ", h("span", { class: "muted small" }, at === undefined ? "" : st === "done" && nxt !== undefined ? `${fmtS(Math.round((nxt - at) * 10) / 10)}` : `since ${fmtS(at)}`));
  }));
  drawPhases();
  cancelBtn.addEventListener("click", async () => { cancelBtn.disabled = true; try { await post("runner/cancel", { run }); } catch (e) { flash(e.message, true); } });
  const es = new EventSource("/api/runner/stream?run=" + encodeURIComponent(run));
  RUN_ES = es;
  const finish = async (status) => {
    es.close(); clearInterval(tick); state.status = status; cancelBtn.hidden = true; drawPhases();
    const pill = document.getElementById("live-pill"); if (pill) pill.textContent = "live · " + status;
    try {
      const r = await api("runner/result", { run });
      if (r.view) result.replaceChildren(renderResult(r.view));
      else result.replaceChildren(h("p", { class: "nm" }, status === "cancelled" ? "Cancelled. No result was produced." : "The run ended without a Harbor result: " + (r.message || "see the output above.")));
    } catch (e) { result.replaceChildren(h("p", { class: "err" }, e.message)); }
  };
  const on = (typ, fn) => es.addEventListener(typ, (ev) => fn(JSON.parse(ev.data)));
  on("phase", (e) => { state.phases[e.phase] = e.t; drawPhases(); });
  on("log", (e) => { state.lines.push(e.line); if (state.lines.length > 300) state.lines.shift(); logPre.textContent = state.lines.slice(-80).join("\n"); logPre.scrollTop = logPre.scrollHeight; });
  on("start", (e) => { state.lines.push("$ " + e.command); logPre.textContent = state.lines.join("\n"); });
  on("end", (e) => finish(e.status));
  es.onerror = () => { if (state.status === "running") { setTimeout(async () => { try { const r = await api("runner/result", { run }); if (r.status && r.status !== "running" && r.status !== "starting") finish(r.status); } catch (e) { /* keep waiting */ } }, 1500); } };
}

window.RUNNER_MOUNT = RUNNER_MOUNT_IMPL;

// ---------- the spec interpreter, node by node ----------
// The "spec interpreter" is the repository's IR interpreter (not Harbor's oracle). Typed input goes only to it.

const NODE_GLYPH = { ran: ["✓", "pass"], failed: ["✗", "fail"], skipped: ["–", "pending"], "not-reached": ["·", "pending"], idle: ["·", "pending"], inside: ["∘", "pending"] };

function mutNodeIds(graph, mut) {
  if (!mut) return [];
  return graph.nodes.filter((n) => mut.node === n.id || mut.node.startsWith(n.id + "-")).map((n) => n.id);
}

function outcomeLine(o) {
  if (!o) return h("span", { class: "nm" }, "no answer");
  return h("code", { class: o.kind === "error" ? "err-text" : "" }, o.text);
}

function nodesList(r) {
  return h("ol", { class: "inodes", id: "inodes" }, r.nodes.map((n) => {
    const g = NODE_GLYPH[n.status] || ["·", "pending"];
    return h("li", { class: "inode " + n.status, "data-node": n.id },
      h("span", { class: "glyph " + g[1], "aria-label": n.status }, g[0]), " ",
      h("b", { class: "mono" }, n.id), " ", h("span", { class: "muted" }, n.label),
      n.input !== null || n.output !== null ? h("div", { class: "io-line small" }, h("span", { class: "muted" }, "in "), h("code", {}, n.input === null ? "–" : n.input),
        h("span", { class: "muted" }, "  out "), h("code", {}, n.output === null ? "–" : n.output)) : "",
      n.note ? h("div", { class: "muted small" }, n.note) : "");
  }));
}

function mutantTable(r, summary, onPick) {
  return h("div", { class: "tablewrap" }, h("table", { class: "t", id: "mutant-table" },
    h("thead", {}, h("tr", {}, ["Wrong solution", "Changed spec node", "Its spec answers", "Catches this case?"].map((x) => h("th", {}, x)))),
    h("tbody", {}, r.mutants.map((m) => h("tr", {}, h("td", {}, h("button", { type: "button", class: "linkbtn mono", onclick: () => onPick(m.id) }, m.id)),
      h("td", { class: "mono" }, m.node), h("td", {}, outcomeLine(m.answer)),
      h("td", {}, h("span", { class: "pill " + (m.differs ? "pass" : ""), "data-differs": m.differs ? "yes" : "no" }, m.differs ? "yes: its answer differs" : "no: same answer")))))));
}

function testsBeside(c) {
  if (!c || !c.tests.length) return h("p", { class: "nm" }, "No generated test encodes this input (typed input).");
  const res = (x) => (x ? h("span", { class: "pill " + (x === "passed" ? "pass" : "fail") }, x) : h("span", { class: "nm" }, "n/m"));
  return h("div", { class: "tablewrap" }, h("table", { class: "t", id: "case-tests" },
    h("thead", {}, h("tr", {}, ["Feature test", "Lines in tests/test_feature.py", "nop run", "oracle run", "Lean"].map((x) => h("th", {}, x)))),
    h("tbody", {}, c.tests.map((t) => h("tr", {}, h("td", { class: "mono small" }, t.name), h("td", {}, t.lines ? `${t.lines[0]}–${t.lines[1]}` : "–"),
      h("td", {}, res(t.nop)), h("td", {}, res(t.oracle)),
      h("td", {}, t.lean ? h("span", {}, h("span", { class: "pill pass" }, "certified"), " ", h("code", { class: "small" }, `${t.lean.id} · ${t.lean.tactic}`)) : h("span", { class: "pill" }, "not certified")))))));
}

async function viewFactoryInterp(main, q) {
  await loadBase();
  const s = await api("p/interp", { id: q.id });
  const selMut = s.mutants.find((m) => m.id === q.mut) || null;
  const caseId = q.case || (s.cases.find((c) => c.kind === "invocation") || s.cases[0]).case;
  const detail = h("div", { id: "interp-detail" }, h("p", { class: "muted" }, "Loading…"));
  const graphBox = h("div", { class: "card", id: "interp-graph" }, SVG.figure(SVG.dag(s.graph.nodes, s.graph.edges, {
    title: "Spec graph of " + s.id, desc: s.graph.nodes.map((n) => `${n.id} (${n.op})`).join(", "), highlight: mutNodeIds(s.graph, selMut) }),
  { header: ["Node", "Operation", "In plain words"], rows: s.graph.nodes.map((n) => [n.id, n.op, n.label || ""]) }));
  const go = (extra) => { location.hash = link("factory/interp", { id: s.id, case: caseId, mut: q.mut, ...extra }); };
  const mutSel = h("select", { id: "mut-select", "aria-label": "Highlight the cases that catch a wrong solution" },
    h("option", { value: "" }, "no wrong solution highlighted"), s.mutants.map((m) => h("option", { value: m.id, selected: m.id === q.mut }, m.id)));
  mutSel.addEventListener("change", () => go({ mut: mutSel.value }));
  const kindSel = h("select", { "aria-label": "Case kind" }, ["all", "invocation", "guard", "differential", "declaration", "help"].map((k) => h("option", { value: k }, k === "all" ? "all kinds" : k)));
  const body = h("tbody", {});
  const draw = () => body.replaceChildren(...s.cases.filter((c) => kindSel.value === "all" || c.kind === kindSel.value).map((c) => {
    const catches = selMut && c.catches.includes(selMut.id);
    const tr = h("tr", { class: (c.case === caseId ? "sel " : "") + (catches ? "catch" : ""), "data-case": c.case, tabindex: 0 },
      h("td", { class: "mono" }, c.case), h("td", {}, c.kind), h("td", { class: "mono small" }, c.rule),
      h("td", { class: "small" }, c.expected ? c.expected.text.slice(0, 90) : ""),
      h("td", {}, c.catches.length ? h("span", { class: "pill " + (catches ? "pass" : "") }, String(c.catches.length)) : ""));
    tr.addEventListener("click", () => go({ case: c.case }));
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter") go({ case: c.case }); });
    return tr;
  }));
  kindSel.addEventListener("change", draw); draw();
  const form = typedForm(s, detail);
  const lean = s.lean;
  main.append(
    h("div", { class: "tags" }, h("a", { href: link("factory/package", { id: s.id }) }, "← Package view"), " ", h("a", { href: link("factory/task", { id: s.id }) }, "Task detail")),
    h("h1", { class: "page-title mono" }, s.id, " ", h("span", { class: "pill" }, "spec interpreter")),
    h("p", { class: "lead" }, "The spec interpreter is RepoForge's own interpreter of the task's IR spec. It computes the answer a correct solution must give, node by node. It is not Harbor's oracle, which is the run that applies solution/."),
    h("p", { class: "muted small" }, "Spec ", h("code", {}, s.spec), " · Lean: ", h("span", { class: "pill " + (lean.status === "certified" ? "pass" : "") }, lean.status),
      lean.cases ? ` ${lean.cases.certified} of ${lean.cases.total} cases certified` : "", " · ", s.rows_from_tests ? "differential rows are the ones shipped in the package's tests" : "differential rows regenerated"),
    graphBox,
    h("div", { class: "filterbar" }, h("label", {}, "Highlight the cases that catch ", mutSel), h("label", {}, "Show ", kindSel)),
    h("div", { class: "split interp-split" },
      h("div", {}, h("h3", { class: "sub" }, `Cases (${s.cases.length})`),
        h("div", { class: "tablewrap case-list" }, h("table", { class: "t", id: "case-table" }, h("thead", {}, h("tr", {}, ["Case", "Kind", "Rule node", "Expected answer", "Catches"].map((x) => h("th", {}, x)))), body)),
        h("h3", { class: "sub" }, "Type an input"), form),
      detail),
    h("h3", { class: "sub" }, "Wrong solutions"),
    h("div", { class: "tablewrap" }, h("table", { class: "t", id: "mutants-summary" },
      h("thead", {}, h("tr", {}, ["Wrong solution", "Changed node", "What it breaks", "Cases that catch it (spec)", "Harbor's saved run"].map((x) => h("th", {}, x)))),
      h("tbody", {}, s.mutants.map((m) => h("tr", {}, h("td", { class: "mono small" }, m.id), h("td", { class: "mono" }, m.node), h("td", { class: "small" }, m.breaks), h("td", {}, String(m.predicted)),
        h("td", { class: "small" }, m.harbor.available ? `reward ${m.harbor.reward}; ${m.harbor.failed} feature tests failed` + (m.harbor.extra_count ? `, of which ${m.harbor.extra_count} the spec does not predict (known gap, see Lean crosscheck)` : "") : "no saved run")))))),
    h("p", { class: "muted small" }, s.note));
  await showCase(detail, s, caseId);
}

async function showCase(detail, s, caseId, typed) {
  let r;
  try { r = typed ? await api("p/interp-eval", { id: s.id, ...typed }) : await api("p/interp-eval", { id: s.id, case: caseId }); }
  catch (e) { detail.replaceChildren(h("p", { class: "err" }, e.message)); return; }
  const c = !typed ? s.cases.find((x) => x.case === caseId) : null;
  const inp = r.input || {};
  const parts = [];
  if (inp.argv) parts.push(["arguments", inp.argv.join(" ") || "(none)"], ["environment", JSON.stringify(inp.env)], ["config", JSON.stringify(inp.config)], ["defaults", JSON.stringify(inp.defaults)]);
  else if (inp.declaration) parts.push(["declared with", JSON.stringify(inp.declaration)]);
  else if (inp.help) parts.push(["help of", JSON.stringify(inp.help)]);
  detail.replaceChildren(
    h("h3", { class: "sub" }, typed ? "Your input" : `Case ${caseId}`, c ? h("span", { class: "muted small" }, "  " + c.label) : ""),
    h("dl", { class: "kv" }, parts.map(([k, v]) => [h("dt", {}, k), h("dd", { class: "mono small" }, v)])),
    r.unsupported ? h("p", { class: "err", id: "unsupported" }, "Outside the spec interpreter's domain: " + r.unsupported) : h("div", {},
      h("h3", { class: "sub" }, "Node by node"), nodesList(r),
      r.first_failure ? h("p", {}, h("b", {}, "First check that fails: "), h("code", {}, r.first_failure.node), " (" + r.first_failure.label + ")") : h("p", { class: "muted" }, "No check failed."),
      h("p", { class: "final" }, h("b", {}, "Final outcome: "), h("span", { id: "final-outcome" }, outcomeLine(r.outcome))),
      h("h3", { class: "sub" }, "Feature test, nop and oracle runs, Lean"), c ? testsBeside(c) : h("p", { class: "nm" }, "A typed input has no test."),
      h("h3", { class: "sub" }, "Wrong solutions on this input"), mutantTable(r, s, (id) => { location.hash = link("factory/interp", { id: s.id, case: caseId, mut: id }); })));
}

function typedForm(s, detail) {
  const f = (label, id, ph, lines) => {
    const el = lines ? h("textarea", { id, rows: String(lines), maxlength: "300", placeholder: ph, "aria-label": label }) : h("input", { id, type: "text", maxlength: "300", placeholder: ph, "aria-label": label });
    return h("label", { class: "tf" }, label, el);
  };
  const argv = f("Arguments", "tf-argv", "--token '  ab '"), env = f("Environment (NAME=value per line)", "tf-env", "APP_TOKEN=abc", 2),
    cfg = f("Config (JSON object)", "tf-config", '{"token": "abc"}'), dfl = f("Defaults (JSON object)", "tf-defaults", "{}");
  const btn = h("button", { type: "button", class: "btn", id: "tf-run" }, "Run the spec interpreter");
  btn.addEventListener("click", () => showCase(detail, s, null, { argv: argv.querySelector("input").value, env: env.querySelector("textarea").value, config: cfg.querySelector("input").value, defaults: dfl.querySelector("input").value }));
  return h("div", { class: "card flat", id: "typed" }, h("p", { class: "muted small" }, "Your text goes only to the spec interpreter: at most 300 characters per field, read as data, never run as code and never sent to click."), argv, env, cfg, dfl, btn);
}

Object.assign(window.EXTRA_VIEWS, { "factory/interp": viewFactoryInterp });
