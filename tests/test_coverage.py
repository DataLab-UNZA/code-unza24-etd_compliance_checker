"""Every catalogue rule must be implemented, manual, or explicitly scheduled.

Ground rule (December 7, 2026): the tool covers ALL of s25, s26 and the programme word
limits. A rule with no code is reported as "not_implemented", never skipped. PENDING lists
what is still to be built and in which session; the test fails if a rule is unaccounted
for, or if PENDING still lists a rule that now has code. test_full_coverage turns red
(strict xfail -> XPASS) the moment PENDING is empty, so the marker must then be removed.
"""

import pytest

from etdcheck.profile import available_profiles, load_profile
from etdcheck.rules import REGISTRY

PENDING: dict[str, int] = {}  # empty since session 10 (DEC-03, LNG-04: rule-based first pass + optional LLM layer)

PROFILES = available_profiles()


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


@pytest.mark.parametrize("profile", PROFILES)
def test_full_coverage(profile):
    prof = load_profile(profile)
    assert all(r.check == "manual" or r.id in REGISTRY for r in prof.rules)


def test_about_page_counts_match_the_profiles():
    """web/src/app/about/counts.json (the About page tables) must equal `etdcheck about-counts` (regenerate it)."""
    import json
    from pathlib import Path

    from etdcheck.cli import about_counts

    shown = json.loads((Path(__file__).parents[1] / "web/src/app/about/counts.json").read_text(encoding="utf-8"))
    assert shown == about_counts(), "About page counts are out of date: python -m etdcheck.cli about-counts > web/src/app/about/counts.json"
    assert [p["profile"] for p in shown["profiles"]] == ["unza-2024", "unza-2015", "unza-2024-proposal"]
