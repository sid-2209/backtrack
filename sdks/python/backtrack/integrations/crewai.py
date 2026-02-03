"""
CrewAI Integration for Backtrack

Provides VLM-native memory tools for CrewAI agents.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Type, TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from crewai import Agent, Task

logger = logging.getLogger(__name__)


class BacktrackMemoryTool:
    """
    CrewAI Tool for Backtrack visual memory.
    
    Enables CrewAI agents to store and retrieve visual memories.
    
    Example:
        from crewai import Agent, Task, Crew
        from backtrack.integrations.crewai import BacktrackMemoryTool
        
        memory_tool = BacktrackMemoryTool(
            api_key="bt_...",
            user_id="agent_team_123"
        )
        
        analyst = Agent(
            role="Visual Analyst",
            goal="Analyze visual data and remember patterns",
            tools=[memory_tool]
        )
    """
    
    name: str = "backtrack_memory"
    description: str = (
        "Store and retrieve visual memories with scene graph understanding. "
        "Use this tool to remember visual content, search past observations, "
        "and recall specific visual patterns or relationships."
    )
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        tenant_id: str = "default",
        extract_scene_graphs: bool = True,
    ):
        """
        Initialize Backtrack memory tool.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: User/team ID for memories
            tenant_id: Tenant ID
            extract_scene_graphs: Generate scene graphs automatically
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
        
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.extract_scene_graphs = extract_scene_graphs
    
    def _run(
        self,
        action: str,
        query: Optional[str] = None,
        content: Optional[str] = None,
        image_path: Optional[str] = None,
        top_k: int = 5,
    ) -> str:
        """
        Execute memory operation.
        
        Args:
            action: "store", "search", "spatial_search", or "get"
            query: Search query (for search actions)
            content: Content to store (for store action)
            image_path: Path to image (for store action)
            top_k: Number of results for search
            
        Returns:
            Operation result as string
        """
        if not self.user_id:
            return "Error: user_id not configured"
        
        try:
            if action == "store":
                return self._store(content, image_path)
            elif action == "search":
                return self._search(query, top_k)
            elif action == "spatial_search":
                return self._spatial_search(query, top_k)
            elif action == "get":
                return self._get(query)  # query is memory_id
            else:
                return f"Unknown action: {action}. Use 'store', 'search', 'spatial_search', or 'get'."
        except Exception as e:
            logger.error(f"Backtrack tool error: {e}")
            return f"Error: {str(e)}"
    
    def _store(
        self,
        content: Optional[str],
        image_path: Optional[str],
    ) -> str:
        """Store a memory."""
        if image_path:
            from backtrack.visual import VisualContent
            from pathlib import Path
            
            visual_content = VisualContent.from_file(Path(image_path))
            result = self._client.visual.store(
                user_id=self.user_id,
                visual_content=visual_content,
                content=content or "",
                extract_scene_graph=self.extract_scene_graphs,
                metadata={"tenant_id": self.tenant_id, "source": "crewai"},
            )
            
            summary = f"Stored visual memory: {result.memory.id}"
            if result.scene_graph:
                objects = [n.label for n in result.scene_graph.nodes[:5]]
                summary += f"\nDetected objects: {', '.join(objects)}"
            return summary
        elif content:
            result = self._client.store(
                user_id=self.user_id,
                content=content,
                metadata={"tenant_id": self.tenant_id, "source": "crewai"},
            )
            return f"Stored memory: {result.get('memory_id', result.get('id'))}"
        else:
            return "Error: No content or image provided"
    
    def _search(
        self,
        query: Optional[str],
        top_k: int,
    ) -> str:
        """Search memories."""
        if not query:
            return "Error: No query provided"
        
        results = self._client.visual.query(
            user_id=self.user_id,
            text=query,
            top_k=top_k,
            include_scene_graph=True,
        )
        
        if not results.memories:
            return "No relevant memories found."
        
        lines = [f"Found {len(results.memories)} relevant memories:"]
        for i, memory in enumerate(results.memories, 1):
            score = f" (score: {memory.similarity:.2f})" if memory.similarity else ""
            lines.append(f"\n{i}. {memory.content[:200]}...{score}")
            if memory.visual_content_url:
                lines.append(f"   [Visual: {memory.visual_content_url}]")
            if memory.has_scene_graph and results.scene_graphs and i <= len(results.scene_graphs):
                sg = results.scene_graphs[i-1]
                objects = [n.label for n in sg.nodes[:5]]
                lines.append(f"   [Objects: {', '.join(objects)}]")
        
        return "\n".join(lines)
    
    def _spatial_search(
        self,
        query: Optional[str],
        top_k: int,
    ) -> str:
        """Search with spatial constraints."""
        if not query:
            return "Error: No query provided"
        
        results = self._client.visual.spatial_query(
            user_id=self.user_id,
            query=query,
            top_k=top_k,
        )
        
        if not results.memories:
            return "No memories matching spatial query."
        
        lines = [f"Found {len(results.memories)} memories matching spatial query:"]
        for i, memory in enumerate(results.memories, 1):
            lines.append(f"\n{i}. {memory.content[:200]}...")
            if memory.visual_content_url:
                lines.append(f"   [Visual: {memory.visual_content_url}]")
        
        return "\n".join(lines)
    
    def _get(self, memory_id: Optional[str]) -> str:
        """Get a specific memory."""
        if not memory_id:
            return "Error: No memory_id provided"
        
        # This would need an API endpoint
        return f"Get memory {memory_id} - not yet implemented"
    
    # CrewAI Tool interface
    def run(self, *args, **kwargs) -> str:
        """CrewAI tool execution."""
        return self._run(*args, **kwargs)
    
    def __call__(self, *args, **kwargs) -> str:
        """Allow direct calling."""
        return self._run(*args, **kwargs)


class BacktrackSharedMemory:
    """
    Shared memory for CrewAI agent teams.
    
    Enables multiple agents to share visual memories.
    
    Example:
        from crewai import Crew
        from backtrack.integrations.crewai import BacktrackSharedMemory
        
        shared_memory = BacktrackSharedMemory(
            api_key="bt_...",
            team_id="analysis_team"
        )
        
        crew = Crew(
            agents=[analyst, researcher],
            memory=shared_memory
        )
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        team_id: Optional[str] = None,
        tenant_id: str = "default",
    ):
        """
        Initialize shared memory.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            team_id: Team/user ID for shared memories
            tenant_id: Tenant ID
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
        
        self.team_id = team_id
        self.tenant_id = tenant_id
    
    def add(
        self,
        agent: str,
        content: str,
        visual_content: Optional[bytes] = None,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Add a memory from an agent.
        
        Args:
            agent: Agent name/role
            content: Memory content
            visual_content: Optional visual content
            metadata: Additional metadata
            
        Returns:
            Memory ID
        """
        meta = metadata or {}
        meta.update({
            "agent": agent,
            "tenant_id": self.tenant_id,
            "source": "crewai_shared",
        })
        
        if visual_content:
            from backtrack.visual import VisualContent
            
            result = self._client.visual.store(
                user_id=self.team_id,
                visual_content=VisualContent.from_bytes(visual_content),
                content=f"[{agent}]: {content}",
                extract_scene_graph=True,
                metadata=meta,
            )
            return result.memory.id
        else:
            result = self._client.store(
                user_id=self.team_id,
                content=f"[{agent}]: {content}",
                metadata=meta,
            )
            return result.get("memory_id", result.get("id", ""))
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        agent_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search shared memories.
        
        Args:
            query: Search query
            top_k: Number of results
            agent_filter: Filter by agent name
            
        Returns:
            List of memory dictionaries
        """
        results = self._client.visual.query(
            user_id=self.team_id,
            text=query,
            top_k=top_k,
            include_scene_graph=True,
        )
        
        memories = []
        for memory in results.memories:
            if agent_filter and memory.metadata.get("agent") != agent_filter:
                continue
            
            memories.append({
                "id": memory.id,
                "content": memory.content,
                "agent": memory.metadata.get("agent", "unknown"),
                "visual_content_url": memory.visual_content_url,
                "has_scene_graph": memory.has_scene_graph,
                "similarity": memory.similarity,
                "created_at": str(memory.created_at),
            })
        
        return memories
    
    def get_agent_memories(
        self,
        agent: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get memories from a specific agent."""
        return self.search(
            query="",  # Empty query to get recent
            top_k=limit,
            agent_filter=agent,
        )
    
    def clear(self) -> None:
        """Clear all shared memories (use with caution)."""
        # Would need bulk delete API
        logger.warning("Clear not implemented - requires bulk delete API")
