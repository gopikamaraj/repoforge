r"""Release: redact a log before it is published. Replaces the given folders (every spelling: POSIX, Windows, short
8.3 names, JSON-escaped) and any other ``<drive>:\Users\<name>`` or ``/c/Users/<name>`` prefix with placeholders.

    python scripts/release/redact_log.py <log> <work folder> <home folder> [<home folder> ...]
"""
import os, re, subprocess, sys
log, work, *homes = sys.argv[1:]
def spellings(p):
    out = {p}
    for flag in ("-w", "-m", "-u"):
        try:
            out.add(subprocess.run(["cygpath", flag, p], capture_output=True, text=True).stdout.strip())
        except OSError:
            pass
    for q in list(out):
        try:
            out.add(os.path.realpath(q))
        except OSError:
            pass
    return {s for s in out if s and len(s) > 3}
subs = [(s, "<clean folder>") for s in spellings(work)] + [(s, "<home>") for h in homes if h for s in spellings(h)]
text = open(log, encoding="utf-8", errors="replace").read()
for s, to in sorted(subs, key=lambda x: -len(x[0])):
    text = re.sub(re.escape(s), to, text, flags=re.I)
    text = re.sub(re.escape(s.replace("\\", "\\\\")), to, text, flags=re.I)  # JSON-escaped Windows paths
text = re.sub(r"(?i)\b[a-z]:(\\\\|\\|/)+users(\\\\|\\|/)+[^\\/\s\"':]+", "<home>", text)  # any other spelling (8.3)
text = re.sub(r"(?i)/(c|d)/users/[^/\s\"':]+", "<home>", text)
open(log, "w", encoding="utf-8", newline="\n").write(text)
