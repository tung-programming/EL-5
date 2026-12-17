"""Offline checks for scripts/sarvam_translation_eval.py (no Sarvam calls)."""
import json

import pytest

from engine.explain_i18n import english_catalog
from scripts import sarvam_translation_eval as ev


def test_mask_roundtrip_keeps_repeated_slots():
    masked, names = ev.mask("You added {operand} on the right, but multiplied by {operand} on the left.")
    assert masked == "You added ⟨N1⟩ on the right, but multiplied by ⟨N2⟩ on the left."
    assert ev.unmask("आपने ⟨N2⟩ … ⟨N1⟩", names) == "आपने {operand} … {operand}"


@pytest.mark.parametrize("output", ["⟨N1⟩ only", "⟨N1⟩ ⟨N1⟩ ⟨N2⟩", "<N1> <N2>", "{ऑपरेंड} ⟨N2⟩"])
def test_unmask_rejects_lost_or_changed_tokens(output):
    assert ev.unmask(output, ["operand", "operand"]) is None


def test_chrf_bounds():
    assert ev.chrf("सही। आपने 5 घटाया।", "सही। आपने 5 घटाया।") == 100
    assert ev.chrf("abc", "xyz") == 0
    assert 0 < ev.chrf("सही। आपने 5 घटाया।", "सही। आपने 5 जोड़ा।") < 100


def test_every_case_fills_its_template():
    english = english_catalog()
    cases = json.loads(ev.CASES.read_text(encoding="utf-8"))["cases"]
    assert len({c["key"] for c in cases}) == len(cases)
    for case in cases:
        template = english[case["key"]]
        assert set(ev.SLOT.findall(template)) == set(case["values"]), case["key"]
        template.format(**case["values"])


def test_failed_placeholder_is_a_fail():
    case = {"key": "valid.add", "values": {"operand": "5"}}
    row = ev.evaluate(case, "hi-IN", {"output": "सही। आपने दोनों पक्षों में जोड़ा।", "seconds": 0.1}, 50)
    assert row["result"] == "fail" and row["placeholders_ok"] is False


# ---- meaning check for low-similarity cases (mocked Sarvam, no network) ----

import httpx  # noqa: E402


def _judge_with(monkeypatch, tmp_path, content):
    monkeypatch.setattr(ev, "CACHE", tmp_path)
    seen = []

    def reply(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client = httpx.Client(base_url="https://api.sarvam.ai", transport=httpx.MockTransport(reply))
    case = {"key": "valid.add", "values": {"operand": "5"}}
    row = ev.evaluate(case, "hi-IN", {"output": "ठीक है। आपने दोनों तरफ ⟨N1⟩ जोड़ा।", "seconds": 0.1}, 99)
    assert row["how"] == "low similarity"
    return ev.judge(client, row, "hi-IN", [0.0, 0.0], offline=False), seen


def test_paraphrase_with_the_same_meaning_passes(monkeypatch, tmp_path):
    row, seen = _judge_with(monkeypatch, tmp_path, '{"verdict": "same_meaning", "reason": "synonyms"}')
    assert row["result"] == "pass" and row["how"] == "same meaning, different wording"
    asked = json.loads(seen[0]["messages"][1]["content"])
    assert asked["CANDIDATE"] == "ठीक है। आपने दोनों तरफ 5 जोड़ा।"
    assert seen[0]["model"] == ev.JUDGE


def test_wrong_meaning_fails_with_the_reason(monkeypatch, tmp_path):
    row, _ = _judge_with(monkeypatch, tmp_path, '{"verdict": "wrong", "reason": "says subtracted"}')
    assert (row["result"], row["how"], row["reason"]) == ("fail", "wrong meaning", "says subtracted")


def test_unreadable_judge_answer_fails(monkeypatch, tmp_path):
    row, _ = _judge_with(monkeypatch, tmp_path, "not json")
    assert (row["result"], row["how"]) == ("fail", "judge error")
