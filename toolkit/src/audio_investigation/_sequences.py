"""Adjacent native (or decoded-only) equality and declared counter checks."""

import numpy as np

from ._levels import _missing


def comparison_basis(info):
    if info.lossy:
        return "decoded_values_only"
    return "native_signed_words" if info.encoding.startswith("s") else "stored_float_bits"


def departures(words, start):
    """Include a preceding word when scanning subsequent chunks."""
    for i in np.flatnonzero(np.diff(words.astype(np.int64)) != 1).tolist():
        before, after = int(words[i]), int(words[i + 1])
        join = start + i + 1
        skip = after > before
        evidence = {
            "previous_word": before, "word": after, "expected_word": before + 1,
            "timing": "observed pair and join", "status": "forward_skip" if skip else "contradiction",
        }
        if skip:
            evidence.update(missing_first=before + 1, missing_last=after - 1,
                            missing_count=after - before - 1)
        else:
            evidence.update(_missing("missing_count", "duplicate_reset_or_wrap"))
        yield {
            "category": "counter", "start_frame": join - 1, "stop_frame": join + 1,
            "anchor_frame": join, "support_frames": [join - 1, join + 1],
            "edge_flags": [], "strength": abs(after - before - 1), "evidence": evidence,
        }


class Repeats:
    """Keep one lag buffer and at most one unfinished equality run per lag."""

    def __init__(self, view, lengths):
        self.view = view
        self.basis = comparison_basis(view.metadata)
        self.lengths = [d for d in lengths if 2 * d <= view.frame_count]
        self.history = None
        self.pending = {}
        self.constant_runs = 0

    def update(self, block, start):
        if not self.lengths:
            return
        dtype = block.dtype
        if self.basis == "stored_float_bits":
            block = block.view(f"u{block.itemsize}")
        words = block if self.history is None else np.concatenate((self.history, block))
        offset = len(words) - len(block)
        end = start + len(block)
        for d in self.lengths:
            first = max(offset, d)
            if first >= len(words):
                continue
            equal = words[first:] == words[first - d:-d]
            base = start + first - offset
            # A run can start in one read, qualify in another and end much later.
            edges = np.flatnonzero(np.diff(equal, prepend=d in self.pending, append=False))
            if d in self.pending:
                edges = np.insert(edges, 0, 0)
            for lo, hi in edges.reshape(-1, 2).tolist():
                a, witness = self.pending.pop(d, (base + lo, None))
                b = base + hi
                if b - a >= d and witness is None:
                    k = a - start + offset
                    copy = words[k:k + d]
                    witness = len(np.unique(copy)), self._at_limit(copy.view(dtype))
                if b == end and end < self.view.stop_frame:
                    self.pending[d] = a, witness
                elif witness and witness[0] == 1:
                    self.constant_runs += 1
                elif witness:
                    yield self._match(a, b, d, *witness)
        self.history = words[-max(self.lengths):].copy()

    def _at_limit(self, values):
        # Endpoints are a reason to qualify equality, never proof of clipping.
        lower, upper = -1, 1
        if self.basis == "native_signed_words":
            lower = -self.view._full_scale
            upper = self.view._full_scale - 1
        at_limit = (values <= lower) | (values >= upper)
        # The preceding copy ends immediately before this copy starts.
        return bool((at_limit[-1] and at_limit[0]) or np.any(at_limit[:-1] & at_limit[1:]))

    def _match(self, a, b, d, diversity, at_limit):
        flags = []
        if a - d == self.view.start_frame:
            flags.append("limited_left")
        if b == self.view.stop_frame:
            flags.append("limited_right")
        ambiguity = []
        if diversity <= max(2, d // 16):
            ambiguity.append("low_diversity")
        if at_limit:
            ambiguity.append("consecutive_full_scale_samples")
        if b - a >= 2 * d:
            ambiguity.append("sustained_repetition")
        return {
            "category": "repeat", "start_frame": a, "stop_frame": a + d, "anchor_frame": a,
            "support_frames": [a - d, b], "edge_flags": flags, "strength": d,
            "evidence": {
                "timing": "first adjacent witnesses", "comparison": self.basis,
                "previous_frames": [a - d, a], "repeated_frames": [a, a + d],
                "length_frames": d, "equalities": b - a, "distinct_values": diversity,
                "ambiguity": ambiguity,
            },
        }
