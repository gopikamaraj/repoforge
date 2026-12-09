"""The harness that runs inside the sandbox (this file's text is mounted read-only at ``/h/harness.py``).

It loads the plug-in's modules from ``/op`` and the job from ``/h/job.json``, and prints one JSON line:
laws (Hypothesis, derandomised, no database), totality and determinism, the Gate A cases, the mutants, the derived
cases, and the seeded inputs and outputs the Lean check compares against.
"""

HARNESS = r'''
import importlib.util, json, sys, traceback

def load(name):
    spec = importlib.util.spec_from_file_location("op_" + name, "/op/" + name + ".py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def norm(x):
    return json.dumps(x, sort_keys=True)

def main():
    job = json.load(open("/h/job.json", encoding="utf-8"))
    out = {"ok": True}
    try:
        sem = load("semantics"); laws = load("laws"); cases = load("cases"); mut = load("mutants")
    except Exception as e:
        print(json.dumps({"ok": False, "stage": "import", "error": traceback.format_exc()[-800:]})); return
    from hypothesis import given, settings, HealthCheck
    st_args, st_vals = getattr(laws, "ARGS", None), getattr(laws, "VALUES", None)
    if st_args is None or st_vals is None:
        print(json.dumps({"ok": False, "stage": "laws", "error": "laws.py must define ARGS and VALUES strategies"})); return
    cfg = settings(max_examples=job["examples"], database=None, derandomize=True, deadline=None,
                   suppress_health_check=list(HealthCheck))
    law_res = {}
    def make(fn):
        count = [0]
        @cfg
        @given(st_args, st_vals)
        def t(a, v):
            count[0] += 1
            try:
                fn(sem.evaluate, a, v)
            except ValueError:
                pass
        return t, count
    for name in sorted(n for n in dir(laws) if n.startswith("law_")):
        t, count = make(getattr(laws, name))
        try:
            t(); law_res[name] = {"ok": True, "examples": count[0]}
        except Exception as e:
            law_res[name] = {"ok": False, "examples": count[0], "error": (type(e).__name__ + ": " + str(e))[:400]}
    out["laws"] = law_res
    samples, problems = [], []
    @cfg
    @given(st_args, st_vals)
    def total(a, v):
        try:
            r1 = sem.evaluate(a, v)
        except ValueError:
            samples.append((a, v, None)); return
        except Exception as e:
            problems.append("not total: " + type(e).__name__ + ": " + str(e)[:200] + " for " + repr((a, v))[:200]); return
        r2 = sem.evaluate(a, v)
        if norm(r1) != norm(r2):
            problems.append("not deterministic for " + repr((a, v))[:200])
        samples.append((a, v, r1))
    try:
        total()
    except Exception as e:
        problems.append("generation failed: " + type(e).__name__ + ": " + str(e)[:300])
    out["totality"] = {"examples": len(samples), "problems": problems[:10], "rejected": sum(1 for s in samples if s[2] is None)}
    gate = []
    for c in job["cases"]:
        try:
            got = sem.evaluate(c["args"], c["value"])
            ok = norm(got) == norm(c["expected"])
        except ValueError as e:
            got, ok = "ValueError: " + str(e)[:100], c["expected"] == "ValueError"
        except Exception as e:
            got, ok = type(e).__name__ + ": " + str(e)[:100], False
        gate.append({"item": c["item"], "ok": ok, "got": got if isinstance(got, (str, int, float, bool, list, dict, type(None))) else repr(got)})
    out["gate"] = gate
    killed, mutants = 0, []
    for c in job["cases"][:20]:
        try:
            ms = mut.mutants(c["args"])
        except Exception as e:
            mutants.append({"error": str(e)[:200]}); break
        for kind, breaks, new_args in ms[:6]:
            try:
                diff = norm(sem.evaluate(new_args, c["value"])) != norm(sem.evaluate(c["args"], c["value"]))
            except Exception:
                diff = True
            killed += diff
            mutants.append({"kind": kind, "breaks": breaks, "killed_on": c["item"] if diff else None})
        break
    out["mutants"] = {"count": len(mutants), "killed": killed, "detail": mutants[:12]}
    try:
        der = cases.derive(job["cases"][0]["args"]) if job["cases"] else []
        out["derived"] = {"count": len(der)}
    except Exception as e:
        out["derived"] = {"error": str(e)[:200]}
    out["lean_inputs"] = [[a, v, r] for a, v, r in samples if r is not None][:job["lean_n"]]
    print(json.dumps(out, default=repr))

main()
'''
