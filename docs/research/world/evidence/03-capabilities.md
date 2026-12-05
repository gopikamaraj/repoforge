# Stage 3 — capabilities, backed by evidence

**Extraction was model-driven. The quotes are verified against the cache by code; the interpretation of each quote (the capability's name, rule and examples) is the model's and is not verified.**

- Sections read: 295 across 64 applications (at most 5 each, picked by code: behaviour-dense sections first, at most half from one file).
- Per-application capabilities returned by the model: 773; kept 591, dropped 182.
- Sections whose answer was invalid twice: 0.
- Canonical capabilities after merging: 551; evidence quotes: 663.
- **Quotes that match the cache verbatim at their offset: 663 of 663** (re-read from the cache after the graph was written).
- Quotes located only after collapsing whitespace (stored as the exact cached slice): 201 of 675.
- Validator errors on the graph: 0. Invalid model answers (retried): 0.

## Drops by reason code

| Reason | Count |
|---|---|
| QUOTE_NOT_FOUND | 90 |
| EXAMPLE_NOT_LITERAL | 54 |
| EXAMPLE_VAGUE | 24 |
| QUOTE_TOO_SHORT | 7 |
| RULE_INCOMPLETE | 3 |
| EXAMPLES_IDENTICAL | 3 |
| EXAMPLE_EMPTY | 1 |

## Merges

- Merge candidate groups proposed by code: 29 groups answered by the model. Candidates are components of the token-similarity graph (Jaccard ≥ 0.15, at most 10 members, members from different applications).
- Groups the model formed and code accepted (≥ 2 members): 27; members code refused because their rule kind (error vs value) differed from the representative's: 2.
- Per-application capabilities merged into another: 40.

## Capabilities per domain

| Domain | Canonical | With ≥ 2 applications | Families (top 4) |
|---|---|---|---|
| command-line parsing | 72 | 4 | coercion 11, default 10, pattern 10, presence 8 |
| Concurrency and parallelism primitives | 67 | 1 | other 20, collection 10, presence 6, bound-range 6 |
| Cryptography | 34 | 0 | other 12, pattern 4, error-reporting 4, coercion 3 |
| Date and time manipulation | 25 | 2 | other 5, bound-range 5, structure 4, error-reporting 4 |
| Dependency injection | 19 | 0 | other 10, presence 5, cross-field 3, bound-range 1 |
| HTTP client implementation | 60 | 2 | pattern 19, other 14, error-reporting 7, coercion 5 |
| JSON parsing and serialisation | 43 | 3 | coercion 9, pattern 6, presence 4, error-reporting 4 |
| Logging | 47 | 3 | other 12, pattern 10, error-reporting 7, default 6 |
| ORM (Object-Relational Mapping) | 29 | 0 | other 7, structure 7, pattern 5, bound-length 2 |
| Regular expression engines | 27 | 0 | pattern 23, bound-range 2, bound-length 1, normalise-trim 1 |
| schema/data validation | 54 | 4 | presence 15, pattern 9, error-reporting 8, other 5 |
| Unit testing frameworks | 74 | 1 | other 20, collection 14, pattern 8, bound-range 6 |

## Capabilities per application

| Application | Kept | Canonical it has |
|---|---|---|
| app:c:hyperscan | 11 | 11 |
| app:c:openssl | 10 | 10 |
| app:c:sodium-libsodium | 0 | 0 |
| app:cpp:google-test | 13 | 13 |
| app:cpp:hypodermic | 6 | 6 |
| app:cpp:jsoncpp | 6 | 6 |
| app:cpp:nlohmann-json | 10 | 9 |
| app:cpp:rapidjson | 14 | 14 |
| app:cpp:re2 | 8 | 8 |
| app:cpp:spdlog | 11 | 11 |
| app:cpp:std-thread | 12 | 12 |
| app:cpp:tbb-threading-building-blocks | 17 | 17 |
| app:csharp:entity-framework-core | 10 | 10 |
| app:csharp:nunit | 6 | 6 |
| app:csharp:serilog | 3 | 3 |
| app:go:cobra | 19 | 19 |
| app:go:gorm | 3 | 3 |
| app:go:validator | 15 | 15 |
| app:go:zap | 5 | 3 |
| app:java:akka | 8 | 8 |
| app:java:bouncy-castle | 5 | 5 |
| app:java:dagger | 7 | 7 |
| app:java:gson | 3 | 3 |
| app:java:guice | 1 | 1 |
| app:java:hibernate-orm | 7 | 7 |
| app:java:httpclient | 6 | 6 |
| app:java:junit | 15 | 15 |
| app:java:log4j | 14 | 14 |
| app:java:rxjava | 19 | 19 |
| app:java:tink | 13 | 13 |
| app:javascript:axios | 17 | 17 |
| app:javascript:commander-js | 17 | 17 |
| app:javascript:jest | 14 | 13 |
| app:javascript:joi | 8 | 8 |
| app:javascript:luxon | 12 | 12 |
| app:javascript:sequelize | 0 | 0 |
| app:javascript:winston | 13 | 13 |
| app:javascript:yup | 13 | 13 |
| app:php:guzzle | 15 | 15 |
| app:python:argparse | 16 | 15 |
| app:python:arrow | 10 | 10 |
| app:python:click | 13 | 13 |
| app:python:cryptography | 6 | 6 |
| app:python:httpx | 6 | 5 |
| app:python:json-schema | 7 | 7 |
| app:python:loguru | 6 | 6 |
| app:python:pydantic | 9 | 8 |
| app:python:pytest | 16 | 16 |
| app:python:ray | 12 | 12 |
| app:python:requests | 15 | 14 |
| app:python:sqlalchemy | 7 | 7 |
| app:python:typer | 5 | 5 |
| app:ruby:rspec | 13 | 12 |
| app:rust:chrono | 5 | 5 |
| app:rust:clap | 13 | 10 |
| app:rust:reqwest | 5 | 5 |
| app:rust:rust-regex | 8 | 8 |
| app:rust:serde | 5 | 3 |
| app:rust:serde-json | 13 | 13 |
| app:rust:tokio | 0 | 0 |
| app:typescript:inversifyjs | 1 | 1 |
| app:typescript:nestjs | 4 | 4 |
| app:typescript:prisma | 2 | 2 |
| app:typescript:zod | 8 | 8 |

## Five random capabilities, in full (seed 20261201)

### `cap:cryptography:configure-incoming-stream-handling-policy`
- domain `dom:cryptography`, family `error-reporting`, effects ['raises-error']
- The user can define how the system reacts to incoming streams by setting a specific policy and an application error code.
- given When a policy is set via the provided function; when the policy is set to a specific mode; then the system handles incoming streams according to that mode's rules
  - example: `SSL_set_incoming_stream_policy(ssl, SSL_INCOMING_STREAM_POLICY_ACCEPT, 0)` → `incoming streams are placed on the accept queue`
  - example: `SSL_set_incoming_stream_policy(ssl, SSL_INCOMING_STREAM_POLICY_REJECT, 5)` → `incoming streams automatically have both their receiving and sending parts handled via non-normal termination`
  - evidence (app:c:openssl): `app:c:openssl@2c112b259312/doc/designs/quic-design/quic-api.md` @ 45999: "Sets the policy for incoming streams."

### `cap:http-client-implementation:representing-failed-http-request-errors`
- domain `dom:http-client-implementation`, family `error-reporting`, effects ['network', 'raises-error', 'reads-config', 'reads-input']
- An error object can be created to encapsulate details about a failed network request.
- given when an HTTP request fails; when an HTTP request fails; then an error object is thrown containing request and response details
  - example: `new AxiosError('Network Error', 'ERR_CONNECT', config, request, response)` → `an error object with properties config, code, request, and response`
  - example: `error.isAxiosError` → `true`
  - evidence (app:javascript:axios): `app:javascript:axios@335e2f8464f5/docs/pages/advanced/api-reference.md` @ 3879: "The `AxiosError` class is an error class that is thrown when an HTTP request fails."

### `cap:cryptography:enforcement-of-package-import-constraints`
- domain `dom:cryptography`, family `coercion`, effects ['raises-error', 'secrets']
- The build system prevents specific subpackages from importing certain API classes to maintain architectural separation.
- given a class in `org.bouncycastle.openpgp.operator`; when it attempts to import `org.bouncycastle.openpgp.api.*`; then the checkstyle build task fails
  - example: `import org.bouncycastle.openpgp.api.PGPSecretKey;` → `Disallowed import - org.bouncycastle.openpgp.api.<X>. [ImportControl]`
  - example: `:pg:checkstyleMain` → `failure`
  - evidence (app:java:bouncy-castle): `app:java:bouncy-castle@27266c7ca683/docs/claude/architecture.md` @ 14844: "failing `:pg:checkstyleMain` with `Disallowed import - org.bouncycastle.openpgp.api.<X>. [ImportControl]`."
  - evidence (app:java:bouncy-castle): `app:java:bouncy-castle@27266c7ca683/docs/claude/architecture.md` @ 14554: "`org.bouncycastle.openpgp.operator` (and subpackages) must not import `org.bouncycastle.openpgp.api.*`"

### `cap:http-client-implementation:handling-of-build-specific-transport-capabilities`
- domain `dom:http-client-implementation`, family `pattern`, effects ['raises-error']
- Requests for features not supported by the current environment's build result in request failures.
- given A request requires a specific crypto method or transport; when The underlying build (like libcurl or PHP) does not support it; then A request exception is thrown instead of an invalid argument exception
  - example: `'crypto_method' => 771` → `RequestException (if libcurl lacks TLS 1.3)`
  - example: `'proxy' => 'tls://example.com'` → `RequestException (if OpenSSL is missing)`
  - evidence (app:php:guzzle): `app:php:guzzle@ba6574fd975a/UPGRADING.md` @ 33083: "A few build- or version-specific rejections that previously threw
`InvalidArgumentException` now throw `RequestException`"

### `cap:date-and-time-manipulation:verify-equality-of-specific-calendar-units`
- domain `dom:date-and-time-manipulation`, family `other`, effects ['pure']
- Determine if two instances share the same value for a specific calendar component like year or day.
- given two time instances and a unit; when checking for same calendar component; then it returns true if both instances share that specific calendar unit
  - example: `d1.hasSame(d2, 'year')` → `true`
  - example: `d1.hasSame(d2, 'day')` → `true`
  - evidence (app:javascript:luxon): `app:javascript:luxon@4262a38ded77/docs/math.md` @ 6157: "You may also use `#hasSame` to make more subtle comparisons:"

