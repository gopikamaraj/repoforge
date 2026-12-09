# World update `s32-new-yaml-b-r2`

- Domain: `dom:yaml-parsing-and-serialisation` (new, defined by the local model); base version 6; sources auto, local; review `auto`.
- Frontier model: not requested.
- Model calls: 0 (tokens in 0, out 0); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 78 candidates, 4 kept (README missing or too short 1, already in the world 1, fork or archived 1, kept 4, language not one the world knows 2, not in the README pool 24, registry find beyond the first 20 8, relevant, below the top N 25, too few stars 12) |
| 3 fetch | 4 fetched, 0 failed; sections kept 227, dropped build 3, contributing 4, install 3, low-density 2, meta 3, not-docs 1, too-short 16 |
| 4 extraction | 36 kept, 4 dropped (EXAMPLE_NOT_LITERAL 1, QUOTE_NOT_FOUND 3); second check supported 17 |
| 5 merge | 0 into existing, 2 new groups, 32 singles, 0 queued |
| 6 review | 0 merges and 29 new capabilities accepted; 0 queued |
| 7 version | 4 libraries, 29 capabilities added; 0 merges; 2+ peers (domain) 0 -> 0 |
| 8 re-fit | click: gaps 14 -> 26, review 0; zod: gaps 16 -> 25, review 0; jsoncpp: gaps 20 -> 27, review 0 |
| 9 operations | 19 groups over 78 uncovered gaps |

## Discovery

- kept `crdoconnor/strictyaml` (python, 1627 stars; by discovery code; confirmed by api.github.com search; score 0.2161): rank 2 of 29 relevant
- kept `goccy/go-yaml` (go, 2249 stars; by discovery code; confirmed by api.github.com search; score 0.2065): rank 3 of 29 relevant
- kept `KenKundert/nestedtext` (python, 402 stars; by discovery code; confirmed by api.github.com search; score 0.2509): rank 1 of 29 relevant
- kept `nodeca/js-yaml` (typescript, 6642 stars; by discovery code; confirmed by api.github.com search; score 0.205): rank 4 of 29 relevant
- dropped: README missing or too short to judge (1), already in the world (1), fewer than 300 stars (12), fork or archived (1), language not one the world knows (2), not among the 30 best by text and popularity (24), registry find beyond the first 20 (8), relevant, below the top 4 (25)

## Fetch

- `crdoconnor/strictyaml` fetched 1.7.3, licence MIT; sections read 4
- `goccy/go-yaml` fetched v1.19.2, licence MIT; sections read 4
- `KenKundert/nestedtext` fetched v3.8, licence MIT; sections read 4
- `nodeca/js-yaml` fetched 5.5.1, licence MIT; sections read 4

## Extraction: dropped items

- `pcap:python:nestedtext:parse-inline-dictionaries`: QUOTE_NOT_FOUND An inline dictionary starts with an opening brace ({), ends with a matching closing brace (}), and c
- `pcap:python:nestedtext:define-ordered-lists`: QUOTE_NOT_FOUND A list item is introduced with a list tag: a dash followed by a space or a newline at the start of a
- `pcap:python:nestedtext:define-inline-lists`: QUOTE_NOT_FOUND An inline list starts with an opening bracket (`[`), ends with a matching closing bracket (`]`), and
- `pcap:typescript:js-yaml:handle-unknown-custom-tags`: EXAMPLE_NOT_LITERAL !unknown_scalar_tag foo bar

## World diff

```json
{
 "applications_added": [
  "app:go:go-yaml",
  "app:python:nestedtext",
  "app:python:strictyaml",
  "app:typescript:js-yaml"
 ],
 "capabilities_added": [
  "cap:yaml-parsing-and-serialisation:alias-value-validation",
  "cap:yaml-parsing-and-serialisation:alternative-schema-validation",
  "cap:yaml-parsing-and-serialisation:automatic-alias-for-identical-pointers",
  "cap:yaml-parsing-and-serialisation:cross-file-anchor-referencing",
  "cap:yaml-parsing-and-serialisation:deferred-object-finalization",
  "cap:yaml-parsing-and-serialisation:deserialize-yaml-to-data",
  "cap:yaml-parsing-and-serialisation:disable-inline-support-during-parsing",
  "cap:yaml-parsing-and-serialisation:disallow-multiple-map-alternatives",
  "cap:yaml-parsing-and-serialisation:disallow-multiple-sequence-alternatives",
  "cap:yaml-parsing-and-serialisation:explicit-anchor-and-alias-encoding",
  "cap:yaml-parsing-and-serialisation:fallback-to-json-tags",
  "cap:yaml-parsing-and-serialisation:flexible-quoted-keys-parsing",
  "cap:yaml-parsing-and-serialisation:incremental-collection-construction",
  "cap:yaml-parsing-and-serialisation:json-tag-compatibility",
  "cap:yaml-parsing-and-serialisation:map-fields-using-tags",
  "cap:yaml-parsing-and-serialisation:nest-complex-types-in-lists",
  "cap:yaml-parsing-and-serialisation:omit-default-values-during-serialisation",
  "cap:yaml-parsing-and-serialisation:parse-nested-collections",
  "cap:yaml-parsing-and-serialisation:parse-simple-key-value-pairs",
  "cap:yaml-parsing-and-serialisation:parse-yaml-set-tag",
  "cap:yaml-parsing-and-serialisation:prevent-recursive-aliasing-of-deferred-types",
  "cap:yaml-parsing-and-serialisation:restrict-empty-collections-in-serialisation",
  "cap:yaml-parsing-and-serialisation:restrict-scalar-values-to-a-set",
  "cap:yaml-parsing-and-serialisation:serialize-data-to-yaml",
  "cap:yaml-parsing-and-serialisation:specify-return-type-for-parsing",
  "cap:yaml-parsing-and-serialisation:validate-optional-mapping-keys",
  "cap:yaml-parsing-and-serialisation:validate-scalar-values-against-a-set",
  "cap:yaml-parsing-and-serialisation:validate-serialized-scalar-values",
  "cap:yaml-parsing-and-serialisation:yaml-merge-key-and-alias-support"
 ],
 "capabilities_merged": [],
 "capabilities_removed": [],
 "capabilities_with_2plus_peers": {
  "after": 24,
  "before": 24
 },
 "domain_capabilities_with_2plus_peers": {
  "after": 0,
  "before": 0
 },
 "domains_added": [
  "dom:yaml-parsing-and-serialisation"
 ],
 "languages_added": []
}
```

## Gap diffs

- **click**: fit {'absent': 12, 'full': 54, 'partial': 2, 'review': 28, 'undetermined': 10} -> {'full': 63, 'partial': 3, 'absent': 25, 'undetermined': 15, 'review': 0}; verdicts reused 106, asked 0; v1 rule reproduces the previous fit: False
  - new gap `cap:command-line-parsing:dynamic-help-message-defaults`: not mapped
  - new gap `cap:command-line-parsing:enforce-exactly-one-flag-from-a-group`: not mapped
  - new gap `cap:command-line-parsing:generate-documentation-for-a-single-command`: not mapped
  - new gap `cap:command-line-parsing:inheriting-arguments-from-parent-parsers`: blocked: needs catalogue operation source:file-or-config
  - new gap `cap:command-line-parsing:parameter-name-normalization`: not mapped
  - new gap `cap:command-line-parsing:prefer-flag-for-unregistered-options`: not mapped
  - new gap `cap:command-line-parsing:prefer-parameter-for-unregistered-options`: not mapped
  - new gap `cap:command-line-parsing:prevent-mutually-exclusive-flag-usage`: not mapped
  - new gap `cap:command-line-parsing:register-custom-action-types`: not mapped
  - new gap `cap:command-line-parsing:restrict-option-value-to-equals-sign`: not mapped
  - new gap `cap:command-line-parsing:validate-argument-type-callability`: not mapped
  - new gap `cap:command-line-parsing:validate-key-value-format`: not mapped
- **zod**: fit {'absent': 17, 'full': 22, 'partial': 4, 'review': 53, 'undetermined': 17} -> {'full': 39, 'partial': 8, 'absent': 28, 'undetermined': 38, 'review': 0}; verdicts reused 113, asked 0; v1 rule reproduces the previous fit: False
  - new gap `cap:json-parsing-and-serialisation:control-whitespace-trimming-behavior`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:convert-json-values-to-strings`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:annotate-errors-with-visual-pointers`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:bypassing-transformations-in-strict-mode`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:data-casting-to-specific-types`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:enforce-base64-padding-requirement`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:invalid-schema-detection`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:restrict-json-schema-input-type-mode`: not mapped (no mappings for this target)
  - new gap `cap:schema-data-validation:restrict-string-to-alphanumeric-characters`: not mapped (no mappings for this target)
- **jsoncpp**: fit {'absent': 21, 'full': 7, 'partial': 2, 'review': 15, 'undetermined': 14} -> {'full': 10, 'partial': 6, 'absent': 24, 'undetermined': 19, 'review': 0}; verdicts reused 59, asked 0; v1 rule reproduces the previous fit: False
  - new gap `cap:json-parsing-and-serialisation:collect-multiple-deserialization-errors`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:convert-byte-position-to-line-and-column`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:create-non-owning-view-of-json-value`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:processing-of-json-strings-with-null-characters`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:retrieve-detailed-error-information-during-parsing`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:structural-traversal-of-objects-and-arrays`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:type-inference-from-default-value`: not mapped (no mappings for this target)

## Operation queue (Stage 1c input)

- `unmapped:pattern`: 11 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:coercion`: 9 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:other`: 8 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:structure`: 7 gaps; pending (drafting runs in `repoforge ops draft`)
- `source:file-or-config`: 5 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:bound-range`: 5 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:cross-field`: 5 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:default`: 5 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:error-reporting`: 5 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:choice`: 4 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:presence`: 4 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:bound-length`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:normalise-trim`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `default:conditional-or-computed`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `parse:structured-value`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `structure:nested-or-subcommand`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:collection`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:help-docs`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `validate:custom-predicate`: 1 gaps; pending (drafting runs in `repoforge ops draft`)

## Review queue: 0 items

