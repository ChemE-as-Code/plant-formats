"""``pac/deviations/0.4``: accepted findings, and applying them to a validator's findings.

A deviation is an accepted finding with a reason (ADR 0001): an entry names a finding by its rule
and its target (an object id or tag the finding names, or its data path), optionally the file,
or by the finding's stable key; says why it is accepted (``reason``, ``reason_kind``) and who
accepted it. Only ``accepted`` entries change anything: their findings are reported as ``info``
with the reason, so they no longer fail a gate or ``--strict``. ``proposed`` and ``rejected``
entries are a record only. ``deferred`` lists known defects put off: they stay findings.

Plant as Code's ``deviations`` (0.1 to 0.3) is continued; 0.4 adds ``id``, ``file`` and ``key``
and reads 0.3 files. Findings that mean the file could not be read as its format (YAML syntax,
schema header, unknown or missing fields, invalid values) cannot be accepted.

``apply_deviations`` is the hook: a validator runs it on its findings with the plant's
deviations document.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path as FsPath
from typing import Literal

from pydantic import Field, model_validator

from .core import Id, Strict, meta
from .documents import Document
from .findings import Finding
from .yamlio import Path, line_of

#: Rules that say a file is not readable as its format; a deviation cannot accept them.
NOT_ACCEPTABLE = frozenset(
    {"pac.yaml-syntax", "pac.schema-missing", "pac.schema-unknown", "pac.field-unknown", "pac.field-missing", "pac.value-invalid"}
)


class _Names(Strict):
    """How an entry names its findings."""

    rule: str = meta(description="The finding's rule id, e.g. pac.unit-legacy or cheme.line-crossing; * and ? match any.")
    target: str | None = meta(
        default=None, description="An id or tag the finding names, or its data path (a.b.0); * and ? match any."
    )
    file: str | None = meta(default=None, description="The finding's file, relative to the plant (added in 0.4).")
    key: str | None = meta(default=None, pattern=r"^[0-9a-f]{12}$", description="The finding's stable key (added in 0.4).")
    aspect: str | None = None
    covers: int | None = meta(default=None, ge=1, description="How many findings the entry accepts; more or fewer is reported.")

    @model_validator(mode="after")
    def _named(self) -> _Names:
        if not (self.target or self.key):
            raise ValueError(f"{self.rule}: name the finding by target or key, not by its rule alone")
        return self


class Deviation(_Names):
    id: Id | None = meta(default=None, description="Added in 0.4.")
    reason: str
    status: Literal["proposed", "accepted", "rejected"]
    reason_kind: Literal["not_applicable", "other_means", "deferred"] | None = meta(
        default=None, description="Not applicable here, met by other means, or deferred to a later step."
    )
    accepted_by: str | None = meta(default=None, description="Required once accepted.")
    date: dt.date | None = meta(default=None, description="When it was accepted (added in 0.4).")
    review: str | None = meta(default=None, description="<gate>/<ServerAssignedId> of the topic that grades it.")
    approved_by: str | None = None
    scope: str | None = None

    @model_validator(mode="after")
    def _accepted(self) -> Deviation:
        if self.status == "accepted" and not self.accepted_by:
            raise ValueError(f"{self.id or self.rule}: an accepted deviation names who accepted it (accepted_by)")
        return self


class DeferredDefect(_Names):
    reason: str = meta(description="Why it is not fixed now.")
    until: str | None = meta(default=None, description="The step, round or phase that fixes it.")
    recorded_by: str | None = None
    review: str | None = meta(default=None, description="<gate>/<finding id> of the review finding that grades it.")


class Deviations(Document):
    """The plant's accepted findings (``deviations.yaml``)."""

    schema_: Literal["pac/deviations/0.4", "pac/deviations/0.3"] = Field(alias="schema")
    deviations: list[Deviation] = Field(default_factory=list)
    deferred: list[DeferredDefect] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ids(self) -> Deviations:
        ids = [d.id for d in self.deviations if d.id]
        if len(set(ids)) != len(ids):
            raise ValueError("deviations: an id appears twice")
        return self


# --- applying them -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Accepted:
    """A finding an accepted deviation covers, and the entry (its index in ``deviations``)."""

    finding: Finding
    deviation: Deviation
    index: int

    def as_info(self) -> Finding:
        """The finding as reported once accepted: ``info``, with the reason."""
        d = self.deviation
        return dataclasses.replace(
            self.finding,
            level="info",
            message=f"{self.finding.message} (accepted deviation)",
            hint=f"accepted by {d.accepted_by}: {d.reason}",
        )


@dataclass
class Applied:
    """Findings after the deviations: ``open`` still count, ``accepted`` are covered, ``deferred``
    are open but recorded as put off; ``notes`` are findings about the deviations document."""

    open: list[Finding] = field(default_factory=list)
    accepted: list[Accepted] = field(default_factory=list)
    deferred: list[tuple[Finding, DeferredDefect]] = field(default_factory=list)
    notes: list[Finding] = field(default_factory=list)

    def findings(self) -> list[Finding]:
        """What a validator reports: the open findings, the accepted ones as info, the notes."""
        return [*self.open, *(a.as_info() for a in self.accepted), *self.notes]


def _relative(file: str, root: FsPath | None) -> str:
    path = FsPath(file)
    if root is not None:
        try:
            return path.resolve().relative_to(FsPath(root).resolve()).as_posix()
        except ValueError:
            pass
    return path.as_posix()


def matches(entry: _Names, finding: Finding, root: FsPath | None = None) -> bool:
    """Whether ``entry`` names ``finding``. ``root`` is the plant directory, against which the
    entry's ``file`` and ``key`` are read (a finding's own key hashes the path as written)."""
    relative = _relative(finding.file, root)
    if entry.key is not None and entry.key not in (finding.key, dataclasses.replace(finding, file=relative).key):
        return False
    if not fnmatchcase(finding.rule, entry.rule):
        return False
    if entry.file is not None:
        wanted = entry.file.strip("/")
        if not (relative == wanted or relative.endswith("/" + wanted)):
            return False
    if entry.target is not None:
        names = [*finding.ids, ".".join(map(str, finding.path))]
        if not any(fnmatchcase(name, entry.target) for name in names if name):
            return False
    return True


def apply_deviations(
    findings: Iterable[Finding],
    deviations: Deviations,
    *,
    root: FsPath | str | None = None,
    file: str = "deviations.yaml",
    lines: dict[Path, int] | None = None,
    checked: Iterable[str] = ("pac.*",),
) -> Applied:
    """Sort ``findings`` by the plant's ``deviations``.

    A finding the first matching accepted entry names is accepted, unless its rule says the file
    could not be read (``NOT_ACCEPTABLE``: it stays open and the entry gets a
    ``pac.deviation-refused`` error). Notes on the deviations ``file`` (with its ``lines``, from
    ``yamlio.load_with_lines``): an accepted entry that names no finding
    (``pac.deviation-unused``, warning) and one whose ``covers`` differs from what it names
    (``pac.deviation-covers``, warning). Both only for entries whose rule the caller ran: the
    rule patterns in ``checked`` (by default plant-formats' own, ``pac.*``); an entry for another
    tool's rule (``cheme.*``) is that tool's to report.
    """
    root = FsPath(root) if root is not None else None
    lines = lines or {}
    applied = Applied()
    counts = [0] * len(deviations.deviations)
    refused: set[int] = set()
    for finding in findings:
        hit = next(
            (i for i, d in enumerate(deviations.deviations) if d.status == "accepted" and matches(d, finding, root)), None
        )
        if hit is not None and finding.rule in NOT_ACCEPTABLE:
            refused.add(hit)
            hit = None
        if hit is not None:
            counts[hit] += 1
            applied.accepted.append(Accepted(finding, deviations.deviations[hit], hit))
            continue
        applied.open.append(finding)
        for d in deviations.deferred:
            if matches(d, finding, root):
                applied.deferred.append((finding, d))
                break
    checked = tuple(checked)
    for i, entry in enumerate(deviations.deviations):
        if entry.status != "accepted":
            continue
        ran = any(fnmatchcase(entry.rule, pattern) or fnmatchcase(pattern, entry.rule) for pattern in checked)
        path = ("deviations", i)
        where, ids = f"deviations.{i}", (entry.id,) if entry.id else ()
        line = line_of(path, lines) if lines else 1
        if i in refused:
            applied.notes.append(Finding(file, line, "error", "pac.deviation-refused",
                                         f"{where}: {entry.rule} says the file cannot be read as its format; it cannot be accepted",
                                         "fix the file", ids, path))
        elif not ran:
            continue
        elif counts[i] == 0:
            applied.notes.append(Finding(file, line, "warning", "pac.deviation-unused", f"{where}: accepts no finding ({entry.rule} {entry.target or entry.key})",
                                         "remove the entry, or check its rule, target and file", ids, path))
        elif entry.covers is not None and counts[i] != entry.covers:
            applied.notes.append(Finding(file, line, "warning", "pac.deviation-covers",
                                         f"{where}: covers {entry.covers} finding(s) but accepts {counts[i]}",
                                         "review the new findings, then update covers", ids, path))
    return applied


def validate_with_deviations(path: str | FsPath) -> list[Finding]:
    """``validate.validate_file`` with the plant's deviations applied: for a plant (a manifest or
    its directory), every ``pac/deviations/*`` document it declares is applied to all findings.
    This is the hook ``validate_file`` (or the CLI) needs; until then, call this instead."""
    import yaml

    from .plant import Plant
    from .validate import validate_file
    from .yamlio import load_with_lines

    path = FsPath(path)
    manifest = path / "plant.yaml" if path.is_dir() else path
    findings = validate_file(manifest)
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    if not (isinstance(data, dict) and str(data.get("schema", "")).startswith("pac/plant/")):
        return findings
    try:
        plant = Plant.model_validate(data)
    except ValueError:
        return findings
    for rel in plant.documents.values():
        doc = manifest.parent / rel
        if not doc.is_file() or doc.suffix not in (".yaml", ".yml"):
            continue
        try:
            raw, lines = load_with_lines(doc.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue
        if isinstance(raw, dict) and str(raw.get("schema", "")).startswith("pac/deviations/"):
            try:
                model = Deviations.model_validate(raw)
            except ValueError:
                continue  # its own findings are already reported
            findings = apply_deviations(findings, model, root=manifest.parent, file=str(doc), lines=lines).findings()
    return findings


FORMATS = {"deviations": {"0.3": Deviations, "0.4": Deviations}}
