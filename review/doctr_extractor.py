"""The docTR reader for the review experiments; it lives in racevision/doctr_reader.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from racevision.doctr_reader import NAME, VERSION, DoctrSpotter  # noqa: E402,F401
