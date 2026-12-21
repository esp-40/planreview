"""All candidate implementations are text. Only the AST reviewer sees them."""
from textwrap import indent

import pytest

from planreview.demo import generate
from planreview.records import EXAMPLE
from planreview.validation import review

REQUEST = "Return a sorted copy. Do not modify the original data."


def inspect_body(body):
    p = generate("Sum a list. Return 0 if empty.").model_copy(update={
        "code": "def collect(rows):\n" + indent(body, "    "),
        "tests": "from solution import collect\ndef test_empty():\n    assert collect([]) == []",
    })
    return [f.message for f in review(REQUEST, p) if f.level == "block"]


@pytest.mark.parametrize("body", [
    "out = []\nfor item in rows:\n    out.append(item)\nreturn sorted(out)",
    "out = [x for x in rows]\nout.sort()\nreturn out",
    "return sorted(rows)",
    "out: list = []\nout.append(1)\nreturn out",
], ids=["local-append", "local-sort", "sorted-copy", "annotated-list"])
def test_independent_collection(body):
    assert not inspect_body(body)


@pytest.mark.parametrize("body", [
    "rows.append(1)",
    "rows.sort()",
    "alias = rows\nalias.reverse()",
    "for row in rows:\n    row.update({'x': 2})",
    "rows[0]['limits']['height'] = 2",
    "out = []\nout = rows\nout.append(1)",
    "out = rows if rows else []\nout.append(1)",
    "out = []\nif rows:\n    out = rows\nout.sort()",
    "out = []\nfor out in rows:\n    out.append(1)",
    "out = []\nout.append(rows[0])\nout[0].clear()",
    "out = []\nfor item in rows:\n    out.append(item)\n    out = rows",
    "alias = rows.append\nalias(1)",
    "rows += [1]",
    "rows[0].setdefault('location', {})",
    "out = []\nfor row in rows:\n    row['limits'].pop('height')",
    "rows = []\nrows.append(1)",
    "out = make_list(rows)\nout.sort()",
    "out = []\nfor row in rows:\n    (out := rows).append(row)",
], ids=["input-append","input-sort","alias","loop-row","nested-dict","rebind","conditional",
        "branch-rebind","loop-rebind","shallow","next-iteration","method-alias","augmented",
        "setdefault","nested-method","parameter","unknown-source","walrus"])
def test_preservation_block(body):
    assert any("mutation" in msg.lower() for msg in inspect_body(body))


@pytest.mark.parametrize("ending", [
    "return sorted(selected, key=lambda row: row['wait_minutes'])",
    "selected.sort(key=lambda row: row['wait_minutes'])\nreturn selected",
])
def test_filter_accumulator(ending):
    proposal = generate(EXAMPLE)
    code = """def eligible_attractions(attractions, guest_height):
    selected = []
    for row in attractions:
        if row['is_open'] and guest_height >= row['min_height'] and row['wait_minutes'] < 45:
            selected.append(row)
""" + indent(ending, "    ")
    p = proposal.model_copy(update={"code":code})
    assert not [f for f in review(EXAMPLE, p) if f.level == "block"]
