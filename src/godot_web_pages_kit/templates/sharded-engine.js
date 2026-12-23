/* Transport layer only: Godot Web gameplay and engine bytes remain unchanged. */
window.startGodotPages = async function startGodotPages(engine, cfg, { onProgress, timeoutMs = 45000 } = {}) {
  const manifest = __GODOT_PAGES_MANIFEST__;
  const base = new URL(".", document.baseURI);
  const nativeFetch = window.fetch;
  const get = nativeFetch.bind(window);
  const exe = cfg.executable;
  const packName = cfg.mainPack || (exe + ".pck");
  const engineURL = new URL(exe + ".wasm", base).href;

  if (
    exe !== "index" ||
    packName !== "index.pck" ||
    cfg.fileSizes[packName] !== manifest.pack.length ||
    cfg.fileSizes[exe + ".wasm"] !== manifest.wasm.length
  ) {
    throw new Error("Game page and asset manifest versions do not match. Reload the page to retry.");
  }

  const gzipPath = typeof DecompressionStream === "function";
  let received = 0;
  const total = manifest.pack.length + (gzipPath ? manifest.wasm.gzip.length : manifest.wasm.length);
  const bump = (count) => {
    received += count;
    if (onProgress) onProgress(received, total);
  };

  async function getPart(part) {
    const url = new URL(part.path, base);
    const response = await get(url, { credentials: "same-origin" });
    if (!response.ok) {
      throw new Error(`Game data could not be loaded (HTTP ${response.status}).`);
    }
    const data = new Uint8Array(await response.arrayBuffer());
    if (data.length !== part.length) {
      throw new Error("Game data is incomplete. Reload the page to retry.");
    }
    bump(data.length);
    return data;
  }

  async function joined(parts, length) {
    const all = new Uint8Array(length);
    let offset = 0;
    for (const part of parts) {
      const data = await getPart(part);
      if (offset + data.length > all.length) {
        throw new Error("Game data has an invalid length.");
      }
      all.set(data, offset);
      offset += data.length;
    }
    if (offset !== length) {
      throw new Error("Game data is incomplete. Reload the page to retry.");
    }
    return all.buffer;
  }

  const wasmBody = gzipPath
    ? getPart(manifest.wasm.gzip).then(async (data) => {
        // Decompress client-side so no CDN Content-Encoding header is required.
        const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip"));
        const binary = await new Response(stream).arrayBuffer();
        if (binary.byteLength !== manifest.wasm.length) {
          throw new Error("Decoded WebAssembly engine has an invalid length.");
        }
        return binary;
      })
    : joined(manifest.wasm.parts, manifest.wasm.length);

  const [wasm, pack] = await Promise.all([
    wasmBody,
    joined(manifest.pack.parts, manifest.pack.length),
  ]);

  const signature = (buffer) => new Uint8Array(buffer, 0, 4).join(",");
  if (signature(wasm) !== "0,97,115,109" || signature(pack) !== "71,68,80,67") {
    throw new Error("Downloaded assets are not valid Godot WASM/PCK binaries.");
  }

  // Intercept only the exact engine WASM fetch so audio worklets keep resolving normally.
  const localEngineFetch = function (input, options) {
    const url = new URL(typeof input === "string" || input instanceof URL ? input : input.url, base);
    if (url.href === engineURL) {
      return Promise.resolve(
        new Response(wasm, {
          headers: {
            "Content-Type": "application/wasm",
            "Content-Length": String(wasm.byteLength),
          },
        })
      );
    }
    return get(input, options);
  };

  window.fetch = localEngineFetch;
  let guard;
  try {
    await Promise.race([
      engine.init(exe),
      new Promise((_, reject) => {
        guard = setTimeout(() => reject(new Error("Engine initialization timed out.")), timeoutMs);
      }),
    ]);
  } finally {
    clearTimeout(guard);
    if (window.fetch === localEngineFetch) window.fetch = nativeFetch;
  }

  await engine.preloadFile(pack, packName);
  return engine.start({ args: ["--main-pack", packName, ...(cfg.args || [])] });
};
