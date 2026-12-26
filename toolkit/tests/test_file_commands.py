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

from audio_investigation import RawPCM
from audio_investigation._cli import main
from audio_investigation.dsp import file_design
from audio_investigation.recording import payload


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
