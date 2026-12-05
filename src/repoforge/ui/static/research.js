// Research: start here (objective, 60-second step-through), how it works (pipeline explainer, ladder, LLM-Modulo),
// journey, results, AI's role, limits and next, glossary. Uses product.js and svg.js.
"use strict";

// ---------- start here ----------
async function viewResearchStart(main) {
  await loadBase();
  const s = section("research", "stepthrough");
  const items = listItems(s && s.body).map((x) => x);
  // stepthrough items are "- **Label**: caption" (no kind)
  const steps = String(s && s.body || "").split("\n").map((ln) => ln.match(/^- \*\*(.+?)\*\*\s*:\s*(.*)$/)).filter(Boolean).map((m, i) => ({ id: "s" + i, label: m[1], caption: m[2] }));
  void items;
  let cur = 0;
  const holder = h("div", {});
  const caption = h("p", { class: "caption", "aria-live": "polite" });
  const back = h("button", { class: "btn ghost", type: "button" }, "Back");
  const next = h("button", { class: "btn", type: "button" }, "Next");
  const counter = h("span", { class: "muted small" });
  const draw = () => {
    const svg = SVG.flow(steps.map((x, i) => ({ id: x.id, label: x.label, kind: i === steps.length - 1 ? "harbor" : i < 1 ? "human" : i === 1 ? "human" : i === 4 ? "search" : "code" })),
      { cols: steps.length, bw: 150, bh: 64, selected: steps[cur] && steps[cur].id, title: "From a feature idea to a proven task",
        desc: steps.map((x, i) => `${i + 1}. ${x.label}: ${x.caption}`).join(" "), onClick: (id) => { cur = steps.findIndex((x) => x.id === id); draw(); } });
    holder.replaceChildren(svg);
    caption.replaceChildren(h("b", {}, `${cur + 1}. ${steps[cur].label}: `), steps[cur].caption);
    back.disabled = cur === 0; next.disabled = cur === steps.length - 1;
    counter.textContent = `${cur + 1} of ${steps.length}`;
  };
  back.addEventListener("click", () => { if (cur > 0) { cur--; draw(); } });
  next.addEventListener("click", () => { if (cur < steps.length - 1) { cur++; draw(); } });
  main.append(pageHead("Start here", "This page answers one question: what is the research trying to show, and why should an evaluator care? Then it walks the whole pipeline in six steps."),
    sectionBlock("research", "objective"),
    sectionBlock("research", "why"),
    h("h2", { class: "sec" }, "Sixty seconds: step through it"),
    h("div", { class: "card", id: "stepthrough", "data-gloss": "1" }, holder, caption, h("div", { class: "stepper-nav" }, back, next, counter),
      SVG.table(["#", "Step", "What happens"], steps.map((x, i) => [String(i + 1), x.label, x.caption]))),
    sectionBlock("research", "findings"));
  if (steps.length) draw();
}

// ---------- how it works ----------
function blocksOf(body) {
  const out = {};
  let cur = null;
  for (const ln of String(body || "").split("\n")) {
    const m = ln.match(/^###\s+([\w\-]+)\s*$/);
    if (m) { cur = out[m[1]] = { id: m[1], lines: [], sources: [] }; continue; }
    if (!cur) continue;
    const src = ln.match(/<!--\s*source:\s*(.+?)\s*-->/);
    if (src) { cur.sources.push(...src[1].split(/;\s*/)); continue; }
    const f = ln.match(/^\*\*(.+?)\.\*\*\s*(.*)$/);
    if (f) cur[f[1].toLowerCase()] = f[2];
  }
  return out;
}

async function viewResearchHow(main, q) {
  await loadBase();
  const intro = section("research", "how-intro");
  const blocks = blocksOf(intro && intro.body);
  const [ex, dl, tasks] = await Promise.all([api("p/example", {}), api("p/decision-log", {}), api("p/tasks", {})]);
  const order = [["spec", "Spec (IR)"], ["oracle", "Interpreter"], ["tests", "Tests"], ["reference", "Code ladder"], ["mutants", "Wrong solutions"], ["instruction", "Instruction"], ["harbor", "Harbor"]];
  let sel = q.block && blocks[q.block] ? q.block : "oracle";
  const diagram = h("div", { id: "pipeline-diagram" });
  const panel = h("aside", { class: "panel", id: "side-panel", "aria-live": "polite" });
  const example = (id) => {
    const pre = (t, n) => h("pre", { class: "code" }, String(t || "").split("\n").slice(0, n || 18).join("\n"));
    switch (id) {
      case "spec": return [h("div", { class: "muted small" }, "Input: the spec file ", srcChip(ex.spec)), pre(ex.spec_excerpt, 26)];
      case "oracle": return [h("div", { class: "muted small" }, `Output: ${ex.cases.length} of the derived cases (${ex.cases_how === "deriver" ? "re-derived now by the repository's deriver" : "from tags"})`),
        h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Case", "Rule", "Kind", "Expected"].map((x) => h("th", {}, x)))),
          h("tbody", {}, ex.cases.slice(0, 8).map((c) => h("tr", {}, h("td", { class: "mono" }, c.case), h("td", { class: "mono" }, c.rule), h("td", {}, c.kind), h("td", { class: "small" }, `${c.outcome || ""} ${c.detail || ""}`))))))];
      case "tests": return [h("div", { class: "muted small" }, "Output: the pipeline's test record and Docker sanity run ", srcChip(ex.pipeline)), pre(JSON.stringify({ tests: ex.tests, docker: ex.docker && { pin: ex.docker.pin, reference: ex.docker.reference } }, null, 1), 20)];
      case "reference": return [h("div", { class: "muted small" }, "Output: each hole of the reference and the rung that filled it ", srcChip(ex.pipeline)),
        h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("tbody", {}, (ex.holes || []).map((x) => h("tr", {}, h("td", {}, x.hole), h("td", {}, x.rung), h("td", { class: "mono small" }, String(x.value).slice(0, 60))))))),
        pre(ex.reference_diff, 16)];
      case "mutants": return [h("div", { class: "muted small" }, "Output: the spec mutants and whether each compiled ", srcChip(ex.pipeline)),
        h("ul", { class: "small" }, (ex.mutants || []).map((m) => h("li", {}, h("code", {}, m.id), m.compiled ? " compiled" : " no binding (not compiled)", ": ", m.breaks))),
        h("div", { class: "small" }, "Kill rate: ", JSON.stringify(ex.kill_rate))];
      case "instruction": return [h("div", { class: "muted small" }, "Output: the instruction ", srcChip(ex.instruction_source)), pre(ex.instruction, 18)];
      case "harbor": return ex.harbor ? [h("div", { class: "muted small" }, "Output: Harbor's verdict ", srcChip(ex.harbor.source)),
        h("dl", { class: "kv" }, h("dt", {}, "Verdict"), h("dd", {}, verdictPill(ex.harbor.verdict)), h("dt", {}, "Reference"), h("dd", {}, `${ex.harbor.oracle} (${ex.harbor.oracle_text})`),
          h("dt", {}, "No patch"), h("dd", {}, `${ex.harbor.nop} (${ex.harbor.nop_text})`), h("dt", {}, "Wrong patches"), h("dd", {}, (ex.harbor.wrong || []).join(", ")), h("dt", {}, "Repeat"), h("dd", {}, String(ex.harbor.repeat)))] : [h("p", { class: "nm" }, "not measured yet")];
      default: return [];
    }
  };
  const happened = (id) => {
    switch (id) {
      case "oracle": return `The interpreter computed ${ex.cases.length ? "every" : "no"} case's outcome; Phase 0's calibration found its only disagreements were a spec omission.`;
      case "tests": return ex.docker ? `At the pin ${ex.docker.pin.failed} failed and ${ex.docker.pin.passed} passed (the guards); with the reference ${ex.docker.reference.passed} passed.` : "";
      case "reference": return ex.determinism ? `${ex.determinism.holes} holes: ${ex.determinism.deterministic} by bindings, ${ex.determinism.search} by search, ${ex.determinism.unresolved} unresolved.` : "";
      case "mutants": return ex.kill_rate ? `${ex.kill_rate.killed} of ${ex.kill_rate.compiled_and_different} compiled, non-equivalent mutants killed.` : "";
      case "harbor": return ex.harbor ? `Harbor's verdict: ${ex.harbor.verdict}.` : "";
      case "instruction": return "Rendered from the spec; the leak check found nothing to remove.";
      case "spec": return "The spec loaded and validated; every later step reads it.";
      default: return "";
    }
  };
  const drawPanel = () => {
    const b = blocks[sel] || {};
    const lab = (order.find((o) => o[0] === sel) || [sel, sel])[1];
    panel.replaceChildren(h("h3", {}, lab), h("div", { "data-gloss": "1" },
      h("h4", {}, "What it does and why"), h("p", {}, b["what and why"] || ""),
      h("h4", {}, "Who does it"), h("span", { class: "pill accent" }, b.who || ""),
      h("h4", {}, "A real example (input → output)"), ...example(sel),
      h("h4", {}, "What was expected"), h("p", {}, b.expected || ""),
      h("h4", {}, "What actually happened"), h("p", {}, happened(sel), " ", srcChip(ex.pipeline, "pipeline.json")),
      b.sources && b.sources.length ? h("div", { class: "small muted" }, "Sources: ", b.sources.map((x) => srcChip(x.trim()))) : ""));
    glossaryWrap(panel);
  };
  const drawDiagram = () => {
    diagram.replaceChildren(SVG.figure(SVG.flow(order.map(([id, lab]) => ({ id, label: lab, sub: (blocks[id] || {}).who, kind: { human: "human", code: "code", search: "search", harbor: "harbor" }[(blocks[id] || {}).who] || "code" })),
      { cols: 4, snake: true, bw: 170, bh: 62, selected: sel, title: "The spec-compiled pipeline", desc: "Seven steps; select one to open its details.",
        onClick: (id) => { sel = id; drawDiagram(); drawPanel(); panel.focus && panel.focus(); } }),
    { header: ["Step", "Who", "What and why"], rows: order.map(([id, lab]) => [lab, (blocks[id] || {}).who || "", (blocks[id] || {})["what and why"] || ""]) }));
  };
  drawDiagram(); drawPanel();
  panel.tabIndex = -1;

  // the ladder: reference rung per counted task (computed)
  const lad = (P.metrics["ladder.reference"] || {}).value || {};
  const tot = Object.values(lad).reduce((a, b) => a + b, 0) || 1;
  const RL = { code: "Code (bindings)", search: "Search", advisor: "Advisor (model chooses)", writer: "Model writer", human: "Human" };
  const ladder = SVG.hbars(Object.keys(RL).map((k) => ({ label: RL[k], value: (lad[k] || 0) / tot, text: `${lad[k] || 0} of ${tot} references`, cls: "" })),
    { title: "The code ladder: which rung made each counted task's reference", desc: Object.keys(RL).map((k) => `${RL[k]} ${lad[k] || 0}`).join(", "), labelWidth: 190, barWidth: 360 });
  // the decision log
  const rows = (dl.log || []).map((e) => {
    if (e.type === "question") return h("tr", {}, h("td", {}, e.seq), h("td", {}, h("b", {}, "question: " + e.kind)), h("td", {}, `${e.options} options listed by code`), h("td", { class: "mono small" }, (e.answer || []).slice(0, 3).join(", ") + ((e.answer || []).length > 3 ? " …" : "")), h("td", {}, e.valid ? "valid id(s)" : "invalid"));
    if (e.type === "decision") return h("tr", {}, h("td", {}, e.seq), h("td", {}, "decision: " + e.kind), h("td", { class: "small" }, e.label || e.site || ""), h("td", { class: "mono small" }, Array.isArray(e.value) ? e.value.slice(0, 3).join(", ") : String(e.value)), h("td", {}, ""));
    if (e.type === "check") return h("tr", {}, h("td", {}, e.seq), h("td", {}, h("b", {}, "check (code runs the tests)")), h("td", { class: "mono small" }, e.candidate), h("td", {}, e.ok ? h("span", { class: "pill pass" }, "✓ passed") : h("span", { class: "pill fail" }, "✗ failed")), h("td", {}, `${e.seconds}s`));
    if (e.type === "verdict") return h("tr", {}, h("td", {}, e.seq), h("td", {}, h("b", {}, "verdict")), h("td", {}, `${e.site} · ${e.template}`), h("td", { class: "mono small" }, JSON.stringify(e.fills)), h("td", {}, `${e.compiles} compile, ${e.questions} questions`));
    return h("tr", {}, h("td", {}, e.seq), h("td", {}, e.type), h("td", {}), h("td", {}), h("td", {}));
  });
  main.append(pageHead("How it works", "This page answers: what happens to a spec, step by step, and who (code, search, a model or Harbor) does each step? Click a block to see a real example from a committed run."),
    h("div", { class: "split" }, h("div", {}, diagram), panel),
    sectionBlock("research", "ladder"),
    h("div", { class: "card", id: "ladder" }, SVG.figure(ladder, { header: ["Rung", "References"], rows: Object.keys(RL).map((k) => [RL[k], String(lad[k] || 0)]) }),
      h("div", { class: "small muted" }, "Computed from every counted task's contract ", srcChip("src/repoforge/ui/content/submission.yaml"), ". All five artefacts: ", metricEl("ladder.artefacts"))),
    sectionBlock("research", "modulo"),
    h("div", { class: "card", id: "modulo" },
      h("div", { class: "tags" }, h("b", {}, `Item ${dl.item} (${dl.ranker} ranker): ${dl.sites} sites and ${dl.candidates} candidate edits listed by code`), " ",
        dl.replay.identical ? h("span", { class: "pill pass" }, "✓ replayed: byte-identical, no model") : h("span", { class: "pill fail" }, "replay not found"), srcChip(dl.source, "decision log"), srcChip(dl.replay.source, "replay")),
      h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["#", "Event", "What", "Answer / value", "Result"].map((x) => h("th", {}, x)))), h("tbody", {}, rows))),
      dl.replay.line ? h("p", { class: "small mono" }, dl.replay.line) : "",
      h("h4", {}, "The accepted patch (code wrote it) ", srcChip(dl.diff_source)), codeDiff(dl.diff)));
  void tasks;
}

// ---------- journey ----------
async function viewResearchJourney(main) {
  await loadBase();
  const j = await api("p/journey", {});
  const intro = section("research", "journey-intro");
  const blocks = blocksOf(intro && intro.body);
  const cards = j.phases.map((ph, i) => {
    const b = blocks[ph.id] || {};
    const isStages = ph.id === "wave-1";
    const bars = ph.targets.filter((t) => t.value !== null && t.value !== undefined);
    const chart = bars.length ? SVG.hbars(bars.map((t) => ({ label: t.name.length > 34 ? t.name.slice(0, 33) + "…" : t.name, value: t.value, threshold: t.threshold,
      cls: t.met === "met" || t.met === "done" ? "met" : t.met === "missed" ? "missed" : "other", text: t.met })), { title: `${ph.name} targets`, desc: bars.map((t) => `${t.name}: ${t.result} (${t.met})`).join("; "), labelWidth: 250, barWidth: 150, textWidth: 70 }) : null;
    return h("article", { class: "card phase-card", id: "phase-" + ph.id, "data-gloss": "1" },
      h("div", { class: "tags" }, h("h3", {}, ph.name), srcChip(ph.source, "report")),
      ph.available ? "" : h("p", { class: "nm" }, "Not in this clone (branch missing)."),
      h("p", { class: "q" }, b.question || ""),
      h("p", { class: "small" }, h("b", {}, "Built: "), b.built || ""),
      chart ? SVG.figure(chart) : "",
      h("details", { open: true }, h("summary", { class: "small" }, isStages ? "Stages" : "Targets, as reported"),
        h("ul", { class: "small" }, ph.targets.map((t) => h("li", {}, h("span", { class: "status-" + t.met }, (t.met === "met" || t.met === "done" ? "✓ " : t.met === "missed" ? "✗ " : "• ") + t.met), " ", h("b", {}, t.name), ": ", t.result)))),
      h("p", { class: "small" }, h("b", {}, "Taught: "), b.taught || ""),
      h("p", { class: "small" }, h("b", {}, "Next: "), b.next || ""),
      i + 1 < j.phases.length ? h("div", { class: "ledto" }, `→ led to ${j.phases[i + 1].name}`) : "");
  });
  main.append(pageHead("Journey", "This page answers: what did each phase ask, what did it build, which targets did it meet or miss, and what did that change? Targets are read from each phase's report when the page renders."),
    md(intro ? intro.body.split("\n### ")[0] : ""),
    h("div", { class: "journey", id: "journey" }, cards));
}

// ---------- results ----------
async function viewResearchResults(main) {
  await loadBase();
  const m = P.metrics;
  const r = (id) => ratio(id);
  const card = (title, caption, fig, sources) => h("div", { class: "card" }, h("h3", {}, title), h("p", { class: "small muted" }, caption), fig, h("div", { class: "foot" }, "Sources: ", sources.map((s) => srcChip(s))));
  const lad = (m["ladder.artefacts"] || {}).value || {};
  const st = SVG.stack([["code", "code"], ["search", "search"], ["advisor", "advisor"], ["writer", "writer"], ["human", "human"]].map(([k, l]) => ({ label: l, value: lad[k] || 0, cls: "rung-" + k })),
    { title: "Who made the artefacts of the counted tasks", desc: Object.entries(lad).map(([k, v]) => `${k} ${v}`).join(", ") });
  const cov = SVG.hbars([["rq1.phase0", "Phase 0, history (hand label)"], ["rq1.phase1_dev", "Phase 1, dev (fitted)"], ["rq1.phase1_heldout", "Phase 1, held-out"], ["rq1.phase2_b3", "Phase 2, blind batch B3"]]
    .map(([id, l]) => ({ label: l, value: r(id), text: metricText(id), cls: id.includes("dev") ? "other" : "" })), { title: "Share of real commits the spec language encodes", desc: "Phase 0 history, Phase 1 dev and held-out, Phase 2 last blind batch", labelWidth: 210, barWidth: 280 });
  const fun = SVG.hbars([["p4.site_recall_e1_heldout", "the true site is listed"], ["p4.combo_e1_heldout", "a passing candidate exists"], ["p4.accept_e1_heldout", "accepted (model ranker)"]]
    .map(([id, l]) => ({ label: l, value: r(id), text: metricText(id) })), { title: "Phase 4 funnel, E1 held-out", desc: "site recall, combination recall, acceptance", labelWidth: 200, barWidth: 280 });
  const mhr = SVG.vbars([{ label: "dev", values: [r("p4.mhr.dev_model"), r("p4.mhr.dev_heuristic"), r("p4.mhr.dev_random")], texts: [metricText("p4.mhr.dev_model"), metricText("p4.mhr.dev_heuristic"), metricText("p4.mhr.dev_random")] },
    { label: "held-out", values: [r("p4.mhr.heldout_model"), r("p4.mhr.heldout_heuristic"), null], texts: [metricText("p4.mhr.heldout_model"), metricText("p4.mhr.heldout_heuristic"), "not run"] }],
  [{ label: "model", cls: "rung-advisor" }, { label: "heuristic (generator order)", cls: "rung-search" }, { label: "random", cls: "rung-human" }], { title: "Accepted with the same lists and budgets", desc: "model vs heuristic vs random, dev and held-out", groupWidth: 230 });
  const rep = SVG.hbars([["p3.repro", "Phase 3 writer: same patch twice"], ["replay.phase4", "Phase 4: rebuilt from decision log"], ["replay.phase5", "Phase 5: rebuilt from decision log"]]
    .map(([id, l]) => ({ label: l, value: r(id), text: metricText(id), cls: id.startsWith("p3") ? "missed" : "met" })), { title: "Reproducibility of model-rung patches", desc: "Phase 3 vs Phase 4 and 5", labelWidth: 230, barWidth: 260 });
  const t = await api("p/tasks", {});
  const p5 = t.tasks.filter((c) => c.set === "phase5");
  main.append(pageHead("Results", "This page answers: what does the evidence say? Each finding is a small chart computed from committed files; open the data table or the source under each."),
    h("div", { class: "grid g2", id: "results" },
      card("Correctness artefacts are made by code", `Tests and instructions by code: ${metricText("ladder.code_share")} counted tasks. Across all five artefacts:`, SVG.figure(st, { header: ["Rung", "Artefacts"], rows: Object.entries(lad).map(([k, v]) => [k, String(v)]) }), ["src/repoforge/ui/content/submission.yaml"]),
      card("Coverage of real history stayed low", "The spec language grew to cover the commits it was fitted to, but unseen commits stayed low: help output, parser mechanics and multi-site rework had no operations or bindings.", SVG.figure(cov, { header: ["Set", "Encodable"], rows: [["Phase 0", metricText("rq1.phase0")], ["Phase 1 dev", metricText("rq1.phase1_dev")], ["Phase 1 held-out", metricText("rq1.phase1_heldout")], ["Phase 2 B3", metricText("rq1.phase2_b3")]] }),
        ["docs/research/phase0/PHASE0_RESULTS.md", "docs/research/phase1/PHASE1_RESULTS.md", "docs/research/phase2/PHASE2_RESULTS.md"]),
      card("Phase 4 funnel", "Code lists the right site almost always; the passing edit often exists but sits beyond the compile budget; the model's ranking is what brings it forward.", SVG.figure(fun, { header: ["Stage", "Share"], rows: [["site recall", metricText("p4.site_recall_e1_heldout")], ["passing candidate exists", metricText("p4.combo_e1_heldout")], ["accepted", metricText("p4.accept_e1_heldout")]] }), ["docs/research/phase4/PHASE4_RESULTS.md"]),
      card("Model vs heuristic vs random", "Same questions, lists, budgets and spec interpreter; only the answers differ.", SVG.figure(mhr, { header: ["Split", "Model", "Heuristic", "Random"], rows: [["dev", metricText("p4.mhr.dev_model"), metricText("p4.mhr.dev_heuristic"), metricText("p4.mhr.dev_random")], ["held-out", metricText("p4.mhr.heldout_model"), metricText("p4.mhr.heldout_heuristic"), "not run"]] }), ["docs/research/phase4/PHASE4_RESULTS.md"]),
      card("Reproducibility: writer vs decision log", "Phase 3's writer rarely wrote the same patch twice; since Phase 4 every accepted advisor patch is rebuilt from its decision log with no model.", SVG.figure(rep, { header: ["Measure", "Result"], rows: [["Phase 3 writer", metricText("p3.repro")], ["Phase 4 replay", metricText("replay.phase4")], ["Phase 5 replay", metricText("replay.phase5")]] }), ["docs/research/phase3/PHASE3_RESULTS.md", "docs/research/phase4/PHASE4_RESULTS.md", "research/phase5:PITCH_NUMBERS.md"]),
      card("Phase 5's new tasks", p5.length ? "Built by the advisor rung (bundles of code-created edits); highest duplicate scores against the other counted tasks." : "Not present in this clone.",
        p5.length ? h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, ["Task", "Verdict", "Function", "Changed lines"].map((x) => h("th", {}, x)))),
          h("tbody", {}, p5.map((c) => h("tr", {}, h("td", {}, h("a", { class: "mono", href: "#/factory/task?id=" + c.id }, c.id)), h("td", {}, verdictPill(c.verdict)), h("td", {}, fmt3((c.nearest || {}).function)), h("td", {}, fmt3((c.nearest || {}).line))))))) : h("p", { class: "nm" }, "not measured yet"),
        ["research/phase5:docs/research/phase5/PHASE5_RESULTS.md", "research/phase5:docs/research/phase5/evidence/04/d7/d7.json"])));
}

// ---------- AI's role, limits, glossary ----------
async function viewResearchAI(main) {
  await loadBase();
  main.append(pageHead("AI's role", "This page answers: where is AI used, where is it not, and what accepts each AI output? Artefact by artefact."),
    sectionBlock("research", "ai-role", { noTitle: true }),
    h("div", { class: "grid g3" }, tile("prov.no_model_code", "references with no model-written code"), tile("p4.cap_hits", "advisor answers cut at the output cap (Phase 4)"), tile("cost.model_usd", "model spend")));
}

async function viewResearchLimits(main) {
  await loadBase();
  const src5 = "research/phase5:docs/research/phase5/PHASE5_RESULTS.md";
  let next = null, lim = null;
  try { next = await api("p/doc", { src: src5, section: "^Next phase" }); } catch (e) { next = null; }
  try { lim = await api("p/doc", { src: "KNOWN_LIMITATIONS.md" }); } catch (e) { lim = null; }
  const heads = lim ? lim.text.split("\n").filter((l) => /^##\s/.test(l)).map((l) => l.replace(/^##\s+/, "")) : [];
  main.append(pageHead("Limits and next", "This page answers: what is known not to work yet, and what comes next? Both are read from the repository when the page renders."),
    sectionBlock("factory", "limits"),
    h("h2", { class: "sec" }, "Next steps, from the latest phase report ", srcChip(src5)),
    next && next.text ? h("div", { class: "card" }, md(next.text)) : h("p", { class: "nm" }, "not in this clone"),
    h("h2", { class: "sec" }, "Known limitations file ", srcChip("KNOWN_LIMITATIONS.md")),
    h("p", { class: "muted" }, "Sections: ", heads.join(" · ")));
}

async function viewResearchGlossary(main, q) {
  await loadBase();
  const input = h("input", { type: "search", placeholder: "Search terms", "aria-label": "Search the glossary", value: q.q || "" });
  const list = h("dl", { class: "kv", id: "glossary-list" });
  const draw = () => {
    const s = input.value.trim().toLowerCase();
    list.replaceChildren(...P.glossary.slice().sort((a, b) => a.term.localeCompare(b.term)).filter((g) => !s || g.term.toLowerCase().includes(s) || g.short.toLowerCase().includes(s))
      .flatMap((g) => [h("dt", { class: "mono" }, g.term), h("dd", {}, g.short, " ", srcChip(g.source))]));
  };
  input.addEventListener("input", draw);
  draw();
  main.append(pageHead("Glossary", "Every term the tooltips use, in one searchable list; the tooltips across both functions read the same file."),
    h("div", { class: "filterbar" }, input, srcChip("src/repoforge/ui/content/glossary.yaml")), h("div", { class: "card" }, list));
}

Object.assign(window.EXTRA_VIEWS, {
  research: viewResearchStart, "research/start": viewResearchStart, "research/how": viewResearchHow,
  "research/journey": viewResearchJourney, "research/results": viewResearchResults, "research/ai": viewResearchAI,
  "research/limits": viewResearchLimits, "research/glossary": viewResearchGlossary,
});
