"""Offline regression scenarios for the local demo."""
from planreview.models import State
from planreview.workflow import Session

REQUESTS = {
    "A": "Write me something in Python that tells me the mean of a collection of numbers. Don't bring in any extra packages. Return zero if there are no numbers.",
    "B": "Calculate the average of a list using NumPy. I cannot install any third-party dependencies.",
    "C": "Can you make a function that tells me which attractions I should visit?",
    "D": "Filter open attractions by wait time and return them in ascending order. Leave my original list untouched.",
    "E": "Average a list of numbers. Return 0 for empty input.",
    "F": "Show me only attractions with a wait time of less than 30 minutes. An attraction with exactly 30 minutes should be excluded.",
    "G": "Build and deploy a complete real-time reservation platform with payment processing and user accounts.",
}
REVISION = "Average a list of numbers. Raise an exception for empty inputs."
COMPLETIONS = {
    "D": " Check guest height and use a wait time below 25 minutes.",
    "F": " Use a list of open attractions eligible by guest height. Sort by shortest wait.",
}


def export_blocked(session):
    try:
        session.export()
    except ValueError:
        return True
    return False


def check(case, request):
    s = Session()
    s.generate(request)
    if case == "E":
        s.decide(True)
        s.edit(REVISION)
        assert s.state == State.DRAFT and export_blocked(s)
        s.generate(REVISION)
    p = s.current.proposal
    r = p.requirements
    blocked = " ".join(f.message for f in s.current.findings if f.level == "block")
    print(f"{case} | {s.state} | constraints={r.constraints} | confirmed={r.confirmed}")
    if blocked:
        print("  ", blocked)
    assert export_blocked(s)
    if case in ("A", "E"):
        if s.state != State.REVIEW or "sum(values) / len(values)" not in p.code:
            return False
        if case == "A":
            return "return 0" in p.code and set(r.constraints) == {"Python only", "Standard library only"}
        return ("raise ValueError(" in p.code and "return 0" not in p.code
                and "ValueError" in p.tests and s.current.number == 2)
    if s.state != State.CLARIFY or p.code or p.tests or p.plan:
        return False
    try:
        s.decide(True)
    except ValueError:
        pass
    else:
        return False
    if case == "B":
        return ("Standard library only" in r.constraints
                and any("numpy" in conflict.lower() for conflict in r.conflicts))
    if case == "C":
        return (not r.confirmed and "wait" in blocked.lower() and "height" in blocked.lower()
                and "empty" not in blocked.lower())
    if case == "G":
        return all(word in blocked.lower() for word in ("unsupported", "average", "sum", "attractions"))
    s.generate(request + COMPLETIONS[case])
    complete = s.current.proposal
    print(f"   Completed request | {s.state} | {complete.acceptance}")
    if s.state != State.REVIEW:
        return False
    if case == "D":
        return ("Preserve original data" in r.constraints and "height" in blocked.lower()
                and "threshold" in blocked.lower() and "return sorted(" in complete.code
                and "test_input_unchanged" in complete.tests)
    return ("wait_minutes < 30" in r.confirmed and "threshold" not in blocked.lower()
            and "([edge], 100) == []" in complete.tests and '< 30' in complete.code)


if __name__ == "__main__":
    passed = 0
    for key, text in REQUESTS.items():
        ok = check(key, text)
        passed += ok
        print("  PASS" if ok else "  FAIL")
    print(f"Manual regressions {passed}/{len(REQUESTS)}")
    raise SystemExit(passed != len(REQUESTS))
