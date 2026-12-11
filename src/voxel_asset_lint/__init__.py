"""Inspect and validate voxel-model and JSON game assets."""

from voxel_asset_lint.parser import (
    ElementMetadata,
    InspectionResult,
    ModelParseError,
    TextureMetadata,
    load_model,
    parse_model,
)
from voxel_asset_lint.validator import (
    ValidationConfig,
    ValidationIssue,
    validate,
)

__all__ = [
    "ElementMetadata",
    "InspectionResult",
    "ModelParseError",
    "TextureMetadata",
    "ValidationConfig",
    "ValidationIssue",
    "load_model",
    "parse_model",
    "validate",
]

__version__ = "0.1.0"
