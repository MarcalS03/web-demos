"""Regenerate the synthetic raw exports in data/raw/.

Usage:
    python generate_data.py            # seed 2026, the files committed to the repo
    python generate_data.py --seed 7   # a different, equally messy business

The data is synthetic: Tidewell Plumbing & Heating and every customer in it are fictional.
"""

from __future__ import annotations

import argparse

from tidewell import config
from tidewell.synthetic import DEFAULT_SEED, generate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"random seed (default {DEFAULT_SEED})")
    args = parser.parse_args()
    truth = generate(config.RAW_DIR, args.seed)
    completed = sum(job.status == "Completed" for job in truth.jobs)
    print(
        f"Seed {args.seed}: {len(truth.customers)} customers, {len(truth.jobs)} jobs "
        f"({completed} completed), {len(truth.invoices)} invoices, {len(truth.payments)} bank credits."
    )
    for name in config.RAW_FILES.values():
        print(f"  wrote {(config.RAW_DIR / name).relative_to(config.PROJECT_DIR)}")


if __name__ == "__main__":
    main()
