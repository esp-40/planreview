"""Read-only view helpers for the Streamlit workspace."""
from base64 import b64encode
from difflib import unified_diff
from html import escape
from pathlib import Path

from .models import State

ASSETS = Path(__file__).resolve().parents[1] / "assets"
GROUPS = (("confirmed", "Explicit requirements"), ("constraints", "Constraints"),
          ("assumptions", "Assumptions"))
STEPS = ("Request", "Requirements", "Validation", "Review", "Export")


def stylesheet():
    rules = []
    for name, file in [("Nunito Sans", "nunito-sans"), ("DM Sans", "dm-sans")]:
        data = b64encode((ASSETS / "fonts" / f"{file}.woff2").read_bytes()).decode()
        rules.append(f'@font-face{{font-family:"{name}";font-weight:200 900;font-display:swap;'
                     f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')
    mark = b64encode((ASSETS / "mark.svg").read_bytes()).decode()
    style = (ASSETS / "style.css").read_text().replace("MARK_SVG", mark)
    return "<style>" + "".join(rules) + style + "</style>"


def workflow(state):
    active = {State.DRAFT: 0, State.CLARIFY: 1, State.GENERATED: 2, State.FAILED: 2,
              State.REVIEW: 3, State.REJECTED: 3, State.APPROVED: 4}[state]
    items = []
    for i, name in enumerate(STEPS):
        status = "done" if i < active else "current" if i == active else "upcoming"
        current = ' aria-current="step"' if i == active else ""
        items.append(f'<li class="{status}"{current}><span>0{i+1}</span>'
                     f'<b>{name}</b></li>')
    return '<ol class="track" aria-label="Proposal progress">' + "".join(items) + "</ol>"


def source(v):
    if v.source == "mocked":
        return "Mocked provider fixture"
    if v.source == "provider":
        return f"AI-generated proposal · {v.model}"
    return "Local template" + (" · Dependency test fixture" if v.model == "dependency fixture" else "")


def issues(v):
    return list(dict.fromkeys(f.message.strip() for f in v.findings if f.level == "block"))


def status(v):
    state = next(s for s in reversed(v.history) if s != State.DRAFT)
    if state == State.CLARIFY:
        if v.proposal.requirements.conflicts or any("conflict" in m.lower() for m in issues(v)):
            return "Conflicting requirements"
        if any(m.startswith("Unsupported request") for m in issues(v)):
            return "Unsupported request"
        return "Clarification needed"
    return state.value


def guidance(v):
    messages = issues(v)
    if v.model == "dependency fixture":
        return "Choose another example to leave the test fixture, then generate a new proposal."
    if status(v) == "Unsupported request":
        return "Choose a supported example and adapt it to your feature."
    if any("NumPy is a third-party" in m for m in messages):
        return "Choose either NumPy or the Python standard library alone, then regenerate."
    if status(v) == "Conflicting requirements":
        return "Resolve the conflicting instructions in your full request, then regenerate."
    if any("list of numbers" in m for m in messages) and any("empty" in m for m in messages):
        return "Specify a numeric list and what to do when it’s empty, then try again."
    if len(messages) == 1:
        message = messages[0].lower()
        if "threshold" in message:
            return "Add one maximum wait, such as “at most 30 minutes”, then try again."
        if "empty" in message:
            return "Choose 0, None or ValueError for empty inputs, then try again."
    if v.state == State.FAILED:
        return "Request a revised proposal and check these issues again before approval."
    return "Add the missing details to your full request, then generate a revised proposal."


def items(values, ordered=False):
    tag = "ol" if ordered else "ul"
    return f'<{tag} class="points">' + "".join(f"<li>{escape(x)}</li>" for x in values) + f"</{tag}>"


def requirements(req):
    groups = []
    for field, title in GROUPS:
        values = getattr(req, field)
        if values:
            groups.append(f"<h4>{title}</h4>" + items(values))
    return "".join(groups) or '<p class="muted">No supported requirements confirmed yet.</p>'


def generation_label(current, request, retry=False):
    if retry:
        return "Try again"
    if not current:
        return "Generate proposal"
    if request != current.request:
        return "Generate revised proposal"
    if issues(current) or current.state == State.REJECTED:
        return "Try again"
    return "Regenerate proposal"


def no_code_message(versions, index):
    v = versions[index]
    reason = "This request requires clarification." if State.CLARIFY in v.history else "The proposal is blocked."
    previous = next((r for r in reversed(versions[:index]) if r.proposal.code.strip()), None)
    link = f" Previous code remains available in Version {previous.number}." if previous else ""
    return f"No code generated for this version. {reason}{link}"


def changes(old, new):
    """Line-level diffs of stored records. No state transitions or file writes."""
    def lines(v):
        req = v.proposal.requirements
        return [f"{label} · {text}" for key, label in GROUPS for text in getattr(req, key)]

    def compare(before, after):
        delta = unified_diff(before, after, n=1, lineterm="")
        return "\n".join(line for line in list(delta)[2:] if not line.startswith("@@"))

    code = None
    if new.proposal.code.strip():
        code = compare(old.proposal.code.splitlines(), new.proposal.code.splitlines())
    return compare(lines(old), lines(new)), code


def diff_html(delta):
    rows = []
    for line in delta.splitlines():
        kind = {"+": "add", "-": "remove"}.get(line[:1], "context")
        rows.append(f'<span class="{kind}">{escape(line)}</span>')
    return '<pre class="delta">' + "".join(rows) + '</pre>'
