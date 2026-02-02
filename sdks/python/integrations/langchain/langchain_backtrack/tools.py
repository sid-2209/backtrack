"""
Backtrack Tools for LangChain Agents

Tools for storing and querying visual memories.
"""

from typing import Any, Optional, Type

from langchain_core.tools import BaseTool
from langchain_core.callbacks import CallbackManagerForToolRun
from pydantic import BaseModel, Field, PrivateAttr

from backtrack import BacktrackClient


class VisualMemoryStoreInput(BaseModel):
    """Input for visual memory store tool."""
    content: str = Field(description="Description of the visual content")
    image_url: Optional[str] = Field(
        default=None,
        description="URL of the image to store",
    )
    image_base64: Optional[str] = Field(
        default=None,
        description="Base64 encoded image data",
    )
    metadata: Optional[dict] = Field(
        default=None,
        description="Additional metadata",
    )


class VisualMemoryStoreTool(BaseTool):
    """
    Tool for storing visual memories in Backtrack.
    
    Use this when you need to remember visual content for later retrieval.
    """
    
    name: str = "store_visual_memory"
    description: str = (
        "Store a visual memory (image) with description for later retrieval. "
        "Use this when you analyze an image and want to remember it. "
        "Provide either image_url or image_base64, and a description."
    )
    args_schema: Type[BaseModel] = VisualMemoryStoreInput
    
    api_key: str
    user_id: str
    generate_scene_graph: bool = True
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _run(
        self,
        content: str,
        image_url: Optional[str] = None,
        image_base64: Optional[str] = None,
        metadata: Optional[dict] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """Store visual memory."""
        try:
            result = self._client.visual.store(
                user_id=self.user_id,
                content=content,
                image_url=image_url,
                image_base64=image_base64,
                generate_scene_graph=self.generate_scene_graph,
                metadata=metadata or {},
            )
            
            response = f"✓ Stored visual memory (ID: {result.id})"
            if result.scene_graph:
                objects = [obj.label for obj in result.scene_graph.objects[:5]]
                response += f"\nDetected objects: {', '.join(objects)}"
            
            return response
            
        except Exception as e:
            return f"✗ Failed to store visual memory: {str(e)}"


class VisualMemoryQueryInput(BaseModel):
    """Input for visual memory query tool."""
    query: str = Field(description="Text query to search for")
    reference_image: Optional[str] = Field(
        default=None,
        description="Optional base64 image for visual similarity",
    )
    limit: int = Field(default=5, description="Number of results")


class VisualMemoryQueryTool(BaseTool):
    """
    Tool for querying visual memories from Backtrack.
    
    Use this to find previously stored images and visual content.
    """
    
    name: str = "query_visual_memory"
    description: str = (
        "Search for previously stored visual memories. "
        "Use text queries like 'charts showing revenue' or 'screenshots with error messages'. "
        "Returns relevant images with descriptions."
    )
    args_schema: Type[BaseModel] = VisualMemoryQueryInput
    
    api_key: str
    user_id: str
    include_scene_graph: bool = True
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _run(
        self,
        query: str,
        reference_image: Optional[str] = None,
        limit: int = 5,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """Query visual memories."""
        try:
            results = self._client.visual.query(
                user_id=self.user_id,
                query=query,
                image_base64=reference_image,
                limit=limit,
                include_scene_graph=self.include_scene_graph,
            )
            
            if not results.results:
                return "No matching visual memories found."
            
            response_parts = [f"Found {len(results.results)} visual memories:\n"]
            
            for i, mem in enumerate(results.results, 1):
                part = f"{i}. {mem.content or 'Visual content'}"
                part += f" (similarity: {mem.score:.2f})"
                
                if mem.scene_graph:
                    objects = [obj.label for obj in mem.scene_graph.objects[:3]]
                    part += f"\n   Objects: {', '.join(objects)}"
                
                if mem.visual_content_url:
                    part += f"\n   URL: {mem.visual_content_url}"
                
                response_parts.append(part)
            
            return "\n".join(response_parts)
            
        except Exception as e:
            return f"✗ Query failed: {str(e)}"


class SceneGraphQueryInput(BaseModel):
    """Input for scene graph spatial query."""
    subject: str = Field(description="The subject object (e.g., 'chart')")
    relation: str = Field(
        description="Spatial relation: left_of, right_of, above, below, contains, near"
    )
    target: str = Field(description="The target object (e.g., 'table')")
    limit: int = Field(default=5)


class SceneGraphQueryTool(BaseTool):
    """
    Tool for spatial queries using scene graphs.
    
    Find images where objects have specific spatial relationships.
    """
    
    name: str = "spatial_query"
    description: str = (
        "Search for images based on spatial relationships between objects. "
        "Example: Find images where 'chart' is 'left_of' 'table'. "
        "Relations: left_of, right_of, above, below, contains, near, overlaps."
    )
    args_schema: Type[BaseModel] = SceneGraphQueryInput
    
    api_key: str
    user_id: str
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _run(
        self,
        subject: str,
        relation: str,
        target: str,
        limit: int = 5,
        run_manager: Optional[CallbackManagerForToolRun] = None,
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
            
            response_parts = [
                f"Found {len(results.results)} images where '{subject}' is {relation} '{target}':\n"
            ]
            
            for i, mem in enumerate(results.results, 1):
                part = f"{i}. {mem.content or 'Visual match'}"
                if mem.visual_content_url:
                    part += f"\n   URL: {mem.visual_content_url}"
                response_parts.append(part)
            
            return "\n".join(response_parts)
            
        except Exception as e:
            return f"✗ Spatial query failed: {str(e)}"


class VideoMomentQueryInput(BaseModel):
    """Input for video moment query."""
    query: str = Field(description="What to search for in videos")
    video_id: Optional[str] = Field(
        default=None,
        description="Specific video ID to search in",
    )
    limit: int = Field(default=5)


class VideoMomentQueryTool(BaseTool):
    """
    Tool for finding moments in video memories.
    """
    
    name: str = "find_video_moment"
    description: str = (
        "Search for specific moments in stored videos. "
        "Example: 'When did the error message appear?' or 'Find the chart explanation'. "
        "Returns timestamps and frame descriptions."
    )
    args_schema: Type[BaseModel] = VideoMomentQueryInput
    
    api_key: str
    user_id: str
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _run(
        self,
        query: str,
        video_id: Optional[str] = None,
        limit: int = 5,
        run_manager: Optional[CallbackManagerForToolRun] = None,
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
                return "No matching moments found in videos."
            
            response_parts = [f"Found {len(results.moments)} video moments:\n"]
            
            for i, moment in enumerate(results.moments, 1):
                # Format timestamp
                seconds = moment.timestamp_ms / 1000
                minutes = int(seconds // 60)
                secs = int(seconds % 60)
                timestamp = f"{minutes}:{secs:02d}"
                
                part = f"{i}. [{timestamp}] {moment.description}"
                part += f" (score: {moment.score:.2f})"
                
                if moment.thumbnail_url:
                    part += f"\n   Thumbnail: {moment.thumbnail_url}"
                
                response_parts.append(part)
            
            return "\n".join(response_parts)
            
        except Exception as e:
            return f"✗ Video query failed: {str(e)}"


def get_backtrack_tools(
    api_key: str,
    user_id: str,
    include_video: bool = True,
) -> list[BaseTool]:
    """
    Get all Backtrack tools for a LangChain agent.
    
    Example:
        ```python
        from langchain_backtrack import get_backtrack_tools
        
        tools = get_backtrack_tools(
            api_key="bt_...",
            user_id="user_123",
        )
        
        agent = create_react_agent(llm=llm, tools=tools)
        ```
    """
    tools = [
        VisualMemoryStoreTool(api_key=api_key, user_id=user_id),
        VisualMemoryQueryTool(api_key=api_key, user_id=user_id),
        SceneGraphQueryTool(api_key=api_key, user_id=user_id),
    ]
    
    if include_video:
        tools.append(VideoMomentQueryTool(api_key=api_key, user_id=user_id))
    
    return tools
