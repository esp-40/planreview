from html import escape

import streamlit as st

from planreview import presentation as view
from planreview.demo import EXAMPLES, FIXTURE
from planreview.models import State
from planreview.provider import ProviderError
from planreview.workflow import Session

st.set_page_config(page_title="PlanReview", page_icon=":material/fact_check:", layout="wide")
st.html(view.stylesheet())
ss = st.session_state
flow = ss.setdefault("flow", Session())
demo = "Demo · Local templates"
live = "AI-assisted · OpenAI"


def changed():
    flow.edit(ss.request)
    ss.pop("provider_error", None)


def select():
    ss.request = EXAMPLES.get(ss.example, "")
    changed()


def reset():
    ss.clear()
    # Explicit widget values clear the browser's previous selection on rerun.
    ss.update(mode=demo, example="Custom request", request="")


def header():
    with st.container(key="masthead", horizontal=True, vertical_alignment="center",
                      horizontal_alignment="distribute"):
        st.html(view.ASSETS / "brand.html", width="content")
        st.button("Reset session", on_click=reset, icon=":material/refresh:")
    # A rejected blocked proposal never completed validation.
    stage = State.FAILED if flow.state == State.REJECTED and view.issues(flow.current) else flow.state
    st.html(view.workflow(stage))


def editor():
    with st.container(key="editor", border=True):
        st.html('<div id="request-start"><h2>What would you like to build?</h2></div>')
        if flow.current:
            st.caption("Edit the complete request. Follow-up instructions won’t carry over earlier details. Edits clear approval.")
        else:
            st.caption("Try a list average, a sum, or an attraction filter. Include any constraints and edge cases.")
        a, b = st.columns(2, gap="medium")
        mode = a.selectbox("Generation mode", [demo, live], key="mode", on_change=changed)
        example = b.selectbox("Load an example", ["Custom request", *EXAMPLES], key="example", on_change=select)
        fixture = example == FIXTURE and mode == demo
        if fixture:
            st.caption("Test fixture active. A NumPy import is added deliberately. Choose another example to disable it.")
        elif mode == live:
            st.caption("Generating sends your request to OpenAI and may incur charges. Use synthetic data only.")
        elif example == "Revision exercise":
            st.caption("Approve the sum, then change 0 to None in the full request and regenerate.")
        request = st.text_area("Your request", key="request", on_change=changed, height=144,
                               placeholder="Average a list of wait times. Return 0 for an empty list. Use only the Python standard library.",
                               max_chars=4000)
        with st.container(horizontal=True, vertical_alignment="center", key="generate-row"):
            label = view.generation_label(flow.current, request, bool(ss.get("provider_error")))
            generate = st.button(label,
                                 type="primary", disabled=not request.strip(), icon=":material/arrow_forward:",
                                 icon_position="right")
            st.caption(":material/shield:  For review only. Proposed code is never run here.")
        if generate:
            try:
                with st.spinner("Preparing and checking proposal…"):
                    flow.generate(request, assisted=mode == live, fixture=fixture)
            except ProviderError as exc:
                ss.provider_error = str(exc)
            else:
                ss.pop("provider_error", None)
            st.rerun()


def notice(title, detail, tone):
    mark = {"error":"!", "missing":"?", "info":"i"}[tone]
    st.html(f'<div role="status" class="notice {tone}"><b aria-hidden="true">{mark}</b>'
            f'<div><h2>{escape(title)}</h2><p>{escape(detail)}</p></div></div>')


def attribution(v):
    st.html(f'<p class="source">Version {v.number} <span>·</span> Source: {escape(view.source(v))}</p>')


def edit_link():
    st.html('<a class="edit" href="#request-start" target="_self">↑ &nbsp; Edit request</a>', width="content")


def artifacts(p):
    code, tests = st.tabs(["Python code", "Proposed unit tests"])
    code.code(p.code, language="python", wrap_lines=True)
    tests.code(p.tests, language="python", wrap_lines=True)


def attention(v):
    kind = view.status(v)
    titles = {
        "Clarification needed": ("A few more details will help us prepare your proposal.", "missing"),
        "Unsupported request": ("This request is outside the current demo scope.", "error"),
        "Conflicting requirements": ("Some instructions are incompatible. Resolve them before review.", "error"),
        "Rejected": ("This version was rejected. Export is blocked until a new version is approved.", "error"),
        "Validation failed": ("This proposal needs attention before it can be approved.", "error"),
    }
    notice(kind, *titles[kind])
    attribution(v)
    with st.container(key="attention"):
        left, right = st.columns(2, border=True)
        messages = [m.removeprefix("Unsupported request. ") for m in view.issues(v)]
        left.html("<h3>What needs attention</h3>" + view.items(messages))
        right.html("<h3>What we understood</h3>" + view.requirements(v.proposal.requirements))
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<p class="next">{escape(view.guidance(v))}</p>', width="content")
        edit_link()
    if v.proposal.code or v.proposal.tests:
        with st.expander("Inspect blocked artifacts"):
            artifacts(v.proposal)


def ready(v):
    heading, detail = {
        State.REVIEW: ("Ready for your review", "Check the requirements, code and tests before approving."),
        State.APPROVED: ("Approved", "Your reviewed files are ready to export."),
        State.REJECTED: ("Rejected", "Export is blocked. Edit the full request or generate a new version."),
    }[v.state]
    icon = {State.REVIEW: ":material/rate_review:", State.APPROVED: ":material/task_alt:",
            State.REJECTED: ":material/block:"}[v.state]
    st.subheader(f"Version {v.number} · {heading}", anchor=False, icon=icon)
    st.html(f'<p class="source">Source: {escape(view.source(v))} <span>·</span> {detail}</p>')
    p = v.proposal
    with st.container(key="proposal"):
        left, right = st.columns([5, 6], border=True)
        left.html("<h3>Your requirements</h3>" + view.requirements(p.requirements))
        with right:
            st.html("<h3>Implementation plan</h3>")
            plan, code, tests = st.tabs(["Steps", "Python code", "Proposed unit tests"])
            plan.html(view.items(p.plan, ordered=True) + '<h4>Acceptance criteria</h4>' + view.items(p.acceptance))
            code.code(p.code, language="python", wrap_lines=True)
            tests.code(p.tests, language="python", wrap_lines=True)


def checklist(v):
    labels = {"pass": ("✓", "Passed"), "block": ("×", "Blocked"), "warning": ("!", "Warning"),
              "human": ("?", "Human review"), "unsupported": ("–", "Not verified")}
    rows = []
    for level, (symbol, label) in labels.items():
        messages = list(dict.fromkeys(f.message for f in v.findings if f.level == level))
        if messages and level == "block":
            messages = ["Resolve the issues listed under “What needs attention” above."]
        for message in messages:
            rows.append(f'<li class="{level}"><strong><i aria-hidden="true">{symbol}</i>{label}</strong>'
                        f'<span>{escape(message)}</span></li>')
    st.html('<section class="checks"><h3>Validation checklist</h3><ul>' + "".join(rows) + '</ul></section>')


def results(v):
    if ss.get("provider_error"):
        notice("Proposal unavailable", ss.provider_error, "error")
        return
    if not v:
        return
    if flow.state == State.DRAFT:
        notice(f"Revising version {v.number}", "Review the full request above and generate a new version. "
               "A new review is required before export.", "info")
        return
    if view.issues(v):
        attention(v)
    else:
        ready(v)
    if flow.state == State.CLARIFY:
        return
    checklist(v)
    with st.container(horizontal=True, vertical_alignment="center", key="actions"):
        if flow.state in (State.REVIEW, State.FAILED):
            allowed = flow.state == State.REVIEW and not view.issues(v)
            st.button("Approve proposal", type="primary" if allowed else "secondary",
                      disabled=not allowed, on_click=flow.decide, args=(True,), icon=":material/check:")
            st.button("Reject", on_click=flow.decide, args=(False,), icon=":material/close:")
            if allowed:
                st.button("Revise request", on_click=changed, icon=":material/edit:")
        elif flow.state == State.APPROVED:
            st.download_button("Export approved ZIP", flow.export(), f"planreview-v{v.number}.zip",
                               "application/zip", type="primary", icon=":material/download:")
            edit_link()
        elif flow.state == State.REJECTED and not view.issues(v):
            edit_link()


def history(versions):
    st.html('<h2 class="history">Revision history</h2>')
    for index in reversed(range(len(versions))):
        v = versions[index]
        state = view.status(v)
        if v.state == State.DRAFT:
            state = f"Superseded · Previously {state.lower()}"
        with st.expander(f"•  Version {v.number} — {state}", key=f"version-{v.number}"):
            attribution(v)
            if index:
                req, code = view.changes(versions[index-1], v)
                st.markdown(f"**Changes from version {v.number-1}**")
                for title, delta in [("Requirements", req), ("Python code", code)]:
                    if delta is None:
                        st.caption(view.no_code_message(versions, index))
                    elif delta:
                        st.caption(title + " · − removed, + added")
                        st.html(view.diff_html(delta))
                    else:
                        st.caption(f"{title} unchanged.")
            with st.expander("Original request"):
                st.text(v.request)
            if v.proposal.code or v.proposal.tests:
                with st.expander("Proposal artifacts"):
                    artifacts(v.proposal)
            with st.expander("Structured review record · JSON"):
                st.code(v.model_dump_json(indent=2), language="json", wrap_lines=True)


header()
editor()
results(flow.current)
if flow.versions:
    history(flow.versions)
