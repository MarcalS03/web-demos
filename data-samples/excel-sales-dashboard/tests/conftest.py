import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clean import clean_exports  # noqa: E402
from generate import generate_sales, make_exports  # noqa: E402


@pytest.fixture(scope="session")
def truth():
    return generate_sales()


@pytest.fixture(scope="session")
def raw_files(truth):
    return make_exports(truth)


@pytest.fixture(scope="session")
def cleaned(raw_files):
    return clean_exports(raw_files)
