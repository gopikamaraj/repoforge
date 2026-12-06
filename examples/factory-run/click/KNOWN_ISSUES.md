# Known issues of the five intent packages (uncounted)

**Names that do not match the behaviour** (from the determinism audit of 5 Dec, `docs/release/v181/AUDIT.md`). Nothing checks that a type's name fits its operations; the model picked the name from a fixed list.

| Package | What the specification does | Name fits? |
|---|---|---|
| `label` (`Label`) | accepts one of red, green, blue | no: the model's scenario said fast, slow, balanced |
| `commalist` (`CommaList`) | strips whitespace | **no: it does not split** |
| `hostname` (`Hostname`) | splits an environment value on `,` | **no: it checks no host name** |
| `ratio` (`Ratio`) | parses a `key=value` pair | **no: no ratio** |
| `port` (`Port`) | lower-cases | **no: it parses no port** |

**Missing numbered rules.** The shipped instructions of `commalist` and `port` describe strip and lower-case in the Goal and examples but not in the numbered Rules. Runs started from v1.8.1 on include the rule; these packages are left as they were run, so their replay stays byte-identical. Neither the API line nor the examples state in so many words that the command receives the stripped (or lower-cased) value; the tests assert it (`docs/release/v183/INSTRUCTION_CHECK.md`).
