"""The fixed vocabulary of failure reasons, and the rule table that maps free-text errors onto it.

A reason code names *why* a step did not pass. Codes are a closed set: :data:`CODES`. Free text from past runs
(checks, exceptions, Harbor reasons, replay classes) is mapped by :func:`classify`, which tries :data:`RULES` in
order. Text that no rule matches becomes ``unclassified`` and keeps its text, so the table can be improved.
"""

from __future__ import annotations

import re

CODES: dict[str, str] = {
    # the starting vocabulary
    "schema_invalid": "the answer did not match the required JSON schema",
    "non_literal_expectation": "an expected value is not a Python literal",
    "missing_expr": "a call case has no expression to evaluate",
    "duplicate_case": "two cases have the same input",
    "output_cap": "the answer ran into the output-token cap (often a repetition loop)",
    "parse_error": "the answer could not be parsed (malformed JSON or edit format)",
    "public_case_fail": "the code fails a public case / the oracle's tests",
    "hidden_case_fail": "the code fails a hidden case",
    "arbitration_limit": "resolving a disputed case would drop too many cases or leave a rule uncovered",
    "binding_missing": "no binding template compiles this change",
    "multi_site": "the change needs coordinated edits at several sites",
    "era_mismatch": "the change belongs to another version era (version gap)",
    "spec_unfaithful": "the spec does not match what the real commit did",
    "spec_incomplete": "the spec is faithful but the compiled patch does not complete the commit",
    "oracle_disagree": "the oracle and the code disagree and the oracle was wrong",
    "mutant_survived": "a wrong patch passed the tests",
    "mutant_no_binding": "a spec mutant could not be compiled to a patch",
    "mutant_equivalent": "a mutant behaves exactly like the reference",
    "harbor_baseline_fail": "Harbor: the baseline did not pass",
    "harbor_oracle_fail": "Harbor: the reference (oracle) did not score 1",
    "harbor_nop_pass": "Harbor: doing nothing scored above 0",
    "wrong_patch_pass": "Harbor: a wrong patch scored above 0",
    "repeat_disagree": "Harbor: the oracle repeat disagreed",
    "duplicate_task": "the task duplicates an existing one",
    "novelty_fail": "the real project already did this (upstream history after the pin)",
    "contamination": "the answer overlaps the real commit's lines",
    "leak": "the instruction or prompt would leak the answer",
    "timeout": "a call or run timed out",
    "infra_error": "infrastructure failed (server, network, Docker)",
    "unclassified": "no rule in the table matched the text",
    # added because the evidence needs them
    "not_recorded": "the past run did not record this step",
    "expr_invalid": "a case expression is not one valid Python expression",
    "missing_cli": "a CLI case has no command",
    "pin_passes": "a behaviour case already passes before the change (or a guard fails at the pin)",
    "mocks_target": "a case mocks the function under test",
    "missing_kind": "the cases leave out a required case kind",
    "extra_slot": "a case fills slots its pattern does not have",
    "signature_invalid": "the API signature failed its checks",
    "rules_invalid": "the rules failed their checks",
    "patch_not_applied": "an edit did not apply to the source",
    "import_error": "the code imports a name that does not exist",
    "collection_error": "the test module does not collect",
    "regression": "the patch breaks existing tests",
    "ir_gap": "the IR cannot express this behaviour (missing op)",
    "repeated_prompt": "the same prompt would be sent again (stopped)",
    "budget_refused": "the call budget refused the call",
    "context_overflow": "the prompt does not fit the context window",
    "unsupported_cell": "the flow does not support this grid cell",
    "no_idea": "no idea passed the filters",
    "contract_error": "the generated contract does not load",
    "stopped": "the run was stopped (time box, owner, or superseded start)",
    "behaviour_preserving": "the commit changes no behaviour (out of the denominator)",
    "not_attempted": "the commit or spec was not attempted",
    "agent_fail": "the agent's patch did not pass the hidden tests",
    "nop_wrong_failure": "before the change the tests fail with an error, not a clean assertion / missing name",
    "rounds_exhausted": "no accepted answer within the round limit (each round's own failure is on its model call)",
}

# (pattern, code), tried in order; the first match wins. Specific texts first, broad words last.
RULES: list[tuple[str, str]] = [
    (r"fails? to collect|does not parse|unterminated string|syntaxerror", "collection_error"),
    (r"reference fails its own tests|no reference passes every public case", "public_case_fail"),
    (r"refused: context", "context_overflow"),
    (r"symbol '[^']*' not found", "patch_not_applied"),
    (r"does not exist at the", "import_error"),
    (r"needs corrected_expect|are not anchor ids|fill exactly the slots|declared slots .* not used", "schema_invalid"),
    (r"api_surface '[a-z-]+' needs|not one of the forms", "signature_invalid"),
    (r"import from '[^']+' is not allowed", "import_error"),
    (r"duplicate function names", "duplicate_case"),
    (r"needs exactly one of expect|needs expect\.match|case needs expect", "schema_invalid"),
    (r"^not validated$", "not_attempted"),
    (r"neither an assertion nor a missing name", "nop_wrong_failure"),
    (r"no accepted (patch|answer) in \d+ rounds?|rounds? exhausted|used all \d+ rounds", "rounds_exhausted"),
    (r"passes every original test|not a wrong solution", "mutant_equivalent"),
    (r"fails the mutated spec|does not implement the mutant", "public_case_fail"),
    (r"edits? do(es)? not apply|did not apply|must occur exactly once|result does not compile", "patch_not_applied"),
    (r"must contain a concrete literal|vague word", "rules_invalid"),
    (r"must define a top-level name `?cli|needs a `?cli", "missing_cli"),
    (r"needs '?`?expr|needs an? `?expr", "missing_expr"),
    (r"guard tests must pass on the unchanged|guards? .*fail(s)? at the pin", "pin_passes"),
    (r"wrong patch(es)? are caught|passes every feature test|caught by the tests \(need", "mutant_survived"),
    (r"module \S+ does not exist|does not exist in|no module named", "import_error"),
    (r"must be a python literal|expect\.value must be|not a literal", "non_literal_expectation"),
    (r"expr must be one python expression|not one python expression|invalid syntax", "expr_invalid"),
    (r"without `?expr`?|missing expr|has no expr|needs an? `?expr", "missing_expr"),
    (r"no `?cli`? command|cli case with no", "missing_cli"),
    (r"mocks? the function under test|mocks? .* under test", "mocks_target"),
    (r"same input|duplicate case|two cases with the same|duplicates? case", "duplicate_case"),
    (r"also raises|already passes|passes at the pin|pins nothing|fails at the pin|guard .* fails? .* pin",
     "pin_passes"),
    (r"left out a required|missing (case )?kinds?|required kinds?|no .*case of kind|kind .* uncovered|"
     r"missing.*\bkind", "missing_kind"),
    (r"slots? the pattern does not have|unknown slot|extra slot", "extra_slot"),
    (r"would drop more than|would leave .* uncovered|arbitrat", "arbitration_limit"),
    (r"appears in upstream history|upstream already|real project already did|upstream_later", "novelty_fail"),
    (r"duplicate(s)? an existing|duplicate task|existing task|already exists|d7|jaccard", "duplicate_task"),
    (r"bugfix cells are not supported", "unsupported_cell"),
    (r"no idea passed", "no_idea"),
    (r"leak", "leak"),
    (r"overlap|possibly.recalled|contaminat", "contamination"),
    (r"output cap|num_predict|done_reason.?length|cut at the output|hit the cap|max_tokens|thinking .*budget|"
     r"empty answer|repetition loop", "output_cap"),
    (r"repeated.prompt|same prompt", "repeated_prompt"),
    (r"budget", "budget_refused"),
    (r"context.overflow|does not fit the context", "context_overflow"),
    (r"timed out|timeout|time box", "timeout"),
    (r"infrastructure|infra_error|cloudflare|connection (refused|reset)|unreachable|docker (daemon|wait)|"
     r"server error|http(_status)?\W+5\d\d\b|\b52\d\b", "infra_error"),
    (r"stopped|superseded|aborted|killed at|process (was )?killed", "stopped"),
    (r"failed schema|schema validation|validation error for|json.?schema|pydantic|field required|"
     r"extra inputs are not permitted", "schema_invalid"),
    (r"not valid json|jsondecodeerror|could not parse|unparseable|malformed|parse error|expecting value|"
     r"no search/replace|prose", "parse_error"),
    (r"did not apply|does not apply|not found in|search block|apply_error|anchorerror|anchor .* missing",
     "patch_not_applied"),
    (r"cannot import|importerror|modulenotfounderror|has no attribute|imported names? that do not exist|"
     r"nameerror", "import_error"),
    (r"does not collect|collection error|collection_errors", "collection_error"),
    (r"signature|c1\b|api.?problems", "signature_invalid"),
    (r"\brules?\b.*(check|problem)|c2\b", "rules_invalid"),
    (r"breaks \d+ existing|regression|parent.suite|broke .* tests", "regression"),
    (r"harbor.*baseline|baseline.*(fail|not pass)", "harbor_baseline_fail"),
    (r"oracle-repeat|repeat.*(disagree|differ|not passing)", "repeat_disagree"),
    (r"^oracle:|oracle reward|oracle.*not passing|oracle.*reward 0", "harbor_oracle_fail"),
    (r"^nop:|nop.*(reward [1-9]|passed|scored)", "harbor_nop_pass"),
    (r"wrong.*(reward [1-9]|scored above|passed|not caught)|not caught", "wrong_patch_pass"),
    (r"survived|surviving", "mutant_survived"),
    (r"equivalent|identical to the reference", "mutant_equivalent"),
    (r"did not compile|unresolved hole|no.binding|binding gap|no template|binding over|no binding", "binding_missing"),
    (r"two sites|multi.site|more than 3 anchors|six.site|several sites|coordinated", "multi_site"),
    (r"version gap|\bera\b|pre-release|predates|pre-`?src", "era_mismatch"),
    (r"ir gap|no spec|inexpressible|unexpressed|no op ", "ir_gap"),
    (r"spec error|unfaithful|not faithful|spec.*wrong|misread", "spec_unfaithful"),
    (r"faithful.only|not complete|incomplete", "spec_incomplete"),
    (r"oracle (bug|fault|was wrong)|expected .* was wrong", "oracle_disagree"),
    (r"hidden case|hidden_failures|hidden", "hidden_case_fail"),
    (r"tests failed|public case|still fails|fails? \d+ (public )?case|first_failure|not passing|failed:",
     "public_case_fail"),
    (r"behaviou?r.preserving", "behaviour_preserving"),
    (r"not attempted", "not_attempted"),
    (r"contract", "contract_error"),
]

_COMPILED = [(re.compile(p, re.I), c) for p, c in RULES]


def classify(text: str | None, default: str = "unclassified") -> str:
    """The reason code for a free-text failure (``default`` when no rule matches)."""
    if not text:
        return default
    for pat, code in _COMPILED:
        if pat.search(text):
            return code
    return default


def check(code: str) -> str:
    """``code`` if it is in the vocabulary; raise otherwise (live tracing must use known codes)."""
    if code not in CODES:
        raise ValueError(f"unknown reason code {code!r}; add it to repoforge.trace.reasons.CODES")
    return code
