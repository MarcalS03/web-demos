"""End-to-end: run the pipeline on freshly generated exports and compare it to the ground truth.

The generator knows the real business behind the mess (every customer, job, invoice
and payment), so these tests check that the clean-up recovers it exactly, and that
the problems it cannot fix are flagged rather than hidden.
"""

from __future__ import annotations

from collections import Counter, defaultdict

import pytest

from tidewell import config
from tidewell.pipeline import tidy_tables


def _eur(inv) -> float:
    if inv.currency == "GBP":
        return round(inv.gross * config.EUR_PER_GBP[f"{inv.issued.year}-{inv.issued.month:02d}"], 2)
    return inv.gross


@pytest.fixture(scope="module")
def job_keys(truth, result):
    """The truth job behind every cleaned job."""
    by_app_id = {j.app_job_id: j.job_key for j in truth.jobs if j.app_job_id}
    keys = []
    for job in result.jobs.itertuples():
        keys.append(by_app_id[job.job_id] if isinstance(job.job_id, str) else truth.sheet_rows[job.row])
    return keys


def test_every_real_job_appears_exactly_once(truth, job_keys):
    assert len(job_keys) == len(set(job_keys)), "a duplicate job survived"
    assert set(job_keys) == {j.job_key for j in truth.jobs}, "a real job was lost"


def test_job_dates_types_and_statuses_match_the_truth(truth, result, job_keys):
    true = {j.job_key: j for j in truth.jobs}
    unclassified = 0
    for job, key in zip(result.jobs.itertuples(), job_keys, strict=True):
        assert job.date == true[key].day
        assert job.status == true[key].status
        if job.job_type == config.UNCLASSIFIED_JOB_TYPE:
            unclassified += 1
        else:
            assert job.job_type == true[key].job_type, key
    assert unclassified <= 2, "only jobs with no description anywhere may stay unclassified"


def test_customers_are_matched_exactly(truth, result, job_keys):
    true_customer = {j.job_key: j.customer_id for j in truth.jobs}
    groups = defaultdict(set)
    for cid, key in zip(result.jobs["customer_id"], job_keys, strict=True):
        groups[cid].add(true_customer[key])
    merged_wrongly = {cid: g for cid, g in groups.items() if len(g) > 1}
    assert not merged_wrongly, "different real customers were merged"
    assert len(groups) == len({j.customer_id for j in truth.jobs}), "a real customer was split in two"


def test_every_invoice_is_linked_to_the_right_job(truth, result, job_keys):
    job_ref_to_key = dict(zip(result.jobs["job_ref"], job_keys, strict=True))
    true_job = {f"INV-{inv.number}": inv.job_key for inv in truth.invoices if inv.status != "Void"}
    live = result.invoices[result.invoices["status"] != "Void"]
    assert set(live["invoice_no"]) == set(true_job)
    for inv in live.itertuples():
        assert job_ref_to_key.get(inv.job_ref) == true_job[inv.invoice_no], inv.invoice_no


def test_void_invoices_are_excluded(truth, result):
    void = {f"INV-{inv.number}" for inv in truth.invoices if inv.status == "Void"}
    assert set(result.invoices.loc[result.invoices["status"] == "Void", "invoice_no"]) == void


def test_invoice_amounts_in_euro_match_the_truth(truth, result):
    true = {f"INV-{inv.number}": inv for inv in truth.invoices if inv.status != "Void"}
    held = {f"INV-{n}" for n in truth.amount_typo_invoices}
    for inv in result.invoices[result.invoices["status"] != "Void"].itertuples():
        if inv.invoice_no in held:
            continue
        assert inv.gross_eur == pytest.approx(_eur(true[inv.invoice_no]), abs=0.005), inv.invoice_no
        assert inv.net_eur + 0 == pytest.approx(inv.gross_eur / (1 + config.VAT_RATE), abs=0.02)


def test_monthly_revenue_matches_the_truth(truth, result):
    held = set(truth.amount_typo_invoices)
    expected = Counter()
    for inv in truth.invoices:
        if inv.status != "Void" and inv.number not in held:
            expected[inv.issued.month] += _eur(inv)
    live = result.invoices[(result.invoices["status"] != "Void") & ~result.invoices["held_for_review"]]
    got = live.groupby(live["date"].map(lambda d: d.month))["gross_eur"].sum()
    for month, total in expected.items():
        assert got[month] == pytest.approx(total, abs=0.01)


def test_amount_typos_are_held_back_not_changed(truth, result):
    held = set(result.invoices.loc[result.invoices["held_for_review"], "invoice_no"])
    assert held == {f"INV-{n}" for n in truth.amount_typo_invoices}


def test_unpaid_invoices_match_the_truth(truth, result):
    """Unpaid = really unpaid, plus the ones paid anonymously (flagged as possible matches instead)."""
    really_unpaid = {f"INV-{inv.number}" for inv in truth.invoices if inv.status == "Unpaid"}
    anonymous = {f"INV-{n}" for n in truth.anonymous_payment_invoices}
    unpaid = set(result.invoices.loc[result.invoices["status"] == "Unpaid", "invoice_no"])
    assert unpaid == really_unpaid | anonymous


def test_anonymous_payments_are_flagged_with_the_likely_invoice(truth, result):
    flags = result.log.to_check()
    unmatched = flags[flags["what"] == "Bank payments that match no invoice"]["detail"].tolist()
    assert len(unmatched) == len(truth.anonymous_payment_invoices)
    for number in truth.anonymous_payment_invoices:
        assert any(f"INV-{number}" in text for text in unmatched)


def test_every_forgotten_invoice_is_flagged(truth, result, job_keys):
    flagged = set(result.jobs.loc[(result.jobs["status"] == "Completed") & ~result.jobs["invoiced"], "job_ref"])
    key_of = dict(zip(result.jobs["job_ref"], job_keys, strict=True))
    assert {key_of[ref] for ref in flagged} == set(truth.forgotten_jobs)


def test_non_customer_credits_are_not_counted_as_payments(truth, result):
    others = result.payments[result.payments["kind"] != "Customer payment"]
    assert len(others) == sum(p.kind == "non-customer" for p in truth.payments)
    assert others["invoice_no"].isna().all()


def test_tidy_tables_have_one_row_per_record(result):
    tables = tidy_tables(result)
    assert tables["jobs"]["job_ref"].is_unique
    assert tables["invoices"]["invoice_no"].is_unique
    assert tables["customers"]["customer_id"].is_unique
    assert len(tables["jobs_with_invoices"]) == len(tables["jobs"])


def test_committed_raw_files_are_what_the_seed_produces(raw_dir):
    """The files in data/raw are exactly what generate_data.py writes, so the sample is reproducible."""
    for name in config.RAW_FILES.values():
        assert (raw_dir / name).read_bytes() == (config.RAW_DIR / name).read_bytes(), name
