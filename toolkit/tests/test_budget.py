import base64
from pathlib import Path
import tempfile
import unittest

import soundfile as sf

from audio_investigation import AudioError, open_audio, render
from audio_investigation.budget import MIB, Balance, Policy, Size, forecast, plan, split


class Accounting(unittest.TestCase):
    def test_exact_projected_boundaries(self):
        balance = Balance(charged=7, reserved=3, policy=Policy(20, 25))
        self.assertTrue(balance.allows(9))
        self.assertFalse(balance.allows(10))
        for purpose in ("finish", "retry"):
            self.assertTrue(balance.allows(10, purpose=purpose))
            self.assertTrue(balance.allows(15, purpose=purpose))
            self.assertFalse(balance.allows(16, purpose=purpose))
        with self.assertRaises(AudioError):
            balance.allows(11, purpose="new")
        with self.assertRaises(AudioError):
            balance.allows(-1)

    def test_actual_slow_padded_stereo_copy(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = directory / "source.wav"
        sf.write(path, [[0.1, 0.2]] * 10, 24000)
        output = directory / "copy.wav"
        with open_audio(path) as source:
            result = render(source.select(), output, mix="keep", speed=0.25,
                            leading_frames=2, trailing_frames=1)
        size = Size.from_render(result)
        self.assertEqual(size, forecast(10, 24000, channels=2, speed=0.25,
                                        leading_frames=2, trailing_frames=1))
        self.assertEqual(size.estimated_bytes, 43 * 2 * 4)
        self.assertEqual(size.pcm_bytes, 43 * 2 * 2)
        data = output.read_bytes()
        self.assertEqual(size.file_bytes, len(data))
        self.assertEqual(size.transport_bytes, len(base64.b64encode(data)))
        output.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        with self.assertRaisesRegex(AudioError, "disagrees"):
            Size.from_render(result)


class Planning(unittest.TestCase):
    def test_published_limits_survive_larger_custom_allowances(self):
        balance = Balance(charged=63 * MIB, reserved=MIB - 4, policy=Policy(80 * MIB, 90 * MIB))
        for purpose in ("ordinary", "retry"):
            self.assertTrue(balance.allows(4, purpose=purpose))
            self.assertFalse(balance.allows(5, purpose=purpose))

        # A WAV with metadata can hit the URL limit before its audio hits the
        # decoded limit. One more byte starts a new base64 quartet.
        sizes = {"fits": Size(1, 1, 39_321_582, 24000), "over": Size(1, 1, 39_321_583, 24000)}
        batch = plan(sizes, Balance(), max_transport_bytes=50 * MIB)
        self.assertEqual(batch.eligible, ("fits",))
        self.assertEqual(batch.deferred, ("over",))

    def test_batch_subsets_keep_repeated_cost(self):
        clip = forecast(86400, 24000)
        for count, fitting in ((40, 40), (80, 60), (96, 60)):
            items = {str(i): clip for i in range(count)}
            batch = plan(items, Balance(), max_transport_bytes=MIB)
            self.assertEqual(batch.eligible, tuple(items)[:fitting])
            self.assertEqual(batch.deferred, tuple(items)[fitting:])
            self.assertEqual(batch.projected_bytes, fitting * 345600)

    def test_five_minutes_and_short_tail(self):
        frames = 300 * 24000
        full = forecast(frames, 24000)
        self.assertEqual(full.estimated_bytes, 28800000)
        self.assertFalse(Balance().allows(full.estimated_bytes, purpose="finish"))
        lower = forecast(frames, 24000, rate_hz=16000, cue_hz=7000)
        self.assertEqual(lower.estimated_bytes, 19200000)
        self.assertTrue(Balance().allows(lower.estimated_bytes))
        with self.assertRaisesRegex(AudioError, "Cue"):
            forecast(frames, 24000, rate_hz=16000, cue_hz=7500)

        # Five one-minute windows advancing by 59 s, then the remaining 5 s.
        windows = split("parent", 7, frames + 7, window_frames=60 * 24000, overlap_frames=24000)
        self.assertEqual(windows[0].start_frame, 7)
        self.assertEqual(windows[-1].stop_frame, frames + 7)
        for left, right in zip(windows, windows[1:]):
            self.assertEqual(left.stop_frame - right.start_frame, 24000)
            self.assertGreater(right.stop_frame, left.stop_frame)
        sizes = {w.item_id: forecast(w.stop_frame - w.start_frame, 24000) for w in windows}
        self.assertEqual(sum(s.estimated_bytes for s in sizes.values()), 305 * 24000 * 4)
        batch = plan(sizes, Balance(), max_transport_bytes=4 * MIB)
        self.assertEqual(batch.eligible, tuple(w.item_id for w in (*windows[:3], windows[-1])))
        self.assertEqual(batch.deferred, (windows[3].item_id, windows[4].item_id))
        self.assertEqual(plan(sizes, Balance(), max_transport_bytes=100).deferred, tuple(sizes))
        with self.assertRaises(AudioError):
            split("parent", 0, frames, window_frames=10, overlap_frames=10)
