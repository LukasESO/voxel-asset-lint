"""Command-line interface for voxel-asset-lint."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from voxel_asset_lint.parser import InspectionResult, ModelParseError, load_model
from voxel_asset_lint.validator import (
    ValidationConfig,
    ValidationIssue,
    validate,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voxel-lint",
        description="Inspect and validate voxel models and JSON game assets.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_command = commands.add_parser("inspect", help="inspect one asset")
    inspect_command.add_argument("file", type=Path, help="asset file to inspect")
    inspect_command.add_argument(
        "--json",
        action="store_true",
        help="print inspection metadata as JSON",
    )

    validate_command = commands.add_parser(
        "validate",
        help="validate a model file or recursively scan a directory",
    )
    validate_command.add_argument("path", type=Path, help="asset file or directory")
    validate_command.add_argument(
        "--strict",
        action="store_true",
        help="treat warnings as errors",
    )
    validate_command.add_argument(
        "--json",
        action="store_true",
        help="print findings and summary as JSON",
    )
    return parser


def _print_inspection(result: InspectionResult) -> None:
    print(f"File: {result.source}")
    print(f"Format: {result.format}")
    print(f"Version: {result.version or 'unknown'}")
    resolution = (
        f"{result.texture_width}x{result.texture_height}"
        if result.texture_width is not None and result.texture_height is not None
        else "unknown"
    )
    print(f"Texture resolution: {resolution}")
    print(f"Elements: {result.element_count} ({result.cube_count} cubes)")
    print(f"Bones/groups: {len(result.bones)}")
    print(f"Animations: {len(result.animations)}")
    print(f"Textures: {len(result.textures)}")
    if result.bones:
        print(f"  Names: {', '.join(result.bones)}")
    if result.animations:
        print(f"  Names: {', '.join(result.animations)}")
    if result.texture_references:
        print(f"Texture references: {', '.join(result.texture_references)}")


def _files_to_validate(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted(
            candidate
            for candidate in path.rglob("*")
            if candidate.is_file() and candidate.suffix.lower() in {".json", ".bbmodel"}
        )
    return []


def _validate_files(
    files: list[Path],
    config: ValidationConfig,
    texture_search_root: Path,
) -> list[tuple[Path, list[ValidationIssue]]]:
    results: list[tuple[Path, list[ValidationIssue]]] = []
    for file_path in files:
        try:
            inspection = load_model(file_path)
        except ModelParseError as exc:
            issues = [
                ValidationIssue(
                    "PARSE001",
                    str(exc),
                    "error",
                    str(file_path),
                )
            ]
        else:
            issues = validate(
                inspection,
                source_path=file_path,
                texture_search_root=texture_search_root,
                config=config,
            )
        results.append((file_path, issues))
    return results


def _print_validation_json(
    results: list[tuple[Path, list[ValidationIssue]]],
) -> None:
    files = [
        {
            "file": str(path),
            "issues": [asdict(issue) for issue in issues],
        }
        for path, issues in results
    ]
    all_issues = [issue for _, issues in results for issue in issues]
    payload = {
        "files": files,
        "summary": {
            "files": len(results),
            "errors": sum(issue.severity == "error" for issue in all_issues),
            "warnings": sum(issue.severity == "warning" for issue in all_issues),
        },
    }
    print(json.dumps(payload, indent=2))


def _print_validation_text(
    results: list[tuple[Path, list[ValidationIssue]]],
) -> None:
    all_issues = [issue for _, issues in results for issue in issues]
    for path, issues in results:
        for issue in issues:
            location = f" ({issue.location})" if issue.location else ""
            print(
                f"{path}: {issue.severity.upper()} {issue.code}{location}: "
                f"{issue.message}"
            )

    errors = sum(issue.severity == "error" for issue in all_issues)
    warnings = sum(issue.severity == "warning" for issue in all_issues)
    print(f"Validated {len(results)} file(s): {errors} error(s), {warnings} warning(s).")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process-compatible exit status."""
    args = _build_parser().parse_args(argv)

    if args.command == "inspect":
        try:
            result = load_model(args.file)
        except ModelParseError as exc:
            print(str(exc), file=sys.stderr)
            return 2

        if args.json:
            print(json.dumps(asdict(result), indent=2))
        else:
            _print_inspection(result)
        return 0

    if not args.path.exists():
        print(f"Path does not exist: '{args.path}'.", file=sys.stderr)
        return 2

    files = _files_to_validate(args.path)
    if not files:
        print(f"No .json or .bbmodel files found at '{args.path}'.", file=sys.stderr)
        return 2

    config = ValidationConfig(strict=args.strict)
    texture_search_root = args.path.parent
    results = _validate_files(files, config, texture_search_root)
    if args.json:
        _print_validation_json(results)
    else:
        _print_validation_text(results)

    return 1 if any(
        issue.severity == "error"
        for _, issues in results
        for issue in issues
    ) else 0


if __name__ == "__main__":
    raise SystemExit(main())
