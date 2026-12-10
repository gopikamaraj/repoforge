"""The server for the v2.0 browser tests: the real UI server on a scratch copy of the world (the cache is left out),
with world jobs run by ``e2e_child.py`` (scripted model, mocked HTTP) and the providers faked. Prints one JSON line
``{"port": n}`` when it is ready. Nothing here touches the real world, runs or keys.

argv: <scratch dir>
"""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from repoforge.ui import keystore, settings_api, world_api  # noqa: E402
from repoforge.ui.server import make_server  # noqa: E402
from repoforge.world import paths as P  # noqa: E402
from repoforge.world.versions import Store  # noqa: E402

scratch = Path(sys.argv[1])
world = scratch / "world"
if not world.exists():
    shutil.copytree(P.WORLD, world, ignore=shutil.ignore_patterns("cache"))
runs = scratch / "runs-world"
runs.mkdir(parents=True, exist_ok=True)
cache = scratch / "cache"

world_api.WORLD = world
world_api.WRUNS = runs
world_api.ORUNS = scratch / "runs-ops"
world_api.JOBS = scratch / "jobs"
world_api.LOCK = scratch / "jobs" / ".lock"
world_api.QUOTA = scratch / "jobs" / "quota.json"
world_api._store = lambda: Store(world)  # noqa: SLF001
world_api.COMMAND_PREFIX = [sys.executable, str(Path(__file__).with_name("e2e_child.py")), str(world), str(runs),
                            str(cache)]
world_api.RATE_PER_MIN = 60

# v2.0 (V20-D38): page-made runs come from a scratch copy of the committed fixture (a real run's candidate, spec and
# Lean certificates), so the lineage panel and "Re-check in Lean" run against the real Lean kernel
from repoforge.ui import create, runner  # noqa: E402

made = scratch / "runs-made"
if not made.exists():
    shutil.copytree(ROOT / "tests" / "fixtures" / "v20ui" / "made-run", made)
runner.MADE_RUNS = made
create.RUNS = made


class FakeProvider:
    def __init__(self, key):
        self.ok = key.startswith("sk-good")

    def test(self):
        return "working" if self.ok else "invalid"

    def models(self):
        return ["claude-test-model"]


settings_api.PROBE = lambda: {"live": True, "models": ["gemma4:31b", "gemma4:26b"], "reason": None}
settings_api.MAKE = lambda pv, key: FakeProvider(key)
keystore.STORE = keystore.KeyStore()

from repoforge.world.update import stage1b as B  # noqa: E402

st = Store(world)
if "dom:command-line-parsing" not in B.demo_bases(st):
    B.set_demo_base("dom:command-line-parsing", st.active(), st=st, reason="browser tests", session="e2e")
srv = make_server(0, scratch / "traces", rebuild=True)
print(json.dumps({"port": srv.server_address[1]}), flush=True)
srv.serve_forever()
