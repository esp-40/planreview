import io
import zipfile

from . import demo, provider
from .intent import inspect_request
from .models import Revision, State
from .validation import clarification, review


class Session:
    def __init__(self):
        self._versions = ()
        self.draft = ""
        self._approved = None

    @property
    def versions(self):
        return self._versions

    @property
    def current(self):
        return self.versions[-1] if self.versions else None

    @property
    def state(self):
        return self.current.state if self.current else State.DRAFT

    def _transition(self, state):
        v = self.current
        updated = v.model_copy(update={"history": (*v.history, state)})
        self._versions = (*self.versions[:-1], updated)

    def edit(self, text):
        self._approved = None
        self.draft = text
        if self.current and self.state != State.DRAFT:
            self._transition(State.DRAFT)

    def generate(self, text, *, assisted=False, fixture=False, transport=None, metrics=None):
        self.edit(text)
        if assisted:
            p, model = provider.propose(text, transport, metrics=metrics)
            source = "mocked" if transport is not None else "provider"
        else:
            p = demo.generate(text, inject_dependency=fixture)
            source, model = "deterministic", "dependency fixture" if fixture else "template"
        spec = inspect_request(text)
        req = p.requirements
        if assisted and metrics is not None:
            # Only local vocabulary enters the summary. Keep model wording in the private record.
            metrics["restored_constraints"] = [rule for rule in spec.constraints if rule not in req.constraints]
        merged = tuple(dict.fromkeys((*spec.constraints, *req.constraints)))
        p = p.model_copy(update={"requirements": req.model_copy(update={"constraints": merged})})
        findings = review(text, p)
        if clarification(text, req):
            target = State.CLARIFY
        elif any(f.level == "block" for f in findings):
            target = State.FAILED
        else:
            target = State.REVIEW
        revision = Revision(number=len(self.versions)+1, request=text, source=source, model=model,
                            proposal=p, findings=findings, history=(State.GENERATED, target))
        self._versions += (revision,)

    def decide(self, approve):
        if self.state not in (State.REVIEW, State.FAILED):
            raise ValueError("No open proposal.")
        if approve:
            self._gate(State.REVIEW)
        self._transition(State.APPROVED if approve else State.REJECTED)

        if approve:
            self._approved = self.current

    def _gate(self, required):
        if required == State.APPROVED and self._approved != self.current:
            raise ValueError("Proposal changed since approval.")
        if self.state != required or self.draft != self.current.request:
            raise ValueError("Current revision is not eligible.")
        if any(f.level == "block" for f in review(self.draft, self.current.proposal)):
            raise ValueError("Resolve blocking findings first.")

    def export(self):
        self._gate(State.APPROVED)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("solution.py", self.current.proposal.code)
            archive.writestr("test_solution.py", self.current.proposal.tests)
            archive.writestr("review.json", self.current.model_dump_json(indent=2))
        return buf.getvalue()
