"""문장을 벡터로 바꾸는 제공자.

- local: 글자 n-gram을 해시해 만드는 벡터. 외부 키 없이 데모가 돌아간다.
- solar: Upstage Solar 임베딩 API. 의미 검색 품질이 필요할 때 쓴다.

제공자를 바꾸면 `EMBED_DIM`을 맞추고 작품 임베딩을 다시 만들어야 한다.
"""
import hashlib
import math
import re
from typing import Protocol

from app.config import settings


class Embedder(Protocol):
    async def embed_query(self, text: str) -> list[float]: ...

    async def embed_passage(self, text: str) -> list[float]: ...


def hash_embed(text: str, dim: int, ngrams: tuple[int, ...] = (2, 3)) -> list[float]:
    """글자 n-gram 빈도를 부호 있는 해시로 dim 차원에 모으고 길이를 1로 맞춘다."""
    compact = re.sub(r"\s+", " ", text.strip().lower())
    vec = [0.0] * dim
    for n in ngrams:
        for i in range(len(compact) - n + 1):
            gram = compact[i : i + n]
            if " " in gram:
                continue
            h = int.from_bytes(hashlib.blake2b(gram.encode(), digest_size=8).digest(), "big")
            vec[h % dim] += 1.0 if (h >> 63) else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0:
        return vec
    # 빈도 차이를 누그러뜨린 뒤 다시 정규화한다.
    damped = [math.copysign(math.log1p(abs(v)), v) for v in vec]
    norm = math.sqrt(sum(v * v for v in damped))
    return [v / norm for v in damped]


class LocalHashEmbedder:
    def __init__(self, dim: int):
        self.dim = dim

    async def embed_query(self, text: str) -> list[float]:
        return hash_embed(text, self.dim)

    async def embed_passage(self, text: str) -> list[float]:
        return hash_embed(text, self.dim)


class SolarEmbedder:
    BASE_URL = "https://api.upstage.ai/v1"
    QUERY_MODEL = "solar-embedding-1-large-query"
    PASSAGE_MODEL = "solar-embedding-1-large-passage"

    def __init__(self, api_key: str):
        if not api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=solar 에는 UPSTAGE_API_KEY 가 필요합니다")
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(api_key=api_key, base_url=self.BASE_URL)

    async def _embed(self, model: str, text: str) -> list[float]:
        response = await self._client.embeddings.create(model=model, input=[text])
        return response.data[0].embedding

    async def embed_query(self, text: str) -> list[float]:
        return await self._embed(self.QUERY_MODEL, text)

    async def embed_passage(self, text: str) -> list[float]:
        return await self._embed(self.PASSAGE_MODEL, text)


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        if settings.embedding_provider == "solar":
            _embedder = SolarEmbedder(settings.upstage_api_key)
        else:
            _embedder = LocalHashEmbedder(settings.embed_dim)
    return _embedder
