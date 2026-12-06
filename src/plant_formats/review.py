"""``pac/bcf-review/0.2`` and ``pac/review-actions/0.2``: design reviews and what answers them.

A review is a set of BCF 3.0 topics (buildingSMART's BIM Collaboration Format): one topic per
finding, with its type, status, priority, comments and, optionally, viewpoints that select the
plant objects it is about (``Components.Selection[*].AuthoringToolId``: the object's id or tag).
The review's header (``Stage``, ``CreationAuthor``, ``CreationDate``) is every topic's default.
Plant as Code's notation is kept (``pac/bcf-review/0.1``, which 0.2 also reads): the topics' own
names are BCF's; its additions (``evidence``, ``recommendation``, ``deviation``, a comment's
``disposition``) are lower case. A topic's ``Guid`` is derived from the review and the topic's
``ServerAssignedId`` (``topic_guid``), never written, so a review converts to a BCF file and back
without a table of GUIDs.

``pac/review-actions/0.2`` (Plant as Code's ``review-actions`` 0.1) groups the topics' actions
into work packages: what changes, in what order, which topics each closes; ChemE-as-Code adds an
action tracker's ``status``, ``gate`` and ``closed_by``.
"""

from __future__ import annotations

import uuid
import datetime as dt
import re
from typing import Literal

from pydantic import Field, model_validator

from .core import ID_PATTERN, Id, Strict, meta
from .documents import Document
from .findings import Finding
from .yamlio import line_of

_BCF = "BCF 3.0"

#: The values BCF leaves to a project's extensions, as Plant as Code uses them when a review
#: declares no ``Extensions``.
TOPIC_TYPES = ("Issue", "Deviation")
TOPIC_STATUSES = ("Open", "Accepted", "Accepted simplified", "Deferred", "Rejected", "Closed")

#: The namespace of derived topic GUIDs (a UUID 5 of the review and the topic's id).
GUID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/ChemE-as-Code/plant-formats/bcf-review")


def topic_guid(review: str, server_assigned_id: str) -> str:
    """A topic's BCF ``Guid``: the same for the same review (its alias or file stem) and topic."""
    return str(uuid.uuid5(GUID_NAMESPACE, f"{review}#{server_assigned_id}"))


class ExtensionsData(Strict):
    """The values a project allows (BCF 3.0 extensions.xml). A list given here replaces the
    default; a list left out leaves the field free (types and statuses: Plant as Code's)."""

    TopicTypes: list[str] | None = meta(default=None, standard=_BCF)
    TopicStatuses: list[str] | None = meta(default=None, standard=_BCF)
    Priorities: list[str] | None = meta(default=None, standard=_BCF)
    Users: list[str] | None = meta(default=None, standard=_BCF)
    Stages: list[str] | None = meta(default=None, standard=_BCF)


class Component(Strict):
    """A selected object: ``AuthoringToolId`` is the plant object's id or tag; ``IfcGuid`` an IFC
    object's GlobalId."""

    IfcGuid: str | None = meta(default=None, standard=_BCF)
    OriginatingSystem: str | None = meta(default=None, standard=_BCF)
    AuthoringToolId: str | None = meta(default=None, standard=_BCF, description="The object's id or tag.")

    @model_validator(mode="after")
    def _names_one(self) -> Component:
        if not (self.IfcGuid or self.AuthoringToolId):
            raise ValueError("a component needs an AuthoringToolId (id or tag) or an IfcGuid")
        return self


class ComponentsData(Strict):
    Selection: list[Component] = meta(default_factory=list, standard=_BCF)


class Viewpoint(Strict):
    """A view of the topic: the selected objects, and optionally a camera file and a snapshot
    (BCF's markup ViewPoint with its visualization's Components inline)."""

    Guid: str | None = meta(default=None, standard=_BCF)
    Viewpoint: str | None = meta(default=None, standard=_BCF, description="The .bcfv file, if any.")
    Snapshot: str | None = meta(default=None, standard=_BCF, description="An image file, e.g. a rendered crop of a sheet.")
    Index: int | None = meta(default=None, standard=_BCF)
    Components: ComponentsData | None = meta(default=None, standard=_BCF)


class DocumentReference(Strict):
    Url: str | None = meta(default=None, standard=_BCF, description="A link, or a path in the plant repository.")
    DocumentGuid: str | None = meta(default=None, standard=_BCF)
    Description: str | None = meta(default=None, standard=_BCF)

    @model_validator(mode="after")
    def _target(self) -> DocumentReference:
        if bool(self.Url) == bool(self.DocumentGuid):
            raise ValueError("a document reference has a Url or a DocumentGuid")
        return self


Disposition = Literal["accept", "accept-simplified", "defer", "reject"]


class Comment(Strict):
    """A comment on a topic (BCF Comment); the lead's disposition fields are Plant as Code's."""

    Author: str = meta(standard=_BCF)
    Comment: str = meta(standard=_BCF)
    Date: dt.date | None = meta(default=None, standard=_BCF)
    disposition: Disposition | None = None
    action: str | None = meta(default=None, description="What is done about it.")
    duplicates: list[str] = meta(default_factory=list, description="ServerAssignedIds of topics this one repeats.")
    closed_by: str | None = meta(default=None, description="The commit or document that closes it.")
    work_package: str | None = meta(default=None, pattern=r"^(none|later:.+)$", description="Outside a work package: none, or later:<phase>.")
    phase: str | None = None
    approved_by: str | None = None


class TopicDeviation(Strict):
    """On a deviation review's topic: the finding the topic grades."""

    rule: str
    target: str | None = None
    verdict: Literal["accept", "reject"] | None = None


class Topic(Strict):
    """One finding (BCF Topic)."""

    ServerAssignedId: str = meta(standard=_BCF, description="The finding's id, unique across the plant, e.g. <review>#<n>.")
    Guid: str | None = meta(mode="derived", standard=_BCF, description="Derived from the review and ServerAssignedId (topic_guid).")
    TopicType: str | None = meta(default=None, standard=_BCF, description="Issue | Deviation, or the project's extensions.")
    TopicStatus: str | None = meta(
        default=None, standard=_BCF, description="Open | Accepted | Accepted simplified | Deferred | Rejected | Closed, or the project's."
    )
    Title: str = meta(standard=_BCF)
    Priority: str | None = meta(default=None, standard=_BCF)
    Labels: list[Id] = meta(default_factory=list, standard=_BCF, of=["review_actions#work_packages[*]"], description="The work packages that resolve it.")
    CreationDate: dt.date | None = meta(default=None, standard=_BCF, description="Default: the review's.")
    CreationAuthor: str | None = meta(default=None, standard=_BCF, description="Default: the review's.")
    ModifiedDate: dt.date | None = meta(default=None, standard=_BCF)
    ModifiedAuthor: str | None = meta(default=None, standard=_BCF)
    DueDate: dt.date | None = meta(default=None, standard=_BCF)
    AssignedTo: str | None = meta(default=None, standard=_BCF)
    Stage: str | None = meta(default=None, standard=_BCF, description="Default: the review's.")
    Description: str | None = meta(default=None, standard=_BCF)
    DocumentReferences: list[DocumentReference] = meta(default_factory=list, standard=_BCF)
    RelatedTopics: list[str] = meta(default_factory=list, standard=_BCF, description="ServerAssignedIds of related topics.")
    ReferenceLinks: list[str] = meta(default_factory=list, standard=_BCF)
    Comments: list[Comment] = meta(default_factory=list, standard=_BCF)
    Viewpoints: list[Viewpoint] = meta(default_factory=list, standard=_BCF)
    evidence: str | None = None
    recommendation: str | None = None
    deviation: TopicDeviation | None = None

    def objects(self) -> list[str]:
        """The ids or tags of the plant objects the topic selects."""
        return [
            c.AuthoringToolId for v in self.Viewpoints if v.Components for c in v.Components.Selection if c.AuthoringToolId
        ]


class Seal(Strict):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    date: dt.date | None = None


class BcfReview(Document):
    """A review record (``review-<topic>.yaml``): its header and its topics."""

    schema_: Literal["pac/bcf-review/0.2", "pac/bcf-review/0.1"] = Field(alias="schema")
    Stage: str = meta(standard=_BCF, description="The gate the review is for.")
    CreationAuthor: str = meta(standard=_BCF, description="The reviewer: every topic's author.")
    CreationDate: dt.date | None = meta(default=None, standard=_BCF)
    kind: Literal["full", "delta", "deviations"] | None = None
    aspect: str | None = meta(default=None, description="e.g. hvac, routing, supports")
    piping_scope: Id | None = meta(default=None, of=["routing#scopes[*]"])
    follows: str | None = meta(default=None, description="A delta review: the alias of the review it follows.")
    basis: str | None = meta(default=None, description="The commit reviewed.")
    scope: list[str] = meta(default_factory=list, description="The files or directories reviewed (added in 0.2).")
    reviewer_kind: Literal["human", "agent", "self"] | None = meta(
        default=None, description="An independent person or agent, or the author's own review (added in 0.2)."
    )
    approved_by: str | None = meta(default=None, description="Who approved a self review (added in 0.2).")
    sealed: Seal | None = None
    summary: str | None = None
    Extensions: ExtensionsData | None = meta(default=None, standard="BCF 3.0 extensions.xml", description="Added in 0.2.")
    Topics: list[Topic] = meta(default_factory=list, standard=_BCF)

    @model_validator(mode="after")
    def _rules(self) -> BcfReview:
        seen: set[str] = set()
        for topic in self.Topics:
            if topic.ServerAssignedId in seen:
                raise ValueError(f"Topics: ServerAssignedId {topic.ServerAssignedId!r} appears twice")
            seen.add(topic.ServerAssignedId)
        if self.kind == "delta" and not self.follows:
            raise ValueError("a delta review names the review it follows (follows)")
        ext = self.Extensions or ExtensionsData()
        allowed = {
            "TopicType": ext.TopicTypes if ext.TopicTypes is not None else list(TOPIC_TYPES),
            "TopicStatus": ext.TopicStatuses if ext.TopicStatuses is not None else list(TOPIC_STATUSES),
            "Priority": ext.Priorities,
            "AssignedTo": ext.Users,
            "Stage": ext.Stages,
        }
        if ext.Stages is not None and self.Stage not in ext.Stages:
            raise ValueError(f"Stage {self.Stage!r} is not one of the Extensions' Stages")
        for topic in self.Topics:
            for name, values in allowed.items():
                value = getattr(topic, name)
                if value is not None and values is not None and value not in values:
                    raise ValueError(f"topic {topic.ServerAssignedId}: {name} {value!r} is not one of {', '.join(values)}")
        return self

    def guids(self, review: str) -> dict[str, str]:
        """ServerAssignedId -> derived BCF Guid, for the review named ``review``."""
        return {t.ServerAssignedId: topic_guid(review, t.ServerAssignedId) for t in self.Topics}


# --- review actions ----------------------------------------------------------------------------

ActionStatus = Literal["open", "in-progress", "for-verification", "closed"]


class WorkPackage(Strict):
    """A change that closes one or more topics (an action item of the review)."""

    id: Id
    order: int | None = meta(default=None, description="The order the packages are worked in.")
    title: str
    change: str | None = meta(default=None, description="What changes, in which files.")
    depends_on: list[Id] = meta(default_factory=list, of=["review_actions#work_packages[*]"])
    size: Literal["S", "M", "L"] | None = None
    closes: list[str] = meta(default_factory=list, description="The topics' ServerAssignedIds.")
    also_touches: list[str] = meta(default_factory=list, description="Files or topics it touches without closing them.")
    status: ActionStatus | None = meta(default=None, description="An action tracker's status (added in 0.2).")
    gate: str | None = meta(default=None, description="The stage gate it must be closed before (added in 0.2).")
    closed_by: str | None = meta(default=None, description="The commit that closes it, verified (added in 0.2).")

    @model_validator(mode="after")
    def _closed(self) -> WorkPackage:
        if self.status == "closed" and not self.closed_by:
            raise ValueError(f"work package {self.id}: a closed package names the commit that closes it (closed_by)")
        return self


class Deferred(Strict):
    phase: str | None = None
    items: str


class ReviewActions(Document):
    """The actions that answer a review (``review-actions.yaml``)."""

    schema_: Literal["pac/review-actions/0.2", "pac/review-actions/0.1"] = Field(alias="schema")
    date: dt.date | None = None
    lead: str | None = meta(default=None, description="The author of the disposition comments.")
    work_packages: list[WorkPackage] = Field(default_factory=list)
    not_in_a_package: dict[str, list[str]] = meta(
        default_factory=dict, description="Topics no package closes, by work_package value: none, later:<phase>."
    )
    deferred_to_later_phases: list[Deferred] = Field(default_factory=list)

    @model_validator(mode="after")
    def _rules(self) -> ReviewActions:
        ids = [p.id for p in self.work_packages]
        if len(set(ids)) != len(ids):
            raise ValueError("work_packages: an id appears twice")
        orders = [p.order for p in self.work_packages if p.order is not None]
        if len(set(orders)) != len(orders):
            raise ValueError("work_packages: an order appears twice")
        for key in self.not_in_a_package:
            if not (key == "none" or key.startswith("later:") and len(key) > len("later:")):
                raise ValueError(f"not_in_a_package: {key!r} is none or later:<phase>")
        closed: dict[str, str] = {}
        for package in self.work_packages:
            for dep in package.depends_on:
                if dep not in ids:
                    raise ValueError(f"work package {package.id}: depends_on names no package {dep!r}")
                if dep == package.id:
                    raise ValueError(f"work package {package.id} depends on itself")
            for topic in package.closes:
                if topic in closed:
                    raise ValueError(f"topic {topic} is closed by both {closed[topic]} and {package.id}")
                closed[topic] = package.id
        for key, topics in self.not_in_a_package.items():
            for topic in topics:
                if topic in closed:
                    raise ValueError(f"topic {topic} is in not_in_a_package.{key} and closed by {closed[topic]}")
        _no_cycle({p.id: p.depends_on for p in self.work_packages})
        return self

    def topics(self) -> set[str]:
        """Every topic this document answers."""
        return {t for p in self.work_packages for t in p.closes} | {t for ts in self.not_in_a_package.values() for t in ts}


def _no_cycle(graph: dict[str, list[str]]) -> None:
    state: dict[str, int] = {}

    def visit(node: str, trail: tuple[str, ...]) -> None:
        if state.get(node) == 2:
            return
        if state.get(node) == 1:
            raise ValueError(f"work packages depend on each other in a cycle: {' -> '.join((*trail, node))}")
        state[node] = 1
        for nxt in graph.get(node, []):
            visit(nxt, (*trail, node))
        state[node] = 2

    for node in graph:
        visit(node, ())




# --- across the plant --------------------------------------------------------------------------


def _names(node: object) -> set[str]:
    """Every ``id`` and ``ID`` value in loaded YAML."""
    found: set[str] = set()
    if isinstance(node, dict):
        found |= {node[k] for k in ("id", "ID") if isinstance(node.get(k), str)}
        for value in node.values():
            found |= _names(value)
    elif isinstance(node, list):
        for value in node:
            found |= _names(value)
    return found


def review_findings(loaded: dict[str, tuple[str, object, dict[tuple[object, ...], int]]]) -> list[Finding]:
    """Across the plant: a topic's selected object that is an id (``AuthoringToolId`` in id form,
    ``eq_k1101``) is an ``id`` or ``ID`` in one of the plant's YAML documents
    (``pac.object-unresolved``, warning); a tag (``K-1101``) is not checked, as the object may be
    in a DEXPI or IFC file. Review actions close topics of the plant's reviews
    (``pac.topic-unresolved``)."""
    from .typed_ids import model_of

    models = {alias: model_of(data) for alias, (_, data, _) in loaded.items()}
    reviews = {a: m for a, m in models.items() if isinstance(m, BcfReview)}
    names = set().union(*(_names(data) for _, data, _ in loaded.values())) if loaded else set()
    topics = {t.ServerAssignedId for m in reviews.values() for t in m.Topics}
    findings: list[Finding] = []
    for alias, review in reviews.items():
        file, _, lines = loaded[alias]
        for i, topic in enumerate(review.Topics):
            for obj in topic.objects():
                if re.fullmatch(ID_PATTERN, obj) and obj not in names:
                    path = ("Topics", i, "Viewpoints")
                    findings.append(Finding(file, line_of(path, lines), "warning", "pac.object-unresolved",
                                            f"Topics.{i}: {obj!r} is no id in the plant's YAML documents",
                                            "check the spelling, or select the object by its tag", (topic.ServerAssignedId,), path))
    for alias, actions in models.items():
        if not isinstance(actions, ReviewActions) or not reviews:
            continue
        file, _, lines = loaded[alias]
        for i, package in enumerate(actions.work_packages):
            for j, topic in enumerate(package.closes):
                if topic not in topics:
                    path = ("work_packages", i, "closes", j)
                    findings.append(Finding(file, line_of(path, lines), "error", "pac.topic-unresolved",
                                            f"work_packages.{i}.closes.{j}: no review of the plant has the topic {topic!r}",
                                            "use the topic's ServerAssignedId", (package.id,), path))
    return findings


PLANT_CHECKS = [review_findings]


FORMATS = {
    "bcf-review": {"0.1": BcfReview, "0.2": BcfReview},
    "review-actions": {"0.1": ReviewActions, "0.2": ReviewActions},
}
