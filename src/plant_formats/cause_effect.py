"""``pac/cause-effect/0.4``: the cause and effect matrix of a plant's trips and interlocks.

Rows are causes (initiators and their trip points), columns are effects (final elements and
their actions), and functions join them: a safety instrumented function, a BPCS protection layer,
an equipment or a process trip (IEC 61511's function concepts; IEC 62881's matrix of causes and
effects). Initiators and final elements refer to the plant by instrument and equipment tag.

The structure is Plant as Code's ``cause-effect`` 0.3 (formats/cause-effect.overlay.yaml, CC BY
4.0): causes, effects and functions as mappings keyed by their C&E numbers as the drawings print
them (``C-3108``, ``E-XV3117``, ``I-11``). 0.4 adds an initiator's ``tag`` and ``condition``
(beside 0.3's P&ID ``function`` id) and ``notes``; 0.4 reads 0.3 files. A function's SIL is
derived from the hazard study's ``sifs`` (``pac/hazop``), never written here.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .core import Quantity, Strict, meta, quantity
from .documents import Document
from .safety import Code, Tag, known

_IEC61511 = "IEC 61511-1 concepts"
_IEC62881 = "IEC 62881 concepts (cause and effect matrix)"

_MOON = re.compile(r"^([1-9][0-9]*)oo([1-9][0-9]*)$")


def _moon(value: str) -> str:
    match = _MOON.fullmatch(value)
    if not match or int(match[1]) > int(match[2]):
        raise ValueError(f"{value!r} is not MooN voting (M out of N, M <= N), e.g. 2oo3")
    return value


class Limit(Strict):
    """A trip point or healthy state: exactly one comparison with its value."""

    above: Quantity | None = None
    at_or_above: Quantity | None = None
    below: Quantity | None = None
    at_or_below: Quantity | None = None

    @model_validator(mode="after")
    def _one(self) -> Limit:
        given = [k for k in ("above", "at_or_above", "below", "at_or_below") if getattr(self, k) is not None]
        if len(given) != 1:
            raise ValueError(f"a limit has exactly one of above, at_or_above, below, at_or_below, not {given or 'none'}")
        return self


class Initiator(Strict):
    function: str | None = meta(default=None, description="The P&ID model's ProcessInstrumentationFunction id (pif_<number>).")
    tag: Tag | None = meta(default=None, description="The initiating instrument's tag (added in 0.4).")
    condition: str | None = meta(default=None, description="ISA-5.1 letters or words, e.g. LSLL, HH (added in 0.4).")
    trip_point: Limit | None = meta(default=None, standard=_IEC61511)
    healthy: Limit | str | None = meta(default=None, description="The healthy state, as a limit or in words.")

    @model_validator(mode="after")
    def _names(self) -> Initiator:
        if self.function is None and self.tag is None:
            raise ValueError("an initiator names its function or its tag")
        return self


class Cause(Strict):
    title: str
    initiators: list[Initiator] = Field(min_length=1)
    voting: str | None = meta(default=None, standard=_IEC61511, description="MooN, e.g. 2oo3.")
    on_detected_fault: str | None = meta(default=None, standard=_IEC61511, description="trip, alarm or MooN (degraded voting).")
    delay: quantity("time") | None = None  # type: ignore[valid-type]
    logic: str | None = None
    notes: str | None = None

    @field_validator("voting")
    @classmethod
    def _voting(cls, value: str | None) -> str | None:
        return _moon(value) if value is not None else None

    @field_validator("on_detected_fault")
    @classmethod
    def _fault(cls, value: str | None) -> str | None:
        return value if value in (None, "trip", "alarm") else _moon(value)  # type: ignore[arg-type]


class Effect(Strict):
    final_elements: list[Tag] = Field(min_length=1, description="Tags of the valves and equipment, or a package signal's number.")
    action: str = meta(description="close, open, hold (a valve); trip, stop, start, hold (equipment); a package's command.")
    dcs_operated: bool | None = None
    notes: str | None = None


class FunctionEffect(Strict):
    delayed: quantity("time") | None = None  # type: ignore[valid-type]


class Reset(Strict):
    mode: Literal["manual", "auto"]
    from_: Literal["field", "control_room", "both"] | None = Field(default=None, alias="from")


class Bypass(Strict):
    kind: Literal["none", "maintenance_bypass", "startup_override"]
    max_duration: quantity("time") | None = None  # type: ignore[valid-type]
    description: str | None = None


class Function(Strict):
    title: str
    class_: Literal["sif", "bpcs_protection_layer", "equipment", "process"] = Field(alias="class", description="What the function is.")
    causes: list[Code] = meta(min_length=1, of=["cause_effect#causes[*]"])
    effects: dict[Code, FunctionEffect | None] = meta(of=["cause_effect#effects[*]"], description="Effect key -> its delay, if any.")
    logic: str | None = None
    reset: Reset | None = meta(default=None, standard=_IEC61511)
    bypass: Bypass | None = meta(default=None, standard=_IEC61511)
    response_time: quantity("time") | None = meta(default=None, standard=_IEC61511)  # type: ignore[valid-type]
    proof_test_interval: quantity("time") | None = meta(default=None, standard=_IEC61511)  # type: ignore[valid-type]
    demand_mode: Literal["low", "high", "continuous"] | None = meta(default=None, standard=_IEC61511)
    sheet: str | None = meta(default=None, description="The P&ID sheet that shows it.")
    sil: int | None = meta(mode="derived", description="The hazard study's sifs[*].sil (pac/hazop): never written here.")
    notes: str | None = None

    @model_validator(mode="after")
    def _effects(self) -> Function:
        if not self.effects:
            raise ValueError("a function has at least one effect")
        return self


class CauseEffect(Document):
    """A plant's cause and effect matrix (``cause-effect.yaml``)."""

    schema_: Literal["pac/cause-effect/0.4", "pac/cause-effect/0.3"] = Field(alias="schema")
    description: str | None = None
    causes: dict[Code, Cause] = meta(default_factory=dict, standard=f"{_IEC62881} rows; {_IEC61511}")
    effects: dict[Code, Effect] = meta(default_factory=dict, standard=f"{_IEC62881} columns; {_IEC61511} final elements")
    functions: dict[Code, Function] = meta(default_factory=dict, standard=_IEC61511)

    @model_validator(mode="after")
    def _links(self) -> CauseEffect:
        for key, function in self.functions.items():
            known(function.causes, set(self.causes), "cause", f"functions.{key}")
            known(function.effects, set(self.effects), "effect", f"functions.{key}")
        return self


FORMATS = {"cause-effect": {"0.3": CauseEffect, "0.4": CauseEffect}}
