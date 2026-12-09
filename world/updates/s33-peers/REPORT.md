# World update `s33-peers`

- Domain: `dom:command-line-parsing` (existing); base version 4; sources auto; review `auto`.
- Frontier model: not requested.
- Model calls: 0 (tokens in 0, out 0); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 98 candidates, 6 kept (README closer to another domain 6, README missing or too short 1, already in the world 9, kept 6, language not one the world knows 6, not in the README pool 18, registry find beyond the first 20 25, registry find not confirmed by a GitHub lookup 2, relevant, below the top N 17, too few stars 8) |
| 3 fetch | 6 fetched, 0 failed; sections kept 771, dropped build 21, contributing 12, install 8, low-density 35, meta 66, not-docs 13, too-short 18 |
| 4 extraction | 0 kept, 0 dropped (none); second check supported 0 |
| 5 merge | 0 into existing, 0 new groups, 0 singles, 0 queued |
| 6 review | 0 merges and 0 new capabilities accepted; 0 queued |
| 7 version | 6 libraries, 0 capabilities added; 0 merges; 2+ peers (domain) 8 -> 8 |
| 8 re-fit | click: gaps 14 -> 14, review 28; zod: gaps 8 -> 8, review 49; jsoncpp: gaps 13 -> 13, review 9 |
| 9 operations | 16 groups over 35 uncovered gaps |

## Discovery

- kept `alecthomas/kong` (go, 3217 stars; by discovery code; confirmed by api.github.com search; score 0.2993): rank 3 of 23 relevant
- kept `CLIUtils/CLI11` (c++, 4549 stars; by person; confirmed by api.github.com search; score 0.3356): named by a person
- kept `jarro2783/cxxopts` (c++, 4835 stars; by person; confirmed by api.github.com search; score 0.3086): named by a person
- kept `nextlevelbuilder/ui-ux-pro-max-skill` (python, 161202 stars; by discovery code; confirmed by api.github.com search; score 0.2666): rank 4 of 23 relevant
- kept `sharkdp/bat` (rust, 61900 stars; by discovery code; confirmed by api.github.com search; score 0.3004): rank 2 of 23 relevant
- kept `sharkdp/fd` (rust, 45485 stars; by discovery code; confirmed by api.github.com search; score 0.3007): rank 1 of 23 relevant
- dropped: README closer to dom:dependency-injection (1), README closer to dom:json-parsing-and-serialisation (1), README closer to dom:orm-object-relational-mapping (3), README closer to dom:regular-expression-engines (1), README missing or too short to judge (1), already in the world (9), fewer than 300 stars (8), language not one the world knows (6), not among the 30 best by text and popularity (18), registry find beyond the first 20 (25), registry find not confirmed by a GitHub lookup (2), relevant, below the top 4 (17)

## Fetch

- `alecthomas/kong` fetched v1.17.0, licence MIT; sections read 4
- `CLIUtils/CLI11` fetched v2.7.2, licence BSD-3-Clause; sections read 4
- `jarro2783/cxxopts` fetched v3.3.1, licence MIT; sections read 4
- `nextlevelbuilder/ui-ux-pro-max-skill` fetched v2.15.0, licence MIT; sections read 4
- `sharkdp/bat` fetched v0.27.0, licence Apache-2.0 OR MIT; sections read 4
- `sharkdp/fd` fetched v10.5.2, licence Apache-2.0 OR MIT; sections read 4

## Extraction: dropped items


## World diff

```json
{
 "applications_added": [
  "app:cpp:cli11",
  "app:cpp:cxxopts",
  "app:go:kong",
  "app:python:ui-ux-pro-max-skill",
  "app:rust:bat",
  "app:rust:fd"
 ],
 "capabilities_added": [],
 "capabilities_merged": [],
 "capabilities_removed": [],
 "capabilities_with_2plus_peers": {
  "after": 24,
  "before": 24
 },
 "domain_capabilities_with_2plus_peers": {
  "after": 8,
  "before": 8
 },
 "domains_added": [],
 "languages_added": []
}
```

## Gap diffs

- **click**: fit {'absent': 12, 'full': 54, 'partial': 2, 'review': 28, 'undetermined': 10} -> {'full': 54, 'partial': 2, 'absent': 12, 'undetermined': 10, 'review': 28}; verdicts reused 106, asked 0; v1 rule reproduces the previous fit: False
- **zod**: fit {'absent': 9, 'full': 21, 'partial': 3, 'review': 49, 'undetermined': 15} -> {'full': 21, 'partial': 3, 'absent': 9, 'undetermined': 15, 'review': 49}; verdicts reused 97, asked 0; v1 rule reproduces the previous fit: False
- **jsoncpp**: fit {'absent': 14, 'full': 7, 'partial': 2, 'review': 9, 'undetermined': 11} -> {'full': 7, 'partial': 2, 'absent': 14, 'undetermined': 11, 'review': 9}; verdicts reused 43, asked 0; v1 rule reproduces the previous fit: False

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

## Review queue: 86 items

- absence: 86
