"""Feature tests for count-cap, generated from its IR by RepoForge (Phase 0).

Only click's public API is used. Expected outcomes come from the IR interpreter.
"""

import pytest

import click
from click.testing import CliRunner


def rule(op_id, kind, case_id):
    """RepoForge tag: the IR operation, the boundary kind and the case this test pins."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((op_id, kind, case_id),)
        return fn

    return tag


ENVVARS = ()


def _default(defaults, name, fallback):
    value = defaults.get(name, fallback)
    return {} if value is None else {"default": value}


def make_cli(defaults=None, plain=False):
    defaults = defaults or {}

    @click.command(name='cli')
    @click.option('-v', '--verbose', count=True, **_default(defaults, 'verbose', None), **({} if plain else {'max_count': 3}))
    @click.option('-q', '--quiet', count=True, **_default(defaults, 'quiet', None))
    def cli(verbose, quiet):
        click.echo(f"verbose={verbose!r}")
        click.echo(f"quiet={quiet!r}")

    return cli


def invoke(args, env=None, default_map=None, defaults=None, plain=False, input=None):
    environ = {name: None for name in ENVVARS}
    environ.update(env or {})
    extra = {"default_map": default_map} if default_map else {}
    if input is not None:
        extra["input"] = input
    return CliRunner().invoke(make_cli(defaults, plain), args, env=environ, **extra)


def expect_ok(result, lines):
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == lines


def expect_exit(result, kind, text):
    assert result.exit_code == 0, result.output
    if kind == "help":
        assert result.output.startswith("Usage:"), result.output
        assert text in result.output
    else:
        assert result.output.splitlines() == [text]


def expect_error(result, line):
    assert result.exit_code == 2, result.output
    assert result.output.splitlines()[-1] == line
    assert "Usage:" in result.output
    assert not any(out.startswith(('verbose=', 'quiet=')) for out in result.output.splitlines())


@rule('v_src', 'single-source', 'c001')
@rule('v_count', 'count', 'c001')
def test_v_src_cli_only_c001():
    result = invoke(['--verbose'])
    expect_ok(result, ['verbose=1', 'quiet=0'])


@rule('v_src', 'single-source', 'c002')
@rule('v_count', 'count', 'c002')
def test_v_src_config_only_c002():
    result = invoke([], default_map={'verbose': 2})
    expect_ok(result, ['verbose=2', 'quiet=0'])


@rule('v_src', 'single-source', 'c003')
def test_v_src_default_only_c003():
    result = invoke([], defaults={'verbose': 3})
    expect_ok(result, ['verbose=3', 'quiet=0'])


@rule('v_src', 'source-pair', 'c004')
def test_v_src_cli_and_config_c004():
    result = invoke(['--verbose'], default_map={'verbose': 2})
    expect_ok(result, ['verbose=1', 'quiet=0'])


@rule('v_src', 'source-pair', 'c005')
def test_v_src_cli_and_default_c005():
    result = invoke(['--verbose'], defaults={'verbose': 3})
    expect_ok(result, ['verbose=1', 'quiet=0'])


@rule('v_src', 'source-pair', 'c006')
def test_v_src_config_and_default_c006():
    result = invoke([], default_map={'verbose': 2}, defaults={'verbose': 3})
    expect_ok(result, ['verbose=2', 'quiet=0'])


@rule('v_count', 'count', 'c007')
@rule('v_max', 'max-n', 'c007')
def test_v_count_cli_3_c007():
    result = invoke(['--verbose', '--verbose', '--verbose'])
    expect_ok(result, ['verbose=3', 'quiet=0'])


@rule('v_count', 'count', 'c008')
def test_v_count_config_text_2_c008():
    result = invoke([], default_map={'verbose': '2'})
    expect_ok(result, ['verbose=2', 'quiet=0'])


@rule('v_count', 'count', 'c009')
def test_v_count_default_4_c009():
    result = invoke([], defaults={'verbose': 4})
    expect_error(result, "Error: Option '-v' / '--verbose' may be given at most 3 times.")


@rule('v_count', 'count', 'c010')
def test_v_count_cli_over_config_c010():
    result = invoke(['--verbose'], default_map={'verbose': 3})
    expect_ok(result, ['verbose=1', 'quiet=0'])


@rule('v_max', 'max-n-1', 'c011')
def test_v_max_max_2_c011():
    result = invoke(['--verbose', '--verbose'])
    expect_ok(result, ['verbose=2', 'quiet=0'])


@rule('v_max', 'max-n+1', 'c012')
def test_v_max_max_4_c012():
    result = invoke(['--verbose', '--verbose', '--verbose', '--verbose'])
    expect_error(result, "Error: Option '-v' / '--verbose' may be given at most 3 times.")


@rule('q_count', 'count', 'c013')
def test_q_count_cli_1_c013():
    result = invoke(['--quiet'])
    expect_ok(result, ['verbose=0', 'quiet=1'])


@rule('q_count', 'count', 'c014')
def test_q_count_cli_3_c014():
    result = invoke(['--quiet', '--quiet', '--quiet'])
    expect_ok(result, ['verbose=0', 'quiet=3'])


@rule('q_count', 'count', 'c015')
def test_q_count_config_2_c015():
    result = invoke([], default_map={'quiet': 2})
    expect_ok(result, ['verbose=0', 'quiet=2'])


@rule('q_count', 'count', 'c016')
def test_q_count_config_text_2_c016():
    result = invoke([], default_map={'quiet': '2'})
    expect_ok(result, ['verbose=0', 'quiet=2'])


@rule('q_count', 'count', 'c017')
def test_q_count_default_4_c017():
    result = invoke([], defaults={'quiet': 4})
    expect_ok(result, ['verbose=0', 'quiet=4'])


@rule('q_count', 'count', 'c018')
def test_q_count_cli_over_config_c018():
    result = invoke(['--quiet'], default_map={'quiet': 3})
    expect_ok(result, ['verbose=0', 'quiet=1'])


@rule('v_count', 'guard', 'c019')
def test_guard_v_count_without_keyword_default_4_c019():
    result = invoke([], defaults={'verbose': 4}, plain=True)
    expect_ok(result, ['verbose=4', 'quiet=0'])


@rule('v_max', 'guard', 'c020')
def test_guard_v_max_without_keyword_max_4_c020():
    result = invoke(['--verbose', '--verbose', '--verbose', '--verbose'], plain=True)
    expect_ok(result, ['verbose=4', 'quiet=0'])


# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.
# Each row: (args, env, default_map, defaults, expected) where expected is a list of output
# lines on success or the last output line ('Error: ...') on failure.
DIFFERENTIAL = [
    ([], {}, {'verbose': 2}, {'verbose': 2}, ['verbose=2', 'quiet=0']),
    ([], {}, {'verbose': 3}, {'quiet': 2}, ['verbose=3', 'quiet=2']),
    (['--quiet', '--quiet', '--quiet'], {}, {}, {}, ['verbose=0', 'quiet=3']),
    (['--quiet', '--quiet', '--verbose', '--verbose', '--verbose'], {}, {'verbose': 2}, {'quiet': 2, 'verbose': 1}, ['verbose=3', 'quiet=2']),
    (['--verbose', '--verbose'], {}, {}, {}, ['verbose=2', 'quiet=0']),
    ([], {}, {}, {}, ['verbose=0', 'quiet=0']),
    (['--verbose', '--verbose', '--quiet', '--quiet', '--quiet'], {}, {}, {'quiet': 3}, ['verbose=2', 'quiet=3']),
    (['--verbose', '--verbose', '--quiet'], {}, {}, {}, ['verbose=2', 'quiet=1']),
    ([], {}, {'verbose': 1, 'quiet': 2}, {'quiet': 3}, ['verbose=1', 'quiet=2']),
    ([], {}, {'quiet': 1}, {}, ['verbose=0', 'quiet=1']),
    (['--quiet', '--quiet'], {}, {}, {}, ['verbose=0', 'quiet=2']),
    ([], {}, {'verbose': 3, 'quiet': 2}, {}, ['verbose=3', 'quiet=2']),
    (['--verbose', '--verbose', '--verbose'], {}, {}, {'quiet': 2, 'verbose': 2}, ['verbose=3', 'quiet=2']),
    (['--quiet', '--quiet', '--quiet', '--verbose'], {}, {}, {'verbose': 2}, ['verbose=1', 'quiet=3']),
    ([], {}, {'quiet': 1}, {'verbose': 3}, ['verbose=3', 'quiet=1']),
    (['--quiet'], {}, {}, {'quiet': 2}, ['verbose=0', 'quiet=1']),
    ([], {}, {}, {'quiet': 2}, ['verbose=0', 'quiet=2']),
    (['--quiet', '--quiet', '--quiet'], {}, {}, {'verbose': 1, 'quiet': 2}, ['verbose=1', 'quiet=3']),
    (['--quiet', '--verbose', '--verbose', '--verbose'], {}, {'verbose': 3}, {}, ['verbose=3', 'quiet=1']),
    ([], {}, {}, {'verbose': 3}, ['verbose=3', 'quiet=0']),
    (['--quiet', '--quiet'], {}, {}, {'quiet': 2}, ['verbose=0', 'quiet=2']),
    (['--verbose', '--verbose', '--verbose'], {}, {}, {}, ['verbose=3', 'quiet=0']),
    ([], {}, {'quiet': 1}, {'quiet': 3}, ['verbose=0', 'quiet=1']),
    (['--verbose', '--verbose', '--verbose'], {}, {'verbose': 1}, {}, ['verbose=3', 'quiet=0']),
    (['--verbose', '--quiet', '--quiet'], {}, {}, {'verbose': 1}, ['verbose=1', 'quiet=2']),
    (['--quiet'], {}, {}, {}, ['verbose=0', 'quiet=1']),
    (['--verbose'], {}, {}, {'quiet': 1}, ['verbose=1', 'quiet=1']),
    (['--verbose'], {}, {}, {}, ['verbose=1', 'quiet=0']),
    (['--quiet', '--quiet', '--quiet'], {}, {'quiet': 2}, {}, ['verbose=0', 'quiet=3']),
    ([], {}, {'verbose': 1}, {}, ['verbose=1', 'quiet=0']),
    ([], {}, {'verbose': 3}, {'verbose': 2, 'quiet': 1}, ['verbose=3', 'quiet=1']),
    (['--verbose', '--verbose', '--verbose'], {}, {}, {'verbose': 3}, ['verbose=3', 'quiet=0']),
    (['--quiet', '--quiet', '--verbose', '--verbose', '--verbose'], {}, {}, {'verbose': 1}, ['verbose=3', 'quiet=2']),
    (['--verbose', '--verbose', '--verbose', '--quiet', '--quiet', '--quiet'], {}, {}, {'quiet': 3}, ['verbose=3', 'quiet=3']),
    (['--quiet', '--quiet', '--verbose', '--verbose'], {}, {'quiet': 3, 'verbose': 1}, {}, ['verbose=2', 'quiet=2']),
    (['--verbose', '--quiet', '--quiet'], {}, {}, {'quiet': 2}, ['verbose=1', 'quiet=2']),
    (['--quiet', '--quiet', '--quiet', '--verbose'], {}, {}, {'quiet': 3, 'verbose': 3}, ['verbose=1', 'quiet=3']),
    (['--quiet', '--quiet', '--quiet', '--verbose', '--verbose'], {}, {'quiet': 3}, {}, ['verbose=2', 'quiet=3']),
    ([], {}, {'quiet': 2, 'verbose': 1}, {'quiet': 3, 'verbose': 2}, ['verbose=1', 'quiet=2']),
    (['--verbose', '--verbose'], {}, {}, {'quiet': 3}, ['verbose=2', 'quiet=3']),
]


@rule('*', 'differential', 'diff')
@pytest.mark.parametrize("row", range(len(DIFFERENTIAL)))
def test_differential_against_interpreter(row):
    args, env, default_map, defaults, expected = DIFFERENTIAL[row]
    result = invoke(args, env=env, default_map=default_map or None, defaults=defaults)
    if isinstance(expected, list):
        expect_ok(result, expected)
    else:
        expect_error(result, expected)
