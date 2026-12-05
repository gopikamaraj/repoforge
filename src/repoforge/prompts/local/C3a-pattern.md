You design how tests call the code for ONE rule. Code fills in the values and writes the tests; you only write the pattern.

Write one pattern for <rule>:
- type 'call': setup (Python statements, may be empty) and expr, ONE Python expression that exercises the rule and evaluates to the result to check. Use {slot} placeholders for the inputs that vary between cases, and declare each slot in 'slots'. Assignments, `with` and loops go in setup. To check printed output, write to `io.StringIO()` in setup (`import io` there) and make expr return its value, e.g. `{pkg}.echo({text}, file=out) or out.getvalue()`. To check an object, make expr return plain data (a string, number, list or dict), e.g. `[x.value for x in ...]` or `str(...)`.
- type 'cli' (only when the rule is about a command line): command (Python code that defines a command named `cli`, may contain {slot}s) and args (argv items, each a literal or '{slot}'); input_slot names the slot sent to stdin, if any.

Use the package as `{pkg}.<name>` with names from <api_facts> or the new API in <api>. Never patch or mock the code under test: the tests must run the real code. <example> shows the format for a different task; <style_examples> show how this library's own tests look.
