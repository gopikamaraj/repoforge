"""Feature tests for ``click.Duration`` (compact durations such as ``1h30m``).

Only click's public API is used. These tests are uploaded to the verifier and are
never visible to the agent.
"""

from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


def make_cli(**type_kwargs):
    option_kwargs = type_kwargs.pop("option_kwargs", {})

    @click.command()
    @click.option("--timeout", type=click.Duration(**type_kwargs), **option_kwargs)
    def cli(timeout):
        click.echo(f"value={timeout!r}")

    return cli


def run(args, **type_kwargs):
    return CliRunner().invoke(make_cli(**type_kwargs), args)


def convert(value, **type_kwargs):
    return click.Duration(**type_kwargs).convert(value, None, None)


def assert_invalid(value, **type_kwargs):
    with pytest.raises(click.BadParameter) as exc:
        convert(value, **type_kwargs)
    assert exc.value.message == f"{value!r} is not a valid duration."


# --- public API ------------------------------------------------------------------


def test_exported_from_click_and_click_types():
    assert click.Duration is click.types.Duration
    assert isinstance(click.Duration(), click.ParamType)


def test_command_line_value_becomes_timedelta():
    result = run(["--timeout", "1h30m"])
    assert result.exit_code == 0, result.output
    assert result.output == f"value={timedelta(seconds=5400)!r}\n"


# --- grammar ---------------------------------------------------------------------


def test_every_unit_in_descending_order():
    assert convert("2d3h4m5s") == timedelta(days=2, hours=3, minutes=4, seconds=5)
    assert convert("1d") == timedelta(days=1)
    assert convert("45m") == timedelta(minutes=45)
    assert convert("1h5s") == timedelta(hours=1, seconds=5)


def test_bare_integer_is_seconds():
    assert convert("90") == timedelta(seconds=90)
    assert convert("0") == timedelta(0)


def test_zero_and_leading_zeros_are_allowed():
    assert convert("0s") == timedelta(0)
    assert convert("007m") == timedelta(minutes=7)
    assert convert("90m") == timedelta(minutes=90)


def test_surrounding_whitespace_is_ignored():
    assert convert("  1h30m \t") == timedelta(minutes=90)
    assert convert(" 15 ") == timedelta(seconds=15)


def test_units_out_of_order_are_rejected():
    assert_invalid("30m1h")
    assert_invalid("1s1m")
    assert_invalid("5s1d")


def test_repeated_unit_is_rejected():
    assert_invalid("1h1h")
    assert_invalid("1m2m")


def test_uppercase_units_are_rejected():
    assert_invalid("1H")
    assert_invalid("1h30M")


def test_internal_whitespace_is_rejected():
    assert_invalid("1h 30m")
    assert_invalid("1 h")


def test_signs_and_decimals_are_rejected():
    assert_invalid("-5s")
    assert_invalid("+5s")
    assert_invalid("1.5h")
    assert_invalid("-30")


def test_unknown_units_and_unit_less_tail_are_rejected():
    assert_invalid("1w")
    assert_invalid("1h30")
    assert_invalid("h")
    assert_invalid("1hm")


def test_empty_and_blank_are_rejected():
    assert_invalid("")
    assert_invalid("   ")


def test_non_ascii_digits_are_rejected():
    assert_invalid("١٢s")  # Arabic-Indic digits
    assert_invalid("５")  # fullwidth 5 as a bare number


def test_too_large_for_timedelta_is_rejected():
    assert_invalid("1000000000d")
    assert_invalid("9" * 5000)


def test_other_value_types_are_rejected():
    for value in (90, 1.5, ["1h"]):
        assert_invalid(value)


def test_invalid_value_error_on_command_line():
    result = run(["--timeout", "1x"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--timeout': '1x' is not a valid duration." in result.output
    assert "value=" not in result.output


# --- bounds --------------------------------------------------------------------------


def test_max_bound_is_inclusive():
    result = run(["--timeout", "1h"], max=timedelta(hours=1))
    assert result.exit_code == 0, result.output
    result = run(["--timeout", "3601"], max=timedelta(hours=1))
    assert result.exit_code == 2
    assert "Error: Invalid value for '--timeout': 1h1s is longer than the maximum 1h." in result.output


def test_min_bound_is_inclusive():
    result = run(["--timeout", "30s"], min=timedelta(seconds=30))
    assert result.exit_code == 0, result.output
    result = run(["--timeout", "29s"], min=timedelta(seconds=30))
    assert result.exit_code == 2
    assert "Error: Invalid value for '--timeout': 29s is shorter than the minimum 30s." in result.output


def test_bound_messages_use_compact_form():
    with pytest.raises(click.BadParameter) as exc:
        convert("0", min=timedelta(days=1, minutes=1))
    assert exc.value.message == "0s is shorter than the minimum 1d1m."
    with pytest.raises(click.BadParameter) as exc:
        convert("2d", max=timedelta(hours=25, seconds=1))
    assert exc.value.message == "2d is longer than the maximum 1d1h1s."


def test_invalid_bounds_raise_value_error():
    with pytest.raises(ValueError):
        click.Duration(min=timedelta(hours=2), max=timedelta(hours=1))
    with pytest.raises(ValueError):
        click.Duration(max=timedelta(milliseconds=500))
    with pytest.raises(ValueError):
        click.Duration(min=timedelta(seconds=-1))
    click.Duration(min=timedelta(hours=1), max=timedelta(hours=1))


# --- timedelta values and defaults ---------------------------------------------------


def test_timedelta_default_passes_through():
    default = timedelta(minutes=5)
    result = run([], option_kwargs={"default": default})
    assert result.exit_code == 0, result.output
    assert result.output == f"value={default!r}\n"


def test_timedelta_default_is_checked_against_bounds():
    result = run([], max=timedelta(hours=1), option_kwargs={"default": timedelta(hours=2)})
    assert result.exit_code == 2
    assert "Error: Invalid value for '--timeout': 2h is longer than the maximum 1h." in result.output


def test_negative_or_fractional_timedelta_is_rejected():
    assert_invalid(timedelta(seconds=-1))
    assert_invalid(timedelta(seconds=1, microseconds=5))


def test_string_default_is_parsed():
    result = run([], option_kwargs={"default": "2m"})
    assert result.exit_code == 0, result.output
    assert result.output == f"value={timedelta(minutes=2)!r}\n"


def test_multiple_values():
    @click.command()
    @click.option("--at", type=click.Duration(), multiple=True)
    def cli(at):
        click.echo(repr(at))

    result = CliRunner().invoke(cli, ["--at", "1m", "--at", "2"])
    assert result.exit_code == 0, result.output
    assert result.output == f"{(timedelta(minutes=1), timedelta(seconds=2))!r}\n"


# --- help and introspection ----------------------------------------------------------


def test_help_metavar_is_duration():
    result = run(["--help"], max=timedelta(hours=1))
    assert result.exit_code == 0
    assert "--timeout DURATION" in result.output


def test_info_dict():
    assert click.Duration().to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
        "min": None,
        "max": None,
    }
    info = click.Duration(min=timedelta(seconds=90), max=timedelta(days=1)).to_info_dict()
    assert info == {"param_type": "Duration", "name": "duration", "min": "1m30s", "max": "1d"}


def test_command_info_dict_contains_duration_type():
    ctx = click.Context(make_cli(max=timedelta(minutes=10)))
    params = ctx.to_info_dict()["command"]["params"]
    timeout = next(p for p in params if p["name"] == "timeout")
    assert timeout["type"] == {"param_type": "Duration", "name": "duration", "min": None, "max": "10m"}
