"""Clusters the real sample_listings.json fixture using the same
find_best_match + MERGE_THRESHOLD decision pipeline.process_event uses,
without a database -- this is the test that actually validates
matching.py's weights/threshold choices mean something: do the root
README's own documented duplicate pairs (A1/B7, A2/B8, A3/B9, A5/B11)
actually end up grouped together, and do the other 4 records correctly
stay apart?
"""

from __future__ import annotations

import json
import os

from matching import MERGE_THRESHOLD, find_best_match

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SAMPLE_LISTINGS_PATH = os.path.join(_REPO_ROOT, "sample_listings.json")

DOCUMENTED_DUPLICATE_PAIRS = [{"A1", "B7"}, {"A2", "B8"}, {"A3", "B9"}, {"A5", "B11"}]


def _load_sample_listings() -> list[dict]:
    with open(SAMPLE_LISTINGS_PATH) as f:
        return json.load(f)


def _cluster(records: list[dict]) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for record in records:
        best_index, best_score = None, 0.0
        for i, group in enumerate(groups):
            score = find_best_match([group[0]], record)[1]
            if score > best_score:
                best_index, best_score = i, score
        if best_index is not None and best_score >= MERGE_THRESHOLD:
            groups[best_index].append(record)
        else:
            groups.append([record])
    return groups


def test_documented_duplicate_pairs_end_up_in_the_same_group():
    groups = _cluster(_load_sample_listings())
    group_ids = [{record["id"] for record in group} for group in groups]

    for pair in DOCUMENTED_DUPLICATE_PAIRS:
        assert any(pair <= ids for ids in group_ids), f"expected {pair} to be merged into one canonical group"


def test_twelve_records_collapse_to_eight_canonical_groups():
    records = _load_sample_listings()
    groups = _cluster(records)
    assert len(records) == 12
    # 4 documented duplicate pairs merge down to 4 groups; the remaining
    # 4 records have no match and stay as their own groups: 4 + 4 = 8.
    assert len(groups) == 8
