import gc

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from ..common import LANGUAGES, digest
from .base import TranslationModel

REPO = "facebook/nllb-200-distilled-600M"
WEIGHT_HASH = "c266c2cfd19758b6d09c1fc31ecdf1e485509035f6b51dfe84f1ada83eefcc42"


def inspect_files(path):
    files = ["pytorch_model.bin", "config.json", "tokenizer_config.json", "tokenizer.json",
             "special_tokens_map.json", "sentencepiece.bpe.model", "generation_config.json"]
    for name in files:
        if not (path / name).is_file() or not (path / name).stat().st_size:
            raise FileNotFoundError(path / name)
    hashes = {name: digest(path / name) for name in files}
    if hashes[files[0]] != WEIGHT_HASH:
        raise ValueError("Unexpected or incomplete NLLB-600M weights. Check --model-path.")
    return dict(model=REPO, model_revision=WEIGHT_HASH, files=hashes,
                model_size_mb=sum((path / n).stat().st_size for n in files) / 2**20)


class NLLB(TranslationModel):
    def __init__(self, args):
        self.path = args.model_path
        self.device = args.device
        self.dtype = torch.float16 if args.precision == "fp16" else torch.float32
        self.generation = dict(num_beams=args.num_beams, max_new_tokens=args.max_new_tokens,
                               do_sample=False, forced_eos_token_id=None)

    def load(self):
        if self.device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable. Check PyTorch or explicitly choose --device cpu --precision fp32.")
        self.tokenizer = AutoTokenizer.from_pretrained(self.path, src_lang="eng_Latn", local_files_only=True)
        self.ids = {}
        for code in ["eng_Latn", *LANGUAGES.values()]:
            token = self.tokenizer.convert_tokens_to_ids(code)
            if token in (None, self.tokenizer.unk_token_id) or self.tokenizer.convert_ids_to_tokens(token) != code:
                raise ValueError(f"Unrecognized language token {code}")
            self.ids[code] = token
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            self.path, local_files_only=True, use_safetensors=False, dtype=self.dtype
        ).to(self.device).eval()

    def batch(self, texts, target_language):
        code = LANGUAGES.get(target_language, target_language)
        if code not in LANGUAGES.values():
            raise ValueError("Only Kannada and Hindi are supported.")
        inputs = self.tokenizer(texts, return_tensors="pt", padding=True, truncation=False)
        if inputs.input_ids.shape[1] > min(512, self.model.config.max_position_embeddings):
            raise ValueError("Source exceeds NLLB research limit of 512 tokens.")
        with torch.inference_mode():
            outputs = self.model.generate(**inputs.to(self.device),
                                          forced_bos_token_id=self.ids[code], **self.generation)
        return [(self.tokenizer.decode(row, skip_special_tokens=True),
                 self.tokenizer.eos_token_id not in row[1:]) for row in outputs.tolist()]

    def translate(self, text, target_language):
        text, truncated = self.batch([text], target_language)[0]
        if truncated:
            raise ValueError("Truncated generation. Increase --max-new-tokens.")
        return text

    def unload(self):
        self.model = self.tokenizer = None
        gc.collect()
        if self.device == "cuda":
            torch.cuda.empty_cache()
