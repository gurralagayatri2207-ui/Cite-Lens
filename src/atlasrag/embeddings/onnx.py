"""Pinned, checksum-verified CPU inference. No remote model code."""

from __future__ import annotations

import hashlib
import ssl
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .base import BgeEmbedder

BGE = "Xenova/bge-small-en-v1.5"
MINILM = "Xenova/ms-marco-MiniLM-L-6-v2"
MODELS = {
    BGE: (
        "ea104dacec62c0de699686887e3f920caeb4f3e3",
        "6c9c6101a956d62dfb5e7190c538226c0c5bb9cb27b651234b6df063ee7dbfe4",
    ),
    MINILM: (
        "a09144355adeed5f58c8ed011d209bf8ee5a1fec",
        "e9d8ebf845c413e981c175bfe49a3bfa9b3dcce2a3ba54875ee5df5a58639fbe",
    ),
}


def artifact(model: str, filename: str, *, download: bool = False) -> str:
    revision, digest = MODELS[model]
    if filename == "tokenizer.json":
        digest = "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"
    dest = Path("data/models") / model / Path(filename).name
    if not dest.exists() and download:
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/{model}/resolve/{revision}/{filename}"
        with urlopen(url, timeout=120, context=ssl.create_default_context()) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"Checksum mismatch for {dest}")
        dest.write_bytes(data)
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Missing or invalid {dest}. Run python -m atlasrag.embeddings.onnx")
    return str(dest)


class Encoder:
    def __init__(self, model: str):
        self.name = model + "-int8"
        self.tokenizer = Tokenizer.from_file(artifact(model, "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            artifact(model, "onnx/model_quantized.onnx"), opts, providers=["CPUExecutionProvider"]
        )

    def predict(self, texts):
        for i in range(0, len(texts), 8):
            encoded = self.tokenizer.encode_batch(texts[i : i + 8])
            values = {
                "input_ids": "ids",
                "attention_mask": "attention_mask",
                "token_type_ids": "type_ids",
            }
            inputs = {
                v.name: np.asarray([getattr(t, values[v.name]) for t in encoded], dtype=np.int64)
                for v in self.session.get_inputs()
            }
            yield self.session.run(None, inputs)[0]


class CpuEmbedder(Encoder):
    semantic = True
    dim = 384

    def __init__(self):
        super().__init__(BGE)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        out = []
        for batch in self.predict(texts):
            cls = batch[:, 0, :]
            out.extend((cls / np.linalg.norm(cls, axis=1, keepdims=True)).tolist())
        return out

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([BgeEmbedder.QUERY_PREFIX + text])[0]


if __name__ == "__main__":
    for model in MODELS:
        for filename in ("tokenizer.json", "onnx/model_quantized.onnx"):
            print(artifact(model, filename, download=True))
