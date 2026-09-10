"""FAISS vector indexer for recipe search (CPU-only, with jieba Chinese tokenization)."""
from __future__ import annotations
import json
import logging
import hashlib
import re
from pathlib import Path
from typing import Optional

import numpy as np
import faiss

logger = logging.getLogger(__name__)

# 尝试导入 jieba，失败则回退到空格分词
try:
    import jieba
    _USE_JIEBA = True
    logger.info("jieba loaded, using Chinese tokenization for FAISS")
except ImportError:
    _USE_JIEBA = False
    logger.warning("jieba not installed, falling back to space-based tokenization")


class FaissIndexer:
    """Build and query a FAISS index over recipe texts.

    Uses simple hash-based TF-IDF features. When jieba is available, Chinese
    text is segmented before hashing to dramatically improve recall quality.
    """

    # 预编译正则：移除标点/空格/分隔符
    _PUNCT_RE = re.compile(r"[^\w\s\u4e00-\u9fff]", re.UNICODE)

    def __init__(self, index_path: str) -> None:
        self.index_path = Path(index_path)
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.dim: int = 256  # hash trick dimension
        self._index: Optional[faiss.IndexIDMap] = None
        self._metadata: dict[int, dict] = {}
        self._loaded = False
        self._vocab: dict[str, int] = {}
        self._vocab_size: int = 10000

    @staticmethod
    def _segment_text(text: str) -> list[str]:
        """Tokenize text: jieba for Chinese, whitespace for others."""
        text = text.lower()
        if _USE_JIEBA:
            # jieba 分词，过滤纯数字和短词
            tokens = [t.strip() for t in jieba.cut(text) if t.strip()]
            # 过滤纯数字 token
            tokens = [t for t in tokens if not re.fullmatch(r"\d+", t)]
            return tokens
        else:
            # 回退：按空白 + 中文边界分词
            tokens = re.findall(r"[\w\u4e00-\u9fff]+", text)
            return [t for t in tokens if len(t) > 0]

    @staticmethod
    def _text_to_features(text: str, vocab_size: int = 10000, dim: int = 256) -> np.ndarray:
        """Hash-based feature extraction with Chinese tokenization support."""
        vec = np.zeros(dim, dtype=np.float32)
        words = FaissIndexer._segment_text(text)
        for w in words:
            h = int(hashlib.md5(w.encode()).hexdigest(), 16) % dim
            vec[h] += 1.0
        # L2 normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec

    def _encode_batch(self, texts: list[str]) -> np.ndarray:
        """Encode a batch of texts into feature vectors."""
        embs = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            embs[i] = self._text_to_features(t, self.dim)
        faiss.normalize_L2(embs)
        return embs

    def rebuild(self, recipes: list[dict]) -> None:
        """Rebuild the FAISS index from scratch."""
        if not recipes:
            logger.warning("No recipes to rebuild index")
            return
        try:
            self._metadata.clear()
            texts = [self._recipe_to_text(r) for r in recipes]
            for i, r in enumerate(recipes):
                self._metadata[i] = r
            embs = self._encode_batch(texts)
            self.dim = embs.shape[1]
            self._index = faiss.IndexIDMap(faiss.IndexFlatIP(self.dim))
            ids = np.arange(len(recipes), dtype=np.int64)
            self._index.add_with_ids(embs, ids)
            self._persist(recipes)
            logger.info(f"FAISS index rebuilt with {len(recipes)} recipes")
        except Exception as e:
            logger.error(f"Failed to rebuild FAISS index: {e}")
            raise

    @staticmethod
    def _recipe_to_text(r: dict) -> str:
        """Convert recipe dict to searchable text."""
        parts = [
            r.get("name", ""),
            " ".join(r.get("ingredients", [])),
            r.get("steps", ""),
            " ".join(r.get("tags", [])),
            r.get("cuisine", ""),
            r.get("category", ""),
        ]
        nutr = r.get("nutrition", {})
        if nutr.get("calories"):
            parts.append(f"热量{nutr['calories']}千卡")
        if nutr.get("protein"):
            parts.append(f"蛋白质{nutr['protein']}克")
        return " ".join(filter(None, parts))

    def _persist(self, recipes: list[dict]) -> None:
        """Save index and metadata to disk."""
        try:
            idx_file = self.index_path / "index.faiss"
            meta_file = self.index_path / "metadata.json"
            if self._index is not None:
                faiss.write_index(self._index, str(idx_file))
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(recipes, f, ensure_ascii=False, indent=2)
            logger.info(f"FAISS index persisted to {idx_file}")
        except Exception as e:
            logger.error(f"Failed to persist FAISS index: {e}")
            raise

    def load(self) -> bool:
        """Load index from disk if exists."""
        try:
            idx_file = self.index_path / "index.faiss"
            meta_file = self.index_path / "metadata.json"
            if not idx_file.exists() or not meta_file.exists():
                logger.info("FAISS index files not found, will rebuild")
                return False
            self._index = faiss.read_index(str(idx_file))
            with open(meta_file, encoding="utf-8") as f:
                recipes = json.load(f)
            self._metadata = {i: r for i, r in enumerate(recipes)}
            self.dim = self._index.d
            self._loaded = True
            logger.info(f"FAISS index loaded from disk ({len(recipes)} vectors)")
            return True
        except Exception as e:
            logger.error(f"Failed to load FAISS index: {e}")
            return False

    def search(self, query: str, top_k: int = 20) -> list[tuple[float, int, dict]]:
        """Search for similar recipes."""
        if self._index is None or not self._loaded:
            return []
        try:
            k = min(top_k, self._index.ntotal)
            if k == 0:
                return []
            q = self._encode_batch([query])
            scores, ids = self._index.search(q, k)
            results = []
            for score, idx in zip(scores[0], ids[0]):
                if idx == -1:
                    continue
                recipe = self._metadata.get(int(idx))
                if recipe:
                    results.append((float(score), int(idx), recipe))
            return results
        except Exception as e:
            logger.error(f"Failed to search FAISS index: {e}")
            return []

    def get_recipe_by_idx(self, idx: int) -> Optional[dict]:
        """Get recipe by index."""
        return self._metadata.get(idx)


_instance: Optional[FaissIndexer] = None


def get_faiss() -> FaissIndexer:
    """Get or create global FAISS indexer instance."""
    global _instance
    if _instance is None:
        from ..core.config import settings
        _instance = FaissIndexer(settings.FAISS_INDEX_PATH)
    return _instance
