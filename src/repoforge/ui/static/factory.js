// Code Factory: overview, tasks, task detail (kill matrix), validation, variation, run it, judging, submission,
// limitations. Uses product.js (P, md, sectionBlock, metricEl, tile, srcChip, ...) and svg.js (SVG).
"use strict";

// ---------- overview ----------
function listItems(body) {
  // "- **Label** (kind): caption" -> {label, kind, caption}
  const out = [];
  for (const ln of String(body || "").split("\n")) {
    const m = ln.match(/^- \*\*(.+?)\*\*\s*(?:\(([^)]+)\))?\s*:\s*(.*)$/);
    if (m) out.push({ label: m[1], kind: (m[2] || "").trim(), caption: m[3].trim() });
  }
  return out;
}

function processDiagram(flow) {
  // The step list is static (content/factory.md); who made Plan, Idea and Spec (IR) comes from each task's own
  // provenance record (api p/flow), so the picture changes with the task chosen.
  const s = section("factory", "process");
  const items = listItems(s && s.body);
  const tasks = (flow && flow.tasks) || [];
  const keyOf = { Plan: "plan", Idea: "idea", "Spec (IR)": "spec" };
  const kindOf = (who) => (/^Claude Code/.test(who) ? "dev" : /^model/.test(who) ? "model" : "code");
  const card = h("div", { class: "card", id: "process-diagram" });
  const pick = h("select", { "aria-label": "Task whose process flow is shown" });
  for (const [label, set] of [["Set A: counted tasks and reference examples", "A"], ["Set B: made by the factory (shown, not counted)", "B"]]) {
    const og = h("optgroup", { label });
    tasks.filter((t) => t.set === set).forEach((t) => og.append(h("option", { value: t.id }, t.id)));
    pick.append(og);
  }
  const draw = () => {
    const t = tasks.find((x) => x.id === pick.value) || tasks[0];
    const rows = items.map((it) => {
      const k = keyOf[it.label];
      const who = k && t ? t[k] : it.kind;
      return { ...it, kind: who };
    });
    const steps = rows.map((it, i) => ({ id: "p" + i, label: it.label, sub: it.kind, kind: /^(code|search|harbor)$/.test(it.kind) ? it.kind : kindOf(it.kind) }));
    const svg = SVG.flow(steps, { cols: 5, snake: true, bw: 168, bh: 58, title: "Factory process flow" + (t ? " for " + t.id : ""),
      desc: rows.map((it, i) => `${i + 1}. ${it.label} (${it.kind}): ${it.caption}`).join(" ") });
    card.replaceChildren(
      h("h3", {}, "Process flow ", (s && s.sources || []).map((x) => srcChip(x)), t ? [" ", srcChip(t.source)] : ""),
      h("div", { class: "filterbar" }, h("label", {}, "Show the flow of ", pick),
        t ? h("span", { class: "muted small" }, t.set_label + ". " + t.note) : ""),
      SVG.figure(svg, { header: ["#", "Step", "Who", "What"], rows: rows.map((it, i) => [String(i + 1), it.label, it.kind, it.caption]) }),
      h("div", { class: "legend" }, h("span", {}, h("i", { class: "rung-human" }), "Claude Code (dev)"), h("span", {}, h("i", { class: "rung-advisor" }), "model"),
        h("span", {}, h("i", { class: "rung-code" }), "code"), h("span", {}, h("i", { class: "rung-search" }), "search / ladder"),
        h("span", {}, h("i", { class: "rung-code" }), "Harbor (proof)")));
  };
  pick.addEventListener("change", draw);
  draw();
  return card;
}

function architectureDiagram() {
  const s = section("factory", "architecture");
  const layers = [];
  for (const ln of String(s && s.body || "").split("\n")) {
    const m = ln.match(/^- \*\*(.+?)\*\*\s*:\s*(.*)$/);
    if (m) layers.push({ name: m[1], parts: m[2].replace(/\.$/, "").split(/,\s*/) });
  }
  const W = 1000, lh = 64, gap = 18;
  const svg = (() => {
    const H = layers.length * (lh + gap);
    const sv = SVG.el("svg", { viewBox: `0 0 ${W} ${H}`, class: "diagram", role: "img", "aria-label": "Architecture: " + layers.map((l) => l.name + ": " + l.parts.join(", ")).join("; ") });
    layers.forEach((l, i) => {
      const y = i * (lh + gap) + 4;
      sv.append(SVG.el("rect", { x: 2, y, width: 150, height: lh - 8, rx: 6, class: "arch-layer" }));
      sv.append(SVG.el("text", { x: 77, y: y + lh / 2 + 1, "text-anchor": "middle", "font-size": 14, "font-weight": 600, class: "on-accent" }, l.name));
      const n = l.parts.length, bw = (W - 170 - (n - 1) * 8) / n;
      l.parts.forEach((p, j) => {
        const x = 170 + j * (bw + 8);
        const g = SVG.el("g", { class: "node" });
        g.append(SVG.el("rect", { x, y, width: bw, height: lh - 8, rx: 6 }));
        const lines = SVG.wrap(p, Math.max(8, Math.floor(bw / 7.5)));
        const t = SVG.el("text", { x: x + bw / 2, y: y + (lh - 8) / 2 + 4 - (lines.length - 1) * 7, "text-anchor": "middle", "font-size": 12 });
        lines.forEach((ln, k) => t.append(SVG.el("tspan", { x: x + bw / 2, dy: k ? 14 : 0 }, ln)));
        g.append(t); sv.append(g);
      });
      if (i + 1 < layers.length) sv.append(SVG.el("path", { d: `M77,${y + lh - 8} L77,${y + lh + gap - 2}`, class: "edge" }));
    });
    return sv;
  })();
  return h("div", { class: "card", id: "architecture-diagram" },
    h("h3", {}, "Architecture ", s && s.status === "draft" ? h("span", { class: "draft" }, "draft") : "", " ", (s && s.sources || []).map((x) => srcChip(x))),
    SVG.figure(svg, { header: ["Layer", "Components"], rows: layers.map((l) => [l.name, l.parts.join(", ")]) }));
}

async function viewFactoryOverview(main) {
  await loadBase();
  const sub = await api("p/submission", {});
  const flow = await api("p/flow", {});
  const team = sub.team || {};
  const links = sub.links || {};
  const unset = (v) => v ? v : h("span", { class: "nm" }, "set by the owner");
  main.append(
    pageHead("Code Factory", "RepoForge turns a pinned commit of a real repository into validated Harbor feature tasks, and keeps the evidence that proves each one."),
    h("div", { class: "card flat", id: "team" }, h("dl", { class: "kv" },
      h("dt", {}, "Team"), h("dd", {}, unset(team.name)), h("dt", {}, "Team leader"), h("dd", {}, unset(team.leader)),
      h("dt", {}, "Challenge"), h("dd", {}, team.challenge || "Coding Task Factory"))),
    sectionBlock("factory", "problem"),
    h("h2", { class: "sec", id: "key-numbers-h" }, "Key numbers"),
    h("div", { class: "grid g3", id: "key-numbers" },
      tile("release.counted", "counted tasks in the submission set (plus 3 reference examples)"),
      tile("tasks.accepted", "shipped packages accepted by Harbor on the release branch"),
      tile("release.identical", "shipped packages built twice identically"),
      tile("validation.wrong_killed", "wrong solutions caught (reward below 1.0)"),
      tile("release.no_model_code", "counted reference patches with no model-written code"),
      tile("cost.model_usd", "cost to rebuild and validate the release (no model calls)")),
    sectionBlock("factory", "idea"),
    sectionBlock("factory", "opportunity"),
    sectionBlock("factory", "features"),
    h("h2", { class: "sec" }, "How it works"),
    processDiagram(flow),
    h("div", { style: null }, " "),
    architectureDiagram(),
    h("h2", { class: "sec" }, "Technologies"),
    h("div", { class: "tags" }, (sub.technologies || []).map((t) => h("span", { class: "pill" }, t)), " ", srcChip("src/repoforge/ui/content/submission.yaml")),
    sectionBlock("factory", "cost"),
    h("h2", { class: "sec" }, "Links"),
    h("div", { class: "grid g4" }, [["Repository", "repository"], ["Demo video", "video"], ["Deck (PDF)", "deck"], ["Release ZIP", "release"]].map(([lab, k]) =>
      h("div", { class: "tile" }, h("div", { class: "lbl" }, lab), links[k] ? h("a", { href: links[k], rel: "noopener noreferrer", target: "_blank" }, links[k]) : h("span", { class: "nm" }, "link not set (content/submission.yaml)")))));
}

// ---------- tasks ----------
function taskCard(c) {
  const n = c.nearest;
  const h1 = c.harbor || {};
  return h("a", { class: "card task", href: "#/factory/task?id=" + encodeURIComponent(c.id), "aria-label": `${c.id}: ${c.behaviour}` },
    h("div", { class: "tags" }, h("span", { class: "task-name" }, c.id.replace(/^click-/, "")), verdictPill(c.verdict)),
    h("div", { class: "behaviour" }, c.behaviour),
    h("div", { class: "tags" },
      h("span", { class: "pill", "data-tip": "Grid cell: type / area / API surface" }, [c.cell.type, c.cell.area, c.cell.surface].filter(Boolean).join(" · ")),
      h("span", { class: "pill", "data-tip": "Rule kinds: " + (c.cell.rule_kinds || []).join(", ") }, `${c.cell.rules} rule kind${c.cell.rules === 1 ? "" : "s"}`),
      h("span", { class: "pill mono", "data-tip": `Starts from ${c.repo.tag} (${c.repo.commit})` }, (c.repo.tag || "") + " @" + String(c.repo.commit || "").slice(0, 7))),
    rungBar(c.provenance),
    h("div", { class: "foot" },
      h("span", {}, c.set_label),
      n ? h("span", { "data-tip": `Highest duplicate scores against the other counted tasks (threshold ${n.threshold}):\nfunction level ${n.function} with ${n.function_with}\nchanged lines ${n.line} with ${n.line_with}` },
        `nearest: fn ${fmt3(n.function)} · line ${fmt3(n.line)}`) : h("span", { class: "nm" }, "no duplicate score"),
      h1.oracle_text ? h("span", {}, h1.oracle_text) : ""));
}

async function viewFactoryTasks(main, q) {
  await loadBase();
  const t = await api("p/tasks", {});
  const sec = section("factory", "tasks-intro");
  const sets = t.sets.filter((s) => !s.missing);
  const areas = [...new Set(t.tasks.map((c) => c.cell.area).filter(Boolean))].sort();
  const refRung = (c) => { const p = c.provenance.find((x) => x.artefact === "reference"); return p ? p.rungs[p.rungs.length - 1] : "human"; };
  const sel = (name, opts, cur) => h("select", { name, "aria-label": name }, h("option", { value: "" }, "any"), opts.map(([v, l]) => h("option", { value: v, selected: cur === v }, l)));
  const fs = sel("set", sets.map((s) => [s.id, s.label]), q.set), fr = sel("rung", t.rungs.map((r) => [r, t.rung_labels[r]]), q.rung), fa = sel("area", areas.map((a) => [a, a]), q.area);
  const apply = () => { location.hash = link("factory/tasks", { set: fs.value, rung: fr.value, area: fa.value }); };
  for (const s of [fs, fr, fa]) s.addEventListener("change", apply);
  const shown = t.tasks.filter((c) => (!q.set || c.set === q.set) && (!q.rung || refRung(c) === q.rung) && (!q.area || c.cell.area === q.area));
  main.append(pageHead("Tasks", sec ? sec.body : ""),
    h("div", { class: "filterbar" }, h("label", {}, "Phase / set", fs), h("label", {}, "Reference rung", fr), h("label", {}, "Area", fa),
      h("span", { class: "muted" }, `${shown.length} of ${t.tasks.length} counted tasks`), rungLegend()),
    h("div", { class: "grid gauto", id: "task-grid" }, shown.map(taskCard)),
    h("h2", { class: "sec" }, "Excluded as duplicates"),
    h("p", { class: "muted" }, "Accepted or built, but not counted: each came too close to another task on a duplicate measure."),
    h("div", { class: "grid gauto", id: "excluded" }, t.excluded.map((c) => h("div", { class: "card flat" },
      h("div", { class: "tags" }, h("span", { class: "task-name" }, c.id.replace(/^click-/, "")), verdictPill(c.verdict)),
      h("p", { class: "small" }, c.excluded),
      c.nearest ? h("div", { class: "small muted" }, `nearest counted task: fn ${fmt3(c.nearest.function)} (${c.nearest.function_with}) · line ${fmt3(c.nearest.line)} (${c.nearest.line_with})`, " ", srcChip(c.nearest.source)) : ""))));
}

// ---------- task detail ----------
function killMatrix(km, opt) {
  opt = opt || {};
  if (!km || !km.columns || !km.columns.length) return h("p", { class: "nm" }, "Not measured yet: no per-test results are committed for this task.");
  const cols = km.columns;
  const thead = h("thead", {}, h("tr", {}, h("th", {}, "Test"), h("th", {}, "Rule (op · kind)"),
    cols.map((c) => h("th", { class: "col", scope: "col", "data-tip": `${c.label}${c.breaks ? "\nBreaks: " + c.breaks : ""}${c.kind === "wrong" ? (c.killed ? "\nCaught by " + c.caught_by.length + " test(s)" : "\nNOT caught") : ""}${c.shipped === false && c.kind === "wrong" ? "\n(compiled mutant, not shipped)" : ""}${c.pending ? "\nPending" : ""}` },
      c.kind === "oracle" ? "Reference" : c.kind === "nop" ? "No patch" : c.label))));
  const tb = h("tbody", {});
  if (km.baseline) tb.append(h("tr", { class: "group" }, h("td", { colspan: 2 + cols.length }, `Existing suite at the pin (baseline): ${km.baseline.passed} passed, ${km.baseline.skipped_or_xfail} skipped or xfail `, srcChip(km.baseline.src))));
  else tb.append(h("tr", { class: "group" }, h("td", { colspan: 2 + cols.length }, "Existing suite at the pin (baseline): not measured yet in the committed evidence for this task")));
  for (const grp of ["behaviour", "guard"]) {
    const rows = km.rows.filter((r) => r.group === grp);
    if (!rows.length) continue;
    tb.append(h("tr", { class: "group" }, h("td", { colspan: 2 + cols.length }, grp === "behaviour" ? `Behaviour tests (${rows.length}): must fail with no patch, pass with the reference` : `Guard tests (${rows.length}): must pass with and without the change`)));
    for (const r of rows) {
      const caught = cols.some((c) => c.kind === "wrong" && c.cells[r.test] === false);
      tb.append(h("tr", { class: caught ? "hl" : "" }, h("td", { class: "test", title: r.test }, r.test),
        h("td", { class: "rule" }, (r.rules || []).map((x) => `${x.op} · ${x.kind}`).join("; ")),
        cols.map((c) => {
          const v = c.cells[r.test];
          if (v === undefined || v === null) return h("td", { class: "k na", "aria-label": "not run" }, c.pending ? "·" : "–");
          const catchCell = c.kind === "wrong" && v === false;
          return h("td", { class: "k " + (v ? "ok" : "bad") + (catchCell ? " catch" : ""), "aria-label": `${r.test} under ${c.label}: ${v ? "pass" : "fail"}`,
            "data-tip": catchCell ? `${r.test} catches ${c.label}\nBreaks: ${c.breaks || "?"}` : null }, v ? "✓" : "✗");
        })));
    }
  }
  const caught = cols.filter((c) => c.kind === "wrong");
  return h("div", { id: opt.id || "kill-matrix" },
    h("div", { class: "muted small" }, km.source ? (km.source.kind === "harbor" ? "Per-test results from Harbor's validation runs " : km.source.kind === "live" ? "Live: per-test results as each Harbor run finishes " : "Per-test results from the pipeline's Docker runs (pin, reference, each compiled spec mutant); Harbor's per-task result is under Validation ") : "", km.source ? srcChip(km.source.src) : ""),
    h("div", { class: "tablewrap" }, h("table", { class: "km" }, thead, tb)),
    caught.length ? h("div", { class: "grid g2", style: null }, caught.map((c) => h("div", { class: "card flat small" },
      h("div", {}, h("b", { class: "mono" }, c.label), " ", c.killed ? h("span", { class: "pill pass" }, "✓ caught") : c.pending ? h("span", { class: "pill" }, "pending") : h("span", { class: "pill fail" }, "✗ not caught"),
        c.shipped === false ? h("span", { class: "pill" }, "compiled mutant, not shipped") : ""),
      h("div", { class: "muted" }, "Breaks: ", c.breaks || "–"),
      c.killed ? h("div", {}, "Caught by: ", h("code", {}, c.caught_by.slice(0, 4).join(", ") + (c.caught_by.length > 4 ? ` … (+${c.caught_by.length - 4})` : ""))) : ""))) : "");
}

async function viewFactoryTask(main, q) {
  await loadBase();
  const t = await api("p/task", { id: q.id });
  const tags = t.provenance.map((p) => h("li", {}, h("b", {}, p.artefact.replace("_", " ")), ": ", p.rungs.map((r) => h("span", { class: "pill" }, h("i", { class: "rung-" + r }), " " + r)), " ", h("span", { class: "muted small mono" }, Array.isArray(p.raw) ? p.raw.join(", ") : String(p.raw || ""))));
  const spec = t.spec_graph ? SVG.figure(SVG.dag(t.spec_graph.nodes, t.spec_graph.edges, { title: "Spec graph of " + t.feature, desc: t.spec_graph.nodes.map((n) => `${n.id} (${n.op})`).join(", "), highlight: (t.wrong_patches || []).map((w) => w.node).filter(Boolean) }),
    { header: ["Operation", "Kind", "Param", "After", "On error"], rows: t.spec_graph.nodes.map((n) => [n.id, n.op, n.param || "", (n.after || []).join(", "), n.error || ""]) }) : h("p", { class: "nm" }, "No IR spec: this task came from a hand-written or model-drafted contract.");
  const cases = (t.cases && t.cases.rows) || [];
  main.append(
    h("div", { class: "tags" }, h("a", { href: "#/factory/tasks" }, "← Tasks"), " ", h("a", { class: "btn", href: link("factory/package", { id: t.id }) }, "Package view and runs")),
    h("h1", { class: "page-title mono" }, t.id, " ", verdictPill(t.verdict)),
    h("p", { class: "lead" }, t.title),
    h("div", { class: "tags" }, h("span", { class: "pill mono" }, `${t.repo.url || "click"} @ ${t.repo.tag} (${String(t.repo.commit || "").slice(0, 12)})`),
      h("span", { class: "pill" }, [t.cell.type, t.cell.area, t.cell.surface].filter(Boolean).join(" · ")), (t.cell.rule_kinds || []).map((k) => h("span", { class: "pill accent" }, k)),
      h("span", { class: "pill" }, t.set_label), srcChip(t.contract, "contract")),
    h("h2", { class: "sec" }, "Reproduce it"), h("div", { class: "grid" }, (t.cli || []).map(cmdBox)),
    h("div", { class: "split" },
      h("div", {}, h("h2", { class: "sec" }, "Instruction ", srcChip(t.contract.replace(/contract\.toml$/, "instruction.md"))), h("div", { class: "card" }, md(t.instruction || "", { cls: "instr" }))),
      h("div", {}, h("h2", { class: "sec" }, "Provenance ", srcChip(t.provenance_source)), h("div", { class: "card flat" }, h("ul", {}, tags), rungLegend(),
        t.provenance_extra && Object.keys(t.provenance_extra).length ? h("pre", { class: "code" }, JSON.stringify(t.provenance_extra, null, 1)) : ""),
      t.pipeline && t.pipeline.holes ? h("div", { class: "card flat" }, h("h3", {}, "Reference holes and the rung that filled each ", srcChip(t.pipeline.src)),
        h("table", { class: "t" }, h("thead", {}, h("tr", {}, h("th", {}, "Hole"), h("th", {}, "Rung"), h("th", {}, "Value"))),
          h("tbody", {}, t.pipeline.holes.map((x) => h("tr", {}, h("td", {}, `${x.unit} · ${x.hole}`), h("td", {}, x.rung), h("td", { class: "mono small" }, String(x.value || "").slice(0, 90))))))) : "")),
    h("h2", { class: "sec" }, "Spec graph ", t.spec ? srcChip(t.spec) : ""), h("div", { class: "card" }, spec),
    h("h2", { class: "sec" }, "Derived cases"),
    h("p", { class: "muted small" }, t.cases.how === "deriver" ? "Derived again by the repository's own case deriver from the spec (code); the outcome is the interpreter's." : "From the tests' rule tags; public/hidden and the expected outcome are not measured yet for this spec on this branch."),
    cases.length ? h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Case", "Rule", "Kind", "Public", "Guard", "Expected outcome"].map((x) => h("th", {}, x)))),
      h("tbody", {}, cases.map((c) => h("tr", {}, h("td", { class: "mono" }, c.case), h("td", { class: "mono" }, c.rule), h("td", {}, c.kind),
        h("td", {}, c.public === null ? h("span", { class: "nm" }, "n/m") : c.public ? "public" : "hidden"), h("td", {}, c.guard ? "guard" : ""),
        h("td", {}, c.outcome === null ? h("span", { class: "nm" }, "not measured yet") : `${c.outcome}${c.detail ? ": " + c.detail : ""}`)))))) : h("p", { class: "nm" }, "No derived cases."),
    h("h2", { class: "sec" }, "Reference diff ", srcChip(t.contract.replace(/contract\.toml$/, "reference.diff"))),
    h("p", { class: "muted small" }, "Files: ", (t.reference_files || []).join(", ")), codeDiff(t.reference_diff),
    h("h2", { class: "sec" }, "Wrong solutions shipped with the task"),
    (t.wrong_patches || []).length ? h("div", {}, t.wrong_patches.map((w) => h("details", { class: "card flat" },
      h("summary", {}, h("b", { class: "mono" }, w.id), " ", w.node ? h("span", { class: "pill accent", "data-tip": "The spec node this mutant changes" }, "node " + w.node) : "", " ", w.mutation ? h("span", { class: "pill" }, w.mutation) : ""),
      h("p", {}, w.breaks || ""), w.expect_failing && w.expect_failing.length ? h("p", { class: "small muted" }, "Declared to fail: ", h("code", {}, w.expect_failing.join(", "))) : "",
      w.diff ? codeDiff(w.diff) : "", w.path ? srcChip(w.path) : "")))
      : h("p", { class: "nm" }, "None listed."),
    h("h2", { class: "sec" }, "Kill matrix"),
    killMatrix(t.kill_matrix),
    h("h2", { class: "sec" }, "Harbor result"),
    t.harbor ? h("div", { class: "card flat" }, h("dl", { class: "kv" },
      h("dt", {}, "Verdict"), h("dd", {}, verdictPill(t.harbor.verdict)),
      h("dt", {}, "Reference (oracle)"), h("dd", {}, `${t.harbor.oracle} — ${t.harbor.oracle_text || ""}`),
      h("dt", {}, "No patch"), h("dd", {}, `${t.harbor.nop} — ${t.harbor.nop_text || ""}`),
      h("dt", {}, "Wrong patches"), h("dd", {}, (t.harbor.wrong || []).map((x) => x === null ? "–" : String(x)).join(", ")),
      h("dt", {}, "Repeat"), h("dd", {}, `${t.harbor.repeat} — ${t.harbor.repeat_text || ""}`),
      h("dt", {}, "Log"), h("dd", {}, srcChip(t.harbor.source)))) : h("p", { class: "nm" }, "Not measured yet."),
    h("h2", { class: "sec" }, "Build twice"),
    t.build_twice ? h("div", { class: "card flat" }, h("dl", { class: "kv" },
      h("dt", {}, "Package files differing"), h("dd", {}, String((t.build_twice.files_differ || []).length)),
      h("dt", {}, "Build-record fields differing"), h("dd", {}, String((t.build_twice.build_json_fields_differ || []).length) + " (after the listed volatile fields)"),
      Object.entries(t.build_twice.images || {}).map(([k, v]) => [h("dt", {}, k.replace(/_id$/, "") + " tree"), h("dd", { class: "mono small" }, `${v.identical ? "identical" : "DIFFERENT"} · ${(v.entries || []).join(" / ")} entries · ${(v.tree_sha256 || [])[0] || ""}`)]),
      h("dt", {}, "Source"), h("dd", {}, srcChip(t.build_twice.source)))) : h("p", { class: "nm" }, "Not measured yet for this task (build twice was run for the Phase 5 tasks)."),
    h("h2", { class: "sec" }, "Logs"), h("div", { class: "tags" }, (t.logs || []).map((l) => h("span", { class: "pill" }, l.label, " ", srcChip(l.src)))));
}

// ---------- validation ----------
async function viewFactoryValidation(main) {
  await loadBase();
  const v = await api("p/validation", {});
  const sec = section("factory", "validation-intro");
  const cell = (val, want, src, tip) => {
    if (val === null || val === undefined) return h("td", { class: "c" }, h("span", { class: "cellpill na" }, "–"));
    const ok = want === "<1" ? val < 1 : val === want;
    return h("td", { class: "c" }, h("a", { href: "#", class: "cellpill " + (ok ? "ok" : "bad"), "data-tip": (tip || "") + `\nreward ${val} (expected ${want})\nSource: ${src}`,
      "aria-label": `reward ${val}, expected ${want}, ${ok ? "as expected" : "unexpected"}`, onclick: (e) => { e.preventDefault(); openSource(src); } }, (ok ? "✓ " : "✗ ") + val));
  };
  const W = v.wrong_columns;
  main.append(pageHead("Validation", sec ? sec.body : ""),
    h("div", { class: "grid g3" }, tile("validation.wrong_killed", "wrong-solution runs with reward below 1.0"),
      tile("validation.repeat_equal", "oracle repeats that matched the first run"), tile("validation.accepted_ratio", "tasks ACCEPTED")),
    h("h2", { class: "sec" }, "Harbor matrix"),
    h("p", { class: "muted small" }, "Expected (Participant Guide, rule 6): the reference solution (Harbor oracle) 1, no solution (nop) 0, every wrong solution below 1.0, repeat 1. Baseline is the existing suite passing at the pin where the evidence records it."),
    h("div", { class: "tablewrap", id: "validation-matrix" }, h("table", { class: "t" },
      h("thead", {}, h("tr", {}, h("th", {}, "Task"), h("th", {}, "Set"), h("th", { class: "c" }, "Baseline"), h("th", { class: "c" }, "Reference"), h("th", { class: "c" }, "No patch"),
        Array.from({ length: W }, (_, i) => h("th", { class: "c" }, "Wrong " + (i + 1))), h("th", { class: "c" }, "Repeat"), h("th", {}, "Verdict"))),
      h("tbody", {}, v.rows.map((r) => h("tr", {},
        h("td", {}, h("a", { class: "mono", href: "#/factory/task?id=" + encodeURIComponent(r.id) }, r.id.replace(/^click-/, ""))),
        h("td", { class: "small muted" }, r.set),
        h("td", { class: "c small" }, r.baseline ? h("span", { "data-tip": "existing tests passing at the pin (unchanged repository)\nSource: " + (r.baseline_source || "") }, `${r.baseline} pass`) : h("span", { class: "nm", "data-tip": "not measured yet in the committed evidence" }, "n/m")),
        cell(r.oracle, 1, r.source, r.oracle_text), cell(r.nop, 0, r.source, r.nop_text),
        Array.from({ length: W }, (_, i) => i < r.wrong.length ? cell(r.wrong[i], "<1", r.source, "wrong solution " + (i + 1)) : h("td", {})),
        cell(r.repeat, 1, r.source, "oracle repeat"), h("td", {}, verdictPill(r.verdict))))))));
}

// ---------- variation ----------
async function viewFactoryVariation(main, q) {
  await loadBase();
  const v = await api("p/variation", {});
  const sec = section("factory", "variation-intro");
  const measure = q.measure === "line" ? "line" : "function";
  const val = (a, b) => { const p = v.pairs[a + "|" + b] || v.pairs[b + "|" + a]; return p ? p[measure] : null; };
  const heat = h("table", { class: "t heat" }, h("thead", {}, h("tr", {}, h("th", {}, "Area \\ API surface"), v.surfaces.map((s) => h("th", { class: "c" }, s)))),
    h("tbody", {}, v.areas.map((a) => h("tr", {}, h("th", {}, a), v.surfaces.map((s) => {
      const ids = (v.grid[a] || {})[s] || [];
      const td = h("td", { class: "c", "data-tip": ids.length ? ids.join("\n") : "no task in this cell", tabindex: ids.length ? 0 : null }, ids.length || "");
      if (ids.length) td.style.background = `color-mix(in srgb, var(--accent) ${Math.min(80, 18 + ids.length * 14)}%, transparent)`;
      return td;
    })))));
  const counted = new Set(v.matrix_ids.filter((id) => !v.excluded.some((e) => e.id === id)));
  const flagged = [];
  const ids = v.matrix_ids;
  for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
    const p = v.pairs[ids[i] + "|" + ids[j]] || v.pairs[ids[j] + "|" + ids[i]];
    if (p && counted.has(ids[i]) && counted.has(ids[j]) && (p.function >= v.threshold || p.line >= v.threshold)) flagged.push([ids[i], ids[j], p]);
  }
  const mx = SVG.matrix(ids, val, { threshold: v.threshold, title: `Pairwise duplicate scores (${measure})`,
    desc: `Each cell is the ${measure}-level duplicate score of two tasks; red cells reach the threshold ${v.threshold}.` });
  main.append(pageHead("Variation", sec ? sec.body : ""),
    h("h2", { class: "sec" }, "Coverage grid"),
    h("div", { class: "tablewrap", id: "variation-grid" }, heat),
    h("div", { class: "tags", style: null }, h("span", { class: "muted small" }, "Rule kinds across counted tasks: "), Object.entries(v.rule_kinds).map(([k, n]) => h("span", { class: "pill" }, `${k} ×${n}`)),
      h("span", { class: "muted small" }, " Task types: "), v.types.map((t) => h("span", { class: "pill accent" }, t))),
    h("h2", { class: "sec" }, "Distance matrix ", srcChip(v.d7_source)),
    h("div", { class: "filterbar" }, h("span", {}, "Measure:"), h("a", { href: link("factory/variation", { measure: "function" }), class: "btn " + (measure === "function" ? "" : "ghost") + " small" }, "Function level (D7)"),
      h("a", { href: link("factory/variation", { measure: "line" }), class: "btn " + (measure === "line" ? "" : "ghost") + " small" }, "Changed lines"),
      h("span", { class: "muted small" }, `threshold ${v.threshold}; darker = more overlap; red with "!" = at or above the threshold`)),
    h("div", { class: "card", id: "distance-matrix" }, SVG.figure(mx, { header: ["Task A", "Task B", "Function", "Changed lines"],
      rows: Object.entries(v.pairs).filter(([, p]) => p.function > 0 || p.line > 0).map(([k, p]) => { const [a, b] = k.split("|"); return [a, b, fmt3(p.function), fmt3(p.line)]; }) })),
    h("h2", { class: "sec" }, "Excluded duplicates"),
    h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Task", "Reason", "Nearest counted (fn / line)"].map((x) => h("th", {}, x)))),
      h("tbody", {}, v.excluded.map((e) => h("tr", {}, h("td", { class: "mono" }, e.id), h("td", {}, e.why),
        h("td", { class: "small" }, e.nearest ? `${fmt3(e.nearest.function)} (${e.nearest.function_with}) / ${fmt3(e.nearest.line)} (${e.nearest.line_with})` : "–")))))),
    flagged.length ? sectionBlock("factory", "variation-note") : "",
    flagged.length ? h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Counted pair", "Function level", "Changed lines"].map((x) => h("th", {}, x)))),
      h("tbody", {}, flagged.map(([a, b, p]) => h("tr", {}, h("td", { class: "mono" }, `${a} × ${b}`), h("td", { class: p.function >= v.threshold ? "status-missed" : "" }, fmt3(p.function)), h("td", { class: p.line >= v.threshold ? "status-missed" : "" }, fmt3(p.line))))))) : "");
}

// ---------- judging ----------
async function viewFactoryJudging(main) {
  await loadBase();
  const j = await api("p/judging", {});
  main.append(pageHead("Judging criteria", "The five published criteria and their weights, each with our evidence (linked to its source) and its limits."),
    h("p", { class: "muted small" }, "Criteria and weights from ", srcChip(j.source)),
    ...j.criteria.map((c) => h("div", { class: "card", id: "crit-" + c.id }, h("div", { class: "tags" }, h("span", { class: "pill accent" }, `${c.weight}%`), h("h3", { class: "mono" }, c.name)),
      h("p", { class: "muted" }, c.quote), sectionBlock("factory", "judging-" + c.id, { noTitle: true }))));
}

// ---------- submission ----------
// Owner-set links open in a new tab; only http(s) URLs become links.
const isUrl = (v) => typeof v === "string" && /^https?:\/\/\S+$/.test(v.trim());
const extLink = (href, label, cls) => h("a", { href: href.trim(), target: "_blank", rel: "noopener noreferrer", class: cls || null }, label);
async function viewFactorySubmission(main, q) {
  await loadBase();
  const s = await api("p/submission", window.RF_DATA ? { secrets: "1" } : (q.secrets ? { secrets: "1" } : {}));
  const fields = s.fields.map((f) => {
    const ta = h(f.limit > 300 ? "textarea" : "input", { id: "fld-" + f.id, "aria-describedby": "cnt-" + f.id, value: f.resolved, spellcheck: "true" });
    if (ta.tagName === "TEXTAREA") ta.value = f.resolved;
    const cnt = h("span", { class: "count", id: "cnt-" + f.id, "aria-live": "polite" });
    const upd = () => { const n = ta.value.length; cnt.textContent = `${n} / ${f.limit}`; cnt.classList.toggle("over", n > f.limit); };
    ta.addEventListener("input", upd); upd();
    return h("div", { class: "field" }, h("div", { class: "head" }, h("label", { for: "fld-" + f.id }, h("b", {}, f.label), f.text !== undefined && f.text !== null && f.id !== "challenge" ? h("span", { class: "draft" }, "draft") : ""),
      h("span", {}, cnt, " ", copyBtn(() => ta.value))), ta,
      f.source ? h("div", { class: "muted small" }, "Drafted from: ", String(f.source).split(/;\s*/).map((x) => srcChip(x.trim().split(" ")[0], x.trim()))) : "",
      f.link && isUrl(f.resolved) ? h("div", { class: "small field-link" }, extLink(f.resolved, f.resolved)) : "",
      f.link ? h("div", { class: "muted small" }, "Set in content/submission.yaml → links." + f.link) : "");
  });
  const sec = s.secrets;
  main.append(pageHead("Submission", "One block per field of the submission form, with its limit, a live counter and a copy button. Edits here are not saved: change content/submission.yaml."),
    h("div", { id: "submission-fields" }, fields),
    h("h2", { class: "sec" }, "Mandatory deliverables"),
    h("div", { class: "card", id: "deliverables" }, s.deliverables.map((d) => h("div", { class: "check" }, h("span", { class: "glyph " + (d.ok ? "pass" : "fail") }, d.ok ? "✓" : "✗"),
      h("div", {}, h("b", {}, d.label), d.note ? h("div", { class: "muted small" }, d.note) : "",
        h("div", { class: "small" }, (d.detail || []).map((x) => x.link && x.ok && isUrl((s.links || {})[x.link])
          ? extLink(s.links[x.link], "✓ " + x.link + " ↗", "pill pass")
          : h("span", { class: "pill " + (x.ok ? "pass" : "fail") }, (x.ok ? "✓ " : "✗ ") + (x.path || x.link))))))) ),
    h("h2", { class: "sec" }, "No secrets"),
    sec ? h("div", { class: "card " + (sec.ok ? "" : "flat") }, h("div", { class: "check" }, h("span", { class: "glyph " + (sec.ok ? "pass" : "fail") }, sec.ok ? "✓" : "✗"),
      h("div", {}, h("b", {}, sec.ok ? "No secret-like values found in tracked files" : "Check these findings"),
        h("div", { class: "small muted" }, `${sec.scanned} tracked text files scanned; .env ignored: ${sec.env_ignored ? "yes" : "NO"}; .env files tracked: ${sec.env_tracked.length}`),
        sec.hits.length ? h("ul", { class: "small" }, sec.hits.slice(0, 30).map((x) => h("li", { class: "mono" }, `${x.path} (${x.count})`))) : "",
        (sec.fixtures || []).length ? h("div", { class: "small muted" }, "Test fixtures with fake secret-shaped values (by design, to test redaction): ", sec.fixtures.map((x) => h("code", {}, `${x.path} (${x.count}) `))) : "",
        h("div", { class: "small muted" }, sec.how))))
      : h("div", { class: "card flat" }, h("p", {}, "The scan reads every tracked text file, so it runs on request."), h("a", { class: "btn", href: link("factory/submission", { secrets: "1" }) }, "Run the check")),
    h("h2", { class: "sec" }, "Technologies and reused components"),
    h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, h("th", {}, "Component"), h("th", {}, "Used for"))),
      h("tbody", {}, (s.reused || []).map((r) => h("tr", {}, h("td", {}, r.name), h("td", {}, r.use)))))));
}

// ---------- limitations and disclosure ----------
async function viewFactoryLimits(main) {
  await loadBase();
  const s = await api("p/submission", {});
  main.append(pageHead("Limitations and disclosure", "What is measured as a limit, which components are reused, where AI was used and how each output was checked, and the manual edits."),
    sectionBlock("factory", "limits"),
    h("h2", { class: "sec" }, "Reused components ", srcChip("README.md")),
    h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, h("th", {}, "Component"), h("th", {}, "Used for"))),
      h("tbody", {}, (s.reused || []).map((r) => h("tr", {}, h("td", {}, r.name), h("td", {}, r.use)))))),
    sectionBlock("factory", "ai-use"),
    sectionBlock("factory", "manual-edits"),
    h("p", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); openSource("MANUAL_EDITS.md"); } }, "Open MANUAL_EDITS.md"), " · ",
      h("a", { href: "#", onclick: (e) => { e.preventDefault(); openSource("KNOWN_LIMITATIONS.md"); } }, "Open KNOWN_LIMITATIONS.md")));
}

// ---------- run it (live demo through the existing session engine; recorded fallback) ----------
let RUN_POLL = null;
const STOP_RUN = () => { if (RUN_POLL) { clearInterval(RUN_POLL); RUN_POLL = null; } };
window.addEventListener("hashchange", STOP_RUN);

function stepList(steps, states, opt) {
  const ul = h("ol", { class: "steps", "aria-label": "Pipeline steps" });
  steps.forEach((st, i) => {
    const s = states[st.id] || { status: "pending" };
    const g = { pass: ["✓", "pass"], fail: ["✗", "fail"], error: ["!", "fail"], skip: ["–", "pending"], running: ["…", "running"], pending: ["·", "pending"] }[s.status] || ["·", "pending"];
    const isOpen = opt.open && opt.open.has(st.id);
    const io = h("div", { class: "io", hidden: !isOpen },
      h("div", {}, h("div", { class: "muted small" }, "Input"), h("pre", { class: "code" }, s.input === undefined ? "(see the step debugger)" : JSON.stringify(s.input, null, 1))),
      h("div", {}, h("div", { class: "muted small" }, "Output"), h("pre", { class: "code" }, s.output === undefined || s.output === null ? "–" : JSON.stringify(s.output, null, 1))));
    const btn = h("button", { type: "button", "aria-expanded": isOpen ? "true" : "false" },
      h("span", { class: "glyph " + g[1], "aria-label": s.status }, g[0]),
      h("span", {}, h("b", {}, `${i + 1}. ${st.name}`)),
      h("span", { class: "muted small" }, s.seconds ? `${s.seconds}s` : s.status));
    btn.addEventListener("click", () => {
      io.hidden = !io.hidden; btn.setAttribute("aria-expanded", io.hidden ? "false" : "true");
      if (opt.open) { if (io.hidden) opt.open.delete(st.id); else opt.open.add(st.id); }
    });
    ul.append(h("li", {}, btn, io));
  });
  return ul;
}

async function viewFactoryRun(main, q) {
  await loadBase();
  STOP_RUN();
  if (window.CREATE_STOP) window.CREATE_STOP();
  const statik = !!window.RF_DATA;
  const block1 = window.CREATE_BLOCK ? await window.CREATE_BLOCK(statik) : "";  // v1.9 Stage 8
  const opts = await api("p/run-options", statik ? { static: "1" } : {});
  const intro = section("factory", "run-intro");
  const picked = q.id || (opts.specs[0] || {}).id;
  // grouped by who made the task's idea and spec: the factory's own work first, Claude Code sessions last
  const sel = h("select", { "aria-label": "Task" }, (opts.groups || []).map((g) => {
    const items = opts.specs.filter((s) => s.group === g.id);
    return items.length ? h("optgroup", { label: `${g.label} (${items.length})` }, items.map((s) => h("option", { value: s.id, selected: s.id === picked },
      `${s.feature} (${s.set}${s.counted ? "" : ", not counted"}${s.runnable || s.group === "made" ? "" : ", recorded"})`))) : null;
  }));
  const spec = () => opts.specs.find((s) => s.id === sel.value) || {};
  const d = opts.docker || {};
  const made = spec().group === "made";
  const canLive = !statik && d.available && !d.busy && spec().runnable;
  const why = made ? "made live on this page: build and validate it below (not counted)" : statik ? "static snapshot: recorded runs only" : spec().flow !== "spec_compiled" ? "recorded only: the live run covers the spec-compiled flow" : !d.available ? "Docker is not available: showing a recorded run" : d.busy ? `Docker is busy (${d.running} running containers): showing a recorded run` : !spec().runnable ? "this spec lives on another branch: recorded run only" : "Docker is free";
  const start = h("button", { class: "btn", type: "button", disabled: !canLive }, "Start live run");
  const recBtn = h("button", { class: "btn ghost", type: "button" }, "Show recorded run");
  const out = h("div", { id: "run-output" });
  sel.addEventListener("change", () => { location.hash = link("factory/run", { id: sel.value }); });
  recBtn.addEventListener("click", () => { location.hash = link("factory/run", { id: sel.value, rec: "1" }); });
  start.addEventListener("click", async () => {  // v1.9 Stage 8: the allowed runner/start route (Harbor's oracle on the shipped package)
    start.disabled = true;
    try {
      const r = await post("runner/start", { id: sel.value, kind: "oracle" });
      if (r.busy) { flash("Busy: " + r.why, true); start.disabled = false; return; }
      location.hash = link("factory/package", { id: sel.value, kind: "oracle", mode: "live", run: r.run });
    } catch (e) { flash(e.message, true); start.disabled = false; }
  });
  const cmd = (spec().cli || []).join("\n");
  const mb = spec().made_by || {};
  main.append(pageHead("Run it", intro ? intro.body : ""), block1,
    h("h2", { class: "sec" }, "2. Build and validate"),
    h("div", { class: "card", id: "run-panel" },
      h("div", { class: "filterbar" }, h("label", {}, "Task", sel), start, recBtn,
        h("span", { class: "pill " + (canLive || made ? "badge-live" : "badge-rec") }, made ? "made here" : canLive ? "live available" : "recorded"), h("span", { class: "muted small" }, why)),
      h("div", { class: "tags", id: "run-made-by" }, h("span", { class: "pill" }, RUN_FLOW_LABEL[spec().flow] || spec().flow),
        h("span", { class: "small" }, `Plan: ${mb.plan || "?"} · Idea: ${mb.idea || "?"} · Spec: ${mb.spec || "?"}`),
        h("span", { class: "pill " + (spec().counted ? "pass" : "") }, spec().counted ? "counted" : "shown, not counted")),
      h("div", { class: "muted small" }, "The equivalent CLI (the submission is the CLI; this page shows what it does):"), cmdBox(cmd),
      opts.sessions.length ? h("details", { class: "small" }, h("summary", {}, `Captured sessions of this flow (${opts.sessions.length})`),
        h("ul", {}, opts.sessions.slice(0, 15).map((s) => h("li", {}, h("a", { href: link("factory/run", { id: sel.value, sid: s.sid }) }, s.sid), ` · ${s.status} · ${s.spec || ""}`)))) : ""),
    out);
  if (made) { start.style.display = "none"; recBtn.style.display = "none"; return window.MADE_BLOCK(out, spec()); }
  if (q.sid && !statik) return runLive(out, q.sid, opts);
  return runRecorded(out, sel.value, opts);
}

const RUN_FLOW_LABEL = {
  spec_compiled: "Spec-compiled flow: code makes everything after the spec",
  drafting: "Drafting flow: one model call per role, code checks between them",
  localflow: "Local drafting flow: small model steps, each checked by code",
  setb: "Factory run: a chooser picks from code-made lists, code writes the rest",
  made: "Made live on this page: a chooser picked, code wrote the spec; not counted",
};
const RUN_RECORD_LABEL = { spec_compiled: "pipeline.json", drafting: "attempt record", localflow: "attempt record", setb: "provenance record" };

function harborSummary(hb) {
  if (!hb) return h("p", { class: "nm" }, "No Harbor record for this task.");
  const row = (k, v, t) => h("tr", {}, h("td", {}, k), h("td", { class: "mono" }, v === undefined || v === null ? "–" : String(v)), h("td", { class: "muted small" }, t || ""));
  return h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, h("th", {}, "Harbor run"), h("th", {}, "reward"), h("th", {}, "detail"))),
    h("tbody", {}, row("verdict", hb.verdict), row("oracle", hb.oracle, hb.oracle_text), row("nop", hb.nop, hb.nop_text),
      ...(hb.wrong || []).map((w, i) => row("wrong " + ((hb.wrong_ids || [])[i] || i + 1), w)), row("oracle repeat", hb.repeat, hb.repeat_text))));
}

async function runRecorded(out, id, opts) {
  const r = await api("p/recorded", { id });
  const flow = r.flow || "spec_compiled";
  const steps = (opts.flows && opts.flows[flow]) || opts.steps;
  const states = Object.fromEntries(r.steps.map((s) => [s.id, s]));
  const last = steps.length ? steps[steps.length - 1].id : null;
  out.replaceChildren(
    h("div", { class: "tags" }, h("span", { class: "pill badge-rec" }, "recorded"), h("span", { class: "muted small" }, `Rebuilt from the committed evidence of ${r.id}. `, srcChip(r.pipeline, RUN_RECORD_LABEL[flow] || "record"), " ", srcChip(r.harbor_source, "Harbor report"))),
    h("div", { class: "run-stack" },
      h("div", {}, h("h3", { class: "sub" }, "Steps"), stepList(steps, states, { open: new Set([flow === "localflow" ? "idea" : last]) })),
      r.kill_matrix ? h("div", {}, h("h3", { class: "sub" }, "Kill matrix (recorded)"), killMatrix(r.kill_matrix, { id: "run-matrix" }))
        : h("div", {}, h("h3", { class: "sub" }, "Harbor validation (recorded)"), harborSummary(r.harbor),
          h("p", { class: "muted small" }, "Set B ships each task's Harbor rewards, not its per-test results, so there is no kill matrix here."))));
}

async function runLive(out, sid, opts) {
  const open = new Set();
  const tick = async () => {
    let v, lm = null, lg = null;
    try { v = await api("debug/session", { sid }); } catch (e) { out.replaceChildren(h("p", { class: "err" }, e.message)); STOP_RUN(); return; }
    const states = {};
    for (const t of v.timeline) if (t.step) states[t.step] = { status: t.status === "start" ? "pass" : t.status, output: t.metrics, seconds: t.seconds };
    if (v.running_step) states[v.running_step] = { status: "running" };
    const running = v.status === "running" || v.status === "paused-model";
    const last = v.timeline[v.timeline.length - 1] || {};
    try { lg = await api("debug/log", { sid, n: String(running ? (last.n || 0) + 1 : (last.n || 0)) }); } catch (e) { lg = null; }
    if (states["task-build"] || v.running_step === "task-validate") { try { lm = await api("p/live", { sid }); } catch (e) { lm = null; } }
    const tail = lg ? [lg.log || "", ...(lg.files || []).map((f) => `--- ${f.path}\n${f.tail}`)].join("\n").split("\n").slice(-60).join("\n") : "";
    out.replaceChildren(
      h("div", { class: "tags" }, h("span", { class: "pill badge-live" }, running ? "live · running" : "live · " + v.status), h("span", { class: "mono small" }, sid),
        h("a", { href: link("dsession", { sid }), class: "small" }, "open in the step debugger"), v.message ? h("span", { class: "small muted" }, v.message) : ""),
      h("div", { class: "run-stack" },
        h("div", {}, h("h3", { class: "sub" }, "Steps"), stepList(opts.steps, states, { open })),
        h("div", {}, h("h3", { class: "sub" }, "Kill matrix (fills in as each Harbor run ends)"),
          lm && lm.columns && lm.columns.length ? killMatrix(lm, { id: "run-matrix" }) : h("p", { class: "nm" }, "Waiting for the package to be built and the first Harbor run to finish."),
          h("details", { open: running }, h("summary", {}, "Log tail"), h("pre", { class: "code" }, tail || "(no output yet)")))));
    if (!running) STOP_RUN();
  };
  await tick();
  RUN_POLL = setInterval(tick, 3000);
}

Object.assign(window.EXTRA_VIEWS, {
  "factory/run": viewFactoryRun,
  factory: viewFactoryOverview, "factory/overview": viewFactoryOverview, "factory/tasks": viewFactoryTasks,
  "factory/task": viewFactoryTask, "factory/validation": viewFactoryValidation, "factory/variation": viewFactoryVariation,
  "factory/judging": viewFactoryJudging, "factory/submission": viewFactorySubmission, "factory/limits": viewFactoryLimits,
});
