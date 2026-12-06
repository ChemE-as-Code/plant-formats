"""Reviews and review actions: derived GUIDs, the ASU examples, and the plant with them declared."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import pytest
import yaml

from plant_formats.deviations import validate_with_deviations
from plant_formats.review import BcfReview, ReviewActions, topic_guid
from plant_formats.validate import validate_file

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"

#: The lines to add to examples/asu-1/plant.yaml's documents (not added there: the manifest is
#: shared; the tests below validate a copy with them).
ASU_DOCUMENTS = {
    "review_layout14": "review-layout14.yaml",
    "review_actions": "review-actions.yaml",
    "holds": "holds.yaml",
    "deviations": "deviations.yaml",
}


def asu_with_lifecycle(tmp_path: Path) -> Path:
    plant = tmp_path / "asu-1"
    shutil.copytree(ASU, plant)
    manifest = yaml.safe_load((plant / "plant.yaml").read_text(encoding="utf-8"))
    manifest["documents"].update(ASU_DOCUMENTS)
    (plant / "plant.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return plant


@pytest.mark.parametrize("name", sorted(ASU_DOCUMENTS.values()))
def test_asu_lifecycle_files_are_clean(name: str) -> None:
    assert [str(f) for f in validate_file(ASU / name)] == []


def test_asu_plant_with_lifecycle_documents_is_clean(tmp_path: Path) -> None:
    plant = asu_with_lifecycle(tmp_path)
    assert [str(f) for f in validate_file(plant)] == []
    assert [str(f) for f in validate_with_deviations(plant)] == []


def test_topic_guid_is_stable_and_a_uuid() -> None:
    guid = topic_guid("review_layout14", "2026-10-24-layout-review14#1")
    assert uuid.UUID(guid).version == 5
    assert guid == topic_guid("review_layout14", "2026-10-24-layout-review14#1")
    assert guid != topic_guid("review_layout15", "2026-10-24-layout-review14#1")


def test_asu_review_topics_and_actions_agree() -> None:
    review = BcfReview.model_validate(yaml.safe_load((ASU / "review-layout14.yaml").read_text(encoding="utf-8")))
    actions = ReviewActions.model_validate(yaml.safe_load((ASU / "review-actions.yaml").read_text(encoding="utf-8")))
    assert {t.ServerAssignedId for t in review.Topics} == actions.topics()
    assert {label for t in review.Topics for label in t.Labels} == {p.id for p in actions.work_packages}
    assert review.Topics[1].objects() == ["K-1101"]
    assert len(set(review.guids("review_layout14").values())) == len(review.Topics)


def test_a_label_naming_no_work_package_is_found(tmp_path: Path) -> None:
    plant = asu_with_lifecycle(tmp_path)
    path = plant / "review-layout14.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("[wp_front_end_budget]", "[wp_front_end]"), encoding="utf-8")
    assert [(f.rule, f.ids) for f in validate_file(plant)] == [("pac.id-unresolved", ("wp_front_end",))]
