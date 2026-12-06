"""Issues and holds: an approval issue may not go out with a hold open that it does not accept."""

from __future__ import annotations

from pathlib import Path

import yaml

from plant_formats.issues import Holds, Issues, open_holds_blocking

ROOT = Path(__file__).parents[1]

HOLDS = Holds.model_validate({"schema": "pac/holds/0.1", "holds": [
    {"id": "hold_a", "target": "a.yaml x", "reason": "vendor", "since": "2026-10-01", "proposed_by": "lead"},
    {"target": "b.yaml y", "reason": "client", "since": "2026-10-01", "proposed_by": "lead",
     "status": "lifted", "lifted": "2026-11-15", "lifted_by": "1a2b3c4"},
    {"id": "hold_late", "target": "c.yaml z", "reason": "vendor", "since": "2026-12-01", "proposed_by": "lead"},
]})


def _issue(status: str, accepted: list[str]) -> Issues:
    return Issues.model_validate({"schema": "pac/issues/0.1", "issues": [{
        "revision": "B", "date": "2026-11-01", "status": status, "approved_by": "owner",
        "holds_accepted": [{"value": v, "accepted_by": "owner", "date": "2026-11-01"} for v in accepted],
    }]})


def test_open_holds_block_an_approval_issue() -> None:
    blocking = [h.id or h.target for _, h in open_holds_blocking(_issue("AFD", []), HOLDS)]
    # hold_a is open; b.yaml y was lifted after the issue; hold_late was raised after it.
    assert blocking == ["hold_a", "b.yaml y"]


def test_accepted_holds_by_id_or_target() -> None:
    assert open_holds_blocking(_issue("AFC", ["hold_a", "b.yaml y"]), HOLDS) == []


def test_a_review_issue_is_not_blocked() -> None:
    assert open_holds_blocking(_issue("IFR", []), HOLDS) == []


def test_asu_hold_is_lifted() -> None:
    holds = Holds.model_validate(yaml.safe_load((ROOT / "examples" / "asu-1" / "holds.yaml").read_text(encoding="utf-8")))
    assert [(h.id, h.status, h.lifted_by) for h in holds.holds] == [
        ("hold_k1101_outlet_pressure", "lifted", "98218e4 (DESIGN.md D-089, D-090)")
    ]
