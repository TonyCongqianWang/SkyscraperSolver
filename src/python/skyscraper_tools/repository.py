"""Repository checkout locations used by the tools.

The tools run from a source checkout (an editable install, or src/python on
PYTHONPATH) and resolve repository files from this package's location, never
from the working directory.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
