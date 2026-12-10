"""v2.0 Stage 4.9 / 4b.5: browser checks of the World engine and Settings pages.

Starts ``tests/fixtures/v20ui/e2e_server.py`` (the real UI server on a scratch copy of the world; world jobs run the
real pipeline with a scripted model and mocked HTTP; providers faked) and drives it with Playwright (Chromium).
Writes ``docs/v20/evidence/ui-e2e.json`` and screenshots. No network, no model, no paid call, no real key.

Run:  uv run --offline --no-project --with playwright python scripts/v20/ui_e2e.py
"""

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
OUT = ROOT / "docs" / "v20" / "evidence"
GOOD = "sk" + "-good-e2e-0000000000000000wxyz"  # a fake key: the test server's fake provider accepts any sk-good… value
BAD = "sk" + "-bad-e2e-00000000000000000qrst"
CHECKS: dict[str, object] = {}
FAILS: list[str] = []


def check(name: str, ok: bool, detail: object = None) -> None:
    CHECKS[name] = {"ok": bool(ok), "detail": detail}
    if not ok:
        FAILS.append(name)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"), flush=True)


def wait_status(page, prefix: str, timeout_s: int = 240) -> str:
    page.wait_for_selector(f"#{prefix}-status", timeout=timeout_s * 1000)
    return page.get_attribute(f"#{prefix}-status", "data-status") or ""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="rf-v20-e2e-"))
    srv = subprocess.Popen([str(PY), str(ROOT / "tests" / "fixtures" / "v20ui" / "e2e_server.py"), str(scratch)],  # noqa: S603
                           cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    port = None
    t0 = time.monotonic()
    while time.monotonic() - t0 < 120:
        line = srv.stdout.readline()
        if line.startswith("{"):
            port = json.loads(line)["port"]
            break
        if not line and srv.poll() is not None:
            break
    if not port:
        print("server did not start", file=sys.stderr)
        srv.kill()
        return 2
    base = f"http://127.0.0.1:{port}"
    console: list[str] = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1400, "height": 1000})
            page = ctx.new_page()
            page.on("console", lambda m: console.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))

            # navigation: the third function and the header Settings link
            page.goto(base + "/#/world")
            page.wait_for_selector("#world-counts .tile", timeout=60000)
            check("nav: World engine link", page.locator("#nav-world").count() == 1)
            check("nav: header Settings link", page.locator("#settings-link").count() == 1)
            tiles = page.eval_on_selector_all("#world-counts .tile", "ts => ts.map(t => [t.dataset.key, t.querySelector('.num').textContent, t.title])")
            check("overview: counts with sources", len(tiles) >= 6 and all(t[2].startswith("source:") for t in tiles), tiles)
            v0 = page.eval_on_selector_all("#world-timeline li", "ls => ls.map(l => +l.dataset.version)")
            check("overview: version timeline", len(v0) >= 2, v0)
            page.screenshot(path=str(OUT / "ui-world-overview.png"))

            # browse
            page.goto(base + "/#/world/browse")
            page.wait_for_selector("#world-domains tbody tr")
            page.click("#world-domains a >> nth=0")
            page.wait_for_selector("#world-capabilities details.cap")
            caps = page.locator("#world-capabilities details.cap").count()
            quoted = page.eval_on_selector_all("#world-capabilities details.cap", "ds => ds.filter(d => d.querySelector('blockquote')).length")
            check("browse: capabilities each with a verbatim quote", caps > 0 and quoted == caps, [caps, quoted])
            check("browse: provenance badges", page.locator("#world-capabilities [data-prov]").count() >= caps)

            # update: code source, discovery on (scripted pipeline)
            page.goto(base + "/#/world/update")
            page.wait_for_selector("#world-start")
            page.select_option("#world-domain", "dom:command-line-parsing")
            check("update: code is the default source", page.is_checked('#world-source input[value="code"]'))
            cmd = page.inner_text("#world-command")
            check("update: exact command shown before start", cmd.startswith("repoforge world update") and "--sources auto" in cmd, cmd)
            check("update: no URL or key in the command", "://" not in cmd and "sk-" not in cmd, cmd)
            page.click("#world-start")
            page.wait_for_selector("#world-job-steps li", timeout=60000)
            st = wait_status(page, "world-job")
            steps = page.eval_on_selector_all("#world-job-steps li[data-step]", "ls => ls.map(l => l.dataset.step)")
            check("update: steps streamed and finished", st == "done" and len(steps) >= 8, [st, steps])
            ver = page.inner_text("#world-result-version") if page.locator("#world-result-version").count() else None
            check("update: made a version", bool(ver), ver)
            page.screenshot(path=str(OUT / "ui-world-update.png"))
            upd_run = page.inner_text("#world-result code")

            # one job at a time: start two through the API back to back
            lock = page.evaluate("""async () => {
              const go = () => post('world/update/start', {domain: 'dom:command-line-parsing', discovery: true, model_source: 'code'})
                .catch((e) => ({error: e.message}));
              const a = await go(); const b = await go(); return [a, b]; }""")
            a, bb = lock
            check("update: a second job is refused while one runs", bool(a.get("job")) and bool(bb.get("busy")),
                  [{k: a.get(k) for k in ("job", "busy")}, {k: bb.get(k) for k in ("busy", "why")}])
            if a.get("job"):
                page.evaluate("async (j) => { for (let i = 0; i < 240; i++) { const s = await fetch('/api/world/state').then(r => r.json()); if (!s.busy) return; await new Promise(r => setTimeout(r, 500)); } }", a["job"])

            # review queue
            page.goto(base + "/#/world/review?run=" + upd_run)
            page.wait_for_selector("#review-run")
            items = page.locator("#review-items [data-item]").count()
            decidable = page.locator("#review-items [data-act='approve']").count()
            CHECKS["review: queue size"] = {"ok": True, "detail": [items, decidable]}
            if decidable:
                page.click("#review-items [data-act='approve'] >> nth=0")
                st = wait_status(page, "review-job")
                check("review: approve starts a review run that finishes", st == "done", st)

            # versions: revert, forward, audit by anonymous session
            page.goto(base + "/#/world/versions")
            page.wait_for_selector("#versions-timeline li")
            act0 = page.get_attribute("#versions-timeline li.on", "data-version")
            page.click("#versions-timeline [data-act='revert'] >> nth=0")
            page.wait_for_function("a => document.querySelector('#versions-timeline li.on') && document.querySelector('#versions-timeline li.on').dataset.version !== a", arg=act0)
            act1 = page.get_attribute("#versions-timeline li.on", "data-version")
            page.click(f"#versions-timeline li[data-version='{act0}'] [data-act='forward']")
            page.wait_for_function("a => (document.querySelector('#versions-timeline li.on') || {dataset: {}}).dataset.version === a", arg=act0)
            check("versions: revert then move forward", act1 != act0, [act0, act1])
            sess = page.eval_on_selector_all("#audit-log tbody tr td:nth-child(2)", "ts => ts.map(t => t.textContent)")
            cookie = [c for c in ctx.cookies() if c["name"] == "rf_sid"]
            check("versions: audit names an anonymous session, never the raw cookie",
                  any(re.fullmatch(r"s-[0-9a-f]{10}", s) for s in sess) and bool(cookie)
                  and all(cookie[0]["value"] not in s and s not in cookie[0]["value"] for s in sess if s != "cli"), sess[:4])
            # C3: the session's review decisions of 9 Dec read with its name, on the page and in what it is sent
            c3 = ("s32-new-yaml-b-r1", "s32-new-yaml-b-r2", "retry-on-v11-b-r1")
            shown = page.eval_on_selector_all("#audit-log tbody tr", "rs => rs.map(r => [r.dataset.run, r.innerText])")
            api_rows = [e for e in page.request.get(base + "/api/world/versions").json()["audit"]
                        if e.get("run") in c3 and e.get("action") == "review"]
            check("versions: no audit row of the C3 runs reads 'person' (page and API)",
                  not [t for r, t in shown if r in c3 and "person" in t]
                  and not [e for e in api_rows if "person" in e["reason"]]
                  and all(e.get("corrected") == "C3" for e in api_rows), [len(api_rows), sum(r in c3 for r, _ in shown)])

            # experiment from the active version, then adopt it
            page.select_option("#exp-domain", "dom:command-line-parsing")
            page.click("#exp-start")
            st = wait_status(page, "exp-job")
            check("experiment: finished", st == "done", st)
            page.goto(base + "/#/world/versions")
            page.wait_for_selector("#exp-runs [data-act='adopt']", timeout=30000)
            exp_run = page.get_attribute("#exp-runs tr >> nth=0", "data-run")
            act_before = page.get_attribute("#versions-timeline li.on", "data-version")
            page.click("#exp-runs [data-act='adopt'] >> nth=0")
            page.wait_for_function("a => (document.querySelector('#versions-timeline li.on') || {dataset: {}}).dataset.version !== a", arg=act_before)
            check("experiment: adopted as a new version", True, [exp_run, act_before, page.get_attribute("#versions-timeline li.on", "data-version")])

            # compare
            page.goto(base + f"/#/world/compare?runs={upd_run},{exp_run}")
            page.wait_for_selector("#compare-table tbody tr")
            rows = page.locator("#compare-table tbody tr").count()
            check("compare: table and charts", rows >= 10 and page.locator("#compare-bars .bar").count() == 2, rows)
            page.screenshot(path=str(OUT / "ui-world-compare.png"))

            # reset demo: inline confirmation, no browser dialog
            page.goto(base + "/#/world/versions")
            page.wait_for_selector("#reset-demo")
            page.select_option("#reset-domain", "dom:command-line-parsing")
            page.click("#reset-demo")
            check("reset: first click only arms", page.inner_text("#reset-demo").startswith("Confirm"))
            page.click("#reset-demo")
            page.wait_for_selector("#flash:has-text('restored'), #flash.bad", timeout=30000)
            fl = page.inner_text("#flash")
            check("reset: restored the demo base with a hash check", "hash check ok" in fl, fl)

            # spec language
            page.goto(base + "/#/world/spec")
            page.wait_for_selector("#catalogue-ops tr")
            check("spec: catalogue listed", page.locator("#catalogue-ops tr").count() >= 1)
            # Vertex is hidden unless the owner configures it (post-submission), else shown disabled: never offered
            vx = page.locator('#draft-source input[value="vertex"]')
            check("spec: drafting offers the local model only",
                  vx.count() == 0 or vx.is_disabled() if page.locator("#draft-source").count() else True)

            # gaps → factory with the gap preselected
            page.goto(base + "/#/world/gaps?repo=click")
            page.wait_for_selector("#gaps-table [data-act='use-gap']")
            n_use, n_none = (page.locator(f"#gaps-table [data-act='{a}']").count() for a in ("use-gap", "no-gap"))
            check("gaps: Use this gap only on covered gaps (V20-D35)", n_use >= 4 and n_none >= 1
                  and n_use + n_none == page.locator("#gaps-table tbody tr").count(), [n_use, n_none])
            href = page.get_attribute("#gaps-table [data-act='use-gap'] >> nth=0", "href")
            page.click("#gaps-table [data-act='use-gap'] >> nth=0")
            page.wait_for_selector("#create-command", timeout=60000)
            gap = re.search(r"gap=([^&]+)", href).group(1)
            cmd = page.inner_text("#create-command")
            check("gaps: Use this gap preselects repo and gap in the factory", page.locator("#create-gap").count() == 1
                  and f"--gap {gap.replace('%3A', ':')}" in cmd, [href, cmd])
            check("factory: shared selector, code first, frontier disabled",
                  page.is_checked('#create-source input[value="code"]') and (page.locator('#create-source input[value="vertex"]').count() == 0
                                                                            or page.locator('#create-source input[value="vertex"]').is_disabled()))

            # lineage of a spec made on the page (V20-D38): gap -> operations -> spec -> Lean -> Harbor; real Lean
            page.goto(base + "/#/factory/run?id=made:ui-20261210T000001Z")
            page.wait_for_selector("#lineage-table", timeout=60000)
            steps = [tr.get_attribute("data-step") for tr in page.query_selector_all("#lineage-table > tbody > tr")]
            check("lineage: gap, operations, spec, Lean and Harbor rows", steps == ["gap", "operations", "spec", "Lean", "Harbor"], steps)
            ops = page.inner_text("#lineage-ops")
            check("lineage: the gap's own operation is marked in the spec", "config_lookup" in ops
                  and page.inner_text("#lineage-ops .pill.accent") == "config_lookup", ops)
            check("lineage: certificates and the not-built Harbor row", "78/78" in page.inner_text("#lineage-lean")
                  and "not built yet" in page.inner_text("#lineage-harbor"), page.inner_text("#lineage-lean"))
            t_lean = time.monotonic()
            page.click("#lean-recheck")
            page.wait_for_selector("#lean-recheck-result[data-status]", timeout=15 * 60 * 1000)
            check("lineage: Re-check in Lean passes (this machine's Lean kernel)",
                  page.get_attribute("#lean-recheck-result", "data-status") == "pass",
                  [page.inner_text("#lean-recheck-result"), round(time.monotonic() - t_lean)])
            page.screenshot(path=str(OUT / "ui-made-lineage.png"), full_page=True)
            # settings: keys stay on the server; only the last 4 come back
            page.goto(base + "/#/settings")
            page.wait_for_selector("#key-anthropic")
            check("settings: key field is a password field with autocomplete off",
                  page.get_attribute("#key-anthropic", "type") == "password" and page.get_attribute("#key-anthropic", "autocomplete") == "off")
            check("settings: throwaway-key advice shown", "throwaway key" in page.inner_text("#settings-body"))
            page.fill("#key-anthropic", BAD)
            page.click("#key-anthropic-save")
            page.wait_for_selector("#key-anthropic-status:has-text('qrst')")
            page.click("#key-anthropic-test")
            page.wait_for_selector("#key-anthropic-status[data-status='invalid']")
            check("settings: a bad key tests as invalid", True)
            page.fill("#key-anthropic", GOOD)
            page.click("#key-anthropic-save")
            page.wait_for_selector("#key-anthropic-status:has-text('wxyz')")
            page.click("#key-anthropic-test")
            page.wait_for_selector("#key-anthropic-status[data-status='working']")
            html = page.content()
            check("settings: a good key works; page shows only the last 4", GOOD not in html and GOOD[:-4] not in html
                  and page.input_value("#key-anthropic") == "")
            ck = [c for c in ctx.cookies() if c["name"] == "rf_sid"][0]
            check("settings: session cookie HttpOnly, SameSite=Strict", ck["httpOnly"] and ck["sameSite"] == "Strict", {k: ck[k] for k in ("httpOnly", "sameSite", "secure")})
            check("settings: the key's source becomes selectable", not page.locator('#settings-source input[value="anthropic-key"]').is_disabled())
            page.screenshot(path=str(OUT / "ui-settings.png"))
            page.click("#key-anthropic-forget")
            page.wait_for_selector("#key-anthropic-status[data-status='not set']")
            check("settings: Forget clears the key", True)
            other = b.new_context().new_page()
            other.goto(base + "/#/settings")
            other.wait_for_selector("#key-anthropic-status")
            check("settings: another session never sees this session's key", other.get_attribute("#key-anthropic-status", "data-status") == "not set")

            # nothing on disk holds the keys
            leaked = [str(f) for f in scratch.rglob("*") if f.is_file() and f.stat().st_size < 5_000_000
                      and (GOOD.encode() in f.read_bytes() or BAD.encode() in f.read_bytes())]
            check("settings: no key written to any file", not leaked, leaked)
            errs = [c for c in console if "error" in c.lower() and "favicon" not in c]
            check("no console errors or CSP violations", not errs, errs[:6])
            b.close()
    finally:
        srv.kill()
    rec = {"checks": CHECKS, "failed": FAILS, "console": console[:20]}
    (OUT / "ui-e2e.json").write_text(json.dumps(rec, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(CHECKS) - len(FAILS)}/{len(CHECKS)} checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
