"""Enable native full-buffer looping in the pinned Godot 4.4.1 threadless Web loader.

Only forward-looping samples without explicit loop points (loopBegin === 0 and
loopEnd === 0) switch to native AudioBufferSourceNode looping to avoid WebAudio
restart gaps. Single-shot effects, voice clips, and samples with explicit loop
ranges keep stock Godot behavior.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

LOADER_SHA256 = "19eb180d568bb8e17bcf4c72ca034ed3af44deeb90304deefee4e665562dfe31"

# Derived from Godot upstream MIT code (platform/web/js/libs/library_godot_audio.js):
# SampleNode.start / SampleNode._restart / position getter.
_START_HELPER = (
    b"_startSource(offset){const sample=this.getSample();"
    b'const nativeLoop=sample.loopMode==="forward"&&sample.loopBegin===0&&sample.loopEnd===0;'
    b"if(nativeLoop){this._source.loop=true;offset%=this._source.buffer.duration}"
    b"this._source.start(this.startTime,offset)}"
)

EDITS: list[tuple[bytes, bytes]] = [
    (
        b"getPlaybackPosition(){return this._playbackPosition}",
        b"getPlaybackPosition(){const pos=this._playbackPosition;"
        b"return this._source?.loop?pos%this._source.buffer.duration:pos}",
    ),
    (
        b"this._source.start(this.startTime,this.offset);this.isStarted=true}",
        b"this._startSource(this.offset);this.isStarted=true}" + _START_HELPER,
    ),
    (
        b"this._source.start(this.startTime,this.offset+pauseTime);this.isStarted=true}",
        b"this._startSource(this.offset+pauseTime);this.isStarted=true}",
    ),
]


def patch_web_audio_loops(path: Path, *, verify_sha: bool = True) -> None:
    """Atomically patch a Godot 4.4.1 threadless Web loader (index.js)."""
    js = path.read_bytes()
    actual_sha = hashlib.sha256(js).hexdigest()
    if verify_sha and actual_sha != LOADER_SHA256:
        raise ValueError(
            f"Unexpected Godot Web loader SHA-256 ({actual_sha}). "
            f"Expected pinned Godot 4.4.1 threadless loader ({LOADER_SHA256})."
        )
    for needle, replacement in EDITS:
        count = js.count(needle)
        if count != 1:
            raise ValueError(f"Expected exactly 1 match for loop patch site, found {count}.")
        js = js.replace(needle, replacement)
    tmp = path.with_suffix(path.suffix + ".loop-tmp")
    tmp.write_bytes(js)
    tmp.replace(path)
