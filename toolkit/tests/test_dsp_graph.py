"""Independent path expectations, branch isolation and bound rate variants."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from audio_investigation.dsp import compare_graphs, emit, file_design, import_config, load_variant, parse_graph
from audio_investigation.dsp.cli import run


def split():
    design = file_design(48000, 2)
    config = design["config"]
    config["mixers"]["split"] = {
        "channels": {"in": 2, "out": 2},
        "mapping": [
            {"dest": 0, "sources": [{"channel": i, "gain": 0.5, "scale": "linear"} for i in (0, 1)]},
            {"dest": 1, "sources": [{"channel": 1}]},
        ],
    }
    config["filters"] = {
        "align": {"type": "Delay", "parameters": {"delay": 1}},
        "trim": {"type": "Gain", "parameters": {"gain": 0.25, "scale": "linear", "inverted": True}},
    }
    config["pipeline"] = [
        {"type": "Mixer", "name": "split"},
        {"type": "Filter", "channels": [0], "names": ["trim", "align"]},
    ]
    return design


class GraphTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_edit_preserves_opaque_branch_and_exact_source(self):
        config = split()["config"]
        config["filters"]["other"] = {"type": "Foreign", "parameters": {"mode": "delegate"}}
        config["pipeline"].append({"type": "Filter", "channels": [1], "names": ["other"]})
        source, design, output = (self.root / p for p in ("old.yml", "edit.json", "set"))
        original = (json.dumps(config, indent=4) + "\r\n").encode()
        source.write_bytes(original)
        run(["import", str(source), str(design)])
        run(["emit", str(design), str(output), "--rates", "48000", "96000", "--delay", "align", ".005"])
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(json.loads(design.read_text())["source"]["text"].encode(), original)
        for rate, frames in [(48000, 240), (96000, 480)]:
            inspected = run(["inspect", str(output), "--rate", str(rate), "--hz", "50"])
            self.assertEqual(inspected["stages"][2]["samples"], frames)
            self.assertEqual(inspected["stages"][2]["seconds"], .005)
            self.assertIn("contributions", inspected["routes"][0])
            self.assertNotIn("contributions", inspected["routes"][1])
            variant = load_variant(output, rate)
            self.assertIn("Foreign", variant.graph.unsupported[0])
            self.assertEqual(variant.config["filters"]["other"], config["filters"]["other"])
            changed = compare_graphs(parse_graph(config), variant.graph)["outputs"]
            self.assertEqual([o["channel"] for o in changed], [0])
        with self.assertRaisesRegex(ValueError, "fresh directory"):
            emit(split(), output)

    def test_noncommuting_pre_and_post_mix_trim_and_delay(self):
        config = split()["config"]
        # At 250 Hz one millisecond adds -90 degrees, inverted trim turns that to +90.
        post = parse_graph(config).transfer([250])[0]
        np.testing.assert_allclose(post, [[.125j, .125j], [0, 1]], atol=1e-12)
        config["pipeline"].reverse()
        pre = parse_graph(config).transfer([250])[0]
        np.testing.assert_allclose(pre, [[.125j, .5], [0, 1]], atol=1e-12)

    def test_imported_sample_delay_uses_the_preserved_clock_even_after_a_destination_edit(self):
        source = self.root / "source.yml"
        config = split()["config"]
        config["filters"]["align"]["parameters"] = dict(unit="samples", delay=240)
        source.write_text(json.dumps(config))
        design = import_config(source)
        design["config"]["devices"]["samplerate"] = 96000
        design["source"]["rate_hz"] = 96000
        with self.assertRaisesRegex(ValueError, "imported rate"):
            emit(design, self.root / "conflicting")
        # A previous-version design omitted the cache and still has its original text.
        del design["source"]["rate_hz"]
        emit(design, self.root / "converted")
        graph = load_variant(self.root / "converted", 96000).graph
        self.assertEqual(graph.stages[2].delay, 480)

    def test_unbound_external_kernel_wrong_rate_and_missing_emitted_dependency(self):
        design = split()
        config = design["config"]
        file = self.root / "taps.raw"
        file.write_bytes(np.array([1., -.25], "<f8").tobytes())
        config["filters"]["trim"] = {"type": "Conv", "parameters": {
            "type": "Raw", "filename": str(file), "format": "F64_LE"}}
        source = self.root / "source.yml"
        source.write_text(json.dumps(config))
        unbound = import_config(source)
        self.assertIn("kernel", parse_graph(unbound["config"]).unsupported[0])
        with self.assertRaisesRegex(ValueError, "rate mismatch"):
            import_config(source, kernels={"trim": (96000, file)})
        bound = import_config(source, kernels={"trim": (48000, file)})
        output = self.root / "safe"
        result = emit(bound, output, [48000, 96000])
        self.assertIn("declared for 48000", result["variants"]["96000"]["reason"])
        variant = load_variant(output, 48000)
        self.assertEqual(variant.graph.stages[1].numerator, (1., -.25))
        (output / "48000" / variant.record["kernels"]["trim"]["filename"]).unlink()
        with self.assertRaisesRegex(ValueError, "Unverified kernel"):
            load_variant(output, 48000)
        # Editing the destination does not resample the imported 48 kHz kernel.
        bound["config"]["devices"]["samplerate"] = 96000
        edited = emit(bound, self.root / "edited", [48000, 96000])
        self.assertIn("declared for 48000", edited["variants"]["96000"]["reason"])
        self.assertEqual(edited["variants"]["48000"]["status"], "emitted")
        replacement = dict(type="Conv", parameters=dict(type="Values", values=[1., 0., -.25]))
        bound["rate_filters"]["96000"] = dict(rate_hz=96000, filters={"trim": replacement})
        emit(bound, self.root / "revised")
        revised = load_variant(self.root / "revised", 96000)
        self.assertEqual(revised.graph.stages[1].numerator, (1., 0., -.25))
