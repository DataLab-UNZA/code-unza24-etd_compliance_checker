"""Session 10: the unza-2015 profile, re-checking against another edition, DEC-03 / LNG-04 and the optional LLM layer."""

from __future__ import annotations

from pathlib import Path

import pytest
from builder import Spec, build

from etdcheck.engine import check_file, translate_clauses
from etdcheck.llm import LLMClient
from etdcheck.profile import available_profiles, load_profile
from etdcheck.rules.textread import _bantu_like, _english, _known

SAMPLES = Path(__file__).parents[1] / "samples"


def test_both_editions_load_and_share_rule_ids():
    assert available_profiles() == ["unza-2015", "unza-2024", "unza-2024-proposal"]
    p15, p24 = load_profile("unza-2015"), load_profile("unza-2024")
    assert (p15.short, p24.short) == ("March 2015", "February 2024")
    assert len(p15.rules) == 50 and len(p24.rules) == 60
    ids15, ids24 = {r.id for r in p15.rules}, {r.id for r in p24.rules}
    assert ids15 < ids24  # 2015 only drops rules; shared ids mean the same requirement
    assert ids24 - ids15 == {"TTL-01", "TTL-03", "TTL-04", "CPY-02", "CPY-03", "CPY-04", "CPY-05", "ABS-02", "ABS-03", "TXT-03"}
    assert all(r.clause.startswith(("26", "Appendix")) for r in p15.rules)
    assert p15.rule("DEC-04").severity == "error" and p24.rule("DEC-04").severity == "info"
    assert p15.rule("LEN-01").params["ranges"]["phd"] == [0, 100000]


def test_message_clauses_are_translated():
    m = load_profile("unza-2015").message_clauses
    assert translate_clauses("25.1(c) asks ...; 25.1 order; 25.5(d)", m) == "26.2(c) asks ...; 26.2 order; 26.6.4"
    assert translate_clauses("about 25.4 mm", {}) == "about 25.4 mm"  # 2024: untouched


def test_2015_profile_on_a_synthetic_thesis(tmp_path):
    rep = check_file(build(tmp_path / "t.pdf", Spec()), "unza-2015", "taught_masters")
    by = {r.rule: r for r in rep.results}
    assert rep.profile == "unza-2015" and len(rep.results) == 50
    assert not [r.rule for r in rep.results if r.status in ("engine_error", "not_implemented")]
    assert "25." not in " ".join(r.message for r in rep.results if r.rule.startswith(("PRE", "DEC", "LNG")))
    assert by["DEC-04"].status == "fail"  # the synthetic thesis has no Certificate of Approval; required in 2015
    assert "limit of 60,000" in by["LEN-01"].message


@pytest.mark.skipif(not (SAMPLES / "unza-9016.pdf").exists(), reason="samples/ not fetched")
def test_2015_rules_on_a_real_thesis():
    rep = check_file(SAMPLES / "unza-9016.pdf", "unza-2015", "masters_monograph")
    by = {r.rule: r for r in rep.results}
    assert by["DEC-04"].status == "pass"  # Certificate of Approval on page iv with statement and signature spaces
    assert by["CPY-01"].status == "pass"  # any copyright declaration ("© Peter M.Musonda,2024")
    assert by["TTL-07"].status == "fail"  # "UNIVERSITY OF ZAMBIA" without THE (session 12: 26.2(a)(vi))
    assert by["PRE-01"].status == "pass"
    assert by["LNG-04"].status == "warning" and "makalanguzu" in by["LNG-04"].message  # a Tonga word in roman type


def test_bantu_shape_and_british_spelling():
    assert _bantu_like("makalanguzu") and _bantu_like("chitenge") and _bantu_like("nshima")
    assert not _bantu_like("transformative") and not _bantu_like("metronidazole") and not _bantu_like("streamflow")
    spell = _english()
    assert _known(spell, "favourable") and _known(spell, "analysed") and _known(spell, "organisational")


class Recorded(LLMClient):
    """An LLMClient that answers from a recording instead of the network."""

    def __init__(self, answer: str):
        super().__init__(base_url="http://recorded", model="qwen3:8b")
        self.answer = answer

    def _post(self, payload):
        self.last = payload
        return {"choices": [{"message": {"content": self.answer}}]}


def test_llm_client_parses_json_after_thinking():
    c = Recorded('<think>hmm</think>\n{"non_english": ["chitenge"]}')
    assert c.ask_json("s", "u") == {"non_english": ["chitenge"]}
    assert c.last["temperature"] == 0 and c.calls[0]["model"] == "qwen3:8b"
    assert LLMClient.from_spec("http://localhost:11434#llama3.1:8b").model == "llama3.1:8b"
    with pytest.raises(ValueError):
        LLMClient.from_spec("qwen3:8b")


@pytest.mark.skipif(not (SAMPLES / "unza-9016.pdf").exists(), reason="samples/ not fetched")
def test_llm_second_opinion_filters_lng04():
    llm = Recorded('{"non_english": ["makalanguzu"]}')
    rep = check_file(SAMPLES / "unza-9016.pdf", "unza-2024", "masters_monograph", only={"LNG-04"}, llm=llm)
    (r,) = rep.results
    assert r.measured["method"] == "llm" and r.measured["flagged"] == ["makalanguzu"]
    assert r.message.startswith("Non-English words") and "natsave" not in r.message
    assert any("qwen3:8b" in n for n in rep.notes)


def test_dec03_not_applicable_without_published_work(tmp_path):
    rep = check_file(build(tmp_path / "t.pdf", Spec()), "unza-2024", "taught_masters", only={"DEC-03"})
    assert rep.results[0].status == "na"


def test_web_service_never_uses_an_llm():
    import inspect

    from etdcheck import worker

    assert "llm" not in inspect.getsource(worker).lower()
