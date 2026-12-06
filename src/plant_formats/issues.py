"""``pac/issues/0.1`` and ``pac/holds/0.1``: a plant's document issues and its engineering holds.

An **issue** is a release of the plant's documents under a revision and a status (Plant as Code's
``project-issues``, with CFIHOS-style document statuses): issued for review (IFR) or approval
(IFA), approved for design (AFD) or construction (AFC), as built (ASB). An issue lists the holds
it accepts as still open.

A **hold** is a value or decision the design does not have yet (vendor data, a client decision,
another discipline's answer), with what is assumed meanwhile (Plant as Code's ``project-holds``,
ChemE-as-Code's engineering hold). It blocks the stage gate it names until it is lifted, and an
approval issue (AFD, AFC, ASB) while it is open, unless that issue accepts it.

The formats are renamed into the shared ``pac/`` space and start at 0.1 (the shared formats stay
0.x until both projects have migrated, ADR 0001); a ``project-issues/1.1`` or
``project-holds/1.0`` file migrates by changing its header.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import Field, model_validator

from .core import Id, Ref, Strict, meta
from .documents import Document
from .findings import Finding
from .yamlio import line_of

#: Document statuses that approve the documents: an open hold blocks them unless accepted.
APPROVAL_STATUSES = ("AFD", "AFC", "ASB")


class HoldAccepted(Strict):
    """A hold the issue goes out with, still open."""

    value: str = meta(description="The hold: its id, or its target as the holds file writes it.")
    accepted_by: str
    date: dt.date
    proposed_by: str | None = None


class Issue(Strict):
    revision: str = meta(description="e.g. A, B, 0")
    date: dt.date
    status: Literal["IFR", "IFA", "AFD", "AFC", "ASB"] = meta(standard="CFIHOS-style document status")
    description: str | None = None
    approved_by: str | None = meta(default=None, description="Required for AFD, AFC and ASB.")
    documents: list[str] = meta(default_factory=list, description="Document aliases or plant-relative paths.")
    holds_accepted: list[HoldAccepted] = Field(default_factory=list)

    @model_validator(mode="after")
    def _approved(self) -> Issue:
        if self.status in APPROVAL_STATUSES and not self.approved_by:
            raise ValueError(f"revision {self.revision}: an {self.status} issue names who approved it (approved_by)")
        return self


class Issues(Document):
    """The plant's issue register (``issues.yaml``), oldest issue first."""

    schema_: Literal["pac/issues/0.1"] = Field(alias="schema")
    issues: list[Issue] = Field(default_factory=list)

    @model_validator(mode="after")
    def _register(self) -> Issues:
        revisions = [i.revision for i in self.issues]
        if len(set(revisions)) != len(revisions):
            raise ValueError("issues: a revision appears twice")
        for before, after in zip(self.issues, self.issues[1:]):
            if after.date < before.date:
                raise ValueError(f"issues: revision {after.revision} ({after.date}) is dated before {before.revision} ({before.date}); list them oldest first")
        return self


class Hold(Strict):
    """A value or decision on hold."""

    id: Id | None = None
    target: str | Ref = meta(description="The value on hold: <file> <path>, or a reference to it.")
    reason: str = meta(description="What is awaited.")
    since: dt.date
    proposed_by: str
    assumed: str | None = meta(default=None, description="What the design assumes meanwhile.")
    gate: str | None = meta(default=None, description="The stage gate it must be lifted before.")
    source: str | None = meta(default=None, description="Where it was raised: a review topic, a decision.")
    status: Literal["open", "lifted"] = "open"
    lifted: dt.date | None = meta(default=None, description="When the answer came and the value was set.")
    lifted_by: str | None = meta(default=None, description="The decision or commit that lifts it.")

    @model_validator(mode="after")
    def _lifted(self) -> Hold:
        name = self.id or (self.target if isinstance(self.target, str) else self.target.ref)
        if self.status == "lifted":
            if not (self.lifted and self.lifted_by):
                raise ValueError(f"hold {name}: a lifted hold says when (lifted) and by what (lifted_by)")
            if self.lifted < self.since:
                raise ValueError(f"hold {name}: lifted {self.lifted} before it was raised {self.since}")
        elif self.lifted or self.lifted_by:
            raise ValueError(f"hold {name}: an open hold has no lifted or lifted_by; set status: lifted")
        return self

    def names(self) -> set[str]:
        """What an issue's ``holds_accepted.value`` may call it."""
        return {n for n in (self.id, self.target if isinstance(self.target, str) else self.target.ref) if n}


class Holds(Document):
    """The plant's engineering holds (``holds.yaml``)."""

    schema_: Literal["pac/holds/0.1"] = Field(alias="schema")
    holds: list[Hold] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ids(self) -> Holds:
        ids = [h.id for h in self.holds if h.id]
        if len(set(ids)) != len(ids):
            raise ValueError("holds: an id appears twice")
        return self


def open_holds_blocking(issues: Issues, holds: Holds) -> list[tuple[Issue, Hold]]:
    """Each approval issue (AFD, AFC, ASB) with each hold open on its date that it does not
    accept: the issue may not go out so."""
    out = []
    for issue in issues.issues:
        if issue.status not in APPROVAL_STATUSES:
            continue
        accepted = {h.value for h in issue.holds_accepted}
        for hold in holds.holds:
            raised = hold.since <= issue.date
            still_open = hold.status == "open" or (hold.lifted is not None and hold.lifted > issue.date)
            if raised and still_open and not (hold.names() & accepted):
                out.append((issue, hold))
    return out


def hold_findings(loaded: dict[str, tuple[str, object, dict[tuple[object, ...], int]]]) -> list[Finding]:
    """Across the plant: ``pac.hold-open`` for each approval issue that goes out with an open hold
    of the plant's holds documents it does not accept."""
    from .typed_ids import model_of

    models = {alias: model_of(data) for alias, (_, data, _) in loaded.items()}
    holds = [m for m in models.values() if isinstance(m, Holds)]
    findings: list[Finding] = []
    for alias, issues in models.items():
        if not isinstance(issues, Issues):
            continue
        file, _, lines = loaded[alias]
        for hold_doc in holds:
            for issue, hold in open_holds_blocking(issues, hold_doc):
                i = issues.issues.index(issue)
                path = ("issues", i)
                name = hold.id or sorted(hold.names())[0]
                findings.append(Finding(file, line_of(path, lines), "error", "pac.hold-open",
                                        f"issues.{i}: revision {issue.revision} ({issue.status}) goes out with hold {name!r} open",
                                        "lift the hold first, or list it in holds_accepted", (name,), path))
    return findings


PLANT_CHECKS = [hold_findings]


FORMATS = {"issues": {"0.1": Issues}, "holds": {"0.1": Holds}}
