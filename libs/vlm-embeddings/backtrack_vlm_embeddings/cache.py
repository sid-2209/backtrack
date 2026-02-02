"""
Redis Embedding Cache

Caches embeddings to avoid redundant computation.
"""

from typing import Optional, Any
import hashlib
import json
import logging

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingCache:
    """
    Redis-backed embedding cache with content-addressable storage.
    
    Features:
    - Content-based hashing for deduplication
    - TTL-based expiration
    - Batch get/set operations
    - Optional compression
    """
    
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        prefix: str = "emb:",
        ttl_seconds: int = 86400 * 7,  # 7 days
        compress: bool = True,
    ):
        self.prefix = prefix
        self.ttl_seconds = ttl_seconds
        self.compress = compress
        self._redis = None
        self._redis_url = redis_url
    
    @property
    def redis(self):
        """Lazy connect to Redis."""
        if self._redis is None:
            import redis
            self._redis = redis.from_url(self._redis_url)
            logger.info(f"Connected to Redis: {self._redis_url}")
        return self._redis
    
    def _compute_hash(self, data: bytes) -> str:
        """Compute content hash for cache key."""
        return hashlib.blake2b(data, digest_size=16).hexdigest()
    
    def _make_key(self, content_hash: str, model: str) -> str:
        """Create cache key."""
        return f"{self.prefix}{model}:{content_hash}"
    
    def _serialize(self, embedding: np.ndarray) -> bytes:
        """Serialize embedding to bytes."""
        data = embedding.astype(np.float32).tobytes()
        if self.compress:
            import zlib
            data = zlib.compress(data, level=1)
        return data
    
    def _deserialize(self, data: bytes, dim: int) -> np.ndarray:
        """Deserialize bytes to embedding."""
        if self.compress:
            import zlib
            data = zlib.decompress(data)
        return np.frombuffer(data, dtype=np.float32).reshape(-1)
    
    def get(
        self,
        image_bytes: bytes,
        model: str = "siglip",
        dim: int = 1152,
    ) -> Optional[np.ndarray]:
        """
        Get cached embedding if exists.
        
        Args:
            image_bytes: Raw image bytes
            model: Model identifier
            dim: Expected embedding dimension
        
        Returns:
            Cached embedding or None
        """
        try:
            content_hash = self._compute_hash(image_bytes)
            key = self._make_key(content_hash, model)
            
            data = self.redis.get(key)
            if data:
                logger.debug(f"Cache hit: {key}")
                return self._deserialize(data, dim)
            
            logger.debug(f"Cache miss: {key}")
            return None
        except Exception as e:
            logger.warning(f"Cache get error: {e}")
            return None
    
    def set(
        self,
        image_bytes: bytes,
        embedding: np.ndarray,
        model: str = "siglip",
    ) -> bool:
        """
        Store embedding in cache.
        
        Args:
            image_bytes: Raw image bytes
            embedding: Embedding to cache
            model: Model identifier
        
        Returns:
            True if successful
        """
        try:
            content_hash = self._compute_hash(image_bytes)
            key = self._make_key(content_hash, model)
            
            data = self._serialize(embedding)
            self.redis.setex(key, self.ttl_seconds, data)
            
            logger.debug(f"Cached: {key}")
            return True
        except Exception as e:
            logger.warning(f"Cache set error: {e}")
            return False
    
    def get_batch(
        self,
        image_bytes_list: list[bytes],
        model: str = "siglip",
        dim: int = 1152,
    ) -> list[Optional[np.ndarray]]:
        """Batch get embeddings."""
        try:
            keys = [
                self._make_key(self._compute_hash(b), model)
                for b in image_bytes_list
            ]
            
            values = self.redis.mget(keys)
            results = []
            
            for val in values:
                if val:
                    results.append(self._deserialize(val, dim))
                else:
                    results.append(None)
            
            return results
        except Exception as e:
            logger.warning(f"Batch cache get error: {e}")
            return [None] * len(image_bytes_list)
    
    def set_batch(
        self,
        image_bytes_list: list[bytes],
        embeddings: list[np.ndarray],
        model: str = "siglip",
    ) -> int:
        """Batch set embeddings. Returns count of successful sets."""
        try:
            pipe = self.redis.pipeline()
            
            for img_bytes, emb in zip(image_bytes_list, embeddings):
                content_hash = self._compute_hash(img_bytes)
                key = self._make_key(content_hash, model)
                data = self._serialize(emb)
                pipe.setex(key, self.ttl_seconds, data)
            
            results = pipe.execute()
            return sum(1 for r in results if r)
        except Exception as e:
            logger.warning(f"Batch cache set error: {e}")
            return 0
    
    def stats(self) -> dict:
        """Get cache statistics."""
        try:
            info = self.redis.info("stats")
            keys = self.redis.keys(f"{self.prefix}*")
            return {
                "total_keys": len(keys),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0),
            }
        except Exception:
            return {}
