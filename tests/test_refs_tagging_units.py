"""References, tagging and units beyond the conformance cases."""

from __future__ import annotations

import pytest

from plant_formats import units
from plant_formats.refs import RefError, check_upstream, resolve
from plant_formats.tagging import TagError, Tagging, dexpi_classes, match_tag, to_python_regex

DOCS = {
    "design_basis": {"climate": {"upper limit site ambient temperature": {"value": 35, "unit": "Cel"}}},
    "building": {"structures": {"bunds": [{"id": "bd_tanks", "height": 1.2}, {"id": "bd_pumps", "height": 0.3}]}},
    "utilities": {"steam": [{"Pressure": "LP", "temperature": 150}, {"Pressure": "HP", "temperature": 250}]},
    "components": {"water": {"cas": "7732-18-5"}},
}


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("design_basis#climate.'upper limit site ambient temperature'.value", 35),
        ("building#structures.bunds[bd_pumps].height", 0.3),
        ("utilities#steam[Pressure=HP].temperature", 250),
        ("components#water.cas", "7732-18-5"),
    ],
)
def test_resolve(ref: str, expected: object) -> None:
    assert resolve(ref, DOCS) == expected


@pytest.mark.parametrize(
    ("ref", "message"),
    [
        ("nowhere#a", "unknown alias"),
        ("building#structures.walls", "nothing at"),
        ("building#structures.bunds[bd_roof]", "no item"),
        ("utilities#steam[temperature=999]", "no item"),
    ],
)
def test_resolve_errors(ref: str, message: str) -> None:
    with pytest.raises(RefError, match=message):
        resolve(ref, DOCS)


def test_ambiguous_filter_is_refused() -> None:
    docs = {"u": {"lines": [{"Fluid": "steam"}, {"Fluid": "steam"}]}}
    with pytest.raises(RefError, match="must name one"):
        resolve("u#lines[Fluid=steam]", docs)


def test_upstream_only() -> None:
    order = ["design_basis", "process", "pid", "datasheets"]
    check_upstream("datasheets", "pid#equipment[eq_p101]", order)
    with pytest.raises(RefError, match="upstream"):
        check_upstream("process", "datasheets#eq_p101.weight", order)


TAGGING = Tagging.model_validate(
    {
        "schema": "pac/tagging/0.1",
        "equipment_tag": {"pattern": "^(?<unit>[0-9]{3})-(?<code>[A-Z]{1,2})-(?<seq>[0-9]{3})(?<train>[A-C])?$"},
        "equipment_codes": {"P": ["CentrifugalPump", "PaC.MeteringPump"], "V": ["Vessel"]},
        "instrument_tag": {"pattern": "^(?<letters>[A-Z]{2,5})-(?<loop>[0-9]{4})$", "loop_prefix": {"group": "unit", "digits": 1}},
        "line_number": {"pattern": "^(?<unit>[0-9]{3})-(?<fluid>[A-Z]{2})-(?<dn>[0-9]{2,4})-(?<seq>[0-9]{3})$"},
    }
)


def test_match_equipment_tag() -> None:
    assert match_tag("100-P-001A", TAGGING, "equipment") == {"unit": "100", "code": "P", "seq": "001", "train": "A"}
    assert dexpi_classes("100-P-001A", TAGGING) == ["CentrifugalPump", "PaC.MeteringPump"]


def test_tag_errors() -> None:
    with pytest.raises(TagError, match="does not match"):
        match_tag("P-101", TAGGING, "equipment")
    with pytest.raises(TagError, match="not declared"):
        match_tag("100-K-001", TAGGING, "equipment")
    assert match_tag("FIC-1001", TAGGING, "instrument")["letters"] == "FIC"
    assert match_tag("100-PW-50-001", TAGGING, "line")["dn"] == "50"


def test_ecma_named_groups_become_python_groups_but_lookbehind_stays() -> None:
    assert to_python_regex("(?<a>x)(?<=y)(?<!z)") == "(?P<a>x)(?<=y)(?<!z)"


def test_loop_prefix_group_must_exist() -> None:
    data = TAGGING.model_dump(by_alias=True, exclude_none=True)
    data["instrument_tag"]["loop_prefix"]["group"] = "area"
    with pytest.raises(ValueError, match="loop_prefix.group"):
        Tagging.model_validate(data)


@pytest.mark.parametrize(
    ("code", "si"),
    [("kg/h", 1 / 3600), ("bar{g}", 1e5), ("t/a", 1000 / 31557600), ("mPa.s", 1e-3), ("W/(m2.K)", 1.0)],
)
def test_factors(code: str, si: float) -> None:
    assert units.parse(code).factor == pytest.approx(si)


def test_celsius_offset() -> None:
    assert units.parse("Cel").to_si(25) == pytest.approx(298.15)
    assert units.parse("[degF]").to_si(32) == pytest.approx(273.15)


def test_every_legacy_spelling_maps_to_valid_ucum() -> None:
    for legacy, ucum in units.LEGACY.items():
        units.parse(ucum)
        with pytest.raises(units.UnitError, match="not UCUM"):
            units.parse(legacy)
