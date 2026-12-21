"""Small, explicit vocabulary shared by intake and independent review."""
import re
from dataclasses import dataclass

PYTHON = "Python only"
LIB = "Standard library only"
API = "No external APIs"
DB = "No database"
PRESERVE = "Preserve original data"
RULES = {
    PRESERVE: (
        r"(?:do not|never|without) (?:modify|change|mutate|modifying|changing|mutating)"
        r"|preserve (?:the )?(?:original|input)"
        r"|(?:leave|keep) (?:(?:my|the) )?(?:original )?(?:list|data|input|records) (?:untouched|unchanged)"
    ),
    PYTHON: r"\bpython(?:3)?\b",
    LIB: (
        r"standard[- ]library|stdlib|built[- ]ins only|(?:no|without|avoid|"
        r"(?:do not|never|cannot) (?:use|install|bring in|add)) (?:any )?"
        r"(?:third[- ]party|(?:extra|external) (?:packages|dependencies|libraries))"
    ),
    API: r"(?:no|without|avoid|do not use|do not call) (?:any |an? )?(?:external |remote )?apis?\b|offline",
    DB: r"(?:no|without|avoid|do not use) (?:a |any )?(?:databases?|db|sql)\b",
}

INPUT_HELP = "Specify a list of numbers as input."
EMPTY_HELP = "For empty input, specify return 0, return None or raise ValueError."
_COLLECTION = re.compile(r"\bcollection of (?:numbers|numeric values)\b")
_EMPTY = re.compile(r"\b(?:empty|no (?:numbers|values|items))\b")
_RAISE = re.compile(r"\braise (?:an? )?(?:descriptive )?(?:valueerror|exception|error)\b")


@dataclass(frozen=True)
class Intent:
    constraints: tuple[str, ...]
    conflicts: tuple[str, ...]
    operation: str
    parameter: str
    empty: str
    function: str
    named: bool
    input_kind: str


def _empty_policy(s, conflicts):
    if not _EMPTY.search(s):
        return ""
    # Check for conflicting instructions across the entire request, but
    # require the chosen behavior to appear with the empty-input condition.
    outcomes = set()
    bound = False
    for clause in re.split(r"[!?;]|\.(?!\d)", s):
        returns = re.findall(r"\breturn (zero|0|none)\b(?!\.\d)", clause)
        raises = _RAISE.search(clause)
        if (returns or raises) and _EMPTY.search(clause):
            bound = True
        outcomes.update("None" if value == "none" else "0" for value in returns)
        if raises:
            outcomes.add("ValueError")
    if len(outcomes) > 1:
        conflicts.append("Choose a single empty-list result.")
        return ""
    return next(iter(outcomes)) if bound else ""


def inspect_request(request: str) -> Intent:
    s = " ".join(request.lower().split()).replace("’", "'")
    s = s.replace("don't", "do not").replace("can't", "cannot")
    constraints = tuple(k for k, pattern in RULES.items() if re.search(pattern, s))
    conflicts = []
    positive = re.sub(r"(?:do not|never|cannot) (?:use|call|import|install)\b", "", s)
    package = re.search(r"\b(?:use|using|import|with|require) (numpy|pandas|requests|scipy)\b", positive)
    if LIB in constraints and package:
        name = {"numpy": "NumPy", "scipy": "SciPy"}.get(package[1], package[1])
        conflicts.append(f"{name} is a third-party package. Remove it or allow external dependencies.")
    for rule, pattern, detail in [
        (API, r"(?:use|call|query|using) (?:an? |the )?(?:external |remote )?api\b|https?://", "API access"),
        (DB, r"(?:use|using|write to|save to|store in) (?:an? |the )?(?:database|sqlite3?|postgres\w*|db)\b", "database access"),
        (PYTHON, r"(?:in|using|use) (?:javascript|java|rust|typescript)\b", "another language"),
    ]:
        if rule in constraints and re.search(pattern, positive):
            conflicts.append(f"{rule} conflicts with requested {detail}. Choose one.")
    mean = re.search(r"\b(?:average|mean)\b", s)
    total = re.search(r"\b(?:sum|total)\b", s)
    if re.search(r"\b(?:do not|never|not) (?:calculate (?:the )?|compute (?:the )?)?(?:average|mean|sum|total|return|raise|filter|sort|include|open)\b", s):
        conflicts.append("Specify the desired operation and result positively.")
    if mean and total:
        conflicts.append("Choose one result per proposal, average or sum.")
    empty = _empty_policy(s, conflicts)
    explicit = re.search(r"\b(?:(?:input|parameter|argument|list) (?:named|called)|parameter|argument) `?([A-Za-z_]\w*)", request, re.I)
    kind = ""
    if _COLLECTION.search(s):
        kind = "collection"
    elif re.search(r"\blist\b", s):
        kind = "list"
    parameter = explicit[1] if explicit else "values" if kind else ""
    name = re.search(r"function (?:named|called) `?([A-Za-z_]\w*)", request, re.I)
    return Intent(constraints, tuple(conflicts), "average" if mean else "sum" if total else "",
                  parameter, empty, name[1] if name else "", bool(explicit), kind)
