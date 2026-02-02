"""
Backtrack Memory Classes for LangChain

Provides visual and chat memory with VLM-native capabilities.
"""

from typing import Any, Dict, List, Optional
import base64

from langchain_core.memory import BaseMemory
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from pydantic import Field, PrivateAttr

from backtrack import BacktrackClient


class BacktrackVisualMemory(BaseMemory):
    """
    LangChain memory backed by Backtrack for VLM agents.
    
    Stores visual context, scene graphs, and cross-modal memories.
    
    Example:
        ```python
        from langchain_backtrack import BacktrackVisualMemory
        
        memory = BacktrackVisualMemory(
            api_key="bt_...",
            user_id="user_123",
            auto_capture_attention=True,
        )
        
        # Use with agent
        agent = create_react_agent(
            llm=ChatOpenAI(model="gpt-4o"),
            tools=tools,
            memory=memory,
        )
        ```
    """
    
    api_key: str = Field(description="Backtrack API key")
    user_id: str = Field(description="User ID for memory isolation")
    session_id: Optional[str] = Field(default=None, description="Session ID")
    
    # Configuration
    auto_capture_attention: bool = Field(
        default=False,
        description="Automatically capture VLM attention patterns",
    )
    store_visual_context: bool = Field(
        default=True,
        description="Store visual content in memories",
    )
    include_scene_graphs: bool = Field(
        default=True,
        description="Generate scene graphs for visual content",
    )
    memory_key: str = Field(
        default="visual_memory",
        description="Key for memory in chain context",
    )
    return_messages: bool = Field(
        default=True,
        description="Return memory as messages",
    )
    
    # Internal state
    _client: BacktrackClient = PrivateAttr()
    _current_visual_context: List[Dict[str, Any]] = PrivateAttr(default_factory=list)
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
        self._current_visual_context = []
    
    @property
    def memory_variables(self) -> List[str]:
        """Return memory variables."""
        return [self.memory_key]
    
    def load_memory_variables(
        self,
        inputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Load relevant memories for the current context."""
        # Extract any visual content from inputs
        query_text = inputs.get("input", inputs.get("query", ""))
        visual_content = inputs.get("image", inputs.get("visual_content"))
        
        # Query Backtrack for relevant memories
        memories = self._client.visual.query(
            user_id=self.user_id,
            query=query_text,
            image=visual_content,
            include_scene_graph=self.include_scene_graphs,
            limit=10,
        )
        
        if self.return_messages:
            # Format as messages
            messages = []
            for mem in memories.results:
                content = f"[Visual Memory] {mem.content}"
                if mem.scene_graph:
                    content += f"\nScene: {mem.scene_graph.summary}"
                messages.append(HumanMessage(content=content))
            
            return {self.memory_key: messages}
        else:
            # Return as context string
            context = "\n\n".join([
                f"Memory {i+1}: {m.content}"
                for i, m in enumerate(memories.results)
            ])
            return {self.memory_key: context}
    
    def save_context(
        self,
        inputs: Dict[str, Any],
        outputs: Dict[str, Any],
    ) -> None:
        """Save context from this interaction to memory."""
        # Extract content
        input_text = inputs.get("input", "")
        output_text = outputs.get("output", "")
        visual_content = inputs.get("image")
        
        # Store the interaction
        content = f"User: {input_text}\nAssistant: {output_text}"
        
        # Prepare visual data
        image_data = None
        if visual_content:
            if isinstance(visual_content, bytes):
                image_data = base64.b64encode(visual_content).decode()
            elif isinstance(visual_content, str):
                image_data = visual_content
        
        # Store in Backtrack
        self._client.visual.store(
            user_id=self.user_id,
            content=content,
            image_base64=image_data,
            generate_scene_graph=self.include_scene_graphs,
            metadata={
                "session_id": self.session_id,
                "source": "langchain",
            },
        )
    
    def clear(self) -> None:
        """Clear session memory (not persistent memory)."""
        self._current_visual_context = []
    
    def add_visual_context(
        self,
        image: bytes | str,
        description: Optional[str] = None,
    ) -> None:
        """Add visual context for the current interaction."""
        self._current_visual_context.append({
            "image": image,
            "description": description,
        })


class BacktrackChatMemory(BaseMemory):
    """
    Chat memory with Backtrack persistence.
    
    Extends conversation memory with visual context awareness.
    """
    
    api_key: str
    user_id: str
    session_id: Optional[str] = None
    
    max_history: int = Field(default=20, description="Max messages to return")
    memory_key: str = Field(default="chat_history")
    return_messages: bool = True
    
    _client: BacktrackClient = PrivateAttr()
    _messages: List[BaseMessage] = PrivateAttr(default_factory=list)
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
        self._messages = []
        self._load_history()
    
    def _load_history(self) -> None:
        """Load chat history from Backtrack."""
        # Query recent conversations
        history = self._client.query(
            user_id=self.user_id,
            query="",  # Empty query returns recent
            limit=self.max_history,
            metadata_filter={"session_id": self.session_id} if self.session_id else None,
        )
        
        for mem in reversed(history.results):
            # Parse stored content
            if mem.content.startswith("User:"):
                parts = mem.content.split("\nAssistant:", 1)
                if len(parts) == 2:
                    self._messages.append(
                        HumanMessage(content=parts[0].replace("User:", "").strip())
                    )
                    self._messages.append(
                        AIMessage(content=parts[1].strip())
                    )
    
    @property
    def memory_variables(self) -> List[str]:
        return [self.memory_key]
    
    def load_memory_variables(
        self,
        inputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Load chat history."""
        if self.return_messages:
            return {self.memory_key: self._messages[-self.max_history:]}
        else:
            history = "\n".join([
                f"{'Human' if isinstance(m, HumanMessage) else 'AI'}: {m.content}"
                for m in self._messages[-self.max_history:]
            ])
            return {self.memory_key: history}
    
    def save_context(
        self,
        inputs: Dict[str, Any],
        outputs: Dict[str, Any],
    ) -> None:
        """Save conversation turn."""
        input_text = inputs.get("input", "")
        output_text = outputs.get("output", "")
        
        self._messages.append(HumanMessage(content=input_text))
        self._messages.append(AIMessage(content=output_text))
        
        # Persist to Backtrack
        self._client.store(
            user_id=self.user_id,
            content=f"User: {input_text}\nAssistant: {output_text}",
            metadata={
                "session_id": self.session_id,
                "type": "chat",
            },
        )
    
    def clear(self) -> None:
        """Clear messages."""
        self._messages = []
