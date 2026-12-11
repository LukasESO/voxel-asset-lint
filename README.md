# voxel-asset-lint

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A lightweight Python library and CLI for inspecting and validating voxel models
and JSON game assets, including Blockbench `.bbmodel` files and pack manifests.

The parser and validator use only the Python standard library. No image files are
opened or decoded.

## Installation

```bash
python -m pip install git+https://github.com/LukasESO/voxel-asset-lint.git
```

## CLI

Inspect a model:

```bash
voxel-lint inspect assets/models/crate.bbmodel
```

Print inspection metadata as JSON:

```bash
voxel-lint inspect assets/models/crate.bbmodel --json
```

Validate a file or scan a directory recursively:

```bash
voxel-lint validate assets/models/crate.bbmodel
voxel-lint validate assets/ --strict --json
```

For validation, relative texture paths are first resolved beside each model.
If not found there, the CLI searches recursively by filename under the parent
of the supplied path. For example, validating `project/models/` searches
`project/` and its subdirectories for referenced textures.

The CLI exits with status `1` when validation errors are found and `2` for
input or parsing errors. In strict mode, warnings are promoted to errors.
Directories are scanned for `.json` and `.bbmodel` files.

## Python API

```python
from voxel_asset_lint import load_model, validate

inspection = load_model("assets/models/crate.bbmodel")
print(inspection.format, inspection.element_count, inspection.animations)

issues = validate(inspection, source_path="assets/models/crate.bbmodel")
for issue in issues:
    print(issue.severity, issue.code, issue.message)
```

You can also configure model-coordinate bounds:

```python
from voxel_asset_lint import ValidationConfig, load_model, validate

inspection = load_model("assets/models/crate.bbmodel")
issues = validate(
    inspection,
    source_path="assets/models/crate.bbmodel",
    config=ValidationConfig(
        bounds_min=(-16, -16, -16),
        bounds_max=(32, 32, 32),
        strict=True,
    ),
)
```

## Validation rules

| Code | Rule |
| --- | --- |
| `VAL001` | A declared texture file is missing |
| `VAL002` | A declared texture is not referenced |
| `VAL003` | An element is outside the configured coordinate bounds |
| `VAL004` | Duplicate bone or group names |
| `VAL005` | Duplicate element names |
| `VAL006` | Malformed face UV data |
| `VAL007` | Texture dimensions are not powers of two |
| `VAL008` | A face references an undeclared texture index |
| `PARSE001` | A file cannot be parsed during validation |

Texture resolution metadata is extracted from the model when available.
Texture files are checked for existence, but their contents are not decoded.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.
