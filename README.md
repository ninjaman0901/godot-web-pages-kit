# godot-web-pages-kit

Package large **threadless Godot 4 Web exports** for **Cloudflare Pages** (and other static hosts with a 25 MiB per-file limit) using integrity-verified sharding, client-side gzip WASM streaming, and optional native WebAudio looping.

> Zero runtime dependencies. Pure Python 3.10+ stdlib + a small same-origin browser transport script.

## Why?

- **25 MiB static host cap**: Godot 4 `.pck` and `.wasm` files often exceed Cloudflare Pages' 25 MiB per-file limit.
- **No COOP/COEP headers required**: Targets stock threadless Web exports (`GODOT_THREADS_ENABLED = false`).
- **Reliable compression without CDN guesswork**: Streams a gzipped `.wasm` (`engine.gz.bin`) and decodes it via `DecompressionStream("gzip")` in modern browsers, with automatic fallback to sharded raw WASM chunks.
- **Verified integrity**: Verifies `GDPC` and WebAssembly headers, SHA-256 digests of every shard, and gzip round-trip equality before finishing.
- **Optional seamless WebAudio looping**: Includes a pinned Godot 4.4.1 threadless loader patch that enables native `AudioBufferSourceNode.loop` for full-buffer forward loops.

## Quick Start

```bash
pip install -e .

# Package a stock threadless Godot 4 Web export into ./pages-out
godot-web-pages-kit pack \
  --raw-export ./export/web \
  --output ./pages-out \
  --title "My Godot Game"

# Optional: also apply the pinned Godot 4.4.1 WebAudio loop patch
godot-web-pages-kit pack \
  --raw-export ./export/web \
  --output ./pages-out \
  --title "My Godot Game" \
  --patch-audio-loops
```

Or run the audio loop patcher standalone:

```bash
godot-web-pages-kit patch-audio ./export/web/index.js
```

## Output Layout

```text
pages-out/
├── index.html
├── index.js
├── index.audio.worklet.js            # copied if present
├── index.audio.position.worklet.js   # copied if present
└── assets/<pck-sha256-prefix>/
    ├── game.00.bin
    ├── game.01.bin
    ├── engine.gz.bin
    ├── engine.00.bin
    ├── godot-pages-transport.<hash>.js
    └── manifest.json
```

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
node --check src/godot_web_pages_kit/templates/sharded-engine.js
```

## 中文简介

`godot-web-pages-kit` 是一个零依赖的 **Godot 4 Web（无线程版）静态部署打包工具**，专门解决 Cloudflare Pages 等平台单文件 25 MiB 上限的问题：

- 自动将 `index.pck` 与 `index.wasm` 拆分为 16 MiB 分片，并校验 SHA-256 完整性。
- 生成 `engine.gz.bin`，在浏览器端通过 `DecompressionStream` 解压，不依赖 CDN 的 `Content-Encoding` 配置；不支持时自动回退到分片下载。
- 可选为固定版本的 Godot 4.4.1 无线程 `index.js` 开启原生 `AudioBufferSourceNode` 无缝循环。

## License

MIT — see [LICENSE](LICENSE).
