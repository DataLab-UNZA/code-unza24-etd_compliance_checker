"""Every catalogue rule must be implemented, manual, or explicitly scheduled.

Ground rule (December 7, 2026): the tool covers ALL of s25, s26 and the programme word
limits. A rule with no code is reported as "not_implemented", never skipped. PENDING lists
what is still to be built and in which session; the test fails if a rule is unaccounted
for, or if PENDING still lists a rule that now has code. test_full_coverage turns red
(strict xfail -> XPASS) the moment PENDING is empty, so the marker must then be removed.
"""

import pytest

from etdcheck.profile import load_profile
from etdcheck.rules import REGISTRY

PENDING = {
    # session 04: structure detection and dependent rules
    **dict.fromkeys(
        [
            "PRE-01",
            "PRE-02",
            "PRE-04",
            "ABS-02",
            "ABS-03",
            "ABS-04",
            "ABS-05",
            "ABS-06",
            "TXT-01",
            "TXT-02",
            "TXT-03",
            "PAG-06",
            "LEN-01",
            "LNG-07",
            "LNG-09",
            "PRD-04",
        ],
        4,
    ),
    # session 05: fuzzy matching and text rules
    **dict.fromkeys(
        [
            "TTL-01",
            "TTL-02",
            "TTL-04",
            "TTL-05",
            "TTL-06",
            "TTL-07",
            "CPY-01",
            "CPY-02",
            "CPY-04",
            "CPY-05",
            "DEC-01",
            "DEC-02",
            "DEC-04",
            "REF-01",
            "REF-02",
            "REF-03",
            "REF-04",
            "LNG-01",
            "LNG-02",
            "LNG-05",
            "LNG-06",
            "LNG-08",
        ],
        5,
    ),
    # session 08: optional LLM layer (off by default)
    **dict.fromkeys(["DEC-03", "LNG-04"], 8),
}

PROFILES = ["unza-2024"]


@pytest.mark.parametrize("profile", PROFILES)
def test_every_rule_accounted_for(profile):
    prof = load_profile(profile)
    missing = [r.id for r in prof.rules if r.check != "manual" and r.id not in REGISTRY and r.id not in PENDING]
    assert not missing, f"Rules with no implementation and no plan: {missing}"


@pytest.mark.parametrize("profile", PROFILES)
def test_pending_list_is_current(profile):
    ids = {r.id for r in load_profile(profile).rules}
    stale = sorted(r for r in PENDING if r in REGISTRY)
    unknown = sorted(r for r in PENDING if r not in ids)
    assert not stale, f"Implemented now; remove from PENDING: {stale}"
    assert not unknown, f"PENDING lists ids not in the catalogue: {unknown}"


def test_registry_has_no_unknown_rules():
    ids = {r.id for p in PROFILES for r in load_profile(p).rules}
    assert not set(REGISTRY) - ids


@pytest.mark.xfail(strict=True, reason="Full coverage is reached in session 05/08; remove this marker then.")
@pytest.mark.parametrize("profile", PROFILES)
def test_full_coverage(profile):
    prof = load_profile(profile)
    assert all(r.check == "manual" or r.id in REGISTRY for r in prof.rules)
