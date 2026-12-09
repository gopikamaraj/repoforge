# World update `s32-json-c`

- Domain: `dom:json-parsing-and-serialisation` (existing); base version 2; sources auto; review `auto`.
- Frontier model: not requested.
- Model calls: 0 (tokens in 0, out 0); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 135 candidates, 5 kept (README closer to another domain 23, README missing or too short 2, already in the world 6, fork or archived 1, kept 5, language not one the world knows 2, not in the README pool 63, registry find beyond the first 20 24, registry find not confirmed by a GitHub lookup 2, too few stars 7) |
| 3 fetch | 4 fetched, 1 failed; sections kept 892, dropped build 69, contributing 4, install 1, low-density 28, meta 35, not-docs 11, too-short 25 |
| 4 extraction | 0 kept, 0 dropped (none); second check supported 0 |
| 5 merge | 0 into existing, 0 new groups, 0 singles, 0 queued |
| 6 review | 0 merges and 0 new capabilities accepted; 0 queued |
| 7 version | 4 libraries, 0 capabilities added; 0 merges; 2+ peers (domain) 3 -> 3 |
| 8 re-fit | jsoncpp: gaps 13 -> 13, review 9 |
| 9 operations | 9 groups over 13 uncovered gaps |

## Discovery

- kept `google/flatbuffers` (c++, 26684 stars; by discovery code; confirmed by api.github.com search; score 0.2592): rank 1 of 5 relevant
- kept `modood/Administrative-divisions-of-China` (javascript, 21031 stars; by discovery code; confirmed by api.github.com search; score 0.1701): rank 5 of 5 relevant
- kept `redisson/redisson` (java, 24434 stars; by discovery code; confirmed by api.github.com search; score 0.1997): rank 4 of 5 relevant
- kept `simdjson/simdjson` (c++, 24793 stars; by discovery code; confirmed by api.github.com search; score 0.2387): rank 2 of 5 relevant
- kept `SwiftyJSON/SwiftyJSON` (swift, 22916 stars; by discovery code; confirmed by api.github.com search; score 0.2373): rank 3 of 5 relevant
- dropped: README closer to dom:command-line-parsing (11), README closer to dom:dependency-injection (2), README closer to dom:http-client-implementation (1), README closer to dom:logging (1), README closer to dom:orm-object-relational-mapping (3), README closer to dom:schema-data-validation (1), README closer to dom:unit-testing-frameworks (4), README missing or too short to judge (2), already in the world (6), fewer than 300 stars (7), fork or archived (1), language not one the world knows (2), not among the 30 best by text and popularity (63), registry find beyond the first 20 (24), registry find not confirmed by a GitHub lookup (2)

## Fetch

- `google/flatbuffers` fetched v25.12.19, licence Apache-2.0; sections read 4
- `modood/Administrative-divisions-of-China` not kept: no licence file recognised
- `redisson/redisson` fetched default-branch, licence Apache-2.0; sections read 4
- `simdjson/simdjson` fetched v5.4.1, licence Apache-2.0 OR MIT; sections read 4
- `SwiftyJSON/SwiftyJSON` fetched 5.0.2, licence MIT; sections read 4

## Extraction: dropped items


## World diff

```json
{
 "applications_added": [
  "app:cpp:flatbuffers",
  "app:cpp:simdjson",
  "app:java:redisson",
  "app:swift:swiftyjson"
 ],
 "capabilities_added": [],
 "capabilities_merged": [],
 "capabilities_removed": [],
 "capabilities_with_2plus_peers": {
  "after": 24,
  "before": 24
 },
 "domain_capabilities_with_2plus_peers": {
  "after": 3,
  "before": 3
 },
 "domains_added": [],
 "languages_added": [
  "swift"
 ]
}
```

## Gap diffs

- **jsoncpp**: fit {'absent': 14, 'full': 7, 'partial': 2, 'review': 9, 'undetermined': 11} -> {'full': 7, 'partial': 2, 'absent': 14, 'undetermined': 11, 'review': 9}; verdicts reused 43, asked 0; v1 rule reproduces the previous fit: False

## Operation queue (Stage 1c input)

- `unmapped:choice`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:error-reporting`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:pattern`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:structure`: 2 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:coercion`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:default`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:help-docs`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:other`: 1 gaps; pending (drafting runs in `repoforge ops draft`)
- `unmapped:presence`: 1 gaps; pending (drafting runs in `repoforge ops draft`)

## Review queue: 9 items

- absence: 9
