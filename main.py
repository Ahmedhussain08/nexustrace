"""Convenience entry point: `python main.py` is the same as `python -m nexus_trace` or `nexus-trace`."""
import sys

from nexus_trace.cli import main

if __name__ == "__main__":
    sys.exit(main())
