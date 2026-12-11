import json
from pathlib import Path

from voxel_asset_lint.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "sample.bbmodel"


def test_inspect_json_output(capsys) -> None:
    exit_code = main(["inspect", str(FIXTURE), "--json"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert '"format": "blockbench"' in output


def test_validate_json_output(capsys) -> None:
    exit_code = main(["validate", str(FIXTURE), "--json"])

    output = capsys.readouterr().out
    assert exit_code == 1
    assert '"VAL001"' in output
    assert '"summary"' in output


def test_validate_directory_finds_textures_in_parent_tree(
    tmp_path: Path,
    capsys,
) -> None:
    model_dir = tmp_path / "modeled_bbmodels"
    texture_dir = tmp_path / "textures"
    model_dir.mkdir()
    texture_dir.mkdir()
    (texture_dir / "palette.png").touch()
    (model_dir / "model.bbmodel").write_text(
        json.dumps(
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
        ),
        encoding="utf-8",
    )

    exit_code = main(["validate", str(model_dir), "--json"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert '"VAL001"' not in output
