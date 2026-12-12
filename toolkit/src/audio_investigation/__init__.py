"""Tools for offline investigation of audio recordings."""

from ._formats import AudioError, RawPCM
from ._input import open_audio
from ._mapping import map_interval, map_position
from ._render import render, render_group

__all__ = [
    "AudioError", "RawPCM", "open_audio", "render", "render_group", "map_interval", "map_position",
]
