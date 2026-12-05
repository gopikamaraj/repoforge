"""Stage 4's blind target: one application, chosen with the seed after Stage 3 is frozen, from a domain that none of
the hackathon repositories belong to (``world/seed.json`` names them)."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from repoforge.world.schema import slug

SEED = 20261201


def choose(world: Path, seed: int = SEED) -> dict[str, Any]:
    inv = json.loads((world / "inventory.json").read_text(encoding="utf-8"))
    sd = json.loads((world / "seed.json").read_text(encoding="utf-8"))
    hack_repos = {r["github"].lower() for r in sd["required_apps"]}
    hack_doms = {d for a in inv["applications"] if a["repo_url"].lower().removeprefix("https://github.com/") in hack_repos
                 for d in a["domain_ids"]}
    pool = sorted(a["id"] for a in inv["applications"]
                  if not set(a["domain_ids"]) & hack_doms
                  and a["repo_url"].lower().removeprefix("https://github.com/") not in hack_repos)
    pick = random.Random(seed).choice(pool)
    app = next(a for a in inv["applications"] if a["id"] == pick)
    return {"seed": seed, "excluded_domains": sorted(hack_doms), "pool": pool, "pool_size": len(pool), "chosen": app,
            "clone": "world/cache/repos/" + slug(app["repo_url"].removeprefix("https://github.com/").replace("/", "--"))}
