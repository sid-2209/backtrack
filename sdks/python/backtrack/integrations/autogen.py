"""
AutoGen Integration for Backtrack

Provides VLM-native memory for Microsoft AutoGen agents.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Union, TYPE_CHECKING
import logging
import json

if TYPE_CHECKING:
    from autogen import Agent, ConversableAgent

logger = logging.getLogger(__name__)


class BacktrackAgentMemory:
    """
    AutoGen memory backend backed by Backtrack.
    
    Provides persistent visual memory for AutoGen agents with scene graph
    understanding and cross-modal search.
    
    Example:
        from autogen import AssistantAgent, UserProxyAgent
        from backtrack.integrations.autogen import BacktrackAgentMemory
        
        memory = BacktrackAgentMemory(
            api_key="bt_...",
            session_id="analysis_session_123"
        )
        
        assistant = AssistantAgent(
            name="visual_analyst",
            system_message="You are a visual analyst.",
        )
        
        # Wrap agent with memory
        memory.attach(assistant)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        tenant_id: str = "default",
        auto_store: bool = True,
        auto_retrieve: bool = True,
        max_context_memories: int = 5,
        extract_scene_graphs: bool = True,
    ):
        """
        Initialize Backtrack memory for AutoGen.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            session_id: Session identifier (used as user_id if not specified)
            user_id: Override user ID
            tenant_id: Tenant ID
            auto_store: Automatically store messages
            auto_retrieve: Automatically add relevant memories to context
            max_context_memories: Max memories to add to context
            extract_scene_graphs: Generate scene graphs for images
        """
        import os
        from backtrack import BacktrackClient
        
        self.api_key = api_key or os.environ.get("BACKTRACK_API_KEY")
        if not self.api_key:
            raise ValueError("Backtrack API key required")
        
        self._client = BacktrackClient(
            api_key=self.api_key,
            base_url=base_url,
        )
        
        self.session_id = session_id
        self.user_id = user_id or session_id
        self.tenant_id = tenant_id
        self.auto_store = auto_store
        self.auto_retrieve = auto_retrieve
        self.max_context_memories = max_context_memories
        self.extract_scene_graphs = extract_scene_graphs
        
        # Track attached agents
        self._attached_agents: Dict[str, Any] = {}
        self._original_receive: Dict[str, Callable] = {}
    
    def attach(self, agent: Any) -> None:
        """
        Attach memory to an AutoGen agent.
        
        Args:
            agent: AutoGen agent to attach memory to
        """
        agent_name = getattr(agent, 'name', str(id(agent)))
        
        if agent_name in self._attached_agents:
            logger.warning(f"Agent {agent_name} already has memory attached")
            return
        
        # Store original receive method
        self._original_receive[agent_name] = agent.receive
        self._attached_agents[agent_name] = agent
        
        # Wrap receive method
        def memory_receive(
            message: Union[str, Dict],
            sender: Any,
            request_reply: Optional[bool] = None,
            silent: Optional[bool] = False,
        ):
            # Pre-process: add relevant memories to context
            if self.auto_retrieve and isinstance(message, (str, dict)):
                message = self._enhance_with_memories(message, agent_name)
            
            # Call original receive
            result = self._original_receive[agent_name](
                message, sender, request_reply, silent
            )
            
            # Post-process: store the interaction
            if self.auto_store:
                self._store_interaction(message, sender, agent_name)
            
            return result
        
        agent.receive = memory_receive
        logger.info(f"Attached Backtrack memory to agent: {agent_name}")
    
    def detach(self, agent: Any) -> None:
        """
        Detach memory from an agent.
        
        Args:
            agent: Agent to detach from
        """
        agent_name = getattr(agent, 'name', str(id(agent)))
        
        if agent_name in self._original_receive:
            agent.receive = self._original_receive[agent_name]
            del self._original_receive[agent_name]
            del self._attached_agents[agent_name]
            logger.info(f"Detached Backtrack memory from agent: {agent_name}")
    
    def _enhance_with_memories(
        self,
        message: Union[str, Dict],
        agent_name: str,
    ) -> Union[str, Dict]:
        """Add relevant memories to message context."""
        # Extract query from message
        if isinstance(message, dict):
            query = message.get("content", "")
            if isinstance(query, list):
                # Multi-modal message
                query = " ".join(
                    item.get("text", "") 
                    for item in query 
                    if isinstance(item, dict) and item.get("type") == "text"
                )
        else:
            query = str(message)
        
        if not query or len(query) < 10:
            return message
        
        # Search for relevant memories
        try:
            results = self._client.visual.query(
                user_id=self.user_id,
                text=query,
                top_k=self.max_context_memories,
                include_scene_graph=True,
            )
            
            if not results.memories:
                return message
            
            # Format memories as context
            memory_context = self._format_memory_context(results)
            
            # Enhance message
            if isinstance(message, dict):
                content = message.get("content", "")
                if isinstance(content, str):
                    message["content"] = f"{memory_context}\n\n{content}"
                elif isinstance(content, list):
                    # Prepend as text item
                    message["content"] = [
                        {"type": "text", "text": memory_context}
                    ] + content
            else:
                message = f"{memory_context}\n\n{message}"
            
            return message
            
        except Exception as e:
            logger.warning(f"Failed to retrieve memories: {e}")
            return message
    
    def _format_memory_context(self, results) -> str:
        """Format memories as context string."""
        lines = ["[Relevant memories from previous interactions:]"]
        
        for i, memory in enumerate(results.memories, 1):
            lines.append(f"\n{i}. {memory.content[:300]}...")
            if memory.visual_content_url:
                lines.append(f"   [Visual reference: {memory.visual_content_url}]")
            if memory.has_scene_graph and results.scene_graphs:
                if i <= len(results.scene_graphs):
                    sg = results.scene_graphs[i-1]
                    objects = [n.label for n in sg.nodes[:5]]
                    lines.append(f"   [Scene objects: {', '.join(objects)}]")
        
        lines.append("\n[End of memories]")
        return "\n".join(lines)
    
    def _store_interaction(
        self,
        message: Union[str, Dict],
        sender: Any,
        recipient: str,
    ) -> None:
        """Store interaction in memory."""
        sender_name = getattr(sender, 'name', 'user')
        
        # Extract content
        if isinstance(message, dict):
            content = message.get("content", "")
            if isinstance(content, list):
                text_parts = []
                image_parts = []
                for item in content:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                        elif item.get("type") == "image_url":
                            image_parts.append(item.get("image_url", {}).get("url"))
                content = " ".join(text_parts)
        else:
            content = str(message)
            image_parts = []
        
        # Format as conversation
        formatted = f"[{sender_name} → {recipient}]: {content}"
        
        try:
            metadata = {
                "tenant_id": self.tenant_id,
                "session_id": self.session_id,
                "sender": sender_name,
                "recipient": recipient,
                "source": "autogen",
            }
            
            # Store with any images
            if image_parts:
                for img_url in image_parts:
                    if img_url and img_url.startswith("data:"):
                        # Base64 encoded
                        import base64
                        data = img_url.split(",")[1] if "," in img_url else img_url
                        image_bytes = base64.b64decode(data)
                        
                        from backtrack.visual import VisualContent
                        self._client.visual.store(
                            user_id=self.user_id,
                            visual_content=VisualContent.from_bytes(image_bytes),
                            content=formatted,
                            extract_scene_graph=self.extract_scene_graphs,
                            metadata=metadata,
                        )
            else:
                self._client.store(
                    user_id=self.user_id,
                    content=formatted,
                    metadata=metadata,
                )
                
        except Exception as e:
            logger.warning(f"Failed to store interaction: {e}")
    
    def store(
        self,
        content: str,
        visual_content: Optional[bytes] = None,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Manually store a memory.
        
        Args:
            content: Text content
            visual_content: Optional image bytes
            metadata: Additional metadata
            
        Returns:
            Memory ID
        """
        meta = metadata or {}
        meta.update({
            "tenant_id": self.tenant_id,
            "session_id": self.session_id,
            "source": "autogen_manual",
        })
        
        if visual_content:
            from backtrack.visual import VisualContent
            
            result = self._client.visual.store(
                user_id=self.user_id,
                visual_content=VisualContent.from_bytes(visual_content),
                content=content,
                extract_scene_graph=self.extract_scene_graphs,
                metadata=meta,
            )
            return result.memory.id
        else:
            result = self._client.store(
                user_id=self.user_id,
                content=content,
                metadata=meta,
            )
            return result.get("memory_id", result.get("id", ""))
    
    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Search memories.
        
        Args:
            query: Search query
            top_k: Number of results
            
        Returns:
            List of memory dictionaries
        """
        results = self._client.visual.query(
            user_id=self.user_id,
            text=query,
            top_k=top_k,
            include_scene_graph=True,
        )
        
        return [
            {
                "id": m.id,
                "content": m.content,
                "visual_content_url": m.visual_content_url,
                "has_scene_graph": m.has_scene_graph,
                "similarity": m.similarity,
                "metadata": m.metadata,
            }
            for m in results.memories
        ]
    
    def get_session_history(
        self,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get history for current session."""
        return self.search(
            query=f"session:{self.session_id}",
            top_k=limit,
        )
    
    def clear_session(self) -> None:
        """Clear memories for current session."""
        # Would need bulk delete API
        logger.warning("Session clear not implemented - requires bulk delete API")


class BacktrackGroupChat:
    """
    Memory-enabled group chat for AutoGen.
    
    Provides shared memory across all agents in a group chat.
    
    Example:
        from autogen import GroupChat, GroupChatManager
        from backtrack.integrations.autogen import BacktrackGroupChat
        
        memory_chat = BacktrackGroupChat(
            api_key="bt_...",
            agents=[analyst, researcher, writer],
            session_id="report_generation_001"
        )
        
        manager = GroupChatManager(groupchat=memory_chat.group_chat)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        agents: Optional[List[Any]] = None,
        session_id: Optional[str] = None,
        messages: Optional[List[Dict]] = None,
        max_round: int = 10,
        **kwargs,
    ):
        """
        Initialize memory-enabled group chat.
        
        Args:
            api_key: Backtrack API key
            agents: List of AutoGen agents
            session_id: Session identifier
            messages: Initial messages
            max_round: Maximum conversation rounds
            **kwargs: Additional GroupChat arguments
        """
        self.memory = BacktrackAgentMemory(
            api_key=api_key,
            session_id=session_id,
        )
        
        # Attach memory to all agents
        for agent in (agents or []):
            self.memory.attach(agent)
        
        # Create group chat (lazy import)
        try:
            from autogen import GroupChat
            self.group_chat = GroupChat(
                agents=agents or [],
                messages=messages or [],
                max_round=max_round,
                **kwargs,
            )
        except ImportError:
            logger.warning("autogen not installed, group_chat not created")
            self.group_chat = None
    
    def add_agent(self, agent: Any) -> None:
        """Add an agent with memory."""
        self.memory.attach(agent)
        if self.group_chat:
            self.group_chat.agents.append(agent)
    
    def remove_agent(self, agent: Any) -> None:
        """Remove an agent."""
        self.memory.detach(agent)
        if self.group_chat and agent in self.group_chat.agents:
            self.group_chat.agents.remove(agent)
    
    def get_shared_memories(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Dict]:
        """Get shared memories relevant to query."""
        return self.memory.search(query, top_k=top_k)
