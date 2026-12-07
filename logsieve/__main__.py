"""Module entrypoint for `python -m logsieve`."""

import sys
from logsieve.cli import main

if __name__ == "__main__":
    sys.exit(main())
