"""Shared fixtures: generate a fresh copy of the synthetic exports and run the pipeline on it once."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tidewell.pipeline import run  # noqa: E402
from tidewell.synthetic import DEFAULT_SEED, generate  # noqa: E402


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("raw")


@pytest.fixture(scope="session")
def truth(raw_dir):
    return generate(raw_dir, DEFAULT_SEED)


@pytest.fixture(scope="session")
def result(truth, raw_dir):
    return run(raw_dir)
