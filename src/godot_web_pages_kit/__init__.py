"""Godot 4 Web packaging toolkit for static hosts with per-file size caps."""

from .audio_loop_patch import LOADER_SHA256, patch_web_audio_loops
from .packer import MAX_ASSET_BYTES, DEFAULT_CHUNK_BYTES, pack_export

__all__ = [
    "DEFAULT_CHUNK_BYTES",
    "LOADER_SHA256",
    "MAX_ASSET_BYTES",
    "pack_export",
    "patch_web_audio_loops",
]
__version__ = "0.1.0"
