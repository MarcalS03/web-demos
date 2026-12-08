"""The files clean.py writes: complete, readable, and the same as the ones committed to the repo."""

from __future__ import annotations

import re

import pandas as pd
import pytest

from tidewell import config
from tidewell.metrics import build_report
from tidewell.pipeline import write_outputs
from tidewell.report_excel import write_excel
from tidewell.report_html import write_html


@pytest.fixture(scope="module")
def written(result, tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    report = build_report(result)
    tables = write_outputs(result, out / "output")
    excel = write_excel(result, report, out / "report" / f"tidewell-report-{report.month}.xlsx")
    html = write_html(report, out / "report", excel.name)
    return {"tables": tables, "excel": excel, "html": html}


def test_html_report_has_no_missing_values(written):
    text = written["html"].read_text(encoding="utf-8")
    visible = re.sub(r"<[^>]+>", " ", text)
    for word in ("nan", "None", "NaT", "€-"):
        assert not re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", visible), word


def test_html_report_links_only_to_files_that_exist(written):
    text = written["html"].read_text(encoding="utf-8")
    for ref in re.findall(r'(?:href|src)="([^"#:]+)"', text):
        target = (config.REPORT_DIR / ref) if ref.startswith("assets/") else (written["html"].parent / ref)
        assert target.exists(), ref


def test_html_report_says_the_data_is_synthetic(written):
    text = written["html"].read_text(encoding="utf-8")
    assert "synthetic" in text and "fictional" in text


def test_excel_report_has_every_sheet(written):
    sheets = pd.ExcelFile(written["excel"]).sheet_names
    assert sheets == [
        "Summary",
        "Data quality",
        "Unpaid invoices",
        "Issues to check",
        "Jobs",
        "Invoices",
        "Payments",
        "Customers",
    ]


def test_committed_outputs_are_up_to_date(written):
    """The report and tables in the repo are what clean.py produces from the committed raw files."""
    pairs = [
        (written["html"], config.REPORT_DIR / "index.html"),
        (written["excel"], config.REPORT_DIR / written["excel"].name),
    ]
    pairs += [(path, config.CLEAN_DIR / path.name) for path in written["tables"]]
    for fresh, committed in pairs:
        assert committed.exists(), f"{committed.name} is missing: run python clean.py"
        assert fresh.read_bytes() == committed.read_bytes(), f"{committed.name} is out of date: run python clean.py"
