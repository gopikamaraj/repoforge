# v1.8.1: blockers

- **V181-B1. Public snapshot not built: no GitHub URL was given.** Part D3 requires `git ls-remote` on it first. `public/main` is unmoved (`5a64188c`, v1.8, which contains the archives: do not push it).
- **V181-B2. Docker priority rule not followed in the verify run.** `docker ps` showed 1 running container, not started by this session, before verify rows 2, 3 and 4 (and when row 8 started). The script recorded the count and ran anyway instead of waiting. The rows passed; whose container it was could not be determined afterwards.
