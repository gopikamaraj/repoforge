# Stage 8 — realism: does the engine predict click's real features?

**Back-test:** click fitted at 7.1.2, the last release before 8.0, and its gaps ranked as in Stage 5. The 27 real feature entries of 8.0–8.5.1 are specgen2's code-selected list. The model matched each entry to one command-line capability by id, or `none`. 5 of 27 matched a capability; the rest are `none`.

| Recall | @10 | @30 | @100 |
|---|---|---|---|
| Engine (gap rank) | 1/27 | 2/27 | 2/27 |
| Seeded random order of the domain's capabilities | 0/27 | 1/27 | 5/27 |
| Specgen enumerator (its range labels) | 0/27 | 0/27 | 0/27 |
| Engine, leakage-filtered | 0/27 | 0/27 | 0/27 |

**Against the baselines:** the engine beats both at 10 and 30, but by one or two features out of 27. At 100 the random order wins: it eventually ranks all 72 capabilities, while the engine ranks only its 17 gaps.

**Leakage:** cached peer docs carry no dates (depth-1 clones of current tags), so no match can be shown to predate the release that added the feature. The filtered recall is 0, and today's peer docs may well postdate click's own features.

## Every matched entry (k = 30)

| Entry | Text | Capability | Result |
|---|---|---|---|
| e005 | Add {class}`NoSuchCommand` exception with suggestions for misspelled commands. {issue}`310 | `cap:command-line-parsing:enabling-suggestions-for-mistyped-inputs` | hit, rank 14 |
| e011 | Allow `default` to be set on `Argument` for `nargs = -1`. {issue}`2164` {pr}`3030` | `cap:command-line-parsing:assign-default-values-to-options` | not a gap at the pin (fit status: full; absence check or verdict) |
| e012 | Add `get_help_extra` method on `Option` to fetch the generated extra items used in `get_he | `cap:command-line-parsing:provide-help-information` | not a gap at the pin (fit status: full; absence check or verdict) |
| e014 | Add `Choice.get_invalid_choice_message` method for customizing the invalid choice message. | `cap:command-line-parsing:restrict-values-to-custom-enums` | hit, rank 1 |
| e018 | Added documentation that custom parameter types may be passed already valid values in addi | `cap:command-line-parsing:handle-already-typed-input-values` | not a gap at the pin (fit status: full; absence check or verdict) |

**The other 22 entries are misses: "no capability in the world graph".** Either extraction missed it, or no peer has it. Most are termui, shell completion, testing and typing-API work. specgen2's labels put none of them in a parameter keyword's reach.

**On the two hits:**
- e005, suggestions for misspelled commands, is a fair match.
- e014, a custom invalid-choice message, is a loose match to "restrict values to custom enums".
- Read strictly, the engine predicted 1 real feature in its top 30.

## Model-free proxy (kept from the paused period)

How many top gaps at 7.1.2 a later click commit added, by term: engine top 10 2/10, random 3/10; engine top 30 4/17, random 11/30.

zod's changelog repeat was not attempted.
