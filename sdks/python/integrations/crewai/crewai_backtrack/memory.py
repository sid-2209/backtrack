"""
Backtrack Memory for CrewAI

Shared visual memory across crew agents.
"""

from typing import Any, Dict, List, Optional
import base64

from crewai.memory import EntityMemory, LongTermMemory, ShortTermMemory
from crewai.memory.storage.interface import Storage
from pydantic import Field, PrivateAttr

from backtrack import BacktrackClient


class BacktrackStorage(Storage):
    """
    Storage backend for CrewAI using Backtrack.
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        crew_id: str,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.crew_id = crew_id
        self._client = BacktrackClient(api_key=api_key)
    
    def save(self, key: str, value: Any, metadata: Optional[Dict] = None) -> None:
        """Save to Backtrack."""
        self._client.store(
            user_id=self.user_id,
            content=str(value),
            metadata={
                "key": key,
                "crew_id": self.crew_id,
                "type": "crew_memory",
                **(metadata or {}),
            },
        )
    
    def search(
        self,
        query: str,
        limit: int = 10,
        filter: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        """Search Backtrack memories."""
        results = self._client.query(
            user_id=self.user_id,
            query=query,
            limit=limit,
            metadata_filter={
                "crew_id": self.crew_id,
                **(filter or {}),
            },
        )
        
        return [
            {
                "key": mem.metadata.get("key", mem.id),
                "value": mem.content,
                "metadata": mem.metadata,
                "score": mem.score,
            }
            for mem in results.results
        ]
    
    def reset(self) -> None:
        """Reset crew memory."""
        # Delete all memories for this crew
        pass  # Would need batch delete API


class BacktrackCrewMemory:
    """
    Shared memory for a CrewAI crew backed by Backtrack.
    
    Example:
        ```python
        from crewai import Crew
        from crewai_backtrack import BacktrackCrewMemory
        
        # Create shared memory
        memory = BacktrackCrewMemory(
            api_key="bt_...",
            user_id="user_123",
            crew_id="research_crew",
        )
        
        # Use with crew
        crew = Crew(
            agents=[researcher, analyst],
            tasks=[research_task, analysis_task],
            memory=memory.long_term,
        )
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        crew_id: str,
        enable_visual: bool = True,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.crew_id = crew_id
        self.enable_visual = enable_visual
        self._client = BacktrackClient(api_key=api_key)
        
        # Create storage
        self._storage = BacktrackStorage(
            api_key=api_key,
            user_id=user_id,
            crew_id=crew_id,
        )
    
    @property
    def long_term(self) -> LongTermMemory:
        """Get long-term memory instance."""
        return LongTermMemory(storage=self._storage)
    
    @property
    def short_term(self) -> ShortTermMemory:
        """Get short-term memory instance."""
        return ShortTermMemory(storage=self._storage)
    
    @property
    def entity(self) -> EntityMemory:
        """Get entity memory instance."""
        return EntityMemory(storage=self._storage)
    
    def store_visual(
        self,
        image: bytes | str,
        description: str,
        agent_name: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ) -> str:
        """Store visual memory accessible to all agents."""
        image_b64 = image if isinstance(image, str) else base64.b64encode(image).decode()
        
        result = self._client.visual.store(
            user_id=self.user_id,
            content=description,
            image_base64=image_b64,
            generate_scene_graph=True,
            metadata={
                "crew_id": self.crew_id,
                "agent": agent_name,
                "type": "crew_visual",
                **(metadata or {}),
            },
        )
        
        return result.id
    
    def query_visual(
        self,
        query: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Query visual memories from the crew."""
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query,
            limit=limit,
            include_scene_graph=True,
            metadata_filter={"crew_id": self.crew_id},
        )
        
        return [
            {
                "id": mem.id,
                "content": mem.content,
                "visual_url": mem.visual_content_url,
                "scene_graph": mem.scene_graph,
                "score": mem.score,
            }
            for mem in results.results
        ]
    
    def get_context(self, query: str, limit: int = 10) -> str:
        """Get relevant context for a query."""
        # Search text memories
        text_results = self._storage.search(query, limit=limit // 2)
        
        # Search visual memories
        visual_results = self.query_visual(query, limit=limit // 2)
        
        # Combine into context string
        context_parts = []
        
        for r in text_results:
            context_parts.append(f"Memory: {r['value']}")
        
        for v in visual_results:
            content = f"Visual: {v['content']}"
            if v.get('scene_graph'):
                objects = [obj.label for obj in v['scene_graph'].objects[:5]]
                content += f" (Objects: {', '.join(objects)})"
            context_parts.append(content)
        
        return "\n\n".join(context_parts)


class BacktrackAgentMemory:
    """
    Individual agent memory with visual capabilities.
    
    Example:
        ```python
        from crewai import Agent
        from crewai_backtrack import BacktrackAgentMemory
        
        # Create agent memory
        memory = BacktrackAgentMemory(
            api_key="bt_...",
            user_id="user_123",
            agent_name="researcher",
        )
        
        # Create agent with memory
        researcher = Agent(
            role="Visual Researcher",
            goal="Research and analyze visual data",
            memory=True,
            backstory="...",
        )
        
        # Attach Backtrack memory
        memory.attach_to_agent(researcher)
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        agent_name: str,
        crew_id: Optional[str] = None,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.agent_name = agent_name
        self.crew_id = crew_id
        self._client = BacktrackClient(api_key=api_key)
        self._observations: List[Dict] = []
    
    def observe(
        self,
        content: str,
        image: Optional[bytes] = None,
        metadata: Optional[Dict] = None,
    ) -> str:
        """Record an observation."""
        image_b64 = None
        if image:
            image_b64 = base64.b64encode(image).decode()
        
        result = self._client.visual.store(
            user_id=self.user_id,
            content=content,
            image_base64=image_b64,
            generate_scene_graph=image is not None,
            metadata={
                "agent": self.agent_name,
                "crew_id": self.crew_id,
                "type": "agent_observation",
                **(metadata or {}),
            },
        )
        
        self._observations.append({
            "id": result.id,
            "content": content,
        })
        
        return result.id
    
    def recall(
        self,
        query: str,
        limit: int = 5,
        include_crew: bool = True,
    ) -> List[Dict[str, Any]]:
        """Recall relevant memories."""
        filter_dict = {"agent": self.agent_name}
        
        if include_crew and self.crew_id:
            # Include crew memories
            filter_dict = {"crew_id": self.crew_id}
        
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query,
            limit=limit,
            include_scene_graph=True,
            metadata_filter=filter_dict,
        )
        
        return [
            {
                "content": mem.content,
                "visual_url": mem.visual_content_url,
                "scene_graph": mem.scene_graph,
                "agent": mem.metadata.get("agent"),
            }
            for mem in results.results
        ]
    
    def summarize_session(self) -> str:
        """Summarize the agent's observations."""
        if not self._observations:
            return "No observations recorded."
        
        summary = f"Agent '{self.agent_name}' recorded {len(self._observations)} observations:\n"
        for i, obs in enumerate(self._observations[-10:], 1):
            summary += f"{i}. {obs['content'][:100]}...\n"
        
        return summary
    
    def attach_to_agent(self, agent: Any) -> None:
        """Attach memory callbacks to a CrewAI agent."""
        # This would integrate with CrewAI's callback system
        # when agent executes, we capture observations
        pass
