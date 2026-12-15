"""Tests of the package's docstrings."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import cast

import aula_connect


def _is_text(node: ast.stmt) -> bool:
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)


def test_no_module_holds_a_text_that_documents_nothing_after_another() -> None:
    """A constant's docstring is the text right under it; a second one documents nothing."""
    stray: list[str] = []
    for path in sorted(Path(aula_connect.__file__).parent.rglob("*.py")):
        for parent in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for field in ("body", "orelse", "finalbody"):
                statements: object = getattr(parent, field, None)
                if isinstance(statements, list):
                    body = [node for node in cast(list[object], statements) if isinstance(node, ast.stmt)]
                    stray += [f"{path.name}:{node.lineno}" for before, node in zip(body, body[1:]) if _is_text(before) and _is_text(node)]
    assert stray == []
