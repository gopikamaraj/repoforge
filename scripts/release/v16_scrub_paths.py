"""Replace the local home-directory prefix in Harbor's saved job metadata (config/lock/result/trial.log) with <HOME>.
Only paths change; rewards, counts, timings and test output are untouched. Usage: v16_scrub_paths.py <dir>..."""
import re, sys
from pathlib import Path
SEP = r"(?:\\\\|\\|/)+"
PAT = re.compile(r"(?i)(?:file:///)?[A-Z]:" + SEP + "Users" + SEP + r"""[^\\/"'\s]+""")
def scrub(p: Path) -> bool:
    try:
        s = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False
    t = PAT.sub("<HOME>", s)
    if t != s:
        p.write_text(t, encoding="utf-8", newline="")
        return True
    return False
if __name__ == "__main__":
    n = sum(scrub(f) for d in sys.argv[1:] for f in Path(d).rglob("*") if f.is_file() and "artifacts/app" not in f.as_posix())
    print("scrubbed", n, "files")
