"""Tools for offline investigation of audio recordings."""

from ._formats import AudioError, RawPCM
from ._input import open_audio

__all__ = ["AudioError", "RawPCM", "open_audio"]
