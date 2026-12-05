# Stage 5 — gaps

A gap is a capability that is `absent` or `partial` in the target and documented (`has`, full) by at least one peer. score = 0.35 peer + 0.25 fit + 0.15 (1 − size) + 0.25 spread (greedy, `world/gaps.py`). A capability with a forbidden effect is rejected before ranking. The top 10 novel gaps (not `upstream_later`) get a model-written scenario, which must have 2–4 sentences, cite listed evidence ids, contain no markup, and pass Stage 6(c).

## click 8.5.1 (`cf19179e`), the existing pin

Gaps 14; eligible 13; rejected for a forbidden effect 1; not novel 0; `upstream_later` 0; scenarios 10. Existing task families: {'collection': 1, 'cross-field': 1, 'normalise-trim': 3, 'other': 2, 'pattern': 3, 'presence': 2, 'source': 1}.

| Rank | Capability | Family | Status | Score (peer / fit / size / spread) | Peers | Flags |
|---|---|---|---|---|---|---|
| 1 | restrict values to custom enums | pattern | absent | 0.7309 (0.85 / 1 / 0.6104 / 0.5) | app:go:cobra, app:python:argparse, app:rust:clap | – |
| 2 | Setting default values for processed options | default | partial | 0.6923 (0.2833 / 1 / 0.3792 / 1.0) | app:javascript:commander-js | – |
| 3 | Customize rendered command links | bound-range | absent | 0.6885 (0.2833 / 1 / 0.4042 / 1.0) | app:go:cobra | – |
| 4 | Disable all completion descriptions | help-docs | absent | 0.6692 (0.2833 / 1 / 0.5333 / 1.0) | app:go:cobra | – |
| 5 | support foreign enum values | choice | absent | 0.6632 (0.2833 / 1 / 0.5729 / 1.0) | app:rust:clap | – |
| 6 | Enforce mandatory individual flags | presence | absent | 0.5776 (0.2833 / 1 / 0.3104 / 0.5) | app:go:cobra | – |
| 7 | Combine multiple argument validation rules | collection | absent | 0.5466 (0.2833 / 1 / 0.5167 / 0.5) | app:go:cobra | – |
| 8 | Flag value file completion with extensions | other | absent | 0.5401 (0.2833 / 1 / 0.5604 / 0.5) | app:go:cobra | – |
| 9 | Customize documentation output via callbacks | help-docs | absent | 0.5351 (0.2833 / 1 / 0.5938 / 0.5) | app:go:cobra | – |
| 10 | Inheriting arguments from parent parsers | default | partial | 0.5316 (0.2833 / 1 / 0.6167 / 0.5) | app:python:argparse | – |
| 11 | Enabling suggestions for mistyped inputs | choice | absent | 0.5142 (0.2833 / 1 / 0.7333 / 0.5) | app:python:argparse | – |
| 12 | Reporting errors during argument creation or usage | help-docs | absent | 0.4887 (0.2833 / 1 / 0.625 / 0.3333) | app:python:argparse | – |
| 13 | Prepend content to rendered files | help-docs | absent | 0.4488 (0.2833 / 1 / 0.7521 / 0.25) | app:go:cobra | – |
| – | Default file completion for arguments | default | absent | rejected: forbidden effect: file-write (file writes outside the task's temp dir) | app:go:cobra | forbidden_effect |

Scenarios:

- **restrict values to custom enums** (ev:811a3e8f9a, ev:99d5ff591d, ev:a652a5be1e): A developer using click needs to restrict command-line option values to a custom set of enums to ensure input validity. This would allow the application to return an error listing possible values when an invalid input is provided. Other libraries such as clap, cobra, and argparse already offer this functionality. [ev:811a3e8f9a, ev:99d5ff591d, ev:a652a5be1e]
- **Setting default values for processed options** (ev:288b893815): A developer using click needs to set default values for processed options so that a starting value is passed as the previous value to the processing function. This functionality allows for cumulative option processing. Other libraries, such as commander-js, already offer this behavior.
- **Customize rendered command links** (ev:0aedf4fdb8): A developer using click wants to customize how command links are rendered in the generated documentation. They need a callback mechanism to return specific strings for command names and references, a feature available in other libraries like cobra. This allows for more flexible and branded output of help text.
- **Disable all completion descriptions** (ev:c43cdc1b0c): A developer using click wants to disable all completion descriptions for their command-line interface to reduce visual noise in the terminal. This functionality allows for a more minimalist user experience during shell autocompletion. Other libraries, such as cobra, already provide this configuration option. [ev:c43cdc1b0c]
- **support foreign enum values** (ev:94c2b8f05d): A developer using click needs to map command-line input strings to enum variants defined in a foreign crate. This functionality would allow the parser to handle external types without requiring modifications to the source crate. Other libraries, such as clap, already provide support for foreign enums.
- **Enforce mandatory individual flags** (ev:d81b5664de): A developer using click needs the ability to mark specific individual flags as mandatory. This ensures the command reports an error if a required flag is missing during execution. Other libraries, such as cobra, already provide this functionality.
- **Combine multiple argument validation rules** (ev:1cc8e8eb2f): A developer using click needs to apply multiple validation rules to a single command argument to ensure data integrity. This would allow the command to proceed only if all specified checks pass. Other libraries, such as cobra, already offer this combination functionality. [ev:1cc8e8eb2f]
- **Flag value file completion with extensions** (ev:ed105c8563): A developer using click needs to restrict shell completion for a flag value to specific file extensions. This functionality allows the CLI to filter files based on their extension during completion. Other libraries, such as cobra, already provide this behavior via specific directives.
- **Customize documentation output via callbacks** (ev:2125b5bec2): A developer using click wants to customize the generated documentation output through callbacks, such as providing a filePrepender or linkHandler function. This would allow them to modify the final output according to specific project logic. Other libraries, such as cobra, already offer this functionality via alternate generation functions.
- **Inheriting arguments from parent parsers** (ev:9e0bc68325, ev:f080660ab3): A developer using click wants to initialize a parser with a list of parent parsers to inherit their arguments and default values. This would allow them to reuse common configurations across multiple commands without duplication. Other libraries, such as argparse, already provide this functionality [ev:9e0bc68325, ev:f080660ab3].

## zod v4.6.7 (`b500a2ee`), its latest release tag

Gaps 36; eligible 25; rejected for a forbidden effect 11; not novel 0; `upstream_later` 0; scenarios 10. Existing task families: none (no tasks for this repository).

| Rank | Capability | Family | Status | Score (peer / fit / size / spread) | Peers | Flags |
|---|---|---|---|---|---|---|
| 1 | validate data type | pattern | partial | 0.8287 (0.85 / 1 / 0.7917 / 1.0) | app:go:validator, app:javascript:yup, app:python:json-schema | – |
| 2 | Return error type for validation results | error-reporting | absent | 0.6829 (0.2833 / 1 / 0.4417 / 1.0) | app:go:validator | – |
| 3 | custom input type for JSON schema | collection | partial | 0.6785 (0.2833 / 1 / 0.4708 / 1.0) | app:python:pydantic | – |
| 4 | Restrict string to alphanumeric characters | other | partial | 0.6785 (0.2833 / 1 / 0.4708 / 1.0) | app:javascript:joi | – |
| 5 | Required value enforcement | presence | partial | 0.6748 (0.2833 / 1 / 0.4958 / 1.0) | app:python:pydantic | – |
| 6 | interpolate variables into JSON values | structure | absent | 0.6673 (0.2833 / 1 / 0.5458 / 1.0) | app:rust:serde-json | – |
| 7 | build JSON values with natural syntax | choice | absent | 0.6566 (0.2833 / 1 / 0.6167 / 1.0) | app:rust:serde-json | – |
| 8 | Detecting JSON parsing errors | coercion | absent | 0.6542 (0.2833 / 1 / 0.6333 / 1.0) | app:cpp:rapidjson | – |
| 9 | extend type validation logic | pattern | partial | 0.6274 (0.5667 / 1 / 0.6396 / 0.5) | app:javascript:yup, app:python:json-schema | – |
| 10 | Enforce base64 padding requirement | presence | partial | 0.5479 (0.2833 / 1 / 0.5083 / 0.5) | app:javascript:joi | – |
| 11 | invalid schema detection | error-reporting | partial | 0.5417 (0.2833 / 1 / 0.55 / 0.5) | app:python:json-schema | – |
| 12 | Bypassing transformations in strict mode | pattern | partial | 0.5412 (0.2833 / 1 / 0.275 / 0.3333) | app:javascript:yup | – |
| 13 | convert JSON values to strings | coercion | partial | 0.5282 (0.2833 / 1 / 0.6396 / 0.5) | app:rust:serde-json | – |
| 14 | Support for arbitrary Java objects | structure | absent | 0.5276 (0.2833 / 1 / 0.6438 / 0.5) | app:java:gson | – |
| 15 | Check for JSON parsing errors | collection | absent | 0.5238 (0.2833 / 1 / 0.6687 / 0.5) | app:cpp:rapidjson | – |
| 16 | use aliases for function parameters | other | absent | 0.5138 (0.2833 / 1 / 0.7354 / 0.5) | app:python:pydantic | – |
| 17 | restrict json schema input type mode | error-reporting | partial | 0.4994 (0.2833 / 1 / 0.5542 / 0.3333) | app:python:pydantic | – |
| 18 | validate object types | presence | partial | 0.4922 (0.2833 / 1 / 0.6021 / 0.3333) | app:python:json-schema | – |
| 19 | Sequential value transformation during casting | pattern | partial | 0.4876 (0.2833 / 1 / 0.4938 / 0.25) | app:javascript:yup | – |
| 20 | Immutability through schema cloning | structure | partial | 0.4781 (0.2833 / 1 / 0.6958 / 0.3333) | app:javascript:yup | – |
| 21 | Configure parsing behavior with flags | coercion | absent | 0.4684 (0.2833 / 1 / 0.7604 / 0.3333) | app:cpp:rapidjson | – |
| 22 | Data casting to specific types | pattern | partial | 0.4682 (0.2833 / 1 / 0.5396 / 0.2) | app:javascript:yup | – |
| 23 | Combine two schemas into one | presence | partial | 0.4648 (0.2833 / 1 / 0.6458 / 0.25) | app:javascript:yup | – |
| 24 | Validate binary format byte integrity | pattern | absent | 0.4483 (0.2833 / 1 / 0.6167 / 0.1667) | app:cpp:nlohmann-json | – |
| 25 | Transform input values during validation | pattern | partial | 0.4349 (0.2833 / 1 / 0.6667 / 0.1429) | app:javascript:yup | – |
| – | Control library linkage type | bound-range | absent | rejected: forbidden effect: code-eval (code evaluation from input) | app:cpp:jsoncpp | forbidden_effect |
| – | Generate amalgamated source and header files | other | absent | rejected: forbidden effect: code-eval (code evaluation from input); file-write (file writes outside the task's temp dir) | app:cpp:jsoncpp | forbidden_effect |
| – | serialize data structure to writer | coercion | partial | rejected: forbidden effect: network (network access) | app:rust:serde-json | forbidden_effect |
| – | Toggle compilation of test executables | other | absent | rejected: forbidden effect: code-eval (code evaluation from input) | app:cpp:jsoncpp | forbidden_effect |
| – | Conditional transformation based on original input | pattern | partial | rejected: forbidden effect: secrets (credential or secret handling) | app:javascript:yup | forbidden_effect |
| – | Early error termination control | collection | partial | rejected: forbidden effect: code-eval (code evaluation from input) | app:javascript:joi | forbidden_effect |
| – | Extend existing schema types with custom logic | structure | partial | rejected: forbidden effect: process-exec (process execution) | app:javascript:yup | forbidden_effect |
| – | Mutate schema prototypes for global extension | structure | partial | rejected: forbidden effect: process-exec (process execution) | app:javascript:yup | forbidden_effect |
| – | Perform partial or filtered struct validation | other | partial | rejected: forbidden effect: secrets (credential or secret handling) | app:go:validator | forbidden_effect |
| – | Removal of unknown object keys | normalise-trim | partial | rejected: forbidden effect: code-eval (code evaluation from input) | app:javascript:joi | forbidden_effect |
| – | Thread-safe singleton validation entry point | collection | partial | rejected: forbidden effect: code-eval (code evaluation from input) | app:go:validator | forbidden_effect |

Scenarios:

- **validate data type** (ev:4eb3f09b7b, ev:7d29789266): A developer using zod needs the ability to validate data types via a mapping of types to test functions within a schema. This functionality would allow for more flexible type determination during validation. Other libraries, such as json-schema and yup, already provide similar capabilities [ev:4eb3f09b7b, ev:7d29789266].
- **Return error type for validation results** (ev:0550d24904): A developer using Zod needs validation functions to return an error type directly upon performing a check. This would allow for more consistent error handling across the application. Other libraries already offer this behavior [ev:0550d24904].
- **custom input type for JSON schema** (ev:3983343f70): A developer using Zod needs to define a JSON schema where the input types differ from the internal field annotation. This ensures that API documentation accurately reflects all allowed input formats for a validator. Other libraries, such as Pydantic, already provide this functionality via specific arguments [ev:3983343f70].
- **Restrict string to alphanumeric characters** (ev:703b2e58e7): A developer using zod needs to restrict string inputs to alphanumeric characters for data validation. This ensures that provided values only contain a-z, A-Z, and 0-9. Other libraries already offer this specific functionality [ev:703b2e58e7].
- **Required value enforcement** (ev:914a55df8b, ev:f311535732): A developer using Zod needs to ensure that basic schema types like strings or numbers fail validation when the input value is undefined. This enforcement ensures that required fields are present in the data. Other libraries, such as Pydantic, already offer this behavior for required fields [ev:914a55df8b, ev:f311535732].
- **interpolate variables into JSON values** (ev:9f77e760c3): A developer using zod needs to interpolate variables and expressions directly into JSON values during object construction. This functionality would allow for more dynamic creation of data structures without manual concatenation. Other libraries, such as serde-json, already provide this capability via macros. [ev:9f77e760c3]
- **build JSON values with natural syntax** (ev:897fc316d7): A developer using Zod wants to construct JSON value objects using natural syntax within their code. This functionality would simplify the creation of complex data structures for testing or configuration. Other libraries, such as serde-json, already provide a macro for this purpose [ev:897fc316d7].
- **Detecting JSON parsing errors** (ev:2bd217110f): A developer using Zod needs to detect and retrieve specific JSON parsing error states when processing input data. This functionality would allow them to identify the exact cause and offset of a failure, similar to capabilities offered by other libraries. Currently, this level of detailed error state retrieval is missing from Zod. [ev:2bd217110f]
- **extend type validation logic** (ev:24a3f2775d, ev:ba1228e3a0): A developer using zod needs to extend type validation logic by providing a custom type checker for extended validators. This would allow validation to succeed when input matches a specific custom definition. Other libraries like json-schema and yup already offer this functionality. [ev:24a3f2775d, ev:ba1228e3a0]
- **Enforce base64 padding requirement** (ev:203d573edd): A developer using Zod needs to ensure that base64 strings are properly padded with '=' characters during validation. This is necessary for compatibility with strict decoding standards. Other libraries already provide this specific padding enforcement [ev:203d573edd].

## entity-framework-core (`3f1e6b1e`), the blind repository

Gaps 10; eligible 7; rejected for a forbidden effect 3; not novel 0; `upstream_later` 0; scenarios 7. Existing task families: none (no tasks for this repository).

| Rank | Capability | Family | Status | Score (peer / fit / size / spread) | Peers | Flags |
|---|---|---|---|---|---|---|
| 1 | Mapping basic Java types to database | structure | absent | 0.6935 (0.2833 / 1 / 0.3708 / 1.0) | app:java:hibernate-orm | – |
| 2 | Convert Java types to other representations | choice | partial | 0.6857 (0.2833 / 1 / 0.4229 / 1.0) | app:java:hibernate-orm | – |
| 3 | sqlite date time storage format | pattern | absent | 0.646 (0.2833 / 1 / 0.6875 / 1.0) | app:python:sqlalchemy | – |
| 4 | Read and write Java types to JDBC | other | partial | 0.6407 (0.2833 / 1 / 0.7229 / 1.0) | app:java:hibernate-orm | – |
| 5 | Managing relationships between different data models | bound-range | absent | 0.6376 (0.2833 / 1 / 0.7438 / 1.0) | app:go:gorm | – |
| 6 | Custom mutability for attribute converters | coercion | absent | 0.6323 (0.2833 / 1 / 0.7792 / 1.0) | app:java:hibernate-orm | – |
| 7 | Automating database schema synchronization | structure | absent | 0.5095 (0.2833 / 1 / 0.7646 / 0.5) | app:go:gorm | – |
| – | Force column quoting | other | partial | rejected: forbidden effect: delete (deletion) | app:python:sqlalchemy | forbidden_effect |
| – | SQLite date bind parameter restriction | structure | partial | rejected: forbidden effect: delete (deletion) | app:python:sqlalchemy | forbidden_effect |
| – | User data value parameterization | structure | partial | rejected: forbidden effect: secrets (credential or secret handling) | app:typescript:prisma | forbidden_effect |

Scenarios:

- **Mapping basic Java types to database** (ev:7e3ccec4c7): A developer using blind-entity-framework-core needs to map basic Java types to a database according to Jakarta Persistence specifications. This ensures that only allowed categories of types are marked as basic for database support. Other libraries, such as hibernate-orm, already provide this behavior [ev:7e3ccec4c7].
- **Convert Java types to other representations** (ev:236cf027dc, ev:fe85e04fcb): A developer using blind-entity-framework-core needs to convert class instances into equivalent Java representations when requested by a partner JDBC type. This functionality allows for the coercion of values to other types during data persistence. Other libraries, such as hibernate-orm, already provide this behavior. [ev:236cf027dc, ev:fe85e04fcb] cornerstone.
- **sqlite date time storage format** (ev:ff1e0a4636): A developer using blind-entity-framework-core needs to store SQLite DATE, TIME, or DATETIME types using a custom string format via a storage_format argument. This functionality is necessary for maintaining specific data formatting requirements within the database. Other libraries already provide this capability [ev:ff1e0a4636].
- **Read and write Java types to JDBC** (ev:0847cf7076): A Java developer using blind-entity-framework-core needs to read and write Java types directly to JDBC via PreparedStatements and ResultSets. This functionality is necessary to ensure data is correctly persisted and retrieved from the database. Other libraries, such as hibernate-orm, already provide this capability [ev:0847cf7076].
- **Managing relationships between different data models** (ev:665f7e71c8): A developer using blind-entity-framework-core needs to define relationships between different data models to manage how entities relate to one another. This functionality would allow the library to handle underlying relational logic for various association types. Other libraries, such as GORM, already provide support for associations like Has One and Many To Many [ev:665f7e71c8].
- **Custom mutability for attribute converters** (ev:06f16415ec): A developer using blind-entity-framework-core needs to define custom mutability plans for attribute converters to control how value mappings are handled. This would allow them to apply a specific mutability plan across all associated mappings, a feature already available in other libraries [ev:06f16415ec].
- **Automating database schema synchronization** (ev:7407664c51): A developer using blind-entity-framework-core needs to automate database schema synchronization during application startup or migration commands. This would ensure tables and columns are automatically updated to match the code structures, a feature provided by other libraries. [ev:7407664c51]

## click 7.1.2 (`1784558e`), Stage 8's back-test pin

Gaps 18; eligible 17; rejected for a forbidden effect 1; not novel 0; `upstream_later` 4; scenarios 0. Existing task families: {'collection': 1, 'cross-field': 1, 'normalise-trim': 3, 'other': 2, 'pattern': 3, 'presence': 2, 'source': 1}.

| Rank | Capability | Family | Status | Score (peer / fit / size / spread) | Peers | Flags |
|---|---|---|---|---|---|---|
| 1 | restrict values to custom enums | pattern | absent | 0.7059 (0.85 / 1 / 0.7771 / 0.5) | app:go:cobra, app:python:argparse, app:rust:clap | – |
| 2 | Customize rendered command links | bound-range | absent | 0.6885 (0.2833 / 1 / 0.4042 / 1.0) | app:go:cobra | – |
| 3 | Reporting errors during type conversion | coercion | absent | 0.6748 (0.2833 / 1 / 0.4958 / 1.0) | app:python:argparse | – |
| 4 | Enforce exactly one flag from a group | bound-length | absent | 0.6695 (0.2833 / 1 / 0.5312 / 1.0) | app:go:cobra | – |
| 5 | support foreign enum values | choice | absent | 0.6632 (0.2833 / 1 / 0.5729 / 1.0) | app:rust:clap | – |
| 6 | Customize documentation output via callbacks | help-docs | absent | 0.6601 (0.2833 / 1 / 0.5938 / 1.0) | app:go:cobra | – |
| 7 | Inheriting arguments from parent parsers | default | partial | 0.6566 (0.2833 / 1 / 0.6167 / 1.0) | app:python:argparse | upstream_later |
| 8 | Prevent mutually exclusive flag usage | cross-field | absent | 0.5732 (0.2833 / 1 / 0.3396 / 0.5) | app:go:cobra | – |
| 9 | automatic option name generation | other | partial | 0.5529 (0.2833 / 1 / 0.475 / 0.5) | app:python:typer | upstream_later |
| 10 | Enforce mandatory individual flags | presence | absent | 0.5526 (0.2833 / 1 / 0.4771 / 0.5) | app:go:cobra | – |
| 11 | Validate argument type callability | coercion | partial | 0.5473 (0.2833 / 1 / 0.5125 / 0.5) | app:python:argparse | upstream_later |
| 12 | Combine multiple argument validation rules | collection | absent | 0.5466 (0.2833 / 1 / 0.5167 / 0.5) | app:go:cobra | – |
| 13 | Reporting errors during argument creation or usage | help-docs | absent | 0.5304 (0.2833 / 1 / 0.625 / 0.5) | app:python:argparse | – |
| 14 | Enabling suggestions for mistyped inputs | choice | absent | 0.5142 (0.2833 / 1 / 0.7333 / 0.5) | app:python:argparse | – |
| 15 | custom option name definition | other | partial | 0.4817 (0.2833 / 1 / 0.5333 / 0.25) | app:python:typer | upstream_later |
| 16 | Prepend content to rendered files | help-docs | absent | 0.4697 (0.2833 / 1 / 0.7521 / 0.3333) | app:go:cobra | – |
| 17 | Flag value file completion with extensions | other | absent | 0.4568 (0.2833 / 1 / 0.5604 / 0.1667) | app:go:cobra | – |
| – | Default file completion for arguments | default | absent | rejected: forbidden effect: file-write (file writes outside the task's temp dir) | app:go:cobra | forbidden_effect |

**Caveats.**
- Families come from a keyword lexicon (`world/families.json`) and are coarse.
- Most gaps have one peer: Stage 3 merged only 40 per-application capabilities.
- One click scenario first came back with repeated `<tool_call|>` markup inside the string. A malformed-text check now rejects such text, and the scenario was re-asked.
