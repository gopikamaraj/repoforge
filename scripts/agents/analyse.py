"""Build the Stage 4 tables from saved evidence. Prints Markdown; run from the repo root.
usage: python scripts/agents/analyse.py"""
import ast, collections, glob, json, re, xml.etree.ElementTree as ET
from pathlib import Path

E = Path("docs/research/agents/evidence")
TASKS = {"max-uses": "research-ir/click-max-uses", "envvar-first": "research-ir/click-envvar-first",
         "trim-value-min-size-value-regex": "specgen/click-trim-value-min-size-value-regex",
         "variadic-min": "research-ir/click-variadic-min", "all-or-none": "research-ir/click-all-or-none",
         "format-test-result": "generated/click-format-test-result"}
MODELS = {"qwen3-coder-30b": "qwen3-coder:30b", "devstral-small-2-24b": "devstral-small-2:24b", "gemma4-31b": "gemma4:31b"}


def load(folder):
    out = []
    for p in sorted(glob.glob(str(E / folder / "*__*" / "summary.json"))):
        s = json.loads(Path(p).read_text())
        s["task"], s["model"], s["att"] = s["run"].split("__")
        s["dir"] = Path(p).parent
        out.append(s)
    return [s for s in out if s["model"] in MODELS]


def failure_class(s):
    if s["reward"] == 1:
        return "solved"
    if not s["patch_bytes"]:
        return "no patch"
    if s["regression_failed"] >= 2434:
        return "breaks the package (whole regression suite fails)"
    if s["feature_passed"] == s["feature_total"] and s["regression_failed"]:
        return "all feature tests pass, breaks existing tests"
    if s["regression_failed"]:
        return "incomplete feature and breaks existing tests"
    return "incomplete feature"


def rules_of(task):
    tree = ast.parse(Path("tasks", TASKS[task], "tests/test_feature.py").read_text(encoding="utf-8"))
    out = {}
    for f in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        tags = [tuple(a.value for a in d.args[:2]) for d in f.decorator_list
                if isinstance(d, ast.Call) and getattr(d.func, "id", "") == "rule"]
        if tags:
            out[f.name] = tags
    return out


def cases(s):
    """test function name -> passed?  (a test fails if any of its JUnit entries fails or errors)"""
    res = {}
    for c in ET.parse(s["dir"] / "feature-junit.xml").getroot().iter("testcase"):
        name = c.get("name").split("[")[0]
        res[name] = res.get(name, True) and c.find("failure") is None and c.find("error") is None
    return res


def cell(s):
    if s is None:
        return "-"
    return f"{s['reward']:.2f} ({s['feature_passed']}/{s['feature_total']})"


runs = load("runs")
by = {(s["task"], s["model"], s["att"]): s for s in runs}
cols = [("qwen3-coder-30b", "a1"), ("qwen3-coder-30b", "a2"), ("devstral-small-2-24b", "a1"),
        ("devstral-small-2-24b", "a2"), ("gemma4-31b", "a1")]
print(f"counted runs: {len(runs)}\n")
print("| Task | " + " | ".join(f"{MODELS[m]} {a}" for m, a in cols) + " | task mean |")
print("|---" * (len(cols) + 2) + "|")
for t in TASKS:
    rs = [s["reward"] for s in runs if s["task"] == t]
    print(f"| {t} | " + " | ".join(cell(by.get((t, m, a))) for m, a in cols) + f" | {sum(rs)/len(rs):.2f} |")

print("\n| Model | runs | full solves | tasks solved at least once | mean reward | exits | largest request | runs over 30,000 tokens |")
print("|---|---|---|---|---|---|---|---|")
for m, name in MODELS.items():
    v = [s for s in runs if s["model"] == m]
    mx = []
    for s in v:
        tj = json.loads((s["dir"] / "mini-swe-agent.trajectory.json").read_text(encoding="utf-8"))
        mx.append(max((((x.get("extra") or {}).get("response") or {}).get("usage") or {}).get("prompt_tokens") or 0 for x in tj["messages"]))
    print(f"| {name} | {len(v)} | {sum(s['reward']==1 for s in v)} | {len({s['task'] for s in v if s['reward']==1})}/6 | "
          f"{sum(s['reward'] for s in v)/len(v):.2f} | {dict(collections.Counter(s['exit'] for s in v))} | {max(mx)} | {sum(x>30000 for x in mx)} |")

print("\n## Per run\n\n| Run | reward | features | regressions failed | guards failed | steps | job s | tokens in/out | exit | patch bytes | files |")
print("|---" * 11 + "|")
for s in runs:
    print(f"| {s['run']} | {s['reward']:.2f} | {s['feature_passed']}/{s['feature_total']} | {s['regression_failed']} | {s['guards_failed']} | "
          f"{s['steps']} | {s['wall_s']} | {s['tokens_in']}/{s['tokens_out']} | {s['exit']} | {s['patch_bytes']} | {', '.join(s['files']) or '-'} |")

print("\n## Failure classes (counted runs)\n\n| Class | " + " | ".join(MODELS.values()) + " |\n|---|---|---|---|")
fc = collections.Counter((failure_class(s), s["model"]) for s in runs)
for c in sorted({k[0] for k in fc}):
    print(f"| {c} | " + " | ".join(str(fc.get((c, m), 0)) for m in MODELS) + " |")

print("\n## Per-rule misses\n")
print("Only runs whose package still loads and that did not fully pass the feature tests. 'k/n' = failed tagged tests / tagged tests; a test with two tags counts for both.\n")
for s in runs:
    if s["regression_failed"] >= 2434 or not s["patch_bytes"] or s["feature_passed"] == s["feature_total"]:
        continue
    tags, res = rules_of(s["task"]), cases(s)
    tot, bad = collections.Counter(), collections.Counter()
    for name, ok in res.items():
        for tag in tags.get(name, []):
            tot[tag] += 1
            bad[tag] += not ok
    if not tot:
        print(f"- {s['run']}: no rule markers on this task")
        continue
    print(f"- {s['run']}: " + ", ".join(f"{a}/{b} {bad[(a, b)]}/{tot[(a, b)]}" for a, b in sorted(tot) if bad[(a, b)]))

for folder, title in (("followup-120steps", "Follow-up: 120 steps, 32k (exploratory, not counted)"),
                      ("followup-120steps-64k", "Follow-up: 120 steps, 64k (exploratory, not counted)")):
    print(f"\n## {title}\n\n| Run | counted first attempt | follow-up | steps | exit | largest request |\n|---|---|---|---|---|---|")
    for s in load(folder):
        print(f"| {s['task']} / {MODELS[s['model']]} | {cell(by.get((s['task'], s['model'], 'a1')))} | {cell(s)} | {s['steps']} | {s['exit']} | {s.get('max_prompt_tokens')} |")
