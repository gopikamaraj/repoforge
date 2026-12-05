"""Screenshots of the complete-capture views (Captured runs, one run with a step's capture tree, Debug from here).

Usage: python scripts/debugger/capture_screens.py <base url> <screens dir> <label>=<sid>:<checkpoint>[:rerun] ...

For each step: the run view with that step's capture tree, then "Debug from here" on it in test mode (a new debug
session positioned before the step, model calls answered from the run's own recorded responses), whose Debug view is
captured too; with ``:rerun`` the step is then run there ("Step") and the result captured. Needs Playwright
(Chromium).
"""

from __future__ import annotations

import sys
import time

from playwright.sync_api import sync_playwright


def wait_done(pg, timeout: float) -> str:  # noqa: ANN001
    t0 = time.time()
    time.sleep(3)
    while time.time() - t0 < timeout:
        st = pg.query_selector(".topbar .st")
        s = st.inner_text().strip() if st else ""
        if s and s not in ("running", "paused-model"):
            return s
        time.sleep(2)
    return "timeout"


def main(argv: list[str]) -> int:
    base, shots = argv[0], argv[1]
    items = []
    for a in argv[2:]:
        label, rest = a.split("=", 1)
        sid, cp, *flag = rest.split(":")
        items.append((label, sid, cp, bool(flag and flag[0] == "rerun")))
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1280, "height": 900})
        pg.goto(base + "/#/druns")
        pg.wait_for_selector("table.tbl", timeout=60000)
        time.sleep(1)
        pg.screenshot(path=f"{shots}/capture-runs.png", full_page=True)
        for label, sid, cp, rerun in items:
            pg.goto(base + f"/#/drun?sid={sid}&cp={cp}")
            pg.wait_for_selector(".cnode", timeout=60000)
            time.sleep(1)
            for b in [x for x in pg.query_selector_all(".cnode button.small") if x.is_visible()][:2]:  # a blob or two
                b.click()
            time.sleep(1)
            pg.screenshot(path=f"{shots}/capture-{label}-run.png", full_page=True)
            pg.select_option("select[name=fromgate]", "recorded")
            btn = pg.query_selector(".srow.on button")
            if btn is None or not btn.is_enabled():
                print(label, "not re-runnable in the UI")
                continue
            btn.click()
            pg.wait_for_selector(".topbar", timeout=60000)
            time.sleep(2)
            pg.screenshot(path=f"{shots}/capture-{label}-from-here.png", full_page=True)
            if rerun:
                pg.click(".topbar button:has-text('Step')")
                status = wait_done(pg, 1800)
                time.sleep(2)
                pg.screenshot(path=f"{shots}/capture-{label}-rerun.png", full_page=True)
                info = pg.query_selector(".topbar .info")
                print(label, sid, cp, "->", status, "|", info.inner_text()[:300] if info else "")
        pg.emulate_media(color_scheme="dark")
        pg.set_viewport_size({"width": 800, "height": 900})
        _, sid, cp, _ = items[0]
        pg.goto(base + f"/#/drun?sid={sid}&cp={cp}")
        pg.wait_for_selector(".cnode", timeout=60000)
        time.sleep(1)
        pg.screenshot(path=f"{shots}/capture-run-dark-800.png", full_page=True)
        br.close()
    return 0


if __name__ == "__main__":  # a tool
    raise SystemExit(main(sys.argv[1:]))
