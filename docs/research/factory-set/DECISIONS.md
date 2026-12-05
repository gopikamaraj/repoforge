# Decisions (factory set)

- FS-D1 (Sat 14:15): `v1.8-submission` was not tagged when the run started, so the base is `v1.7.2-submission` plus the
  intent-synthesis files copied from `research/ir-loop` at 41d78cbd (`src`, `scripts`, `tests`, `docs/research`,
  `examples/factory-run`, `ARCHITECTURE_DECISIONS.md`). That branch sits directly on the v1.7.2 commit, so nothing was
  merged and no release change was overwritten.
- FS-D2: own `.venv` (Python 3.12), installed with `uv --offline` from the local cache (no web access). The pinned click
  checkouts and `lean/.lake` are copies from `repoforge-irloop`. Git long paths are enabled per command.
- FS-D3: v1.8.1 is another session's work (as the prompt says). This session stopped its own tag watcher and does not
  touch `repoforge-release`.
- FS-D4: set B is a separate profile of `factory run` (`--chooser auto|model|heuristic|cloud`, `--no-model`,
  `--allow-cloud`; `src/repoforge/intent/setb.py`). The old intent flow is left as it was. A chooser fills only
  `{gap, attach point, 1-3 rules}`; names, message templates, specification, tests, wrong solutions and code are code's.
  The code step uses bindings and search only, for every chooser: no model writes or ranks code in set B.
- FS-D5: gap fit. Code accepts a gap only with rules that answer it (`intent/gates.py` `GAP_FIT`, written by this
  Claude Code session, not by a model): "restrict values to custom enums" needs `one-of`; "combine multiple argument
  validation rules" needs 2-3 rules with at least one check. The other 8 gaps with evidence are about completion,
  documentation callbacks, defaults, parent parsers, mandatory flags and foreign enum types; no buildable rule answers
  them, so no set-B task cites them. Intent synthesis's `extend:` anchors (not gaps) are not offered.
- FS-D6: one task per set of rules, whatever the attach point (the same new type on an option and an argument is one
  feature). Counted over the open surfaces before Lean and code gates: 20 such sets, in at most **5** behaviour families
  (normalise-trim, normalise-case, pattern, source, other). The goal's 6 families cannot be reached without citing a
  gap that does not fit, so it is not attempted.
- FS-D7: type and parameter names are derived from the rules (`intent/naming.py`); the model's name lists are gone.
- FS-D8: wrong solutions: source-order mutants are dropped (they break click's own precedence, not the feature);
  each kept one fails at least 3 feature tests, first screened locally with extra boundary cases that code derives for
  every spec mutant (`intent/strength.py`), then measured again in Docker.
- FS-D9: three generator fixes needed by these tasks, each additive: the numbered Rules now include `transform` ops;
  an argument of a new type is named by the type's metavar in expected error lines (it was the parameter name, so no
  code could pass); a lower-cased membership check gets an upper-cased member case. Set A's files are untouched; set A
  is not regenerated here.
- FS-D10: `provenance: world-gap` added to the IR's provenance values.
- FS-D11: the Docker build runs as a background command (a build is longer than the 10-minute foreground limit), one
  at a time.
