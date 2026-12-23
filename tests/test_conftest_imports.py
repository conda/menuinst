"""Ensure test modules do not import directly from conftest."""

from __future__ import annotations

import ast
from pathlib import Path

TESTS_DIR = Path(__file__).parent


def test_no_conftest_imports() -> None:
    offenders: list[str] = []
    for path in sorted(TESTS_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        relpath = path.relative_to(TESTS_DIR).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (
                (node.module is not None and "conftest" in node.module.split("."))
                or any(alias.name == "conftest" for alias in node.names)
            ):
                offenders.append(f"{relpath}:{node.lineno}")
            elif isinstance(node, ast.Import) and any(
                "conftest" in alias.name.split(".") for alias in node.names
            ):
                offenders.append(f"{relpath}:{node.lineno}")
    assert not offenders, f"Unexpected imports from conftest: {', '.join(offenders)}"
