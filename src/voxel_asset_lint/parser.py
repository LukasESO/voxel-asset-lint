"""Safe JSON loading and metadata extraction for voxel assets."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

JsonValue: TypeAlias = object
Vector3: TypeAlias = tuple[float, float, float]


class ModelParseError(ValueError):
    """Raised when an asset cannot be read as a supported JSON object."""


@dataclass(frozen=True, slots=True)
class TextureMetadata:
    """Metadata for one texture declared by an asset."""

    identifier: str
    name: str | None
    path: str | None
    width: int | None
    height: int | None
    referenced: bool


@dataclass(frozen=True, slots=True)
class ElementMetadata:
    """Metadata for one model element, including its face UV values."""

    name: str | None
    from_xyz: Vector3 | None
    to_xyz: Vector3 | None
    is_cube: bool
    face_uvs: tuple[tuple[str, JsonValue], ...]


@dataclass(frozen=True, slots=True)
class InspectionResult:
    """Extracted metadata from a model or JSON asset."""

    source: str
    format: str
    version: str | None
    texture_width: int | None
    texture_height: int | None
    element_count: int
    cube_count: int
    bones: tuple[str, ...]
    animations: tuple[str, ...]
    texture_references: tuple[str, ...]
    textures: tuple[TextureMetadata, ...]
    elements: tuple[ElementMetadata, ...]


def load_model(
    path: str | Path,
    *,
    max_bytes: int = 20 * 1024 * 1024,
) -> InspectionResult:
    """Read and inspect a JSON asset, refusing files larger than ``max_bytes``."""
    asset_path = Path(path)
    try:
        with asset_path.open("rb") as asset_file:
            raw = asset_file.read(max_bytes + 1)
    except OSError as exc:
        raise ModelParseError(f"Cannot read '{asset_path}': {exc}") from exc

    if len(raw) > max_bytes:
        raise ModelParseError(
            f"'{asset_path}' exceeds the maximum supported size of {max_bytes} bytes."
        )

    try:
        text = raw.decode("utf-8-sig")
        data = json.loads(text)
    except UnicodeDecodeError as exc:
        raise ModelParseError(f"'{asset_path}' is not valid UTF-8: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ModelParseError(
            f"'{asset_path}' contains invalid JSON at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc
    except RecursionError as exc:
        raise ModelParseError(f"'{asset_path}' contains JSON nested too deeply to parse.") from exc

    if not isinstance(data, dict):
        raise ModelParseError(f"'{asset_path}' must contain a JSON object at its root.")

    return parse_model(data, source=str(asset_path))


def parse_model(data: Mapping[str, object], *, source: str = "<memory>") -> InspectionResult:
    """Extract common model metadata from an already parsed JSON object."""
    if not isinstance(data, Mapping):
        raise ModelParseError(f"'{source}' must contain a JSON object at its root.")

    root = data
    meta = _mapping(root.get("meta"))
    header = _mapping(root.get("header"))
    version_value = (
        meta.get("format_version")
        or root.get("format_version")
        or header.get("version")
        or root.get("version")
    )
    version = str(version_value) if version_value is not None else None

    resolution = _mapping(root.get("resolution"))
    texture_width = _positive_int(resolution.get("width"))
    texture_height = _positive_int(resolution.get("height"))
    if texture_width is None:
        texture_width = _positive_int(root.get("texture_width"))
    if texture_height is None:
        texture_height = _positive_int(root.get("texture_height"))

    raw_elements = _records(root.get("elements"))
    elements = tuple(_element_metadata(item, index) for index, item in enumerate(raw_elements))

    bones = _collect_bones(root)
    animations = _collect_animations(root)

    raw_textures = _records(root.get("textures"))
    identifiers = tuple(
        _texture_identifier(texture, index) for index, texture in enumerate(raw_textures)
    )
    references = _collect_texture_references(raw_elements, identifiers)
    reference_set = set(references)

    textures = tuple(
        _texture_metadata(texture, index, identifiers[index], reference_set)
        for index, texture in enumerate(raw_textures)
    )

    if raw_elements or "outliner" in root or "meta" in root:
        asset_format = "blockbench"
    elif "minecraft:geometry" in root or "format_version" in root:
        asset_format = "bedrock"
    else:
        asset_format = "json"

    return InspectionResult(
        source=source,
        format=asset_format,
        version=version,
        texture_width=texture_width,
        texture_height=texture_height,
        element_count=len(elements),
        cube_count=sum(element.is_cube for element in elements),
        bones=bones,
        animations=animations,
        texture_references=references,
        textures=textures,
        elements=elements,
    )


def _mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, Mapping) else {}


def _records(value: object) -> list[Mapping[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _positive_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, float) and value.is_integer() and value > 0:
        return int(value)
    return None


def _vector3(value: object) -> Vector3 | None:
    if not isinstance(value, list) or len(value) != 3:
        return None
    if any(
        isinstance(component, bool)
        or not isinstance(component, (int, float))
        or not math.isfinite(component)
        for component in value
    ):
        return None
    return (float(value[0]), float(value[1]), float(value[2]))


def _element_metadata(item: Mapping[str, object], index: int) -> ElementMetadata:
    name_value = item.get("name")
    name = str(name_value) if isinstance(name_value, str) and name_value else None
    from_xyz = _vector3(item.get("from"))
    to_xyz = _vector3(item.get("to"))

    face_uvs: list[tuple[str, JsonValue]] = []
    faces = _mapping(item.get("faces"))
    for face_name, face_value in faces.items():
        face = _mapping(face_value)
        if "uv" in face:
            face_uvs.append((f"elements[{index}].faces.{face_name}.uv", face["uv"]))

    return ElementMetadata(
        name=name,
        from_xyz=from_xyz,
        to_xyz=to_xyz,
        is_cube="from" in item and "to" in item,
        face_uvs=tuple(face_uvs),
    )


def _collect_bones(root: Mapping[str, object]) -> tuple[str, ...]:
    names: list[str] = []

    for item in _records(root.get("bones")):
        name = item.get("name")
        if isinstance(name, str) and name:
            names.append(name)

    def visit(nodes: object) -> None:
        if not isinstance(nodes, list):
            return
        for node_value in nodes:
            if isinstance(node_value, str):
                continue
            node = _mapping(node_value)
            name = node.get("name")
            children = node.get("children")
            if isinstance(name, str) and name and isinstance(children, list):
                names.append(name)
            visit(children)

    visit(root.get("outliner"))

    geometries = root.get("minecraft:geometry")
    if isinstance(geometries, list):
        for geometry in geometries:
            for bone in _records(_mapping(geometry).get("bones")):
                name = bone.get("name")
                if isinstance(name, str) and name:
                    names.append(name)

    return tuple(names)


def _collect_animations(root: Mapping[str, object]) -> tuple[str, ...]:
    animations = root.get("animations")
    if isinstance(animations, Mapping):
        return tuple(str(name) for name in animations)
    if isinstance(animations, list):
        return tuple(
            name
            for item in animations
            if isinstance(item, Mapping)
            if isinstance((name := item.get("name")), str) and name
        )
    return ()


def _texture_identifier(texture: Mapping[str, object], index: int) -> str:
    for key in ("id", "uuid", "path", "name"):
        value = texture.get(key)
        if isinstance(value, str) and value:
            return value
    return f"texture[{index}]"


def _texture_path(texture: Mapping[str, object]) -> str | None:
    for key in ("path", "source"):
        value = texture.get(key)
        if isinstance(value, str) and value and not value.startswith("data:"):
            return value

    name = texture.get("name")
    if isinstance(name, str) and Path(name).suffix.lower() in {
        ".png",
        ".tga",
        ".jpg",
        ".jpeg",
        ".webp",
    }:
        return name
    return None


def _texture_metadata(
    texture: Mapping[str, object],
    index: int,
    identifier: str,
    references: set[str],
) -> TextureMetadata:
    name_value = texture.get("name")
    name = name_value if isinstance(name_value, str) else None
    width = _positive_int(texture.get("width"))
    height = _positive_int(texture.get("height"))

    return TextureMetadata(
        identifier=identifier or f"texture[{index}]",
        name=name,
        path=_texture_path(texture),
        width=width,
        height=height,
        referenced=identifier in references,
    )


def _collect_texture_references(
    elements: list[Mapping[str, object]],
    texture_identifiers: tuple[str, ...],
) -> tuple[str, ...]:
    references: list[str] = []
    for element in elements:
        faces = _mapping(element.get("faces"))
        for face_value in faces.values():
            face = _mapping(face_value)
            texture_ref = face.get("texture")
            if isinstance(texture_ref, int) and not isinstance(texture_ref, bool):
                if 0 <= texture_ref < len(texture_identifiers):
                    references.append(texture_identifiers[texture_ref])
                else:
                    references.append(f"#{texture_ref}")
            elif isinstance(texture_ref, str) and texture_ref:
                references.append(texture_ref)
    return tuple(dict.fromkeys(references))
