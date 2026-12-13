"""Tools for offline investigation of audio recordings."""

from ._analysis import analyze
from ._details import local_output
from ._events import detect_events
from ._formats import AudioError, RawPCM
from ._input import open_audio
from ._mapping import map_interval, map_position
from ._render import render, render_group
from ._spectrum import spectrum

__all__ = [
    "AudioError", "RawPCM", "open_audio", "analyze", "detect_events", "spectrum",
    "local_output", "render", "render_group", "map_interval", "map_position",
]
