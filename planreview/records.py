"""One fixed attraction schema. All emitted Python is review text."""
import re
from dataclasses import dataclass

from .models import Proposal, Requirements

EXAMPLE = (
    "Create a Python function that accepts a list of attractions containing names, estimated wait "
    "times, minimum height requirements, and operating status. Return attractions that are open, "
    "meet the guest's height requirements, and have a wait time below 45 minutes. "
    "Sort the results by shortest wait time. Use only the Python standard library and do not "
    "modify the original data."
)


@dataclass(frozen=True)
class Filter:
    op: str | None
    limit: int | None
    missing: tuple[str, ...]
    confirmed: tuple[str, ...]


# Keep the noun, comparison, quantity and unit together. A bare duration
# does not tell us which side of the boundary the user wants.
_WAIT = re.compile(
    r"\b(?P<maximum>maximum )?wait(?: times?)? (?:of )?"
    r"(?:(?P<comparison>below|under|less than|at most|no more than|<=|<)\s*)?"
    r"(?P<minutes>\d{1,5})\s*(?:minutes?|mins?)\b(?P<suffix> or less\b)?"
)
_EDGE = re.compile(
    r"\bexactly (\d{1,5}) minutes? (?:should be |is |must be )?(included|excluded)\b"
)
_THRESHOLD_HELP = "Specify one positive wait threshold in minutes using below or at most."


def _threshold(s):
    matches = list(_WAIT.finditer(s))
    if len(matches) != 1:
        return None, None, _THRESHOLD_HELP
    match = matches[0]
    limit = int(match["minutes"])
    comparison = match["comparison"]
    inclusive = match["maximum"] or match["suffix"]
    if not limit or not (inclusive or comparison):
        return None, None, _THRESHOLD_HELP
    strict = comparison in {"below", "under", "less than", "<"}
    before, after = s[:match.start()], s[match.end():]
    # A second bound can omit "wait time", e.g. "below 30 minutes or at most 50 minutes".
    other_bound = re.search(
        r"(?:\b(?:or|and|below|under|than|most|above|over|least) |[<>]=?\s*)\d+\s*min",
        before + " " + after,
    )
    negated = re.search(r"\b(?:not|never) (?:a )?$", before)
    alternative = re.match(r" or (?:more|longer|higher|greater|fewer)\b", after)
    if (strict and inclusive) or negated or alternative or other_bound:
        return None, None, "Clarify the wait threshold. Specify one unambiguous upper bound."
    for value, outcome in _EDGE.findall(s):
        if int(value) != limit or (outcome == "excluded") != strict:
            return None, None, "Clarify whether the wait threshold itself should be included."
    return ("<" if strict else "<="), limit, None


def parse_filter(text):
    s = " ".join(text.lower().split())
    if not re.search(r"\battractions?\b", s):
        return None
    if re.search(r"\b(average|mean|sum|total)\b", s) and not re.search(r"\b(filter|sort|open)\b", s):
        return None
    missing, confirmed = [], []
    if not re.search(r"\blist\b", s):
        missing.append("Specify a list of attraction records.")
    if re.search(r"\bopen\b", s):
        confirmed.append("Return open attractions.")
    else:
        missing.append("Confirm whether to select open attractions only.")
    if "guest" in s and "height" in s:
        confirmed.append("Guest height must meet the minimum.")
    else:
        missing.append("Confirm whether to check guest height against the minimum.")
    if (re.search(r"\bsort\w*\b.*?(shortest wait|wait (?:time )?ascending)", s)
            or re.search(r"\bby wait times?\b[^.!?;]*\bin ascending order\b", s)):
        confirmed.append("Sort by increasing wait time.")
    else:
        missing.append("Specify sorting by shortest wait.")
    op, limit, problem = _threshold(s)
    if problem:
        missing.append(problem)
    else:
        confirmed.append(f"wait_minutes {op} {limit}")
    if re.search(
        r"\b(average|mean|total|sum|closed|descending|longest|reverse|instead|also|exclude|except|"
        r"not open|only if|in place|top|limit|email|save)\b|\d+\s*(?:cm|feet|inches)", s
    ):
        missing.append("Use only open records, guest height and one maximum wait, sorted shortest first.")
    return Filter(op, limit, tuple(missing), tuple(confirmed))


def generate_filter(spec, rule, fixture):
    missing = list(rule.missing)
    if spec.function or spec.named or fixture:
        missing.append("Use the default attraction function and parameters without a dependency fixture.")
    req = Requirements(
        confirmed=rule.confirmed,
        constraints=spec.constraints, conflicts=spec.conflicts, missing=tuple(missing),
        assumptions=() if missing else ("Use name, wait_minutes, min_height and is_open keys. Heights share a unit.",
                     "Use numeric waits and heights and boolean status. Skip incomplete records.",
                     "Preserve tie order and return references to matching records in a new list."),
    )
    if missing or spec.conflicts:
        return Proposal(requirements=req, plan=(), code="", tests="", acceptance=())
    condition = f"wait_minutes {rule.op} {rule.limit}"
    edge = "[edge]" if rule.op == "<=" else "[]"
    return Proposal(
        requirements=req,
        plan=("Define eligible_attractions(attractions, guest_height).",
              "Skip incomplete, closed or ineligible records.", f"Require {condition}.",
              "Return a new list sorted by increasing wait."),
        acceptance=("Empty input yields []. Closed and incomplete entries are omitted.",
                    "Equal height qualifies. Shorter guests do not.",
                    f"At {rule.limit} minutes the record is " + ("included." if rule.op == "<=" else "excluded."),
                    "Shorter waits come first. Input contents and order stay unchanged."),
        code=f'''def eligible_attractions(attractions, guest_height):
    required = {{"name", "wait_minutes", "min_height", "is_open"}}
    matches = [
        row for row in attractions
        if required.issubset(row)
        and row["is_open"]
        and guest_height >= row["min_height"]
        and row["wait_minutes"] {rule.op} {rule.limit}
    ]
    return sorted(matches, key=lambda row: row["wait_minutes"])
''',
        tests=f'''from copy import deepcopy
from solution import eligible_attractions


def record(name, wait, height=100, opened=True):
    return dict(name=name, wait_minutes=wait, min_height=height, is_open=opened)


def test_empty():
    assert eligible_attractions([], 100) == []


def test_closed():
    assert eligible_attractions([record("Cloud", 0, opened=False)], 100) == []


def test_height():
    low = record("Pebble", 0)
    assert eligible_attractions([low], 99) == []
    assert eligible_attractions([low], 100) == [low]


def test_boundary():
    edge = record("Arc", {rule.limit})
    assert eligible_attractions([edge], 100) == {edge}
    assert eligible_attractions([record("Sky", {rule.limit + 1})], 100) == []


def test_sort():
    slow, fast = record("Fern", {rule.limit / 2}), record("Pine", 0)
    assert eligible_attractions([slow, fast], 100) == [fast, slow]


def test_missing_fields():
    for field in ("name", "wait_minutes", "min_height", "is_open"):
        row = record("Leaf", 0)
        del row[field]
        assert eligible_attractions([row], 100) == []


def test_input_unchanged():
    rows = [record("Dune", 1), record("Mist", 0)]
    before = deepcopy(rows)
    eligible_attractions(rows, 100)
    assert rows == before
''')
