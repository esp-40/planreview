import ast
import io
import re
import zipfile

import pytest

from planreview.demo import generate
from planreview.intent import LIB
from planreview.models import Revision, State
from planreview.records import EXAMPLE
from planreview.validation import review
from planreview.workflow import Session

SUM = "Sum a list. Return 0 if empty."


@pytest.mark.parametrize("request_text", [
    "Never return zero for an empty list. Sum a list.",
    "Do not calculate the mean of a list. Return None if empty.",
    SUM + " Send the total by email.",
])
def test_ambiguous_or_external(request_text):
    s = Session()
    s.generate(request_text)
    assert s.state == State.CLARIFY
    assert not s.current.proposal.code


def test_preserve_prohibition():
    p = generate(SUM + " Never use third party libraries.")
    assert LIB in p.requirements.constraints


def test_parameter():
    p = generate(SUM)
    alternate = p.model_copy(update={"code":re.sub(r"\bvalues\b", "numbers", p.code)})
    assert not any(f.level == "block" for f in review(SUM, alternate))
    assert any(f.level == "block" for f in review(SUM.replace("list","list named costs"), alternate))


def test_dead_return():
    p = generate(SUM)
    changed = p.model_copy(update={"code":p.code.replace("return sum", "return 42\n    return sum")})
    assert any(f.level == "block" for f in review(SUM, changed))


@pytest.mark.parametrize("phrase,operator,edge", [
    ("below",ast.Lt,"[]"), ("at most",ast.LtE,"[edge]"), ("under",ast.Lt,"[]"),
    ("<=",ast.LtE,"[edge]"),
])
def test_wait(phrase,operator,edge):
    request = EXAMPLE.replace("below",phrase)
    s = Session()
    s.generate(request)
    assert s.state == State.REVIEW
    p = s.current.proposal
    nodes = list(ast.walk(ast.parse(p.code)))
    assert any(isinstance(n, ast.Compare) and isinstance(n.ops[0],operator)
               and ast.unparse(n.comparators[0]) == "45" for n in nodes)
    assert f"([edge], 100) == {edge}" in p.tests
    assert {n.name for n in ast.parse(p.tests).body if isinstance(n, ast.FunctionDef)} >= {
        "test_empty","test_closed","test_height","test_boundary","test_sort",
        "test_missing_fields","test_input_unchanged"}
    assert {f.level for f in s.current.findings} == {"pass","warning","human","unsupported"}


@pytest.mark.parametrize("removed", ["below 45 minutes","guest","shortest wait","open","list"])
def test_missing_filter(removed):
    p = generate(EXAMPLE.replace(removed,""))
    assert p.requirements.missing and not p.code


@pytest.mark.parametrize("old,new", [
    ("< 45","<= 45"), (">=",">"), ("is_open","closed"),
    ("return sorted","attractions.sort()\n    return sorted"),
    ("return sorted","return list"),
])
def test_filter_drift(old,new):
    p = generate(EXAMPLE)
    changed = p.model_copy(update={"code":p.code.replace(old,new)})
    assert any(f.level == "block" for f in review(EXAMPLE,changed))


def test_approved_bytes():
    s = Session()
    s.generate(SUM)
    s.decide(True)
    s.generate(EXAMPLE)
    with pytest.raises(ValueError):
        s.export()
    s.decide(True)
    with zipfile.ZipFile(io.BytesIO(s.export())) as archive:
        assert Revision.model_validate_json(archive.read("review.json")) == s.current
        assert archive.read("solution.py") == s.current.proposal.code.encode()
        assert archive.read("test_solution.py") == s.current.proposal.tests.encode()
    s.generate(EXAMPLE)
    assert s.state == State.REVIEW
    with pytest.raises(ValueError):
        s.export()


def test_changed_artifact():
    s = Session()
    s.generate(SUM)
    s.decide(True)
    p = s.current.proposal
    with pytest.raises(ValueError):
        p.code = "changed"
    changed = p.model_copy(update={"code": p.code + "\n# changed"})
    s._versions = (s.current.model_copy(update={"proposal":changed}),)
    with pytest.raises(ValueError, match="changed"):
        s.export()


def test_arithmetic_mentions_attractions():
    p = generate("Average a list of waits for attractions. Return None if empty.")
    assert "sum(values) / len(values)" in p.code


def test_omitted_missing_input():
    p = generate(SUM)
    s = Session()
    s.generate("Sum a list.", assisted=True, transport=lambda *_: {
        "status":"completed", "output":[{"type":"message","content":[
            {"type":"output_text","text":p.model_dump_json()}]}]})
    assert s.state == State.CLARIFY
    with pytest.raises(ValueError):
        s.decide(True)
