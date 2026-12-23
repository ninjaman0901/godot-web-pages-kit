# Contributing

Contributions are welcome!

1. Fork the repository and create a branch from `main`.
2. Keep runtime code free of external dependencies (Python 3.10+ stdlib only).
3. Run checks before opening a pull request:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
node --check src/godot_web_pages_kit/templates/sharded-engine.js
```

4. Describe the Godot version and static host you tested against in your PR description.
