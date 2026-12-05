"""Show that a shipped test asserts what the spec interpreter computes. No model, no Docker, no network.

    python scripts/release/show_case.py <package id, e.g. click-max-uses> [case id, default c001]

It prints the case's input, the answer the spec interpreter computes from the task's IR spec, and the source of the
shipped test of that case, then checks that the test asserts that answer's error message. Cases whose answer is not
an error message are reported as not checked by this script (exit 2).
"""

from __future__ import annotations

import sys

from repoforge.ui import interp_api, package_api, sources


def main(argv: list[str]) -> int:
    task = argv[0]
    case = argv[1] if len(argv) > 1 else "c001"
    m = interp_api.model(task)
    item = next((i for i in m.items if i.case_id == case and i.kind == "invocation"), None)
    if item is None:
        print(f"{task} has no invocation case {case}")
        return 2
    answer, _sig, _raw = interp_api.answer(m.feature, item)
    source = sources.read_text(f"{package_api.package_dir(m.row)}/tests/test_feature.py").splitlines()
    names = interp_api.tests_of(m, item)
    print(f"spec:        {m.spec_path}")
    print(f"case:        {case}  {interp_api.inv_json(item.inv)}")
    print(f"interpreter: {answer['text']}")
    if answer["kind"] != "error" or not names:
        print("not checked: this script compares error messages only")
        return 2
    first, last = m.test_lines[names[0]]
    body = "\n".join(source[first - 1:last])
    print(f"shipped test ({package_api.package_dir(m.row)}/tests/test_feature.py, lines {first}-{last}):")
    print(body)
    agrees = answer["message"] in body
    print(f"the test asserts the interpreter's message: {'YES' if agrees else 'NO'}")
    return 0 if agrees else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
