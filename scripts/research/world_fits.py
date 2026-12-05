"""Stage 4 (model paused): mechanical-only fits of click, zod, the blind repository, and click at 7.1.2 (Stage 8)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from repoforge.world import blind, paths as P, stage4

ROOT = P.ROOT


def main() -> None:
    inv = json.loads((P.WORLD / "inventory.json").read_text(encoding="utf-8"))
    fl = json.loads((P.WORLD / "fetch-log.json").read_text(encoding="utf-8"))
    b = blind.choose(P.WORLD)
    (P.WORLD / "blind.json").write_text(json.dumps(b, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    app = b["chosen"]
    gh = app["repo_url"].removeprefix("https://github.com/")
    rec = next(v for k, v in fl.items() if k.split("|")[0] == gh.lower())
    paths = next(k for k in fl if k.split("|")[0] == gh.lower()).split("|")[1]
    targets = [
        ("click", ROOT / "workspace" / "click-full", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "python",
         ["dom:command-line-parsing"], "click", None),
        ("zod", P.WORLD / "cache" / "repos" / "colinhacks-zod", "b500a2ee95134f81d74da7911d7378dd2853d042",
         "typescript", ["dom:schema-data-validation"], "zod", None),
        (app["name"], ROOT / b["clone"], rec["sha"], app["language"], app["domain_ids"], "blind-" + app["name"],
         [p for p in paths.split(",") if p] or None),
        ("click", ROOT / "workspace" / "click-full", "1784558ed7c75c65764d2a434bd9cbb206ca939d", "python",
         ["dom:command-line-parsing"], "click-7.1.2", None),
    ]
    args = sys.argv[1:]
    mode = "live" if "--live" in args else ("replay-full" if "--replay-full" in args else "mechanical")
    only = [a for a in args if not a.startswith("--")]
    for name, repo, pin, lang, doms, out, lim in targets:
        if only and out not in only:
            continue
        if mode == "mechanical":
            r = stage4.fit(name, repo, pin, lang, mode="replay", out_name=out, domains=doms, mechanical_only=True,
                           limit_paths=lim)
        else:
            # the model picks the domains, except for the back-test, which reuses click's choice at the pin
            given = None
            if out == "click-7.1.2":
                given = json.loads((P.WORLD / "fits" / "click.json").read_text(encoding="utf-8"))["domains"]
            r = stage4.fit(name, repo, pin, lang, mode="live" if mode == "live" else "replay", out_name=out,
                           domains=given, limit_paths=lim)
        print(out, json.dumps({k: r[k] for k in ("pin", "domains", "symbols", "counts", "disagreements")}))


if __name__ == "__main__":
    main()
