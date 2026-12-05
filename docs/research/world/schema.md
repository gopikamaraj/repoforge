# The world graph schema

Code: `src/repoforge/world/schema.py`. Tests: `tests/unit/test_world_schema.py` (no model, no network). Serialised as one sorted JSON file per kind under `world/graph/` (`domains.json`, `applications.json`, `capabilities.json`, `evidence.json`, `scenarios.json`, `edges.json`); two dumps of the same graph are byte-identical, whatever order it was built in.

## Nodes

| Node | Fields | Id |
|---|---|---|
| **Domain** | id, name, one-paragraph description | `dom:<slug(name)>` |
| **Application** | id, name, domain ids (≥ 1), language, repo URL, docs URLs, licence, version (`<tag or branch>@<sha>`) | `app:<language>:<slug(name)>` |
| **Capability** | id, domain id, name, description, family, rule (given / when / then), examples (≥ 2, each a literal input and a literal outcome), effect tags, sources (the per-application capabilities merged into it) | `cap:<domain slug>:<slug(name)>` |
| **Evidence** | either a code symbol (repo, pin, file, symbol) or a docs quote (cache entry, exact excerpt, character offset, optional date) | `ev:<sha256 of its content, 10 hex>` |
| **Scenario** | id, capability id, text (2–4 sentences: who wants it and why), evidence ids | `scn:<capability slug>:<hash>` |

Ids are derived from canonical names or content (`make_id`, `short_hash`), never from run order, so a rebuild gives the same ids.

## Edges

| Edge | From → to | Carries |
|---|---|---|
| `has` | application → capability | status `full` or `partial`, evidence ids (at least one) |
| `lacks` | application → capability | status `absent`, the mechanical absence checks (at least one), optional evidence |
| `refines` | capability → capability | – |
| `conflicts-with` | capability → capability | – |
| `motivates` | scenario → capability | – |
| `maps-to` | capability → IR shape | the shape id and its catalogue ops (Stage 7) |

## The validator (`schema.validate`)

It returns every problem as text; an empty list means valid. It checks:
- the schema (pydantic, `extra="forbid"`): a capability with fewer than 2 examples, or a scenario outside 2–4 sentences, does not even construct;
- every id is unique;
- every edge's endpoints exist (applications, capabilities, scenarios, evidence);
- every `has` edge has evidence, and every `lacks` edge has at least one absence check;
- no application both has and lacks one capability;
- the rule form is complete;
- ids are derived from names (`app:<language>:<name>`, `dom:<name>`, `cap:<domain>:<name>`).

## Worked example

A docs quote backs one library's capability, and a target that lacks it gets a `lacks` edge with its checks:

```json
{"domains": [{"id": "dom:schema-data-validation", "name": "schema/data validation",
              "description": "Libraries that check data against a declared schema ..."}],
 "applications": [{"id": "app:typescript:zod", "name": "zod", "domain_ids": ["dom:schema-data-validation"],
                   "language": "typescript", "repo_url": "https://github.com/colinhacks/zod",
                   "docs_urls": ["https://raw.githubusercontent.com/colinhacks/zod/<sha>/README.md"],
                   "licence": "MIT", "version": "v4.1.12@<sha>"}],
 "capabilities": [{"id": "cap:schema-data-validation:minimum-string-length",
                   "domain_id": "dom:schema-data-validation", "name": "Minimum string length",
                   "family": "bound-length",
                   "rule": {"given": "a string schema with a minimum length N",
                            "when": "a string shorter than N characters is validated",
                            "then": "validation fails with an error"},
                   "examples": [{"input": "z.string().min(3).parse(\"ab\")", "outcome": "ZodError (too_small)"},
                                {"input": "z.string().min(3).parse(\"abc\")", "outcome": "\"abc\""}],
                   "effect_tags": ["raises-error"], "sources": ["pcap:typescript:zod:minimum-string-length"]}],
 "evidence": [{"kind": "docs", "id": "ev:3f2a9c0d1b", "cache_entry": "app:typescript:zod@<sha12>/packages/docs/content/api.mdx",
               "excerpt": "z.string().min(5);", "offset": 10233}],
 "edges": [{"kind": "has", "application": "app:typescript:zod",
            "capability": "cap:schema-data-validation:minimum-string-length", "status": "full",
            "evidence_ids": ["ev:3f2a9c0d1b"]},
           {"kind": "lacks", "application": "app:python:click",
            "capability": "cap:schema-data-validation:minimum-string-length", "status": "absent",
            "checks": [{"check": "public-name", "pattern": "min_length", "hits": 0, "where": []},
                       {"check": "parameter", "pattern": "min_length", "hits": 0, "where": []},
                       {"check": "source-grep", "pattern": "\\b(?:min_length)\\b", "hits": 0, "where": []},
                       {"check": "docs-mention", "pattern": "\\b(?:min length|min_length)\\b", "hits": 0, "where": []}]}]}
```

(The values above are illustrative of the shape; the real graph is in `world/graph/`.) The validator accepts it: both endpoints of each edge exist, the `has` edge cites evidence, the `lacks` edge records its checks, and the capability has two concrete examples.
