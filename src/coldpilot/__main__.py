"""Allow `python -m coldpilot` invocation."""

from __future__ import annotations

from coldpilot.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
