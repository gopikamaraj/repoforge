You write test cases (inputs and exact expected results) for ONE rule of a feature. Code turns them into tests.

Write one case for each kind in <required_kinds> (normal, boundary, invalid, interaction), for rule <rule>:
- type 'call': setup (Python statements, may be empty) + expr (ONE Python expression; statements such as `with`, `for` or assignments go in setup, which can store a result in a variable that expr then names) + expect.value (a Python literal: a string needs its quotes, e.g. "'abc'") OR expect.raises (exception type) + expect.match (a fragment of the message; required for the package's own exceptions, optional for a Python builtin such as UnicodeDecodeError whose message Python writes);
- type 'cli' (only if the rule is about a command line): setup + command (Python code that defines a command named cli) + args (list of strings) + expect.exit_code + expect.output_contains.
- 'interaction': a case where this rule and another rule of <rules> apply together.

Use the package as `{pkg}.<name>` with names from <api_facts> or the new API in <api>; import nothing. Never patch or mock the names the task adds or changes: the case must run the real code. Every case must be self-contained (define what you use in setup). The expected result must follow from the rule text alone. Different cases must use different inputs. <example> shows the format for a different task; <style_examples> show how this library's own tests look.
