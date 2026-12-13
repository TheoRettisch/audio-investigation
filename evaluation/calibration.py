"""Generate matched development controls and compare spectral apertures offline."""

import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import tempfile

import numpy as np
from scipy.io import wavfile
import soundfile as sf

from audio_investigation import open_audio, spectrum


RATE = 48000


def spectral_comparison(directory, seed):
    t = np.arange(RATE) / RATE
    tone = 0.5 * np.sin(2 * np.pi * 1000 * t)
    noise = np.random.default_rng(seed).normal(0, 0.001, len(t))
    pair = tone + 0.25 * np.sin(2 * np.pi * 1030 * t) + noise
    burst = tone * ((t >= 0.49) & (t < 0.51))
    path = directory / "spectrum.wav"
    # Avoid timestamped PEAK chunks so seeded renders can be compared by digest.
    wavfile.write(path, RATE, np.column_stack((tone, pair, burst, noise)))
    rows = []
    with open_audio(path) as source:
        for ms in (25, 50, 100, 200):
            summary = spectrum(source.select(), window_frames=ms * 48).summary()
            pure, close, short, background = summary["findings"]
            rows.append({
                "window_ms": ms,
                "slices": summary["support"]["slice_count"],
                "tone_peak_fs": pure["strongest_bin"]["peak_fs"],
                "tone_power_fs2": pure["band_power_fs2"],
                "pair_lines_hz": [line["frequency_hz"] for line in close["lines"]],
                "burst_aggregate_peak_dbfs": short["strongest_bin"]["peak_dbfs"],
                "noise_density_db": background["background"]["density_db"],
            })
    return dict(method=summary["method"], windows=rows)


def event_pairs(directory, seed, *, sensitivity=False):
    rng = np.random.default_rng(seed)
    count = 4 * RATE
    clean = np.zeros((count, 5))
    noise_levels = (0.002, 0.04)
    for channel, sigma in enumerate(noise_levels):
        clean[:, channel] = rng.normal(0, sigma, count)
    # Tile the stored words so a 64-frame periodic match really is exact.
    clean[:, 2] = np.tile(0.25 * np.sin(2 * np.pi * np.arange(64) / 64), count // 64)
    # Intentional attacks, a fade and silence are present in both copies.
    for start in range(4800, count, 12000):
        clean[start:start + 2400, 3] = (
            rng.uniform(-0.4, 0.4, 2400) * np.exp(-np.arange(2400) / 480)
        )
    clean[-RATE:, 3] *= np.linspace(1, 0, RATE)
    marked = clean.copy()
    marks = []

    def mark(channel, family, start, length, **params):
        before = clean[start - RATE // 50:start, channel]
        marks.append(dict(channel=channel, family=family, start=start, stop=start + length,
                          anchor=start, preceding_20ms_rms_fs=float(np.sqrt(np.mean(before**2))),
                          **params))

    for channel, sigma in enumerate(noise_levels):
        # Replay uses the same absolute strengths on both backgrounds. The
        # sensitivity set straddles the margins at equal signal-to-noise ratios.
        impulses = (0.005, -0.02, 0.08, -0.2, 0.5)
        burst, peak = 0.4, 0.5
        if sensitivity:
            impulses = [sign * n * sigma for n in (3, 5, 7, 9, 13) for sign in (1, -1)]
            for f, amplitude in ((55213, 9 * sigma), (60913, -13 * sigma)):
                marked[f:f + 2400, channel] += amplitude
                mark(channel, "step", f, 2400, change_fs=amplitude)
            burst, peak = 17 * sigma, 16 * sigma
        for i, amplitude in enumerate(impulses):
            f = (4801 + 4800 * i if sensitivity else int(rng.integers(4800, 9600)) + 12000 * i)
            marked[f, channel] += amplitude
            mark(channel, "impulse", f, 1, change_fs=amplitude)
        for i, (depth, length) in enumerate(((15, 480), (25, 480), (40, 480), (40, 72))):
            f = 67207 + 9600 * i
            marked[f:f + length, channel] *= 10 ** (-depth / 20)
            mark(channel, "attenuation", f, length, reduction_db=depth)
        marked[105600:106080, channel] = 0
        mark(channel, "gap", 105600, 480)
        for i, length in enumerate((32, 64, 128, 256, 512)):
            f = 115213 + 9600 * i
            marked[f:f + length, channel] = clean[f - length:f, channel]
            mark(channel, "repeat", f, length, previous_start=f - length)
        marked[168000:168240, channel] += rng.uniform(-burst, burst, 240)
        mark(channel, "burst", 168000, 240, uniform_bound_fs=burst)
        n = np.arange(2400)
        marked[180000:182400, channel] += peak * np.cos(2 * np.pi * n / 16) * np.exp(-n / 480)
        mark(channel, "ringing", 180000, 2400, frequency_hz=3000, decay_ms=10, peak_fs=peak)

    for name, data in (("clean", clean), ("marked", marked)):
        path = directory / f"{name}.wav"
        wavfile.write(path, RATE, data)
        decoded, rate = sf.read(path)
        if rate != RATE or not np.array_equal(decoded, data):
            raise ValueError("Fixture failed round-trip verification")
    labels = ["negative", "negative", "ambiguous", "intentional", "intentional"]
    return dict(rate_hz=RATE, frames=count, marks=marks,
                channels=["quiet noise", "dense noise", "periodic", "intentional", "silent"],
                control_regions=[dict(channel=i, start=0, stop=count, label=label)
                                 for i, label in enumerate(labels)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261213)
    parser.add_argument("--sensitivity", action="store_true", help="probe both signs around the margins")
    args = parser.parse_args()
    directory = Path(tempfile.mkdtemp(prefix="artifact-calibration-"))
    report = {
        "seed": args.seed,
        "recording": f"synthetic-{args.seed}", "session": "generated-noise-and-attacks",
        "split": "development",
        "environment": dict(python=platform.python_version(), numpy=np.__version__,
                            scipy=version("scipy"), soundfile=sf.__version__,
                            libsndfile=sf.__libsndfile_version__),
        "events": event_pairs(directory, args.seed, sensitivity=args.sensitivity),
        "spectrum": spectral_comparison(directory, args.seed),
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in directory.glob("*.wav")},
    }
    if args.sensitivity:
        report["generator_options"] = ["--sensitivity"]
    with (directory / "manifest.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(directory)
