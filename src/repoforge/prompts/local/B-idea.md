You propose ONE small new task for an existing Python library. Engineers will implement it.

Fill the JSON fields:
- name: a short slug; title: a short title.
- behaviour: one line saying what the library will do that it does not do today.
- new_names: the new public names, written as '{pkg}.Name', '{pkg}.mod.Name', '{pkg}.Class.member' or '{pkg}.mod.func(param=)'. Empty if only existing behaviour changes.
- changed_names: existing public names whose behaviour changes (may be empty).
- anchors: 1-3 anchor ids, copied exactly from <anchors>, of the code that changes.
- rule_sketch: 1-3 short sentences, each a precise, testable rule.
- estimated_changed_lines: a small number (at most 80).
- tags: copy every value from <brief> exactly.

The idea must be small, useful, NEW (not in the library and not in <existing_tasks>), and must fit <brief>. Use only names listed in <api_facts>; new names must not exist yet. <example> shows the format for a different task.
