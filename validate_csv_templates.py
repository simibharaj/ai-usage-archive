"""Check archive CSV files against the headers in ``templates/``.

Run from the repository root to check the bundled sample:
    python3 validate_csv_templates.py

To check a local export without uploading it:
    python3 validate_csv_templates.py --archive-dir /path/to/export

Add ``--json`` for a machine-readable report (``ok``, counts, ``issues``).

The checker reports filenames and line numbers, never CSV cell values, and does not follow
symbolic links in the selected archive. It uses only Python's standard library.
Tests: ``python3 -m unittest -v test_validate_csv_templates.py``.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent


def _display(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def _read_template(path: Path, issues: list[str], display_root: Path) -> list[str] | None:
    label = _display(path, display_root)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            header = next(reader, None)
            if not header:
                issues.append(f"{label}: missing header row")
                return None

            normalized = [field.strip().casefold() for field in header]
            if any(not field for field in normalized):
                issues.append(f"{label}: header contains an empty column name")
            if len(normalized) != len(set(normalized)):
                issues.append(f"{label}: header contains duplicate column names")

            for row in reader:
                if row and any(field.strip() for field in row):
                    issues.append(f"{label}: template should contain a header only")
                    break
            return header
    except (OSError, UnicodeError, csv.Error) as error:
        issues.append(f"{label}: could not read CSV ({type(error).__name__})")
        return None


def _describe_header_difference(header: list[str], expected: list[str]) -> str:
    """Describe header differences without echoing export-provided column names."""
    missing = [name for name in expected if name not in header]
    extra = [name for name in header if name not in expected]
    parts = []
    if missing:
        parts.append("missing " + ", ".join(repr(name) for name in missing))
    if extra:
        noun = "column" if len(extra) == 1 else "columns"
        parts.append(f"{len(extra)} unexpected {noun}")
    if not parts and sorted(header) == sorted(expected):
        parts.append("same columns in a different order")
    return f" ({'; '.join(parts)})" if parts else ""


def _archive_files(archive_dir: Path, templates_dir: Path, issues: list[str]) -> list[Path]:
    archive_root = archive_dir.resolve()
    template_root = templates_dir.resolve()
    files = []
    for path in sorted(archive_dir.rglob("*")):
        if path.is_symlink():
            if path.is_dir() or path.suffix.casefold() == ".csv":
                issues.append(f"{_display(path, archive_dir)}: symbolic links are not allowed")
            continue
        if path.suffix.casefold() != ".csv" or not path.is_file():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(archive_root):
            issues.append(f"{_display(path, archive_dir)}: file resolves outside the archive directory")
            continue
        if resolved.is_relative_to(template_root):
            continue
        files.append(path)
    return files


def validate_archive(templates_dir: Path, archive_dir: Path) -> tuple[list[str], int, int]:
    """Return issues and the counts of readable templates and archive CSVs."""
    issues: list[str] = []
    if archive_dir.is_symlink():
        return ["archive directory must not be a symbolic link"], 0, 0
    if not templates_dir.is_dir():
        return [f"templates directory not found: {templates_dir.name}"], 0, 0
    if not archive_dir.is_dir():
        return [f"archive directory not found: {archive_dir.name}"], 0, 0

    template_paths = sorted(templates_dir.glob("*.csv"))
    if not template_paths:
        issues.append("templates directory contains no CSV files")
    schemas: dict[str, list[str]] = {}
    for path in template_paths:
        if path.is_symlink():
            issues.append(f"{_display(path, templates_dir)}: symbolic links are not allowed")
            continue
        header = _read_template(path, issues, templates_dir)
        if header is not None:
            schemas[path.name.casefold()] = header

    data_files = _archive_files(archive_dir, templates_dir, issues)
    if not data_files:
        issues.append("archive directory contains no CSV files")

    for path in data_files:
        template_name = (
            f"{path.stem}.csv" if path.suffix.casefold() == ".csv" else path.name
        )
        if template_name.casefold().startswith("sample_"):
            template_name = template_name[len("sample_"):]
        expected = schemas.get(template_name.casefold())
        label = _display(path, archive_dir)
        if expected is None:
            issues.append(f"{label}: no matching template found")
            continue

        try:
            with path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.reader(source, strict=True)
                header = next(reader, None)
                if not header:
                    issues.append(f"{label}: missing header row")
                    continue
                if header != expected:
                    issues.append(
                        f"{label}: header does not match template {template_name}"
                        + _describe_header_difference(header, expected)
                    )
                for row in reader:
                    if not row or not any(field.strip() for field in row):
                        continue
                    if len(row) != len(expected):
                        issues.append(
                            f"{label}: line {reader.line_num} has {len(row)} columns; "
                            f"expected {len(expected)}"
                        )
        except (OSError, UnicodeError, csv.Error) as error:
            issues.append(f"{label}: could not read CSV ({type(error).__name__})")

    return issues, len(schemas), len(data_files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--templates-dir",
        type=Path,
        default=REPOSITORY_ROOT / "templates",
        help="directory containing one header-only CSV template per archive tab",
    )
    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=REPOSITORY_ROOT / "dashboard",
        help="directory containing exported CSV files (default: bundled dashboard sample)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print one machine-readable JSON report (for CI or other scripts) instead of text",
    )
    args = parser.parse_args(argv)

    issues, template_count, file_count = validate_archive(args.templates_dir, args.archive_dir)
    if args.json:
        print(json.dumps({
            "ok": not issues,
            "templates": template_count,
            "archive_files": file_count,
            "issues": issues,
        }, indent=2))
        return 1 if issues else 0
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        print(f"CSV check failed: {len(issues)} issue(s).")
        return 1

    print(f"CSV check passed: {template_count} template(s), {file_count} archive CSV file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
