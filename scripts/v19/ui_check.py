"""v1.9 Stage 8: the Playwright check of the live page (system Python with Playwright and Chromium).

    python scripts/v19/ui_check.py <base url> <evidence dir> [--expect QUICK_OK] [--chooser code|model]

1. block 1: the repo selector lists click, zod and jsoncpp with pins; zod and jsoncpp are "not supported yet";
   the exact command is shown before the start;
2. create with the code chooser: live steps stream and the result is "new spec ready: <name>" with five gate verdicts;
3. block 2: the new spec is in the group "Made live on this page (not counted)"; build and validate it with quick
   validation; the verdict is QUICK_OK.
Writes <evidence dir>/ui-check.json and screenshots. Nothing is typed into the page but selections and clicks.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    base, out = sys.argv[1].rstrip("/"), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    build_timeout = 3600 * 1000
    rec: dict = {"base": "http://127.0.0.1:<port>", "checks": {}}
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1400, "height": 1000})
        page.goto(base + "/#/factory/run")
        page.wait_for_selector("#create-panel #create-repo", timeout=60000)
        opts = page.eval_on_selector_all("#create-repo option", "os => os.map(o => [o.value, o.disabled, o.textContent])")
        rec["checks"]["repos"] = opts
        assert [o[0] for o in opts] == ["click", "zod", "jsoncpp"] and not opts[0][1]
        assert all(o[1] and "not supported yet" in o[2] for o in opts[1:]), opts
        chooser = sys.argv[sys.argv.index("--chooser") + 1] if "--chooser" in sys.argv else "code"
        rec["chooser"] = chooser
        page.check(f'#create-source input[value="{"local" if chooser == "model" else "code"}"]')  # v2.0 selector
        cmd = page.inner_text("#create-command")
        rec["checks"]["command_shown_before_start"] = cmd
        flag = "--no-model" if chooser == "code" else "--chooser model"
        assert cmd.startswith(f"repoforge factory run --repo click {flag} --ideas 1"), cmd
        page.screenshot(path=str(out / "ui-create-before.png"), full_page=False)
        t0 = time.monotonic()
        page.click("#create-start")
        page.wait_for_selector("#create-headline", timeout=30 * 60 * 1000)
        head = page.inner_text("#create-headline")
        gates = page.eval_on_selector_all("#create-gates tbody tr", "rs => rs.map(r => [r.dataset.gate, r.querySelector('.pill').textContent])")
        rec["checks"]["create"] = {"headline": head, "gates": gates, "seconds": round(time.monotonic() - t0, 1),
                                   "steps": page.eval_on_selector_all("#create-steps li", "ls => ls.length")}
        page.screenshot(path=str(out / "ui-create-result.png"), full_page=True)
        assert head.startswith("new spec ready: "), head
        task = head.removeprefix("new spec ready: ").strip()
        page.reload()
        page.wait_for_selector("#run-panel select", timeout=60000)
        groups = page.eval_on_selector_all("#run-panel select optgroup", "gs => gs.map(g => g.label)")
        rec["checks"]["block2_groups"] = groups
        assert groups[0].startswith("Made live on this page (not counted)"), groups
        value = page.eval_on_selector("#run-panel select optgroup", "g => g.querySelector('option').value")
        page.select_option("#run-panel select", value)
        page.wait_for_selector("#made-start", timeout=60000)
        page.select_option("#made-validation", "quick")
        t1 = time.monotonic()
        busy = 0
        while True:  # the runner refuses while Docker is busy (another job's container); the page says so; retry
            with page.expect_response(lambda r: r.url.endswith("/api/runner/start")) as resp:
                page.click("#made-start")
            answer = resp.value.json()
            if not answer.get("busy"):
                break
            busy += 1
            assert time.monotonic() - t1 < build_timeout / 1000, answer
            page.wait_for_timeout(60000)
        rec["checks"]["build_busy_retries"] = busy
        page.wait_for_selector("#made-verdict, p.err", timeout=build_timeout)  # a verdict, or the page's error
        verdict = (page.inner_text("#made-verdict") if page.query_selector("#made-verdict")
                   else "error: " + page.inner_text("p.err"))
        rec["checks"]["build"] = {"task": task, "verdict": verdict, "seconds": round(time.monotonic() - t1, 1)}
        page.screenshot(path=str(out / "ui-build-result.png"), full_page=True)
        want = sys.argv[sys.argv.index("--expect") + 1] if "--expect" in sys.argv else "QUICK_OK"
        rec["ok"] = verdict == want
        b.close()
    (out / "ui-check.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))
    sys.exit(0 if rec["ok"] else 1)


if __name__ == "__main__":
    main()
