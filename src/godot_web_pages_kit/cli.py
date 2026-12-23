#!/usr/bin/env python3
"""Command-line entry point for godot-web-pages-kit."""
from __future__ import annotations

import argparse
from pathlib import Path

from .audio_loop_patch import patch_web_audio_loops
from .packer import DEFAULT_CHUNK_BYTES, MAX_ASSET_BYTES, pack_export


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="godot-web-pages-kit",
        description="Package threadless Godot 4 Web exports for Cloudflare Pages (25 MiB cap).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    pack_cmd = sub.add_parser(
        "pack",
        help="Build a sharded same-origin static folder from a stock threadless Godot Web export.",
    )
    pack_cmd.add_argument("--raw-export", type=Path, required=True, help="Directory with index.html, index.js, index.pck, index.wasm.")
    pack_cmd.add_argument("--output", type=Path, required=True, help="New output directory (refuses to overwrite).")
    pack_cmd.add_argument("--title", default="Godot Web Game", help="HTML <title> for the generated shell.")
    pack_cmd.add_argument("--chunk-mib", type=int, default=DEFAULT_CHUNK_BYTES // (1024 * 1024), help="Shard size in MiB (default: 16).")
    pack_cmd.add_argument("--max-asset-mib", type=int, default=MAX_ASSET_BYTES // (1024 * 1024), help="Hard per-file cap in MiB (default: 25).")
    pack_cmd.add_argument("--patch-audio-loops", action="store_true", help="Patch pinned Godot 4.4.1 threadless index.js for native full-buffer WebAudio loops.")
    pack_cmd.add_argument("--no-focus-canvas", action="store_true", help="Disable automatic canvas focus on start.")

    audio_cmd = sub.add_parser(
        "patch-audio",
        help="Enable native full-buffer looping in the pinned Godot 4.4.1 threadless index.js loader.",
    )
    audio_cmd.add_argument("loader", type=Path, help="Path to exported index.js.")
    audio_cmd.add_argument("--allow-unpinned", action="store_true", help="Skip the pinned SHA-256 check (still requires exact single match per edit).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "pack":
        manifest = pack_export(
            raw_export=args.raw_export,
            output=args.output,
            title=args.title,
            chunk_bytes=args.chunk_mib * 1024 * 1024,
            max_asset_bytes=args.max_asset_mib * 1024 * 1024,
            patch_audio_loops=args.patch_audio_loops,
            focus_canvas=not args.no_focus_canvas,
        )
        print(
            f"Packed {args.output}: "
            f"pack={manifest['pack']['length']} bytes ({len(manifest['pack']['parts'])} shards), "
            f"wasm={manifest['wasm']['length']} bytes (gzip={manifest['wasm']['gzip']['length']} bytes)"
        )
        return 0
    if args.command == "patch-audio":
        patch_web_audio_loops(args.loader, verify_sha=not args.allow_unpinned)
        print(f"Patched WebAudio loop handling in {args.loader}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
