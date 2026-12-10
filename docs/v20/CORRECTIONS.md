# World corrections

A correction never rewrites history. It is a new world version, made by `repoforge world correct` from a spec kept in
`runs/world/<id>/correction.json`, with no model and no network. It replays byte for byte (`--mode replay`).

## C1: provenance and wrong discovery finds (world version 15, parent 14)
Spec: `docs/v20/evidence/correction-C1.json`. Decided by the owner on 9 Dec 2026.

- **Provenance.** These items were recorded as "person", but the owner entered none of them. They are now labelled
  "Claude Code session (at the owner's request)":
  - the peers CLI11 and cxxopts (s33-peers) and jackson-databind, jsoncons and yyjson (s36-a..d), which the session
    chose because the v2.0 prompt named none;
  - the 2 "human-entered" capabilities of s36-d, which the session wrote from the libraries' docs;
  - the decisions of the review runs `s32-new-yaml-b-r1`, `s32-new-yaml-b-r2` and `retry-on-v11-b-r1`. That covers
    18 approved capabilities, which now say the model's separate check did not support them, and 96 absence rows in
    the click, jsoncpp and zod fits.
- **Removed:**

  | library | reason |
  |---|---|
  | `sharkdp/bat` | not a library (discovery limit) |
  | `sharkdp/fd` | not a library (discovery limit) |
  | `nextlevelbuilder/ui-ux-pro-max-skill` | not a library (discovery limit) |
  | `redisson/redisson` | wrong domain (discovery limit): a Redis client in JSON |
  | `KenKundert/nestedtext` | wrong domain (discovery limit): its own format in YAML |

  Also removed: the 7 capabilities only nestedtext had, and 7 evidence entries. Each removed entry is kept in
  `provenance.removed` with its reason. `google/flatbuffers` was kept at the owner's choice.
- **Unchanged:** the gaps (click 26, jsoncpp 27, zod 25) and every original run record. The runs replay identically
  (s33-peers, s36-a..d, the three review runs, correction-C1).

## C2: the verified_by wording C1 left (world version 16, parent 15)
Spec: `docs/v20/evidence/correction-C2.json`. Asked for by the owner on 10 Dec 2026.

- **What was wrong.** C1 changed `proposed_by` on the two capabilities of s36-d's human input, "Accept a trailing comma
  when reading JSON" (yyjson) and "Ignore unknown properties when deserializing" (jackson-databind), but left their
  `verified_by` as "code (verbatim quote) + person (entered with its source)". The owner entered neither: the Claude
  Code session wrote both from the libraries' docs (C1 above, V20-D33). C1's test checked only for values that begin
  with "person", so it missed this one.
- **Now:** "code (verbatim quote); entered by Claude Code session (at the owner's request)". The code check of the
  verbatim quote stands. A new spec operation, `set_verified_by`, replaces the text only if it is exactly the old text.
- **Changed:** `graph/provenance.json` only; nothing else differs between versions 15 and 16. No capability now
  mentions a person.
- **Replay:** `repoforge world correct --run-id correction-C2 --mode replay`: 139 files identical. `correction-C1`
  still replays identically with the new code.
- **The source of the wording is fixed (V20-D34):** new runs record who typed their human input.
