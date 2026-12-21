import pytest

from planreview.demo import generate
from planreview.models import State
from planreview.provider import payload_for, TARGET_MODEL
from planreview.workflow import Session


def simulated(request, proposal):
    def respond(*_):
        return {"status":"completed","output":[{"type":"message","content":[
            {"type":"output_text", "text":proposal.model_dump_json()}]}]}
    s = Session()
    s.generate(request, assisted=True, transport=respond)
    assert s.current.source == "mocked"
    return s


@pytest.mark.parametrize("request_text", [
    "Find the mean of a list of scores. Return None if empty.",
    "Sum a list of costs. Raise ValueError for an empty list.",
])
def test_routine_defaults(request_text):
    p = generate(request_text)
    r = p.requirements.model_copy(update={"assumptions":("Use values for a list of finite numbers.",)})
    assert simulated(request_text, p.model_copy(update={"requirements": r})).state == State.REVIEW


@pytest.mark.parametrize("issue", ["missing", "conflicts", "local_missing", "local_conflict"])
def test_premature_proposal(issue):
    request = "Sum a list of costs."
    if "conflict" in issue:
        request += " Return None if empty. Use NumPy. Standard library only."
    p = generate("Sum a list of costs. Return 0 if empty.")
    if not issue.startswith("local"):
        r = p.requirements.model_copy(update={issue:("Unresolved behavior.",),
                                             "assumptions":("Use zero anyway.",)})
        p = p.model_copy(update={"requirements":r})
    s = simulated(request, p)
    assert s.state == State.CLARIFY
    assert s.current.proposal.code == p.code
    with pytest.raises(ValueError):
        s.decide(True)
    with pytest.raises(ValueError):
        s.export()
    assert any(f.level == "block" and "premature" in f.message.lower() for f in s.current.findings)


@pytest.mark.parametrize("field", ["plan", "acceptance", "code", "tests"])
def test_partial_artifacts(field):
    text = "Sum a list of fees."
    p = generate(text)
    good = generate(text + " Return zero if empty.")
    s = simulated(text, p.model_copy(update={field:getattr(good, field)}))
    assert s.state == State.CLARIFY
    assert any("premature" in f.message.lower() for f in s.current.findings)


def test_no_override_of_unresolved_model_output():
    text = "Average a list. Return None if empty."
    p = generate(text)
    r = p.requirements.model_copy(update={"missing":("What name should the function have?",)})
    partial = p.model_copy(update={"requirements":r, "code":"", "tests":"", "plan":(), "acceptance":()})
    s = simulated(text, partial)
    assert s.state == State.CLARIFY and not s.current.proposal.code
    assert not any("premature" in f.message.lower() for f in s.current.findings)


def test_instruction_contract():
    # This checks prompt construction, not how a future model will respond.
    policy = payload_for("Average a list.", TARGET_MODEL)["instructions"].lower()
    for phrase in ("function name", "parameter name", "non-numeric", "never infer",
                   "no precedence", "empty strings", "empty arrays"):
        assert phrase in policy


def test_priority_claim_cannot_resolve_a_conflict():
    prompt = "Sum a list. Return None if empty. Use pandas. Standard library only."
    p = generate(prompt)
    req = p.requirements.model_copy(update={
        "assumptions": ("The library constraint takes precedence.",),
        "conflicts": (), "constraints": (),
    })
    s = simulated(prompt, p.model_copy(update={"requirements": req}))
    assert s.state == State.CLARIFY
    assert any("pandas" in f.message for f in s.current.findings)
    assert not any("premature" in f.message.lower() for f in s.current.findings)
    with pytest.raises(ValueError):
        s.decide(True)


def test_explicit_names_still_enforced():
    prompt = "Average a list named samples. Return None if empty."
    s = simulated(prompt, generate("Average a list. Return None if empty."))
    assert s.state == State.FAILED
    assert any("samples" in f.message for f in s.current.findings)
