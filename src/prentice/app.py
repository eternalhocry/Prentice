"""Choose the GUI by default and keep CLI commands available."""
from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) > 1:
        from prentice.cli import main as cli_main
        return cli_main()
    from prentice.ui import launch
    return launch()
