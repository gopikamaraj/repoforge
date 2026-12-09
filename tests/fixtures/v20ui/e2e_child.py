"""The child process of the v2.0 browser tests: the real world pipeline on a scratch world, with the unit tests'
scripted model and mocked HTTP (no network, no model, no paid call).

argv: <world root> <runs dir> <cache dir> <the repoforge arguments after "repoforge">.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

world, runs, cache, args = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:]
os.environ.pop("REPOFORGE_VISITOR_KEY", None)

from repoforge.world import paths as P  # noqa: E402
from repoforge.world.update import pipeline as PL  # noqa: E402
from repoforge.world.update import stage1b as B  # noqa: E402
from repoforge.world.update.net import Http  # noqa: E402
from repoforge.world.versions import Store  # noqa: E402
from tests.unit import test_v20_update as T  # noqa: E402

P.CACHE = cache


def fake_check_app(a, cache_root, index, refused):
    dest = cache_root / "repos" / a.github.replace("/", "--")
    (dest / "docs").mkdir(parents=True, exist_ok=True)
    (dest / "docs" / "options.md").write_text(T.DOC, encoding="utf-8", newline="\n")
    (dest / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    app = "app:" + a.language + ":" + a.name
    for rel, kind in (("docs/options.md", "doc"), ("LICENSE", "licence")):
        index.add(f"{app}@abc123/{rel}", url=f"https://raw.githubusercontent.com/{a.github}/abc/{rel}",
                  local=dest / rel, app=app, path=rel, kind=kind, retrieved="2026-12-09")
    a.sha, a.ref, a.licence, a.licence_files = "abc123" * 6 + "abcd", "v1.0.0", "MIT", ["LICENSE"]
    a.docs, a.docs_bytes, a.kept = ["docs/options.md"], 100, True
    return a


PL.check_app = fake_check_app
PL.readme_profiles = lambda w, g: None
store = Store(world)
http = Http(cache, opener=T.opener)


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


def csv(v):
    return [x for x in (v or "").split(",") if x]


if args[:2] == ["world", "review"]:
    out = B.review(opt("--run"), approve=csv(opt("--approve")), reject=csv(opt("--reject")),
                   session=opt("--session", "cli"), store=store, runs=runs, model=T.ScriptedModel(), http=http)
else:
    exp = args[1] == "experiment"
    tog = csv(opt("--inputs")) if exp else []
    if exp:
        sources = [s for t, s in (("discovery", "auto"), ("local", "local"), ("frontier", "frontier")) if t in tog]
    else:
        sources = csv(opt("--sources"))
    human = opt("--human")
    s = PL.Settings(run_id=opt("--run-id"), domain=opt("--domain"), peers=csv(opt("--peers")), sources=sources,
                    review=opt("--review", "auto"), targets=[], experiment=exp, inputs=",".join(tog),
                    base=int(opt("--base")) if opt("--base") else None, human=human)
    out = PL.UpdateRun(s, mode="live", runs=runs, store=store, http=http, model=T.ScriptedModel()).run()
print(json.dumps({"version": out.get("version")}))
