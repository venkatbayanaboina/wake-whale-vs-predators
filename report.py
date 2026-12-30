"""Print a saved final evaluation: `python3.12 report.py v1`, or no name for the latest."""
import sys

import final

if len(sys.argv) > 1:
    final.OUT = final.OUT.parent / sys.argv[1] / "final"
final.report()
