# Phase 2 blockers

## B-1. Stage 9.4: no new task can be built from Stage 2–5 capabilities alone at the pin (skipped; other Stage 9 items done)
Stage 9.4 asks for two new tasks "using only Stage 2–5 capabilities (version-aware or multi-site, and the help-option model)". The task factory builds at the pin, click 8.5.1. The pin is the newest era (8.5, P2-D10).

Every Stage 2–5 binding adds a later era's behaviour to an older parent, so at the pin each one is **native** and emits no edit:
- `help-option:names-order` and `help-option:cache`: the pin already keeps declaration order and caches the option;
- `help:show-default-precedence`: Option over Context already;
- `help:lenient-default`: already resilient;
- `argument:help`: Argument already has `help`;
- the prompt `show_default` units.

That leaves two routes, and both break a rule:
1. **A change task that reverts the pin to an earlier era's rule**, e.g. Context.show_default over Option.show_default. Click's own suite asserts the pin's rule, so the reference patch would fail the regression gate. It would also restore a documented upstream behaviour (contamination).
2. **A new keyword that switches a Stage 2–5 rule per command or option**, e.g. `Command(help_option_help=...)`. This needs a new binding template and an IR field, which is not "only Stage 2–5 capabilities". As a catalogue entry it would also fail the stopping rule, with one task and no dev commit.

The conservative choice is to skip the item, record it here, and do the rest of Stage 9 (finer D7, the envvar-default decision, the surviving mutant). What would unblock it is a decision by the user: either allow new keyword templates for Stage 9 tasks, or build tasks at an older pin. The latter would need a Harbor image per release and an instruction intro that names the release.

The two new tasks built in this phase are Stage 7's (`count-range`, `default-context`, built with the extensions). They are reported under both D7 measures in `evidence/09-tasks.md`.
