"""End-to-end deterministic runner generating artifacts/, evidence/, and viewer/ assets."""

from __future__ import annotations

import sys
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = STUDIO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from zoe_atelier_cgi.cli import main as cli_main  # noqa: E402


def main() -> int:
    args = sys.argv[1:] or ["all"]
    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
