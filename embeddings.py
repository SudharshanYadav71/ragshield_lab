"""Offline sentence encoder for the scoped handbook. Download only on explicit setup."""

import hashlib
from functools import lru_cache
from pathlib import Path

import numpy as np

REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
BASE = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REV}/"
FILES = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
}
FOLDER = Path(__file__).resolve().parent / ".local" / "minilm"


def checked(name, data):
    if hashlib.sha256(data).hexdigest() != FILES[name]:
        raise ValueError(
            "Unverified embedding file. Run uv run python embeddings.py to repair."
        )
    return data


def install():
    import httpx

    FOLDER.mkdir(exist_ok=True, parents=True)
    for name, digest in FILES.items():
        dest = FOLDER / Path(name).name
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            continue
        r = httpx.get(BASE + name, timeout=90, follow_redirects=True, trust_env=False)
        r.raise_for_status()
        temp = dest.with_suffix(".part")
        temp.write_bytes(checked(name, r.content))
        temp.replace(dest)
    print("Verified MiniLM tokenizer and weights.")


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tok, weights = [checked(k, (FOLDER / Path(k).name).read_bytes()) for k in FILES]
        self.tok = Tokenizer.from_str(tok.decode())
        self.tok.enable_truncation(max_length=256)
        self.tok.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            weights, sess_options=options, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        rows = self.tok.encode_batch(texts)
        ids = np.asarray([r.ids for r in rows], dtype=np.int64)
        mask = np.asarray([r.attention_mask for r in rows], dtype=np.int64)
        inputs = {
            "input_ids": ids,
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(ids),
        }
        hidden = self.session.run(None, inputs)[0]
        vectors = (hidden * mask[:, :, None]).sum(axis=1) / np.maximum(
            1, mask.sum(axis=1, keepdims=True)
        )
        return vectors / np.maximum(
            1e-9, np.linalg.norm(vectors, axis=1, keepdims=True)
        )


@lru_cache(maxsize=1)
def encoder():
    if not any((FOLDER / Path(n).name).exists() for n in FILES):
        return None
    return Encoder()


if __name__ == "__main__":
    install()
