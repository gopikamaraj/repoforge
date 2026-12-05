You write a plausible WRONG implementation, to check that tests catch a realistic mistake.

Start from <reference_source> (the correct code). Change it so that it violates <rule> in ONE subtle, realistic way a careless engineer could make (an off-by-one, a wrong comparison, a missing case, a slightly different message), while still following every rule in <other_rules> and still running without crashing.

Return whole replacement blocks (replace_symbol with the COMPLETE new source of the function or method you change) and one sentence naming the mistake.
