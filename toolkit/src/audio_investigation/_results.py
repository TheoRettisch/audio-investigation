"""Source binding and compact results for offline measurements."""

from contextlib import contextmanager
from dataclasses import dataclass
from importlib.metadata import version
import json
import operator
from platform import python_version

import numpy as np

from ._formats import AudioError
from ._selection import Selection


@contextmanager
def memory_guard(operation):
    """Cover temporary buffers and Python objects outside the pre-sized arrays."""
    try:
        yield
    except MemoryError as exc:
        raise AudioError(
            "resource_exhausted",
            f"Insufficient memory for {operation}. Reduce the selection or free memory.",
        ) from exc


def integer_setting(value, name, minimum=1):
    if not isinstance(value, (bool, np.bool_)):
        try:
            count = operator.index(value)
            if minimum is None or count >= minimum:
                return count
        except TypeError:
            pass
    if minimum is None:
        raise AudioError("invalid_analysis", f"{name} must be an integer")
    raise AudioError("invalid_analysis", f"{name} must be an integer of at least {minimum}")


def input_fields(selection):
    info = selection.metadata
    return {
        "input": selection.summary(),
        "source_duration_seconds": info.frame_count / info.rate_hz,
        "selected_duration_seconds": selection.frame_count / info.rate_hz,
    }


def method_versions(revision):
    return {
        "revision": revision,
        "toolkit_version": version("audio-investigation"),
        "python_version": python_version(),
        "numpy_version": np.__version__,
        "scipy_version": version("scipy"),
    }


def strict_json(value):
    try:
        return json.dumps(value, allow_nan=False, separators=(",", ":"))
    except (ValueError, TypeError) as exc:
        raise AudioError("analysis_failed", f"Cannot encode investigation evidence: {exc}") from exc


@dataclass(frozen=True)
class Investigation:
    """Keep only the serialized summary, ready for stdout or local detail."""

    payload: str

    @memory_guard("the investigation summary")
    def summary(self):
        """Return an independent snapshot, including after source close."""
        return json.loads(self.payload)


@memory_guard("the investigation result")
def investigation_result(
    selection: Selection, *, method, revision, settings, units, support, findings, limitations,
    output=None,
) -> Investigation:
    """Bind bounded evidence to an open selection, even for an unsupported check."""
    if not isinstance(selection, Selection):
        raise AudioError("invalid_selection", "Supply a selection from source.select()")
    selection._source._check_open()
    summary = {
        **input_fields(selection),
        "method": {"name": method, **method_versions(revision)},
        "settings": settings,
        "units": units,
        "support": support,
        "findings": findings,
        "limitations": limitations,
    }
    return Investigation(strict_json(summary)) if output is None else output.finish(summary)
