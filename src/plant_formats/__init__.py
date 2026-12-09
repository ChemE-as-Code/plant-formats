"""plant-formats: shared, standards-based file formats for chemical plants as code."""

from .core import Composition, Id, Origin, Provenance, Quantity, Range, Ref, Status, Uncertainty, meta, quantity
from .documents import Document, model_for
from .findings import Finding
from .validate import validate_file, validate_text

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("plant-formats")  # the installed package's, as pyproject.toml gives it
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0+unknown"

__all__ = [
    "Composition",
    "Document",
    "Finding",
    "Id",
    "Origin",
    "Provenance",
    "Quantity",
    "Range",
    "Ref",
    "Status",
    "Uncertainty",
    "meta",
    "model_for",
    "quantity",
    "validate_file",
    "validate_text",
]
