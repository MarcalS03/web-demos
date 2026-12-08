"""Shared fixtures: the sample jobs, a freshly built workbook, and that workbook recalculated.

Loading the workbook into the formulas library takes most of a minute, so it happens once
per test run and every formula test reuses the model.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SAMPLE))

from tracker.evaluate import Recalculated  # noqa: E402
from tracker.generate import generate_jobs  # noqa: E402
from tracker.workbook import build_workbook  # noqa: E402


@pytest.fixture(scope="session")
def jobs():
    return generate_jobs()


@pytest.fixture(scope="session")
def workbook_path(tmp_path_factory, jobs) -> Path:
    path = tmp_path_factory.mktemp("built") / "tidewell-job-tracker.xlsx"
    build_workbook(path, jobs)
    return path


@pytest.fixture(scope="session")
def recalculated(workbook_path) -> Recalculated:
    return Recalculated(workbook_path)


@pytest.fixture(scope="session")
def default_values(recalculated):
    """Every cell as Excel would show it on opening: the report on its default week, 30 Nov 2026."""
    return recalculated.calculate()
