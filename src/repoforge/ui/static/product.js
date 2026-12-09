// RepoForge product shell: the two functions (Code Factory, Research), their tabs, content rendering, metric and
// source tooltips, glossary terms, theme and presentation toggles, and the guided tour.
// Uses app.js's h(), api(), link(), route(), render(). All text goes in through textContent; the Markdown renderer
// builds DOM nodes, never markup strings.
"use strict";

const P = { content: null, metrics: null, glossary: [], loading: null };

const FUNCTIONS = {
  factory: { label: "Code Factory", tabs: [
    ["overview", "Overview"], ["tasks", "Tasks"], ["validation", "Validation"], ["variation", "Variation"],
    ["run", "Run it"], ["judging", "Judging criteria"], ["submission", "Submission"], ["limits", "Limitations and disclosure"]] },
  research: { label: "Research", tabs: [
    ["start", "Start here"], ["how", "How it works"], ["journey", "Journey"], ["results", "Results"],
    ["ai", "AI's role"], ["limits", "Limits and next"], ["glossary", "Glossary"]] },
  world: { label: "World engine", tabs: [
    ["overview", "Overview"], ["browse", "Browse"], ["update", "Update the world"], ["review", "Review queue"],
    ["versions", "Versions and experiments"], ["compare", "Compare"], ["spec", "Spec language"], ["gaps", "Gaps per repo"]] },
  settings: { label: "Settings", tabs: [["keys", "Keys and model sources"]] },
};

window.PRODUCT_VIEW = (view) => /^(factory|research|world|settings)(\/|$)/.test(view);

function fnTab(view) {
  const [fn, tab] = view.split("/");
  const def = FUNCTIONS[fn];
  return { fn, tab: tab || def.tabs[0][0], def };
}

window.PRODUCT_CHROME = (view, q) => {
  const slot = document.getElementById("tabs-slot");
  const crumb = document.getElementById("crumb");
  for (const a of document.querySelectorAll(".rail nav.primary a")) {
    const on = view.startsWith(a.dataset.fn);
    a.classList.toggle("on", on);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  if (!window.PRODUCT_VIEW(view)) {
    slot.replaceChildren();
    crumb.replaceChildren(h("b", {}, "Developer"), " · " + view);
    document.getElementById("devmenu").open = true;
    return;
  }
  const { fn, tab, def } = fnTab(view);
  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": def.label + " sections", id: "tabs-" + fn });
  for (const [id, lab] of def.tabs) {
    const sel = id === tab || ((tab === "task" || tab === "package") && id === "tasks");
    tabs.append(h("a", { href: "#/" + fn + "/" + id, role: "tab", "aria-selected": sel ? "true" : "false", id: "tab-" + fn + "-" + id,
      tabindex: sel ? 0 : -1, "data-tab": id }, lab));
  }
  tabs.addEventListener("keydown", (e) => {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) return;
    const items = [...tabs.querySelectorAll("a")];
    let i = items.indexOf(document.activeElement);
    if (i < 0) i = items.findIndex((a) => a.getAttribute("aria-selected") === "true");
    i = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (i + (e.key === "ArrowRight" ? 1 : -1) + items.length) % items.length;
    e.preventDefault();
    P.focusTab = true;
    location.hash = items[i].getAttribute("href");
  });
  slot.replaceChildren(tabs);
  if (P.focusTab) { const cur = tabs.querySelector('[aria-selected="true"]'); if (cur) cur.focus(); }
  const tl = (def.tabs.find((t) => t[0] === tab) || [tab, tab === "task" ? "Task detail" : tab])[1];
  crumb.replaceChildren(h("b", {}, def.label), " / " + tl + (q.id ? " / " + q.id : ""));
  document.title = `${tl} · ${def.label} · RepoForge`;
};

window.PRODUCT_AFTER = (view, q, out) => {
  if (window.PRODUCT_VIEW(view)) {
    glossaryWrap(out);
    const m = document.getElementById("main");
    if (P.focusMain && !P.focusTab) m.focus({ preventScroll: true });
    P.focusMain = false; P.focusTab = false;
  }
  if (TOUR.active) TOUR.show();
};

// ---------- data ----------
async function loadBase() {
  if (P.content && P.metrics) return;
  if (!P.loading) P.loading = Promise.all([api("p/content", {}), api("p/metrics", {})]).then(([c, m]) => {
    P.content = c; P.metrics = m.metrics;
    P.glossary = ((c.glossary || {}).terms || []).slice().sort((a, b) => b.term.length - a.term.length);
  });
  await P.loading;
}
function section(file, id) {
  const f = P.content[file];
  return f && (f.sections || []).find((s) => s.id === id);
}

// ---------- source drawer ----------
async function openSource(src, opts) {
  const d = document.getElementById("drawer");
  const close = h("button", { class: "btn ghost small", type: "button", onclick: () => { d.hidden = true; if (P.lastFocus) P.lastFocus.focus(); } }, "Close");
  P.lastFocus = document.activeElement;
  const body = h("div", { class: "body" }, h("p", { class: "muted" }, "Loading…"));
  const box = h("div", { class: "box", role: "dialog", "aria-modal": "true", "aria-label": "Source: " + src },
    h("header", {}, h("div", {}, h("div", { class: "muted small" }, "Source file"), h("code", { class: "mono" }, src)), close), body);
  d.replaceChildren(box);
  d.hidden = false;
  d.onclick = (e) => { if (e.target === d) close.click(); };
  d.onkeydown = (e) => { if (e.key === "Escape") close.click(); };
  close.focus();
  try {
    const f = await api("p/file", { src });
    if (f.binary) body.replaceChildren(h("p", {}, `Binary file, ${f.bytes} bytes.`));
    else {
      const raw = () => (/\.diff$|\.patch$/.test(src) ? codeDiff(f.text) : h("pre", { class: "code" }, f.text));
      const isMd = /\.md$/i.test(src);
      let view = isMd ? md(f.text, { base: src }) : raw();
      const toggle = isMd ? h("button", { class: "btn ghost small", type: "button", onclick: () => {
        const showRaw = toggle.textContent === "Show raw";
        const next = showRaw ? raw() : md(f.text, { base: src });
        view.replaceWith(next); view = next;
        toggle.textContent = showRaw ? "Show rendered" : "Show raw";
      } }, "Show raw") : "";
      body.replaceChildren(opts && opts.note ? h("p", { class: "muted small" }, opts.note) : "", toggle, view, f.cut ? h("p", { class: "muted small" }, "Cut at 400 kB.") : "");
    }
  } catch (e) {
    body.replaceChildren(h("p", { class: "muted" }, "This file is not in this snapshot: " + e.message));
  }
}
function srcChip(src, label) {
  if (!src) return null;
  return h("button", { type: "button", class: "src", "data-tip": "Source: " + src + "\n(click to open)", "aria-label": "Open source " + src,
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); openSource(src); } }, label || "source");
}
function codeDiff(text) {
  const pre = h("pre", { class: "code" });
  for (const ln of String(text || "").split("\n")) {
    const cls = ln.startsWith("+++") || ln.startsWith("---") ? "" : ln.startsWith("+") ? "add" : ln.startsWith("-") ? "del" : ln.startsWith("@@") ? "hunk" : "";
    pre.append(cls ? h("span", { class: cls }, ln) : ln + "\n");
  }
  return pre;
}

// ---------- metrics ----------
function metricEl(id, opt) {
  const m = (P.metrics || {})[id];
  if (!m || m.value === null || m.value === undefined) {
    return h("span", { class: "nm", tabindex: 0, "data-tip": `Not measured yet (${id})` + (m && m.how ? "\n" + m.how : "") }, "not measured yet");
  }
  const tip = `${m.display}\nSource: ${m.source}\nHow: ${m.how}`;
  return h("span", { class: "metric", tabindex: 0, role: "button", "data-tip": tip, "aria-label": `${m.display}. Source ${m.source}`,
    onclick: () => openSource((m.source || "").split(" ")[0]), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openSource((m.source || "").split(" ")[0]); } } },
  (opt && opt.text) || m.display);
}
function metricText(id) {
  const m = (P.metrics || {})[id];
  return m && m.display ? m.display : "not measured yet";
}
function ratio(id) {
  const m = (P.metrics || {})[id];
  return m && m.value && typeof m.value === "object" && "ratio" in m.value ? m.value.ratio : null;
}
function tile(id, lbl, opt) {
  return h("div", { class: "tile" }, h("div", { class: "num" }, metricEl(id, opt)), h("div", { class: "lbl" }, lbl, " ", srcChip(((P.metrics || {})[id] || {}).source)));
}

// ---------- Markdown (subset) to DOM ----------
// MD_BASE: the source file being rendered (set by md() with opt.base), so a relative link in a repository
// document opens the file next to it, keeping any "branch:" prefix. Content pages pass no base: their links are
// repository-root paths.
let MD_BASE = null;
function relSource(base, href) {
  if (!base) return href;
  const cut = base.indexOf(":");
  const ref = cut > 0 ? base.slice(0, cut + 1) : "";
  const dir = base.slice(ref.length).split("/").slice(0, -1);
  for (const part of href.split("#")[0].split("/")) {
    if (part === "..") dir.pop();
    else if (part && part !== ".") dir.push(part);
  }
  return ref + dir.join("/");
}
function inline(text, into) {
  // tokens: {{metric:id}}, `code`, **bold**, *em*, [text](href)
  const re = /\{\{metric:([a-z0-9_.\-]+)\}\}|`([^`]+)`|\*\*(.+?)\*\*|\*([^*\s][^*]*?)\*|\[([^\]]+)\]\(([^)\s]+)\)/g;
  let last = 0, m;
  const s = String(text || "");
  while ((m = re.exec(s))) {
    if (m.index > last) into.append(s.slice(last, m.index));
    if (m[1]) into.append(metricEl(m[1]));
    else if (m[2]) into.append(h("code", {}, m[2]));
    else if (m[3]) { const b = h("strong", {}); inline(m[3], b); into.append(b); }
    else if (m[4]) { const e = h("em", {}); inline(m[4], e); into.append(e); }
    else if (m[5]) {
      const href = m[6];
      if (/^https?:\/\//.test(href)) into.append(h("a", { href, rel: "noopener noreferrer", target: "_blank" }, m[5]));
      else if (href.startsWith("#/")) into.append(h("a", { href }, m[5]));
      else if (href.startsWith("#")) into.append(m[5]);
      else { const target = relSource(MD_BASE, href); into.append(h("a", { href: "#", onclick: (e) => { e.preventDefault(); openSource(target); } }, m[5])); }
    }
    last = re.lastIndex;
  }
  if (last < s.length) into.append(s.slice(last));
  return into;
}
function md(text, opt) {
  const prevBase = MD_BASE;
  MD_BASE = (opt && opt.base) || null;
  try { return mdBlocks(text, opt); } finally { MD_BASE = prevBase; }
}
function mdBlocks(text, opt) {
  const root = h("div", { class: "prose" + (opt && opt.cls ? " " + opt.cls : "") });
  const lines = String(text || "").replace(/\r\n/g, "\n").split("\n");
  let i = 0;
  const pendingSources = [];
  const flushSources = (el) => { for (const s of pendingSources.splice(0)) el.append(" ", srcChip(s)); };
  let lastBlock = null;
  while (i < lines.length) {
    const ln = lines[i];
    const src = ln.match(/^\s*<!--\s*source:\s*(.+?)\s*-->\s*$/);
    if (src) { if (lastBlock) { for (const s of src[1].split(/;\s*/)) lastBlock.append(" ", srcChip(s.trim())); } else pendingSources.push(src[1]); i++; continue; }
    if (/^\s*<!--/.test(ln)) { while (i < lines.length && !/-->/.test(lines[i])) i++; i++; continue; }
    if (!ln.trim()) { i++; continue; }
    let m;
    if ((m = ln.match(/^(#{1,6})\s+(.*)$/))) { lastBlock = inline(m[2], h(m[1].length <= 3 ? "h3" : "h4", {})); root.append(lastBlock); i++; continue; }
    if (ln.startsWith("```")) {
      const buf = []; i++;
      while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]);
      i++; lastBlock = h("pre", { class: "code" }, buf.join("\n")); root.append(lastBlock); continue;
    }
    if (ln.trim().startsWith("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      const cells = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
      const head = cells(ln); i += 2;
      const tb = h("tbody", {});
      while (i < lines.length && lines[i].trim().startsWith("|")) { tb.append(h("tr", {}, cells(lines[i]).map((c) => inline(c, h("td", {}))))); i++; }
      lastBlock = h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, head.map((c) => inline(c, h("th", {}))))), tb));
      root.append(lastBlock); continue;
    }
    if ((m = ln.match(/^(\s*)([-*]|\d+\.)\s+(.*)$/))) {
      const ordered = /\d/.test(m[2]);
      const list = h(ordered ? "ol" : "ul", {});
      const base = m[1].length;
      while (i < lines.length) {
        const mm = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/);
        if (!mm) {
          if (lines[i].trim() && /^\s{2,}/.test(lines[i]) && list.lastChild) { list.lastChild.append(" "); inline(lines[i].trim(), list.lastChild); i++; continue; }
          break;
        }
        if (mm[1].length > base && list.lastChild) {
          const sub = h(/\d/.test(mm[2]) ? "ol" : "ul", {});
          while (i < lines.length) {
            const m2 = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/);
            if (!m2 || m2[1].length <= base) break;
            sub.append(inline(m2[3], h("li", {}))); i++;
          }
          list.lastChild.append(sub); continue;
        }
        if (mm[1].length < base) break;
        list.append(inline(mm[3], h("li", {}))); i++;
      }
      lastBlock = list; root.append(list); continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,6})\s|^```|^\s*([-*]|\d+\.)\s|^\s*\|/.test(lines[i]) && !/^\s*<!--/.test(lines[i])) para.push(lines[i++].trim());
    lastBlock = inline(para.join(" "), h("p", {}));
    flushSources(lastBlock);
    root.append(lastBlock);
  }
  return root;
}
function sectionBlock(file, id, opt) {
  const s = section(file, id);
  if (!s) return h("p", { class: "nm" }, `Content section "${id}" is missing from content/${file}.`);
  const wrap = h("section", { class: "content-sec", "data-gloss": "1", id: "sec-" + id });
  if (!(opt && opt.noTitle)) wrap.append(h("h2", { class: "sec" }, s.title, s.status === "draft" ? h("span", { class: "draft", "data-tip": "Drafted from the repository's documents; the owner reviews it. Sources are linked after each claim." }, "draft") : ""));
  wrap.append(md(s.body));
  return wrap;
}

// ---------- glossary terms: first use per section becomes a focusable tooltip ----------
function glossaryWrap(container) {
  if (!P.glossary.length) return;
  for (const scope of container.querySelectorAll("[data-gloss]")) wrapTerms(scope, new Set());
}
function wrapTerms(scope, used) {
  const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement.closest("code,pre,a,button,.term,.metric,.src,h2,svg,.nm,table.km") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  for (const node of nodes) {
    for (const g of P.glossary) {
      if (used.has(g.term)) continue;
      const re = new RegExp("\\b(" + g.term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")\\b", "i");
      const m = node.nodeValue.match(re);
      if (!m) continue;
      used.add(g.term);
      const t = node.nodeValue;
      const span = h("span", { class: "term", tabindex: 0, "data-tip": `${g.term}: ${g.short}`, "aria-label": `${m[1]} (definition: ${g.short})` }, m[1]);
      node.parentNode.insertBefore(document.createTextNode(t.slice(0, m.index)), node);
      node.parentNode.insertBefore(span, node);
      node.nodeValue = t.slice(m.index + m[1].length);
    }
  }
}

// ---------- tooltips: keyboard focus and touch, in addition to app.js's mouse handler ----------
function showTipFor(t) {
  const tip = document.getElementById("tip");
  tip.textContent = t.dataset.tip;
  tip.hidden = false;
  t.setAttribute("aria-describedby", "tip");
  const r = t.getBoundingClientRect();
  const x = Math.min(r.left, window.innerWidth - tip.offsetWidth - 8);
  const y = r.bottom + 8 + tip.offsetHeight > window.innerHeight ? r.top - tip.offsetHeight - 8 : r.bottom + 8;
  tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px";
}
document.addEventListener("focusin", (e) => { const t = e.target.closest && e.target.closest("[data-tip]"); if (t) showTipFor(t); });
document.addEventListener("focusout", (e) => { const t = e.target.closest && e.target.closest("[data-tip]"); if (t) { document.getElementById("tip").hidden = true; t.removeAttribute("aria-describedby"); } });
document.addEventListener("touchstart", (e) => {
  const t = e.target.closest("[data-tip]");
  const tip = document.getElementById("tip");
  if (!t) { tip.hidden = true; return; }
  showTipFor(t);
}, { passive: true });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") document.getElementById("tip").hidden = true; });

// ---------- theme and presentation ----------
function applyPrefs() {
  const theme = localStorage.getItem("rf-theme") || "auto";
  if (theme === "auto") document.documentElement.removeAttribute("data-theme"); else document.documentElement.dataset.theme = theme;
  const tb = document.getElementById("theme-btn");
  if (tb) { tb.textContent = "Theme: " + theme; tb.setAttribute("aria-label", "Theme: " + theme + " (change)"); }
  const pres = localStorage.getItem("rf-present") === "1";
  document.documentElement.classList.toggle("present", pres);
  const pb = document.getElementById("present-btn");
  if (pb) pb.setAttribute("aria-pressed", pres ? "true" : "false");
}
function prefFromQuery() {
  const q = route().q;
  if (q.theme) localStorage.setItem("rf-theme", q.theme);
  if (q.present) localStorage.setItem("rf-present", q.present === "1" ? "1" : "0");
}

// ---------- guided tour ----------
const TOUR = {
  active: false, i: 0, stops: [],
  async start() {
    await loadBase();
    this.stops = (P.content.tour || {}).stops || [];
    if (!this.stops.length) return;
    this.active = true; this.i = 0; this.go();
  },
  go() {
    const st = this.stops[this.i];
    const target = "#/" + st.route;
    if (location.hash !== target) location.hash = target; else this.show();
  },
  clear() { for (const e of document.querySelectorAll(".tour-hl")) e.classList.remove("tour-hl"); },
  show() {
    const st = this.stops[this.i];
    if (!st || "#/" + st.route !== location.hash) return;
    this.clear();
    const box = document.getElementById("tour");
    const target = st.target ? document.querySelector(st.target) : null;
    if (target) {
      target.classList.add("tour-hl");
      target.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
    const back = h("button", { class: "btn ghost small", type: "button", disabled: this.i === 0, onclick: () => { this.i--; this.go(); } }, "Back");
    const next = h("button", { class: "btn small", type: "button", onclick: () => { if (this.i + 1 >= this.stops.length) this.end(); else { this.i++; this.go(); } } },
      this.i + 1 >= this.stops.length ? "Finish" : "Next");
    const close = h("button", { class: "btn ghost small", type: "button", onclick: () => this.end(), "aria-label": "Close the tour" }, "Close");
    const pop = h("div", { class: "pop", role: "dialog", "aria-modal": "false", "aria-labelledby": "tour-title" },
      h("div", { class: "muted small" }, `Stop ${this.i + 1} of ${this.stops.length}`),
      h("h3", { id: "tour-title" }, st.title), h("p", {}, st.text),
      h("div", { class: "row" }, back, h("span", {}, close, " ", next)));
    box.replaceChildren(pop);
    box.hidden = false;
    const place = () => {
      const r = target ? target.getBoundingClientRect() : null;
      let top = r ? r.bottom + 12 : 120, left = r ? r.left : 300;
      if (r && top + pop.offsetHeight > window.innerHeight - 8) top = Math.max(8, r.top - pop.offsetHeight - 12);
      if (top < 8 || (r && r.height > window.innerHeight * 0.6)) top = 80;
      left = Math.min(Math.max(8, left), window.innerWidth - pop.offsetWidth - 12);
      pop.style.top = top + "px"; pop.style.left = left + "px";
    };
    requestAnimationFrame(() => { place(); setTimeout(place, 350); });
    next.focus();
    box.onkeydown = (e) => {
      if (e.key === "Escape") this.end();
      if (e.key === "ArrowRight") next.click();
      if (e.key === "ArrowLeft" && this.i > 0) back.click();
    };
  },
  end() { this.active = false; this.clear(); const b = document.getElementById("tour"); b.hidden = true; b.replaceChildren(); document.getElementById("tour-btn").focus(); },
};

window.addEventListener("DOMContentLoaded", () => {
  prefFromQuery();
  applyPrefs();
  document.getElementById("theme-btn").addEventListener("click", () => {
    const order = ["auto", "light", "dark"];
    const cur = localStorage.getItem("rf-theme") || "auto";
    localStorage.setItem("rf-theme", order[(order.indexOf(cur) + 1) % 3]);
    applyPrefs();
  });
  document.getElementById("present-btn").addEventListener("click", () => {
    localStorage.setItem("rf-present", localStorage.getItem("rf-present") === "1" ? "0" : "1");
    applyPrefs();
  });
  document.getElementById("tour-btn").addEventListener("click", () => TOUR.start());
  if (route().q.tour === "1") TOUR.start();
  if (window.RF_DATA) document.getElementById("mode").textContent = "static snapshot · recorded runs only";
});
window.addEventListener("hashchange", () => { P.focusMain = !P.focusTab; });

// ---------- shared small builders ----------
function pageHead(title, leadText, opt) {
  return h("div", { class: "page-head", "data-gloss": "1" }, h("h1", { class: "page-title" }, title,
    opt && opt.draft ? h("span", { class: "draft" }, "draft") : ""), leadText ? h("p", { class: "lead" }, leadText) : "");
}
function copyBtn(getText, lab) {
  const b = h("button", { type: "button", class: "btn ghost small" }, lab || "Copy");
  b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(getText()); b.textContent = "Copied"; }
    catch (e) { b.textContent = "Select and copy"; }
    setTimeout(() => { b.textContent = lab || "Copy"; }, 1600);
  });
  return b;
}
function cmdBox(text) {
  return h("div", { class: "cmd" }, h("code", {}, text), copyBtn(() => text));
}
function rungBar(prov) {
  const counts = { code: 0, search: 0, advisor: 0, writer: 0, human: 0 };
  for (const p of prov || []) for (const r of p.rungs || []) counts[r] += 1 / (p.rungs.length || 1);
  const total = Object.values(counts).reduce((a, b) => a + b, 0) || 1;
  const bar = h("div", { class: "provbar", role: "img", "aria-label": "Provenance: " + (prov || []).map((p) => `${p.artefact.replace("_", " ")} by ${p.rungs.join(" and ")}`).join("; ") });
  for (const [k, v] of Object.entries(counts)) if (v > 0) { const s = h("span", { class: "rung-" + k, "data-tip": `${k}: ${(prov || []).filter((p) => p.rungs.includes(k)).map((p) => p.artefact.replace("_", " ")).join(", ")}` }); s.style.width = (100 * v / total) + "%"; bar.append(s); }
  return bar;
}
function rungLegend() {
  const L = { code: "code", search: "search", advisor: "advisor", writer: "model writer", human: "human" };
  return h("div", { class: "legend" }, Object.entries(L).map(([k, v]) => h("span", {}, h("i", { class: "rung-" + k }), v)));
}
function verdictPill(v) {
  if (!v) return h("span", { class: "pill" }, "no verdict");
  const ok = String(v).toUpperCase() === "ACCEPTED";
  return h("span", { class: "pill " + (ok ? "pass" : "fail") }, (ok ? "✓ " : "✗ ") + String(v).toLowerCase());
}
function fmt3(x) { return x === null || x === undefined ? "–" : Number(x).toFixed(3).replace(/\.?0+$/, "") || "0"; }

window.EXTRA_VIEWS = window.EXTRA_VIEWS || {};

// Post-submission preview banner: shown only when this page is served from the "preview." host. The submitted
// release is the same host without "preview."; no URL is configured anywhere.
const CHANGES_URL = "https://github.com/gopikamaraj/repoforge/blob/preview/docs/post-submission/CHANGES.md";
(function previewBanner() {
  if (!/^preview\./.test(location.hostname)) return;
  const mainSite = location.protocol + "//" + location.host.replace(/^preview\./, "") + "/";
  const page = document.querySelector(".page");
  if (!page || document.getElementById("preview-banner")) return;
  page.prepend(h("div", { class: "preview-banner", role: "note", id: "preview-banner" },
    h("b", {}, "Post-submission preview: "), "see the ",
    h("a", { href: CHANGES_URL, target: "_blank", rel: "noopener" }, "list of changes"),
    ". The submitted release is at ", h("a", { href: mainSite, id: "preview-banner-main" }, mainSite), "."));
})();
