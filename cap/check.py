"""Check a generated program before anything moves. A guard against mistakes and typos, not a security sandbox:
read the program before running it, as it runs on your computer."""
import ast
import builtins
import math

from . import api

SAFE_BUILTINS = {n: getattr(builtins, n) for n in (
    "range len min max abs sorted enumerate zip list dict tuple set float int round bool str any all sum reversed "
    "isinstance Exception ValueError RuntimeError KeyError IndexError TypeError StopIteration True False None").split()}
BANNED_CALLS = {"exec", "eval", "open", "compile", "getattr", "setattr", "delattr", "globals", "locals", "vars",
                "input", "__import__", "breakpoint"}


def namespace():
    ns = {"__builtins__": SAFE_BUILTINS, "math": math, "print": lambda *a: api._ctx["log"](" ".join(map(str, a)))}
    ns.update({n: getattr(api, n) for n in api.PUBLIC})
    return ns


def check(code):
    """Returns the parsed tree, or raises ValueError listing every problem."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise ValueError(f"syntax error on line {e.lineno}: {e.msg}")
    problems, defined = [], set(namespace()) | set(SAFE_BUILTINS)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            problems.append(f"line {n.lineno}: imports are not allowed (math is already available)")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("_"):
            problems.append(f"line {n.lineno}: attribute {n.attr!r} is not allowed")
        elif isinstance(n, ast.Name) and n.id.startswith("__"):
            problems.append(f"line {n.lineno}: name {n.id!r} is not allowed")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in BANNED_CALLS:
            problems.append(f"line {n.lineno}: {n.func.id}() is not allowed")
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            defined.add(n.name)
            if isinstance(n, ast.FunctionDef):
                defined.update(a.arg for a in n.args.args + n.args.kwonlyargs)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            defined.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in defined:
            problems.append(f"line {n.lineno}: {n.id!r} is not defined (the program may only use: {', '.join(api.PUBLIC)}, math)")
    if not any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body):
        problems.append("the program must define main()")
    if problems:
        raise ValueError("\n".join(dict.fromkeys(problems)))
    return tree
