// Inline SVG diagrams and charts built from data. No libraries; everything is created with DOM calls
// (createElementNS + textContent), never markup strings. Every figure has role="img" with a title and a
// description, and a "show the data" table, so colour is never the only signal.
"use strict";

const SVG = (() => {
  const NS = "http://www.w3.org/2000/svg";
  let uid = 0;
  function el(tag, attrs, ...kids) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, String(v));
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid === null || kid === undefined || kid === false) continue;
      e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return e;
  }
  function root(w, hgt, title, desc) {
    const id = "svg" + (++uid);
    const s = el("svg", { viewBox: `0 0 ${w} ${hgt}`, class: "diagram", role: "img", "aria-labelledby": id + "t " + id + "d",
      preserveAspectRatio: "xMinYMin meet" });
    s.append(el("title", { id: id + "t" }, title || ""), el("desc", { id: id + "d" }, desc || ""));
    const defs = el("defs", {}, el("marker", { id: id + "a", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" },
      el("path", { d: "M0,0 L10,5 L0,10 z", class: "arrowhead" })));
    s.append(defs);
    s.dataset.arrow = id + "a";
    return s;
  }
  // wrap text into lines of at most n characters
  function wrap(t, n) {
    const words = String(t || "").split(/\s+/); const lines = []; let cur = "";
    for (const w of words) { if ((cur + " " + w).trim().length > n && cur) { lines.push(cur); cur = w; } else cur = (cur + " " + w).trim(); }
    if (cur) lines.push(cur);
    return lines;
  }
  function label(x, y, text, n, cls, size) {
    const lines = wrap(text, n);
    const t = el("text", { x, y: y - (lines.length - 1) * (size || 13) * 0.6, "text-anchor": "middle", class: cls || "", "font-size": size || 13 });
    lines.forEach((ln, i) => t.append(el("tspan", { x, dy: i === 0 ? 0 : (size || 13) * 1.2 }, ln)));
    return t;
  }
  function table(header, rows) {
    return h("details", { class: "altdata" }, h("summary", {}, "Show the data as a table"),
      h("div", { class: "tablewrap" }, h("table", { class: "t" }, h("thead", {}, h("tr", {}, header.map((x) => h("th", {}, x)))),
        h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", {}, c))))))));
  }

  // ---------- flow: boxes in rows, arrows between consecutive boxes ----------
  function flow(steps, opt) {
    opt = opt || {};
    const cols = opt.cols || steps.length; const bw = opt.bw || 150; const bh = opt.bh || 62; const gx = 36; const gy = 46;
    const rows = Math.ceil(steps.length / cols);
    const W = cols * bw + (cols - 1) * gx + 8; const H = rows * bh + (rows - 1) * gy + 8;
    const s = root(W, H, opt.title, opt.desc);
    const pos = steps.map((st, i) => {
      const r = Math.floor(i / cols); let c = i % cols;
      if (opt.snake && r % 2 === 1) c = cols - 1 - c;
      return { x: 4 + c * (bw + gx), y: 4 + r * (bh + gy) };
    });
    for (let i = 0; i + 1 < steps.length; i++) {
      const a = pos[i], b = pos[i + 1];
      let d;
      if (a.y === b.y) d = b.x > a.x ? `M${a.x + bw},${a.y + bh / 2} L${b.x - 2},${b.y + bh / 2}` : `M${a.x},${a.y + bh / 2} L${b.x + bw + 2},${b.y + bh / 2}`;
      else d = `M${a.x + bw / 2},${a.y + bh} L${b.x + bw / 2},${b.y - 2}`;
      s.append(el("path", { d, class: "edge", "marker-end": `url(#${s.dataset.arrow})` }));
    }
    steps.forEach((st, i) => {
      const p = pos[i];
      const g = el("g", { class: `node k-${st.kind || "x"}${opt.selected === st.id ? " on" : ""}${opt.onClick ? " click" : ""}`,
        tabindex: opt.onClick ? 0 : null, role: opt.onClick ? "button" : null, "aria-label": opt.onClick ? `${st.label}: open details` : null,
        "data-id": st.id });
      g.append(el("rect", { x: p.x, y: p.y, width: bw, height: bh, rx: 7 }));
      if (st.kind) g.append(el("rect", { x: p.x, y: p.y, width: 5, height: bh, rx: 2, class: "rung-" + ({ model: "advisor", harbor: "code", dev: "human" }[st.kind] || st.kind) }));
      g.append(label(p.x + bw / 2, p.y + bh / 2 + (st.sub ? -4 : 4), st.label, Math.floor(bw / 8), "", 13));
      if (st.sub) g.append(label(p.x + bw / 2, p.y + bh - 10, st.sub, Math.floor(bw / 6.5), "sub", 10.5));
      if (opt.onClick) {
        g.addEventListener("click", () => opt.onClick(st.id));
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); opt.onClick(st.id); } });
      }
      s.append(g);
    });
    return s;
  }

  // ---------- layered DAG (spec graph) ----------
  function dag(nodes, edges, opt) {
    opt = opt || {};
    const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
    const layer = {};
    const parents = {};
    for (const e of edges) (parents[e.to] = parents[e.to] || []).push(e.from);
    const depth = (id, seen) => {
      if (layer[id] !== undefined) return layer[id];
      if (seen.has(id)) return 0;
      seen.add(id);
      const ps = parents[id] || [];
      layer[id] = ps.length ? Math.max(...ps.map((p) => depth(p, seen) + 1)) : 0;
      return layer[id];
    };
    nodes.forEach((n) => depth(n.id, new Set()));
    const layers = [];
    for (const n of nodes) (layers[layer[n.id]] = layers[layer[n.id]] || []).push(n);
    const bw = 150, bh = 46, gx = 40, gy = 22;
    const maxRows = Math.max(...layers.map((l) => (l || []).length));
    const W = layers.length * (bw + gx) + 8, H = maxRows * (bh + gy) + 8;
    const s = root(W, H, opt.title || "Spec graph", opt.desc || "");
    s.style.maxWidth = Math.round(W * 1.5) + "px";  // never blown up past 1.5x on a wide page
    const pos = {};
    layers.forEach((l, i) => (l || []).forEach((n, j) => {
      const off = (maxRows - l.length) * (bh + gy) / 2;
      pos[n.id] = { x: 4 + i * (bw + gx), y: 4 + off + j * (bh + gy) };
    }));
    for (const e of edges) {
      const a = pos[e.from], b = pos[e.to];
      if (!a || !b) continue;
      const x1 = a.x + bw, y1 = a.y + bh / 2, x2 = b.x - 2, y2 = b.y + bh / 2;
      const d = x2 > x1 ? `M${x1},${y1} C${x1 + 20},${y1} ${x2 - 20},${y2} ${x2},${y2}` : `M${a.x + bw / 2},${a.y + bh} L${b.x + bw / 2},${b.y - 2}`;
      s.append(el("path", { d, class: "edge" + (e.kind === "error" ? " err" : ""), "marker-end": `url(#${s.dataset.arrow})` }));
    }
    for (const n of nodes) {
      const p = pos[n.id];
      const g = el("g", { class: "node" + (opt.highlight && opt.highlight.includes(n.id) ? " on" : "") });
      g.append(el("rect", { x: p.x, y: p.y, width: bw, height: bh, rx: 6 }));
      g.append(label(p.x + bw / 2, p.y + 19, n.id, 22, "", 12));
      g.append(label(p.x + bw / 2, p.y + 36, n.op + (n.param ? " · " + n.param : ""), 26, "sub", 10.5));
      s.append(g);
    }
    void byId;
    return s;
  }

  // ---------- horizontal bars with an optional target marker ----------
  function hbars(rows, opt) {
    opt = opt || {};
    const lw = opt.labelWidth || 220, bw = opt.barWidth || 300, rh = 26, tw = opt.textWidth || 150;
    const W = lw + bw + tw + 16, H = rows.length * rh + 8;
    const s = root(W, H, opt.title, opt.desc);
    s.style.maxWidth = Math.round(W * 1.2) + "px";
    rows.forEach((r, i) => {
      const y = 4 + i * rh;
      s.append(el("text", { x: lw - 8, y: y + 16, "text-anchor": "end", "font-size": 12 }, r.label));
      s.append(el("rect", { x: lw, y: y + 5, width: bw, height: 14, rx: 3, class: "hb-bg" }));
      if (r.value !== null && r.value !== undefined) s.append(el("rect", { x: lw, y: y + 5, width: Math.max(2, Math.min(1, r.value) * bw), height: 14, rx: 3, class: "hb " + (r.cls || "") }));
      if (r.threshold !== null && r.threshold !== undefined) s.append(el("line", { x1: lw + r.threshold * bw, x2: lw + r.threshold * bw, y1: y + 1, y2: y + 23, class: "target" }));
      s.append(el("text", { x: lw + bw + 8, y: y + 16, "font-size": 12, class: r.textCls || "" }, r.text || ""));
    });
    return s;
  }

  // ---------- one stacked bar ----------
  function stack(segs, opt) {
    opt = opt || {};
    const W = opt.width || 640, H = 64;
    const total = segs.reduce((a, b) => a + (b.value || 0), 0) || 1;
    const s = root(W, H, opt.title, opt.desc);
    s.style.maxWidth = Math.round(W * 1.2) + "px";
    let x = 0;
    for (const sg of segs) {
      const w = (sg.value / total) * W;
      if (w <= 0) continue;
      s.append(el("rect", { x, y: 4, width: w, height: 26, class: sg.cls }));
      if (w > 36) s.append(el("text", { x: x + w / 2, y: 50, "text-anchor": "middle", "font-size": 12 }, `${sg.label} ${sg.value}`));
      x += w;
    }
    return s;
  }

  // ---------- grouped vertical bars ----------
  function vbars(groups, series, opt) {
    opt = opt || {};
    const gw = opt.groupWidth || 150, bw = Math.min(36, (gw - 30) / series.length), H = 220, top = 20, base = 170;
    const W = groups.length * gw + 20;
    const s = root(W, H, opt.title, opt.desc);
    s.style.maxWidth = Math.round(W * 1.3) + "px";
    s.append(el("line", { x1: 10, x2: W - 10, y1: base, y2: base, class: "axis" }));
    groups.forEach((g, i) => {
      const gx = 10 + i * gw + 15;
      series.forEach((se, j) => {
        const v = g.values[j];
        const hgt = v === null || v === undefined ? 0 : Math.max(1, v * (base - top));
        const x = gx + j * (bw + 4);
        s.append(el("rect", { x, y: base - hgt, width: bw, height: hgt, class: se.cls }));
        s.append(el("text", { x: x + bw / 2, y: base - hgt - 4, "text-anchor": "middle", "font-size": 11 }, g.texts[j] || ""));
      });
      s.append(el("text", { x: gx + (series.length * (bw + 4)) / 2, y: base + 18, "text-anchor": "middle", "font-size": 12 }, g.label));
    });
    let lx = 10;
    series.forEach((se) => { s.append(el("rect", { x: lx, y: 200, width: 10, height: 10, class: se.cls })); s.append(el("text", { x: lx + 14, y: 209, "font-size": 11 }, se.label)); lx += 14 + se.label.length * 7 + 16; });
    return s;
  }

  // ---------- square matrix (distance / duplicate scores) ----------
  function matrix(ids, val, opt) {
    opt = opt || {};
    const c = opt.cell || 18, lw = opt.labelWidth || 210;
    const W = lw + ids.length * c + 8, H = lw + ids.length * c + 8;
    const s = root(W, H, opt.title, opt.desc);
    ids.forEach((id, i) => {
      s.append(el("text", { x: lw - 6, y: lw + i * c + c * 0.7, "text-anchor": "end", "font-size": 10.5, class: "mono" }, id.replace(/^click-/, "")));
      const t = el("text", { x: 0, y: 0, "font-size": 10.5, transform: `translate(${lw + i * c + c * 0.7},${lw - 6}) rotate(-90)` }, id.replace(/^click-/, ""));
      s.append(t);
      ids.forEach((jd, j) => {
        if (i === j) { s.append(el("rect", { x: lw + j * c, y: lw + i * c, width: c - 1, height: c - 1, class: "m-diag" })); return; }
        const v = val(id, jd);
        const over = v !== null && v >= (opt.threshold || 0.5);
        const r = el("rect", { x: lw + j * c, y: lw + i * c, width: c - 1, height: c - 1,
          class: v === null ? "m-none" : over ? "m-over" : "m-val", "fill-opacity": v === null ? 1 : over ? 0.9 : Math.max(0.06, v) });
        r.append(el("title", {}, `${id} × ${jd}: ${v === null ? "no score" : v}`));
        s.append(r);
        if (over) s.append(el("text", { x: lw + j * c + c / 2, y: lw + i * c + c * 0.72, "text-anchor": "middle", "font-size": 10, class: "m-mark" }, "!"));
      });
    });
    return s;
  }

  function figure(svg, alt) {
    const w = h("figure", { class: "fig" });
    w.append(svg);
    if (alt) w.append(table(alt.header, alt.rows));
    return w;
  }
  return { el, flow, dag, hbars, stack, vbars, matrix, figure, table, wrap };
})();
window.SVG = SVG;
