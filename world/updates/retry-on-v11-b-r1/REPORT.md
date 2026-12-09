# World update `retry-on-v11-b-r1`

- Domain: `dom:retry-and-backoff-policies` (new, defined by the local model); base version 11; sources auto, local; review `auto`.
- Frontier model: not requested.
- Model calls: 0 (tokens in 0, out 0); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 56 candidates, 4 kept (README missing or too short 2, kept 4, not in the README pool 4, registry find beyond the first 20 15, relevant, below the top N 24, too few stars 7) |
| 3 fetch | 4 fetched, 0 failed; sections kept 43, dropped build 1, meta 1, too-short 1 |
| 4 extraction | 18 kept, 8 dropped (EXAMPLE_VAGUE 3, QUOTE_NOT_FOUND 5); second check supported 10 |
| 5 merge | 0 into existing, 2 new groups, 14 singles, 0 queued |
| 6 review | 0 merges and 15 new capabilities accepted; 0 queued |
| 7 version | 4 libraries, 15 capabilities added; 0 merges; 2+ peers (domain) 0 -> 2 |
| 8 re-fit | click: gaps 26 -> 26, review 0; zod: gaps 25 -> 25, review 0; jsoncpp: gaps 27 -> 27, review 0 |
| 9 operations | 19 groups over 78 uncovered gaps |

## Discovery

- kept `connor4312/cockatiel` (javascript, 1843 stars; by discovery code; confirmed by registry.npmjs.org record + api.github.com repository lookup; score 0.2523): rank 2 of 28 relevant
- kept `coveooss/exponential-backoff` (javascript, 410 stars; by discovery code; confirmed by registry.npmjs.org record + api.github.com repository lookup; score 0.2428): rank 3 of 28 relevant
- kept `ihrwein/backoff` (rust, 343 stars; by discovery code; confirmed by crates.io record + api.github.com repository lookup; score 0.2624): rank 1 of 28 relevant
- kept `JustinBeckwith/retry-axios` (typescript, 517 stars; by discovery code; confirmed by api.github.com search; score 0.2409): rank 4 of 28 relevant
- dropped: README missing or too short to judge (2), fewer than 300 stars (7), not among the 30 best by text and popularity (4), registry find beyond the first 20 (15), relevant, below the top 4 (24)

## Fetch

- `connor4312/cockatiel` fetched v3.2.1, licence MIT; sections read 4
- `coveooss/exponential-backoff` fetched v3.1.3, licence Apache-2.0; sections read 3
- `ihrwein/backoff` fetched v0.4.0, licence Apache-2.0 OR MIT; sections read 4
- `JustinBeckwith/retry-axios` fetched v3.2.1, licence Apache-2.0; sections read 2

## Extraction: dropped items

- `pcap:javascript:cockatiel:success-event-notification`: QUOTE_NOT_FOUND Fires on the policy when a request successfully completes and some successful value will be returned
- `pcap:javascript:cockatiel:handled-failure-event-notification`: QUOTE_NOT_FOUND Fires on the policy when a request fails *due to a handled reason* fails and will give rejection to 
- `pcap:javascript:cockatiel:abort-signal-propagation`: QUOTE_NOT_FOUND You can optionally pass an abort signal to the execute() function, and the function will always be c
- `pcap:rust:backoff:support-exponential-backoff-algorithm`: EXAMPLE_VAGUE outcome: 'e.g.'
- `pcap:rust:backoff:support-sync-and-async-execution`: EXAMPLE_VAGUE input: '...'
- `pcap:rust:backoff:asynchronous-retry-execution`: EXAMPLE_VAGUE input: '...'
- `pcap:typescript:retry-axios:filter-retries-by-http-status-codes`: QUOTE_NOT_FOUND The response status codes to retry.  Supports a double array with a list of ranges.
- `pcap:typescript:retry-axios:select-backoff-strategy`: QUOTE_NOT_FOUND You can set the backoff type. options are 'exponential' (default), 'static' or 'linear'

## World diff

```json
{
 "applications_added": [
  "app:javascript:cockatiel",
  "app:javascript:exponential-backoff",
  "app:rust:backoff",
  "app:typescript:retry-axios"
 ],
 "capabilities_added": [
  "cap:retry-and-backoff-policies:conditional-error-handling-via-filter",
  "cap:retry-and-backoff-policies:configure-initial-attempt-delay",
  "cap:retry-and-backoff-policies:configure-maximum-retry-attempts",
  "cap:retry-and-backoff-policies:control-initial-attempt-delay",
  "cap:retry-and-backoff-policies:custom-delay-logic-via-function",
  "cap:retry-and-backoff-policies:custom-retry-decision-logic",
  "cap:retry-and-backoff-policies:distinguish-transient-and-permanent-errors",
  "cap:retry-and-backoff-policies:execute-function-with-policy-behavior",
  "cap:retry-and-backoff-policies:limit-maximum-delay-between-attempts",
  "cap:retry-and-backoff-policies:provide-fallback-value-on-failure",
  "cap:retry-and-backoff-policies:retry-function-with-exponential-delay",
  "cap:retry-and-backoff-policies:retry-operations-with-backoff-policies",
  "cap:retry-and-backoff-policies:sequential-delay-with-final-value-persistence",
  "cap:retry-and-backoff-policies:stateful-backoff-with-custom-state-tracking",
  "cap:retry-and-backoff-policies:treat-return-values-as-errors"
 ],
 "capabilities_merged": [],
 "capabilities_removed": [],
 "capabilities_with_2plus_peers": {
  "after": 26,
  "before": 24
 },
 "domain_capabilities_with_2plus_peers": {
  "after": 2,
  "before": 0
 },
 "domains_added": [
  "dom:retry-and-backoff-policies"
 ],
 "languages_added": []
}
```

## Gap diffs

- **click**: fit {'absent': 25, 'full': 63, 'partial': 3, 'review': 0, 'undetermined': 15} -> {'full': 63, 'partial': 3, 'absent': 25, 'undetermined': 15, 'review': 0}; verdicts reused 106, asked 0; v1 rule reproduces the previous fit: False
- **zod**: fit {'absent': 28, 'full': 39, 'partial': 8, 'review': 0, 'undetermined': 38} -> {'full': 39, 'partial': 8, 'absent': 28, 'undetermined': 38, 'review': 0}; verdicts reused 113, asked 0; v1 rule reproduces the previous fit: False
- **jsoncpp**: fit {'absent': 24, 'full': 10, 'partial': 6, 'review': 0, 'undetermined': 19} -> {'full': 10, 'partial': 6, 'absent': 24, 'undetermined': 19, 'review': 0}; verdicts reused 59, asked 0; v1 rule reproduces the previous fit: False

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

