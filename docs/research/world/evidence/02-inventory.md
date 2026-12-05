# Stage 2 — the world inventory

Built before any target was fitted. The model (gemma4:26b, local) proposed 12 domains and, per domain, up to 9 applications; code kept an application only if `git ls-remote` found its repository on github.com, a depth-1 sparse clone of its latest stable release tag (or default branch) succeeded, a licence file was recognised, and at least one documentation file was cached. A domain needs 3 qualifying applications; each keeps at most 6 (required members first, then round-robin over languages in the model's order).

Files: `world/inventory.json`, `world/inventory-report.json` (every candidate and its check), `world/fetch-log.json`, `world/cache-index.json` (URL, retrieval date and SHA-256 of every cached file; the files themselves are in the git-ignored `world/cache/`).

**Totals:** 12 domains (9 outside the three hackathon domains), 64 applications, 4694 cached files, 50.5 MB. Hosts contacted: github.com only (git). Refused hosts: none. Invalid model answers: 0. Model calls: 13.

The three hackathon repositories (click, zod, jsoncpp) are ordinary members: the model proposed all three itself (`source: required` only marks them as members the seed file names; they went through the same checks).

## Domains and applications

| Domain | Apps | Languages | Applications (licence, docs files cached) |
|---|---|---|---|
| command-line parsing | 6 | go, javascript, python, rust | cobra (go, Apache-2.0, 13 docs, 104 kB); commander-js (javascript, MIT, 12 docs, 179 kB); argparse (python, PSF-2.0 OR GPL, 1 docs, 131 kB); click (python, BSD-3-Clause, 42 docs, 311 kB); typer (python, MIT, 72 docs, 504 kB); clap (rust, Apache-2.0 OR MIT, 63 docs, 322 kB) |
| Concurrency and parallelism primitives | 6 | c++, java, python, rust | std-thread (c++, Apache-2.0 OR MIT, 2 docs, 33 kB); tbb-threading-building-blocks (c++, Apache-2.0, 650 docs, 2532 kB); akka (java, Apache-2.0, 250 docs, 713 kB); rxjava (java, Apache-2.0, 40 docs, 720 kB); ray (python, Apache-2.0 OR BSD-3-Clause, 371 docs, 2132 kB); tokio (rust, Apache-2.0 OR MIT, 1 docs, 13 kB) |
| Cryptography | 5 | c, java, python | openssl (c, Apache-2.0, 115 docs, 2524 kB); sodium-libsodium (c, ISC, 1 docs, 43 kB); bouncy-castle (java, MIT, 23 docs, 461 kB); tink (java, Apache-2.0, 83 docs, 406 kB); cryptography (python, Apache-2.0 OR BSD-3-Clause, 254 docs, 14556 kB) |
| Date and time manipulation | 3 | javascript, python, rust | luxon (javascript, MIT, 19 docs, 146 kB); arrow (python, Apache-2.0, 5 docs, 75 kB); chrono (rust, Apache-2.0 OR MIT, 1 docs, 41 kB) |
| Dependency injection | 5 | c++, java, typescript | hypodermic (c++, MIT, 5 docs, 11 kB); dagger (java, Apache-2.0, 2 docs, 20 kB); guice (java, Apache-2.0, 1 docs, 15 kB); inversifyjs (typescript, MIT, 3 docs, 27 kB); nestjs (typescript, MIT, 33 docs, 244 kB) |
| HTTP client implementation | 6 | java, javascript, php, python, rust | httpclient (java, Apache-2.0 OR MPL-2.0, 3 docs, 134 kB); axios (javascript, MIT, 152 docs, 1286 kB); guzzle (php, MIT, 18 docs, 537 kB); httpx (python, BSD-3-Clause, 23 docs, 182 kB); requests (python, Apache-2.0, 14 docs, 171 kB); reqwest (rust, Apache-2.0 OR MIT, 2 docs, 56 kB) |
| JSON parsing and serialisation | 6 | c++, java, rust | jsoncpp (c++, MIT OR Public-Domain, 7 docs, 29 kB); nlohmann-json (c++, MIT, 254 docs, 1360 kB); rapidjson (c++, BSD-3-Clause OR MIT, 28 docs, 308 kB); gson (java, Apache-2.0, 1 docs, 11 kB); serde (rust, Apache-2.0 OR MIT, 3 docs, 19 kB); serde-json (rust, Apache-2.0 OR MIT, 1 docs, 25 kB) |
| Logging | 6 | c#, c++, go, java, javascript, python | serilog (c#, Apache-2.0, 32 docs, 62 kB); spdlog (c++, MIT, 4 docs, 42 kB); zap (go, MIT, 3 docs, 47 kB); log4j (java, Apache-2.0, 150 docs, 1204 kB); winston (javascript, MIT, 6 docs, 152 kB); loguru (python, MIT, 7 docs, 157 kB) |
| ORM (Object-Relational Mapping) | 6 | c#, go, java, javascript, python, typescript | entity-framework-core (c#, MIT, 29 docs, 81 kB); gorm (go, MIT, 1 docs, 3 kB); hibernate-orm (java, Apache-2.0, 162 docs, 1936 kB); sequelize (javascript, MIT, 4 docs, 9 kB); sqlalchemy (python, MIT, 164 docs, 3334 kB); prisma (typescript, Apache-2.0, 144 docs, 801 kB) |
| Regular expression engines | 3 | c, c++, rust | hyperscan (c, BSD-3-Clause OR BSL-1.0, 82 docs, 1309 kB); re2 (c++, BSD-3-Clause, 3 docs, 34 kB); rust-regex (rust, Apache-2.0 OR MIT, 12 docs, 145 kB) |
| schema/data validation | 6 | go, javascript, python, typescript | validator (go, MIT, 3 docs, 30 kB); joi (javascript, BSD-3-Clause, 2 docs, 164 kB); yup (javascript, MIT, 2 docs, 118 kB); json-schema (python, MIT, 13 docs, 115 kB); pydantic (python, MIT, 65 docs, 1115 kB); zod (typescript, MIT, 38 docs, 791 kB) |
| Unit testing frameworks | 6 | c#, c++, java, javascript, python, ruby | google-test (c++, BSD-3-Clause, 27 docs, 536 kB); nunit (c#, MIT, 14 docs, 171 kB); junit (java, GPL, 98 docs, 471 kB); jest (javascript, MIT, 258 docs, 3076 kB); pytest (python, MIT, 263 docs, 1005 kB); rspec (ruby, MIT, 24 docs, 77 kB) |

**Below target:** date/time and regular-expression engines have 3 applications each (the target is 4–6); the other 10 have 5–6. Every domain has at least 3 languages.

## Applications dropped

| Domain | Candidate | Repository | Reason |
|---|---|---|---|
| command-line parsing | flag | golang/go | qualified, not chosen (6 per domain, language spread) |
| command-line parsing | docopt | docopt/docopt | qualified, not chosen (6 per domain, language spread) |
| schema/data validation | Cerberus | python-jsonschema/cerberus | repository not found (git ls-remote failed) |
| schema/data validation | Marshmallow | marshmallow-code/marshmallow | qualified, not chosen (6 per domain, language spread) |
| JSON parsing and serialisation | Jackson | FasterXML/jackson | no licence file recognised |
| JSON parsing and serialisation | encoding/json | golang/go | paths not in the repository: ['src/encoding/json', 'doc/encoding/json.html'] |
| JSON parsing and serialisation | simdjson | simdjson/simdjson | qualified, not chosen (6 per domain, language spread) |
| HTTP client implementation | Go HTTP Client | golang/go | paths not in the repository: ['src/net/http', 'doc/net/http.md'] |
| HTTP client implementation | urllib3 | urllib3/urllib3 | qualified, not chosen (6 per domain, language spread) |
| Logging | logback | qos-ch/logback | qualified, not chosen (6 per domain, language spread) |
| Logging | Python logging | python/cpython | paths not in the repository: ['Lib/logging/__init__.py', 'Lib/logging/__doc__.py'] |
| Cryptography | PyCryptodome | pycryptodome/pycryptodome | repository not found (git ls-remote failed) |
| Cryptography | RustCrypto | RustCrypto/crusty | repository not found (git ls-remote failed) |
| Cryptography | Go Crypto | golang/go | paths not in the repository: ['src/crypto', 'doc/go1.x/crypto'] |
| Date and time manipulation | date-fns | date-fns/date-fns | no licence file recognised |
| Date and time manipulation | Pendulum | dimitri/pendulum | repository not found (git ls-remote failed) |
| Date and time manipulation | Joda-Time | twelvemonkeys/joda-time | repository not found (git ls-remote failed) |
| Date and time manipulation | Time | rails/rails | no licence file recognised |
| Date and time manipulation | Datetime | python/cpython | paths not in the repository: ['Lib/datetime.py', 'docs/library/datetime.html'] |
| ORM (Object-Relational Mapping) | Django ORM | django/django | paths not in the repository: ['docs/ref/models.html'] |
| ORM (Object-Relational Mapping) | Eloquent | laravel/framework | paths not in the repository: ['docs/master/eloquent.md'] |
| Unit testing frameworks | Mocha | mochajs/mocha | qualified, not chosen (6 per domain, language spread) |
| Unit testing frameworks | Vitest | vitest-dev/vitest | qualified, not chosen (6 per domain, language spread) |
| Concurrency and parallelism primitives | Go Concurrency Primitives | golang/go | paths not in the repository: ['src/runtime', 'doc/go1.x.html'] |
| Concurrency and parallelism primitives | asyncio | python/cpython | paths not in the repository: ['Lib/asyncio', 'docs/library/asyncio.html'] |
| Regular expression engines | re | python/cpython | paths not in the repository: ['Lib/re.py', 'Lib/re/__doc__'] |
| Regular expression engines | regex | egorenbrg/regex | repository not found (git ls-remote failed) |
| Regular expression engines | pcre2 | PCRE2/pcre2 | repository not found (git ls-remote failed) |
| Regular expression engines | Oniguruma | oniguruma/oniguruma | repository not found (git ls-remote failed) |
| Regular expression engines | Go regexp | golang/go | paths not in the repository: ['src/regexp', 'doc/regexp.md'] |
| Dependency injection | Spring Framework | spring-projects/spring-framework | paths not in the repository: ['spring-context/docs'] |
| Dependency injection | Dependency Injection | python-dependency-injector/dependency-injector | repository not found (git ls-remote failed) |
| Dependency injection | Fruit | fruit-swift/Fruit | repository not found (git ls-remote failed) |

## Caveats

- **Licences are classified by code from the licence file's text** (`fetch.classify_licence`): a keyword table, not SPDX matching. It can over-report: argparse (CPython's LICENSE) reads `PSF-2.0 OR GPL` because the file discusses GPL compatibility, and junit reads `GPL` because its EPL-2.0 file mentions the GPL as a secondary licence (EPL is not in the table). Recorded as WC-D6.
- Several model proposals were wrong in checkable ways (8 repositories that do not exist, module paths that are not in CPython or Go); the checks caught every one.
- Docs are the repository's own documentation files at the pinned tag; no external docs site was fetched (WC-D7).
