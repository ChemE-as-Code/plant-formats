"""Deviations: which findings an entry names, and applying them."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from plant_formats.deviations import Deviations, apply_deviations, matches, validate_with_deviations
from plant_formats.findings import Finding
from plant_formats.validate import validate_file
from plant_formats.yamlio import load_with_lines

ROOT = Path(__file__).parents[1]

CROSSING = Finding("plant/pid/P-04.xml", 12, "warning", "cheme.line-crossing", "lines cross", "", ("Line_A+Line_B",), ("lines", 3))
LEGACY = Finding("plant/design-basis.yaml", 7, "warning", "pac.unit-legacy", "unit 'barg' is not UCUM", "", (), ("climate", "p"))
SYNTAX = Finding("plant/equipment.yaml", 1, "error", "pac.yaml-syntax", "not YAML")


def _deviations(*entries: dict, deferred: list[dict] | None = None) -> Deviations:
    return Deviations.model_validate({"schema": "pac/deviations/0.4", "deviations": list(entries), "deferred": deferred or []})


def _accepted(**names: object) -> dict:
    return {"reason": "why", "status": "accepted", "accepted_by": "owner", **names}


@pytest.mark.parametrize(
    ("names", "hit"),
    [
        ({"rule": "cheme.line-crossing", "target": "Line_A+Line_B"}, True),
        ({"rule": "cheme.*", "target": "Line_A*"}, True),
        ({"rule": "cheme.line-crossing", "target": "Line_A+Line_B", "file": "pid/P-04.xml"}, True),
        ({"rule": "cheme.line-crossing", "target": "Line_A+Line_B", "file": "pid/P-03.xml"}, False),
        ({"rule": "cheme.label-overlap", "target": "Line_A+Line_B"}, False),
        ({"rule": "cheme.line-crossing", "target": "lines.3"}, True),
        ({"rule": "cheme.line-crossing", "key": CROSSING.key}, True),
        ({"rule": "cheme.line-crossing", "key": "000000000000"}, False),
    ],
)
def test_matches(names: dict, hit: bool) -> None:
    assert matches(_deviations(_accepted(**names)).deviations[0], CROSSING) is hit


def test_key_relative_to_the_plant(tmp_path: Path) -> None:
    finding = Finding(str(tmp_path / "pid" / "P-04.xml"), 1, "warning", "cheme.line-crossing", "x", path=("lines", 3))
    relative = Finding("pid/P-04.xml", 1, "warning", "cheme.line-crossing", "x", path=("lines", 3))
    entry = _deviations(_accepted(rule="cheme.line-crossing", key=relative.key)).deviations[0]
    assert matches(entry, finding, tmp_path) and not matches(entry, finding)


def test_accepted_findings_become_info_with_the_reason() -> None:
    applied = apply_deviations([CROSSING, LEGACY], _deviations(_accepted(rule="cheme.line-crossing", target="Line_A+Line_B")))
    assert applied.open == [LEGACY]
    assert [(a.finding, a.index) for a in applied.accepted] == [(CROSSING, 0)]
    info = applied.findings()[1]
    assert (info.level, info.rule, info.hint) == ("info", "cheme.line-crossing", "accepted by owner: why")


def test_proposed_and_rejected_change_nothing() -> None:
    entries = [{"rule": "cheme.line-crossing", "target": "Line_A+Line_B", "reason": "r", "status": s} for s in ("proposed", "rejected")]
    applied = apply_deviations([CROSSING], _deviations(*entries))
    assert applied.open == [CROSSING] and applied.accepted == [] and applied.notes == []


def test_a_file_that_cannot_be_read_cannot_be_accepted() -> None:
    applied = apply_deviations([SYNTAX], _deviations(_accepted(rule="pac.*", key=SYNTAX.key)))
    assert applied.open == [SYNTAX]
    assert [n.rule for n in applied.notes] == ["pac.deviation-refused"]


def test_unused_and_covers_only_for_the_rules_checked() -> None:
    text = """\
schema: pac/deviations/0.4
deviations:
  - {rule: pac.unit-legacy, target: climate.*, covers: 2, reason: r, status: accepted, accepted_by: o}
  - {rule: pac.ref-downstream, target: x, reason: r, status: accepted, accepted_by: o}
  - {rule: cheme.line-crossing, target: Line_X, reason: r, status: accepted, accepted_by: o}
"""
    data, lines = load_with_lines(text)
    applied = apply_deviations([LEGACY], Deviations.model_validate(data), lines=lines)
    assert sorted((n.rule, n.line) for n in applied.notes) == [("pac.deviation-covers", 3), ("pac.deviation-unused", 4)]
    applied = apply_deviations([LEGACY], Deviations.model_validate(data), lines=lines, checked=("pac.*", "cheme.*"))
    assert ("pac.deviation-unused", 5) in [(n.rule, n.line) for n in applied.notes]


def test_deferred_stay_open_and_are_recorded() -> None:
    deferred = [{"rule": "cheme.line-crossing", "target": "Line_A+Line_B", "reason": "later", "until": "detail"}]
    applied = apply_deviations([CROSSING], _deviations(deferred=deferred))
    assert applied.open == [CROSSING] and applied.deferred[0][1].until == "detail"


def test_a_plant_with_an_accepted_legacy_unit_passes_strict(tmp_path: Path) -> None:
    (tmp_path / "design-basis.yaml").write_text(
        "schema: pac/design-basis/0.8\nprovenance: specified\n"
        "climate:\n  'average ambient operating pressure at equipment location': {value: 1.013, unit: bara}\n",
        encoding="utf-8",
    )
    (tmp_path / "plant.yaml").write_text(yaml.safe_dump({"schema": "pac/plant/0.1", "documents": {
        "design_basis": "design-basis.yaml", "deviations": "deviations.yaml"}}), encoding="utf-8")
    (tmp_path / "deviations.yaml").write_text(yaml.safe_dump({"schema": "pac/deviations/0.4", "deviations": [
        {"rule": "pac.unit-legacy", "file": "design-basis.yaml", "target": "climate.*",
         "reason": "quoted from the vendor", "status": "accepted", "accepted_by": "owner"}]}), encoding="utf-8")
    before = [(f.rule, f.level) for f in validate_file(tmp_path)]
    assert ("pac.unit-legacy", "warning") in before
    after = [(f.rule, f.level) for f in validate_with_deviations(tmp_path)]
    assert after == [("pac.unit-legacy", "info") if f == ("pac.unit-legacy", "warning") else f for f in before]
