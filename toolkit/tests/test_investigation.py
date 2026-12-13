import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

from audio_investigation import AudioError, RawPCM, local_output, open_audio
from audio_investigation._levels import channel_levels
from audio_investigation._results import investigation_result


class InvestigationResults(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "capture.pcm"
        self.raw = RawPCM(48000, 3, "s16le", "interleaved")
        self.data = bytes(960 * 3 * 2)
        self.path.write_bytes(self.data)

    def test_reordered_raw_snapshot_survives_close(self):
        with open_audio(self.path, raw=self.raw) as source:
            view = source.select(240, 720, [2, 0])
            evidence = dict(
                method="sample levels", revision=3, settings={}, units={"peak_fs": "linear FS"},
                support={"channels": [2, 0]}, findings=channel_levels(0, 0), limitations=[],
            )
            result = investigation_result(view, **evidence)
            evidence["findings"]["peak_fs"] = math.inf
            with self.assertRaises(AudioError) as caught:
                investigation_result(view, **evidence)
            self.assertEqual(caught.exception.code, "analysis_failed")

        summary = result.summary()
        info = summary["input"]["source"]
        self.assertEqual(info["sha256"], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(info["raw"]["rate_hz"], 48000)
        selection = summary["input"]["selection"]
        self.assertEqual(selection["channels"], [2, 0])
        self.assertEqual((selection["start_frame"], selection["stop_frame"]), (240, 720))
        self.assertEqual(summary["source_duration_seconds"], 0.02)
        self.assertEqual(summary["selected_duration_seconds"], 0.01)
        self.assertEqual(summary["method"]["revision"], 3)
        self.assertEqual(summary["units"]["peak_fs"], "linear FS")
        self.assertEqual(summary["findings"]["peak_fs"], 0)
        self.assertIsNone(summary["findings"]["peak_dbfs"])
        self.assertEqual(summary["findings"]["peak_dbfs_reason"], "zero_amplitude")
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)

    def test_streamed_records_share_the_final_snapshot(self):
        path = self.path.with_suffix(".json")
        with local_output(path) as out:
            with open_audio(self.path, raw=self.raw) as source:
                view = source.select(240, 720, [2, 0])
                record = {}
                for channel in view.channels:
                    record["source_index"] = channel
                    out.record(record)
                result = investigation_result(
                    view, method="channel inventory", revision=1, settings={}, units={},
                    support={"frames": 480}, findings={"count": 2}, limitations=[], output=out,
                )
            self.assertFalse(path.exists())

        detail = json.loads(path.read_text())
        self.assertEqual(detail["records"], [{"source_index": 2}, {"source_index": 0}])
        self.assertEqual(detail["summary"], result.summary())
        self.assertEqual(detail["summary"]["details"], str(path))
        self.assertEqual(set(path.parent.iterdir()), {path, self.path})

    def test_source_replaced_after_finish_cancels_publication(self):
        path = self.path.with_suffix(".json")
        with self.assertRaises(AudioError) as caught, local_output(path) as out:
            with open_audio(self.path, raw=self.raw) as source:
                out.finish({"input": source.select().summary()})
                replacement = self.path.with_suffix(".new")
                replacement.write_bytes(b"replacement")
                replacement.replace(self.path)
        self.assertEqual(caught.exception.code, "io_error")
        self.assertIn("Recording changed", caught.exception.message)
        self.assertEqual(set(path.parent.iterdir()), {self.path})

    def test_image_cannot_replace_a_late_destination(self):
        path = self.path.with_suffix(".png")
        with self.assertRaises(AudioError) as caught, local_output(path) as out:
            with out.image() as stream:
                stream.write(b"image bytes")
            result = out.finish({})
            self.assertEqual(result.summary()["output"], str(path))
            path.write_bytes(b"another writer")
        self.assertEqual(caught.exception.code, "invalid_analysis")
        self.assertEqual(path.read_bytes(), b"another writer")
        self.assertEqual(set(path.parent.iterdir()), {path, self.path})
