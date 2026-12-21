from streamlit.testing.v1 import AppTest


def test_review_cycle():
    app = AppTest.from_file("../app.py", default_timeout=10).run()

    def button(label):
        return next(b for b in app.button if b.label == label)

    app.selectbox[1].select("Guest wait times").run()
    button("Generate proposal").click().run()
    button("Approve proposal").click().run()
    assert app.get("download_button")
    app.text_area[0].set_value(app.text_area[0].value.replace("0","None")).run()
    assert not app.get("download_button")
    button("Generate revised proposal").click().run()
    button("Reject").click().run()
    assert "Rejected" in app.subheader[0].value
    button("Reset session").click().run()
    assert not app.exception and not app.text_area[0].value


def test_blocked_fixture():
    app = AppTest.from_file("../app.py").run()
    app.selectbox[1].select("Dependency violation · test fixture").run()
    next(b for b in app.button if b.label == "Generate proposal").click().run()
    assert next(b for b in app.button if b.label == "Approve proposal").disabled
    assert not app.get("download_button")


def test_filter_review():
    app = AppTest.from_file("../app.py").run()
    app.selectbox[1].select("Eligible attractions").run()
    next(b for b in app.button if b.label == "Generate proposal").click().run()
    assert not app.exception
    assert any("Warning" in h.proto.body and "Review missing keys" in h.proto.body
               for h in app.get("html"))
    assert "Ready for your review" in app.subheader[0].value
    assert app.session_state["flow"].state == "Awaiting human review"
    assert "test_boundary" in app.code[1].value
