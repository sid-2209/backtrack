"""
Backtrack Memory Classes for LlamaIndex

Persistent memory with visual context.
"""

from typing import Any, Dict, List, Optional

from llama_index.core.memory import BaseMemory
from llama_index.core.bridge.pydantic import Field, PrivateAttr
from llama_index.core.llms import ChatMessage, MessageRole

from backtrack import BacktrackClient


class BacktrackChatMemory(BaseMemory):
    """
    Chat memory backed by Backtrack.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackChatMemory
        from llama_index.core.chat_engine import SimpleChatEngine
        
        memory = BacktrackChatMemory(
            api_key="bt_...",
            user_id="user_123",
        )
        
        chat_engine = SimpleChatEngine.from_defaults(
            memory=memory,
        )
        ```
    """
    
    api_key: str = Field(description="Backtrack API key")
    user_id: str = Field(description="User ID")
    session_id: Optional[str] = Field(default=None)
    max_messages: int = Field(default=20)
    
    _client: BacktrackClient = PrivateAttr()
    _messages: List[ChatMessage] = PrivateAttr(default_factory=list)
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        session_id: Optional[str] = None,
        max_messages: int = 20,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self.session_id = session_id
        self.max_messages = max_messages
        self._client = BacktrackClient(api_key=api_key)
        self._messages = []
        self._load_history()
    
    def _load_history(self) -> None:
        """Load chat history from Backtrack."""
        try:
            history = self._client.query(
                user_id=self.user_id,
                query="",
                limit=self.max_messages,
                metadata_filter={"session_id": self.session_id} if self.session_id else None,
            )
            
            for mem in reversed(history.results):
                if mem.content.startswith("User:"):
                    parts = mem.content.split("\nAssistant:", 1)
                    if len(parts) == 2:
                        self._messages.append(ChatMessage(
                            role=MessageRole.USER,
                            content=parts[0].replace("User:", "").strip(),
                        ))
                        self._messages.append(ChatMessage(
                            role=MessageRole.ASSISTANT,
                            content=parts[1].strip(),
                        ))
        except Exception:
            pass  # Start fresh if loading fails
    
    @classmethod
    def class_name(cls) -> str:
        return "BacktrackChatMemory"
    
    def get(self, **kwargs) -> List[ChatMessage]:
        """Get chat history."""
        return self._messages[-self.max_messages:]
    
    def get_all(self) -> List[ChatMessage]:
        """Get all messages."""
        return self._messages
    
    def put(self, message: ChatMessage) -> None:
        """Add a message to memory."""
        self._messages.append(message)
        
        # Persist pairs to Backtrack
        if len(self._messages) >= 2:
            last_two = self._messages[-2:]
            if (last_two[0].role == MessageRole.USER and 
                last_two[1].role == MessageRole.ASSISTANT):
                self._client.store(
                    user_id=self.user_id,
                    content=f"User: {last_two[0].content}\nAssistant: {last_two[1].content}",
                    metadata={
                        "type": "chat",
                        "session_id": self.session_id,
                    },
                )
    
    def set(self, messages: List[ChatMessage]) -> None:
        """Set messages."""
        self._messages = messages
    
    def reset(self) -> None:
        """Reset memory."""
        self._messages = []


class BacktrackVisualMemory(BaseMemory):
    """
    Visual memory that stores images and scene graphs.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackVisualMemory
        
        memory = BacktrackVisualMemory(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Add visual context
        memory.add_visual_context(image_bytes, "Dashboard showing metrics")
        
        # Query for relevant visuals
        visuals = memory.get_relevant_visuals("revenue chart")
        ```
    """
    
    api_key: str
    user_id: str
    auto_generate_scene_graph: bool = Field(default=True)
    
    _client: BacktrackClient = PrivateAttr()
    _visual_context: List[Dict[str, Any]] = PrivateAttr(default_factory=list)
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        auto_generate_scene_graph: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self.auto_generate_scene_graph = auto_generate_scene_graph
        self._client = BacktrackClient(api_key=api_key)
        self._visual_context = []
    
    @classmethod
    def class_name(cls) -> str:
        return "BacktrackVisualMemory"
    
    def get(self, **kwargs) -> List[ChatMessage]:
        """Get visual context as messages."""
        messages = []
        for ctx in self._visual_context[-5:]:  # Last 5 visuals
            content = f"[Visual Context] {ctx.get('description', 'Image')}"
            if ctx.get('scene_graph'):
                objects = ctx['scene_graph'].get('objects', [])
                content += f"\nObjects: {', '.join(objects[:5])}"
            messages.append(ChatMessage(
                role=MessageRole.SYSTEM,
                content=content,
            ))
        return messages
    
    def get_all(self) -> List[ChatMessage]:
        """Get all visual context."""
        return self.get()
    
    def put(self, message: ChatMessage) -> None:
        """Not used for visual memory."""
        pass
    
    def set(self, messages: List[ChatMessage]) -> None:
        """Not used for visual memory."""
        pass
    
    def reset(self) -> None:
        """Clear visual context."""
        self._visual_context = []
    
    def add_visual_context(
        self,
        image: bytes,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Add visual context to memory."""
        import base64
        
        image_b64 = base64.b64encode(image).decode()
        
        result = self._client.visual.store(
            user_id=self.user_id,
            content=description or "",
            image_base64=image_b64,
            generate_scene_graph=self.auto_generate_scene_graph,
            metadata=metadata or {},
        )
        
        # Add to local context
        self._visual_context.append({
            "id": result.id,
            "description": description,
            "scene_graph": result.scene_graph.to_dict() if result.scene_graph else None,
        })
        
        return result.id
    
    def get_relevant_visuals(
        self,
        query: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Query for relevant visual memories."""
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query,
            limit=top_k,
            include_scene_graph=True,
        )
        
        return [
            {
                "id": mem.id,
                "url": mem.visual_content_url,
                "content": mem.content,
                "score": mem.score,
                "scene_graph": mem.scene_graph,
            }
            for mem in results.results
        ]
