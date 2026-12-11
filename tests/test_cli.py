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
