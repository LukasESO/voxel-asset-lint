# Contributing

Contributions are welcome. For larger changes, open an issue first to discuss
the proposed behavior or API.

## Development setup

The package supports Python 3.10 and newer.

```bash
git clone https://github.com/<owner>/voxel-asset-lint.git
cd voxel-asset-lint
python -m pip install -e ".[dev]"
```

## Before submitting a change

Run the tests and linter:

```bash
pytest
ruff check .
```

Add or update focused tests for behavior changes. Keep the core dependency-free,
preserve compatibility with Python 3.10, and include rule codes in new validation
findings.

## Pull requests

Use a clear title and describe the change, its motivation, and how it was
validated. Keep pull requests focused and update documentation when user-facing
behavior changes.
