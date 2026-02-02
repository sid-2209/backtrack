"""
Backtrack Python SDK Client

Main entry point for interacting with Backtrack API.
"""

from typing import Optional
import os

import httpx

from backtrack.config import BacktrackConfig
from backtrack.visual import VisualMemory
from backtrack.video import VideoMemory
from backtrack.attention import AttentionCapture


class BacktrackClient:
    """
    Main Backtrack client for storing and querying VLM memories.
    
    Example:
        client = BacktrackClient(api_key="bt_...")
        
        # Store visual memory
        memory = client.visual.store(
            user_id="user_123",
            visual_content=VisualContent.from_file("image.png"),
            content="Description",
            extract_scene_graph=True
        )
        
        # Query memories
        results = client.visual.query(
            user_id="user_123",
            text="Find similar images"
        )
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        config: Optional[BacktrackConfig] = None,
    ):
        """
        Initialize Backtrack client.
        
        Args:
            api_key: Backtrack API key (or set BACKTRACK_API_KEY env var)
            base_url: Override API base URL
            config: Full configuration object (overrides other params)
        """
        if config:
            self._config = config
        else:
            resolved_api_key = api_key or os.environ.get("BACKTRACK_API_KEY")
            if not resolved_api_key:
                raise ValueError(
                    "API key required. Pass api_key or set BACKTRACK_API_KEY env var."
                )
            
            self._config = BacktrackConfig(
                api_key=resolved_api_key,
                base_url=base_url or "https://api.backtrack.ai/v1",
            )
        
        # Initialize HTTP client
        self._http_client = httpx.Client(
            base_url=self._config.base_url,
            headers={
                "Authorization": f"Bearer {self._config.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "backtrack-python/0.1.0",
            },
            timeout=self._config.timeout,
        )
        
        # Initialize sub-clients
        self._visual: Optional[VisualMemory] = None
        self._video: Optional[VideoMemory] = None
        self._attention: Optional[AttentionCapture] = None
    
    @property
    def visual(self) -> VisualMemory:
        """Access visual memory APIs."""
        if self._visual is None:
            self._visual = VisualMemory(self._http_client, self._config)
        return self._visual
    
    @property
    def video(self) -> VideoMemory:
        """Access video memory APIs."""
        if self._video is None:
            self._video = VideoMemory(self._http_client, self._config)
        return self._video
    
    @property
    def attention(self) -> AttentionCapture:
        """Access attention capture APIs."""
        if self._attention is None:
            self._attention = AttentionCapture(self._http_client, self._config)
        return self._attention
    
    def store(
        self,
        user_id: str,
        content: str,
        metadata: Optional[dict] = None,
    ):
        """Store a text memory (convenience method)."""
        return self._http_client.post(
            "/memories",
            json={
                "user_id": user_id,
                "content": content,
                "metadata": metadata or {},
            },
        ).json()
    
    def query(
        self,
        user_id: str,
        query: str,
        limit: int = 10,
        metadata_filter: Optional[dict] = None,
    ):
        """Query memories (convenience method)."""
        response = self._http_client.post(
            "/memories/query",
            json={
                "user_id": user_id,
                "query": query,
                "limit": limit,
                "metadata_filter": metadata_filter,
            },
        )
        return response.json()
    
    def delete(
        self,
        user_id: str,
        memory_id: str,
    ):
        """Delete a memory."""
        return self._http_client.delete(
            f"/memories/{memory_id}",
            params={"user_id": user_id},
        ).json()
    
    def close(self) -> None:
        """Close the HTTP client."""
        self._http_client.close()
    
    def __enter__(self) -> "BacktrackClient":
        return self
    
    def __exit__(self, *args) -> None:
        self.close()


class AsyncBacktrackClient:
    """
    Async Backtrack client for storing and querying VLM memories.
    
    Example:
        async with AsyncBacktrackClient(api_key="bt_...") as client:
            memory = await client.visual.store(...)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        config: Optional[BacktrackConfig] = None,
    ):
        if config:
            self._config = config
        else:
            resolved_api_key = api_key or os.environ.get("BACKTRACK_API_KEY")
            if not resolved_api_key:
                raise ValueError(
                    "API key required. Pass api_key or set BACKTRACK_API_KEY env var."
                )
            
            self._config = BacktrackConfig(
                api_key=resolved_api_key,
                base_url=base_url or "https://api.backtrack.ai/v1",
            )
        
        self._http_client = httpx.AsyncClient(
            base_url=self._config.base_url,
            headers={
                "Authorization": f"Bearer {self._config.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "backtrack-python/0.1.0",
            },
            timeout=self._config.timeout,
        )
    
    async def close(self) -> None:
        """Close the HTTP client."""
        await self._http_client.aclose()
    
    async def __aenter__(self) -> "AsyncBacktrackClient":
        return self
    
    async def __aexit__(self, *args) -> None:
        await self.close()
