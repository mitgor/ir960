"""Capture data addresses, store flags and PCs on the short training route."""

from pathlib import Path
import sys
from experiments.jt.auto.trace import main

if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], data=True)
