"""Run one Harbor mini-swe-agent attempt against a local Ollama model. Prints no URL/secret.
usage: run_one.py <model_tag> <task_dir> <out_dir> [env_file]   (env_file defaults to $REPOFORGE_ENV_FILE, else .env)"""
import ctypes, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, "src")
from repoforge.drafting.settings import load_settings

class MS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_ulong), ("ml", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
        ("tp", "ap", "tpf", "apf", "tv", "av", "ae")]

def free_gb():
    m = MS(); m.l = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2**30

def running():
    return subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()

model, task, out = sys.argv[1:4]
envf = Path(sys.argv[4] if len(sys.argv) > 4 else os.environ.get("REPOFORGE_ENV_FILE", ".env"))
while running():
    print("waiting: containers running", flush=True); time.sleep(120)
while free_gb() < 2:
    print(f"waiting: free RAM {free_gb():.2f} GB", flush=True); time.sleep(300)
s = load_settings({}, env_file=envf).settings
url = s.ollama_base_url.get_secret_value().rstrip("/")
cmd = ["harbor", "run", "-p", task, "-a", "mini-swe-agent", "-m", "openai/" + model, "-k", "1", "-o", out,
       "--no-delete", "-y", "--ak", "version=2.4.6", "--ak", "config_file=docs/research/agents/config/mswea-shared.yaml",
       "--agent-timeout-multiplier", "0.6667",
       "--ae", "OPENAI_BASE_URL=" + url + "/v1", "--ae", "OPENAI_API_BASE=" + url + "/v1", "--ae", "MSWEA_API_KEY=ollama",
       "--ae", "OPENAI_API_KEY=ollama", "--ae", "UV_PYTHON_DOWNLOADS=automatic"]
t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**__import__("os").environ, "PYTHONUTF8": "1"})
log = (r.stdout + r.stderr).replace(url, "https://host#b90abf28")
Path(out).mkdir(parents=True, exist_ok=True); Path(out, "run.log").write_text(log, encoding="utf-8")
print("exit", r.returncode, f"{time.time()-t:.0f}s"); print(log[-1500:])
