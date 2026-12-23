# Security Policy

If you discover a security vulnerability in `godot-web-pages-kit`, please report it privately via GitHub Security Advisories instead of opening a public issue.

- Never commit exported game assets, credentials, or `.env` files to issues or pull requests.
- `patch-audio` pins the expected Godot 4.4.1 threadless `index.js` SHA-256 by default to avoid patching unknown loader code.
