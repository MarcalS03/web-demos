"""Customer matching: give every real customer one ID, however their name was typed.

Two job records belong to the same customer when:

* both names are businesses and the business names match, or
* they share an Eircode and the names are compatible, or
* they share a house number and a near-identical street (and town, when both
  are known) and the names are compatible.

"Compatible" allows typos ("Moorre" / "Moore"), initials ("M. Murphy" /
"Mary Murphy") and missing accents, but never matches on the name alone:
two different people called Mary Murphy at different addresses stay separate.
"""

from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher

import pandas as pd

from .rules import fold, is_business_name, name_key, split_house_number, text_or_none


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def names_compatible(a: str, b: str) -> bool:
    """Could these two cleaned person names be the same person, allowing for typos and initials?"""
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    pa, pb = ka.split(" "), kb.split(" ")
    first_a, last_a = " ".join(pa[:-1]), pa[-1]
    first_b, last_b = " ".join(pb[:-1]), pb[-1]
    if similarity(last_a, last_b) < 0.8:
        return False
    if not first_a or not first_b:
        return True
    if len(first_a) == 1 or len(first_b) == 1:  # an initial
        return first_a[0] == first_b[0]
    return similarity(first_a, first_b) >= 0.75


def business_key(name: str) -> str:
    key = name_key(name).replace(" and ", " & ")
    for suffix in (" ltd", " limited"):
        key = key.removesuffix(suffix)
    return key.strip()


def _street_key(street: str) -> tuple[str, str]:
    number, rest = split_house_number(street)
    return number, fold(rest)


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, i: int, j: int) -> None:
        ri, rj = self.find(i), self.find(j)
        if ri != rj:
            self.parent[max(ri, rj)] = min(ri, rj)


def match_customers(jobs: pd.DataFrame) -> pd.Series:
    """Return a customer ID ("C0001", ...) for every row of ``jobs``.

    ``jobs`` needs the cleaned columns customer, street, town and eircode.
    IDs are numbered in order of each customer's first appearance.
    """
    names = jobs["customer"].tolist()
    streets = [_street_key(s) for s in jobs["street"]]
    towns = [text_or_none(t) for t in jobs["town"]]
    codes = [text_or_none(c) for c in jobs["eircode"]]
    business = [is_business_name(n) for n in names]
    uf = _UnionFind(len(jobs))

    # Businesses: by name, wherever the job was.
    by_business: dict[str, int] = {}
    for i, name in enumerate(names):
        if business[i]:
            key = business_key(name)
            if key in by_business:
                uf.union(by_business[key], i)
            else:
                by_business[key] = i

    # People: compare only records that share an Eircode or a house number (blocking),
    # which keeps the comparison fast and rules out matches on the name alone.
    blocks: dict[tuple, list[int]] = {}
    for i in range(len(jobs)):
        if business[i]:
            continue
        if codes[i]:
            blocks.setdefault(("code", codes[i]), []).append(i)
        if streets[i][0]:
            blocks.setdefault(("number", streets[i][0]), []).append(i)

    for (kind, _), members in blocks.items():
        for x, i in enumerate(members):
            for j in members[x + 1 :]:
                if uf.find(i) == uf.find(j) or not names_compatible(names[i], names[j]):
                    continue
                if kind == "code":
                    uf.union(i, j)
                    continue
                same_street = similarity(streets[i][1], streets[j][1]) >= 0.85
                towns_agree = not towns[i] or not towns[j] or towns[i] == towns[j]
                codes_agree = not codes[i] or not codes[j] or codes[i] == codes[j]
                if same_street and towns_agree and codes_agree:
                    uf.union(i, j)

    ids: dict[int, str] = {}
    result = []
    for i in range(len(jobs)):
        root = uf.find(i)
        if root not in ids:
            ids[root] = f"C{len(ids) + 1:04d}"
        result.append(ids[root])
    return pd.Series(result, index=jobs.index, name="customer_id")


def best_name(variants: list[str]) -> str:
    """Pick the display name for a customer from all the ways it was typed.

    Prefers full names over initials, then names with accents ("Siobhán" over
    "Siobhan"), then the most common spelling.
    """
    counts = Counter(v for v in variants if v)
    if not counts:
        return ""

    def score(name: str):
        first = name.split(" ")[0]
        has_initial = len(first.rstrip(".")) == 1
        has_accent = fold(name) != name.lower()
        return (not has_initial, counts[name], has_accent, name)

    # Spellings that only one record uses are most likely typos, so they lose to repeated ones.
    return max(counts, key=score)


def customer_table(jobs: pd.DataFrame) -> pd.DataFrame:
    """One row per customer: display name, main address, and how many spellings were merged."""
    rows = []
    for cid, group in jobs.groupby("customer_id", sort=True):
        name = best_name(group["customer"].tolist())
        street = group["street"].mode().iat[0] if group["street"].ne("").any() else ""
        towns = group["town"].dropna()
        codes = group["eircode"].dropna()
        rows.append(
            {
                "customer_id": cid,
                "name": name,
                "type": "Business" if is_business_name(name) else "Household",
                "street": street,
                "town": towns.mode().iat[0] if len(towns) else None,
                "eircode": codes.mode().iat[0] if len(codes) else None,
                "name_variants": group["customer_raw"].map(lambda v: str(v).strip()).nunique(),
            }
        )
    return pd.DataFrame(rows)
