"""Post-submission Step 3: the VM landing page `/start/`, generated from the UI's own routes.

The page and tab list is read from each release's committed code (``FUNCTIONS`` in ``product.js``, the developer
menu in ``index.html``, and every view key the scripts register). It is not typed from memory. Every registered view
must have a description below, and every description must name a registered view; otherwise the script stops. The
existing "Submitted release" content is copied unchanged from the current page.

    python scripts/post/landing.py --host <main host> --submitted <ref> --preview <ref> \
        --existing <current start/index.html> --out <new index.html> [--links <links.json>]

``--host`` is the main site's host name (a public address, never stored in the repository).
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

STATIC = "src/repoforge/ui/static/"
CHANGES = "https://github.com/gopikamaraj/repoforge/blob/preview/docs/post-submission/CHANGES.md"
REPO = "https://github.com/gopikamaraj/repoforge"

# view -> (what it is for, what you can do, live or recorded). Detail views name the page they open from.
DESC: dict[str, tuple[str, str, str]] = {
    "factory/overview": ("The factory in one page: what it makes and the counted results.",
                         "Read the summary; follow links to tasks and evidence.", "recorded"),
    "factory/tasks": ("Every submitted task with its verdict.", "Filter tasks; open a task or its package.",
                      "recorded"),
    "factory/validation": ("Harbor validation of every package: oracle, nop, wrong solutions, repeat.",
                           "See rewards per run and per wrong solution.", "recorded"),
    "factory/variation": ("How much the tasks differ from each other, measured.", "Compare tasks by family and rules.",
                          "recorded"),
    "factory/run": ("Run a task's pipeline and Harbor validation.",
                    "Pick a task; start a live Harbor run when Docker is free, or show a recorded run.",
                    "live (one job at a time) and recorded"),
    "factory/judging": ("The five judging criteria and where each is answered.", "Follow each criterion's evidence.",
                        "recorded"),
    "factory/submission": ("What was submitted: repository, release tag, video, deck.", "Open the submitted links.",
                           "recorded"),
    "factory/limits": ("Measured limitations and the disclosure.", "Read what does not work and why.", "recorded"),
    "factory/task": ("One task: its spec, tests, verdict and evidence.", "Opened from Tasks.", "recorded"),
    "factory/package": ("One Harbor package: its files and its runs.",
                        "Read instruction.md, solution/, tests/, environment/, task.toml; run nop, oracle or a "
                        "wrong solution live.", "live (one job at a time) and recorded"),
    "factory/interp": ("How each expected answer is computed (spec interpreter) and proved (Lean).",
                       "See each test's input, the interpreter's answer and its Lean certificate.",
                       "computed on request; Lean results recorded"),
    "research/start": ("Where to start reading the research side.", "Pick a reading path.", "recorded"),
    "research/how": ("How the factory works, step by step.", "Read the pipeline and its checks.", "recorded"),
    "research/journey": ("What was tried, in order, and what each attempt showed.", "Follow the timeline.",
                         "recorded"),
    "research/results": ("Measured results of the research tracks.", "Read the numbers and their sources.",
                         "recorded"),
    "research/ai": ("What models did and what code decided.", "See each model's role.", "recorded"),
    "research/limits": ("Research limits and what would come next.", "Read the open problems.", "recorded"),
    "research/glossary": ("Terms used on the site.", "Look up a term.", "recorded"),
    "world/overview": ("The world context engine: domains, libraries, capabilities, the active version.",
                       "See the active world version and its counts.", "live (reads the server's world)"),
    "world/browse": ("Every domain, library and capability, with provenance.",
                     "Filter by domain; see who proposed and who decided each item.",
                     "live (reads the server's world)"),
    "world/update": ("Run the update pipeline on a domain.",
                     "Start an update or an experiment; watch its 10 steps stream.",
                     "live (one job at a time; network on, no paid model)"),
    "world/review": ("Items an update queued for a person.", "Approve, reject, or state a verdict.",
                     "live (queue is empty at version 17)"),
    "world/versions": ("Every world version and experiment.", "Revert, go forward, adopt an experiment, reset the demo.",
                       "live"),
    "world/compare": ("Two versions or experiments side by side.", "Compare libraries, capabilities and gaps.", "live"),
    "world/spec": ("The spec language: the catalogue of operations, and operation drafts.",
                   "Read the catalogue; draft an operation (experimental: none has passed).", "live"),
    "world/gaps": ("Gaps per repository (click, zod, jsoncpp) from the active version.",
                   "Pick a click gap and use it in Create a task.", "live (reads the server's world)"),
    "settings/keys": ("Keys and model sources.",
                      "Add your own Anthropic or Gemini key for this session (tested with mocked providers only).",
                      "live"),
    "runs": ("Developer: the trace database's runs.", "Open a run's trace.", "recorded"),
    "trace": ("Developer: one run's trace.", "Step through a run.", "recorded"),
    "calls": ("Developer: model calls recorded in the trace.", "Read prompts and answers.", "recorded"),
    "templates": ("Developer: prompt templates.", "Read the templates.", "recorded"),
    "breaks": ("Developer: where runs stopped.", "See stops by gate.", "recorded"),
    "coverage": ("Developer: test coverage of the generated tasks.", "See coverage per task.", "recorded"),
    "debug": ("Developer: the step debugger.", "Read captured sessions (starting new ones is off on public sites).",
              "recorded"),
    "druns": ("Developer: captured debugger runs.", "Open a captured run.", "recorded"),
    "cell": ("Developer: one trace cell.", "Opened from Trace.", "recorded"),
    "call": ("Developer: one model call.", "Opened from Model calls.", "recorded"),
    "diff": ("Developer: a diff between two outputs.", "Opened from Trace.", "recorded"),
    "dsession": ("Developer: one debugger session.", "Opened from Debug.", "recorded"),
    "dcompare": ("Developer: two debugger sessions compared.", "Opened from Debug.", "recorded"),
    "drun": ("Developer: one captured run.", "Opened from Captured runs.", "recorded"),
}
# a view whose key is only the function name redirects to its first tab
ALIASES = {"factory": "factory/overview", "research": "research/start", "world": "world/overview",
           "settings": "settings/keys"}
# detail views need an id; the table links an example, or names the page they open from
EXAMPLE = {"factory/task": "factory/task?id=click-max-uses", "factory/package": "factory/package?id=click-max-uses",
           "factory/interp": "factory/interp?id=click-max-uses", "world/gaps": "world/gaps?repo=click"}
NO_LINK = {"cell", "call", "diff", "dsession", "dcompare", "drun"}


def show(ref: str, path: str) -> str:
    return subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout


def routes(ref: str) -> dict[str, object]:
    prod = show(ref, STATIC + "product.js")
    block = re.search(r"const FUNCTIONS = \{(.*?)\n\};", prod, re.S).group(1)
    funcs = []
    for fn, label, tabs in re.findall(r'(\w+): \{ label: "([^"]+)", tabs: \[(.*?)\]\] \}', block, re.S):
        funcs.append((fn, label, re.findall(r'\["([\w-]+)", "([^"]+)"\]', tabs + "]")))
    idx = show(ref, STATIC + "index.html")
    dev = re.findall(r'href="#/(\w+)" data-view="\w+">([^<]+)<', idx)
    views: set[str] = set()
    for f in ("app.js", "debug.js", "product.js", "factory.js", "create.js", "runner.js", "research.js", "world.js"):
        try:
            src = show(ref, STATIC + f).replace("\n", " ")
        except subprocess.CalledProcessError:
            continue
        for m in re.finditer(r"(?:EXTRA_VIEWS = \{|Object\.assign\(window\.EXTRA_VIEWS, \{|const VIEWS = \{)([^}]*)\}", src):
            views |= set(re.findall(r'"([a-z/]+)"\s*:', m.group(1)))
            views |= set(re.findall(r'(?:^|[{,])\s*([a-z]+)\s*:', m.group(1)))
    return {"funcs": funcs, "dev": dev, "views": views}


def rows_for(ref: str, release: str, base: str) -> list[dict[str, str]]:
    r = routes(ref)
    out: list[dict[str, str]] = []
    covered: set[str] = set()
    details = {"factory": ["factory/task", "factory/package", "factory/interp"]}
    for fn, label, tabs in r["funcs"]:
        for tab, tlabel in tabs:
            v = f"{fn}/{tab}"
            out.append(row(v, f"{label} › {tlabel}", release, base))
            covered.add(v)
        for v in details.get(fn, []):
            out.append(row(v, f"{label} › {v.split('/')[1]} (detail page)", release, base))
            covered.add(v)
    for v, lab in r["dev"]:
        out.append(row(v, f"Developer › {lab}", release, base))
        covered.add(v)
    for v in sorted(NO_LINK & r["views"]):
        out.append(row(v, f"Developer › {v} (detail page)", release, base))
        covered.add(v)
    missing = {v for v in r["views"] if ALIASES.get(v, v) not in covered}
    if missing:
        raise SystemExit(f"{release}: registered views with no table row: {sorted(missing)}")
    return out


def row(view: str, name: str, release: str, base: str) -> dict[str, str]:
    if view not in DESC:
        raise SystemExit(f"no description for view {view}")
    purpose, can, live = DESC[view]
    url = "" if view in NO_LINK else f"{base}/#/{EXAMPLE.get(view, view)}"
    return {"view": view, "name": name, "purpose": purpose, "can": can, "live": live, "release": release, "url": url}


def main(argv: list[str]) -> int:
    a = dict(zip(argv[::2], argv[1::2]))
    host, sub, pre = a["--host"], a["--submitted"], a["--preview"]
    main_url, prev_url = f"https://{host}", f"https://preview.{host}"
    existing = Path(a["--existing"]).read_text(encoding="utf-8")
    body = re.search(r"<h1>.*?</h1>\s*(.*?)<footer>(.*?)</footer>", existing, re.S)
    old_content, old_footer = body.group(1).strip(), body.group(2).strip()
    style = re.search(r"<style>(.*?)</style>", existing, re.S).group(1).rstrip()
    rows = rows_for(sub, "submitted", main_url) + rows_for(pre, "preview", prev_url)
    unused = set(DESC) - {r["view"] for r in rows}
    if unused:
        raise SystemExit(f"descriptions for views no release registers: {sorted(unused)}")
    e = html.escape

    def a_(url: str, text: str) -> str:
        return f'<a href="{e(url)}">{e(text)}</a>'

    paths = [
        ("See a submitted task run in Harbor",
         f"{a_(main_url + '/#/factory/package?id=click-max-uses', 'open max-uses on the submitted release')}, then "
         "run nop (expect 0.0), the oracle (expect 1.0) and a wrong solution (expect below 1.0). One job runs at a "
         "time."),
        ("Create a new task (click)",
         f"{a_(prev_url + '/#/world/gaps?repo=click', 'World engine › Gaps per repo')} → pick a click gap and press "
         f"\"Use this gap\" → {a_(prev_url + '/#/factory/run', 'Create a task')} (choose a model source) → the new "
         "spec → build and validate it in Harbor in block 2 of Run it. zod and jsoncpp: "
         f"{a_(prev_url + '/#/world/gaps?repo=zod', 'world engine and gaps only')}; creating their tasks is not "
         "supported yet."),
        ("Add a domain to the world engine",
         f"{a_(prev_url + '/#/world/update', 'run an update or an experiment')} → "
         f"{a_(prev_url + '/#/world/compare', 'compare')} → {a_(prev_url + '/#/world/versions', 'adopt')}."),
        ("Check how expected answers are computed and proved",
         f"{a_(main_url + '/#/factory/interp?id=click-max-uses', 'spec interpreter and Lean certificates')} "
         "for max-uses."),
        ("Use your own Anthropic or Gemini key",
         f"{a_(prev_url + '/#/settings', 'Settings')}: optional, and the only way to use a frontier model here "
         "(tested with mocked providers only)."),
        ("See the evidence and the limits",
         f"{a_(main_url + '/#/factory/validation', 'validation')}, "
         f"{a_(main_url + '/#/factory/limits', 'limitations and disclosure')}, "
         f"{a_(REPO + '/blob/main/evidence/VALIDATION_SUMMARY.md', 'evidence on GitHub')}; for the preview, "
         f"{a_(CHANGES, 'the list of changes')}."),
    ]
    trs = "\n".join(
        f'<tr data-view="{e(r["view"])}" data-release="{r["release"]}"><td>{e(r["name"])}</td><td>{e(r["purpose"])}</td>'
        f'<td>{e(r["can"])}</td><td>{e(r["live"])}</td><td>{r["release"]}</td>'
        f'<td>{a_(r["url"], "open") if r["url"] else "opened from the page named"}</td></tr>' for r in rows)
    world_first = [("world/overview", "World engine"), ("world/gaps?repo=click", "Gaps per repo"),
                   ("factory/run", "Create a task and Run it"), ("world/update", "Update the world"),
                   ("world/versions", "Versions and experiments"), ("world/spec", "Spec language"),
                   ("settings", "Settings"), ("factory/overview", "Code Factory")]
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RepoForge: live prototype</title>
<style>{style}
main{{max-width:1100px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{border:1px solid #d5dbe0;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f6f8f9}}
section.release{{border:1px solid #d5dbe0;border-radius:10px;padding:4px 20px 16px;margin:28px 0}}
section.release h2{{margin-top:16px}}
</style>
</head>
<body>
<main>
<h1>RepoForge: live prototype</h1>
<section id="how-to-use">
<h2>How to use this site</h2>
<p>Two sites run here: the <b>submitted release</b> ({a_(main_url + '/', main_url)}) and a <b>post-submission
preview</b> ({a_(prev_url + '/', prev_url)}). The submitted release is unchanged.</p>
<h3>How to do what</h3>
<ol id="paths">
{chr(10).join(f'<li><b>{e(t)}:</b> {d}</li>' for t, d in paths)}
</ol>
<h3>Every page and tab</h3>
<p>Generated from the pages' own route lists ({e(sub[:8])} for the submitted release, {e(pre[:8])} for the
preview).</p>
<table id="pages">
<thead><tr><th>Page or tab</th><th>What it is for</th><th>What you can do</th><th>Live or recorded</th><th>Release</th><th>Link</th></tr></thead>
<tbody>
{trs}
</tbody>
</table>
</section>
<section class="release" id="submitted">
<h2>Submitted release (6 Dec 2026, tag submission-v1.8.5-public)</h2>
{old_content}
<p class="small">{old_footer}</p>
</section>
<section class="release" id="preview">
<h2>Post-submission preview</h2>
<p>Added after the 6 Dec submission to make the command-line parts usable in the browser; full list of changes:
{a_(CHANGES, 'docs/post-submission/CHANGES.md')}</p>
<ul>
{chr(10).join(f'<li>{a_(prev_url + "/#/" + v, t)}</li>' for v, t in world_first)}
</ul>
</section>
<footer>Live runs, machine status and log are real. The submitted release calls no model. The preview's world engine
can call a model only when one is configured, and only on request. Gopi Kamaraj · Team RepoForge</footer>
</main>
</body>
</html>
"""
    Path(a["--out"]).write_text(page, encoding="utf-8", newline="\n")
    links = sorted({r["url"] for r in rows if r["url"]} | set(re.findall(r'href="([^"]+)"', page)))
    if "--links" in a:
        Path(a["--links"]).write_text(json.dumps({"rows": rows, "links": links}, indent=1) + "\n", encoding="utf-8")
    print(f"rows {len(rows)} (submitted {sum(r['release'] == 'submitted' for r in rows)}, "
          f"preview {sum(r['release'] == 'preview' for r in rows)}); links {len(links)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
