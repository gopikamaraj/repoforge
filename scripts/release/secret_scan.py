"""Release Stage 5.2: a standard-library regex scan for secrets, in the working tree or in a ref's whole history.

Categories:
- ``tunnel_url``: public tunnel hosts (trycloudflare, ngrok, localtunnel, serveo, localhost.run, bore, pinggy);
- ``token``: provider token shapes (GitHub, GitLab, OpenAI, Anthropic, Google API keys, Slack, AWS, Hugging Face,
  Stripe, npm), JWTs and private-key blocks;
- ``env_assignment``: ``.env``-style assignments of a secret-named variable to a non-empty, non-placeholder value;
- ``personal_path``: absolute paths that name a user's home folder (``C:\\Users\\<name>``, ``/c/Users/<name>``,
  ``/home/<name>``, ``/Users/<name>``).

A match is reported by file (and commit, for history), category, line number and a redacted preview: the first four
characters of the match, then its length. The secret itself is never printed.

    python scripts/release/secret_scan.py tree <dir> [--json out.json]
    python scripts/release/secret_scan.py history <ref> [--json out.json]
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "tunnel_url": [re.compile(r"[a-z0-9-]+\.(?:trycloudflare\.com|ngrok(?:-free)?\.(?:io|app|dev)|loca\.lt|"
                              r"serveo\.net|lhr\.life|localhost\.run|bore\.pub|pinggy\.(?:io|link))", re.I)],
    "token": [
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
        re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b"), re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}\b"),
        re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
        re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}\b"), re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"),
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    ],
    "env_assignment": [re.compile(
        r"^[ \t]*(?:export[ \t]+)?[A-Z0-9_]*(?:API_KEY|APIKEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*"
        r"[ \t]*[=:][ \t]*['\"]?(?![ \t]*$)(?!<|\$\{|\$\(|your|xxx|changeme|example|dummy|none|null|false|true|redacted|\*)"
        r"[A-Za-z0-9_\-./+=]{12,}", re.M)],
    "personal_path": [re.compile(r"(?:[A-Za-z]:[\\/]{1,2}|/[a-z]/)Users[\\/]{1,2}(?!Public\b|Default\b|runner\b|"
                                 r"<|\{|\$|USER\b|you\b|name\b|me\b)[A-Za-z0-9._-]+", re.I),
                      re.compile(r"(?<![\w.])/home/(?!runner\b|user\b|<|\{|\$)[a-z0-9._-]+\b"),
                      re.compile(r"(?<![\w.:])/Users/(?!Shared\b|<|\{|\$|runner\b)[A-Za-z0-9._-]+\b")],
}
SKIP_DIRS = {".git", ".venv", ".hypothesis", ".mypy_cache", ".ruff_cache", "dist", "node_modules", "__pycache__", ".lake", ".repoforge", "workspace", ".pytest_cache"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".tar", ".woff", ".woff2", ".mp4",
              ".webm", ".pyc", ".olean", ".ilean", ".exe", ".dll", ".so", ".db", ".sqlite"}


def redact(s: str) -> str:
    return f"{s[:4]}…({len(s)} chars)"


def scan_text(text: str) -> list[tuple[str, int, str]]:
    out = []
    for cat, pats in PATTERNS.items():
        for p in pats:
            for m in p.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                out.append((cat, line, redact(m.group(0).strip())))
    return out


def scan_tree(root: Path) -> list[dict]:
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            p = Path(dirpath) / fn
            if fn == ".git" and p.parent == root:  # a worktree's .git file points at the shared repository
                continue
            if p.suffix.lower() in BINARY_EXT or fn == ".env":
                if fn == ".env":
                    hits.append({"file": p.relative_to(root).as_posix(), "category": "env_file", "line": 0,
                                 "preview": "a .env file is present (not read)"})
                continue
            try:
                data = p.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:4096]:
                continue
            text = data.decode("utf-8", errors="replace")
            for cat, line, prev in scan_text(text):
                hits.append({"file": p.relative_to(root).as_posix(), "category": cat, "line": line, "preview": prev})
    return hits


def scan_history(ref: str) -> list[dict]:
    """Every added line of every commit reachable from ``ref`` (``git log -p``), plus every path ever named .env."""
    hits = []
    proc = subprocess.Popen(["git", "log", "-p", "--no-color", "--no-ext-diff", "-U0", "--format=@@COMMIT %H", ref],
                            stdout=subprocess.PIPE)
    commit, path, lineno = "", "", 0
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.decode("utf-8", errors="replace").rstrip("\n")
        if line.startswith("@@COMMIT "):
            commit = line[9:]
            continue
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        if line.startswith("@@ "):
            m = re.search(r"\+(\d+)", line)
            lineno = int(m.group(1)) - 1 if m else 0
            continue
        if line.startswith("+") and not line.startswith("+++"):
            lineno += 1
            for cat, _l, prev in scan_text(line[1:]):
                hits.append({"commit": commit[:12], "file": path, "category": cat, "line": lineno, "preview": prev})
    proc.wait()
    names = subprocess.run(["git", "log", "--all", "--name-only", "--format=", ref], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stdout.split("\n")
    for n in sorted(set(names)):
        if n and Path(n).name == ".env":
            hits.append({"commit": "", "file": n, "category": "env_file", "line": 0,
                         "preview": "a file named .env was committed"})
    return hits


def main() -> None:
    mode, target = sys.argv[1], sys.argv[2]
    hits = scan_tree(Path(target)) if mode == "tree" else scan_history(target)
    by = Counter(h["category"] for h in hits)
    files = Counter((h["category"], h["file"]) for h in hits)
    summary = {"mode": mode, "target": target, "hits": len(hits), "by_category": dict(by),
               "files_by_category": {c: sorted({f for (cc, f) in files if cc == c}) for c in by}}
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(
            json.dumps({"summary": summary, "hits": hits}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "files_by_category"}, indent=1))
    for c, fs in summary["files_by_category"].items():
        print(f"{c}: {len(fs)} files, e.g. {fs[:5]}")


if __name__ == "__main__":
    main()
