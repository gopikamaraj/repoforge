# World update `s31-cli-c`

- Domain: `dom:command-line-parsing` (existing); base version 1; sources auto, local; review `auto`.
- Frontier model: not requested.
- Model calls: 91 (tokens in 99348, out 35765); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 56 candidates, 8 kept (README 8, already 1, kept 8, language 2, not 23, relevant, 14) |
| 3 fetch | 8 fetched, 0 failed; sections kept 542, dropped build 29, contributing 4, install 3, low-density 10, meta 21, not-docs 2, too-short 21 |
| 4 extraction | 89 kept, 37 dropped (EXAMPLES_IDENTICAL 2, EXAMPLE_EMPTY 6, EXAMPLE_NOT_LITERAL 8, EXAMPLE_VAGUE 7, QUOTE_NOT_FOUND 14); second check supported 43 |
| 5 merge | 10 into existing, 5 new groups, 61 singles, 1 queued |
| 6 review | 1 merges and 34 new capabilities accepted; 42 queued |
| 7 version | 8 libraries, 34 capabilities added; 1 merges; 2+ peers (domain) 4 -> 8 |
| 8 re-fit | click: gaps 13 -> 14, review 28; zod: gaps 25 -> 8, review 49; jsoncpp: gaps 0 -> 13, review 9 |
| 9 operations | 16 groups over 35 uncovered gaps |

## Discovery

- kept `adishavit/argh` (c++, 1444 stars; by discovery code; confirmed by api.github.com search; score 0.2267): rank 5 of 22 relevant
- kept `ajalt/clikt` (kotlin, 3028 stars; by discovery code; confirmed by api.github.com search; score 0.2275): rank 4 of 22 relevant
- kept `alecthomas/kingpin` (go, 3566 stars; by discovery code; confirmed by api.github.com search; score 0.2584): rank 1 of 22 relevant
- kept `mdub/clamp` (ruby, 448 stars; by discovery code; confirmed by api.github.com search; score 0.2252): rank 6 of 22 relevant
- kept `remkop/picocli` (java, 5466 stars; by discovery code; confirmed by api.github.com search; score 0.222): rank 8 of 22 relevant
- kept `sigoden/argc` (rust, 1186 stars; by discovery code; confirmed by api.github.com search; score 0.2379): rank 2 of 22 relevant
- kept `urfave/cli` (go, 24334 stars; by local model; confirmed by api.github.com repository lookup; score 0.2337): rank 3 of 22 relevant
- kept `yargs/yargs` (javascript, 11512 stars; by local model; confirmed by api.github.com repository lookup; score 0.2243): rank 7 of 22 relevant
- dropped: README closer to dom:dependency-injection (1), README closer to dom:json-parsing-and-serialisation (1), README closer to dom:logging (3), README closer to dom:schema-data-validation (1), README closer to dom:unit-testing-frameworks (1), README missing or too short to judge (1), already in the world (1), language not one the world knows (2), not among the 30 best by text and popularity (23), relevant, below the top 8 (14)

## Fetch

- `adishavit/argh` fetched v1.3.2, licence BSD-3-Clause; sections read 5
- `ajalt/clikt` fetched 5.2.1, licence Apache-2.0; sections read 5
- `alecthomas/kingpin` fetched v2.4.0, licence MIT; sections read 5
- `mdub/clamp` fetched v1.5.2, licence MIT; sections read 5
- `remkop/picocli` fetched v4.7.7, licence Apache-2.0; sections read 5
- `sigoden/argc` fetched v1.25.0, licence Apache-2.0 OR MIT; sections read 5
- `urfave/cli` fetched v3.14.0, licence MIT; sections read 5
- `yargs/yargs` fetched v18.2.1, licence MIT; sections read 5

## Extraction: dropped items

- `pcap:cpp:argh:explicit-parameter-value-assignment`: QUOTE_NOT_FOUND Use a `=` with no spaces around it within the option when calling the app
- `pcap:cpp:argh:split-single-dash-compound-arguments`: QUOTE_NOT_FOUND Specifying the SINGLE_DASH_IS_MULTIFLAG mode, a.k.a Compound Arguments, will split a single-hyphen a
- `pcap:cpp:argh:parse-options-with-equals-sign`: QUOTE_NOT_FOUND By default, an option of the form `--pi=22/7` will be parsed as a *parameter* `pi` with an associate
- `pcap:kotlin:clikt:customize-value-type`: QUOTE_NOT_FOUND The value type is `String` by default, but can be customized with built-in functions like `int` or `
- `pcap:kotlin:clikt:specify-number-of-values`: QUOTE_NOT_FOUND Options take one value by default, but this can be changed with built-in functions like `pair` and `
- `pcap:kotlin:clikt:define-default-values`: QUOTE_NOT_FOUND You can change this behavior with functions like `default` and `multiple`
- `pcap:kotlin:clikt:option-with-optional-value`: EXAMPLE_EMPTY input
- `pcap:kotlin:clikt:define-eager-options-with-values`: EXAMPLE_NOT_LITERAL an eager option referencing another option
- `pcap:go:kingpin:custom-type-conversion`: EXAMPLE_NOT_LITERAL invalid_format
- `pcap:go:kingpin:custom-default-values`: EXAMPLE_EMPTY input
- `pcap:go:kingpin:override-enum-completion-options`: EXAMPLE_VAGUE input: '...'
- `pcap:ruby:clamp:automatic-attribute-mapping`: EXAMPLES_IDENTICAL 
- `pcap:ruby:clamp:custom-attribute-naming`: EXAMPLES_IDENTICAL 
- `pcap:ruby:clamp:boolean-flag-options`: QUOTE_NOT_FOUND Pass ":flag" as the second parameter to tell Clamp not to expect an option argument:
- `pcap:ruby:clamp:negatable-boolean-flags`: QUOTE_NOT_FOUND Clamp will handle both "--force" and "--no-force" options, setting the value of "#force?" appropriat
- `pcap:ruby:clamp:enforce-required-options`: EXAMPLE_VAGUE input: '...'
- `pcap:ruby:clamp:allow-multiple-option-values`: EXAMPLE_VAGUE input: '...'
- `pcap:ruby:clamp:dynamic-default-values`: QUOTE_NOT_FOUND you can also specify default values by defining a method called "default_#{attribute_name}"
- `pcap:java:picocli:capture-remaining-arguments`: EXAMPLE_NOT_LITERAL foo bar
- `pcap:java:picocli:multi-value-parameter-support`: QUOTE_NOT_FOUND If an option or positional parameter can have multiple values, the field type must be an array, a Co
- `pcap:java:picocli:key-value-pair-mapping`: QUOTE_NOT_FOUND To achieve this, all you need to do is use a Map field.
- `pcap:rust:argc:plus-prefixed-options`: EXAMPLE_NOT_LITERAL +oa value
- `pcap:rust:argc:export-command-definition-as-json`: EXAMPLE_VAGUE outcome: '...'
- `pcap:rust:argc:parameter-variable-generation`: EXAMPLE_NOT_LITERAL @arg input
- `pcap:rust:argc:flag-presence-indicator`: QUOTE_NOT_FOUND @flag --verbose | $argc_verbose | Unset when absent, `1` when present
- `pcap:go:cli:required-single-value-arguments`: EXAMPLE_EMPTY input
- `pcap:go:cli:execute-action-before-subcommands`: EXAMPLE_NOT_LITERAL BeforeFunc returning nil
- `pcap:javascript:yargs:define-required-positional-arguments`: EXAMPLE_NOT_LITERAL get source_value
- `pcap:javascript:yargs:define-optional-positional-arguments`: EXAMPLE_NOT_LITERAL get source_val proxy_val
- `pcap:javascript:yargs:count-argument-occurrences`: EXAMPLE_EMPTY input
- `pcap:javascript:yargs:set-default-argument-values`: EXAMPLE_EMPTY input
- `pcap:javascript:yargs:dynamic-default-value-generation`: EXAMPLE_EMPTY input
- `pcap:javascript:yargs:headless-parsing-callback`: EXAMPLE_VAGUE input: '...'
- `pcap:javascript:yargs:load-configuration-from-package-json`: EXAMPLE_VAGUE input: 'etc'
- `pcap:javascript:yargs:configure-command-positional-arguments`: QUOTE_NOT_FOUND .positional() allows you to configure a command's positional arguments with an API similar to .optio
- `pcap:javascript:yargs:asynchronous-argument-parsing`: QUOTE_NOT_FOUND Identical to .parse() except always returns a promise for a parsed argv object
- `pcap:javascript:yargs:asynchronous-argument-parsing`: EXAMPLE_VAGUE outcome: '...'

## World diff

```json
{
 "applications_added": [
  "app:cpp:argh",
  "app:go:cli",
  "app:go:kingpin",
  "app:java:picocli",
  "app:javascript:yargs",
  "app:kotlin:clikt",
  "app:ruby:clamp",
  "app:rust:argc"
 ],
 "capabilities_added": [
  "cap:command-line-parsing:bypass-value-validation-for-completion",
  "cap:command-line-parsing:collect-remaining-arguments-as-slice",
  "cap:command-line-parsing:combined-short-flag-and-argument",
  "cap:command-line-parsing:contextual-state-passing",
  "cap:command-line-parsing:convert-parameter-values-to-custom-types",
  "cap:command-line-parsing:customize-default-value-display-text",
  "cap:command-line-parsing:customize-deprecation-warnings",
  "cap:command-line-parsing:define-alias-option-switches",
  "cap:command-line-parsing:define-multi-valued-parameters",
  "cap:command-line-parsing:distinguish-flags-from-options",
  "cap:command-line-parsing:dynamic-help-message-defaults",
  "cap:command-line-parsing:expand-arguments-from-files",
  "cap:command-line-parsing:flag-deprecation-warning",
  "cap:command-line-parsing:flag-help-placeholder-resolution",
  "cap:command-line-parsing:handle-invalid-input-errors",
  "cap:command-line-parsing:handle-multiple-occurrences",
  "cap:command-line-parsing:handle-quoted-completion-words",
  "cap:command-line-parsing:handle-trailing-parameter-in-compound-arguments",
  "cap:command-line-parsing:named-argument-consumption",
  "cap:command-line-parsing:ordered-value-source-lookup",
  "cap:command-line-parsing:parameter-name-normalization",
  "cap:command-line-parsing:parse-boolean-help-flag",
  "cap:command-line-parsing:parse-equals-sign-as-separator",
  "cap:command-line-parsing:populate-command-from-array",
  "cap:command-line-parsing:prefer-flag-for-unregistered-options",
  "cap:command-line-parsing:prefer-parameter-for-unregistered-options",
  "cap:command-line-parsing:preserve-spaces-in-string-parameters",
  "cap:command-line-parsing:provide-completion-context-variables",
  "cap:command-line-parsing:restrict-option-value-to-equals-sign",
  "cap:command-line-parsing:restrict-single-dash-long-flags",
  "cap:command-line-parsing:retrieve-unconsumed-positional-arguments",
  "cap:command-line-parsing:set-value-range-limits",
  "cap:command-line-parsing:treat-deprecation-as-error",
  "cap:command-line-parsing:validate-multivalued-inputs-individually"
 ],
 "capabilities_merged": [
  {
   "into": "cap:command-line-parsing:escape-further-arguments",
   "members": [
    "pcap:go:kingpin:separate-flags-from-positional-arguments"
   ]
  }
 ],
 "capabilities_removed": [],
 "capabilities_with_2plus_peers": {
  "after": 24,
  "before": 20
 },
 "domain_capabilities_with_2plus_peers": {
  "after": 8,
  "before": 4
 },
 "domains_added": [],
 "languages_added": [
  "kotlin"
 ]
}
```

## Gap diffs

- **click**: fit {'absent': 12, 'full': 39, 'partial': 2, 'undetermined': 19} -> {'full': 54, 'partial': 2, 'absent': 12, 'undetermined': 10, 'review': 28}; verdicts reused 72, asked 34; v1 rule reproduces the previous fit: True
  - new gap `cap:command-line-parsing:bypass-value-validation-for-completion`: not mapped
  - new gap `cap:command-line-parsing:customize-default-value-display-text`: not mapped
  - new gap `cap:command-line-parsing:handle-quoted-completion-words`: not mapped
  - new gap `cap:command-line-parsing:ordered-value-source-lookup`: not mapped
  - new gap `cap:command-line-parsing:restrict-single-dash-long-flags`: not mapped
  - new gap `cap:command-line-parsing:set-value-range-limits`: not mapped
  - closed gap `cap:command-line-parsing:enabling-suggestions-for-mistyped-inputs`
  - closed gap `cap:command-line-parsing:enforce-mandatory-individual-flags`
  - closed gap `cap:command-line-parsing:inheriting-arguments-from-parent-parsers`
  - closed gap `cap:command-line-parsing:reporting-errors-during-argument-creation-or-usage`
  - closed gap `cap:command-line-parsing:restrict-values-to-custom-enums`
- **zod**: fit {'absent': 12, 'full': 21, 'partial': 25, 'undetermined': 39} -> {'full': 21, 'partial': 3, 'absent': 9, 'undetermined': 15, 'review': 49}; verdicts reused 97, asked 0; v1 rule reproduces the previous fit: True
  - closed gap `cap:json-parsing-and-serialisation:check-for-json-parsing-errors`
  - closed gap `cap:json-parsing-and-serialisation:convert-json-values-to-strings`
  - closed gap `cap:json-parsing-and-serialisation:detecting-json-parsing-errors`
  - closed gap `cap:schema-data-validation:bypassing-transformations-in-strict-mode`
  - closed gap `cap:schema-data-validation:combine-two-schemas-into-one`
  - closed gap `cap:schema-data-validation:data-casting-to-specific-types`
  - closed gap `cap:schema-data-validation:enforce-base64-padding-requirement`
  - closed gap `cap:schema-data-validation:extend-type-validation-logic`
  - closed gap `cap:schema-data-validation:invalid-schema-detection`
  - closed gap `cap:schema-data-validation:required-value-enforcement`
  - closed gap `cap:schema-data-validation:restrict-json-schema-input-type-mode`
  - closed gap `cap:schema-data-validation:restrict-string-to-alphanumeric-characters`
  - closed gap `cap:schema-data-validation:return-error-type-for-validation-results`
  - closed gap `cap:schema-data-validation:sequential-value-transformation-during-casting`
  - closed gap `cap:schema-data-validation:transform-input-values-during-validation`
  - closed gap `cap:schema-data-validation:validate-data-type`
  - closed gap `cap:schema-data-validation:validate-object-types`
- **jsoncpp**: fit no previous fit -> {'full': 7, 'partial': 2, 'absent': 14, 'undetermined': 11, 'review': 9}; verdicts reused 0, asked 43; v1 rule reproduces the previous fit: True
  - new gap `cap:json-parsing-and-serialisation:build-json-values-with-natural-syntax`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:convert-json-values-to-strings`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:direct-access-to-internal-json-pointer`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:enforce-type-consistency-for-default-values`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:identifying-the-error-location`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:interpolate-variables-into-json-values`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:parse-json-from-multiple-sources`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:require-object-type-for-key-based-access`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:restricted-usage-of-value-retrieval-on-non-objects`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:retrieve-value-with-fallback-for-missing-keys`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:support-for-arbitrary-java-objects`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:validate-binary-format-byte-integrity`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:validate-json-layout-against-type`: not mapped (no mappings for this target)

## Operation queue (Stage 1c input)

- `unmapped:structure`: 6 gaps; pending (drafting runs in `repoforge ops draft`)
- `source:file-or-config`: 4 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:choice`: 4 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:other`: 4 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:pattern`: 3 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:coercion`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:default`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:error-reporting`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `default:conditional-or-computed`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `parse:structured-value`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `structure:nested-or-subcommand`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:bound-range`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:collection`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:help-docs`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:presence`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `validate:custom-predicate`: 1 gaps; pending (drafting runs in `repoforge ops draft`)

## Review queue: 128 items

- absence: 86
- capability: 32
- merge: 10
