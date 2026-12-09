"""Post-submission Step 3.5: live checks through the public URLs (Playwright, Chromium).

1. The main site runs the submitted release: `/vm/` names `submission-v1.8.5-public` and its commit; the main
   pages have no preview banner and no World engine.
2. The preview's World engine pages and Settings load with zero console errors, the banner links the list of changes
   and the main site, and a discovery-only experiment (code, no model; an experiment never moves ACTIVE) runs to its
   result.
3. Every link on the landing page works; every row of its page and tab table opens the right view.

    uv run --offline --no-project --with playwright python scripts/post/live_check.py --host <main host> \
        --links <links.json from landing.py> --out <result.json> [--shots <dir>]

Screenshots go to ``--shots`` (default ``%TEMP%/rf-post-shots``). The result file names hosts as ``<main>`` and
``<preview>``.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SUBMITTED_TAG, SUBMITTED_SHA = "submission-v1.8.5-public", "52e77cf0"
RESULTS: list[dict[str, object]] = []


def check(name: str, ok: bool, detail: object = None) -> bool:
    RESULTS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail not in (None, "") and not ok else ""))
    return bool(ok)


def main(argv: list[str]) -> int:
    a = dict(zip(argv[::2], argv[1::2]))
    host = a["--host"]
    main_url, prev_url = f"https://{host}", f"https://preview.{host}"
    shots = Path(a.get("--shots") or Path(os.environ.get("TEMP", ".")) / "rf-post-shots")
    shots.mkdir(parents=True, exist_ok=True)
    links = json.loads(Path(a["--links"]).read_text(encoding="utf-8"))
    t0 = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1400, "height": 900})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def open_view(url: str) -> None:
            errors.clear()
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("() => !document.querySelector('#main') || "
                                   "!/^\\s*Loading…\\s*$/.test(document.querySelector('#main').innerText)", timeout=30000)
            page.wait_for_timeout(600)

        def shot(name: str) -> None:
            page.screenshot(path=str(shots / f"{name}.png"), full_page=False)

        # 1. the main site is the submitted release
        page.goto(main_url + "/vm/", wait_until="networkidle")
        vm = page.inner_text("body")
        check("main /vm/ names the submitted tag and commit", SUBMITTED_TAG in vm and SUBMITTED_SHA in vm)
        shot("main-vm")
        open_view(main_url + "/#/factory/overview")
        check("main: no preview banner", page.query_selector("#preview-banner") is None)
        check("main: no World engine (submitted release)", page.query_selector("#nav-world") is None)
        check("main: overview loads without console errors", not errors, errors[:3])
        shot("main-factory-overview")
        open_view(main_url + "/#/factory/submission")
        # the submitted release's Submission page predates the 8 Dec tag links (they are in the preview): /vm/ checks the commit
        check("main: Submission page loads without console errors", bool(page.inner_text("#main").strip()) and not errors,
              errors[:3])
        shot("main-factory-submission")

        # 2. the preview
        open_view(prev_url + "/#/world/overview")
        b = page.query_selector("#preview-banner")
        check("preview: banner shown", b is not None)
        if b:
            hrefs = [x.get_attribute("href") for x in b.query_selector_all("a")]
            check("preview banner: links the list of changes", any(h and h.endswith("/docs/post-submission/CHANGES.md")
                                                                  for h in hrefs), hrefs)
            check("preview banner: links the submitted release", main_url + "/" in hrefs, hrefs)
        for view in ("world/overview", "world/browse", "world/update", "world/review", "world/versions",
                     "world/compare", "world/spec", "world/gaps", "settings/keys"):
            open_view(f"{prev_url}/#/{view}")
            fn, tab = view.split("/")
            sel = page.query_selector(f"#tab-{fn}-{tab}[aria-selected=true]")
            check(f"preview {view}: loads, zero console errors", sel is not None and not errors, errors[:3])
            shot("preview-" + view.replace("/", "-"))
        open_view(prev_url + "/#/settings/keys")
        body = page.inner_text("#main")
        check("preview Settings: no Vertex, keys labelled mocked-only",
              "Vertex" not in body and "tested with mocked providers only" in body)
        open_view(prev_url + "/#/world/spec")
        # drafting is offered only for a finished update with an operation queue; where offered, it is labelled
        offered = page.query_selector("#draft-start") is not None
        check("preview Spec language: drafting labelled experimental wherever it is offered",
              (not offered) or page.query_selector("#draft-experimental") is not None,
              "offered" if offered else "not offered on this server (no update run with an operation queue)")
        open_view(prev_url + "/#/world/browse?domain=dom%3Acommand-line-parsing")
        check("preview Browse: the corrected label is shown",
              "Claude Code session (at the owner's request)" in page.content())
        # a live run: a discovery-only experiment (no model; never moves ACTIVE)
        open_view(prev_url + "/#/world/versions")
        if "--no-run" in argv:
            check("preview: experiment (skipped in this run: --no-run)", True)
        else:
            run_experiment(page, errors, shot, open_view, prev_url)

        # 3. the landing page
        page.goto(main_url + "/start/", wait_until="networkidle")
        landing(page, errors, shot, open_view, shots, links, main_url, prev_url)
        browser.close()
    passed = sum(1 for x in RESULTS if x["ok"])
    # the folder as given, never the expanded path (it names the local account)
    res = {"passed": passed, "total": len(RESULTS), "seconds": round(time.monotonic() - t0),
           "shots": a.get("--shots") or "%TEMP%/rf-post-shots",
           "checks": RESULTS}
    text = json.dumps(res, indent=1).replace(prev_url, "<preview>").replace(main_url, "<main>")
    Path(a["--out"]).write_text(text + "\n", encoding="utf-8")
    print(f"{passed} of {len(RESULTS)} passed")
    return 0 if passed == len(RESULTS) else 1


def run_experiment(page, errors, shot, open_view, prev_url) -> None:  # noqa: ANN001
    active_before = page.get_attribute("#versions-timeline li.on", "data-version")
    errors.clear()
    page.click("#exp-start")
    try:
        page.wait_for_selector("#exp-job-out > *", timeout=900000)
        out = page.inner_text("#exp-job-out")
        steps = page.query_selector_all("#exp-job-steps li")
        check("preview: experiment ran to its result", bool(out.strip()), f"{len(steps)} steps")
    except Exception as exc:  # noqa: BLE001
        check("preview: experiment ran to its result", False, str(exc)[:200])
    shot("preview-experiment-result")
    check("preview: experiment, zero console errors", not errors, errors[:3])
    open_view(prev_url + "/#/world/versions")
    check("preview: the experiment did not move ACTIVE",
          page.get_attribute("#versions-timeline li.on", "data-version") == active_before, active_before)



def landing(page, errors, shot, open_view, shots, links, main_url, prev_url) -> None:  # noqa: ANN001
    check("landing: How to use, Submitted release and Preview sections",
          all(page.query_selector(s) for s in ("#how-to-use", "#submitted", "#preview", "#pages")))
    shot("landing-top")
    page.screenshot(path=str(shots / "landing-full.png"), full_page=True)
    anchors = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
    for url in sorted(set(anchors)):
        if "#/" in url:
            continue  # app views: checked as rendered views below
        r = page.request.get(url, max_redirects=5)
        check(f"landing link {url.replace(prev_url, '<preview>').replace(main_url, '<main>')}", r.status < 400,
              r.status)
    rows = links["rows"]
    for r in rows:
        if not r["url"]:
            continue
        open_view(r["url"])
        view = r["url"].split("#/", 1)[1].split("?")[0]
        fn, _, tab = view.partition("/")
        if tab and page.query_selector(f"#tab-{fn}-{tab}"):
            ok = page.query_selector(f"#tab-{fn}-{tab}[aria-selected=true]") is not None
        elif "?id=" in r["url"]:  # a detail page (task, package, interpreter): it names its task in the crumb
            want = r["url"].split("?id=", 1)[1]
            ok = want in page.inner_text("#crumb") and page.query_selector("#main h1, #main h2") is not None
        else:
            ok = (view in page.inner_text("#crumb") or bool(page.inner_text("#main").strip())) and \
                 not re.search(r"no such (view|endpoint)|not found", page.inner_text("#main"), re.I)
        label = r["url"].replace(prev_url, "<preview>").replace(main_url, "<main>")
        check(f"table row {r['release']} {r['name']} -> {label}", ok and not errors, errors[:2])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
