# Repeatability: every shipped task built twice

Compared, per task (`scripts/release/validate_set.py`, after `scripts/research/p5_build_twice.py`, P5-D16): (a) every package file by SHA-256, and `repoforge-build.json` once its volatile fields are removed (build id and time, the contract path, log folders, timings, image ids); (b) both images' file trees by content (path, type, SHA-256 of every regular file); (c) the Harbor verdict and every run's reward.

| Task | Package tree SHA-256 (build 1) | Build 2 | Files that differ | Build-record fields that differ | Env image tree | Verifier image tree | Harbor (verdict and rewards) |
|---|---|---|---|---|---|---|---|
| `conflicts-with` | `08ece9412cbf07e6…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `duration` | `79d2bbe29a020920…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `envvar-error-hint` | `ac48463508726a39…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `invoke-parameter-source` | `5eddcb25d0b9fba1…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `metavar-ellipsis` | `3423d50f8288890b…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `format-test-result` | `5032f81c288f279d…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `missing-prerequisite-error` | `14de5938fc2dd445…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `pass-meta-key-factory` | `e63bbe8f6c0675f2…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `format-help-list` | `d031e51626b94810…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `all-or-none` | `aa8ea595e12e1680…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `max-uses` | `a432ee0f26d1de09…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `key-value` | `085a66130d601985…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `env-presence` | `4881a58cbca352a7…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `envvar-first` | `2862f9b352ea8d9d…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `option-example` | `5c1912708f1bdf6f…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `count-range` | `ccb80d69e07e9343…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `default-context` | `3b1d335c099f3bc6…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `variadic-min` | `cfc844a9c0518676…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `count-cap` | `2ea15ec547d0c0f5…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `value-pattern` | `f3cfd33741b58e74…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `trim-value-min-size-value-regex` | `28d7e309acc10481…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same ([build 2 matrix](../docs/release/evidence/final/fb1-build2-validation/click-trim-value-min-size-value-regex/20261201T071325Z-d3420b/validation.json); [image trees](../docs/release/evidence/final/fb1-image-compare.json): two fresh builds, FB1) |
| `trim-whitespace` | `24c73c1aef9fdb79…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
| `strip-value` | `052ee4b5b10fdbf9…` | same | none | none | identical (9654 entries) | identical (9480 entries) | same |
