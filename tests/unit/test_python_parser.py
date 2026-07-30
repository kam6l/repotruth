from pathlib import Path

from prooflayer.parsing.python import PythonSymbolParser


def test_python_parser_extracts_nested_symbols_and_routes() -> None:
    content = """\
from fastapi import APIRouter

router = APIRouter()

class TokenService:
    @router.post("/rotate")
    async def rotate(self, token: str) -> str:
        return token
"""
    symbols = PythonSymbolParser().parse(Path("auth.py"), content)

    assert [(item.symbol_type, item.qualified_name) for item in symbols] == [
        ("class", "TokenService"),
        ("method", "TokenService.rotate"),
    ]
    method = symbols[1]
    assert method.start_line == 6
    assert method.end_line == 8
    assert method.parent_qualified_name == "TokenService"
    assert method.metadata["async"] is True
    assert method.metadata["routes"] == ["router.post('/rotate')"]


def test_python_parser_includes_decorator_in_symbol_range() -> None:
    content = """\
@decorator
def operation():
    return 1
"""
    [symbol] = PythonSymbolParser().parse(Path("service.py"), content)
    assert symbol.start_line == 1
    assert symbol.end_line == 3
