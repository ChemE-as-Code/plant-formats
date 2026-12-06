"""Findings: the one result format every validator writes.

``file:line: level rule [ids]: message -- hint``. A finding's ``key`` is stable across edits
that move lines (it hashes the rule, the file and the data path, not the line), so an accepted
finding (a Plant as Code deviation) can name it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Literal

Level = Literal["error", "warning", "info"]
Path = tuple[object, ...]


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    level: Level
    rule: str
    message: str
    hint: str = ""
    ids: tuple[str, ...] = ()
    path: Path = field(default=(), compare=False)

    @property
    def key(self) -> str:
        raw = "|".join([self.rule, self.file, "/".join(map(str, self.path))])
        return hashlib.sha256(raw.encode()).hexdigest()[:12]

    def __str__(self) -> str:
        ids = f" [{', '.join(self.ids)}]" if self.ids else ""
        hint = f" -- {self.hint}" if self.hint else ""
        return f"{self.file}:{self.line}: {self.level} {self.rule}{ids}: {self.message}{hint}"
