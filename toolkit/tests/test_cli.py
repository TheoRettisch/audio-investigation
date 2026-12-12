from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import soundfile as sf

from audio_investigation import AudioError, RawPCM, open_audio
from audio_investigation._cli import main


class InspectCommand(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "capture.bin"
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
        self.stderr = self.enterContext(redirect_stderr(StringIO()))

    def test_raw_selection_matches_python_summary(self):
        self.path.write_bytes(bytes(13 * 3 * 3))
        raw = RawPCM(48000, 3, "s24le", "interleaved")
        with open_audio(self.path, raw=raw) as source:
            expected = source.select(start_frame=7, stop_frame=11, channels=[2, 0]).summary()

        status = main([
            "inspect", str(self.path),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "s24le", "--raw-layout", "interleaved",
            "--start-frame", "7", "--stop-frame", "11", "--channels", "2,0",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        self.assertEqual(self.stderr.getvalue(), "")
        summary = json.loads(self.stdout.getvalue())
        selected = summary["selection"]
        self.assertEqual((selected["start_frame"], selected["stop_frame"]), (7, 11))
        self.assertEqual(selected["frame_count"], 4)
        self.assertEqual(selected["channels"], [2, 0])
        self.assertEqual(summary, expected)

    def test_invalid_channel_preserves_python_error(self):
        sf.write(self.path, [[0.0, 0.0]], 48000, format="WAV")
        with open_audio(self.path) as source:
            with self.assertRaises(AudioError) as caught:
                source.select(channels=[3])
        error = caught.exception
        self.assertEqual(error.code, "invalid_selection")

        status = main(["inspect", str(self.path), "--channels", "3"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(
            json.loads(self.stderr.getvalue()), {"code": error.code, "message": error.message}
        )

    def test_zero_raw_rate_is_forwarded_for_validation(self):
        self.path.write_bytes(bytes(4))
        status = main(["inspect", str(self.path), "--raw-rate-hz", "0"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(json.loads(self.stderr.getvalue())["code"], "invalid_raw")

    def test_malformed_channel_list_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            main(["inspect", str(self.path), "--channels", "0,,1"])
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertIn("usage:", self.stderr.getvalue())
        self.assertIn("--channels", self.stderr.getvalue())
