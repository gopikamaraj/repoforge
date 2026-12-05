"""Sequential queue: calibration then model x task runs. Resumable (skips runs with a saved summary).
Prints no URL/secret; run folders are scrubbed before anything is copied into evidence/."""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, "src"); sys.path.insert(0, "scripts/agents")
import run_one_lib as R
from repoforge.drafting.settings import load_settings

ROOT = Path(os.environ.get("AG_ROOT", "docs/research/agents/evidence/runs"))
CONFIG = os.environ.get("AG_CONFIG", "docs/research/agents/config/mswea-native.yaml")
OUT = Path(sys.argv[1])           # raw run folders (outside repo)
MODELS = sys.argv[2].split(",")
ATTEMPT = sys.argv[3] if len(sys.argv) > 3 else "1"
TASKS = {"max-uses": "research-ir/click-max-uses", "envvar-first": "research-ir/click-envvar-first",
         "trim-value-min-size-value-regex": "specgen/click-trim-value-min-size-value-regex",
         "variadic-min": "research-ir/click-variadic-min", "all-or-none": "research-ir/click-all-or-none",
         "format-test-result": "generated/click-format-test-result"}
s = load_settings({}, env_file=Path(os.environ.get("REPOFORGE_ENV_FILE", ".env"))).settings
if s.ollama_base_url2 is None:
    sys.exit("OLLAMA_BASE_URL2 is not set: put it in .env or point REPOFORGE_ENV_FILE at a file that has it")
URL = s.ollama_base_url2.get_secret_value().rstrip("/")
HOST = re.escape(URL.split("//")[1].split("/")[0])
def scrub(txt): return re.sub(r"https?://" + HOST + r"[^\s\"\<>']*", "https://host#4b67dd84", txt).replace(URL, "https://host#4b67dd84").replace(URL.split("//")[1].split("/")[0], "host#4b67dd84")

def harvest(rid, jobdir, secs):
    trial = next(p for p in Path(jobdir).glob("*/*") if p.is_dir() and (p / "result.json").exists())
    r = json.loads((trial / "result.json").read_text(encoding="utf-8"))
    vr = (r.get("verifier_result") or {}).get("rewards") or {}
    ex = r.get("exception_info"); exit_reason = "submitted"
    steps = None
    tj = trial / "agent/mini-swe-agent.trajectory.json"
    if tj.exists():
        t = json.loads(tj.read_text(encoding="utf-8")); steps = t["info"].get("model_stats", {}).get("api_calls"); exit_reason = t["info"].get("exit_status") or "?"
    if ex: exit_reason = ex.get("exception_type")
    diff = trial / "verifier/agent.diff"; d = diff.read_text(encoding="utf-8", errors="replace") if diff.exists() else ""
    files = sorted(set(re.findall(r"^diff --git a/(\S+)", d, re.M)))
    ar = r.get("agent_result") or {}
    summ = {"run": rid, "reward": vr.get("reward"), "feature_passed": vr.get("feature_passed"), "feature_total": vr.get("feature_total"),
            "regression_failed": vr.get("regression_failed"), "guards_failed": vr.get("guards_failed"), "steps": steps, "wall_s": round(secs),
            "tokens_in": ar.get("n_input_tokens"), "tokens_out": ar.get("n_output_tokens"), "exit": exit_reason,
            "patch_bytes": len(d.encode()), "files": files, "edits_outside_repo": "not observable beyond /app diff"}
    logf = trial / "agent/mini-swe-agent.txt"
    n52 = len(re.findall(r"Error code:? 52\d", logf.read_text(encoding="utf-8", errors="replace"))) if logf.exists() else 0
    summ["http_52x"] = n52
    if (n52 >= 2 and exit_reason != "Submitted") or (not steps and ex):
        summ.update(exit="infra-error", reward=None, harness_exit=exit_reason)
    if tj.exists():  # largest single request, to flag runs that reached the context size
        summ["max_prompt_tokens"] = max([(((m.get("extra") or {}).get("response") or {}).get("usage") or {}).get("prompt_tokens") or 0 for m in t["messages"]], default=0)
    dst = ROOT / rid; dst.mkdir(parents=True, exist_ok=True)
    (dst / "summary.json").write_text(json.dumps(summ, indent=1))
    for f in ["verifier/agent.diff", "verifier/feature-junit.xml", "verifier/regression-pytest.txt", "verifier/feature-pytest.txt", "verifier/reward.json",
              "agent/mini-swe-agent.trajectory.json", "agent/mini-swe-agent.txt", "exception.txt"]:
        p = trial / f
        if p.exists() and p.stat().st_size < 8_000_000:
            (dst / p.name).write_text(scrub(p.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
    return summ

def go(rid, task, agent_args):
    if rid not in os.environ.get("AG_ONLY", rid).split(","): return
    done = ROOT / rid / "summary.json"
    if done.exists() and json.loads(done.read_text())["exit"] != "infra-error": print("skip", rid); return
    jd = OUT / rid
    if jd.exists(): jd.rename(OUT / f"{rid}.old{int(time.time())}")  # never harvest an earlier trial
    secs = R.run(task, jd, agent_args, URL)
    try: print(json.dumps(harvest(rid, jd, secs)), flush=True)
    except Exception as e: print("harvest failed", rid, type(e).__name__, e, flush=True)
    subprocess.run(["git", "add", "-A", "docs/research/agents"]); subprocess.run(["git", "commit", "-qm", f"agents: run {rid}\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"])

if "calib" in sys.argv[2:3]:
    for a in ("oracle", "nop"): go(f"calib-{a}-max-uses", "tasks/" + TASKS["max-uses"], ["-a", a])
    sys.exit()
for task_id, path in TASKS.items():
    if task_id not in os.environ.get("AG_TASKS", task_id).split(","): continue
    for m in MODELS:
        go(f"{task_id}__{m.replace(':','-')}__a{ATTEMPT}", "tasks/" + path,
           ["-a", "mini-swe-agent", "-m", "ollama_chat/" + m, "--ak", "version=2.4.6", "--ak", "config_file=" + CONFIG,
            "--ae", "OLLAMA_API_BASE=" + URL, "--ae", "MSWEA_API_KEY=ollama",
            "--ae", "UV_PYTHON_DOWNLOADS=automatic", "--agent-timeout-multiplier", os.environ.get("AG_TIMEOUT_MULT", "0.6667")])
