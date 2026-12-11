from pathlib import Path

from voxel_asset_lint.parser import load_model, parse_model
from voxel_asset_lint.validator import ValidationConfig, validate

FIXTURE = Path(__file__).parent / "fixtures" / "sample.bbmodel"


def test_reports_missing_texture_file() -> None:
    result = load_model(FIXTURE)

    issues = validate(result, source_path=FIXTURE)
    missing = [issue for issue in issues if issue.code == "VAL001"]

    assert len(missing) == 1
    assert "textures/terrain.png" in missing[0].message


def test_finds_texture_by_name_under_search_root(tmp_path: Path) -> None:
    model_dir = tmp_path / "models"
    texture_dir = tmp_path / "shared" / "textures"
    model_dir.mkdir()
    texture_dir.mkdir(parents=True)
    (texture_dir / "palette.png").touch()
    result = parse_model(
        {
            "elements": [
                {
                    "from": [0, 0, 0],
                    "to": [1, 1, 1],
                    "faces": {"north": {"texture": 0}},
                }
            ],
            "textures": [{"id": "palette", "path": "palette.png"}],
        }
    )

    issues = validate(
        result,
        source_path=model_dir / "asset.bbmodel",
        texture_search_root=tmp_path,
    )

    assert not any(issue.code == "VAL001" for issue in issues)


def test_reports_duplicate_names_and_invalid_uv() -> None:
    result = parse_model(
        {
            "elements": [
                {
                    "name": "part",
                    "from": [0, 0, 0],
                    "to": [16, 16, 16],
                    "faces": {"north": {"uv": [0, 1], "texture": 4}},
                },
                {
                    "name": "part",
                    "from": [0, 0, 0],
                    "to": [16, 16, 16],
                },
            ]
        }
    )

    issues = validate(result)
    codes = {issue.code for issue in issues}

    assert "VAL005" in codes
    assert "VAL006" in codes
    assert "VAL008" in codes


def test_checks_bounds_and_strict_warnings() -> None:
    result = parse_model(
        {
            "elements": [
                {
                    "name": "outside",
                    "from": [-17, 0, 0],
                    "to": [16, 16, 16],
                }
            ],
            "textures": [
                {
                    "id": "unused",
                    "name": "unused.png",
                    "width": 10,
                    "height": 16,
                }
            ],
        }
    )

    normal_issues = validate(result)
    strict_issues = validate(result, config=ValidationConfig(strict=True))

    assert any(issue.code == "VAL003" for issue in normal_issues)
    assert any(issue.code == "VAL002" and issue.severity == "warning" for issue in normal_issues)
    assert any(issue.code == "VAL007" and issue.severity == "warning" for issue in normal_issues)
    assert any(issue.code == "VAL002" and issue.severity == "error" for issue in strict_issues)
    assert any(issue.code == "VAL007" and issue.severity == "error" for issue in strict_issues)
