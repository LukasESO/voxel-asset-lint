from pathlib import Path

import pytest

from voxel_asset_lint.parser import ModelParseError, load_model, parse_model

FIXTURE = Path(__file__).parent / "fixtures" / "sample.bbmodel"


def test_loads_blockbench_metadata() -> None:
    result = load_model(FIXTURE)

    assert result.format == "blockbench"
    assert result.version == "4.9"
    assert (result.texture_width, result.texture_height) == (16, 16)
    assert result.element_count == 1
    assert result.cube_count == 1
    assert result.bones == ("Root",)
    assert result.animations == ("idle",)
    assert result.texture_references == ("texture-main",)
    assert result.textures[0].referenced is True
    assert result.elements[0].name == "body"


def test_rejects_non_object_root(tmp_path: Path) -> None:
    asset = tmp_path / "array.json"
    asset.write_text("[]", encoding="utf-8")

    with pytest.raises(ModelParseError, match="JSON object"):
        load_model(asset)


def test_rejects_invalid_json(tmp_path: Path) -> None:
    asset = tmp_path / "invalid.json"
    asset.write_text("{", encoding="utf-8")

    with pytest.raises(ModelParseError, match="invalid JSON"):
        load_model(asset)


def test_enforces_maximum_file_size(tmp_path: Path) -> None:
    asset = tmp_path / "large.json"
    asset.write_text('{"name": "large"}', encoding="utf-8")

    with pytest.raises(ModelParseError, match="maximum supported size"):
        load_model(asset, max_bytes=4)


def test_parses_generic_json_manifest() -> None:
    result = parse_model(
        {"format_version": "1.20.0", "header": {"version": [1, 0, 0]}},
        source="manifest.json",
    )

    assert result.format == "bedrock"
    assert result.version == "1.20.0"
