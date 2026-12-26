"""State, reference arithmetic and actual reloaded file comparisons."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation.dsp import (
    Processor, emit, file_design, parse_graph, render, render_recording, verify,
)


def average():
    design = file_design(48000, 2, block_size=64)
    config = design["config"]
    config["mixers"]["average"] = {
        "channels": {"in": 2, "out": 2},
        "mapping": [
            {"dest": 0, "sources": [{"channel": i, "gain": 0.5, "scale": "linear"} for i in [0, 1]]},
            {"dest": 1, "mute": True, "sources": [{"channel": 1}]},
        ],
    }
    config["filters"] = {
        "lag": {"type": "Delay", "parameters": {"delay": 5}},
        "trim": {"type": "Gain", "parameters": {"gain": .5, "scale": "linear"}},
    }
    config["pipeline"] = [
        {"type": "Mixer", "name": "average"},
        {"type": "Filter", "names": ["lag", "trim"]},
    ]
    return design


class NumericalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / "candidate"

    def test_irregular_blocks_recursive_tail_and_saturation(self):
        config = file_design(48000, 1, block_size=16)["config"]
        taps = np.zeros(161)
        taps[[0, 13, 160]] = [0.75, -0.5, .25]
        config["filters"] = {
            "fir": {"type": "Conv", "parameters": {"type": "Values", "values": taps.tolist()}},
            "decay": {"type": "Biquad", "parameters": {
                "type": "Free", "b0": 1, "b1": 0, "b2": 0, "a1": -.5, "a2": 0}},
            "limit": {"type": "Limiter", "parameters": {"clip_limit": 0}},
        }
        config["pipeline"] = [{"type": "Filter", "names": ["fir", "decay", "limit"]}]
        graph = parse_graph(config)
        source = np.zeros((300, 1))
        source[[5, 6, 40], 0] = [1., 1., -.25]
        expected = np.convolve(np.convolve(source[:, 0], taps), .5 ** np.arange(300))[:300]
        self.assertGreater(expected[6], 1)
        processor = Processor(graph)
        actual = np.vstack([processor.process(b) for b in np.split(source, [6, 7, 37, 162])])
        np.testing.assert_allclose(actual[:, 0], expected.clip(-1, 1), atol=1e-10, rtol=0)
        np.testing.assert_allclose(render(graph, source), actual, atol=1e-10, rtol=0)
        with self.assertRaisesRegex(ValueError, "linear transfer"):
            graph.transfer([80])

    def test_average_isolation_and_actual_serialized_mismatch(self):
        emit(average(), self.directory, [48000, 96000])
        verified = verify(self.directory, hz=[50, 1000, 30000])
        self.assertTrue(verified["passed"])
        self.assertEqual(verified["comparisons"][0]["unsupported_hz"], [30000])
        good = {p["name"]: p for p in verified["variants"]["48000"]["probes"]}
        self.assertEqual(good["concurrent"]["intermediates"][0]["channels"][0]["peak_fs"], .125)
        self.assertEqual([x["peak_fs"] for x in good["concurrent"]["final"]["channels"]], [.0625, 0])
        self.assertEqual(good["opposing"]["final"]["channels"][0]["peak_fs"], 0)
        changed = self.directory / "96000" / "graph.yml"
        config = json.loads(changed.read_text())
        config["filters"]["lag"]["parameters"]["delay"] = 240
        config["mixers"]["average"]["mapping"][0]["sources"][1]["inverted"] = True
        changed.write_text(json.dumps(config))
        result = verify(self.directory)
        self.assertFalse(result["passed"])
        self.assertTrue(result["variants"]["48000"]["passed"])
        delay = result["comparisons"][0]["delays"][0]
        self.assertEqual(delay["difference_s"], -.0025)
        self.assertFalse(delay["within_rounding"])
        bad = {p["name"]: p for p in result["variants"]["96000"]["probes"]}
        self.assertFalse(bad["opposing"]["intermediates"][0]["passed"])
        self.assertEqual(bad["concurrent"]["final"]["channels"][0]["peak_fs"], 0)
        self.assertEqual(bad["opposing"]["final"]["channels"][0]["peak_fs"], .0625)

    def test_saved_recording_preserves_clock_and_verifies_tail(self):
        emit(average(), self.directory)
        source = np.zeros((511, 2))
        source[[0, 510]] = [[.25, .75], [-.5, 0]]
        expected = np.zeros((751, 2))
        expected[[240, 750], 0] = [.25, -.125]
        original, reference = self.root / "audio.wav", self.root / "expected.wav"
        sf.write(original, source, 48000, subtype="DOUBLE")
        sf.write(reference, expected, 48000, subtype="DOUBLE")
        output = self.root / "render"
        report = render_recording(self.directory, 48000, original, output, reference=reference,
                                  tail_frames=240)
        self.assertEqual(report["evidence"], "simulated")
        self.assertTrue(report["passed"])
        self.assertEqual(report["reference"]["channels"][0]["onset"], 240)
        np.testing.assert_array_equal(sf.read(output / "simulated.wav")[0], expected)
        np.testing.assert_array_equal(sf.read(original)[0], source)

        # Same final samples, excessive level between the sum and trim.
        hot = average()
        for item in hot["config"]["mixers"]["average"]["mapping"][0]["sources"]:
            item["gain"] = 2.
        hot["config"]["filters"]["trim"]["parameters"]["gain"] = .125
        emit(hot, self.root / "hot")
        overloaded = render_recording(self.root / "hot", 48000, original, self.root / "hot-result",
                                      reference=reference, tail_frames=240)
        self.assertTrue(overloaded["reference"]["passed"])
        self.assertEqual(overloaded["stage_peaks_fs"]["0"], [2., 0.])
        self.assertFalse(overloaded["peak_passed"])
        self.assertFalse(overloaded["passed"])
