from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Requirements(Record):
    confirmed: tuple[str, ...]
    constraints: tuple[str, ...]
    assumptions: tuple[str, ...]
    missing: tuple[str, ...]
    conflicts: tuple[str, ...]


class Proposal(Record):
    requirements: Requirements
    plan: tuple[str, ...]
    code: str
    tests: str
    acceptance: tuple[str, ...]


class Finding(Record):
    level: Literal["block", "human", "pass", "warning", "unsupported"]
    message: str


class State(StrEnum):
    DRAFT = "Draft"
    CLARIFY = "Clarification required"
    GENERATED = "Proposal generated"
    FAILED = "Validation failed"
    REVIEW = "Awaiting human review"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class Revision(Record):
    number: int
    request: str
    source: Literal["deterministic", "mocked", "provider"]
    model: str
    proposal: Proposal
    findings: tuple[Finding, ...]
    history: tuple[State, ...]

    @property
    def state(self):
        return self.history[-1]
