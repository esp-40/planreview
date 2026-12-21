"""Exercise the structured response path with synthetic text only."""
import json

import pytest

from planreview.demo import generate
from planreview.models import State
from planreview.provider import TARGET_MODEL, ProviderError, payload_for
from planreview.workflow import Session


REQUEST = "Sum a list of scores. Return None if empty. Standard library only."


def submit(text, proposal):
    calls = []

    def respond(payload, _):
        calls.append(payload["input"])
        return {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(proposal)}]}]}

    session = Session()
    session.generate(text, assisted=True, transport=respond)
    assert calls == [text]
    assert session.current.source == "mocked"
    with pytest.raises(ValueError):
        session.export()
    return session


def blocks(session):
    return [f.message for f in session.current.findings if f.level == "block"]


@pytest.mark.parametrize("field,value,reason", [
    ("code", "", "Implementation"),
    ("code", " \n\t", "Implementation"),
    ("tests", "", "Tests"),
    ("tests", "\t\n", "Tests"),
    ("plan", [""], "plan"),
    ("plan", ["", ""], "plan"),
    ("plan", ["Handle empty input.", "  "], "plan"),
    ("acceptance", [], "acceptance criteria"),
    ("acceptance", ["\t"], "acceptance criteria"),
])
def test_incomplete_artifact(field, value, reason):
    data = generate(REQUEST).model_dump(mode="json")
    data[field] = value
    session = submit(REQUEST, data)
    assert session.state == State.FAILED
    with pytest.raises(ValueError):
        session.decide(True)
    assert any(reason in m for m in blocks(session))


def test_blank_proposal_survives_parsing_and_constraint_restoration():
    data = generate(REQUEST).model_dump(mode="json")
    data["requirements"]["constraints"] = []
    data.update(plan=[""], code="", tests="", acceptance=[])
    session = submit(REQUEST, data)
    assert session.state == State.FAILED
    saved = session.current.proposal.model_dump(mode="json")
    assert saved["requirements"]["constraints"] == ["Standard library only"]
    for field in ("plan", "code", "tests", "acceptance"):
        assert saved[field] == data[field]
    assert len(blocks(session)) == 4


@pytest.mark.parametrize("field", ["tests", "acceptance"])
def test_omitted_artifact_is_never_defaulted_to_an_empty_value(field):
    data = generate(REQUEST).model_dump(mode="json")
    del data[field]
    with pytest.raises(ProviderError, match="Invalid provider response"):
        submit(REQUEST, data)


@pytest.mark.parametrize("field", ["missing", "conflicts"])
def test_blank_issue_cannot_authorize_review_or_hide_the_reason(field):
    data = generate(REQUEST).model_dump(mode="json")
    data["requirements"][field] = ["  "]
    session = submit(REQUEST, data)
    assert session.state == State.CLARIFY
    assert blocks(session) and all(m.strip() for m in blocks(session))
    assert any("Premature" in m for m in blocks(session))


@pytest.mark.parametrize("text", [
    "Sum a list of scores.",
    "Sum a list of scores. Return None if empty. Use SciPy. Standard library only.",
])
def test_legitimate_clarification_needs_no_artifacts(text):
    data = generate(text).model_dump(mode="json")
    session = submit(text, data)
    assert session.state == State.CLARIFY
    issues = data["requirements"]["missing"] + data["requirements"]["conflicts"]
    assert issues and set(blocks(session)) == set(issues)


def test_complete_artifacts_remain_intact_and_await_human_review():
    proposal = generate(REQUEST)
    session = submit(REQUEST, proposal.model_dump(mode="json"))
    assert session.current.proposal == proposal
    assert session.state == State.REVIEW and not blocks(session)


def test_provider_instructions_cover_both_branches():
    policy = payload_for(REQUEST, TARGET_MODEL)["instructions"].lower()
    for phrase in ("empty arrays", "empty strings", "implementation plan", "complete python",
                   "unit tests", "acceptance criteria", "blank"):
        assert phrase in policy
