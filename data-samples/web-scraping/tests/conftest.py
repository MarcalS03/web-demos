"""Make the sample's package importable from the tests, which run from any folder."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def product_html() -> str:
    """The saved product page for 'A Light in the Attic'."""
    return (
        (Path(__file__).resolve().parent / "fixtures" / "product-a-light-in-the-attic.html")
        .read_bytes()
        .decode("utf-8")
    )
