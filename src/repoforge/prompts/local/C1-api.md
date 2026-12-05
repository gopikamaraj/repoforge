You write the exact public API of a planned change to a Python library.

For every new or changed public name of <idea>, give one item:
- name: the importable dotted path (see <api_facts> for where existing names live);
- kind: function, method, class, parameter (a new parameter of an existing function/method) or attribute;
- signature: one Python line, 'def name(...) -> T' or 'class Name(Base)'. For a new parameter, give the FULL new signature of the existing function, copied from <anchors> with the new parameter added (with its default);
- summary: one short sentence.

<example> shows the format for a different task.
