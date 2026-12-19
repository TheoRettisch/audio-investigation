"""Stream a named comparison envelope once, keeping only selected spectral bins."""

from collections import Counter
import hashlib
import json
from pathlib import Path

from ._formats import AudioError
from ._phase_findings import METRICS, bin_range, check_bin, check_preview
from ._record_json import _object, bound, encode
from ._results import Investigation


class _Reader:
    """Decode individual JSON objects, bounding even an unterminated record."""

    def __init__(self, stream, limit):
        self.stream = stream
        self.limit = limit
        self.decoder = json.JSONDecoder(object_pairs_hook=_object)
        self.digest = hashlib.sha256()
        self.buffer = ""
        self.pos = 0

    def _more(self):
        chunk = self.stream.read(65536)
        if not chunk:
            return False
        self.digest.update(chunk.encode())
        self.buffer = self.buffer[self.pos:] + chunk
        self.pos = 0
        bound(len(self.buffer) <= self.limit, "Oversized comparison detail value")
        return True

    def peek(self):
        while self.pos < len(self.buffer) or self._more():
            if self.buffer[self.pos] not in " \n\t\r":
                return self.buffer[self.pos]
            self.pos += 1
        return ""

    def expect(self, char):
        bound(self.peek() == char, f"Malformed comparison detail, expected {char!r}")
        self.pos += 1

    def value(self):
        bound(self.peek() in ('"', '{'), "Expected a detail key or object")
        while True:
            try:
                value, self.pos = self.decoder.raw_decode(self.buffer, self.pos)
                encode(value)
                return value
            except json.JSONDecodeError:
                if not self._more():
                    raise

    def records(self, summary):
        self.expect("{")
        keys = set()
        for i in range(2):
            if i:
                self.expect(",")
            key = self.value()
            bound(key in ("summary", "records") and key not in keys, "Invalid comparison detail envelope")
            keys.add(key)
            self.expect(":")
            if key == "summary":
                bound(_portable(self.value()) == _portable(summary), "Conflicting comparison detail summary")
            else:
                self.expect("[")
                if self.peek() != "]":
                    while True:
                        yield self.value()
                        if self.peek() != ",":
                            break
                        self.expect(",")
                self.expect("]")
        self.expect("}")
        bound(not self.peek(), "Trailing comparison detail")


def _portable(summary):
    def strip(value):
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if not (k == "path" and "sha256" in value)}
        if isinstance(value, list):
            return [strip(v) for v in value]
        return value

    return encode(strip({k: v for k, v in summary.items() if k != "details"}))


def _read(reader, summary, wanted):
    records = reader.records(summary)
    timing = summary["timing"]
    counts = Counter()
    for i in range(timing.get("window_count", 0)):
        row = next(records, None)
        bound(row and row.pop("type") == "timing_window" and row["index"] == i,
              "Missing or out-of-order timing window")
        if i < len(timing["windows"]):
            bound(encode(row) == encode(timing["windows"][i]), "Conflicting timing preview")
        bound(row["status"] in timing["status_counts"], "Unknown timing status")
        counts[row["status"]] += 1
    bound(counts == timing.get("status_counts", {}), "Wrong timing detail counts")

    matches = {}
    bases = summary["phase_coherence"].get("bases", {})
    for name in ("original", "common_rate", "aligned", "corrected"):
        basis = bases.get(name)
        if not basis or basis.get("status") == "unavailable":
            continue
        support = basis["support"]
        bins = bin_range(summary["settings"], support)
        for pair in basis["pairs"]:
            if pair["status"] == "unavailable":
                continue
            check_preview(pair, bins)
            indices = pair["source_indices"]
            counts = Counter()
            for i, k in enumerate(bins):
                row = next(records, None)
                bound(row and row.pop("type") == "phase_bin" and row.pop("basis") == name
                      and encode(row.pop("source_indices")) == encode(indices),
                      "Missing or out-of-order phase detail")
                check_bin(row, support, k)
                counts[row["status"]] += 1
                if i < len(pair["bins"]):
                    bound(encode(row) == encode(pair["bins"][i]), "Conflicting phase preview")
                key = name, tuple(indices), k
                if key in wanted:
                    bound(key not in matches, "Duplicate phase bin")
                    matches[key] = row
            bound(counts == pair["status_counts"], "Wrong phase detail counts")
    # Exhaust the iterator even after the final match to validate the embedded
    # summary, closing delimiters and trailing content before any publication.
    bound(next(records, None) is None, "Unexpected or duplicate comparison detail")
    return {key: (row, reader.digest.hexdigest()) for key, row in matches.items()}


def selected_details(entries, results, paths):
    if paths is None:
        return {}
    bound(isinstance(paths, dict), "Supply named result_details")
    selected = {}
    for name, path in paths.items():
        try:
            wanted = set()
            for entry in entries:
                if entry.get("operation") == "compare" and entry.get("result") == name:
                    selector = entry["select"]
                    if selector["metric"] in METRICS:
                        wanted.add((selector["basis"], tuple(selector["pair"]), selector["bin"]))
            bound(name in results and wanted, f"Missing result or unused result detail {name}")
            summary = results[name]
            if isinstance(summary, Investigation):
                summary = summary.summary()
            with Path(path).open(encoding="utf-8", newline="") as stream:
                reader = _Reader(stream, max(1024 * 1024, 6 * len(encode(summary))))
                selected[name] = _read(reader, summary, wanted)
        except OSError as exc:
            raise AudioError("io_error", f"Cannot read result detail {name}: {exc}") from exc
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, ArithmeticError, RecursionError) as exc:
            raise AudioError("invalid_selection", f"Malformed result detail {name}: {exc}") from exc
    return selected
