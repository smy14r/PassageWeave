from bisect import bisect_right
from pathlib import Path

import numpy as np

from passageweave.chunking import Chunk
from passageweave.vector_storage import VectorRecord


MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DEFAULT_MODEL_CACHE = Path(".passageweave/models")
_MODEL_FILES = [
    "modules.json",
    "config_sentence_transformers.json",
    "sentence_bert_config.json",
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
    "1_Pooling/config.json",
]


def _model_snapshot(cache_directory: Path, *, download: bool) -> Path:
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    try:
        snapshot = snapshot_download(
            repo_id=MODEL_ID,
            revision=MODEL_REVISION,
            cache_dir=cache_directory,
            allow_patterns=_MODEL_FILES,
            local_files_only=not download,
            token=False,
        )
    except LocalEntryNotFoundError as error:
        raise FileNotFoundError(
            "Embedding model is not provisioned. Run 'python -m passageweave "
            f"setup-model --cache-dir \"{cache_directory}\"' with network access."
        ) from error
    if not isinstance(snapshot, str):
        raise RuntimeError("Model provisioning did not return a snapshot directory.")
    directory = Path(snapshot)
    missing = [name for name in _MODEL_FILES if not (directory / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Embedding model snapshot is incomplete: {', '.join(missing)}. "
            "Rerun 'python -m passageweave setup-model' with the same --cache-dir."
        )
    return directory


def setup_model(cache_directory: Path = DEFAULT_MODEL_CACHE) -> Path:
    """Explicitly download the pinned model's PyTorch/tokenizer artifacts."""
    return _model_snapshot(cache_directory, download=True)


class EmbeddingModel:
    """Local-only MiniLM encoding with token-bounded passage windows."""

    def __init__(self, cache_directory: Path = DEFAULT_MODEL_CACHE) -> None:
        directory = _model_snapshot(cache_directory, download=False)
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(
            str(directory),
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            token=False,
            model_kwargs={"use_safetensors": True},
        )
        self.dimension = self._model.get_embedding_dimension()
        self.max_tokens = self._model.max_seq_length
        self._tokenizer = self._model.tokenizer
        if self.dimension != 384 or self.max_tokens != 256:
            raise ValueError("The provisioned model does not match the pinned MiniLM contract.")
        if not self._tokenizer.is_fast:
            raise ValueError("Passage windowing requires a tokenizer with character offsets.")

    @property
    def signature(self) -> dict[str, str | int | bool]:
        return {
            "model_id": MODEL_ID,
            "model_revision": MODEL_REVISION,
            "dimension": self.dimension,
            "max_tokens": self.max_tokens,
            "normalized": True,
            "preprocessing_version": 1,
        }

    def _token_count(self, text: str) -> int:
        return len(self._tokenizer.encode(
            text, add_special_tokens=True, truncation=False, verbose=False
        ))

    def chunk_windows(self, chunk: Chunk) -> list[str]:
        """Repeat heading context while covering the original body without gaps."""
        if not chunk.content.strip():
            raise ValueError("Cannot embed an empty or whitespace-only passage.")
        prefix = " / ".join(chunk.heading_path)
        prefix = f"{prefix}\n\n" if prefix else ""
        budget = self.max_tokens - self._token_count(prefix)
        if budget <= 0:
            raise ValueError("Heading context leaves no token budget for passage content.")
        tokens = self._tokenizer(
            chunk.content,
            add_special_tokens=False,
            truncation=False,
            return_offsets_mapping=True,
            verbose=False,
        )
        offsets = tokens["offset_mapping"]
        ends = [end for _, end in offsets]
        start = 0
        windows: list[str] = []
        while start < len(chunk.content):
            token_start = bisect_right(ends, start)
            next_token = token_start + budget
            end = (
                offsets[next_token][0]
                if next_token < len(offsets)
                else len(chunk.content)
            )
            # Retokenizing a slice can change boundary tokens; verify the actual input.
            while (
                end > start
                and self._token_count(prefix + chunk.content[start:end]) > self.max_tokens
            ):
                end -= 1
            if end <= start:
                raise ValueError("Heading context leaves insufficient space for a content window.")
            windows.append(prefix + chunk.content[start:end])
            start = end
        return windows

    def _encode(self, texts: list[str]) -> list[tuple[float, ...]]:
        vectors = self._model.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
            convert_to_tensor=False,
            normalize_embeddings=True,
        )
        if (
            not isinstance(vectors, np.ndarray)
            or vectors.shape != (len(texts), self.dimension)
            or not np.isfinite(vectors).all()
            or np.any(np.linalg.norm(vectors, axis=1) == 0)
        ):
            raise RuntimeError("Embedding model returned invalid vectors.")
        return [tuple(float(value) for value in vector) for vector in vectors]

    def encode_query(self, query: str) -> tuple[float, ...]:
        if not query.strip():
            raise ValueError("Query must not be empty or whitespace-only.")
        if self._token_count(query) > self.max_tokens:
            raise ValueError(f"Query exceeds the model limit of {self.max_tokens} tokens.")
        return self._encode([query])[0]

    def embed_chunk(self, chunk_id: int, chunk: Chunk) -> list[VectorRecord]:
        if isinstance(chunk_id, bool) or not isinstance(chunk_id, int) or chunk_id <= 0:
            raise ValueError("chunk_id must be a positive integer.")
        vectors = self._encode(self.chunk_windows(chunk))
        return [
            VectorRecord(f"chunk-{chunk_id}:window-{index}", chunk_id, vector)
            for index, vector in enumerate(vectors)
        ]
