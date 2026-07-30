from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from prooflayer.domain.models import ParsedSymbol


class PythonSymbolParser(ast.NodeVisitor):
    def __init__(self) -> None:
        self.symbols: list[ParsedSymbol] = []
        self.parents: list[str] = []

    def parse(self, _path: Path, content: str) -> tuple[ParsedSymbol, ...]:
        tree = ast.parse(content)
        self.visit(tree)
        return tuple(self.symbols)

    def _qualified(self, name: str) -> str:
        return ".".join([*self.parents, name])

    def _metadata_for_function(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> dict[str, Any]:
        decorators = [ast.unparse(item) for item in node.decorator_list]
        routes = [
            value
            for value in decorators
            if any(f".{method}(" in value for method in ("get", "post", "put", "patch", "delete"))
        ]
        return {
            "async": isinstance(node, ast.AsyncFunctionDef),
            "decorators": decorators,
            "routes": routes,
        }

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        parent = ".".join(self.parents) or None
        qualified = self._qualified(node.name)
        symbol_type = "method" if self.parents else "function"
        self.symbols.append(
            ParsedSymbol(
                symbol_type=symbol_type,
                name=node.name,
                qualified_name=qualified,
                start_line=min([node.lineno, *(item.lineno for item in node.decorator_list)]),
                end_line=node.end_lineno or node.lineno,
                parent_qualified_name=parent,
                metadata=self._metadata_for_function(node),
            )
        )
        self.parents.append(node.name)
        self.generic_visit(node)
        self.parents.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        parent = ".".join(self.parents) or None
        qualified = self._qualified(node.name)
        self.symbols.append(
            ParsedSymbol(
                symbol_type="class",
                name=node.name,
                qualified_name=qualified,
                start_line=min([node.lineno, *(item.lineno for item in node.decorator_list)]),
                end_line=node.end_lineno or node.lineno,
                parent_qualified_name=parent,
                metadata={
                    "decorators": [ast.unparse(item) for item in node.decorator_list],
                    "bases": [ast.unparse(item) for item in node.bases],
                },
            )
        )
        self.parents.append(node.name)
        self.generic_visit(node)
        self.parents.pop()
