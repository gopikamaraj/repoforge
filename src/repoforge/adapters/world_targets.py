"""v2.0 repository knowledge for the world engine and the operation catalogue (STEP2_PROMPT §2.3: repository names
live in ``adapters/`` only). Core code imports these; the values are what v2.0 used before they moved here, so
recorded runs, prompts and their hashes are unchanged.
"""

from __future__ import annotations

from repoforge.world import paths as P
from repoforge.world.update.target import Target

#: the repositories every world update re-fits (step 8), in this order
TARGETS = {
    "click": Target("click", P.WORKSPACE / "click-full", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "python"),
    "zod": Target("zod", P.CACHE / "repos" / "colinhacks-zod", "b500a2ee95134f81d74da7911d7378dd2853d042",
                  "typescript"),
    # the world's own cached clone of jsoncpp 1.9.8 (fetched in v1 as a peer of the JSON domain)
    "jsoncpp": Target("jsoncpp", P.CACHE / "repos" / "open-source-parsers-jsoncpp",
                      "8519b8381f3c741ad1421f88237b1deda0b11412", "c++"),
}
DEFAULT_TARGETS = tuple(TARGETS)
#: a target with no fit in the base version gets its first fit against these domains (no model domain pick)
FIRST_FIT_DOMAINS = {"jsoncpp": ["dom:json-parsing-and-serialisation"]}

#: the factory repository an operation plug-in binds to, its binding file and the answer key a draft fills
BINDING_REPO = "click"
BINDING_FILE = "bindings/click.py"
BINDING_KEY = "binding_click_py"
#: the factory's build images the operation sandbox runs in
IMAGE_PREFIX = "repoforge-build/click-"
