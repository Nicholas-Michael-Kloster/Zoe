"""CLI entrypoint for `python3 -m zoe_metacognition`."""

from __future__ import annotations

from .engine import main

if __name__ == "__main__":
    raise SystemExit(main())
