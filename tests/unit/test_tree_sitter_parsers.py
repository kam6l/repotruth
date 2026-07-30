from pathlib import Path

from prooflayer.parsing.tree_sitter import GoSymbolParser, TypeScriptSymbolParser


def test_go_parser_extracts_package_types_functions_and_methods() -> None:
    source = """\
package auth

type Store interface {
    Get(string) string
}

type Service struct{}

func Rotate(token string) string { return token }

func (s *Service) Validate(token string) bool { return token != "" }
"""
    symbols = GoSymbolParser().parse(Path("token.go"), source)
    by_name = {item.name: item for item in symbols}

    assert by_name["Store"].symbol_type == "interface"
    assert by_name["Service"].symbol_type == "struct"
    assert by_name["Rotate"].qualified_name == "auth.Rotate"
    assert by_name["Validate"].symbol_type == "method"
    assert by_name["Validate"].qualified_name == "auth.Service.Validate"


def test_typescript_parser_extracts_interface_class_and_method() -> None:
    source = """\
interface Token { value: string }
class TokenService {
  rotate(token: Token): Token { return token; }
}
function issue(): Token { return { value: "x" }; }
"""
    symbols = TypeScriptSymbolParser("typescript").parse(Path("token.ts"), source)
    pairs = {(item.symbol_type, item.qualified_name) for item in symbols}

    assert ("interface", "Token") in pairs
    assert ("class", "TokenService") in pairs
    assert ("method", "TokenService.rotate") in pairs
    assert ("function", "issue") in pairs
