import pytest
from streamlit.testing.v1 import AppTest

from planreview import presentation as view
from planreview.records import EXAMPLE
from planreview.workflow import Session


def screen():
    return AppTest.from_file("../app.py", default_timeout=10).run()


def html(app):
    return "\n".join(h.proto.body for h in app.get("html") if not h.proto.body.startswith("<style"))


def click(app, name):
    next(b for b in app.button if b.label == name).click().run()
    assert not app.exception


@pytest.mark.parametrize("request_text,title,detail", [
    ("Calculate the average in Python.", "Clarification needed", "Specify a list"),
    ("Sum a list using NumPy. No third-party packages.", "Conflicting requirements", "NumPy is a third-party"),
    ("Deploy a reservation platform.", "Unsupported request", "demo supports"),
])
def test_attention(request_text, title, detail):
    app = screen()
    app.text_area[0].set_value(request_text).run()
    click(app, "Generate proposal")
    body = html(app)
    assert title in body and body.count('role="status"') == 1
    assert body.count(detail) == 1
    assert "What needs attention" in body and "What we understood" in body
    assert "Edit request" in body and 'aria-current="step"><span>02' in body
    assert not any(b.label == "Approve proposal" for b in app.button)
    assert not app.get("download_button")


def test_failed_then_rejected():
    app = screen()
    app.selectbox[1].select("Dependency violation · test fixture").run()
    click(app, "Generate proposal")
    body = html(app)
    assert "Validation failed" in body and "Blocked" in body
    assert body.count("imports numpy") == 1
    assert "Source: Local template · Dependency test fixture" in body
    click(app, "Reject")
    assert "Rejected" in html(app) and 'aria-current="step"><span>03' in html(app)
    assert not app.get("download_button")


def test_revision_diff_and_export_gate():
    app = screen()
    app.text_area[0].set_value(EXAMPLE).run()
    click(app, "Generate proposal")
    assert "Source: Local template" in html(app)
    assert "Human review" in html(app) and "Not verified" in html(app)
    click(app, "Approve proposal")
    assert 'aria-current="step"><span>05' in html(app)
    assert app.get("download_button")
    app.text_area[0].set_value(EXAMPLE.replace("below", "of at most")).run()
    assert "Revising version 1" in html(app) and not app.get("download_button")
    click(app, "Generate revised proposal")
    assert any("Superseded" in e.label and "approved" in e.label for e in app.expander)
    assert "wait_minutes &lt; 45" in html(app) and "wait_minutes &lt;= 45" in html(app)
    assert "row[&quot;wait_minutes&quot;] &lt;= 45" in html(app)
    assert any("Structured review record" in e.label for e in app.expander)
    assert not app.get("download_button")


def test_full_request_revision_diff():
    s = Session()
    s.generate("Sum a list. Return zero if empty.")
    s.decide(True)
    s.generate("Sum a list. Raise an exception if empty.")
    original = s.versions
    requirements, code = view.changes(*original)
    assert "-Explicit requirements · Return 0" in requirements
    assert "+Explicit requirements · Raise an exception" in requirements
    assert "return 0" in code and "raise ValueError" in code
    assert original == s.versions


def test_html_is_escaped():
    assert "<img" not in view.items(['<img src="example">'])
    assert "<script" not in view.diff_html("+<script>alert(1)</script>")


@pytest.mark.parametrize("kind,label", [("mocked","Mocked provider fixture"), ("provider","AI-generated proposal · simulated")])
def test_source_label(kind, label):
    s = Session()
    s.generate("Average a list. Return zero if empty.")
    example = s.current.model_copy(update={"source":kind, "model":"simulated"})
    assert view.source(example) == label


def test_reset_clears_fixture_and_revision():
    app = screen()
    app.selectbox[1].select("Dependency violation · test fixture").run()
    click(app, "Generate proposal")
    click(app, "Reset session")
    assert app.selectbox[1].value == "Custom request"
    assert app.text_area[0].value == ""
    assert app.session_state["flow"].current is None
    assert not app.expander and 'aria-current="step"><span>01' in html(app)


def test_empty_code_is_not_a_deletion():
    app = screen()
    app.text_area[0].set_value("Sum a list. Return zero if empty.").run()
    click(app, "Generate proposal")
    assert any(b.label == "Regenerate proposal" for b in app.button)
    app.text_area[0].set_value("Average a list.").run()
    click(app, "Generate revised proposal")
    before = app.session_state["flow"].versions
    assert view.changes(*before)[1] is None
    assert "No code generated for this version." in app.caption[-1].value
    assert "Version 1" in app.caption[-1].value
    assert "Calculate the average" in html(app) and "-def sum_values" not in html(app)
    click(app, "Try again")
    assert "Version 1" in app.caption[-1].value
    assert before[0] == app.session_state["flow"].versions[0]
    assert view.generation_label(None, "", retry=True) == "Try again"
