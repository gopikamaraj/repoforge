# Stage 4: declaration phase

`declare_check(when, defaults, base, error_class, template)` is catalogue row 10. It comes with:
- the interpreter's `declare(feature, decls, attrs)`, where the first check whose tests all hold wins;
- declaration tests (`render_decl_tests`);
- the binding, a guard inserted in `Option.__init__`. A check the target already enforces is native.

| commit | verdict | spec tests | at P | upstream f2p | tries |
|---|---|---|---|---|---|
| daa2d8e4 (disallow is_flag + multiple) | **encodable** | 29 | 1 failed | 1 | 1 |

## Retrofit of Phase 0 tasks
`specs/click/new-p1/max-uses-decl.ir.yaml` is max-uses plus a declaration check (`max_uses` must be ≥ 1). Evidence is in `04-retrofit/06/max-uses-decl/`:
- reference 62/62;
- pin 59 failed / 3 passed (the 3 are guard tests);
- 9/9 compiled mutants killed;
- determinism 100%.

all-or-none and key-value were not retrofitted. Their setup is command-level (a group of options, or a new type), and there is no option keyword whose misuse a declaration check could reject, so a retrofit would have been invented rather than implied.
