"""Conservative checks for supported input-preservation requests. No code execution."""
import ast
from collections import Counter

_MUTATORS = {
    "append", "sort", "reverse", "extend", "clear", "update", "pop", "remove", "insert",
    "popitem", "setdefault", "add", "discard", "difference_update", "intersection_update",
    "symmetric_difference_update", "__setitem__", "__delitem__", "__iadd__", "__imul__",
}


def local_list_calls(tree):
    """Allow direct list operations on one fresh outer container, never its members.

    Only unconditional allocations in the top-level function body count. Any
    second binding anywhere (even on another branch or iteration) cancels proof.
    """
    safe = set()
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        nodes = list(ast.walk(fn))
        # Avoid inferring across scopes or less common forms of name binding.
        unsupported = (ast.Global, ast.Nonlocal, ast.Import, ast.ImportFrom, ast.ExceptHandler,
                       ast.Match, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        if any(isinstance(n, unsupported) for n in nodes if n is not fn):
            continue
        bindings = Counter(n.id for n in nodes if isinstance(n, ast.Name)
                           and isinstance(n.ctx, (ast.Store, ast.Del)))
        bindings.update(n.arg for n in nodes if isinstance(n, ast.arg))
        fresh = set()
        for statement in fn.body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
                target = statement.targets[0]
            elif isinstance(statement, ast.AnnAssign):
                target = statement.target
            else:
                target = None
            if (isinstance(target, ast.Name) and bindings[target.id] == 1
                    and isinstance(statement.value, (ast.List, ast.ListComp))):
                fresh.add(target.id)
                continue
            for node in ast.walk(statement):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                receiver = node.func.value
                if (isinstance(receiver, ast.Name) and receiver.id in fresh
                        and node.func.attr in {"append", "extend", "sort", "reverse"}):
                    safe.add(node)
    return safe


def possible_mutation(tree, safe_calls):
    safe_methods = {call.func for call in safe_calls}
    for node in ast.walk(tree):
        if isinstance(node, ast.AugAssign):
            return True
        if isinstance(node, (ast.Subscript, ast.Attribute)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            return True
        # Include method references assigned to another name, not just inline calls.
        if isinstance(node, ast.Attribute) and node.attr in _MUTATORS and node not in safe_methods:
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {
            "getattr", "setattr", "delattr", "vars"
        }:
            return True
    return False
