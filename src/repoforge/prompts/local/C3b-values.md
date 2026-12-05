You choose inputs and exact expected results for ONE rule. Code renders the tests from <pattern>.

Write one case for each kind in <required_kinds>. Each case has:
- slots: a JSON value for EVERY slot of <pattern> (strings in JSON quotes, numbers, lists, objects, true, false, null). For a value JSON cannot express (a Python object), write {"py": "<one Python expression>"}.
- expected: exactly one of
  {"kind": "returns", "value": <the JSON value the expression returns>}
  {"kind": "returns_bytes", "text": "<the returned bytes as text>"}
  {"kind": "raises", "exception": "ValueError", "message_fragment": "<part of the message>"} (the fragment is required for the package's own exceptions and for TypeError/AttributeError, which the current code also raises for unknown names)
  {"kind": "cli", "exit_code": 0, "output_fragment": "<part of the output>"} (cli patterns only)

The expected result must follow from the rule text alone. 'boundary' is the edge of what the rule allows; 'invalid' is input the rule rejects, and it must fail because of the NEW behaviour; 'interaction' is a case where this rule and another rule in <rules> apply together. Different cases need different inputs. <example> shows the format for a different task.
