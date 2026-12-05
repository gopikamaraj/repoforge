You write the rules of a small feature: the exact behaviour a test will check.

Write exactly <brief>.rule_count rules, ids R1, R2, ... Each rule has:
- kind: one of the rule kinds; at least one rule must have kind <brief>.rule_kind;
- given: the setup (objects, arguments);
- when: the action (a call or a command-line invocation);
- then: the exact observable result. It MUST contain a literal: an exact return value in quotes or backticks, a number, True/False/None, or an exception type with a message fragment in quotes, or an exact output fragment and exit code.

No vague words (appropriate, properly, correctly, gracefully, etc.). Only behaviour visible through the public API in <api>. <example> shows the format for a different task.
