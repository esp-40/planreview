import keyword
import re

from .records import EXAMPLE, generate_filter, parse_filter
from .intent import EMPTY_HELP, INPUT_HELP, inspect_request
from .models import Proposal, Requirements

EXAMPLES = {
    "Guest wait times": "Write a Python function to average a list of attraction wait times in minutes. Return 0 for an empty list. Standard library only. No external APIs. No database.",
    "Eligible attractions": EXAMPLE,
    "Missing details": "Calculate the average wait time in Python.",
    "Conflicting instructions": "Sum a list of numbers using NumPy. Standard library only. Return 0 for an empty list.",
    "Dependency violation · test fixture": "Average a list of numbers. Standard library only. Return 0 for an empty list.",
    "Revision exercise": "Sum a list of ticket counts. Return 0 for an empty list. Python only.",
}
FIXTURE = "Dependency violation · test fixture"


def generate(request: str, *, inject_dependency=False) -> Proposal:
    spec = inspect_request(request)
    rule = parse_filter(request)
    if rule:
        return generate_filter(spec, rule, inject_dependency)
    missing, confirmed, assumptions = [], [], []
    arg = spec.parameter
    fn = spec.function or f"{spec.operation}_values"
    unsupported = (
        not spec.operation
        or (re.search(r"\braise\b", request, re.I) and spec.empty != "ValueError")
        or re.search(
            r"\b(email|send|upload|publish|deploy|median|weighted|convert|multiply|double|subtract|"
            r"add|percentage|variance|product|even|odd|positive|nonzero|api call|connect|store|save|"
            r"javascript|java|rust|typescript|numpy|pandas|requests|scipy|sqlite3?|download|round\w*|"
            r"filter\w*|ignore|exclude|sort\w*|csv|file|dict\w*|negative\w*|fetch|print|maximum|"
            r"minimum|distinct|unique)\b", request, re.I
        )
    )
    if unsupported and not spec.conflicts:
        req = Requirements(
            confirmed=(), constraints=spec.constraints, assumptions=(), conflicts=(),
            missing=("Unsupported request. The demo supports an average or sum of numbers, "
                     "or filtering open attractions by guest height and wait time, shortest wait first.",),
        )
        return Proposal(requirements=req, plan=(), code="", tests="", acceptance=())
    if spec.operation:
        confirmed.append(f"Calculate the {spec.operation}.")
    if not spec.input_kind:
        missing.append(INPUT_HELP)
    else:
        confirmed.append(f"Accept a {spec.input_kind} of numbers as input.")
        assumptions.append("All items are finite numbers in the same unit.")
        if spec.input_kind == "collection":
            assumptions.append("Represent the collection as a list.")
    raises = spec.empty == "ValueError"
    if not spec.empty:
        missing.append(EMPTY_HELP)
    elif raises and re.search(r"\bValueError\b", request, re.I):
        confirmed.append("Raise ValueError for empty input.")
    elif raises:
        confirmed.append("Raise an exception for empty input.")
        assumptions.append("Use ValueError with a message explaining the empty input.")
    else:
        confirmed.append(f"Return {spec.empty} for empty input.")
    if spec.function:
        confirmed.append(f"Name the function {fn}.")
    if arg and arg != "values":
        confirmed.append(f"Name the input {arg}.")
    reserved = {"sum", "len", "np"}
    if raises:
        reserved.update({"ValueError", "AssertionError", "str"})
    if any(keyword.iskeyword(x) or x in reserved for x in (arg, fn)):
        missing.append("Choose identifiers that do not shadow Python keywords or template built-ins.")
    req = Requirements(confirmed=tuple(confirmed), constraints=spec.constraints,
                       assumptions=tuple(assumptions), missing=tuple(missing), conflicts=spec.conflicts)
    if missing or spec.conflicts:
        return Proposal(requirements=req, plan=(), code="", tests="", acceptance=())
    average = spec.operation == "average"
    result = 12 if average else 36
    expr = f"sum({arg})" + (f" / len({arg})" if average else "")
    prefix = ""
    if inject_dependency:
        prefix = "import numpy as np\n\n"
        expr = f"np.{'mean' if average else 'sum'}({arg})"
    if raises:
        action = 'raise ValueError("Expected at least one number, got empty input.")'
        behavior = "raise ValueError for empty input"
        empty_test = f"""    try:
        {fn}([])
    except ValueError as error:
        assert "empty" in str(error).lower()
    else:
        raise AssertionError("Expected ValueError for empty input")"""
    else:
        action = f"return {spec.empty}"
        behavior = f"return {spec.empty} for empty input"
        empty_test = f"    assert {fn}([]) {'is' if spec.empty == 'None' else '=='} {spec.empty}"
    return Proposal(
        requirements=req,
        plan=(f"Define {fn}({arg}) in solution.py.", f"Guard the input and {behavior}.",
              f"Compute the {spec.operation} and return it.", "Check both branches with synthetic data."),
        code=f"{prefix}def {fn}({arg}):\n    if not {arg}:\n        {action}\n    return {expr}\n",
        tests=f"""from solution import {fn}


def test_three_values():
    assert {fn}([6, 12, 18]) == {result}


def test_empty():
{empty_test}
""",
        acceptance=(f"[6, 12, 18] returns {result}.", f"The function must {behavior}."),
    )
