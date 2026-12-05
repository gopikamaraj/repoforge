"""The user manual's video: a scripted tour of the real debugger UI, recorded by Playwright, with on-screen captions
(burned in) and numbered boxes around what each caption explains. Writes <out>/raw.webm and <out>/subtitles.srt;
encode with ffmpeg afterwards (see USER_MANUAL.md, or the command printed at the end).

Usage: python scripts/debugger/manual_video.py <base url> <out dir> <sessions json> <cli dir>

<sessions json>: as for manual_shots.py. <cli dir>: real `repoforge sessions` outputs (list.txt, show.txt,
rerun.txt, verify.txt, du.txt, gc.txt) shown on a terminal-style page. Creates debug sessions ("Debug from here");
the one paused at a model call is cancelled, nothing is sent to a model.
"""

from __future__ import annotations

import html
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manual_overlay import caption, clear, install, mark  # noqa: E402

W, H = 1280, 720
CUES: list[tuple[float, float, str]] = []
T0 = [0.0]


def page_html(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>
body{{margin:0;background:#101418;color:#e8eaed;font:18px/1.5 system-ui,Segoe UI,Arial}}
.card{{height:100vh;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:0 80px}}
.card h1{{font-size:44px;margin:0 0 18px}} .card p{{font-size:24px;color:#aeb6bf;margin:6px 0}}
.term{{padding:28px 40px 160px}} .term h2{{font-size:20px;color:#8ab4f8;margin:26px 0 6px}}
pre{{background:#000;color:#d7dde3;padding:14px 18px;border-radius:8px;font:14px/1.45 Consolas,monospace;white-space:pre-wrap;margin:0}}
.cmd{{color:#9ae6b4}} .muted{{color:#80868b}}</style></head><body>{body}</body></html>"""


def cli_page(cli: Path) -> str:
    def rd(n: str) -> str:
        return (cli / f"{n}.txt").read_text(encoding="utf-8", errors="replace").rstrip()

    show = json.loads(rd("show"))
    show_txt = "\n".join(f"{s['checkpoint']:<16} {s['status']:<5} {str(s['seconds'] or ''):>7}s   {s['rerun']}"
                         for s in show["steps"])
    rerun = json.loads(rd("rerun"))
    rerun_txt = f"session {rerun['session']}\n" + "\n".join(
        f"  {r['checkpoint']}  {r['status']}  metrics {json.dumps(r['metrics'])}  next: {r['next']}" for r in rerun["result"])
    gc = json.loads(rd("gc"))
    gc_txt = (f"applied: {gc['applied']}  (dry run)\nkeep: {gc.get('kept', len(gc.get('keep', [])))} sessions   delete: {len(gc['delete'])} sessions   "
              f"blobs deleted: {gc['blobs_deleted']}   freed: {gc['bytes_freed'] / 1e6:.0f} MB\npolicy: {json.dumps(gc['policy'])}")
    blocks = [
        ("list", "repoforge sessions list --limit 8", rd("list")),
        ("show", "repoforge sessions show 20261127T154222Z-script-pipeline-8e1984   (steps, trimmed)", show_txt),
        ("rerun", "repoforge sessions rerun 20261127T154222Z-script-pipeline-8e1984 003-cases", rerun_txt),
        ("verify", "repoforge sessions verify 20261127T154222Z-script-pipeline-8e1984 --step 003-cases --docker no", rd("verify")),
        ("du", "repoforge sessions du", rd("du")),
        ("gc", "repoforge sessions gc --keep-last 50 --keep-tagged   (summary of the JSON)", gc_txt),
    ]
    body = "<div class='term'><h1 style='font-size:28px'>repoforge sessions</h1><p class='muted'>Real output, 2026-11-27.</p>"
    for bid, cmd, out in blocks:
        body += f"<h2 id='{bid}'>$ <span class='cmd'>{html.escape(cmd)}</span></h2><pre id='{bid}-out'>{html.escape(out)}</pre>"
    return page_html("repoforge sessions", body + "</div>")


CUR: list = [None]  # the caption on screen: (start, text)


def set_caption(pg, text: str) -> None:  # noqa: ANN001
    """Change the on-screen caption; the subtitle cue of the previous one ends now (burned-in and .srt agree)."""
    now = time.monotonic() - T0[0]
    if CUR[0] and CUR[0][1]:
        CUES.append((CUR[0][0], now, CUR[0][1]))
    caption(pg, text)
    CUR[0] = (now, text)


def say(pg, text: str, secs: float, boxes=None) -> None:  # noqa: ANN001
    pg.mouse.move(W - 5, H - 5)  # no hover tooltip left over from a click
    clear(pg)
    if boxes:
        miss = mark(pg, boxes, scroll=True)
        if miss:
            print("    not found:", miss, "|", text[:60])
    set_caption(pg, text)
    time.sleep(secs)


def srt(path: Path) -> None:
    def ts(s: float) -> str:
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    path.write_text("\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(CUES, 1)),
                    encoding="utf-8")


def go(pg, url: str, wait: str) -> None:  # noqa: ANN001
    clear(pg)
    set_caption(pg, "")
    pg.goto(url)
    pg.wait_for_selector(wait, timeout=60000)
    time.sleep(0.8)


def wait_status(pg, bad=("running",), timeout: float = 300) -> None:  # noqa: ANN001
    t0 = time.time()
    time.sleep(1.5)
    while time.time() - t0 < timeout:
        st = pg.query_selector(".topbar .st")
        if st and st.inner_text().strip() not in bad:
            return
        time.sleep(0.5)


def main(argv: list[str]) -> int:
    base, out, ss, cli = argv[0], Path(argv[1]), json.loads(Path(argv[2]).read_text(encoding="utf-8")), Path(argv[3])
    out.mkdir(parents=True, exist_ok=True)
    (out / "title.html").write_text(page_html("RepoForge", "<div class='card'><h1>RepoForge step debugger</h1>"
                                    "<p>Open any step of any run. See everything it did. Re-run it alone.</p>"
                                    "<p style='font-size:18px;margin-top:30px'>Complete capture · Debug from here · "
                                    "the model gate · RepoForge and research pipelines · the command line</p></div>"),
                                    encoding="utf-8")
    (out / "end.html").write_text(page_html("RepoForge", "<div class='card'><h1>Every step of every run</h1>"
                                  "<p>captured · re-runnable · verifiable</p><p style='font-size:18px;margin-top:30px'>"
                                  "User manual: docs/debugger/manual/USER_MANUAL.md</p></div>"), encoding="utf-8")
    (out / "cli.html").write_text(cli_page(cli), encoding="utf-8")
    vids = out / "rec"
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": W, "height": H}, bypass_csp=True,
                             record_video_dir=str(vids), record_video_size={"width": W, "height": H})
        pg = ctx.new_page()
        T0[0] = time.monotonic()
        install(pg)
        L = pg.locator

        # -- intro
        go(pg, (out / "title.html").as_uri(), "h1")
        say(pg, "RepoForge's step debugger: open any step of any run, see everything it did, and re-run it alone.", 6)
        say(pg, "This tour covers captured runs, Debug from here, the model gate, the pipeline options, and the command line.", 6)

        # -- 1. captured runs
        go(pg, base + "/#/druns", "table.tbl")
        say(pg, "Every repoforge command and every research script now runs as a captured session. Nothing to switch on.", 6,
            [("1", L("#nav a[data-view=druns]"))])
        say(pg, "The run column says what ran: 'cli' for a repoforge command, 'script' for a research script.", 5.5,
            [("1", L("table.tbl tr:nth-child(2) td:nth-child(2)")), ("2", L("table.tbl tr:nth-child(4) td:nth-child(2)"))])
        say(pg, "'Captured' counts what was recorded: commands, model calls, decisions and files read.", 5.5,
            [("1", L("table.tbl tr:nth-child(2) td:nth-child(6)"))])
        say(pg, "'Verify' shows whether every step was captured, re-runnable and reproducible. Tags protect a run from clean-up.", 6.5,
            [("1", L("table.tbl tr:nth-child(2) td:nth-child(7)")), ("2", L("table.tbl tr:nth-child(2) td:nth-child(8)"))])

        # -- 2. a research pipeline run
        go(pg, f"{base}/#/drun?sid={ss['pipeline']}&cp=003-cases", ".cnode")
        say(pg, "This is the research pipeline, scripts/research/pipeline.py, on the max-uses spec.", 5.5,
            [("1", L("main h2 + p").first)])
        say(pg, "It ran eight steps: spec, reference, cases, tests, sanity, mutants, instruction and contract.", 6,
            [("1", L(".dleft"))])
        say(pg, "Pick a step to see everything it recorded. The cases step recorded a decision: every derived test case, and which are public.", 7,
            [("1", L(".srow.on")), ("2", L(".cnode .ev").filter(has_text="decision").first)])
        say(pg, "Each step names the checkpoint it started from, and the command that re-runs it alone.", 5.5,
            [("1", L(".dcentre .help").first)])
        go(pg, f"{base}/#/drun?sid={ss['pipeline']}&cp=005-sanity", ".cnode")
        cmd = L(".cnode .ev").filter(has=L("b", has_text="command")).first
        say(pg, "The sanity step ran the tests in Docker. Each command keeps its image, exit code, duration and output.", 6.5,
            [("1", cmd.locator(".hd")), ("2", cmd.locator(".bd > div").first)])
        cmd.locator("button.small").first.click()
        cmd.locator("pre.view").first.wait_for(timeout=15000)
        say(pg, "Here is that container's pytest output. Exit 1 is expected: on the unchanged pin the feature tests must fail.", 6.5,
            [("1", cmd.locator("pre.view").first)])
        say(pg, "Test results are parsed too: 55 feature tests fail on the pin, and the 3 guard tests pass.", 5.5,
            [("1", L(".cnode .ev").filter(has=L("b", has_text="tests")).first)])
        go(pg, f"{base}/#/drun?sid={ss['pipeline']}&cp=006-mutants", ".cnode")
        say(pg, "The mutants step makes wrong solutions from the spec. Each mutant is a sub-step, with its compile and Docker run.", 6.5,
            [("1", L(".cnode details.cnode > summary").first), ("2", L(".cnode details.cnode > summary").nth(1))])

        # -- 3. Debug from here on a code step
        go(pg, f"{base}/#/drun?sid={ss['pipeline']}&cp=003-cases", ".cnode")
        pg.select_option("select[name=fromgate]", "recorded")
        say(pg, "Before you debug, choose how model calls behave: pause at each one, auto-send live, or test mode from this run's recording.", 7,
            [("1", L("select[name=fromgate]"))])
        say(pg, "Then click 'Debug from here' on the step.", 3.5, [("1", L(".srow.on button"))])
        pg.click(".srow.on button")
        pg.wait_for_selector(".topbar", timeout=60000)
        time.sleep(1)
        say(pg, "A new debug session opens, just before the step. The original run is never touched.", 5.5,
            [("1", L(".topbar .info"))])
        say(pg, "Step runs one step. Run to breakpoint and Run to first failure run several. Re-run step runs the selected step again.", 7,
            [("1", L(".topbar button", has_text="Step").first), ("2", L(".topbar button", has_text="Run to breakpoint")),
             ("3", L(".topbar button", has_text="Run to first failure")), ("4", L(".topbar button", has_text="Re-run step"))])
        say(pg, "Fork here branches a new session from a checkpoint. Compare shows what changed between two sessions.", 6,
            [("1", L(".topbar button", has_text="Fork")), ("2", L(".topbar a.btn", has_text="Compare"))])
        say(pg, "Letters show who produces each step's output: C code, S search, M model, H Harbor. Tick a box to set a breakpoint.", 7,
            [("1", L(".dleft .srow .rung").nth(1)), ("2", L(".dleft .srow .rung").nth(5)), ("3", L(".dleft .srow .rung").nth(9)),
             ("4", L(".dleft .srow input[type=checkbox]").first)])
        clear(pg)
        pg.click(".topbar button:has-text('Step')")
        wait_status(pg)
        time.sleep(1)
        say(pg, "Step. The cases step ran again in test mode and passed: 18 cases, 3 guards, 2 public, as in the run.", 6.5,
            [("1", L(".dleft .runs").first), ("2", L(".dcentre > dl.kv").first)])
        say(pg, "Inputs come from the checkpoint before the step, outputs from the one after. Any input can be edited, and the flow re-runs from there.", 7.5,
            [("1", L(".dcentre h3", has_text="Inputs")), ("2", L(".dcentre .vbox button", has_text="edit").first),
             ("3", L(".dcentre h3", has_text="Outputs"))])

        # -- 4. local flow, model calls, the gate
        go(pg, f"{base}/#/drun?sid={ss['local']}&cp=012-localflow.C3", ".cnode")
        say(pg, "This is factory generate with the local flow: one attempt on a fresh grid cell, calling a local model live.", 6.5,
            [("1", L("main h2 + p").first)])
        say(pg, "The attempt's steps are nested inside the command: brief, context, ideas, API, rules, cases, and on to the verdict.", 7,
            [("1", L(".dleft"))])
        mc = L(".cnode .ev").filter(has=L("b", has_text="model call")).first
        say(pg, "C3 failed: the model's test cases were not valid Python. Each call's prompt, response and the code's checks are kept.", 7.5,
            [("1", L(".srow.on")), ("2", mc.locator(".hd")), ("3", mc.locator(".bd > div").filter(has_text="checks").first)])
        pg.select_option("select[name=fromgate]", "pause")
        say(pg, "Now Debug from here in pause mode, then Step.", 3.5, [("1", L("select[name=fromgate]")), ("2", L(".srow.on button"))])
        pg.click(".srow.on button")
        pg.wait_for_selector(".topbar", timeout=60000)
        time.sleep(1)
        clear(pg)
        pg.click(".topbar button:has-text('Step')")
        t0 = time.time()
        while time.time() - t0 < 120 and not pg.query_selector(".dright .gbtn"):
            time.sleep(0.5)
        time.sleep(1)
        g = L(".dright")
        say(pg, "The session stops before the call is sent. You see the role, the model, the parameters and both prompts.", 6.5,
            [("1", L(".topbar .st")), ("2", g.locator("h3").first), ("3", g.locator(".params"))])
        say(pg, "Send live sends the call unchanged. Send edited sends your edited prompts and parameters.", 6,
            [("1", g.locator("button", has_text="Send live")), ("2", g.locator("button", has_text="Send edited")),
             ("3", g.locator("textarea").nth(1))])
        say(pg, "Use recorded answers with a past run's response to the same prompt. Use pasted answers with your own text.", 6.5,
            [("1", g.locator("button", has_text="Use recorded")), ("2", g.locator("button", has_text="Use pasted"))])
        say(pg, "Cancel step stops without sending anything. We cancel here.", 4.5,
            [("1", g.locator("button", has_text="Cancel step"))])
        clear(pg)
        pg.click(".dright button:has-text('Cancel step')")
        time.sleep(2)

        # -- 5. the Debug page: starts and options
        go(pg, base + "/#/debug", ".box")
        boxes = L("main .box")
        say(pg, "The Debug tab starts a session from scratch, three ways. These options apply to all three.", 6,
            [("1", boxes.nth(0))])
        say(pg, "The model gate, and 'skip Harbor validation', which saves about fifteen minutes per validation step.", 6,
            [("1", boxes.nth(0).locator("select")), ("2", boxes.nth(0).locator("label").nth(1))])
        say(pg, "One: from a spec, for the research pipeline. Pick an accepted, excluded, dev, golden or replay-commit spec.", 7,
            [("1", boxes.nth(1).locator("select"))])
        say(pg, "Tick --model to turn on Phase 3's model rung, for holes that bindings and search cannot fill.", 6,
            [("1", boxes.nth(1).locator("label"))])
        say(pg, "Two: from a grid cell of the local flow. Pick task type, area, rule kind, API surface and rule count.", 7,
            [("1", boxes.nth(2).locator("label").nth(0)), ("2", boxes.nth(2).locator("label").nth(1)),
             ("3", boxes.nth(2).locator("label").nth(2)), ("4", boxes.nth(2).locator("label").nth(3)),
             ("5", boxes.nth(2).locator("label").nth(4))])
        say(pg, "Tuning 'none' is Step 3b, 'cases' adds structured C3 cases, 'all' is the full Step 3c tuning. The seed fixes sampling.", 7.5,
            [("1", boxes.nth(2).locator("select").nth(5)), ("2", boxes.nth(2).locator("label").nth(5))])
        say(pg, "Start this cell, or let the planner choose the next cell.", 4.5,
            [("1", boxes.nth(2).locator("button").nth(0)), ("2", boxes.nth(2).locator("button").nth(1))])
        say(pg, "Three: from a past traced run, a local-flow attempt or a Phase 3 spec. Test mode replays its model answers in order.", 7.5,
            [("1", boxes.nth(3).locator("input")), ("2", boxes.nth(3).locator("select")), ("3", boxes.nth(3).locator("button"))])

        # -- 6. more research pipelines
        go(pg, f"{base}/#/drun?sid={ss['replay']}&cp=001-run", ".cnode")
        say(pg, "Research scripts are captured too. Here replay.py replays upstream commit 4271fe28 against its spec.", 6,
            [("1", L("main h2 + p").first)])
        say(pg, "Its target commit, the three replay sections with their Docker runs, and the verdict: encodable.", 6.5,
            [("1", L(".cnode .ev").filter(has_text="replay.target").first.locator(".hd")),
             ("2", L(".cnode details.cnode > summary").filter(has_text="replay").first),
             ("3", L(".cnode .ev").filter(has_text="replay.verdict").first.locator(".hd"))])
        go(pg, f"{base}/#/drun?sid={ss['phase3']}&cp=001-run", ".cnode")
        sub = L(".cnode details.cnode > summary").filter(has_text="model-rung").first
        if sub.count():
            sub.click()
            time.sleep(0.6)
        say(pg, "Phase 3: p3_repro.py asks the local model for the reference. Each round is recorded with the feedback sent back.", 7,
            [("1", L("main h2 + p").first), ("2", sub),
             ("3", L(".cnode .ev").filter(has=L(".hd > b", has_text="model.round")).first)])
        go(pg, f"{base}/#/drun?sid={ss['validate']}&cp=001-run", ".cnode")
        say(pg, "task validate: one sub-step per Harbor run, with a first attempt that hit an infrastructure error and was retried.", 7,
            [("1", L(".cnode details.cnode > summary").filter(has_text="harbor-run").first),
             ("2", L(".cnode details.cnode > summary").filter(has_text="harbor_infrastructure").first)])

        # -- 7. command line
        go(pg, (out / "cli.html").as_uri(), "#list")
        say(pg, "Everything is also on the command line, under 'repoforge sessions'.", 4.5, [("1", L("h1"))])
        for bid, text, secs in (
                ("list", "'sessions list' shows the newest sessions: captured runs and debug sessions.", 5),
                ("show", "'sessions show' lists every step of a run, and the command that re-runs each one.", 6),
                ("rerun", "'sessions rerun' is Debug from here on the command line, in test mode by default.", 6),
                ("verify", "'sessions verify' re-runs each step and checks it is captured, re-runnable and reproducible.", 6.5),
                ("du", "'sessions du' reports storage per run type. Content is stored once, compressed and redacted.", 6),
                ("gc", "'sessions gc' removes old untagged sessions. It is a dry run unless you pass --apply.", 6)):
            say(pg, text, secs, [("1", L(f"#{bid}")), ("2", L(f"#{bid}-out"))])

        # -- outro
        go(pg, (out / "end.html").as_uri(), "h1")
        say(pg, "Every step of every run: captured, re-runnable, verifiable. The full manual is in docs/debugger/manual.", 6)
        set_caption(pg, "")
        time.sleep(0.5)
        video = pg.video
        ctx.close()
        raw = Path(video.path())
        br.close()
    final = out / "raw.webm"
    if final.exists():
        final.unlink()
    raw.replace(final)
    srt(out / "subtitles.srt")
    print("video", final, "cues", len(CUES), f"length {CUES[-1][1]:.0f}s")
    return 0


if __name__ == "__main__":  # a tool
    raise SystemExit(main(sys.argv[1:]))
