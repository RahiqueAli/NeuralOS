"""Local MiniLM inference. Normalized float32 vectors are stored in SQLite."""

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "runtime"))
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


class Encoder:
    def __init__(self):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        if sys.platform.startswith("linux"):
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
            options.add_session_config_entry("session.intra_op.allow_spinning","0")
        self.model = ort.InferenceSession(
            str(BASE / "models/minilm.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )
        self.tokenizer = Tokenizer.from_file(str(BASE / "models/tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()

    def encode(self, strings):
        if not strings:
            return np.empty((0, 384), dtype=np.float32)
        batches = []
        batch_size = 2 if sys.platform.startswith("linux") else 12
        for i in range(0, len(strings), batch_size):
            items = self.tokenizer.encode_batch(strings[i : i + batch_size])
            ids = np.asarray([t.ids for t in items], dtype=np.int64)
            mask = np.asarray([t.attention_mask for t in items], dtype=np.int64)
            hidden = self.model.run(
                None,
                {
                    "input_ids": ids,
                    "attention_mask": mask,
                    "token_type_ids": np.zeros_like(ids),
                },
            )[0]
            pooled = (hidden * mask[:, :, None]).sum(axis=1)
            pooled /= np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
            batches.append(pooled.astype(np.float32))
        return np.concatenate(batches)

    def rank(self, query, rows):
        if not rows:
            return []
        scores = (
            np.stack([np.frombuffer(row["vec"], np.float32) for row in rows])
            @ self.encode([query])[0]
        )
        return sorted(zip(scores, rows), key=lambda x: -x[0])
