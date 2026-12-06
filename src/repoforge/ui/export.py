"""``repoforge ui export``: a fully static snapshot of the product pages (Code Factory, Research).

The snapshot opens from the file system or GitHub Pages with no server: every API response the pages use is baked
into ``static/data.js`` (``window.RF_DATA``, keyed exactly as ``app.js``'s ``apiKey`` builds keys), and the source files
the pages link to are baked as ``p/file`` responses. "Run it" shows recorded runs only. The developer views need a
server and say so.

Before anything is written, everything that would be written goes through the secret scan
(``repoforge.trace.redact`` patterns: tunnel URLs, bearer tokens, API keys, password-like values, plus ``.env``-style
assignments of secret-named variables). Any hit fails the export and nothing is written. Model prompts and responses
are never baked (call logs and drafts are excluded); the one demo decision log is.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from repoforge.trace.redact import redact_text
from repoforge.ui import factory_data, product_api
from repoforge.ui import sources as S

STATIC = Path(__file__).resolve().parent / "static"
MAX_BYTES = 25 * 1024 * 1024
MAX_FILE = 400_000
SRC_KEYS = {"source", "src", "contract", "spec", "pipeline", "path", "diff_source", "instruction_source", "tests_source",
            "provenance_source", "harbor_source", "d7_source"}
EXCLUDE_SRC = re.compile(r"model-calls|/drafts/|^drafts/|prompt|\.env", re.I)
ENV_ASSIGN = re.compile(r"(?m)^[ \t]*(?:export[ \t]+)?[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*[ \t]*=[ \t]*['\"]?([^\s'\"#<>(]{8,})")
CODEISH = re.compile(r"[A-Za-z_][\w.\[\]()]*\)?")
EXTRA_SOURCES = ["MANUAL_EDITS.md", "KNOWN_LIMITATIONS.md", "README.md", "src/repoforge/ui/content/submission.yaml",
                 "src/repoforge/ui/content/glossary.yaml"]


class ExportError(RuntimeError):
    pass


def _enc(s: str) -> str:
    """application/x-www-form-urlencoded exactly as the browser's URLSearchParams serialises it."""
    out = []
    for b in s.encode("utf-8"):
        c = chr(b)
        if c.isascii() and (c.isalnum() or c in "*-._"):
            out.append(c)
        elif c == " ":
            out.append("+")
        else:
            out.append(f"%{b:02X}")
    return "".join(out)


def api_key(name: str, q: dict[str, str] | None = None) -> str:
    q = {k: v for k, v in (q or {}).items() if v not in (None, "")}
    return name + "?" + "&".join(f"{_enc(k)}={_enc(str(q[k]))}" for k in sorted(q))


def scan(text: str) -> int:
    """Secret-like values in ``text`` (0 means clean): every redaction pattern, plus .env-style assignments."""
    return redact_text(text)[1] + len(env_assignments(text))


def high_confidence(text: str) -> list[str]:
    """The high-confidence shapes only (tunnel URLs, bearer tokens, key headers with a literal value, known key
    prefixes, .env-style assignments of secret-named variables): what each hit looks like, cut to 12 characters.
    The generic ``name = value`` rule is left out (it flags ordinary code); a header whose value is a code
    expression (``self.key``) is code, not a secret."""
    from repoforge.trace.redact import _PATTERNS

    out = []
    for i, (pat, _r) in enumerate(_PATTERNS):
        if i == 4:
            continue
        for m in pat.finditer(text):
            val = m.groups()[-1] if m.groups() else m.group(0)
            if i == 3:
                val = text[m.end(2):m.end(2) + 80].split()[0].rstrip(",})") if m.lastindex and m.lastindex >= 2 else val
                if CODEISH.fullmatch(val or ""):
                    continue
            out.append(m.group(0)[:12])
    out += env_assignments(text)
    return out


QUOTED_SECRET = re.compile(r"(?i)\b\w*(?:api_?key|secret|password|passwd|token)\w*\s*[:=]\s*'([^'\s]{8,})'")


def env_assignments(text: str) -> list[str]:
    """``NAME_KEY=value`` lines, and ``name = '...'`` single-quoted values (which the trace redaction patterns do not
    cover), with a literal value: not an identifier, attribute or call, and containing a digit."""
    out = []
    for m in list(ENV_ASSIGN.finditer(text)) + list(QUOTED_SECRET.finditer(text)):
        v = m.group(1)
        if "." in v or "(" in v or not any(ch.isdigit() for ch in v):  # code (attribute, call) or a plain word
            continue
        out.append(m.group(0)[:12])
    return out


def scan_code(text: str) -> int:
    """For RepoForge's own shipped JS/CSS."""
    return len(high_confidence(text))


def scan_data(obj: Any, path: str = "") -> list[str]:
    """Every string in the baked data, decoded (not JSON-escaped), with all patterns; returns where hits are."""
    hits: list[str] = []
    if isinstance(obj, str):
        if scan(obj):
            hits.append(path or "(root)")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hits += scan_data(v, f"{path}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits += scan_data(v, f"{path}[{i}]")
    return hits


_HOME = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\"'\s]+((?:[\\/][^\\/\"'\s]*)*)")


def _home_paths(obj: Any) -> Any:
    """Local absolute paths name the user's machine: replace the home folder with ``~`` in every string."""
    if isinstance(obj, str):
        return _HOME.sub(lambda m: "~" + m.group(1).replace("\\", "/"), obj)
    if isinstance(obj, list):
        return [_home_paths(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _home_paths(v) for k, v in obj.items()}
    return obj


def _sources_in(obj: Any, out: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "secrets":  # the Submission tab's scan result names files with findings: never bake those
                continue
            if k in SRC_KEYS and isinstance(v, str) and v and " " not in v.split(":", 1)[-1][:200]:
                out.add(v)
            _sources_in(v, out)
    elif isinstance(obj, list):
        for x in obj:
            _sources_in(x, out)


def collect(include_secrets_check: bool = True) -> dict[str, Any]:
    """Every response the static pages read, keyed as the page will ask for it."""
    data: dict[str, Any] = {}

    def put(name: str, q: dict[str, str] | None = None) -> Any:
        fn = product_api.GET_ROUTES[name]
        v = fn(dict(q or {}), {})
        data[api_key(name, q)] = v
        return v

    content = put("p/content")
    metrics = put("p/metrics")
    tasks = put("p/tasks")
    for c in tasks["tasks"] + tasks["excluded"]:
        put("p/task", {"id": c["id"]})
    put("p/flow")
    for n in ("p/validation", "p/variation", "p/journey", "p/judging", "p/decision-log", "p/example"):
        put(n)
    put("p/submission")
    if include_secrets_check:
        put("p/submission", {"secrets": "1"})
    opts = put("p/run-options", {"static": "1"})
    for s in opts["specs"]:
        put("p/recorded", {"id": s["id"]})
    for q in ({"src": "research/phase5:docs/research/phase5/PHASE5_RESULTS.md", "section": "^Next phase"},
              {"src": "KNOWN_LIMITATIONS.md"}):
        try:
            put("p/doc", q)
        except (FileNotFoundError, ValueError):
            pass
    # the files the pages link to
    srcs: set[str] = set(EXTRA_SOURCES)
    _sources_in(data, srcs)
    for m in (metrics.get("metrics") or {}).values():
        if m.get("source"):
            srcs.add(str(m["source"]).split(" ")[0])
    for f in ("factory", "research"):
        for sec in content[f]["sections"]:
            for s in sec.get("sources") or []:
                for x in s.split(";"):
                    srcs.add(x.strip().split(" ")[0])
    for t in (content.get("glossary") or {}).get("terms") or []:
        if t.get("source"):
            srcs.add(t["source"])
    for c in tasks["tasks"] + tasks["excluded"]:
        cdir = c["contract"].rsplit("/", 1)[0]
        for f in ("instruction.md", "reference.diff"):
            srcs.add(f"{cdir}/{f}")
    files = 0
    for src in sorted(srcs):
        if not src or EXCLUDE_SRC.search(src) or "*" in src:
            continue
        try:
            put("p/file", {"src": src})
            files += 1
        except (FileNotFoundError, ValueError):
            continue
    data["__meta__"] = {"files": files}
    return data


def export(out: Path, *, include_secrets_check: bool = True) -> dict[str, Any]:
    out = Path(out)
    factory_data.clear()
    S.clear()
    data = collect(include_secrets_check)
    meta = data.pop("__meta__", {})
    body = json.dumps(_home_paths(json.loads(json.dumps(data, default=str))), ensure_ascii=False, separators=(",", ":"))
    data_js = "// Static snapshot of RepoForge's product pages (repoforge ui export). Generated; do not edit.\n" \
              "window.RF_DATA = " + body + ";\n"
    page = (STATIC / "index.html").read_text(encoding="utf-8").replace("<!--RF-TOKEN-->", "")
    page = page.replace("<title>RepoForge</title>", "<title>RepoForge (static snapshot)</title>")
    files: dict[str, str | bytes] = {"index.html": page, "static/data.js": data_js, ".nojekyll": ""}
    for f in sorted(STATIC.iterdir()):
        if f.is_file() and f.name not in ("index.html", "data.js"):
            files[f"static/{f.name}"] = f.read_bytes()
    hits: list[tuple[str, Any]] = []
    data_hits = scan_data(json.loads(body))
    if data_hits:
        hits.append(("static/data.js", f"{len(data_hits)} at " + ", ".join(data_hits[:5])))
    total = 0
    for rel, content in files.items():
        text = content if isinstance(content, str) else content.decode("utf-8", errors="replace")
        n = scan_code(text) if rel != "static/data.js" else 0
        if n:
            hits.append((rel, n))
        total += len(content.encode("utf-8") if isinstance(content, str) else content)
    if hits:
        raise ExportError("secret scan failed; nothing written: " + ", ".join(f"{r} ({n})" for r, n in hits))
    if total > MAX_BYTES:
        raise ExportError(f"export would be {total / 1e6:.1f} MB, over the {MAX_BYTES / 1e6:.0f} MB limit; nothing written")
    if out.exists():
        shutil.rmtree(out)
    for rel, content in files.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            p.write_text(content, encoding="utf-8", newline="\n")
        else:
            p.write_bytes(content)
    return {"out": out.as_posix(), "bytes": total, "responses": len(data), "files_baked": meta.get("files"),
            "secret_scan": "clean"}
