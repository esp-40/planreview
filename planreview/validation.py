"""Static review only. Never import or run proposal text."""
import ast
import sys

from .records import parse_filter
from .intent import API, DB, EMPTY_HELP, INPUT_HELP, LIB, PRESERVE, inspect_request
from .models import Finding, Proposal
from .mutation import local_list_calls, possible_mutation

NETWORK = {"requests","urllib","http","socket","httpx","aiohttp","ftplib","xmlrpc"}
DATABASE = {"sqlite3","psycopg","psycopg2","sqlalchemy","pymongo","mysql","dbm"}
UNSAFE = {"subprocess","ctypes","importlib"}


def review(request: str, proposal: Proposal):
    try:
        return _review(request, proposal)
    except RecursionError:
        return (Finding(level="block", message="Simplify deeply nested expressions."),)


def clarification(request, r):
    spec = inspect_request(request)
    rule = parse_filter(request)
    errors = list(spec.conflicts)
    for label, issues in (("conflict", r.conflicts), ("missing requirement", r.missing)):
        errors.extend(issue if issue.strip() else f"The proposal lists a {label} without details."
                      for issue in issues)
    if rule:
        errors.extend(rule.missing)
    if not request.strip():
        errors.append("Describe a feature first.")
    if spec.operation and not spec.input_kind:
        errors.append(INPUT_HELP)
    if spec.operation and not spec.empty:
        errors.append(EMPTY_HELP)
    return list(dict.fromkeys(errors))


def _has_empty_guard(fn, arg, policy):
    for node in fn.body:
        if isinstance(node, ast.Return):
            break
        if not isinstance(node, ast.If) or ast.unparse(node.test) != f"not {arg}":
            continue
        action = node.body[0]
        if policy != "ValueError":
            return ast.unparse(action) == f"return {policy}"
        if not isinstance(action, ast.Raise) or not isinstance(action.exc, ast.Call):
            return False
        call = action.exc
        return (ast.unparse(call.func) == "ValueError" and len(call.args) == 1
                and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)
                and bool(call.args[0].value.strip()))
    return False


def _ascending_wait_sort(fn, safe_calls):
    def wait_key(call):
        return (any(k.arg == "key" and "wait_minutes" in ast.unparse(k.value) for k in call.keywords)
                and not any(k.arg in ("reverse", None) for k in call.keywords))

    if any(isinstance(n, ast.Call) and ast.unparse(n.func) == "sorted" and wait_key(n)
           for n in ast.walk(fn)):
        return True
    # Also accept a final local sort immediately followed by return of that same list.
    if len(fn.body) < 2:
        return False
    sort, result = fn.body[-2:]
    return (isinstance(sort, ast.Expr) and sort.value in safe_calls
            and sort.value.func.attr == "sort" and wait_key(sort.value)
            and isinstance(result, ast.Return) and isinstance(result.value, ast.Name)
            and result.value.id == sort.value.func.value.id)


def _review(request: str, proposal: Proposal):
    p = Proposal.model_validate(proposal.model_dump())
    spec = inspect_request(request)
    rule = parse_filter(request)
    r = p.requirements
    rules = set(spec.constraints).union(r.constraints)
    errors = clarification(request, r)
    if errors:
        if p.code.strip() or p.tests.strip() or p.plan or p.acceptance:
            errors.append("Premature artifacts were supplied while requirements are unresolved. "
                          "Clarify the request before generating a plan, code, tests or acceptance criteria.")
        return tuple(Finding(level="block", message=x) for x in errors)
    for label, items in (("confirmed requirements", r.confirmed), ("implementation plan steps", p.plan),
                         ("acceptance criteria", p.acceptance)):
        if not items or any(not item.strip() for item in items):
            errors.append(f"Include {label} with no blank entries.")
    function_name = None
    for label, source in (("Implementation", p.code), ("Tests", p.tests)):
        if not source.strip():
            errors.append("Implementation is blank. Include a Python function." if label == "Implementation"
                          else "Tests are blank. Provide test_ functions with assert statements.")
            continue
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError) as exc:
            errors.append(f"{label} cannot be parsed as Python. {exc}")
            continue
        if label == "Implementation" and (rule or PRESERVE in rules):
            safe_calls = local_list_calls(tree)
            if PRESERVE in rules and possible_mutation(tree, safe_calls):
                errors.append("Possible mutation. Use a fresh local list and avoid writes to input records or aliases.")
        funcs = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        if any(isinstance(node, ast.Expr) and not isinstance(node.value, ast.Constant)
               for node in tree.body):
            errors.append(f"{label} contains a module-level expression. Remove top-level calls.")
        if len({fn.name for fn in funcs}) != len(funcs):
            errors.append(f"{label} redefines a function. Use unique names.")
        if label == "Tests":
            tests = [f for f in funcs if f.name.startswith("test_")
                     and any(isinstance(n, ast.Assert) for n in ast.walk(f))]
            if not tests:
                errors.append("Provide test_ functions with assert statements.")
            elif function_name and not any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == function_name
                for test in tests for n in ast.walk(test)
            ):
                errors.append(f"Call {function_name} directly in a test_ function with assertions.")
        elif not funcs:
            errors.append("Include a Python function.")
        else:
            fn = next((f for f in funcs if f.name == spec.function), funcs[0])
            function_name = fn.name
            if spec.function and fn.name != spec.function:
                errors.append(f"Preserve function name {spec.function}.")
            args = [a.arg for a in fn.args.args]
            if rule:
                if args != ["attractions", "guest_height"]:
                    errors.append("Preserve inputs attractions and guest_height.")
                nodes = list(ast.walk(fn))
                comparisons = {ast.unparse(n) for n in nodes if isinstance(n, ast.Compare)}
                for expected in (f"row['wait_minutes'] {rule.op} {rule.limit}", "guest_height >= row['min_height']"):
                    if expected not in comparisons:
                        errors.append(f"Expected comparison {expected}.")
                if not any(isinstance(n, ast.Subscript) and ast.unparse(n) == "row['is_open']" for n in nodes):
                    errors.append("Check the is_open field.")
                if not _ascending_wait_sort(fn, safe_calls):
                    errors.append("Sort by ascending wait_minutes using sorted or a fresh local list.")
            elif spec.operation:
                arg = args[0] if len(args) == 1 else spec.parameter
                if len(args) != 1 or (spec.named and arg != spec.parameter):
                    errors.append(f"Preserve input {spec.parameter}.")
                expected = f"return sum({arg})" + (f" / len({arg})" if spec.operation == "average" else "")
                returns = [ast.unparse(n) for n in fn.body if isinstance(n, ast.Return)]
                if returns != [expected]:
                    errors.append(f"Supported {spec.operation} pattern requires ‘{expected}’ as the sole direct return.")
                if not _has_empty_guard(fn, arg, spec.empty):
                    action = ("raise ValueError with a descriptive message"
                              if spec.empty == "ValueError" else f"return {spec.empty}")
                    errors.append(f"Preserve input handling. Guard empty input with ‘if not {arg}’ and {action}.")
            elif spec.named and spec.parameter not in args:
                errors.append(f"Preserve input {spec.parameter}.")
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            if isinstance(node, ast.ImportFrom):
                modules = ["." * node.level + (node.module or "")]
            for module in modules:
                root = module.split(".")[0]
                if LIB in rules and root not in sys.stdlib_module_names and not (label == "Tests" and module == "solution"):
                    errors.append(f"{label} imports {module}. Remove non-standard dependencies.")
                if root in UNSAFE or (API in rules and root in NETWORK) or (DB in rules and root in DATABASE):
                    errors.append(f"{label} uses prohibited module {module}. Remove it.")
            if isinstance(node, ast.Call):
                call = ast.unparse(node.func).split(".")[-1]
                if call in {"eval","exec","compile","__import__","system","popen","open","write_text","write_bytes"}:
                    errors.append(f"{label} contains unsupported operation {call}(). Remove it.")
    findings = [Finding(level="block", message=x) for x in dict.fromkeys(errors)]
    if not errors:
        findings.append(Finding(level="pass", message="Required artifacts, Python structure and supported constraint checks passed."))
    if rule:
        findings.append(Finding(level="warning", message="Review missing keys, ties and field types. Matching expressions may occur outside the actual filter."))
    findings.append(Finding(level="unsupported", message="Static checks cannot verify runtime results, security or production readiness."))
    findings.append(Finding(level="human", message="Compare all instructions, edge cases and test expectations. Inspect side effects and safety. Nothing was executed."))
    return tuple(findings)
