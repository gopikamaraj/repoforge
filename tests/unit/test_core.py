import pytest

from repoforge.core.exceptions import UnsupportedPathError
from repoforge.core.hashing import canonical_json, sha256_json
from repoforge.core.paths import normalize_repo_path, path_sort_key, resolve_relative
from repoforge.repository.git import redact_url


@pytest.mark.parametrize("raw", [b"a\tb", b"a\nb", b"a\\b", b"/abs", b"a//b", b"a/../b", b"./a", b"\xff\xfe"])
def test_normalize_rejects_ambiguous_or_unsafe_paths(raw: bytes) -> None:
    with pytest.raises(UnsupportedPathError):
        normalize_repo_path(raw)


def test_normalize_accepts_unicode_and_spaces() -> None:
    assert normalize_repo_path("dir with space/café.py".encode()) == "dir with space/café.py"


def test_sort_is_bytewise_not_locale() -> None:
    paths = ["b", "B", "a", "é", "Z/x", "_"]
    assert sorted(paths, key=path_sort_key) == ["B", "Z/x", "_", "a", "b", "é"]


def test_canonical_json_is_key_order_independent() -> None:
    assert canonical_json({"b": 1, "a": [1, 2]}) == canonical_json({"a": [1, 2], "b": 1})
    assert sha256_json({"x": "é"}) == sha256_json({"x": "é"})


@pytest.mark.parametrize(
    ("link", "target", "expected"),
    [("a/link", "../b", "b"), ("link", "x/y", "x/y"), ("a/link", "../../b", None), ("link", "..", None),
     ("a/link", "..", "")],
)
def test_resolve_relative(link: str, target: str, expected: str | None) -> None:
    assert resolve_relative(link, target) == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://user:token@github.com/o/r.git", "https://github.com/o/r.git"),
        ("https://ghp_secret@github.com/o/r.git", "https://github.com/o/r.git"),
        ("ssh://git:pw@host/o/r.git", "ssh://git@host/o/r.git"),
        ("git@github.com:o/r.git", "git@github.com:o/r.git"),
        ("https://github.com/o/r", "https://github.com/o/r"),
    ],
)
def test_redact_url_removes_credentials(url: str, expected: str) -> None:
    assert redact_url(url) == expected
