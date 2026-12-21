"""사람이 읽는 실행 문자열에 긴 짝대기(U+2014 · U+2013)가 다시 생기지 않는지 센다.
주석·docstring·시험·`skins/` 는 세지 않는다."""

import ast
import pathlib

PC = pathlib.Path(__file__).resolve().parents[1]
SKIP = {"tests", "skins", "build", "dist", "_shot_skin.py"}
DOCUMENTED = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def test_no_long_dash_in_strings():
    found = []
    for path in PC.rglob("*.py"):
        if SKIP & set(path.relative_to(PC).parts):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        docs = {id(n.body[0].value) for n in ast.walk(tree)
                if isinstance(n, DOCUMENTED) and n.body and isinstance(n.body[0], ast.Expr)}
        for n in ast.walk(tree):
            if (isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
                    and ("\u2014" in n.value or "\u2013" in n.value)):
                found.append(f"{path.relative_to(PC).as_posix()}:{n.lineno}")
    assert not found, found
