// Dev-only design tool: generates the RepoForge UI design references with Google Stitch.
// It is never shipped and is not a runtime dependency of RepoForge.
//
//   node generate.mjs --env-file <path to the main repo's .env> [--only <screen>,...] [--no-variants]
//
// Key handling:
// - The key is read from the file named by --env-file. Only the STITCH_API_KEY line is used; every other line
//   is ignored. Nothing is put into process.env.
// - The key is never printed or written anywhere. Every message is scrubbed of it before printing.
// - Failures are reported as "key missing" or "key rejected", never with the value.
//
// What goes to Stitch: page structure, layout intent and placeholder text only (see SCREENS below). No repo
// code, specs, patches, prompts, traces, task contents or evidence numbers.
//
// Output: design/stitch/<screen>/{prompt.txt, screen.html, screen.png, meta.json}, and for variant screens
// design/stitch/<screen>/variant-<n>/...  Screens that already have a screen.png are skipped (resumable).

import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { Stitch, StitchToolClient } from "@google/stitch-sdk";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(HERE, "..", "..", "design", "stitch");
const PROJECT_TITLE = "RepoForge UI";

// ---------------------------------------------------------------- arguments
function arg(name) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : undefined;
}
const envFile = arg("--env-file");
const only = (arg("--only") || "").split(",").filter(Boolean);
const withVariants = !process.argv.includes("--no-variants");

// ---------------------------------------------------------------- the key (memory only)
function readKey(path) {
  if (!path || !existsSync(path)) return null;
  const text = readFileSync(path, "utf8");
  for (const raw of text.split(/\r?\n/)) {
    const m = raw.match(/^\s*(?:export\s+)?STITCH_API_KEY\s*=\s*(.*)$/);
    if (!m) continue;
    let v = m[1].trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    else v = v.replace(/\s+#.*$/, "").trim();
    return v || null;
  }
  return null;
}
const KEY = readKey(envFile);
if (!KEY) {
  console.error("key missing");
  process.exit(2);
}
const scrub = (s) => String(s ?? "").split(KEY).join("[redacted]");
const log = (...a) => console.log(...a.map(scrub));

// ---------------------------------------------------------------- the design brief
const BRIEF = [
  "Design brief: an engineering and evidence product for software engineers and technical judges.",
  "Calm and precise, not a marketing page. One accent colour (a deep teal) plus neutral greys;",
  "green and red are reserved for pass and fail only. Dense but readable, sentence case everywhere,",
  "a clean sans-serif UI font and a monospace font for code and identifiers.",
  "Left navigation rail with two functions, 'Code Factory' and 'Research', tabs inside each function,",
  "a 'Developer' menu at the bottom of the rail and a 'Tour' button in the top bar, plus a light/dark toggle",
  "and a 'Presentation' toggle. Diagrams are flat boxes and arrows, no illustrations, no stock photos,",
  "no gradients, no emoji. Use placeholder text and placeholder numbers only (e.g. 'Task name A', '00', 'Metric').",
].join(" ");

const SCREENS = [
  { id: "01-app-shell", title: "App shell",
    body: "Screen: the application shell. Left rail: product name 'Product', two primary items 'Code Factory' and 'Research' with icons, a collapsed 'Developer' group listing 'Runs', 'Trace', 'Model calls', 'Templates', 'Breaks', 'Coverage', 'Debug'. Top bar: breadcrumb, 'Tour' button, theme toggle, 'Presentation' toggle. Main area: a tab strip ('Overview', 'Tasks', 'Validation', 'Variation', 'Run it', 'Judging', 'Submission', 'Limits') above an empty content area with a page title and a two-sentence lead paragraph." },
  { id: "02-factory-overview", title: "Factory · Overview", variants: true,
    body: "Screen: Code Factory, Overview tab. Header block with team name, team leader, challenge and a one-paragraph problem statement. A row of four key-number tiles (big number, label, small 'source' link). A one-paragraph 'The idea'. Two side-by-side cards 'Opportunity' and 'How it differs'. A horizontal process-flow diagram of about 12 small boxes connected by arrows in two rows. An architecture diagram with three layers of boxes. A 'Technologies' list of pills, an 'Estimated cost' card, and a 'Links' card with four placeholder links (repository, demo video, deck, release)." },
  { id: "03-factory-tasks", title: "Factory · Tasks",
    body: "Screen: Code Factory, Tasks tab. Filter bar (phase, rung, grid cell). A responsive grid of task cards. Each card: task name in monospace, a one-line behaviour summary, small labels for grid cell and number of rules, a baseline commit tag, a thin horizontal stacked provenance bar with five segments (code, search, advisor, writer, human) and a legend, a verdict pill 'Accepted' in green, and 'nearest duplicate 0.00'. Below the grid, a separate muted section 'Excluded as duplicates' with two smaller cards and their reason." },
  { id: "04-factory-task-detail", title: "Factory · Task detail",
    body: "Screen: Code Factory, one task's detail page. Title row with task name, verdict pill, commit tag and a copy-able CLI command. Left column: rendered instruction text; a spec graph (layered boxes and arrows, 6 to 10 nodes); a derived-cases table (rule, kind, public or hidden, expected outcome). Right column: a provenance list (artefact, who made it: code / search / model / human). Full width: a code diff block; a 'Wrong solutions' list where each item shows the changed spec node and a small diff; a 'Kill matrix' heat table whose rows are tests grouped as 'Behaviour' and 'Guard' and whose columns are 'Baseline', 'Reference', 'No patch', 'Wrong 1..4', 'Repeat', cells green with a check or red with a cross; build-twice hashes in monospace." },
  { id: "05-factory-validation", title: "Factory · Validation",
    body: "Screen: Code Factory, Validation tab. Two summary tiles ('Kill rate' and 'Repeatable'). A wide matrix table: one row per task (monospace names), columns 'Baseline', 'Oracle', 'No patch', 'Wrong 1', 'Wrong 2', 'Wrong 3', 'Wrong 4', 'Repeat', 'Verdict'. Cells are small pills with a reward value '1' or '0' and a pass/fail glyph; each cell is a link to its log. A legend explains the expected value per column." },
  { id: "06-factory-run-it", title: "Factory · Run it",
    body: "Screen: Code Factory, Run it (live demo). Top: spec picker dropdown, a 'Start' button, a 'Recorded' badge, and a monospace box with the equivalent CLI command and a copy button. Left: a vertical step list (about 8 steps) with status icons (done, running, waiting) and durations; one step is expanded showing 'Input' and 'Output' panels. Right: a live kill matrix filling in (some columns pending, shown as grey dashes) and a collapsible log tail in monospace." },
  { id: "07-factory-submission", title: "Factory · Submission",
    body: "Screen: Code Factory, Submission tab. A form-like list of fields: 'Challenge', 'Prototype brief' (large text area), 'Technology stack' (text area), 'Public repository link', 'Demo video link', 'Deck PDF'. Each field shows a live character counter like '000 / 1024' and a 'Copy' button. A checklist card of mandatory deliverables with status icons (done, missing) and a 'No secrets' check result card." },
  { id: "08-research-start", title: "Research · Start here", variants: true,
    body: "Screen: Research, Start here tab. A short objective statement in large type with one key question. A 'Why it matters' paragraph. A step-through diagram with six boxes in a row connected by arrows, one box highlighted, with 'Back' and 'Next' buttons and a one-line caption under it. Below, three to four headline finding cards, each with a short statement and a 'How we know' link. Terms in the text are dotted-underlined to show they have tooltips." },
  { id: "09-research-how", title: "Research · How it works", variants: true,
    body: "Screen: Research, How it works tab. An interactive pipeline diagram of about 9 boxes in a flow; one box is selected and a right side panel is open with five labelled sections: 'What it does and why', 'Who does it' (a pill: code / search / model / harbor), 'Example input → output' (two monospace blocks), 'What was expected', 'What happened' with links. Below the diagram: a vertical 'code ladder' of five rungs with a horizontal share bar for each, and an 'LLM-Modulo' panel showing a short decision log as a list of question / options / chosen answer, with a 'Replayed: identical' badge." },
  { id: "10-research-journey", title: "Research · Journey",
    body: "Screen: Research, Journey tab. A horizontal timeline of seven phase cards connected by 'led to' arrows. Each card: phase name, the question it asked, what was built (one line), a small list of targets drawn as short horizontal bars with a target marker line and a 'met' or 'missed' label, 'What it taught' and 'What changed next'. Missed targets are shown plainly, not hidden." },
  { id: "11-research-results", title: "Research · Results",
    body: "Screen: Research, Results tab. A grid of six small chart cards with titles and one-sentence captions: a stacked bar, a three-step line, a funnel of three bars, a grouped bar comparing three methods, a two-bar comparison, and a small table. Each card has a 'source' link in the footer. Flat, minimal axis lines, labels on bars." },
];

// ---------------------------------------------------------------- helpers
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function classify(err) {
  const s = scrub(err?.code || err?.name || "") + " " + scrub(err?.message || err);
  if (/AUTH|401|403|PERMISSION|CREDENTIAL|API key/i.test(s)) return "AUTH_FAILED";
  if (/RATE|429|RESOURCE_EXHAUSTED|quota/i.test(s)) return "RATE_LIMITED";
  return "ERROR";
}

async function withRetry(what, fn) {
  try {
    return await fn();
  } catch (e) {
    const kind = classify(e);
    if (kind === "AUTH_FAILED") throw Object.assign(new Error("key rejected"), { kind });
    log(`  ${what}: ${kind} (${scrub(e?.message || e).slice(0, 200)}); retrying once after 30 s`);
    await sleep(30_000);
    try {
      return await fn();
    } catch (e2) {
      const k2 = classify(e2);
      throw Object.assign(new Error(k2 === "AUTH_FAILED" ? "key rejected" : `${k2}: ${scrub(e2?.message || e2).slice(0, 300)}`), { kind: k2 });
    }
  }
}

async function download(url, path) {
  if (!url) return false;
  const r = await fetch(url);
  if (!r.ok) throw new Error(`download failed: HTTP ${r.status}`);
  writeFileSync(path, Buffer.from(await r.arrayBuffer()));
  return true;
}

async function saveScreen(screen, dir, prompt, extra) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "prompt.txt"), prompt + "\n");
  const html = await withRetry("html", () => screen.getHtml());
  const img = await withRetry("image", () => screen.getImage());
  await download(html, join(dir, "screen.html"));
  await download(img, join(dir, "screen.png"));
  writeFileSync(join(dir, "meta.json"), JSON.stringify({ screenId: screen.screenId, projectId: screen.projectId, generatedAt: new Date().toISOString(), ...extra }, null, 2) + "\n");
}

// ---------------------------------------------------------------- main
async function main() {
  mkdirSync(OUT, { recursive: true });
  const client = new StitchToolClient({ apiKey: KEY, timeout: 600_000 });
  const sdk = new Stitch(client);
  const projFile = join(OUT, "project.json");
  let project;
  if (existsSync(projFile)) {
    project = sdk.project(JSON.parse(readFileSync(projFile, "utf8")).projectId);
  } else {
    const all = await withRetry("list projects", () => sdk.projects());
    project = all.find((p) => (p.data?.title || p.title) === PROJECT_TITLE);
    if (!project) project = await withRetry("create project", () => sdk.createProject(PROJECT_TITLE));
    writeFileSync(projFile, JSON.stringify({ projectId: project.projectId, title: PROJECT_TITLE }, null, 2) + "\n");
  }
  log(`project: ${PROJECT_TITLE} (${project.projectId})`);

  const results = [];
  for (const s of SCREENS) {
    if (only.length && !only.includes(s.id)) continue;
    const dir = join(OUT, s.id);
    const prompt = `${BRIEF}\n\n${s.body}`;
    let screen = null;
    if (existsSync(join(dir, "screen.png")) && existsSync(join(dir, "meta.json"))) {
      log(`${s.id}: already generated, skipping`);
      const meta = JSON.parse(readFileSync(join(dir, "meta.json"), "utf8"));
      if (s.variants && withVariants && !existsSync(join(dir, "variant-1", "screen.png"))) {
        screen = await withRetry("get screen", () => project.getScreen(meta.screenId));
      } else { results.push({ id: s.id, status: "skipped" }); continue; }
    } else {
      log(`${s.id}: generating`);
      try {
        screen = await withRetry("generate", () => project.generate(prompt, "DESKTOP"));
        await saveScreen(screen, dir, prompt, { screen: s.title });
        results.push({ id: s.id, status: "generated" });
      } catch (e) {
        log(`${s.id}: failed: ${e.message}`);
        results.push({ id: s.id, status: "failed", why: scrub(e.message) });
        if (e.kind === "AUTH_FAILED") break;
        continue;
      }
    }
    if (s.variants && withVariants) {
      log(`${s.id}: variants`);
      const vprompt = "Three alternative takes on this screen. Keep the same content structure and the design brief; vary the layout and the colour scheme (keep one accent colour plus neutrals, and green/red only for pass/fail).";
      try {
        const vs = await withRetry("variants", () => screen.variants(vprompt, { variantCount: 3, creativeRange: "EXPLORE", aspects: ["LAYOUT", "COLOR_SCHEME"] }, "DESKTOP"));
        let n = 0;
        for (const v of vs) {
          n += 1;
          await saveScreen(v, join(dir, `variant-${n}`), vprompt, { screen: s.title, variantOf: screen.screenId, variant: n });
        }
        results.push({ id: `${s.id} variants`, status: `generated ${n}` });
      } catch (e) {
        log(`${s.id} variants: failed: ${e.message}`);
        results.push({ id: `${s.id} variants`, status: "failed", why: scrub(e.message) });
        if (e.kind === "AUTH_FAILED") break;
      }
    }
  }
  writeFileSync(join(OUT, "run-log.json"), JSON.stringify({ finishedAt: new Date().toISOString(), results }, null, 2) + "\n");
  for (const r of results) log(`${r.id}: ${r.status}${r.why ? " (" + r.why + ")" : ""}`);
  await client.close().catch(() => {});
}

main().catch((e) => {
  console.error(e?.kind === "AUTH_FAILED" ? "key rejected" : scrub(e?.message || e));
  process.exit(1);
});
