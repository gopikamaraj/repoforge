// v2.0 Stage 4/4b: the World engine section (overview, browse, update, review, versions and experiments, compare,
// spec language, gaps) and the Settings page, with one shared model-source selector. Uses app.js's h(), api(),
// link(), route() and debug.js's post(), flash(). All text goes in through textContent.
"use strict";

let WORLD_ES = null;
const WORLD_KEYS = {};  // job -> cancel key (only the page that started a job can cancel it)
function worldStop() { if (WORLD_ES) { WORLD_ES.close(); WORLD_ES = null; } }

function pill(text, cls) { return h("span", { class: "pill " + (cls || "") }, text); }
function provBadge(p) {
  const s = txt(p || "v1 build");
  const cls = s.startsWith("person") ? "accent" : s.startsWith("Claude Code") ? "agent" : s.startsWith("frontier") ? "warn" : s.includes("model") ? "" : "pass";
  return h("span", { class: "pill small " + cls, "data-prov": s, title: "provenance: who proposed it" }, s);
}
// V20-D33: who decided an item in review (shown only when a review decided it).
function decidedBadge(d) {
  if (!d) return "";
  const s = txt(d);
  return h("span", { class: "pill small " + (s.startsWith("person") ? "accent" : "agent"), "data-decided": s, title: "who decided it in review" }, "decided: " + s);
}
function head(title, lede) { return [h("h2", { class: "sec" }, title), lede ? h("p", { class: "muted small" }, lede) : ""]; }

// ---------------------------------------------------------------------------------------------- model-source selector
async function SOURCE_SELECT_IMPL({ id, allowed, note } = {}) {
  const box = h("fieldset", { class: "source-select", id: id || "source-select" }, h("legend", {}, "Model source"));
  let data;
  try { data = await api("settings/sources", {}); } catch (e) { box.append(h("p", { class: "err" }, e.message)); return { el: box, value: () => "code", model: () => null }; }
  const saved = sessionStorage.getItem("rf-source") || "code";
  const modelSel = h("select", { "aria-label": "Model", class: "source-model" });
  let current = null;
  const fillModels = (s) => {
    modelSel.replaceChildren(...(s.models || []).map((m) => h("option", { value: m, selected: m === s.default },
      m + ((s.tested || []).includes(m) ? " (tested)" : " (untested with RepoForge)"))));
    modelSel.hidden = !(s.models || []).length;
  };
  for (const s of data.sources) {
    const ok = s.live && (!allowed || allowed.includes(s.id));
    const why = !s.live ? s.reason : (!ok ? (note || "not offered here") : "");
    const r = h("input", { type: "radio", name: (id || "source") + "-radio", value: s.id, disabled: !ok, "data-source": s.id });
    if (ok && (s.id === saved || (!current && s.id === "code"))) { r.checked = true; current = s; }
    r.addEventListener("change", () => { current = s; sessionStorage.setItem("rf-source", s.id); fillModels(s); box.dispatchEvent(new Event("change")); });
    box.append(h("label", { class: "source " + (ok ? "" : "dead"), title: why || "" },
      h("span", { class: "dot " + (s.live ? "live" : "down"), "aria-hidden": "true" }), r, " " + s.label,
      why ? h("span", { class: "small muted" }, " (" + why + ")") : ""));
  }
  if (current && current.id !== saved && saved !== "code") sessionStorage.setItem("rf-source", current.id);
  box.append(modelSel);
  fillModels(current || data.sources[0]);
  return { el: box, value: () => (current ? current.id : "code"), model: () => (modelSel.hidden ? null : modelSel.value), sources: data.sources };
}
window.SOURCE_SELECT = SOURCE_SELECT_IMPL;

// ---------------------------------------------------------------------------------------------- job streaming
function jobPanel(prefix) {
  const steps = h("ol", { class: "phases", id: prefix + "-steps", "aria-live": "polite" });
  const log = h("pre", { class: "code log" });
  const out = h("div", { id: prefix + "-out" });
  const cancel = h("button", { type: "button", class: "btn danger", id: prefix + "-cancel" }, "Cancel");
  cancel.style.display = "none";
  const lines = [];
  const watch = (job, onEnd) => {
    worldStop(); steps.replaceChildren(); out.replaceChildren(); lines.length = 0;
    const es = new EventSource("/api/world/stream?job=" + encodeURIComponent(job));
    WORLD_ES = es;
    const on = (t, fn) => es.addEventListener(t, (ev) => fn(JSON.parse(ev.data)));
    on("start", (e) => steps.append(h("li", { class: "phase done" }, "$ " + e.command)));
    on("step", (e) => steps.append(h("li", { class: "phase done", "data-step": e.step }, h("b", {}, e.step),
      e.counts ? h("span", { class: "small muted" }, " " + JSON.stringify(e.counts).slice(0, 220)) : "",
      (e.rate_limited || []).length ? h("div", { class: "err small", "data-rate-limited": e.rate_limited.join(",") },
        `${e.rate_limited.join(", ")} refused requests (HTTP 403/429, a rate limit): this step's results from ${e.rate_limited.length > 1 ? "those sites" : "that site"} are missing. Try again later (GitHub's limit for requests without a token resets within an hour).`) : "")));
    on("log", (e) => { lines.push(e.line); log.textContent = lines.slice(-40).join("\n"); });
    on("result", (e) => out.append(resultView(e.view)));
    on("end", (e) => {
      es.close(); WORLD_ES = null; cancel.style.display = "none";
      out.append(h("p", { class: e.status === "done" ? "pill pass" : "err", id: prefix + "-status", "data-status": e.status },
        e.status === "done" ? "finished" : `${e.status}: ${e.message || ""}`));
      if (onEnd) onEnd(e);
    });
    if (WORLD_KEYS[job]) {
      cancel.style.display = ""; cancel.disabled = false;
      cancel.onclick = async () => { cancel.disabled = true; try { await post("world/job/cancel", { job, cancel_key: WORLD_KEYS[job] }); } catch (err) { flash(err.message, true); } };
    }
  };
  return { el: h("div", {}, cancel, h("h3", { class: "sub" }, "Stages"), steps, h("details", { class: "small" }, h("summary", {}, "Output"), log), out), watch };
}

function resultView(v) {
  const r = (v && v.result) || {};
  const c = r.counts || {};
  const run = v && v.run;
  return h("div", { class: "card flat", id: "world-result" },
    h("p", {}, h("b", {}, "Run "), h("code", {}, txt(run)), r.version ? [" made version ", h("b", { id: "world-result-version" }, txt(r.version))] :
      (r.experiment ? " (experiment: ACTIVE did not move; adopt it from Versions)" : "")),
    c.review ? h("p", { class: "small" }, `accepted ${c.review.new} new capabilities and ${c.review.merges} merges; ${c.review.queued} queued for review`) : "",
    h("p", { class: "small" }, h("a", { href: link("world/review", { run }) }, "Open the review queue"), " · ",
      h("a", { href: link("world/gaps", {}) }, "Re-fit gaps"), " · ", h("a", { href: link("world/versions", {}) }, "Versions")));
}

async function jobStart(name, body, panel, after) {
  const r = await post(name, body);
  if (r.busy) { flash("Busy: " + r.why, true); if (r.active) panel.watch(r.active.job, after); return null; }
  WORLD_KEYS[r.job] = r.cancel_key;
  panel.watch(r.job, after);
  return r;
}

// ---------------------------------------------------------------------------------------------- 1. overview
async function viewWorldOverview(main) {
  const ov = await api("world/overview", {});
  main.append(...head("World engine", "Counts are read from the active world version's files; hover a number for its source."),
    h("div", { class: "tiles", id: "world-counts" }, ov.counts.map((c) => h("div", { class: "tile", title: "source: " + c.source, "data-key": c.key },
      h("div", { class: "num" }, fmt(c.value)), h("div", { class: "small muted" }, c.label)))),
    h("h3", { class: "sub" }, "Versions"),
    h("ol", { class: "timeline", id: "world-timeline" }, ov.timeline.map((t) => h("li", { "data-version": t.version, class: t.version === ov.active ? "on" : "" },
      h("b", {}, "v" + t.version), t.version === ov.active ? pill("active", "pass") : "", " " + txt(t.reason),
      h("span", { class: "small muted" }, ` · by ${t.by} · ${txt(t.created).slice(0, 16)} · ` +
        Object.entries(t.added || {}).map(([k, n]) => `${k.replace(/_added$/, "")} +${n}`).join(", "))))));
}

// ---------------------------------------------------------------------------------------------- 2. browse
async function viewWorldBrowse(main, q) {
  if (!q.domain) {
    const b = await api("world/browse", {});
    main.append(...head("Browse", "Domains, their libraries and capabilities. Every capability shows a quote found verbatim in the library's documents."),
      h("div", { class: "tablewrap" }, h("table", { class: "t", id: "world-domains" }, h("thead", {}, h("tr", {}, h("th", {}, "Domain"), h("th", {}, "Libraries"), h("th", {}, "Capabilities"))),
        h("tbody", {}, b.domains.map((d) => h("tr", {}, h("td", {}, h("a", { href: link("world/browse", { domain: d.id }) }, d.name), h("div", { class: "small muted" }, short(d.description, 120))),
          h("td", {}, fmt(d.libraries)), h("td", {}, fmt(d.capabilities))))))));
    return;
  }
  const b = await api("world/browse", { domain: q.domain, q: q.q, language: q.language });
  const input = h("input", { type: "search", placeholder: "search capabilities", value: q.q || "", "aria-label": "Search capabilities", id: "world-search" });
  const langs = [...new Set(b.libraries.map((l) => l.language))].sort();
  const lang = h("select", { "aria-label": "Language", id: "world-language" }, h("option", { value: "" }, "all languages"), langs.map((l) => h("option", { value: l, selected: l === q.language }, l)));
  const go = () => { location.hash = link("world/browse", { domain: q.domain, q: input.value, language: lang.value }); };
  input.addEventListener("change", go); lang.addEventListener("change", go);
  main.append(...head(q.domain, `${b.libraries.length} libraries, ${b.total} capabilities`),
    h("p", {}, h("a", { href: link("world/browse", {}) }, "← all domains")), h("div", { class: "filterbar" }, input, lang),
    h("h3", { class: "sub" }, "Libraries"),
    h("div", { class: "tablewrap" }, h("table", { class: "t", id: "world-libraries" }, h("tbody", {}, b.libraries.map((l) => h("tr", {},
      h("td", {}, l.name), h("td", {}, l.language), h("td", {}, l.stars ? fmt(l.stars) + " ★" : ""), h("td", {}, h("a", { href: l.repo_url, rel: "noopener noreferrer", target: "_blank" }, "repo")),
      h("td", {}, provBadge(l.provenance))))))),
    h("h3", { class: "sub" }, "Capabilities"),
    h("div", { id: "world-capabilities" }, b.capabilities.map((c) => h("details", { class: "cap", "data-cap": c.id },
      h("summary", {}, c.name, " ", provBadge(c.provenance), " ", decidedBadge(c.decided_by), h("span", { class: "small muted" }, ` · ${c.peers.length} peer${c.peers.length === 1 ? "" : "s"}`)),
      h("p", { class: "small" }, c.description),
      c.quotes.map((x) => h("blockquote", { class: "small" }, x.excerpt, h("div", { class: "muted" }, x.library + " · " + x.source)))))));
}

// ---------------------------------------------------------------------------------------------- 3. update
async function domainPicker(id) {
  const b = await api("world/browse", {});
  const sel = h("select", { id, "aria-label": "Domain" }, b.domains.map((d) => h("option", { value: d.id }, d.name)), h("option", { value: "new" }, "a new domain…"));
  const name = h("input", { type: "text", placeholder: "new domain name", maxlength: 60, hidden: true, id: id + "-new", "aria-label": "New domain name" });
  sel.addEventListener("change", () => { name.hidden = sel.value !== "new"; });
  return { el: h("span", {}, sel, name), value: () => (sel.value === "new" ? "new:" + name.value.trim() : sel.value) };
}

function quotaNote(st, src) {
  if (!st.house) return "";  // no house frontier source on this server: no counter at all
  const q = st.quota;
  const box = h("div", { class: "small", id: "world-quota" }, `Free frontier runs left today: ${q.left} of ${q.free_per_day}.`);
  if (q.left === 0 && src === "vertex") box.append(h("p", { class: "err" }, "Today's free frontier runs are used up. You can run without the frontier model, come back tomorrow, or add your own Anthropic or Gemini key on the ",
    h("a", { href: "#/settings" }, "Settings page"), "."));
  return box;
}

async function viewWorldUpdate(main) {
  const st = await api("world/state", {});
  const dom = await domainPicker("world-domain");
  const peers = h("textarea", { id: "world-peers", rows: 2, maxlength: 600, placeholder: "optional: owner/repo or GitHub URLs, comma-separated (at most 5)", "aria-label": "Manual peers" });
  const disc = h("input", { type: "checkbox", id: "world-discovery", checked: true });
  const review = h("select", { id: "world-review", "aria-label": "Review" }, h("option", { value: "auto" }, "auto (code + second check)"), h("option", { value: "queue" }, "queue everything for a person"));
  const src = await SOURCE_SELECT_IMPL({ id: "world-source" });
  const cmd = h("pre", { class: "code", id: "world-command" });
  const quota = h("div");
  const show = () => {
    const s = src.value();
    const srcs = [disc.checked ? "auto" : "", s === "local" ? "local" : "", ["vertex", "anthropic-key", "gemini-key"].includes(s) ? "frontier" : ""].filter(Boolean);
    const pv = s === "vertex" ? " --provider vertex --credential house" : s.endsWith("-key") ? ` --provider ${s.replace("-key", "")} --credential visitor` : "";
    const p = peers.value.split(/[\s,]+/).filter(Boolean).map((x) => x.replace(/^https:\/\/github\.com\//, "").replace(/\/$/, ""));
    cmd.textContent = `repoforge world update --run-id ui-u-<UTC timestamp> --domain ${dom.value()} --sources ${srcs.join(",")} --review ${review.value}` + (p.length ? ` --peers ${p.join(",")}` : "") + pv;
    quota.replaceChildren(quotaNote(st, s));
  };
  for (const el of [peers, disc, review, src.el, main]) el.addEventListener("change", show);
  peers.addEventListener("input", show);
  const panel = jobPanel("world-job");
  const go = h("button", { type: "button", class: "btn", id: "world-start" }, "Start the update");
  go.addEventListener("click", async () => {
    go.disabled = true;
    try { await jobStart("world/update/start", { domain: dom.value(), peers: peers.value, discovery: disc.checked, review: review.value, model_source: src.value() }, panel, () => { go.disabled = false; }); }
    catch (e) { flash(e.message, true); }
    go.disabled = !!WORLD_ES;
  });
  main.append(...head("Update the world", "Adds libraries and capabilities to a domain. Code verifies every item (quotes found verbatim, rules complete); disagreements wait for a person. One world job runs at a time on this server."),
    h("div", { class: "card" }, h("div", { class: "filterbar" }, h("label", {}, "Domain ", dom.el), h("label", {}, disc, " auto discovery"), h("label", {}, "Review ", review)),
      h("label", { class: "block" }, "Manual peers", peers), src.el, quota,
      h("div", { class: "muted small" }, "The exact command it runs:"), cmd, h("div", { class: "filterbar" }, go, h("span", { class: "small muted", id: "world-busy" }, st.busy || ""))),
    panel.el);
  show();
  if (st.active) panel.watch(st.active.job);
}

// ---------------------------------------------------------------------------------------------- 4. review queue
async function viewWorldReview(main, q) {
  const rs = (await api("world/runs", {})).runs.filter((r) => r.finished);
  const sel = h("select", { id: "review-run", "aria-label": "Run" }, rs.map((r) => h("option", { value: r.run, selected: r.run === q.run }, `${r.run} (${r.domain})`)));
  sel.addEventListener("change", () => { location.hash = link("world/review", { run: sel.value }); });
  main.append(...head("Review queue", "Items code verified but the second check, a merge rule or the absence checks could not settle. Approve or reject; each decision starts a review run and goes in the audit log."),
    h("div", { class: "filterbar" }, h("label", {}, "Run ", sel)));
  const run = q.run || (rs[0] || {}).run;
  if (!run) { main.append(h("p", { class: "muted" }, "No finished runs yet.")); return; }
  const data = await api("world/queue", { run });
  const panel = jobPanel("review-job");
  const decide = async (id, verdict) => {
    try { await jobStart("world/review", { run, [verdict]: [id] }, panel, () => flash("decision recorded; see Versions")); } catch (e) { flash(e.message, true); }
  };
  main.append(h("p", { class: "small" }, `${data.queue.length} pending`), h("div", { id: "review-items" }, data.queue.map((it) => {
    const ev = it.kind === "absence"
      ? h("div", { class: "cols2" }, h("div", {}, h("b", {}, "Model: "), txt(it.model), h("div", { class: "small mono" }, (it.model_symbols || []).join(", "))),
        h("div", {}, h("b", {}, "Mechanical checks: "), txt(it.mechanical), h("div", { class: "small muted" }, (it.checks || []).map((c) => c.kind + ":" + (c.found ? "found" : "not found")).join(" · "))))
      : h("div", { class: "cols2" }, (it.evidence || []).map((e) => h("div", {}, h("b", {}, e.name), h("p", { class: "small" }, `${e.given} → ${e.when} → ${e.then}`),
        (e.quotes || []).slice(0, 1).map((x) => h("blockquote", { class: "small" }, typeof x === "string" ? x : x.excerpt)))));
    return h("div", { class: "card flat", "data-item": it.id, "data-kind": it.kind },
      h("p", {}, pill(it.kind), " ", h("code", {}, it.id), " ", it.capability ? h("span", { class: "small" }, it.target + " · " + it.capability) : "", h("div", { class: "small muted" }, it.why)), ev,
      it.decidable ? h("div", { class: "filterbar" },
        h("button", { type: "button", class: "btn", "data-act": "approve", onclick: () => decide(it.id, "approve") }, it.kind === "absence" ? "Take the model's verdict" : "Approve"),
        h("button", { type: "button", class: "btn ghost", "data-act": "reject", onclick: () => decide(it.id, "reject") }, it.kind === "absence" ? "Keep the mechanical verdict" : "Reject"))
        : h("p", { class: "small muted" }, "joins two existing capabilities: edit with a new run"));
  })), panel.el);
}

// ---------------------------------------------------------------------------------------------- 5. versions and experiments
async function viewWorldVersions(main) {
  const [v, st, rs] = await Promise.all([api("world/versions", {}), api("world/state", {}), api("world/runs", {})]);
  const act = async (name, body, ok) => { try { const r = await post(name, body); flash(ok(r)); render(); } catch (e) { flash(e.message, true); } };
  const tl = h("ol", { class: "timeline", id: "versions-timeline" }, v.timeline.map((t) => h("li", { "data-version": t.version, class: t.version === v.active ? "on" : "" },
    h("b", {}, "v" + t.version), t.version === v.active ? pill("active", "pass") : "", " " + txt(t.reason), h("span", { class: "small muted" }, " · parent v" + txt(t.parent)),
    t.version !== v.active ? h("button", { type: "button", class: "btn ghost small", "data-act": t.version < v.active ? "revert" : "forward",
      onclick: () => act("world/revert", { to: t.version, reason: "from the page" }, (r) => `active: v${r.active} (was v${r.before})`) },
      t.version < v.active ? "Revert to this version" : "Move forward") : "")));
  const audit = h("div", { class: "tablewrap" }, h("table", { class: "t", id: "audit-log" }, h("thead", {}, h("tr", {}, h("th", {}, "When"), h("th", {}, "Who (session)"), h("th", {}, "Action"), h("th", {}, "Target"), h("th", {}, "Why"))),
    h("tbody", {}, v.audit.slice(0, 60).map((e) => h("tr", { "data-run": e.run || "" }, h("td", { class: "small" }, txt(e.time)), h("td", { class: "small mono" }, txt(e.session)), h("td", {}, txt(e.action)), h("td", { class: "small" }, txt(e.target)), h("td", { class: "small" }, short(e.reason, 90), e.corrected ? h("span", { class: "pill small", "data-corrected": e.corrected, title: "wording corrected; the log line itself is unchanged (docs/v20/CORRECTIONS.md)" }, " " + e.corrected) : ""))))));
  // the experiment form
  const dom = await domainPicker("exp-domain");
  const base = h("select", { id: "exp-base", "aria-label": "Base version" }, v.timeline.map((t) => h("option", { value: t.version, selected: t.version === v.active }, "v" + t.version)));
  const toggles = ["peers", "discovery", "local", "frontier", "human"].map((t) => h("label", {}, h("input", { type: "checkbox", value: t, "data-input": t, checked: t === "discovery" }), " " + t));
  const peers = h("input", { type: "text", id: "exp-peers", maxlength: 600, placeholder: "owner/repo, …", "aria-label": "Peers" });
  const humans = h("div", { id: "exp-human" });
  const addHuman = () => {
    if (humans.children.length >= 5) return;
    const f = (k, ph, max) => h("input", { type: "text", "data-k": k, placeholder: ph, maxlength: max, "aria-label": ph });
    humans.append(h("div", { class: "filterbar human-cap" }, f("library", "library owner/repo", 140), f("name", "capability name", 100), f("description", "description", 500),
      f("source_url", "https:// source URL", 300), f("quote", "exact quote from the source", 500)));
  };
  const addBtn = h("button", { type: "button", class: "btn ghost small", onclick: addHuman }, "+ capability");
  const src = await SOURCE_SELECT_IMPL({ id: "exp-source", allowed: ["code", "local", "vertex", "anthropic-key", "gemini-key"] });
  // the model runs only for the local input (and frontier); choosing the local model as the source ticks that input
  const localBox = toggles[2].querySelector("input");
  const syncLocal = () => { if (src.value() === "local" && !localBox.checked) localBox.checked = true; };
  src.el.addEventListener("change", syncLocal);
  syncLocal();
  const panel = jobPanel("exp-job");
  const go = h("button", { type: "button", class: "btn", id: "exp-start" }, "Start the experiment");
  go.addEventListener("click", async () => {
    const inputs = toggles.map((l) => l.querySelector("input")).filter((i) => i.checked).map((i) => i.value);
    if (src.value() === "local" && !inputs.includes("local")) {
      flash("The local model is the source, but the \"local\" input is not ticked: the model would not run. Tick \"local\", or choose \"code\" as the source.", true);
      return;
    }
    const caps = [...humans.querySelectorAll(".human-cap")].map((row) => Object.fromEntries([...row.querySelectorAll("input")].map((i) => [i.dataset.k, i.value])));
    try { await jobStart("world/experiment/start", { domain: dom.value(), base: Number(base.value), inputs, peers: peers.value, human_capabilities: caps, model_source: src.value() }, panel, () => fillExps()); }
    catch (e) { flash(e.message, true); }
  });
  // the finished experiments; refreshed in place when an experiment ends (a full re-render would hide its status)
  const expBody = h("tbody", {});
  const fillExps = async (runs) => {
    const list = (runs || (await api("world/runs", {})).runs).filter((r) => r.experiment && r.finished);
    expBody.replaceChildren(...list.map((r) => h("tr", { "data-run": r.run },
      h("td", {}, h("code", {}, r.run)), h("td", {}, txt(r.domain)), h("td", {}, txt(r.inputs)), h("td", {}, "base v" + txt(r.base)),
      h("td", {}, r.discarded ? pill("discarded") : r.adopted ? pill("adopted", "pass") :
        h("button", { type: "button", class: "btn small", "data-act": "adopt", onclick: () => act("world/adopt", { run: r.run }, (x) => `adopted as v${x.version}; undo: revert to v${x.before}`) }, "Adopt as new version")))));
  };
  await fillExps(rs.runs);
  const expTable = h("div", { class: "tablewrap" }, h("table", { class: "t", id: "exp-runs" }, expBody));
  // reset demo: an inline confirmation, no browser dialog
  const resetDom = await domainPicker("reset-domain");
  const reset = h("button", { type: "button", class: "btn danger", id: "reset-demo" }, "Reset demo");
  reset.addEventListener("click", () => {
    if (reset.dataset.armed !== "1") { reset.dataset.armed = "1"; reset.textContent = "Confirm: restore the demo base"; return; }
    act("world/reset", { domain: resetDom.value(), confirm: true }, (r) => `restored v${r.base} (hash check ${r.hash_check ? "ok" : "FAILED"}); undo: revert to v${r.before}`);
  });
  main.append(...head("Versions and experiments", "Every change is a new version; revert and move forward move ACTIVE only, nothing is deleted. Experiments never move ACTIVE until someone adopts one."),
    st.busy ? h("p", { class: "pill warn" }, "busy: " + st.busy + " (revert, adopt and reset wait)") : "",
    h("div", { class: "cols2" }, h("div", {}, h("h3", { class: "sub" }, "Version timeline"), tl), h("div", {}, h("h3", { class: "sub" }, "Audit log"), audit)),
    h("h3", { class: "sub" }, "New experiment"),
    h("div", { class: "card" }, h("div", { class: "filterbar" }, h("label", {}, "Domain ", dom.el), h("label", {}, "Base ", base)), h("div", { class: "filterbar", id: "exp-inputs" }, toggles),
      h("p", { class: "small muted", id: "exp-inputs-note" }, "peers: the libraries you name · discovery: GitHub and registry search (shared anonymous rate limits; a refusal is shown under its step) · local: the local model extracts capabilities · frontier: a paid model · human: capabilities you enter"),
      h("label", { class: "block" }, "Peers ", peers), h("div", {}, h("b", { class: "small" }, "Human capabilities (verified by code before they count) "), addBtn, humans), src.el, go),
    panel.el, h("h3", { class: "sub" }, "Finished experiments"), expTable,
    h("h3", { class: "sub" }, "Demo"), h("div", { class: "filterbar" }, h("label", {}, "Domain ", resetDom.el), reset));
}

// ---------------------------------------------------------------------------------------------- compare
async function viewWorldCompare(main, q) {
  const rs = (await api("world/runs", {})).runs.filter((r) => r.finished);
  const picked = new Set((q.runs || "").split(",").filter(Boolean));
  const boxes = rs.slice(0, 40).map((r) => h("label", { class: "small" }, h("input", { type: "checkbox", value: r.run, checked: picked.has(r.run) }), ` ${r.run} (${txt(r.inputs) || "update"})`));
  const go = h("button", { type: "button", class: "btn", id: "compare-go", onclick: () => {
    const sel = boxes.map((b) => b.querySelector("input")).filter((i) => i.checked).map((i) => i.value);
    location.hash = link("world/compare", { runs: sel.join(",") });
  } }, "Compare");
  main.append(...head("Compare", "Pick 2 to 4 finished runs (experiments from one base compare best)."), h("div", { class: "checks" }, boxes), go);
  if (picked.size < 2) return;
  const c = await api("world/compare", { runs: [...picked].join(",") });
  const runs = c.runs || [];
  const uniq = c.unique_contributions || {};
  const gapsOf = (r) => Object.values(r.gaps || {}).reduce((n, g) => n + (g.gaps || 0), 0);
  const metrics = [["inputs", (r) => r.inputs], ["base version", (r) => "v" + r.base], ["libraries in the domain", (r) => r.libraries],
    ["languages", (r) => r.languages], ["libraries added", (r) => (r.libraries_added || []).length], ["capabilities added", (r) => r.capabilities_added],
    ["merges", (r) => r.merges], ["capabilities with 2+ peers", (r) => r.caps_2plus_peers], ["pending review", (r) => r.review_pending],
    ["gaps over fitted repos", gapsOf], ["unique contributions", (r) => (uniq[r.run] || []).length]];
  const best = (fn) => { const vals = runs.map(fn).filter((x) => typeof x === "number"); const m = Math.max(...vals); return vals.filter((x) => x === m).length === 1 ? m : null; };
  main.append(h("div", { class: "tablewrap" }, h("table", { class: "t", id: "compare-table" },
    h("thead", {}, h("tr", {}, h("th", {}, ""), runs.map((r) => h("th", {}, r.run)))),
    h("tbody", {}, metrics.map(([label, fn]) => { const top = best(fn); return h("tr", {}, h("td", {}, label),
      runs.map((r) => h("td", { class: top !== null && fn(r) === top ? "uniq" : "" }, txt(fn(r))))); })))),
    h("h3", { class: "sub" }, "What only one run found"),
    h("div", { class: "cols2", id: "compare-unique" }, runs.map((r) => h("div", {}, h("b", {}, r.run + " "), h("span", { class: "small muted" }, `(${(uniq[r.run] || []).length})`),
      h("ul", { class: "small" }, (uniq[r.run] || []).slice(0, 12).map((x) => h("li", { class: "mono" }, x)))))));
  const chart = (title, id, fn) => {
    const max = Math.max(1, ...runs.map(fn));
    const fill = (r) => { const d = h("div", { class: "fill" }); d.style.width = Math.round(100 * fn(r) / max) + "%"; return d; };  // CSSOM: CSP allows it
    return [h("h3", { class: "sub" }, title), h("div", { class: "bars", id }, runs.map((r) => h("div", { class: "bar" },
      h("span", { class: "small" }, r.run), fill(r), h("span", { class: "small" }, txt(fn(r))))))];
  };
  main.append(...chart("Capabilities added per run", "compare-bars", (r) => r.capabilities_added || 0), ...chart("Gaps per run (fitted repos)", "compare-gaps", gapsOf));
}

// ---------------------------------------------------------------------------------------------- 6. spec language
async function viewWorldSpec(main, q) {
  const cat = await api("world/catalogue", {});
  main.append(...head("Spec language", "The catalogue of operations tasks can use. A drafted operation must pass every check in order before anyone can adopt it."),
    h("p", {}, "Active catalogue version: ", h("b", {}, "v" + cat.active)),
    h("div", { class: "tablewrap" }, h("table", { class: "t", id: "catalogue-ops" }, h("tbody", {}, cat.ops.map((o) => h("tr", {}, h("td", {}, h("code", {}, o.op)), h("td", {}, provBadge(o.provenance))))))),
    h("h3", { class: "sub" }, "Drafts"), cat.drafts.length ? h("ul", { id: "drafts" }, cat.drafts.map((d) => h("li", {}, h("code", {}, d.run), ` ${d.group}: `, pill(d.verdict || "?", d.verdict === "candidate" ? "pass" : "fail"), d.stopped_at ? ` stopped at ${d.stopped_at}` : ""))) : h("p", { class: "muted small" }, "None yet."));
  const ups = (await api("world/runs", {})).runs.filter((r) => r.finished && !r.experiment && r.steps.includes("09-operations"));
  const runSel = h("select", { id: "draft-run", "aria-label": "Update" }, ups.map((r) => h("option", { value: r.run, selected: r.run === q.run }, r.run)));
  runSel.addEventListener("change", () => { location.hash = link("world/spec", { run: runSel.value }); });
  const run = q.run || (ups[0] || {}).run;
  if (!run) return;
  const g = await api("world/groups", { run });
  const grpSel = h("select", { id: "draft-group", "aria-label": "Gap group" }, g.groups.map((x) => h("option", { value: x.purpose }, `${x.purpose} (${x.gaps} gaps)`)));
  const src = await SOURCE_SELECT_IMPL({ id: "draft-source", allowed: ["local"], note: "drafting here runs on the local model; frontier drafting needs the owner" });
  const panel = jobPanel("draft-job");
  const go = h("button", { type: "button", class: "btn", id: "draft-start", onclick: async () => {
    try { await jobStart("ops/draft/start", { from_run: run, group: grpSel.value, model_source: src.value() }, panel, () => flash("draft finished; reopen this page to see it under Drafts")); } catch (e) { flash(e.message, true); }
  } }, "Draft an operation");
  main.append(h("h3", { class: "sub" }, "Draft an operation"), h("p", { class: "small", id: "draft-experimental" }, h("span", { class: "pill small warn" }, "experimental"), " No drafted operation has passed yet; adoption also needs the factory proof, which is not wired."), h("div", { class: "card" }, h("div", { class: "filterbar" }, h("label", {}, "From update ", runSel), h("label", {}, "Gap group ", grpSel)), src.el, go), panel.el);
}

// ---------------------------------------------------------------------------------------------- 7. gaps per repo
async function viewWorldGaps(main, q) {
  const g = await api("world/gaps", q.repo ? { repo: q.repo } : {});  // the server names the re-fitted repositories
  const repo = g.repo;
  const sel = h("select", { id: "gaps-repo", "aria-label": "Repository" }, g.targets.map((r) => h("option", { value: r, selected: r === repo }, r)));
  sel.addEventListener("change", () => { location.hash = link("world/gaps", { repo: sel.value }); });
  main.append(...head("Gaps per repo", "What a repo lacks that its peers have, from the active world's re-fit; and which operation would cover each."),
    h("div", { class: "filterbar" }, h("label", {}, "Repository ", sel), g.fitted ? h("span", { class: "small muted" }, `${g.gaps.length} gaps, ${g.uncovered} not covered by the catalogue`) : ""));
  if (!g.fitted) { main.append(h("p", { class: "muted" }, g.why)); return; }
  main.append(h("div", { class: "tablewrap" }, h("table", { class: "t", id: "gaps-table" }, h("thead", {}, h("tr", {}, h("th", {}, "Gap"), h("th", {}, "Peers"), h("th", {}, "Covered by"), h("th", {}, ""))),
    h("tbody", {}, g.gaps.map((r) => h("tr", { "data-cap": r.capability }, h("td", {}, r.name, h("div", { class: "small mono muted" }, r.capability)),
      h("td", { class: "small" }, r.peers.join(", ")), h("td", { class: "small" }, r.covered_by),
      h("td", {}, r.covered ? h("a", { class: "btn small", "data-act": "use-gap", href: link("factory/run", { repo, gap: r.capability }) }, "Use this gap")
        : h("span", { class: "small muted", "data-act": "no-gap" }, "no operation covers it yet"))))))));
}

// ---------------------------------------------------------------------------------------------- Settings (4b)
async function viewSettings(main) {
  const draw = async () => {
    const st = await api("settings/status", {});
    const keyRow = (pv, label) => {
      const k = st.keys[pv];
      const input = h("input", { type: "password", autocomplete: "off", spellcheck: "false", id: `key-${pv}`, "aria-label": label + " API key", placeholder: k.set ? "saved: …" + k.last4 : "paste a key" });
      const res = h("span", { class: "small", id: `key-${pv}-status`, "data-status": k.status }, k.set ? `…${k.last4} · ${k.status}` : "not set");
      const btn = (t, fn, id) => h("button", { type: "button", class: "btn small", id }, t);
      const save = btn("Save for this session", null, `key-${pv}-save`), test = btn("Test", null, `key-${pv}-test`), forget = btn("Forget", null, `key-${pv}-forget`);
      save.onclick = async () => { try { await post("settings/save", { provider: pv, key: input.value }); input.value = ""; await draw(); } catch (e) { flash(e.message, true); } };
      test.onclick = async () => { try { const r = await post("settings/test", { provider: pv }); flash(`${label}: ${r.result}`, r.result !== "working"); await draw(); } catch (e) { flash(e.message, true); } };
      forget.onclick = async () => { try { await post("settings/forget", { provider: pv }); await draw(); } catch (e) { flash(e.message, true); } };
      return h("div", { class: "filterbar", "data-provider": pv }, h("label", {}, label + " ", input), save, test, forget, res);
    };
    const dot = (ok) => h("span", { class: "dot " + (ok ? "live" : "down"), "aria-hidden": "true" });
    body.replaceChildren(
      h("div", { class: "card" }, h("h3", { class: "sub" }, "Your API keys"),
        h("p", { class: "small muted" }, "Keys stay in this server's memory for this browser session only: never written to disk, logs or reports, cleared after 2 hours of inactivity, on Forget, or when the server restarts. The page only ever shows the last 4 characters."),
        h("p", { class: "small" }, "Use a throwaway key, ideally with a spend limit, and delete it when you are done."),
        h("p", { class: "small", id: "keys-tested-note" }, h("span", { class: "pill small warn" }, st.keys_note || "tested with mocked providers only"), " Your own key is the only way to use a frontier model here. These sources were tested only against mocked providers; no live call with a real key has been checked yet."),
        keyRow("anthropic", "Anthropic"), keyRow("gemini", "Gemini")),
      h("div", { class: "card", id: "settings-status" }, h("h3", { class: "sub" }, "Status"),
        h("p", { "data-source": "local" }, dot(st.local.live), " Local model (Ollama): ", st.local.live ? "live" : "down", st.local.reason ? h("span", { class: "small muted" }, " · " + st.local.reason) : ""),
        st.vertex ? h("p", { "data-source": "vertex" }, dot(st.vertex.available), " Gemini via Vertex (house credits): ", st.vertex.available ? "available" : "not available",
          h("span", { class: "small muted" }, ` · free runs left today: ${st.vertex.free_left} of ${st.vertex.free_per_day}` + (st.vertex.reason ? " · " + st.vertex.reason : ""))) : "",
        ["anthropic", "gemini"].map((pv) => h("p", { "data-source": pv + "-key" }, dot(st.keys[pv].set && st.keys[pv].status === "working"), ` Your ${pv} key: `,
          st.keys[pv].set ? (st.keys[pv].status === "working" ? "working" : st.keys[pv].status === "not tested" ? "not tested" : "failing: " + st.keys[pv].status) : "not set"))),
      h("div", { class: "card" }, h("h3", { class: "sub" }, "Model sources on this page"), (await SOURCE_SELECT_IMPL({ id: "settings-source" })).el));
  };
  const body = h("div", { id: "settings-body" });
  main.append(...head("Settings", "Model sources and your own keys. A visitor's local model URL is not accepted: the server never fetches an address a visitor gives it."), body);
  await draw();
  if (window.SETTINGS_TIMER) clearInterval(window.SETTINGS_TIMER);
  window.SETTINGS_TIMER = setInterval(() => { if (route().view === "settings") draw().catch(() => {}); else { clearInterval(window.SETTINGS_TIMER); window.SETTINGS_TIMER = null; } }, 60000);
}

Object.assign(window.EXTRA_VIEWS, {
  world: viewWorldOverview, "world/overview": viewWorldOverview, "world/browse": viewWorldBrowse, "world/update": viewWorldUpdate,
  "world/review": viewWorldReview, "world/versions": viewWorldVersions, "world/compare": viewWorldCompare,
  "world/spec": viewWorldSpec, "world/gaps": viewWorldGaps, settings: viewSettings, "settings/keys": viewSettings,
});
window.WORLD_STOP = worldStop;
