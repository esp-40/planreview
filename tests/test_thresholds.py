"""Check review artifacts as text only."""
import pytest

from planreview.models import State
from planreview.workflow import Session

ORIGINAL = (
    "Create a Python function that accepts a list of attractions containing names, estimated wait "
    "times, minimum height requirements, and operating status. Return attractions that are open, "
    "meet the guest's height requirements, and have a wait time of at most 45 minutes. "
    "Sort the results by shortest wait time. Use only the Python standard library and do not "
    "modify the original data."
)


@pytest.mark.parametrize("phrase,op", [
    ("wait time at most 45 minutes", "<="),
    ("wait time of at most 45 minutes", "<="),
    ("wait times of no more than 45 minutes", "<="),
    ("wait time below 45 minutes", "<"),
    ("wait time of less than 45 minutes", "<"),
    ("wait times under 45 minutes", "<"),
    ("maximum wait time of 45 minutes", "<="),
    ("wait time of 45 minutes or less", "<="),
])
def test_wait_phrasing(phrase, op):
    session = Session()
    session.generate(ORIGINAL.replace("wait time of at most 45 minutes", phrase))
    assert session.state == State.REVIEW, session.current.proposal.requirements.missing
    p = session.current.proposal
    assert f'row["wait_minutes"] {op} 45' in p.code
    edge = "[]" if op == "<" else "[edge]"
    assert f"([edge], 100) == {edge}" in p.tests


@pytest.mark.parametrize("description", [
    "wait time of 45 minutes", "wait below 0 minutes", "wait below 30 seconds",
    "wait time under 15 minutes or wait at most 45 minutes",
    "wait time of at most 45 minutes and below 30 minutes",
    "wait time below 30 minutes or 45 minutes",
    "wait time under 30 minutes. Exactly 30 minutes should be included",
    "wait time of 30 minutes or less. Exactly 30 minutes should be excluded",
    "wait time below 45 minutes or less",
    "wait time of at most 45 minutes or more",
    "wait time between 20 and 35 minutes",
    "guest height under 120 cm and 15 records",
    "list of at most 25 records and a ride duration of 10 minutes",
])
def test_unclear_wait(description):
    s = Session()
    s.generate(ORIGINAL.replace("wait time of at most 45 minutes", description))
    assert s.state == State.CLARIFY
    assert any("threshold" in f.message for f in s.current.findings)
    assert not s.current.proposal.code
    with pytest.raises(ValueError):
        s.decide(True)


def test_quantities_belong_to_their_fields():
    from planreview.records import parse_filter

    rule = parse_filter("For 50 attractions and guest height 128 cm, select a maximum wait time "
                        "of 17 minutes. The bus journey takes 20 minutes.")
    assert (rule.op, rule.limit) == ("<=", 17)


def test_partial_request_keeps_known_boundary():
    s = Session()
    s.generate("Find attractions with wait times of no more than 14 mins.")
    assert s.state == State.CLARIFY
    assert "wait_minutes <= 14" in s.current.proposal.requirements.confirmed
    assert not any("threshold" in f.message for f in s.current.findings)
