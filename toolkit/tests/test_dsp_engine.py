"""Cheap refusal paths. Real compatible executions belong to evaluation/engine_check.py."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from audio_investigation.dsp import compare_engine, emit, file_design


class EngineBoundaryTests(unittest.TestCase):
    def test_missing_and_unrecognized_executables_do_not_erase_numerical_results(self):
        with tempfile.TemporaryDirectory() as folder, patch("audio_investigation.dsp.engine._invoke") as call:
            root = Path(folder)
            emit(file_design(48000, 1), root / "set")
            unknown = root / "other"
            unknown.write_bytes(b"not the verified binary")
            unknown.chmod(0o700)
            for path, state in ((root / "absent", "missing"), (unknown, "incompatible")):
                report = compare_engine(root / "set", root / state, executable=path)
                self.assertEqual(report["backend"]["status"], state)
                self.assertEqual(report["status"], "outstanding")
                self.assertTrue(report["variants"]["48000"]["numerical"]["passed"])
            call.assert_not_called()

    def test_device_endpoint_refused_before_any_file_render(self):
        with tempfile.TemporaryDirectory() as folder, patch("audio_investigation.dsp.engine._invoke") as call:
            root = Path(folder)
            design = file_design(48000, 2)
            design["config"]["devices"]["playback"] = {"type": "Alsa", "channels": 2, "device": "unused"}
            emit(design, root / "set")
            with patch("audio_investigation.dsp.engine._identify", return_value={"status": "available"}):
                result = compare_engine(root / "set", root / "test")
            self.assertEqual(result["status"], "outstanding")
            self.assertIn("Refused playback endpoint", result["variants"]["48000"]["reason"])
            call.assert_not_called()
