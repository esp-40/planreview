"""Offline regression scenarios for the local demo."""
import io
import zipfile

import pytest
from streamlit.testing.v1 import AppTest

from planreview.demo import generate
from planreview.intent import LIB, PRESERVE
from planreview.models import State
from planreview.validation import review
from planreview.workflow import Session


@pytest.mark.parametrize("operation,expression", [
    ("mean", "sum(costs) / len(costs)"), ("sum", "sum(costs)")
])
def test_replace_policy(operation, expression):
    original = f"Compute the {operation} of a list named costs. Standard library only. Return zero if empty."
    revision = original.replace("Return zero", "Raise a ValueError")
    s = Session()
    s.generate(original)
    s.decide(True)
    s.edit(revision)
    with pytest.raises(ValueError):
        s.export()
    s.generate(revision)
    assert s.state == State.REVIEW
    p = s.current.proposal
    assert p.requirements.constraints == (LIB,)
    assert f"return {expression}" in p.code and "return 0" not in p.code
    assert "raise ValueError(" in p.code and "empty" in p.code
    assert "except ValueError" in p.tests and "raise AssertionError" in p.tests
    assert any("ValueError" in expectation for expectation in p.acceptance)
    with pytest.raises(ValueError):
        s.export()
    s.decide(True)
    with zipfile.ZipFile(io.BytesIO(s.export())) as archive:
        assert archive.read("solution.py").decode() == p.code


@pytest.mark.parametrize("replacement", [
    'return 0', 'raise ValueError()', 'raise ValueError(" ")', 'raise TypeError("empty input")',
])
def test_wrong_exception_blocks_review(replacement):
    request = "Average a list. Raise an exception for empty input."
    p = generate(request)
    lines = p.code.splitlines()
    lines[2] = "        " + replacement
    changed = p.model_copy(update={"code":"\n".join(lines)})
    assert any(f.level == "block" and "ValueError" in f.message for f in review(request, changed))


@pytest.mark.parametrize("policy", [
    "Return 0 when empty. Raise ValueError when empty.",
    "Return None if empty. Actually return zero.",
    "When empty return 0.5.",
    "Do not raise an error for empty input.",
    "Raise a TypeError if empty.",
    "Raise an error for negative inputs. Return zero when empty.",
])
def test_unspecified_or_unsupported_exception(policy):
    s = Session()
    s.generate("Sum a list. " + policy)
    assert s.state == State.CLARIFY
    assert not s.current.proposal.code


def test_no_invented_constraints():
    p = generate("Find the mean of a collection of numeric values. Return zero if there are no values.")
    assert p.requirements.constraints == ()
    assert any("list" in x for x in p.requirements.assumptions)
    assert "sum(values) / len(values)" in p.code


def test_dependency_conflict_then_revision():
    s = Session()
    request = "Sum a list with NumPy. I can't install third party packages. Return zero if empty."
    s.generate(request)
    assert s.state == State.CLARIFY
    assert "NumPy" in s.current.proposal.requirements.conflicts[0]
    s.generate(request.replace(" with NumPy", ""))
    assert s.state == State.REVIEW
    assert LIB in s.current.proposal.requirements.constraints


def test_preservation_applies_after_clarification():
    request = "Filter open attractions by wait time in ascending order. Keep the original input unchanged."
    s = Session()
    s.generate(request)
    assert s.state == State.CLARIFY
    assert PRESERVE in s.current.proposal.requirements.constraints
    request += " Use a list, guest height and wait times under 17 minutes."
    s.generate(request)
    assert s.state == State.REVIEW
    p = s.current.proposal
    changed = p.model_copy(update={"code":p.code.replace("return sorted", "attractions.reverse()\n    return sorted")})
    assert any(f.level == "block" and "mutation" in f.message for f in review(request, changed))


def test_full_request_revision_in_app():
    app = AppTest.from_file("../app.py", default_timeout=10).run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    app.text_area[0].set_value("Average a list. Return 0 if empty.").run()
    click("Generate proposal")
    click("Approve proposal")
    assert app.get("download_button")
    app.text_area[0].set_value("Average a list. Raise an exception if empty.").run()
    assert not app.get("download_button")
    click("Generate revised proposal")
    assert not app.get("download_button")
    assert "raise ValueError" in app.code[0].value
    click("Approve proposal")
    assert app.get("download_button")
