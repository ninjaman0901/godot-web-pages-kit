"""Shard a threadless Godot 4 Web export into same-origin chunks under 25 MiB."""
from __future__ import annotations

import gzip
import hashlib
import html
import io
import json
from pathlib import Path
import re

from .audio_loop_patch import patch_web_audio_loops

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
MAX_ASSET_BYTES = 25 * 1024**2
DEFAULT_CHUNK_BYTES = 16 * 1024**2
OPTIONAL_WORKLETS = (
    "index.audio.worklet.js",
    "index.audio.position.worklet.js",
)


def _sha256(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def pack_export(
    *,
    raw_export: Path,
    output: Path,
    title: str = "Godot Web Game",
    chunk_bytes: int = DEFAULT_CHUNK_BYTES,
    max_asset_bytes: int = MAX_ASSET_BYTES,
    patch_audio_loops: bool = False,
    focus_canvas: bool = True,
) -> dict:
    """Create a static hosting directory from a stock threadless Godot Web export.

    Refuses to overwrite an existing output directory. Every written chunk and the
    gzip-compressed WASM stream are verified byte-for-byte against SHA-256 digests.
    """
    if chunk_bytes <= 0 or chunk_bytes > max_asset_bytes:
        raise ValueError("chunk_bytes must be between 1 and max_asset_bytes.")

    raw = raw_export.resolve()
    dest = output.resolve()
    if dest.exists():
        raise SystemExit(f"Refusing to overwrite existing output directory: {dest}")

    pck = (raw / "index.pck").read_bytes()
    wasm = (raw / "index.wasm").read_bytes()
    if not pck.startswith(b"GDPC"):
        raise ValueError("index.pck does not start with a valid GDPC header.")
    if not wasm.startswith(b"\0asm\1\0\0\0"):
        raise ValueError("index.wasm does not start with a valid WebAssembly v1 header.")

    raw_html = (raw / "index.html").read_text(encoding="utf-8")
    match = re.search(r"^const GODOT_CONFIG = (.+);$", raw_html, re.MULTILINE)
    if not match or "const GODOT_THREADS_ENABLED = false;" not in raw_html:
        raise SystemExit("Expected a stock threadless Godot 4 Web export (GODOT_THREADS_ENABLED = false).")

    config = json.loads(match.group(1))
    if config.get("executable") != "index" or config.get("fileSizes") != {
        "index.pck": len(pck),
        "index.wasm": len(wasm),
    }:
        raise ValueError("GODOT_CONFIG executable or fileSizes do not match index.pck/index.wasm.")
    config["focusCanvas"] = bool(focus_canvas)

    version = _sha256(pck)[:16]
    assets_rel = Path("assets") / version
    (dest / assets_rel).mkdir(parents=True)

    def write_asset(rel_path: str | Path, blob: bytes) -> dict:
        if len(blob) > max_asset_bytes:
            raise ValueError(f"Asset exceeds {max_asset_bytes} byte cap: {rel_path} ({len(blob)} bytes)")
        target = dest / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
        return {"path": Path(rel_path).as_posix(), "length": len(blob), "sha256": _sha256(blob)}

    def shard(name: str, blob: bytes) -> list[dict]:
        return [
            write_asset(assets_rel / f"{name}.{offset // chunk_bytes:02d}.bin", blob[offset : offset + chunk_bytes])
            for offset in range(0, len(blob), chunk_bytes)
        ]

    compressed = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=0, compresslevel=6) as gz:
        gz.write(wasm)
    wasm_gzip = compressed.getvalue()
    if gzip.decompress(wasm_gzip) != wasm:
        raise ValueError("Gzip round-trip verification failed for index.wasm.")

    transport = {
        "pack": {"length": len(pck), "sha256": _sha256(pck), "parts": shard("game", pck)},
        "wasm": {
            "length": len(wasm),
            "sha256": _sha256(wasm),
            "gzip": write_asset(assets_rel / "engine.gz.bin", wasm_gzip),
            "parts": shard("engine", wasm),
        },
    }

    for role in ("pack", "wasm"):
        rebuilt = b"".join((dest / part["path"]).read_bytes() for part in transport[role]["parts"])
        if len(rebuilt) != transport[role]["length"] or _sha256(rebuilt) != transport[role]["sha256"]:
            raise ValueError(f"Shard integrity verification failed for {role}.")

    loader_bytes = (raw / "index.js").read_bytes()
    loader_info = write_asset("index.js", loader_bytes)
    if patch_audio_loops:
        patch_web_audio_loops(dest / loader_info["path"])

    for worklet in OPTIONAL_WORKLETS:
        candidate = raw / worklet
        if candidate.is_file():
            write_asset(worklet, candidate.read_bytes())

    def fingerprinted(name: str, ext: str, blob: bytes) -> str:
        return write_asset(assets_rel / f"{name}.{_sha256(blob)[:10]}.{ext}", blob)["path"]

    transport_template = (TEMPLATES_DIR / "sharded-engine.js").read_text(encoding="utf-8")
    if transport_template.count("__GODOT_PAGES_MANIFEST__") != 1:
        raise ValueError("Transport template must contain exactly one __GODOT_PAGES_MANIFEST__ placeholder.")
    transport_js = transport_template.replace(
        "__GODOT_PAGES_MANIFEST__", json.dumps(transport, separators=(",", ":"))
    )

    transport_path = fingerprinted("godot-pages-transport", "js", transport_js.encode("utf-8"))
    shell_template = (TEMPLATES_DIR / "shell.html").read_text(encoding="utf-8")
    substitutions = {
        "TITLE": html.escape(title, quote=True),
        "TRANSPORT": transport_path,
        "CONFIG": json.dumps(config, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
    }
    rendered_html = re.sub(r"@([A-Z]+)@", lambda m: substitutions[m.group(1)], shell_template)
    write_asset("index.html", rendered_html.encode("utf-8"))
    write_asset(assets_rel / "manifest.json", json.dumps(transport, indent=2).encode("utf-8"))
    return transport
