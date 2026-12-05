"""v1.6 variant of validate_set.py (V16-D4): build twice, validate build 1 only (build 2 is proven identical by files and
image trees), then run the official nop and oracle commands of the Participant Guide, rule 5.

Original docstring: build every task in the submission set twice, validate both builds in Harbor, ship build 1.

For each task (``tasks/set.json``):

1. ``repoforge task build <contract>`` twice, into two temporary folders. The build calibrates the package in
   Docker: the baseline (the pin with no patch) must pass the regression suite, which is the matrix's baseline row.
2. Compare the two builds (``scripts/research/p5_build_twice.py``, P5-D16): (a) package files byte for byte, and
   ``repoforge-build.json`` minus its volatile fields; (b) both images' file trees by content; (c) the Harbor
   verdicts and every run's reward.
3. ``repoforge task validate`` on both: oracle (reward 1), nop (0), every wrong patch (0), oracle repeat (1). The
   evidence goes to ``evidence/validation/<task>/build1`` and ``build2``; the oracle and nop verifier logs of
   build 1 are copied out as plain files (``oracle-*.txt``, ``nop-*.txt``) next to them.
4. Build 1 replaces the shipped package under ``tasks/<dir>/``.

A Docker failure is waited out and retried (at most twice); a task whose last try still failed on infrastructure is
UNVERIFIED, never passed or failed.

    python scripts/release/validate_set.py <set.json> <out.json> [<id> ...]
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "evidence" / "validation"
spec = importlib.util.spec_from_file_location("p5bt", ROOT / "scripts" / "research" / "p5_build_twice.py")
BT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BT)  # type: ignore[union-attr]

PLAIN = {  # verifier files copied out of the oracle and nop run archives, under clear names
    "verifier/feature-pytest.txt": "feature-tests.txt",
    "verifier/regression-pytest.txt": "regression-tests.txt",
    "verifier/reward.txt": "reward.txt",
    "verifier/score-summary.json": "score-summary.json",
    "verifier/test-stdout.txt": "verifier-stdout.txt",
}


def docker_up(wait_s: int = 1800) -> bool:
    t0 = time.monotonic()
    while time.monotonic() - t0 < wait_s:
        if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
            return True
        time.sleep(30)
    return False


HOME_PATH = [re.compile(rb"(?i)\b[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+[^\\/\s\"':]+"),  # a Windows home, any spelling
             re.compile(rb"(?i)/[cd]/users/[^/\s\"':]+"), re.compile(rb"/home/[^/\s\"':]+")]


def redact(data: bytes) -> bytes:
    """The plain copies are published: a host home folder becomes ``<home>`` (the run archives keep the original)."""
    for rx in HOME_PATH:
        data = rx.sub(b"<home>", data)
    return data


def plain_logs(val_dir: Path, out: Path) -> list[str]:
    """oracle-*.txt and nop-*.txt from the first oracle and nop runs of one validation."""
    made = []
    for label in ("oracle", "nop"):
        arch = sorted(val_dir.glob(f"runs/{label}-a*.tar.gz"))
        if not arch:
            continue
        with tarfile.open(arch[0]) as tf:
            for m in tf.getmembers():
                for suffix, name in PLAIN.items():
                    if m.isfile() and m.name.endswith(suffix) and "__" in m.name:
                        dest = out / f"{label}-{name}"
                        dest.write_bytes(redact(tf.extractfile(m).read()))  # type: ignore[union-attr]
                        made.append(dest.relative_to(ROOT).as_posix())
            for m in tf.getmembers():
                if m.isfile() and m.name.count("/") == 1 and m.name.endswith("harbor-console.txt"):
                    dest = out / f"{label}-harbor-console.txt"
                    dest.write_bytes(redact(tf.extractfile(m).read()))  # type: ignore[union-attr]
                    made.append(dest.relative_to(ROOT).as_posix())
    return made


def build_retry(contract: Path, out: Path) -> Path | None:
    for i in range(3):
        try:
            return BT.build(contract, out)
        except RuntimeError as exc:
            print(" build failed:", str(exc)[-300:], flush=True)
            if i == 2 or not docker_up():
                return None
            if out.exists():
                shutil.rmtree(out)
    return None


def build_and_inspect(contract: Path, out: Path) -> tuple[Path | None, dict]:
    """Build, then export the build's image trees at once. A concurrent Harbor run's cleanup can remove an image
    between the two (seen twice while two queues ran); then the build is repeated, at most twice more."""
    for _ in range(3):
        pkg = build_retry(contract, out)
        if pkg is None:
            return None, {}
        try:
            return pkg, BT.inspect(pkg / "repoforge-build.json")
        except subprocess.CalledProcessError as exc:
            print(" image export failed (image removed?):", exc.cmd[-1][:24], "- building again", flush=True)
            shutil.rmtree(out, ignore_errors=True)
    return None, {}


def validate_retry(pkg: Path, ev: Path) -> dict:
    v: dict = {}
    for i in range(3):
        if ev.exists():
            shutil.rmtree(ev)
        v = BT.validate(pkg, ev)
        if v.get("verdict") in ("ACCEPTED", "REJECTED"):
            return v
        print(" validation verdict", v.get("verdict"), "exit", v.get("exit"), "- waiting for Docker", flush=True)
        if i == 2 or not docker_up():
            break
    v["verdict_final"] = "UNVERIFIED"
    return v


def official_runs(pkg: Path, out: Path) -> dict:
    """Rule 5, verbatim: harbor run -p <task_dir> -a nop|oracle -k 1 -o <out_dir> --no-delete -y."""
    res: dict = {}
    for agent, want in (("nop", 0.0), ("oracle", 1.0)):
        o = out / agent
        if o.exists():
            shutil.rmtree(o)
        o.mkdir(parents=True)
        t0 = time.monotonic()
        cmd = ["harbor", "run", "-p", str(pkg), "-a", agent, "-k", "1", "-o", str(o), "--no-delete", "-y"]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (out / f"{agent}-console.txt").write_bytes(redact(((p.stdout or "") + (p.stderr or "")).encode()))
        rewards = sorted(o.rglob("reward.txt"))
        got = float(rewards[0].read_text().strip()) if rewards else None
        summ = sorted(o.rglob("score-summary.json"))
        info = json.loads(summ[0].read_text()) if summ else {}
        res[agent] = {"exit": p.returncode, "reward": got, "expected": want, "ok": got == want,
                      "seconds": round(time.monotonic() - t0, 1),
                      "fail_to_pass": info.get("fail_to_pass"), "feature_passed": info.get("feature_passed"),
                      "guards_failed": info.get("guards_failed"), "regression_failed": info.get("regression_failed"),
                      "command": "harbor run -p <task_dir> -a %s -k 1 -o <out_dir> --no-delete -y" % agent}
    return res


def one(item: dict) -> dict:
    contract = ROOT / item["contract"]
    tmp = Path(tempfile.mkdtemp(prefix="release-val-"))
    row: dict = {"id": item["id"], "contract": item["contract"], "tier": item["tier"]}
    # each build's images are exported right after that build: the second build re-tags them (P5-D16)
    a, ia = build_and_inspect(contract, tmp / "a")
    b, ib = build_and_inspect(contract, tmp / "b")
    if a is None or b is None:
        row["status"] = "UNVERIFIED"
        row["why"] = "build failed after retries"
        return row
    fa, fb = BT.files_of(a), BT.files_of(b)
    sa, sb = BT.stable(a / "repoforge-build.json"), BT.stable(b / "repoforge-build.json")
    import hashlib

    tree = hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(fa.items())).encode()).hexdigest()
    tree_b = hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(fb.items())).encode()).hexdigest()
    images = {}
    for k in BT.IMAGES:
        ea = ((ia.get(k) or {}).get("tree") or {}).get("_entries") or {}
        eb = ((ib.get(k) or {}).get("tree") or {}).get("_entries") or {}
        differ = sorted(x for x in set(ea) | set(eb) if ea.get(x) != eb.get(x))
        images[k] = {"tree_sha256": [((ia.get(k) or {}).get("tree") or {}).get("sha256"),
                                     ((ib.get(k) or {}).get("tree") or {}).get("sha256")],
                     "entries": len(ea), "identical": bool(ea) and not differ, "differ": differ[:50]}
    ev = EVID / item["id"] / "v16"  # never a folder git tracks (v1.5 evidence lives in build1/build2)
    v1 = validate_retry(a, ev / "build1")
    v2 = {"verdict": v1.get("verdict"), "runs": v1.get("runs"), "skipped": "build 2 not run through Harbor (V16-D4)"}
    official = official_runs(a, EVID / item["id"] / "official") if v1.get("verdict") == "ACCEPTED" else {"skipped": "matrix not accepted"}
    plain = plain_logs(Path(v1["evidence"]), ev) if v1.get("evidence") else []
    for v in (v1, v2):  # repo-relative: an absolute path would publish the user's home folder
        if v.get("evidence"):
            v["evidence"] = Path(v["evidence"]).resolve().relative_to(ROOT).as_posix()
    cal = json.loads((a / "repoforge-build.json").read_text(encoding="utf-8")).get("calibration") or {}
    row.update({
        "package": a.name, "files": len(fa),
        "package_tree_sha256": [tree, tree_b],
        "files_differ": sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)),
        "build_json_fields_differ": sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k)),
        "images": images,
        "baseline": {"regression": cal.get("baseline_regression"),  # the pin, no patch: existing tests pass
                     "regression_exit": ((cal.get("runs") or {}).get("baseline") or {}).get("regression_exit"),
                     "feature_exit": ((cal.get("runs") or {}).get("baseline") or {}).get("feature_exit"),
                     "feature_passing_at_pin": len(cal.get("baseline_feature_passing") or []),
                     "reference_feature_passed": cal.get("reference_feature_passed")},
        "harbor": {"build1": v1, "build2": v2,
                   "same": v1.get("verdict") == v2.get("verdict") and v1.get("runs") == v2.get("runs")},
        "plain_logs": plain, "official": official})
    infra = "verdict_final" in v1 or "verdict_final" in v2
    official_ok = all(r.get("ok") for r in official.values() if isinstance(r, dict) and "ok" in r) and "nop" in official
    row["identical"] = (not row["files_differ"] and not row["build_json_fields_differ"]
                        and all(x["identical"] for x in images.values()) and row["harbor"]["same"])
    row["status"] = "UNVERIFIED" if infra else ("ACCEPTED" if v1.get("verdict") == "ACCEPTED" == v2.get("verdict") and official_ok
                                                 else str(v1.get("verdict")))
    dest = ROOT / item["package"]
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(a, dest)
    row["shipped"] = dest.relative_to(ROOT).as_posix()
    shutil.rmtree(tmp, ignore_errors=True)
    return row


def tracked_damage() -> list[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "evidence/"], capture_output=True,
                         text=True).stdout.splitlines()
    return [ln for ln in out if not ln.startswith("??")]


def main() -> None:
    items = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    only = set(sys.argv[3:])
    done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    items.sort(key=lambda i: (not i.get("counted"),))  # counted tasks first, the 3 references last (stable)
    for item in items:
        if only and item["id"] not in only:
            continue
        if done.get(item["id"], {}).get("status") == "ACCEPTED":
            continue  # resumable
        t0 = time.monotonic()
        row = one(item)
        row["seconds"] = round(time.monotonic() - t0, 1)
        done[item["id"]] = row
        out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        bad = tracked_damage()
        if bad:
            print("STOP: a tracked evidence file was modified or deleted:", bad[:5], flush=True)
            raise SystemExit(2)
        print(item["id"], row["status"], "identical" if row.get("identical") else "DIFFERS", row["seconds"], "s",
              flush=True)


if __name__ == "__main__":
    main()
