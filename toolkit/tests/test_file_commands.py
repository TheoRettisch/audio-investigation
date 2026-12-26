"""Integration boundaries unique to the installed file groups."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import soundfile as sf

from audio_investigation import AudioError, RawPCM
from audio_investigation._cli import main
from audio_investigation.acoustics import exchange, measurements, quality, timing
from audio_investigation.dsp import Limits, compare_engine, decide, emit, file_design, virtual_profile
from audio_investigation.recording import payload, window


class FileCommands(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def command(self, *args, error=None):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = main(list(map(str, args)))
        if error is None:
            self.assertEqual(status, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
            return json.loads(out.getvalue())
        self.assertEqual(status, 1)
        self.assertEqual(out.getvalue(), "")
        failure = json.loads(err.getvalue())
        self.assertEqual(failure["code"], error)
        return failure["message"]

    def test_distinct_bindings_cannot_hide_shared_raw_storage(self):
        source, alias, copy = (self.root / name for name in ("source", "alias", "copy"))
        source.write_bytes(bytes(range(64)))
        alias.hardlink_to(source)
        copy.write_bytes(source.read_bytes())
        descriptor = self.root / "coverage.json"

        def run(channel, start):
            return dict(channel=channel, frames=[0, 16], payload=str(channel),
                        payload_revision=1, file_channel=0, stored_frames=[start, start + 16])

        def raw(fmt):
            return payload(source, raw=RawPCM(48000, 1, fmt, "interleaved"))

        # Separate files can have identical words. A hard link cannot duplicate
        # the same interval, or change its interpretation even on disjoint runs.
        for fmt, start, reason in (("s16le", 0, "Reused stored frames"),
                                   ("s16be", 16, "Conflicting interpretations")):
            epoch = dict(epoch="one", rate_hz=48000, frames=[0, 16], runs=[run(0, 0), run(1, start)])
            descriptor.write_text(json.dumps(dict(
                version=1, owner="recorder", clock="native", capture_id="take", capture_revision=1,
                revision=1, channels=[0, 1], payloads={"0": raw("s16le"), "1": raw(fmt)}, epochs=[epoch])))
            args = ("coverage", "verify", descriptor, "--file", "1", source, "--file", "0")
            self.assertTrue(self.command(*args, copy)["complete"])
            self.assertIn(reason, self.command(*args, alias, error="invalid_coverage"))
            # A single-channel read must still check a supplied alias on the other channel.
            with self.assertRaisesRegex(AudioError, reason):
                with window(json.loads(descriptor.read_text()), {"0": alias, "1": source},
                            "one", [0], [0, 8]):
                    self.fail("Aliased source was exposed")

    def test_repeat_support_survives_transfer_and_quality(self):
        x = [0.] * 24 + [.25] + [0.] * 23
        # A hole between DFT bins still interrupts continuous support.
        limits = [[1000, 1200], [1300, 2000]]
        result = measurements.estimate(x, x, 48000, time_reference="input",
                                       repeat_conditions=[dict(supported_hz=limits)])
        self.assertEqual(result.table().hz.tolist(), [1000, 2000])
        def observe(transfer, **conditions):
            row = quality.observe_transfer(transfer, [[1000, 2000]], source="take", role="fit",
                                           conditions=conditions, chain_ok=True, environment_ok=True,
                                           control_ok=True)
            return row["bands"][0]

        self.assertFalse(observe(result)["continuous"])
        # Conditions can also arrive with the quality request, after estimation.
        original = measurements.estimate(x, x, 48000, time_reference="input")
        outside = observe(original, supported_hz=[[3000, 4000]])
        self.assertEqual(outside["coverage"], 0)
        self.assertIsNone(outside["level_db"])
        self.assertNotIn("phase", outside)
        with self.assertRaisesRegex(AudioError, "rate"):
            observe(original, rate_hz=44100)

    def test_marker_time_survives_repeated_wav_crops(self):
        path = self.root / "original.wav"
        sf.write(path, [0.] * 200 + [.5] + [0.] * 311, 48000)
        witness = dict(kind="markers", tap="source", endpoint="mic", clock="adc", epoch="1",
                       stable=True, reference_clock="ref", markers=[[0, 0], [100, 100.02], [500, 500.1]])
        meta = dict(time_reference="ref", time_origin_s=0, position="center", timing=witness)
        first = exchange.read_audio(path, kind="impulse", start_frame=80, metadata=meta)
        saved = exchange.write_audio(first, self.root / "crop")
        second = exchange.read_audio(saved["wav"], kind="impulse", start_frame=20,
                                     metadata=json.loads(Path(saved["metadata"]).read_text()))
        pair = timing.compare(second, second, max_lag_frames=16)["comparisons"][0]
        self.assertEqual(pair["left"]["source_frame"], 200)
        self.assertAlmostEqual(pair["left"]["observed_delay_s"] * 48000, 200 / 1.0002)

    def test_quality_validates_timing_before_publication(self):
        path, out = self.root / "request.json", self.root / "report.json"
        policy = dict(bands_hz=[[100, 500]], conditions={"timing": "shared"}, method="sweep",
                      control="dry", minimum_change_db=1, max_repeat_db=.1)
        path.write_text(json.dumps(dict(policy=policy, observations=[])))
        message = self.command("acoustics", "quality", path, "--output", out, error="invalid_acoustics")
        self.assertIn("timing", message)
        self.assertFalse(out.exists())

    def test_delayed_peak_cannot_pass_in_a_truncated_render(self):
        source, graph = self.root / "last.wav", self.root / "set"
        sf.write(source, [0.] * 127 + [.75], 48000)
        design = file_design(48000, 1)
        design["config"]["filters"] = dict(lag=dict(type="Delay", parameters=dict(delay=4, unit="samples")),
                                          hot=dict(type="Gain", parameters=dict(gain=2, scale="linear")))
        design["config"]["pipeline"] = [dict(type="Filter", names=["lag", "hot"])]
        emit(design, graph)
        args = ("dsp", "render", graph, source)
        report = self.command(*args, self.root / "full", "--rate", 48000)
        self.assertEqual(report["frames"], 132)
        self.assertEqual(report["output_peak_fs"], 1.5)
        self.assertFalse(report["passed"])
        short = self.root / "short"
        message = self.command(*args, short, "--rate", 48000, "--tail-frames", 3, error="invalid_request")
        self.assertIn("tail", message.lower())
        self.assertFalse(short.exists())

    def test_missing_engine_cannot_hide_a_demonstrated_violation(self):
        graph = self.root / "set"
        emit(file_design(48000, 1), graph)
        report = compare_engine(graph, self.root / "unavailable", limits=Limits(peak_fs=.1))
        self.assertEqual(report["status"], "outstanding")
        self.assertFalse(report["variants"]["48000"]["numerical"]["passed"])
        denied = decide(graph, "optimization", profile=virtual_profile(1), evidence={"engine": report})
        self.assertEqual(denied["status"], "blocked")
        self.assertIn("numerical", str(denied["reasons"]))
        over = decide(graph, "optimization", profile=virtual_profile(1, peak_fs=2),
                      evidence={"require_engine": True})
        self.assertEqual(over["status"], "blocked")
        self.assertIn("exceeds simultaneous bound", str(over["reasons"]))
        self.assertIn("engine evidence unavailable", str(over["reasons"]))
        evidence, profile = self.root / "evidence.json", self.root / "profile.json"
        evidence.write_text(json.dumps({"original": {"engine": report}}))
        profile.write_text(json.dumps(virtual_profile(1)))
        result = self.command("dsp", "options", profile, "--baseline", "original", "--rates", 48000,
                              "--candidate", "original", graph, "--evidence", evidence)
        self.assertEqual(result["selectable"], [])
        self.assertEqual(result["decisions"]["original"]["status"], "blocked")

    def test_target_confirmation_cannot_also_adjust_the_refinement(self):
        from audio_investigation.dsp.targets import targets

        context = dict(equipment="virtual", seat="driver")
        curve = dict(id="one", revision=1, context=context, source="fixture", confirmation="one",
                     confirmed=True, hz=[100, 200], adjustment_db=[1, 0], override_db=[1, 0])
        fit = dict(position="center", seat="driver", role="fit", model="fixture", source="response",
                   response_db=[0, 0], scatter_db=[0, 0])
        with self.assertRaisesRegex(ValueError, "reuse a target confirmation"):
            targets(curve["hz"], [fit], context=context, confirmations=[curve], refinements=[curve])

    def test_verification_needs_at_least_one_supported_frequency(self):
        graph = self.root / "set"
        emit(file_design(48000, 1), graph, [48000, 96000])
        result = self.command("dsp", "verify", graph, "--hz", 30000)
        self.assertFalse(result["passed"])
        self.assertFalse(result["variants"]["48000"]["passed"])
        self.assertTrue(result["variants"]["96000"]["passed"])
        self.assertFalse(result["comparisons"][0]["passed"])

    def test_invalid_timing_cannot_publish_an_unusable_exchange(self):
        source, metadata, output = (self.root / name for name in ("response.csv", "meta.json", "copy.tsv"))
        source.write_text("hz,magnitude_db,phase_deg\n50,-1,20\n60,-2,45\n")
        metadata.write_text(json.dumps(dict(time_reference="adc", time_origin_s=0, timing="shared")))
        message = self.command("acoustics", "exchange", "response", source, "--metadata", metadata,
                               "--layout", "tsv", "--output", output, error="invalid_acoustics")
        self.assertIn("timing", message)
        self.assertFalse(output.exists())

    def test_yaml_dependency_is_local_to_non_json_imports(self):
        source = self.root / "source.yml"
        output = self.root / "design.json"
        with patch.dict(sys.modules, yaml=None):
            source.write_text("devices:\n  samplerate: 48000\n")
            error = self.command("dsp", "import", source, output, error="unavailable_capability")
            self.assertIn("audio-investigation[dsp]", error)
            self.assertFalse(output.exists())
            source.write_text(json.dumps(file_design(44100, 2)["config"]))
            self.command("dsp", "import", source, output)
            self.assertEqual(json.loads(output.read_text())["source"]["rate_hz"], 44100)

    def test_wav_kernel_must_decode_the_full_bound_channel_before_publication(self):
        source, kernel, output = (self.root / name for name in ("graph.yml", "ir.wav", "design.json"))
        config = file_design(48000, 1)["config"]
        config["filters"]["ir"] = dict(type="Conv", parameters=dict(
            type="Wav", channel=1, filename="unused.wav"))
        config["pipeline"] = [dict(type="Filter", channels=[0], names=["ir"])]
        source.write_text(json.dumps(config))
        sf.write(kernel, [[0., .5], [1., -.25]], 48000, subtype="DOUBLE")
        intact = kernel.read_bytes()
        args = ("dsp", "import", source, output, "--kernel", "ir", 48000, kernel)
        for damaged in (b"unreadable", intact[:-1]):
            kernel.write_bytes(damaged)
            self.assertIn("kernel WAV", self.command(*args, error="invalid_request"))
            self.assertFalse(output.exists())
        kernel.write_bytes(intact)
        self.command(*args)
        taps = json.loads(output.read_text())["config"]["filters"]["ir"]["parameters"]["values"]
        self.assertEqual(taps, [.5, -.25])

    def test_operation_labels_cannot_dispatch_actions(self):
        for args in (["dsp", "apply"], ["session", "--help"]):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                with self.assertRaises(SystemExit) as result:
                    main(args)
            self.assertEqual(result.exception.code, 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("invalid choice", err.getvalue())
