from types import SimpleNamespace
from unittest.mock import Mock
import os

import pytest
import torch

from ..common import LANGUAGES, ROOT
from ..models.base import TranslationModel
from ..models.nllb import NLLB
from ..scripts.run_benchmark import measure, remaining, check_smoke


def adapter():
    return NLLB(SimpleNamespace(model_path=ROOT, device="cpu", precision="fp32", num_beams=5,
                                max_new_tokens=256))


@pytest.mark.parametrize("language,token", [("kannada",256083),("hindi",256068)])
def test_generate(language, token):
    model = adapter()
    assert isinstance(model, TranslationModel)
    model.ids = {LANGUAGES[language]:token}
    model.model, model.tokenizer = Mock(), Mock()
    model.model.config.max_position_embeddings = 1024
    model.tokenizer.return_value.input_ids.shape = (1,5)
    model.tokenizer.return_value.to.return_value = {}
    model.tokenizer.eos_token_id = 2
    model.tokenizer.decode.return_value = "mock"
    model.model.generate.return_value = torch.tensor([[2,token,3,2]])
    assert model.translate("test", language) == "mock"
    assert model.model.generate.call_args.kwargs["forced_bos_token_id"] == token
    model.model.generate.return_value = torch.tensor([[2,token,3]])
    with pytest.raises(ValueError, match="Truncated"):
        model.translate("test", language)
    with pytest.raises(ValueError):
        model.translate("test","eng_Latn")
    model.tokenizer.return_value.input_ids.shape = (1,513)
    with pytest.raises(ValueError, match="512"):
        model.translate("test", language)
    model.unload()


@pytest.mark.parametrize("exc,status", [(RuntimeError(),"failed"), (TimeoutError(),"timeout")])
def test_failed_checkpoint(exc, status):
    m = Mock()
    m.batch.side_effect = exc
    samples = [dict(sample_id="A",english_text="A",category="test")]
    meta = dict(model="mock", model_revision="test", device="cpu", precision="fp32", generation={})
    rows = list(measure(m,samples,"hindi",meta))
    assert rows[0]["status"]==status
    assert remaining(samples,rows,"hindi",True)==[]
    assert remaining(samples,rows,"kannada",True)==samples
    with pytest.raises(ValueError):
        remaining(samples,rows,"hindi",False)


def test_missing_smoke(tmp_path):
    with pytest.raises(FileNotFoundError):
        check_smoke(tmp_path, {})


@pytest.mark.skipif(not os.getenv("NLLB_TEST_PATH"), reason="Opt in with NLLB_TEST_PATH")
def test_real_model():
    model = adapter()
    model.path = os.environ["NLLB_TEST_PATH"]
    model.device = "cuda"
    model.dtype = torch.float16
    try:
        model.load()
        for lang in LANGUAGES:
            assert model.translate("Add five to both sides.",lang)
    finally:
        model.unload()
