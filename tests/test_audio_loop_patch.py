"""Unit tests for godot_web_pages_kit.audio_loop_patch."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from godot_web_pages_kit.audio_loop_patch import patch_web_audio_loops

SYNTHETIC_LOADER = (
    b"class SampleNode{"
    b"getPlaybackPosition(){return this._playbackPosition}"
    b"start(){this._source.start(this.startTime,this.offset);this.isStarted=true}"
    b"resume(pauseTime){this._source.start(this.startTime,this.offset+pauseTime);this.isStarted=true}"
    b"}"
)


class TestAudioLoopPatch(unittest.TestCase):
    def test_patches_synthetic_loader_when_unpinned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            loader = Path(tmp) / "index.js"
            loader.write_bytes(SYNTHETIC_LOADER)
            patch_web_audio_loops(loader, verify_sha=False)
            patched = loader.read_bytes()
            self.assertIn(b"_startSource(offset)", patched)
            self.assertIn(b"this._source?.loop?", patched)

    def test_rejects_unpinned_sha_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            loader = Path(tmp) / "index.js"
            loader.write_bytes(SYNTHETIC_LOADER)
            with self.assertRaises(ValueError):
                patch_web_audio_loops(loader, verify_sha=True)

    def test_rejects_second_patch_application(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            loader = Path(tmp) / "index.js"
            loader.write_bytes(SYNTHETIC_LOADER)
            patch_web_audio_loops(loader, verify_sha=False)
            with self.assertRaises(ValueError):
                patch_web_audio_loops(loader, verify_sha=False)


if __name__ == "__main__":
    unittest.main()
