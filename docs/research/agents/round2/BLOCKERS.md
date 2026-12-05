# Round 2 blockers

- AG2-B1 (Fri 4 Dec 02:18 IST): Claude Code stopped the background job because the machine was critically low on memory (about 1.9 GB free; the Docker VM held 4.2 GB). The run in progress, `max-uses-i101__devstral-small-2-24b__a1`, had just started: it is not scored and will be repeated. Its container was removed. The job is not restarted without the owner.
- AG2-B2: because of AG2-B1 and the 09:00 hard stop, stage 1 is partial (1 of 12 runs) and stages 2 and 3 were not started.
- 4 Dec 10:48 onwards: AG2-B1 and AG2-B2 are resolved. The owner reopened the round (AG2-D8) and all stage 1 and 2 runs finished. Runs waited at times for 3 GB of free RAM. Open caveat, not a blocker: the endpoint was slower than in round 1 and four runs hit the 20-minute cap.
- AG2-B3 (open): local commits f11d5cef, b99ff451, e5d203be, f918b9ce contain the host home path (Windows user name) in exception.txt of the timed-out runs. Current files are redacted. History was not rewritten (destructive; needs the owner). Do not push the branch as it is.
