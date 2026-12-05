"""Stage 0: static compliance audit of every package in tasks/ against the Track 1 guide."""
import json, re, sys
from pathlib import Path
import tomllib

root = Path(__file__).resolve().parents[2]
man = json.loads((root / "tasks/MANIFEST.json").read_text())
rows = []
for t in man["tasks"]:
    p = root / t["path"]
    if not (p / "task.toml").is_file():
        continue
    toml = tomllib.loads((p / "task.toml").read_text(encoding="utf-8"))
    md = toml.get("metadata", {})
    base = md.get("repo_commit", "")
    ttype = md.get("task_type", "?")
    ft = p / "tests/feature_tests.txt"
    feats = [l.strip() for l in ft.read_text().splitlines() if l.strip()] if ft.is_file() else []
    nop = None
    # nop feature passes recorded in evidence summary (feature tests passing at base)
    sc = (p / "tests/score.py").read_text() if (p / "tests/score.py").is_file() else ""
    binary = "reward = int(" in sc or not sc
    src = "".join(f.read_text(errors="ignore") for f in (p / "tests").glob("test_feature*") if f.is_file())
    net = any(w in src for w in ("urllib", "requests.", "socket.create_connection", "fetch(", "http://", "https://"))
    rows.append({
        "path": t["path"], "repo": md.get("repo_url"), "type": ttype,
        "base_commit_40hex": bool(re.fullmatch(r"[0-9a-f]{40}", base)),
        "base_commit_key": "base_commit" in md or "base_commit" in toml,
        "licence_field": any(k in md or k in toml for k in ("license", "licence")),
        "fail_to_pass.json": (p / "tests/fail_to_pass.json").is_file(),
        "pass_to_pass.json": (p / "tests/pass_to_pass.json").is_file(),
        "reward_formula": "binary 0/1" if binary else "other",
        "feature_tests": len(feats),
        "feature_test_net_hint": net,
        "bugfix_or_modified_start": ttype == "bugfix" or "bug-" in t["path"],
        "one_repo_click": md.get("repo_url") == "https://github.com/pallets/click",
    })
out = root / "docs/release/evidence/v16/00-compliance-audit.json"
out.write_text(json.dumps(rows, indent=1))
cols = ["path", "type", "base_commit_key", "base_commit_40hex", "licence_field", "fail_to_pass.json", "pass_to_pass.json", "reward_formula", "bugfix_or_modified_start", "one_repo_click", "feature_test_net_hint"]
print("|" + "|".join(cols) + "|"); print("|" + "---|" * len(cols))
for r in rows:
    print("|" + "|".join(str(r[c]) for c in cols) + "|")
