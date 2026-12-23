"""Unit tests for godot_web_pages_kit.packer."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from godot_web_pages_kit.packer import pack_export


def _make_fake_export(root: Path, pck_payload: bytes, wasm_payload: bytes) -> None:
    pck = b"GDPC" + pck_payload
    wasm = b"\0asm\1\0\0\0" + wasm_payload
    config = {
        "executable": "index",
        "args": [],
        "fileSizes": {"index.pck": len(pck), "index.wasm": len(wasm)},
        "focusCanvas": True,
    }
    (root / "index.pck").write_bytes(pck)
    (root / "index.wasm").write_bytes(wasm)
    (root / "index.js").write_text("// stub godot loader\n", encoding="utf-8")
    (root / "index.audio.worklet.js").write_text("// stub worklet\n", encoding="utf-8")
    (root / "index.html").write_text(
        "<!doctype html><script>\n"
        f"const GODOT_CONFIG = {json.dumps(config)};\n"
        "const GODOT_THREADS_ENABLED = false;\n"
        "</script>\n",
        encoding="utf-8",
    )


class TestPacker(unittest.TestCase):
    def test_shards_and_verifies_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / "raw"
            out = base / "out"
            raw.mkdir()
            _make_fake_export(raw, b"A" * 5000, b"B" * 3500)

            manifest = pack_export(
                raw_export=raw,
                output=out,
                title="Test <Game>",
                chunk_bytes=2048,
                max_asset_bytes=8192,
            )

            self.assertEqual(len(manifest["pack"]["parts"]), 3)
            self.assertEqual(len(manifest["wasm"]["parts"]), 2)

            rebuilt_pck = b"".join((out / p["path"]).read_bytes() for p in manifest["pack"]["parts"])
            self.assertEqual(rebuilt_pck, (raw / "index.pck").read_bytes())
            self.assertEqual(hashlib.sha256(rebuilt_pck).hexdigest(), manifest["pack"]["sha256"])

            decoded_wasm = gzip.decompress((out / manifest["wasm"]["gzip"]["path"]).read_bytes())
            self.assertEqual(decoded_wasm, (raw / "index.wasm").read_bytes())

            index_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("Test &lt;Game&gt;", index_html)
            self.assertTrue((out / "index.audio.worklet.js").is_file())

    def test_refuses_to_overwrite_existing_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / "raw"
            out = base / "out"
            raw.mkdir()
            out.mkdir()
            _make_fake_export(raw, b"x" * 16, b"y" * 16)
            with self.assertRaises(SystemExit):
                pack_export(raw_export=raw, output=out)


if __name__ == "__main__":
    unittest.main()
