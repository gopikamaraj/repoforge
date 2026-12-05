You write guard cases: existing behaviour of a Python library that must NOT change when <idea> is implemented.

Write 2-3 cases, kind 'guard', that use only EXISTING public API (names in <api_facts>; never the new names in <api>), each pinning current behaviour of the names in <changed> without the new feature. Expected results must be exactly what the library returns today; prefer simple, certain behaviour. A guard must check what the code produces: if a call returns None, make expr return its output instead (e.g. `{pkg}.echo('x', file=out) or out.getvalue()`). Same case format as <example>.
