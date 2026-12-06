import ctypes, os, subprocess, time
from pathlib import Path
class MS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_ulong), ("ml", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tpf", "apf", "tv", "av", "ae")]
def free_gb():
    m = MS(); m.l = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2**30
def running(): return subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
def run(task, out, agent_args, url):
    while running(): print("waiting: containers running", flush=True); time.sleep(120)
    while free_gb() < 2: print(f"waiting: free RAM {free_gb():.2f} GB", flush=True); time.sleep(300)
    cmd = ["harbor", "run", "-p", task, *agent_args, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
    Path(out).mkdir(parents=True, exist_ok=True)
    Path(out, "run.log").write_text((r.stdout + r.stderr).replace(url, "https://host#4b67dd84"), encoding="utf-8")
    return time.time() - t  # Harbor job time only, without the Docker/RAM wait
