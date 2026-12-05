"""Phase 4: the advisor. A deterministic controller asks a model typed questions about candidates that code has listed
(which site, which edit template, which fill, which earlier decision was wrong); code checks every answer against the
list and the source, makes every edit, and accepts only what the oracle accepts. Every answer goes into a decision log,
so a build replays with no model, byte for byte (LLM-Modulo: the model proposes, sound verifiers decide).

Modules:
  candidates.py  sites, edit templates and fills, with stable ids (repo-agnostic; a repository adapter supplies entry
                 symbols and repository conventions: adapters/<repo>_bindings/advisor.py)
  truth.py       ground-truth sites from a diff (the upstream commit, a binding's patch, an accepted model patch)
"""
