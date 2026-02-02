"""
Backtrack Tools for CrewAI Agents

Visual memory tools for crew agents.
"""

from typing import Any, Dict, List, Optional, Type
import base64

from crewai_tools import BaseTool
from pydantic import BaseModel, Field, PrivateAttr

from backtrack import BacktrackClient


class VisualMemoryInput(BaseModel):
    """Input for visual memory operations."""
    action: str = Field(
        description="Action: 'store' to save, 'query' to search"
    )
    content: str = Field(
        description="Description for store, or query text for search"
    )
    image_base64: Optional[str] = Field(
        default=None,
        description="Base64 encoded image (for store action)"
    )
    limit: int = Field(default=5, description="Number of results (for query)")


class VisualMemoryTool(BaseTool):
    """
    Tool for storing and querying visual memories.
    
    Example:
        ```python
        from crewai import Agent
        from crewai_backtrack import VisualMemoryTool
        
        tool = VisualMemoryTool(
            api_key="bt_...",
            user_id="user_123",
        )
        
        agent = Agent(
            role="Visual Analyst",
            tools=[tool],
            ...
        )
        ```
    """
    
    name: str = "visual_memory"
    description: str = (
        "Store and query visual memories. "
        "Use action='store' with content and optional image_base64 to save. "
        "Use action='query' with content as search query to find memories."
    )
    args_schema: Type[BaseModel] = VisualMemoryInput
    
    api_key: str
    user_id: str
    generate_scene_graph: bool = True
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, api_key: str, user_id: str, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def _run(
        self,
        action: str,
        content: str,
        image_base64: Optional[str] = None,
        limit: int = 5,
    ) -> str:
        """Execute visual memory operation."""
        try:
            if action == "store":
                result = self._client.visual.store(
                    user_id=self.user_id,
                    content=content,
                    image_base64=image_base64,
                    generate_scene_graph=self.generate_scene_graph,
                )
                
                response = f"✓ Stored visual memory (ID: {result.id})"
                if result.scene_graph:
                    objects = [obj.label for obj in result.scene_graph.objects[:5]]
                    response += f"\nDetected: {', '.join(objects)}"
                return response
            
            elif action == "query":
                results = self._client.visual.query(
                    user_id=self.user_id,
                    query=content,
                    limit=limit,
                    include_scene_graph=True,
                )
                
                if not results.results:
                    return "No matching visual memories found."
                
                response = f"Found {len(results.results)} visual memories:\n"
                for i, mem in enumerate(results.results, 1):
                    response += f"\n{i}. {mem.content or 'Visual content'}"
                    response += f" (score: {mem.score:.2f})"
                    if mem.scene_graph:
                        objects = [obj.label for obj in mem.scene_graph.objects[:3]]
                        response += f"\n   Objects: {', '.join(objects)}"
                
                return response
            
            else:
                return f"Unknown action: {action}. Use 'store' or 'query'."
        
        except Exception as e:
            return f"Error: {str(e)}"


class SceneGraphInput(BaseModel):
    """Input for scene graph spatial queries."""
    subject: str = Field(description="Subject object (e.g., 'chart')")
    relation: str = Field(
        description="Spatial relation: left_of, right_of, above, below, contains, near"
    )
    target: str = Field(description="Target object (e.g., 'table')")
    limit: int = Field(default=5)


class SceneGraphTool(BaseTool):
    """
    Tool for spatial queries using scene graphs.
    
    Example:
        ```python
        tool = SceneGraphTool(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Find images where chart is left of table
        result = tool.run(
            subject="chart",
            relation="left_of", 
            target="table",
        )
        ```
    """
    
    name: str = "spatial_query"
    description: str = (
        "Find images based on spatial relationships between objects. "
        "Example: Find where 'chart' is 'left_of' 'table'. "
        "Relations: left_of, right_of, above, below, contains, near."
    )
    args_schema: Type[BaseModel] = SceneGraphInput
    
    api_key: str
    user_id: str
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, api_key: str, user_id: str, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def _run(
        self,
        subject: str,
        relation: str,
        target: str,
        limit: int = 5,
    ) -> str:
        """Execute spatial query."""
        try:
            results = self._client.visual.spatial_query(
                user_id=self.user_id,
                subject=subject,
                relation=relation,
                target=target,
                limit=limit,
            )
            
            if not results.results:
                return f"No images found where '{subject}' is {relation} '{target}'."
            
            response = f"Found {len(results.results)} matches:\n"
            for i, mem in enumerate(results.results, 1):
                response += f"\n{i}. {mem.content or 'Visual match'}"
                if mem.visual_content_url:
                    response += f"\n   URL: {mem.visual_content_url}"
            
            return response
        
        except Exception as e:
            return f"Error: {str(e)}"


class VideoMemoryInput(BaseModel):
    """Input for video memory queries."""
    query: str = Field(description="What to search for in videos")
    video_id: Optional[str] = Field(default=None, description="Specific video ID")
    limit: int = Field(default=5)


class VideoMemoryTool(BaseTool):
    """
    Tool for finding moments in video memories.
    """
    
    name: str = "video_memory"
    description: str = (
        "Search for specific moments in stored videos. "
        "Example: 'When did the error appear?' "
        "Returns timestamps and descriptions."
    )
    args_schema: Type[BaseModel] = VideoMemoryInput
    
    api_key: str
    user_id: str
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, api_key: str, user_id: str, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def _run(
        self,
        query: str,
        video_id: Optional[str] = None,
        limit: int = 5,
    ) -> str:
        """Find video moments."""
        try:
            results = self._client.video.find_moments(
                user_id=self.user_id,
                query=query,
                video_id=video_id,
                limit=limit,
            )
            
            if not results.moments:
                return "No matching video moments found."
            
            response = f"Found {len(results.moments)} video moments:\n"
            for i, moment in enumerate(results.moments, 1):
                seconds = moment.timestamp_ms / 1000
                minutes = int(seconds // 60)
                secs = int(seconds % 60)
                
                response += f"\n{i}. [{minutes}:{secs:02d}] {moment.description}"
                response += f" (score: {moment.score:.2f})"
            
            return response
        
        except Exception as e:
            return f"Error: {str(e)}"


class AttentionAnalysisInput(BaseModel):
    """Input for attention analysis."""
    image_base64: str = Field(description="Base64 encoded image")
    query: Optional[str] = Field(
        default=None,
        description="Optional query to focus attention analysis"
    )


class AttentionAnalysisTool(BaseTool):
    """
    Tool for analyzing VLM attention on images.
    """
    
    name: str = "attention_analysis"
    description: str = (
        "Analyze where a vision model focuses attention on an image. "
        "Provides salient regions and attention heatmap data."
    )
    args_schema: Type[BaseModel] = AttentionAnalysisInput
    
    api_key: str
    user_id: str
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, api_key: str, user_id: str, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def _run(
        self,
        image_base64: str,
        query: Optional[str] = None,
    ) -> str:
        """Analyze attention on image."""
        try:
            result = self._client.attention.capture(
                user_id=self.user_id,
                image_base64=image_base64,
                query=query,
            )
            
            response = f"Attention Analysis (ID: {result.id}):\n"
            
            if result.salient_regions:
                response += "\nSalient Regions:\n"
                for i, region in enumerate(result.salient_regions[:5], 1):
                    response += f"  {i}. {region.label} at ({region.x}, {region.y})"
                    response += f" - {region.attention_score:.2f} attention\n"
            
            return response
        
        except Exception as e:
            return f"Error: {str(e)}"


def backtrack_tools(
    api_key: str,
    user_id: str,
    include_video: bool = True,
    include_attention: bool = False,
) -> List[BaseTool]:
    """
    Get all Backtrack tools for CrewAI.
    
    Example:
        ```python
        from crewai_backtrack import backtrack_tools
        
        tools = backtrack_tools(
            api_key="bt_...",
            user_id="user_123",
        )
        
        agent = Agent(
            role="Visual Analyst",
            tools=tools,
            ...
        )
        ```
    """
    tools = [
        VisualMemoryTool(api_key=api_key, user_id=user_id),
        SceneGraphTool(api_key=api_key, user_id=user_id),
    ]
    
    if include_video:
        tools.append(VideoMemoryTool(api_key=api_key, user_id=user_id))
    
    if include_attention:
        tools.append(AttentionAnalysisTool(api_key=api_key, user_id=user_id))
    
    return tools
