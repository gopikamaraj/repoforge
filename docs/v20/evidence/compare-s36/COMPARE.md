# World experiments compared

| run | inputs | libraries (langs) | +libs | capabilities | +caps | merges | 2+ peers | review pending | model calls | tokens in/out | seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s36-a | peers | 13 (5) | 3 | 43 | 0 | 0 | 3 | 86 | 0 | 0/0 | 108 |
| s36-b | peers,discovery | 14 (5) | 4 | 43 | 0 | 0 | 3 | 86 | 0 | 0/0 | 91 |
| s36-c | peers,discovery,local | 13 (5) | 3 | 58 | 15 | 0 | 3 | 111 | 29 | 34039/12042 | 223 |
| s36-d | peers,discovery,local,human | 13 (5) | 3 | 59 | 16 | 0 | 3 | 109 | 29 | 35580/11853 | 162 |

## Gaps per repository (gaps / covered by the catalogue / disagreements in review)

- s36-a: click 14/0/28; jsoncpp 13/0/9; zod 8/0/49
- s36-b: click 14/0/28; jsoncpp 13/0/9; zod 8/0/49
- s36-c: click 14/0/28; jsoncpp 23/0/12; zod 11/0/59
- s36-d: click 14/0/28; jsoncpp 20/0/15; zod 16/0/53

## Dropped items by reason

- s36-a: discovery {'kept': 3}; sections {'build': 20, 'contributing': 2, 'low-density': 13, 'meta': 9, 'not-docs': 4, 'too-short': 53}; extraction {}
- s36-b: discovery {'README closer to another domain': 23, 'README missing or too short': 2, 'already in the world': 10, 'fork or archived': 1, 'kept': 5, 'language not one the world knows': 2, 'not in the README pool': 65, 'registry find beyond the first 20': 24, 'registry find not confirmed by a GitHub lookup': 2, 'too few stars': 7}; sections {'build': 25, 'contributing': 3, 'low-density': 19, 'meta': 17, 'not-docs': 4, 'too-short': 64}; extraction {}
- s36-c: discovery {'README closer to another domain': 24, 'README missing or too short': 2, 'already in the world': 11, 'fork or archived': 1, 'kept': 4, 'language not one the world knows': 2, 'not in the README pool': 67, 'registry find beyond the first 20': 24, 'registry find not confirmed by a GitHub lookup': 2, 'too few stars': 7}; sections {'build': 20, 'contributing': 2, 'low-density': 13, 'meta': 9, 'not-docs': 4, 'too-short': 53}; extraction {'EXAMPLE_NOT_LITERAL': 7, 'EXAMPLE_VAGUE': 1, 'QUOTE_NOT_FOUND': 3}
- s36-d: discovery {'README closer to another domain': 24, 'README missing or too short': 2, 'already in the world': 11, 'fork or archived': 1, 'kept': 4, 'language not one the world knows': 2, 'not in the README pool': 67, 'registry find beyond the first 20': 24, 'registry find not confirmed by a GitHub lookup': 2, 'too few stars': 7}; sections {'build': 20, 'contributing': 2, 'low-density': 13, 'meta': 9, 'not-docs': 4, 'too-short': 53}; extraction {'EXAMPLE_NOT_LITERAL': 4, 'EXAMPLE_VAGUE': 1, 'QUOTE_NOT_FOUND': 5}

## Unique contributions (capabilities only that run found or extended)

- s36-a: 0
- s36-b: 0
- s36-c: 7 (cap:json-parsing-and-serialisation:compare-json-values-for-equality, cap:json-parsing-and-serialisation:configure-csv-field-and-line-delimiters, cap:json-parsing-and-serialisation:limit-maximum-nesting-depth-during-parsing, cap:json-parsing-and-serialisation:manage-csv-header-and-column-metadata, cap:json-parsing-and-serialisation:managing-json-type-identifiers, cap:json-parsing-and-serialisation:thread-safe-and-immutable-object-mapping, ...)
- s36-d: 8 (cap:json-parsing-and-serialisation:accept-a-trailing-comma-when-reading-json, cap:json-parsing-and-serialisation:compare-two-json-values-for-equality, cap:json-parsing-and-serialisation:convert-byte-position-to-line-and-column, cap:json-parsing-and-serialisation:create-non-owning-view-of-json-value, cap:json-parsing-and-serialisation:fail-immediately-on-structural-json-errors, cap:json-parsing-and-serialisation:ignore-unknown-properties-when-deserializing, ...)

## Pairwise overlap (Jaccard of the capability sets each run found or extended)

- s36-a vs s36-b: None
- s36-a vs s36-c: 0.0
- s36-a vs s36-d: 0.0
- s36-b vs s36-c: 0.0
- s36-b vs s36-d: 0.0
- s36-c vs s36-d: 0.348
