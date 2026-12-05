# Identity search of the tracked tree (v1.5, 2 Dec 2026)

Searched: the account name, its short form, the work e-mail domain, absolute home paths, and the owner's first or last name, in file names and in the bytes of every tracked file of `HEAD` (13,937 files; UTF-8, Latin-1 and UTF-16), inside gzip, zip, tar, bzip2 and xz members and inside PNG text chunks. `.env` files are never read (none is tracked). Pictures were read with the offline Windows OCR (213 PNG and JPG files; 0 errors); the tour video was OCR'd frame by frame in v1.4 (`04-redaction.md`) and is unchanged since.

| Search | Hits |
|---|---|
| account name, bytes | **0** |
| account short form (`...~1.KAM`), bytes | **0** |
| work e-mail domain, bytes | **0** |
| account name or work domain, in the 213 pictures (OCR) | **0** |
| absolute home paths, bytes | 283 lines in 43 files; every one uses a placeholder user name: `user` (236), `<USER>` (21), `<name>` (17), `u` (4), `someone` (3), `a` (2). **0 with the owner's name.** They are test fixtures, the redaction scripts and their records, and the `drafts/dev/` fixtures. |
| owner's first name alone, bytes | 8 hits in 5 files, all in authorship notes (`CLAUDE.md`, `MANUAL_EDITS.md`, `docs/evidence/step2/01-offline-failures-triage.md`, `docs/release/FINAL_DECISIONS.md`, and 3 in the UI export `docs/site/static/data.js`, which quotes the same notes) |
| path-shaped text in pictures (OCR) | 56 hits in 12 pictures: `C:\Users\` followed by a grey `<USER>` box (v1.4 masking), and the project folder names `Desktop\AIML\Hackathons\Innodata\repoforge-...`; no account name |

New in v1.5 (the variety merge): no new hit in any category; the counts equal v1.4's. Not covered: text drawn in the pictures that the OCR cannot read, and base64 blobs (not decoded).
