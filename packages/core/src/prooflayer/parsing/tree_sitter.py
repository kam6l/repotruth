from __future__ import annotations

import os
from pathlib import Path
from typing import ClassVar

from tree_sitter import Node
from tree_sitter_language_pack import PackConfig, configure, get_parser

from prooflayer.domain.models import ParsedSymbol

if cache_directory := os.getenv("PROOFLAYER_TREE_SITTER_CACHE_DIR"):
    configure(PackConfig(cache_dir=cache_directory))


def _node_text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


class GoSymbolParser:
    _declaration_kinds: ClassVar[dict[str, str]] = {
        "function_declaration": "function",
        "method_declaration": "method",
    }

    def parse(self, _path: Path, content: str) -> tuple[ParsedSymbol, ...]:
        source = content.encode()
        parser = get_parser("go")
        tree = parser.parse(source)
        if tree is None:
            return ()
        package_name = self._package_name(tree.root_node, source)
        symbols: list[ParsedSymbol] = []

        def walk(node: Node) -> None:
            symbol_type = self._declaration_kinds.get(node.type)
            if symbol_type:
                name_node = node.child_by_field_name("name")
                if name_node is not None:
                    name = _node_text(name_node, source)
                    receiver = node.child_by_field_name("receiver")
                    receiver_text = _node_text(receiver, source) if receiver is not None else None
                    prefix = package_name
                    if receiver_text:
                        cleaned = receiver_text.strip("() *")
                        receiver_type = cleaned.split()[-1].lstrip("*") if cleaned else ""
                        prefix = (
                            f"{package_name}.{receiver_type}" if receiver_type else package_name
                        )
                    symbols.append(
                        ParsedSymbol(
                            symbol_type=symbol_type,
                            name=name,
                            qualified_name=f"{prefix}.{name}" if prefix else name,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            parent_qualified_name=prefix or None,
                            metadata={"receiver": receiver_text} if receiver_text else {},
                        )
                    )
            elif node.type == "type_declaration":
                self._extract_types(node, source, package_name, symbols)
            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return tuple(symbols)

    @staticmethod
    def _package_name(root: Node, source: bytes) -> str:
        for child in root.children:
            if child.type == "package_clause":
                for part in child.children:
                    if part.type == "package_identifier":
                        return _node_text(part, source)
        return ""

    @staticmethod
    def _extract_types(
        node: Node, source: bytes, package_name: str, symbols: list[ParsedSymbol]
    ) -> None:
        stack = [node]
        while stack:
            current = stack.pop()
            if current.type == "type_spec":
                name_node = current.child_by_field_name("name")
                type_node = current.child_by_field_name("type")
                if name_node is None:
                    continue
                name = _node_text(name_node, source)
                kind_map = {"struct_type": "struct", "interface_type": "interface"}
                symbol_type = kind_map.get(type_node.type if type_node else "", "type")
                symbols.append(
                    ParsedSymbol(
                        symbol_type=symbol_type,
                        name=name,
                        qualified_name=f"{package_name}.{name}" if package_name else name,
                        start_line=current.start_point.row + 1,
                        end_line=current.end_point.row + 1,
                        parent_qualified_name=package_name or None,
                    )
                )
            else:
                stack.extend(current.children)


class TypeScriptSymbolParser:
    _kinds: ClassVar[dict[str, str]] = {
        "function_declaration": "function",
        "class_declaration": "class",
        "interface_declaration": "interface",
        "type_alias_declaration": "type",
        "method_definition": "method",
    }

    def __init__(self, language: str) -> None:
        self.language = language

    def parse(self, _path: Path, content: str) -> tuple[ParsedSymbol, ...]:
        source = content.encode()
        parser = get_parser(self.language)
        tree = parser.parse(source)
        if tree is None:
            return ()
        symbols: list[ParsedSymbol] = []

        def walk(node: Node, parent: str | None = None) -> None:
            symbol_type = self._kinds.get(node.type)
            next_parent = parent
            if symbol_type:
                name_node = node.child_by_field_name("name")
                if name_node is not None:
                    name = _node_text(name_node, source)
                    qualified = f"{parent}.{name}" if parent else name
                    symbols.append(
                        ParsedSymbol(
                            symbol_type=symbol_type,
                            name=name,
                            qualified_name=qualified,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            parent_qualified_name=parent,
                        )
                    )
                    if symbol_type == "class":
                        next_parent = qualified
            for child in node.children:
                walk(child, next_parent)

        walk(tree.root_node)
        return tuple(symbols)
