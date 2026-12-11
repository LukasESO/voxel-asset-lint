"""Configurable static validation rules for inspected assets."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from voxel_asset_lint.parser import InspectionResult

Severity = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One actionable validation finding."""

    code: str
    message: str
    severity: Severity
    location: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationConfig:
    """Validation settings. Bounds are inclusive model-coordinate limits."""

    bounds_min: tuple[float, float, float] = (-16.0, -16.0, -16.0)
    bounds_max: tuple[float, float, float] = (32.0, 32.0, 32.0)
    strict: bool = False


def validate(
    result: InspectionResult,
    *,
    source_path: str | Path | None = None,
    texture_search_root: str | Path | None = None,
    config: ValidationConfig | None = None,
) -> list[ValidationIssue]:
    """Run static validation rules and return findings in deterministic order."""
    settings = config or ValidationConfig()
    issues: list[ValidationIssue] = []

    for texture in result.textures:
        if texture.path and source_path is not None:
            texture_path = Path(texture.path)
            if not _texture_exists(texture_path, source_path, texture_search_root):
                issues.append(
                    ValidationIssue(
                        "VAL001",
                        f"Texture file '{texture.path}' does not exist.",
                        "error",
                        texture.identifier,
                    )
                )

        if not texture.referenced:
            issues.append(
                ValidationIssue(
                    "VAL002",
                    f"Texture '{texture.identifier}' is declared but not referenced.",
                    _strict_severity(settings),
                    texture.identifier,
                )
            )

        width, height = texture.width, texture.height
        if width is not None and height is not None:
            if not _is_power_of_two(width) or not _is_power_of_two(height):
                issues.append(
                    ValidationIssue(
                        "VAL007",
                        f"Texture '{texture.identifier}' has dimensions "
                        f"{width}x{height}; both dimensions should be powers of two.",
                        _strict_severity(settings),
                        texture.identifier,
                    )
                )

    for reference in result.texture_references:
        if reference.startswith("#"):
            issues.append(
                ValidationIssue(
                    "VAL008",
                    f"Face references texture index {reference[1:]}, but that texture "
                    "is not declared.",
                    "error",
                    reference,
                )
            )

    issues.extend(_duplicate_issues(result.bones, "VAL004", "bone/group"))
    issues.extend(
        _duplicate_issues(
            tuple(element.name for element in result.elements if element.name is not None),
            "VAL005",
            "element",
        )
    )

    for index, element in enumerate(result.elements):
        if element.from_xyz is not None and element.to_xyz is not None:
            for label, point in (("from", element.from_xyz), ("to", element.to_xyz)):
                if any(
                    coordinate < lower or coordinate > upper
                    for coordinate, lower, upper in zip(
                        point, settings.bounds_min, settings.bounds_max, strict=True
                    )
                ):
                    issues.append(
                        ValidationIssue(
                            "VAL003",
                            f"Element '{element.name or index}' has {label} coordinates "
                            f"{point} outside the allowed bounds "
                            f"{settings.bounds_min} to {settings.bounds_max}.",
                            "error",
                            f"elements[{index}].{label}",
                        )
                    )

        for location, uv in element.face_uvs:
            if not _valid_uv(uv):
                issues.append(
                    ValidationIssue(
                        "VAL006",
                        "UV must contain exactly four finite numeric values.",
                        "error",
                        location,
                    )
                )

    return issues


def _texture_exists(
    texture_path: Path,
    source_path: str | Path,
    search_root: str | Path | None,
) -> bool:
    if texture_path.is_absolute():
        return texture_path.is_file()

    if (Path(source_path).parent / texture_path).is_file():
        return True

    if search_root is None:
        return False

    root = Path(search_root)
    if (root / texture_path).is_file():
        return True

    return any(candidate.is_file() for candidate in root.rglob(texture_path.name))


def _strict_severity(config: ValidationConfig) -> Severity:
    return "error" if config.strict else "warning"


def _is_power_of_two(value: int) -> bool:
    return value > 0 and value & (value - 1) == 0


def _valid_uv(value: object) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 4
        and all(
            not isinstance(component, bool)
            and isinstance(component, (int, float))
            and math.isfinite(component)
            for component in value
        )
    )


def _duplicate_issues(
    names: tuple[str, ...],
    code: str,
    kind: str,
) -> list[ValidationIssue]:
    seen: set[str] = set()
    reported: set[str] = set()
    issues: list[ValidationIssue] = []

    for name in names:
        if name in seen and name not in reported:
            issues.append(
                ValidationIssue(
                    code,
                    f"Duplicate {kind} name '{name}'.",
                    "error",
                    name,
                )
            )
            reported.add(name)
        seen.add(name)

    return issues
