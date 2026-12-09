# World update `s36-d`

- Domain: `dom:json-parsing-and-serialisation` (existing); base version 5; sources auto, local; review `auto`; experiment (never moves ACTIVE).
- Frontier model: not requested.
- Model calls: 29 (tokens in 35580, out 11853); cost $0.00; credential: none (local model).

## Counts per step

| step | result |
|---|---|
| 2 discovery | 144 candidates, 4 kept (README closer to another domain 24, README missing or too short 2, already in the world 11, fork or archived 1, kept 4, language not one the world knows 2, not in the README pool 67, registry find beyond the first 20 24, registry find not confirmed by a GitHub lookup 2, too few stars 7) |
| 3 fetch | 3 fetched, 1 failed; sections kept 794, dropped build 20, contributing 2, low-density 13, meta 9, not-docs 4, too-short 53 |
| 4 extraction | 29 kept, 10 dropped (EXAMPLE_NOT_LITERAL 4, EXAMPLE_VAGUE 1, QUOTE_NOT_FOUND 5); second check supported 14 |
| 5 merge | 1 into existing, 0 new groups, 27 singles, 1 queued |
| 6 review | 0 merges and 16 new capabilities accepted; 13 queued |
| 7 version | 3 libraries, 16 capabilities added; 0 merges; 2+ peers (domain) 3 -> 3 |
| 8 re-fit | click: gaps 14 -> 14, review 28; zod: gaps 8 -> 16, review 53; jsoncpp: gaps 13 -> 20, review 15 |
| 9 operations | 0 groups over 0 uncovered gaps |

## Discovery

- kept `danielaparker/jsoncons` (c++, 864 stars; by person; confirmed by api.github.com search; score 0.2558): named by a person
- kept `FasterXML/jackson-databind` (java, 3756 stars; by person; confirmed by api.github.com repository lookup; score 0.2487): named by a person
- kept `ibireme/yyjson` (c, 3971 stars; by person; confirmed by api.github.com repository lookup; score 0.2354): named by a person
- kept `modood/Administrative-divisions-of-China` (javascript, 21031 stars; by discovery code; confirmed by api.github.com search; score 0.1744): rank 1 of 4 relevant
- dropped: README closer to dom:command-line-parsing (10), README closer to dom:cryptography (1), README closer to dom:dependency-injection (3), README closer to dom:logging (1), README closer to dom:orm-object-relational-mapping (3), README closer to dom:schema-data-validation (1), README closer to dom:unit-testing-frameworks (5), README missing or too short to judge (2), already in the world (11), fewer than 300 stars (7), fork or archived (1), language not one the world knows (2), not among the 30 best by text and popularity (67), registry find beyond the first 20 (24), registry find not confirmed by a GitHub lookup (2)

## Fetch

- `danielaparker/jsoncons` fetched v1.10.0, licence BSL-1.0 OR MIT; sections read 4
- `FasterXML/jackson-databind` fetched default-branch, licence Apache-2.0; sections read 4
- `ibireme/yyjson` fetched 0.13.0, licence MIT; sections read 4
- `modood/Administrative-divisions-of-China` not kept: no licence file recognised

## Extraction: dropped items

- `pcap:cpp:jsoncons:construct-byte-string-from-contiguous-sequence`: QUOTE_NOT_FOUND Constructs a `basic_json` value for a byte string from a contiguous byte sequence provided by `sourc
- `pcap:cpp:jsoncons:suppressing-deprecated-feature-warnings`: EXAMPLE_NOT_LITERAL #define JSONCONS_NO_DEPRECATED
- `pcap:cpp:jsoncons:managing-json-type-identifiers`: QUOTE_NOT_FOUND Use `json_type::null` instead (since 1.5.0).
- `pcap:java:jackson-databind:behavior-configuration-via-feature-flags`: QUOTE_NOT_FOUND MapperFeature, SerializationFeature, DeserializationFeature (in root `databind` package): Feature fl
- `pcap:java:jackson-databind:state-management-via-context-objects`: EXAMPLE_NOT_LITERAL SerializationContext
- `pcap:java:jackson-databind:schema-generation-using-visitor-pattern`: EXAMPLE_NOT_LITERAL JsonFormatVisitorWrapper
- `pcap:java:jackson-databind:serialize-java-objects-to-json-strings`: EXAMPLE_VAGUE outcome: '...'
- `pcap:java:jackson-databind:identify-error-locations-using-json-pointer`: QUOTE_NOT_FOUND Error paths use JSON Pointer notation (RFC 6901): so "/items/0/price" means first item in items arra
- `pcap:c:yyjson:determine-json-value-type-and-subtype`: EXAMPLE_NOT_LITERAL YYJSON_TYPE_BOOL, YYJSON_SUBTYPE_TRUE
- `pcap:c:yyjson:control-floating-point-conversion-speed-and-size`: QUOTE_NOT_FOUND Define as 1 to disable the fast floating-point number conversion in yyjson.<br/>Libc's `strtod/snpri

## World diff

```json
{
 "applications_added": [
  "app:c:yyjson",
  "app:cpp:jsoncons",
  "app:java:jackson-databind"
 ],
 "capabilities_added": [
  "cap:json-parsing-and-serialisation:accept-a-trailing-comma-when-reading-json",
  "cap:json-parsing-and-serialisation:collect-multiple-deserialization-errors",
  "cap:json-parsing-and-serialisation:compare-two-json-values-for-equality",
  "cap:json-parsing-and-serialisation:control-whitespace-trimming-behavior",
  "cap:json-parsing-and-serialisation:convert-byte-position-to-line-and-column",
  "cap:json-parsing-and-serialisation:create-non-owning-view-of-json-value",
  "cap:json-parsing-and-serialisation:creation-of-data-handlers-via-factories",
  "cap:json-parsing-and-serialisation:define-numeric-representation-for-special-values",
  "cap:json-parsing-and-serialisation:fail-immediately-on-structural-json-errors",
  "cap:json-parsing-and-serialisation:generic-type-representation-and-handling",
  "cap:json-parsing-and-serialisation:ignore-unknown-properties-when-deserializing",
  "cap:json-parsing-and-serialisation:limit-maximum-nesting-depth-during-writing",
  "cap:json-parsing-and-serialisation:limit-the-number-of-collected-errors",
  "cap:json-parsing-and-serialisation:performance-optimization-through-handler-caching",
  "cap:json-parsing-and-serialisation:retrieve-detailed-error-information-during-parsing",
  "cap:json-parsing-and-serialisation:thread-safe-object-mapping-operations"
 ],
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
 "languages_added": []
}
```

## Gap diffs

- **click**: fit {'absent': 12, 'full': 54, 'partial': 2, 'review': 28, 'undetermined': 10} -> {'full': 54, 'partial': 2, 'absent': 12, 'undetermined': 10, 'review': 28}; verdicts reused 106, asked 0; v1 rule reproduces the previous fit: False
- **zod**: fit {'absent': 9, 'full': 21, 'partial': 3, 'review': 49, 'undetermined': 15} -> {'full': 22, 'partial': 4, 'absent': 17, 'undetermined': 17, 'review': 53}; verdicts reused 97, asked 16; v1 rule reproduces the previous fit: False
  - new gap `cap:json-parsing-and-serialisation:collect-multiple-deserialization-errors`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:compare-two-json-values-for-equality`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:convert-byte-position-to-line-and-column`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:create-non-owning-view-of-json-value`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:creation-of-data-handlers-via-factories`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:fail-immediately-on-structural-json-errors`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:limit-maximum-nesting-depth-during-writing`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:limit-the-number-of-collected-errors`: not mapped (no mappings for this target)
- **jsoncpp**: fit {'absent': 14, 'full': 7, 'partial': 2, 'review': 9, 'undetermined': 11} -> {'full': 7, 'partial': 2, 'absent': 21, 'undetermined': 14, 'review': 15}; verdicts reused 43, asked 16; v1 rule reproduces the previous fit: False
  - new gap `cap:json-parsing-and-serialisation:compare-two-json-values-for-equality`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:control-whitespace-trimming-behavior`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:creation-of-data-handlers-via-factories`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:define-numeric-representation-for-special-values`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:generic-type-representation-and-handling`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:limit-maximum-nesting-depth-during-writing`: not mapped (no mappings for this target)
  - new gap `cap:json-parsing-and-serialisation:limit-the-number-of-collected-errors`: not mapped (no mappings for this target)

## Operation queue (Stage 1c input)


## Review queue: 109 items

- absence: 96
- capability: 11
- merge: 2
