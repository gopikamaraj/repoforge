"""Annotated screenshots for docs/debugger/manual/USER_MANUAL.md: the real UI, numbered callout boxes around the
elements the manual explains (numbers match the manual's tables).

Usage: python scripts/debugger/manual_shots.py <base url> <out dir> <sessions json>

<sessions json>: {"pipeline": sid, "local": sid, "replay": sid, "phase3": sid, "validate": sid} (captured runs in
the UI's session store). Creates a few debug sessions ("Debug from here"; one paused at a model call is
cancelled, nothing is sent to a model). Needs Playwright (Chromium) and Pillow.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manual_overlay import clear, install, mark  # noqa: E402

W, H = 1400, 900


def shot(pg, out: Path, name: str, items, *, crop_to: str | None = None, min_h: int = 700, pad: int = 60) -> None:  # noqa: ANN001
    pg.mouse.move(W - 5, H - 5)  # no hover tooltip in the shot
    clear(pg)
    missing = mark(pg, items)
    if missing:
        print(f"  {name}: not found {missing}")
    time.sleep(0.4)
    p = out / f"{name}.png"
    pg.screenshot(path=str(p), full_page=True)
    # crop to the callouts (plus the page top), so a long capture tree does not make a 10,000 px image
    bottom = pg.evaluate("() => Math.max(0, ...[...document.querySelectorAll('.rf-box')].map(b => b.offsetTop + b.offsetHeight))")
    if crop_to:
        bottom = max(bottom, pg.evaluate(f"() => {{const e=document.querySelector({crop_to!r}); if(!e) return 0; const r=e.getBoundingClientRect(); return r.bottom+scrollY}}"))
    im = Image.open(p)
    hgt = int(min(im.height, max(min_h, bottom + pad)))
    im.crop((0, 0, im.width, hgt)).save(p, optimize=True)
    print(f"  {name}.png {im.width}x{hgt}")


def wait_idle(pg, timeout: float = 600) -> str:  # noqa: ANN001
    t0 = time.time()
    time.sleep(2)
    while time.time() - t0 < timeout:
        st = pg.query_selector(".topbar .st")
        s = st.inner_text().strip() if st else ""
        if s and s not in ("running",):
            return s
        time.sleep(1)
    return "timeout"


def from_here(pg, base: str, sid: str, cp: str, gate: str) -> None:  # noqa: ANN001
    pg.goto(f"{base}/#/drun?sid={sid}&cp={cp}")
    pg.wait_for_selector(".cnode", timeout=60000)
    pg.select_option("select[name=fromgate]", gate)
    pg.click(".srow.on button")
    pg.wait_for_selector(".topbar", timeout=60000)
    time.sleep(1.5)


def main(argv: list[str]) -> int:
    base, out, ss = argv[0], Path(argv[1]), json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_context(viewport={"width": W, "height": H}, bypass_csp=True).new_page()  # the UI's strict CSP blocks the overlay's <style>
        install(pg)
        L = pg.locator

        # 1. Captured runs
        pg.goto(base + "/#/druns")
        pg.wait_for_selector("table.tbl")
        time.sleep(1)
        shot(pg, out, "01-captured-runs", [
            ("1", L("#nav a[data-view=druns]")), ("2", L("table.tbl tr:nth-child(2) td:nth-child(1)")),
            ("3", L("table.tbl tr:nth-child(2) td:nth-child(2)")), ("4", L("table.tbl tr:nth-child(2) td:nth-child(3)")),
            ("5", L("table.tbl tr:nth-child(2) td:nth-child(6)")), ("6", L("table.tbl tr:nth-child(2) td:nth-child(7)")),
            ("7", L("table.tbl tr:nth-child(2) td:nth-child(8)")), ("8", L("main p a").filter(has_text="debug sessions"))],
            min_h=560, crop_to="table.tbl tr:nth-child(12)")

        # 2. A run: the spec-compiled pipeline, a step selected
        pg.goto(f"{base}/#/drun?sid={ss['pipeline']}&cp=003-cases")
        pg.wait_for_selector(".cnode")
        time.sleep(1)
        shot(pg, out, "02-run-view", [
            ("1", L("main h2").first), ("2", L("main h2 + p").first), ("3", L("main details > summary").filter(has_text="environment")),
            ("4", L("select[name=fromgate]")), ("5", L(".dleft .srow").nth(0)), ("6", L(".srow.on")),
            ("7", L(".srow.on button")), ("8", L(".dcentre h3 + pre").first),
            ("9", L(".dcentre .help").first), ("10", L(".dcentre details.cnode > summary").first)])

        # 3. The environment block, opened
        pg.click("main details > summary >> text=environment")
        time.sleep(0.5)
        shot(pg, out, "03-environment", [("1", L("main details[open] pre").first)], min_h=500)
        pg.click("main details > summary >> text=environment")

        # 4. A step's capture: decisions (cases)
        pg.locator(".cnode .ev").first.scroll_into_view_if_needed()
        shot(pg, out, "04-capture-decision", [
            ("1", L(".dcentre details.cnode > summary").first), ("2", L(".dcentre .cnode .small").filter(has_text="inputs").first),
            ("3", L(".cnode .ev").filter(has_text="decision").first.locator(".hd")),
            ("4", L(".cnode .ev").filter(has_text="decision").first.locator(".bd"))], min_h=600)

        # 5. Commands, tests, files, blobs (the sanity step: Docker)
        pg.goto(f"{base}/#/drun?sid={ss['pipeline']}&cp=005-sanity")
        pg.wait_for_selector(".cnode")
        time.sleep(1)
        cmd = L(".cnode .ev").filter(has=L("b", has_text="command")).first
        cmd.locator("button.small").first.click()
        time.sleep(0.8)
        for d in pg.query_selector_all(".dcentre details.cnode details > summary"):
            d.click()
        time.sleep(0.5)
        shot(pg, out, "05-capture-command", [
            ("1", cmd.locator(".hd code")), ("2", cmd.locator(".hd span").first), ("3", cmd.locator(".bd > div").first),
            ("4", cmd.locator("button.small").first), ("5", cmd.locator("pre.view").first),
            ("6", L(".cnode .ev").filter(has=L("b", has_text="tests")).first),
            ("7", L(".cnode summary").filter(has_text="files read").first),
            ("8", L(".cnode summary").filter(has_text="files written").first)], min_h=700)

        # 6. Model calls in a captured run (the local flow's C3, sent live)
        pg.goto(f"{base}/#/drun?sid={ss['local']}&cp=012-localflow.C3")
        pg.wait_for_selector(".cnode")
        time.sleep(1)
        mc = L(".cnode .ev").filter(has=L("b", has_text="model call")).first
        shot(pg, out, "06-capture-model-call", [
            ("1", L(".dleft .srow.on")), ("2", mc.locator(".hd")), ("3", mc.locator(".bd > div").nth(0)),
            ("4", mc.locator(".bd > div").nth(1)), ("5", mc.locator(".bd > div").nth(2)), ("6", mc.locator(".bd > div").nth(3)),
            ("7", mc.locator(".bd > div").filter(has_text="checks").first),
            ("8", L(".cnode .ev").filter(has=L(".hd > b", has_text="check")).nth(0))], min_h=700)

        # 7. A research script's run: commit replay (one entry step, sections)
        pg.goto(f"{base}/#/drun?sid={ss['replay']}&cp=001-run")
        pg.wait_for_selector(".cnode")
        time.sleep(1)
        shot(pg, out, "07-research-replay", [
            ("1", L("main h2 + p").first), ("2", L(".srow").first), ("3", L(".dcentre details.cnode > summary").first),
            ("4", L(".cnode .ev").filter(has_text="replay.target").first),
            ("5", L(".cnode details.cnode > summary").filter(has_text="replay").first),
            ("6", L(".cnode .ev").filter(has_text="replay.verdict").first)], min_h=700)

        # 8. Harbor validation: one sub-step per matrix run
        pg.goto(f"{base}/#/drun?sid={ss['validate']}&cp=001-run")
        pg.wait_for_selector(".cnode")
        time.sleep(1)
        shot(pg, out, "08-harbor-validate", [
            ("1", L(".dcentre details.cnode > div.small").filter(has_text="outputs").first),
            ("2", L(".cnode details.cnode > summary").filter(has_text="harbor-run").first),
            ("3", L(".cnode details.cnode > summary").filter(has_text="harbor_infrastructure").first)],
            crop_to=".cnode details.cnode:last-of-type")

        # 9. Debug from here (test mode) on a code step, then Step
        from_here(pg, base, ss["pipeline"], "003-cases", "recorded")
        shot(pg, out, "09-from-here-session", [
            ("1", L(".topbar button", has_text="Step").first), ("2", L(".topbar button", has_text="Run to breakpoint")),
            ("3", L(".topbar button", has_text="Run to first failure")), ("4", L(".topbar button", has_text="Re-run step")),
            ("5", L(".topbar button", has_text="Fork")), ("6", L(".topbar a.btn", has_text="Compare")),
            ("7", L(".topbar button", has_text="Cancel")), ("8", L(".topbar label").nth(0)), ("9", L(".topbar label").nth(1)),
            ("10", L(".topbar .info"))], min_h=420)
        pg.click(".topbar button:has-text('Step')")
        print("  step ->", wait_idle(pg))
        time.sleep(1)
        shot(pg, out, "10-session-after-step", [
            ("1", L(".dleft .srow input[type=checkbox]").first), ("2", L(".dleft .srow .glyph").nth(2)),
            ("3", L(".dleft .srow .rung").nth(5)), ("4", L(".dleft .srow.next")), ("5", L(".dleft .runs").first),
            ("6", L(".dcentre h2")), ("7", L(".dcentre .help").first), ("8", L(".dcentre details > summary", has_text="contract").first),
            ("9", L(".dcentre > dl.kv").first), ("10", L(".dcentre h3", has_text="Inputs")),
            ("11", L(".dcentre h3", has_text="Outputs")), ("12", L(".dright"))], crop_to=".dcentre .vbox:last-of-type")
        # an input value shown, and the edit box
        vb = L(".dcentre .vbox").filter(has=L("button", has_text="edit")).first
        if vb.count():
            vb.locator("button", has_text="show").click()
            time.sleep(0.8)
            vb.locator("button", has_text="edit").click()
            time.sleep(0.8)
            vb.scroll_into_view_if_needed()
            shot(pg, out, "11-edit-value", [("1", vb.locator(".vhead")), ("2", vb.locator("textarea")),
                                            ("3", vb.locator("button", has_text="save edit"))], min_h=700)
        else:
            print("  11-edit-value: no editable input on this step")
        sess_a = pg.url.split("sid=")[1].split("&")[0]

        # 12. The model gate: Debug from here in pause mode on a model step, paused at its first call
        from_here(pg, base, ss["local"], "012-localflow.C3", "pause")
        pg.click(".topbar button:has-text('Step')")
        t0 = time.time()
        while time.time() - t0 < 120 and not pg.query_selector(".dright .gbtn"):
            time.sleep(1)
        time.sleep(1)
        g = L(".dright")
        shot(pg, out, "12-model-gate", [
            ("1", L(".topbar .st")), ("2", g.locator("h3").first), ("3", g.locator("button", has_text="Send live")),
            ("4", g.locator("button", has_text="Send edited")), ("5", g.locator("button", has_text="Use recorded")),
            ("6", g.locator("button", has_text="Use pasted")), ("7", g.locator("button", has_text="Cancel step")),
            ("8", g.locator(".params")), ("9", g.locator("textarea").nth(0)), ("10", g.locator("textarea").nth(1))],
            min_h=900)
        pg.click(".dright button:has-text('Cancel step')")  # nothing is sent to the model
        time.sleep(3)

        # 13. Compare two sessions: an earlier "from here" session of the same step with the one of shot 9
        sess_b = pg.url.split("sid=")[1].split("&")[0]
        pg.goto(f"{base}/#/dcompare?a={ss['compare_with']}&b={sess_a}")
        pg.wait_for_selector("main table")
        time.sleep(1)
        btn = L("main table button").first
        shot(pg, out, "13-compare", [("1", L("main h2 + p").first), ("2", L("main table thead")),
                                     ("3", L("main table tbody tr").first.locator("td").nth(1)), ("4", btn)], min_h=420)

        # 14. The Debug page: start a session three ways
        pg.goto(base + "/#/debug")
        pg.wait_for_selector(".box")
        time.sleep(1.5)
        boxes = L("main .box")
        shot(pg, out, "14-debug-start", [
            ("1", boxes.nth(0)), ("2", boxes.nth(1).locator("select")), ("3", boxes.nth(1).locator("label")),
            ("4", boxes.nth(1).locator("button")), ("5", boxes.nth(2).locator("label").first),
            ("6", boxes.nth(2).locator("select").nth(5)), ("7", boxes.nth(2).locator("label").nth(5)),
            ("8", boxes.nth(2).locator("button").nth(0)), ("9", boxes.nth(2).locator("button").nth(1)),
            ("10", boxes.nth(3).locator("input")), ("11", boxes.nth(3).locator("select")),
            ("12", boxes.nth(3).locator("button"))], crop_to="main .box:nth-of-type(4)")
        br.close()
    print("sessions used:", sess_a, sess_b)
    return 0


if __name__ == "__main__":  # a tool
    raise SystemExit(main(sys.argv[1:]))
