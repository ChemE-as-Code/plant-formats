"""The linked scenario model's views: worksheet rows and CSV, LOPA, bow-tie, on ASU-1's study."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest
import yaml

from plant_formats.hazop import (
    WORKSHEET_COLUMNS,
    Hazop,
    bowtie,
    bowties,
    lopa_result,
    lopa_table,
    mitigated_frequency,
    rating_band,
    required_sil,
    worksheet_csv,
    worksheet_rows,
)

ROOT = Path(__file__).parents[1]
STUDY = Hazop.model_validate(yaml.safe_load((ROOT / "examples" / "asu-1" / "hazop.yaml").read_text(encoding="utf-8")))
VALID = Hazop.model_validate(yaml.safe_load((ROOT / "conformance" / "files" / "hazop" / "hazop-valid.yaml").read_text(encoding="utf-8")))


def test_mitigated_frequency_is_the_product() -> None:
    # 0.1 /a x occupancy 50 % x PSV 0.01 x SIF 0.1
    assert mitigated_frequency(VALID, "s1") == pytest.approx(5e-5)
    result = lopa_result(VALID, "s1")
    assert result is not None
    assert result.target_frequency == pytest.approx(1e-4)
    assert result.ratio == pytest.approx(0.5) and result.meets_target
    # without the SIF being sized: 5e-4 against 1e-4
    assert result.required_rrf == pytest.approx(5) and result.required_sil == "a"


def test_asu_lopa_reproduces_the_screening() -> None:
    # D-111 rows 7, 8 and 10 (revised in D-114): RRF 100, SIL 2, as allocated
    rows = {r.scenario: r for r in lopa_table(STUDY)}
    assert set(rows) == {"h03_s16", "h03_s18", "h03_s33"}
    for row in rows.values():
        assert row.result.required_rrf == pytest.approx(100)
        assert row.result.required_sil == "2" == str(row.sil)
        assert row.result.meets_target
    assert rows["h03_s33"].conditional_modifiers == (("hydrocarbons_concentrated", 0.1), ("ignition", 0.1))
    assert lopa_result(STUDY, "h03_s3") is None  # a HAZOP-only scenario


@pytest.mark.parametrize(("rrf", "sil"), [(0.5, "none"), (1.0, "none"), (1.3, "a"), (10, "1"), (99.99999, "1"), (100, "2"), (1e4, "4"), (2e5, "b")])
def test_required_sil_bands(rrf: float, sil: str) -> None:
    assert required_sil(rrf) == sil


def test_tbd_leaves_the_result_open() -> None:
    data = yaml.safe_load((ROOT / "conformance" / "files" / "hazop" / "hazop-valid.yaml").read_text(encoding="utf-8"))
    data["status"] = "draft"
    data["scenarios"][0]["initiating_event"]["frequency"]["value"] = "TBD"
    result = lopa_result(Hazop.model_validate(data), "s1")
    assert result is not None and result.mitigated_frequency is None and result.target_frequency == pytest.approx(1e-4)


def test_bands_are_looked_up() -> None:
    s3 = next(s for s in STUDY.scenarios if s.id == "h03_s3")
    assert s3.risk is not None
    assert [rating_band(STUDY, r) for r in s3.risk.initial] == ["medium", "medium"]
    assert [rating_band(STUDY, r) for r in s3.risk.residual] == ["low", "low"]


def test_worksheet_rows() -> None:
    rows = worksheet_rows(STUDY)
    assert len(rows) == len(STUDY.scenarios) + 1  # and the not-credible deviation
    s16 = next(r for r in rows if r.scenario_id == "h03_s16")
    assert s16.deviation == "More speed"
    assert s16.safeguards == ("I-11: overspeed trip SSHH-3108 (2oo3) closes XV-3117 and trips the compander",)
    assert s16.risk_initial == ("people 4/D high", "asset 4/D high")
    not_credible = next(r for r in rows if r.deviation_id == "h03_n2_mchw")
    assert not_credible.scenario_id is None and not_credible.consequence.startswith("Not credible:")
    assert [r.node_id for r in rows] == sorted((r.node_id for r in rows), key=[n.id for n in STUDY.nodes].index)


def test_worksheet_csv_round_trips() -> None:
    table = list(csv.reader(io.StringIO(worksheet_csv(STUDY), newline="")))
    assert tuple(table[0]) == WORKSHEET_COLUMNS
    assert len(table) == len(worksheet_rows(STUDY)) + 1
    s33 = next(r for r in table if r[-1] == "h03_s33")
    record = dict(zip(WORKSHEET_COLUMNS, s33, strict=True))
    assert record["safeguards"].split("\n")[0] == "LICA-3102 LP sump level low alarm"
    assert len(record["recommendations"].split("\n")) == 2


def test_bowtie() -> None:
    tie = bowtie(STUDY, "h03_n8_ll")
    assert tie.top_event == "Less level" and tie.node == "h03_n8"
    assert len(tie.threats) == 2 and len(tie.consequences) == 2
    assert [b.safeguard for b in tie.threats[0].barriers] == ["h03_sg20"]  # prevention
    mitigation = {b.safeguard: b for b in tie.consequences[0].barriers}
    assert list(mitigation) == ["h03_sg17", "h03_sg27"] and mitigation["h03_sg27"].pfd == pytest.approx(0.01)
    assert len(bowties(STUDY)) == 6  # every deviation with a scenario
    with pytest.raises(KeyError):
        bowtie(STUDY, "h03_n9_xx")


def test_guide_word_no_unquoted() -> None:
    assert next(d for d in VALID.deviations if d.id == "n1_no").guide_word == "no"
