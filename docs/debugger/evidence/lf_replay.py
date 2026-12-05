"""Stage 5.2: replay the recorded Step 3c attempt a04 through the stepper (a debug session in test mode: the gate
answers with a04's recorded responses, in order, and stops if a prompt differs), then compare with the recording.

usage (cwd = repoforge-debug): python lf_replay.py <scratch dir>
"""
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

S = Path(sys.argv[1])
LF = Path("../repoforge-localflow").resolve()
RUN = LF / "drafts" / "20261126T132954Z-generate-079ead"
ATT = "a04"
out = S / "lf"
out.mkdir(parents=True, exist_ok=True)
roots = out / "contracts-at-start"
if not roots.exists():
    shutil.copytree(LF / "workspace" / "measure-contracts", roots)
    shutil.rmtree(roots / "generated" / "format-help-list")  # written by a04 itself, so absent when it started

from repoforge.stepper.session import Session  # noqa: E402

earlier = []
for a in sorted(RUN.glob("a[0-9]*")):
    if a.name >= ATT:
        break
    tid = json.loads((a / "attempt.json").read_text(encoding="utf-8")).get("task_id")
    if tid:
        earlier.append(tid)
brief = json.loads((RUN / ATT / "brief.json").read_text(encoding="utf-8"))
app = {"root": Path(".repoforge/sessions"), "data_dir": Path(".repoforge"), "trace_dir": Path(".repoforge/traces")}
opts = {"gate_mode": "recorded", "skip_validation": False,
        "recorded_unit": f"localflow-tuned-{RUN.name}:{ATT}",
        "recorded_attempt": {"run_dir": RUN.as_posix(), "attempt": ATT},
        "seed": 5, "tuning": "all", "idea_candidates": 8, "code_model": None, "extra_existing_ids": earlier,
        "clone": (LF / "workspace" / "click").as_posix(), "contract_roots": [roots.as_posix()],
        "examples_root": (LF / "drafts").as_posix()}
s = Session.create(app, "localflow", {"kind": "trace", "unit_id": opts["recorded_unit"], "brief": brief,
                                      "attempt_id": ATT}, options=opts)
print("session", s.sid, "earlier task ids", earlier, flush=True)
t0 = time.time()
s.start("breakpoint")  # no breakpoints: run to the end
s.wait(6 * 3600)
v = s.view()
print("status", v["status"], "exit", v["exit_code"], f"{time.time() - t0:.0f}s", v["message"][:500], flush=True)
(out / "session.txt").write_text(s.sid + "\n", encoding="utf-8")
for t in v["timeline"]:
    print(f"  #{t['n']} {t['step']} {t['status']} {t['reason_code'] or ''} {str(t['reason_text'] or '')[:160]}")
