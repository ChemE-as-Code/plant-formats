"""Units: a UCUM subset with dimensions, and the pressure reference rule.

Units are written as UCUM case-sensitive codes (https://ucum.org/ucum). This module parses the
part of UCUM that plant data uses: metric prefixes, the SI base units and the derived and
customary units listed in ``ATOMS``, products (``.``), quotients (``/``), integer exponents,
parentheses and annotations (``{...}``). An expression it cannot read is refused, not guessed.

A pressure must say whether it is gauge or absolute. UCUM has no word for that, so the shared
formats use UCUM annotations: ``bar{g}`` (gauge) and ``bar{a}`` (absolute), on any pressure
unit. A pressure difference (dimension ``pressure_difference``) carries no annotation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: Dimension vectors over (length, mass, time, temperature, amount, current, luminosity).
Vector = tuple[int, int, int, int, int, int, int]
_ZERO: Vector = (0, 0, 0, 0, 0, 0, 0)


def _v(L: int = 0, M: int = 0, T: int = 0, K: int = 0, N: int = 0, I: int = 0, J: int = 0) -> Vector:  # noqa: E741
    return (L, M, T, K, N, I, J)


#: The named dimensions a format field can declare, by vector.
DIMENSIONS: dict[str, Vector] = {
    "dimensionless": _ZERO,
    "length": _v(L=1),
    "area": _v(L=2),
    "volume": _v(L=3),
    "mass": _v(M=1),
    "time": _v(T=1),
    "temperature": _v(K=1),
    "temperature_difference": _v(K=1),
    "amount": _v(N=1),
    "current": _v(I=1),
    "voltage": _v(L=2, M=1, T=-3, I=-1),
    "frequency": _v(T=-1),
    "velocity": _v(L=1, T=-1),
    "pressure": _v(L=-1, M=1, T=-2),
    "pressure_difference": _v(L=-1, M=1, T=-2),
    "energy": _v(L=2, M=1, T=-2),
    "power": _v(L=2, M=1, T=-3),
    "mass_flow": _v(M=1, T=-1),
    "molar_flow": _v(N=1, T=-1),
    "volume_flow": _v(L=3, T=-1),
    "density": _v(L=-3, M=1),
    "molar_mass": _v(M=1, N=-1),
    "concentration": _v(L=-3, N=1),
    "specific_energy": _v(L=2, T=-2),
    "molar_energy": _v(L=2, M=1, T=-2, N=-1),
    "specific_heat_capacity": _v(L=2, T=-2, K=-1),
    "heat_transfer_coefficient": _v(M=1, T=-3, K=-1),
    "thermal_conductivity": _v(L=1, M=1, T=-3, K=-1),
    "dynamic_viscosity": _v(L=-1, M=1, T=-1),
    "current_density": _v(L=-2, I=1),
}

#: Dimensions where the value's zero point matters: the unit must be an absolute temperature
#: scale, or carry a pressure reference.
PRESSURE_REFERENCES = {"g": "gauge", "a": "absolute"}


@dataclass(frozen=True)
class Atom:
    factor: float  # to the coherent SI unit
    vector: Vector
    metric: bool  # takes prefixes
    offset: float = 0.0  # only for Cel: K = Cel + 273.15


#: UCUM atoms used in plant data (UCUM codes, case-sensitive).
ATOMS: dict[str, Atom] = {
    "m": Atom(1.0, _v(L=1), True),
    "g": Atom(1e-3, _v(M=1), True),
    "s": Atom(1.0, _v(T=1), True),
    "K": Atom(1.0, _v(K=1), True),
    "mol": Atom(1.0, _v(N=1), True),
    "A": Atom(1.0, _v(I=1), True),
    "cd": Atom(1.0, _v(J=1), True),
    "Cel": Atom(1.0, _v(K=1), True, offset=273.15),
    "L": Atom(1e-3, _v(L=3), True),
    "l": Atom(1e-3, _v(L=3), True),
    "t": Atom(1e3, _v(M=1), True),
    "min": Atom(60.0, _v(T=1), False),
    "h": Atom(3600.0, _v(T=1), False),
    "d": Atom(86400.0, _v(T=1), False),
    "wk": Atom(604800.0, _v(T=1), False),
    "a": Atom(31557600.0, _v(T=1), False),  # Julian year, as UCUM defines it
    "Hz": Atom(1.0, _v(T=-1), True),
    "N": Atom(1.0, _v(L=1, M=1, T=-2), True),
    "Pa": Atom(1.0, _v(L=-1, M=1, T=-2), True),
    "bar": Atom(1e5, _v(L=-1, M=1, T=-2), True),
    "atm": Atom(101325.0, _v(L=-1, M=1, T=-2), False),
    "J": Atom(1.0, _v(L=2, M=1, T=-2), True),
    "W": Atom(1.0, _v(L=2, M=1, T=-3), True),
    "V": Atom(1.0, _v(L=2, M=1, T=-3, I=-1), True),
    "Ohm": Atom(1.0, _v(L=2, M=1, T=-3, I=-2), True),
    "C": Atom(1.0, _v(T=1, I=1), True),
    "cal": Atom(4.184, _v(L=2, M=1, T=-2), True),
    "P": Atom(0.1, _v(L=-1, M=1, T=-1), True),  # poise
    "rad": Atom(1.0, _ZERO, True),
    "deg": Atom(0.017453292519943295, _ZERO, False),
    "[pH]": Atom(1.0, _ZERO, False),  # logarithmic: a label, never converted
    "%": Atom(1e-2, _ZERO, False),
    "[ppm]": Atom(1e-6, _ZERO, False),
    "[ppb]": Atom(1e-9, _ZERO, False),
    "[psi]": Atom(6894.757293168361, _v(L=-1, M=1, T=-2), False),
    "[degF]": Atom(5 / 9, _v(K=1), False, offset=459.67 * 5 / 9),
    "[in_i]": Atom(0.0254, _v(L=1), False),
    "[ft_i]": Atom(0.3048, _v(L=1), False),
    "[lb_av]": Atom(0.45359237, _v(M=1), False),
    "[gal_us]": Atom(3.785411784e-3, _v(L=3), False),
    "[bbl_us]": Atom(0.158987294928, _v(L=3), False),
}

PREFIXES: dict[str, float] = {
    "Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6, "k": 1e3,
    "h": 1e2, "da": 1e1, "d": 1e-1, "c": 1e-2, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12,
    "f": 1e-15,
}

#: Spellings in use before the shared formats, with the UCUM code that replaces each. They are
#: read (with a warning, so files can move over) but never written.
LEGACY: dict[str, str] = {
    "barg": "bar{g}",
    "bara": "bar{a}",
    "bar(g)": "bar{g}",
    "bar(a)": "bar{a}",
    "kPa(g)": "kPa{g}",
    "kPa(a)": "kPa{a}",
    "kPag": "kPa{g}",
    "kPaa": "kPa{a}",
    "MPa(g)": "MPa{g}",
    "MPa(a)": "MPa{a}",
    "psig": "[psi]{g}",
    "psia": "[psi]{a}",
    "°C": "Cel",
    "degC": "Cel",
    "wt%": "%{mass}",
    "mol%": "%{mole}",
    "vol%": "%{volume}",
    "Nm3": "m3{normal}",
    "Nm3/h": "m3{normal}/h",
    "ppm": "[ppm]",
    "ppb": "[ppb]",
    "mPa s": "mPa.s",
    "Pa s": "Pa.s",
    "Wh": "W.h",
    "kWh": "kW.h",
    "MWh": "MW.h",
    "GWh": "GW.h",
    "ea": "{each}",
    "pH": "[pH]",
}


class UnitError(ValueError):
    """A unit expression that is not (supported) UCUM."""


@dataclass(frozen=True)
class Unit:
    code: str
    factor: float
    vector: Vector
    offset: float = 0.0
    annotations: tuple[str, ...] = ()

    @property
    def pressure_reference(self) -> str | None:
        """``gauge``, ``absolute`` or None, from a ``{g}`` or ``{a}`` annotation."""
        for note in self.annotations:
            if note in PRESSURE_REFERENCES:
                return PRESSURE_REFERENCES[note]
        return None

    def to_si(self, value: float) -> float:
        return value * self.factor + self.offset


_TOKEN = re.compile(r"\s*(\(|\)|\.|/|\{[^{}]*\}|\[[^\[\]]+\]|[A-Za-z%]+|[+-]?\d+)")


def _atom(symbol: str) -> tuple[float, Atom]:
    """``symbol`` as prefix factor and atom: a whole atom first, then a prefix and an atom."""
    if symbol in ATOMS:
        return 1.0, ATOMS[symbol]
    for prefix in sorted(PREFIXES, key=len, reverse=True):
        rest = symbol[len(prefix) :]
        if symbol.startswith(prefix) and rest in ATOMS:
            atom = ATOMS[rest]
            if not atom.metric:
                raise UnitError(f"{rest!r} takes no prefix (in {symbol!r})")
            return PREFIXES[prefix], atom
    raise UnitError(f"unknown unit {symbol!r}")


class _Parser:
    def __init__(self, code: str) -> None:
        self.code = code
        self.tokens: list[str] = []
        pos = 0
        while pos < len(code):
            match = _TOKEN.match(code, pos)
            if not match or not match.group(1):
                raise UnitError(f"cannot read {code!r} at {code[pos:]!r}")
            self.tokens.append(match.group(1))
            pos = match.end()
        self.i = 0
        self.annotations: list[str] = []
        self.offset = 0.0
        self.atoms = 0

    def peek(self) -> str | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise UnitError(f"{self.code!r} ends too early")
        self.i += 1
        return token

    def term(self) -> tuple[float, Vector]:
        if self.peek() == "/":
            self.take()
            factor, vector = self.component()
            factor, vector = 1 / factor, tuple(-x for x in vector)
        else:
            factor, vector = self.component()
        while self.peek() in (".", "/"):
            op = self.take()
            f2, v2 = self.component()
            if op == ".":
                factor, vector = factor * f2, tuple(a + b for a, b in zip(vector, v2))
            else:
                factor, vector = factor / f2, tuple(a - b for a, b in zip(vector, v2))
        return factor, vector  # type: ignore[return-value]

    def component(self) -> tuple[float, Vector]:
        token = self.take()
        if token == "(":
            factor, vector = self.term()
            if self.take() != ")":
                raise UnitError(f"unbalanced parentheses in {self.code!r}")
        elif token.startswith("{"):
            self.annotations.append(token[1:-1])
            return 1.0, _ZERO
        elif re.fullmatch(r"[+-]?\d+", token):
            factor, vector = float(token), _ZERO
            if self.peek() and re.fullmatch(r"[+-]?\d+", self.peek() or ""):
                raise UnitError(f"two numbers in a row in {self.code!r}")
            return factor, vector
        else:
            # letters may end in an exponent the tokenizer split off: m3 -> "m", "3"
            prefix_factor, atom = _atom(token)
            self.atoms += 1
            factor, vector = prefix_factor * atom.factor, atom.vector
            if atom.offset:
                self.offset = atom.offset
        if self.peek() and re.fullmatch(r"[+-]?\d+", self.peek() or ""):
            exponent = int(self.take())
            factor, vector = factor**exponent, tuple(x * exponent for x in vector)  # type: ignore[assignment]
        while self.peek() and (self.peek() or "").startswith("{"):
            self.annotations.append(self.take()[1:-1])
        return factor, vector


def parse(code: str) -> Unit:
    """``code`` as a ``Unit``; ``UnitError`` if it is not UCUM this module reads."""
    if code == "1":
        return Unit(code, 1.0, _ZERO)
    if not code or code != code.strip():
        raise UnitError(f"{code!r} is not a unit code (empty or padded)")
    if code in LEGACY:
        raise UnitError(f"{code!r} is not UCUM; write {LEGACY[code]!r}")
    if re.search(r"[\w)\]}]\s+[\w(\[{]", code):
        dotted = re.sub(r"\s+", ".", code)
        raise UnitError(f"{code!r}: write a product with '.', e.g. {dotted!r}")
    parser = _Parser(code)
    factor, vector = parser.term()
    if parser.peek() is not None:
        raise UnitError(f"cannot read {code!r} after {''.join(parser.tokens[: parser.i])!r}")
    if parser.offset and (parser.atoms != 1 or vector != _v(K=1)):
        raise UnitError(f"{code!r}: Cel and [degF] stand alone, not in a product or quotient")
    return Unit(code, factor, vector, parser.offset, tuple(parser.annotations))


def check(code: str, dimension: str) -> Unit:
    """``code`` parsed and checked against a named dimension, with the reference rules."""
    if dimension not in DIMENSIONS:
        raise UnitError(f"unknown dimension {dimension!r}")
    unit = parse(code)
    if unit.vector != DIMENSIONS[dimension]:
        raise UnitError(f"{code!r} is not a unit of {dimension.replace('_', ' ')}")
    if dimension == "pressure" and unit.pressure_reference is None:
        raise UnitError(
            f"{code!r}: say whether the pressure is gauge or absolute, e.g. {code}{{g}} or {code}{{a}}"
        )
    if dimension == "pressure_difference" and unit.pressure_reference is not None:
        raise UnitError(f"{code!r}: a pressure difference is neither gauge nor absolute")
    if dimension == "temperature_difference" and unit.offset:
        raise UnitError(f"{code!r}: write a temperature difference in K")
    return unit


def legacy_replacement(code: str) -> str | None:
    """The UCUM code that replaces a legacy spelling, or None."""
    return LEGACY.get(code)
