import io
import zipfile

import pytest

from planreview.demo import EXAMPLES, FIXTURE, generate
from planreview.intent import API, DB, LIB, PYTHON, inspect_request
from planreview.models import State
from planreview.validation import review
from planreview.workflow import Session

REQUEST = EXAMPLES["Guest wait times"]


def test_extract():
    p = generate(REQUEST)
    assert p.requirements.constraints == (PYTHON, LIB, API, DB)
    assert "average" in p.requirements.confirmed[0]
    assert p.requirements.assumptions and not p.requirements.missing


@pytest.mark.parametrize("text", ["Average a list of numbers.", "Calculate an average.", "Build a calendar.", "", "Weighted average of a list. Return 0 if empty."])
def test_clarify(text):
    s = Session()
    s.generate(text)
    assert s.state == State.CLARIFY
    assert not s.current.proposal.code
    with pytest.raises(ValueError):
        s.export()


@pytest.mark.parametrize("extra", ["Use pandas", "Call an external API", "Use SQLite", "Use JavaScript", "Return None for empty input"])
def test_conflicts(extra):
    assert inspect_request(REQUEST + " " + extra).conflicts


@pytest.mark.parametrize("field,value,reason", [
    ("code","def (","parsed"), ("tests","", "test_"), ("plan",(), "steps"),
    ("acceptance",(), "criteria"), ("code","from pandas import Series", "non-standard"),
    ("tests","import requests","prohibited"), ("code","import sqlite3 as sql", "prohibited"),
    ("code","import urllib.request","prohibited"), ("tests","exec('x')","operation"),
    ("code","def calc(x): return x", "Preserve input"),
    ("code","def calc(values): return sum(values)", "average"),
])
def test_static(field, value, reason):
    p = generate(REQUEST).model_copy(update={field:value})
    assert any(f.level == "block" and reason in f.message for f in review(REQUEST, p))


def test_approval():
    s = Session()
    with pytest.raises(ValueError):
        s.export()
    s.generate(REQUEST)
    assert s.state == State.REVIEW
    with pytest.raises(ValueError):
        s.export()
    s.decide(True)
    with zipfile.ZipFile(io.BytesIO(s.export())) as z:
        assert set(z.namelist()) == {"solution.py","test_solution.py","review.json"}
        assert b"Approved" in z.read("review.json")
    s.edit(REQUEST + " ")
    assert s.state == State.DRAFT
    with pytest.raises(ValueError):
        s.export()
    s.generate(REQUEST)
    assert s.state == State.REVIEW and State.APPROVED in s.versions[0].history
    s.decide(False)
    assert s.state == State.REJECTED
    with pytest.raises(ValueError):
        s.export()


def test_dependency_gate():
    s = Session()
    s.generate(EXAMPLES[FIXTURE], fixture=True)
    assert s.state == State.FAILED
    assert any("numpy" in f.message for f in s.current.findings)
    with pytest.raises(ValueError):
        s.decide(True)


def test_identifiers():
    text = "Write a function named tally to sum a list named counts. Return None for empty input."
    p = generate(text)
    assert "def tally(counts)" in p.code
    assert not any(f.level == "block" for f in review(text,p))


@pytest.mark.parametrize("extra", ["Round to two decimals.", "Ignore negative values.", "Save the result.", "Use pandas."])
def test_unsupported_modifier(extra):
    p = generate("Sum a list. Return 0 if empty. " + extra)
    assert p.requirements.missing and not p.code


def test_changed_empty_policy():
    p = generate(REQUEST)
    issues = review(REQUEST.replace("0", "None"), p)
    assert any(f.level == "block" and "None" in f.message for f in issues)
