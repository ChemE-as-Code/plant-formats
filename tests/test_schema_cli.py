"""Generated JSON Schemas: committed copies are current, and they accept every valid case."""

from __future__ import annotations

from pathlib import Path

import jsonschema
import pytest
import yaml

from plant_formats import schema
from plant_formats.cli import main

ROOT = Path(__file__).parents[1]


def test_committed_schemas_match_the_models() -> None:
    assert schema.stale(ROOT / "schemas") == [], "run: plant-formats schema --out schemas"


def test_schemas_are_valid_2020_12() -> None:
    for file, content in schema.all_schemas().items():
        jsonschema.Draft202012Validator.check_schema(content)
        assert content["$id"].endswith(file)


def _valid_core_cases():
    core = schema.core_schema()
    for path in sorted((ROOT / "conformance" / "core").glob("*.yaml")):
        suite = yaml.safe_load(path.read_text(encoding="utf-8"))
        if suite["type"] == "Unit":
            continue
        for case in suite["cases"]:
            if case["valid"]:
                yield pytest.param(core, suite["type"], case["data"], id=f"{path.stem}: {case['name']}")


@pytest.mark.parametrize(("core", "type_name", "data"), list(_valid_core_cases()))
def test_json_schema_accepts_every_valid_case(core: dict, type_name: str, data: object) -> None:
    """A tool that only has the JSON Schema must never refuse a valid value."""
    sub = {"$schema": schema.DIALECT, "$defs": core["$defs"], "$ref": f"#/$defs/{type_name}"}
    jsonschema.Draft202012Validator(sub).validate(data)


def test_valid_tagging_file_passes_its_json_schema() -> None:
    data = yaml.safe_load((ROOT / "conformance" / "files" / "tagging" / "tagging-valid.yaml").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema.format_schemas()["tagging-0.1.schema.json"]).validate(data)


def test_cli_validate_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    files = ROOT / "conformance" / "files" / "tagging"
    assert main(["validate", str(files / "tagging-valid.yaml")]) == 0
    assert main(["validate", str(files / "tagging-unanchored.yaml")]) == 1
    assert "pac.value-invalid" in capsys.readouterr().out


def test_cli_schema_check(tmp_path: Path) -> None:
    assert main(["schema", "--out", str(tmp_path), "--check"]) == 1
    assert main(["schema", "--out", str(tmp_path)]) == 0
    assert main(["schema", "--out", str(tmp_path), "--check"]) == 0


def test_version_is_the_packages(capsys) -> None:
    """``__version__`` and ``--version`` name the version pyproject.toml gives."""
    import re

    import plant_formats

    pyproject = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    expected = re.search(r'^version = "(.+)"$', pyproject, re.M).group(1)  # tomllib needs Python 3.11
    assert plant_formats.__version__ == expected
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.strip() == f"plant-formats {expected}"
