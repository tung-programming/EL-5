"""Offline checks for the experiment used to choose translation and speech models."""

import base64
from collections import Counter
import json
import sys

import httpx
import pytest

from scripts import i18n_spike as spike


def test_corpus_covers_templates_terms_and_whole_trees():
    templates, samples, trees = spike.corpus()
    assert len(set(templates)) == 38
    assert len(set(samples)) == 30
    assert len(trees) == len(spike.ALL_FIXTURES)
    assert set(samples) <= {s for tree in trees for s in tree}
    assert all(any(term in s.lower() for s in samples)
               for term in ("coefficient", "constant term", "exponent", "denominator"))
    jobs = list(spike.trials((templates, samples, trees), {}, "all"))
    for lang in spike.TERMS:
        assert {j.model for j in jobs if j.lang == lang} == set(spike.MODELS) | set(spike.SPEAKERS)
        for group in ("tree_raw", "tree_masked"):
            assert sum(j.group == group and j.lang == lang for j in jobs) == len(trees)


def test_listening_passages_repeat_all_six_expressions_for_each_voice():
    jobs = list(spike.trials(([], [], []), {}, "passages"))
    assert {(j.lang, j.model) for j in jobs} == {(l, m) for l in spike.TERMS for m in spike.SPEAKERS}
    for job in jobs:
        path, body = job.request()
        assert path == "/text-to-speech"
        assert all(body["text"].count(expr) == 2 for expr in spike.MATHS)


def test_math_and_placeholder_metrics_allow_reordering_and_preserve_multiplicity():
    assert spike.masked("−10/3, 2.5, .25") == "⟨N1⟩, ⟨N2⟩, ⟨N3⟩"
    assert spike.numbers("–१०/३ २.५ २.५") == Counter({"-10/3": 1, "2.5": 2})
    source = "{operand} {operand} ⟨N1⟩ 5 2.5"
    target = "२.५ ⟨N1⟩ ५ {operand} {operand}"
    assert spike.evaluate(source, target, {})["numbers_ok"]
    assert spike.evaluate(source, target, {})["tokens_ok"]
    assert not spike.evaluate(source, target[:-9], {})["tokens_ok"]
    assert not spike.evaluate(source, target.replace("५", "९"), {})["numbers_ok"]
    assert spike.evaluate("Equation", "समीकरण", {})["tokens_ok"] is None


@pytest.mark.parametrize("model", spike.MODELS)
def test_translate_request_record_and_resume(model, tmp_path):
    requests = []

    def reply(request):
        requests.append(request)
        body = json.loads(request.content)
        assert body["model"] == model
        if model == "sarvam-105b":
            assert body["reasoning_effort"] is None
            assert body["response_format"]["json_schema"]["strict"]
            data = {"choices": [{"message": {"content": json.dumps({"s0": "गुणांक ३"})}}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 5}}
        else:
            assert body["numerals_format"] == "international"
            assert body["mode"] == ("code-mixed" if model == "mayura:v1" else "formal")
            data = {"translated_text": "गुणांक ३"}
        return httpx.Response(200, json=data)

    job = spike.Trial("hi-IN", model, "raw", "1", {"s0": "Coefficient 3"})
    with httpx.Client(base_url="https://test.invalid", transport=httpx.MockTransport(reply)) as client:
        record = spike.measure(client, job, tmp_path, [0.0])
        assert spike.measure(client, job, tmp_path, [0.0]) == record
    assert len(requests) == 1
    report = spike.summarize([record])[f"hi-IN/{model}/raw"]
    assert report["numbers_ok"] == report["glossary"] == {"passed": 1, "eligible": 1}
    assert report["english_terms"]["passed"] == 0


def test_missing_chat_id_is_recorded_as_failure(tmp_path):
    def partial(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"s1":"x"}'}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1}})

    job = spike.Trial("kn-IN", "sarvam-105b", "tree_masked", "1", {"s0": "⟨N1⟩", "s1": "x"})
    with httpx.Client(base_url="https://test.invalid", transport=httpx.MockTransport(partial)) as client:
        record = spike.measure(client, job, tmp_path, [0.0])
    report = spike.summarize([record])["kn-IN/sarvam-105b/tree_masked"]
    assert report["missing_or_extra_ids"] == report["empty_fields"] == 1
    assert report["tokens_ok"] == {"passed": 0, "eligible": 1}


def test_speech_with_dictionary_is_a_separate_recording(tmp_path):
    def speech(request):
        body = json.loads(request.content)
        assert body["language_code"] == "kn-IN" and body["output_audio_codec"] == "mp3"
        assert "enable_preprocessing" not in body
        return httpx.Response(200, json={"audios": [base64.b64encode(b"mock audio").decode()]})

    jobs = list(spike.trials(([], [], []), {"SARVAM_DICT_KN": "p_example"}, "speech"))
    samples = [j for j in jobs if j.lang == "kn-IN" and j.sample == "0" and j.model == "bulbul:v3"]
    assert [j.request()[1].get("dict_id") for j in samples] == [None, "p_example"]
    with httpx.Client(base_url="https://test.invalid", transport=httpx.MockTransport(speech)) as client:
        for job in samples:
            record = spike.measure(client, job, tmp_path, [0.0])
            assert (tmp_path / record["audio"]).read_bytes() == b"mock audio"
    assert len(list(tmp_path.glob("*.mp3"))) == 2


def test_rate_limit_resumes_without_caching_an_error(tmp_path):
    job = spike.Trial("hi-IN", spike.MODELS[0], "raw", "0", {"s0": "x"})
    with httpx.Client(base_url="https://test.invalid",
                      transport=httpx.MockTransport(lambda _: httpx.Response(429))) as client:
        with pytest.raises(httpx.HTTPStatusError):
            spike.measure(client, job, tmp_path, [0.0])
    assert not list(tmp_path.iterdir())


def test_tree_timeout_counts_as_lost_fields_and_unknown_cost(tmp_path):
    def timeout(request):
        raise httpx.ReadTimeout("fixture timed out", request=request)

    job = spike.Trial("kn-IN", "sarvam-105b", "tree_masked", "1", {"s0": "⟨N1⟩ x"})
    with httpx.Client(base_url="https://test.invalid", transport=httpx.MockTransport(timeout)) as client:
        record = spike.measure(client, job, tmp_path, [0.0])
    report = spike.summarize([record])["kn-IN/sarvam-105b/tree_masked"]
    assert report["read_timeouts"] == report["unpriced_calls"] == report["empty_fields"] == 1
    assert report["estimated_inr_per_request"] is None
    assert report["tokens_ok"] == {"passed": 0, "eligible": 1}


def test_offline_report_requires_every_recording(monkeypatch, tmp_path):
    job = spike.Trial("kn-IN", "bulbul:v3", "speech", "0", {"s0": "x = 3"})
    dest = spike.record_file(job, tmp_path)
    record = {"sample": "0", "group": "speech", "lang": job.lang, "model": job.model,
              "audio": "sample.mp3", "text": "x = 3", "dictionary": "", "estimated_inr": .015, "seconds": .5}
    spike.save_json(dest, record)
    monkeypatch.setattr(spike, "CACHE", tmp_path)
    monkeypatch.setattr(spike, "settings", lambda: {})
    monkeypatch.setattr(spike, "corpus", lambda: ([], [], [["x"]]))
    monkeypatch.setattr(spike, "trials", lambda *_: [job])
    monkeypatch.setattr(sys, "argv", ["spike", "--report", "--section", "speech"])
    with pytest.raises(SystemExit) as error:
        spike.main()
    assert error.value.code == 1
    (tmp_path / "sample.mp3").write_bytes(b"mock audio")
    spike.main()
    assert 'src="sample.mp3"' in (tmp_path / "listen.html").read_text(encoding="utf-8")
    summary = json.loads((tmp_path / "summary-speech.json").read_text(encoding="utf-8"))
    assert summary["groups"]["kn-IN/bulbul:v3/speech"]["requests"] == 1


@pytest.mark.parametrize(("passes", "p95", "mask", "model"), [
    (19, 1.5, True, "sarvam-105b"),
    (19, 1.51, True, "sarvam-translate:v1"),
    (18, 2.0, False, "sarvam-translate:v1"),
])
def test_explorer_decision_thresholds(passes, p95, mask, model):
    groups = {
        "kn-IN/sarvam-translate:v1/masked": {"tokens_ok": {"passed": passes, "eligible": 20}},
        "kn-IN/sarvam-105b/tree_masked": {"tokens_ok": {"passed": 19, "eligible": 20}, "p95_s": p95},
        "kn-IN/sarvam-105b/tree_raw": {"p95_s": p95},
    }
    decision = spike.decision_rows(groups)["kn-IN"]
    assert decision["mask_explorer_numbers"] is mask
    assert decision["explorer_translation_model"] == model
