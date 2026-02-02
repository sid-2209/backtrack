"""
Backtrack Data Readers for LlamaIndex

Load data from Backtrack into LlamaIndex.
"""

from typing import Any, Dict, List, Optional

from llama_index.core.readers.base import BaseReader
from llama_index.core.schema import Document, ImageDocument

from backtrack import BacktrackClient


class BacktrackReader(BaseReader):
    """
    Load memories from Backtrack as LlamaIndex documents.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackReader
        
        reader = BacktrackReader(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Load all memories
        documents = reader.load_data()
        
        # Load with query
        documents = reader.load_data(query="charts and graphs")
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        include_scene_graphs: bool = True,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.include_scene_graphs = include_scene_graphs
        self._client = BacktrackClient(api_key=api_key)
    
    def load_data(
        self,
        query: Optional[str] = None,
        limit: int = 100,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Document]:
        """Load memories as documents."""
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query or "",
            limit=limit,
            include_scene_graph=self.include_scene_graphs,
            metadata_filter=metadata_filter,
        )
        
        documents = []
        
        for mem in results.results:
            # Build content
            content = mem.content or ""
            
            if mem.scene_graph and self.include_scene_graphs:
                objects = [obj.label for obj in mem.scene_graph.objects]
                content += f"\n\nObjects: {', '.join(objects)}"
                
                if mem.scene_graph.relationships:
                    rels = [f"{r.subject} {r.relation} {r.target}"
                           for r in mem.scene_graph.relationships]
                    content += f"\nRelationships: {'; '.join(rels[:10])}"
            
            doc = Document(
                text=content,
                doc_id=mem.id,
                metadata={
                    "memory_id": mem.id,
                    "visual_url": mem.visual_content_url,
                    "created_at": mem.created_at.isoformat() if mem.created_at else None,
                    "source": "backtrack",
                    **(mem.metadata or {}),
                },
            )
            documents.append(doc)
        
        return documents


class BacktrackImageReader(BaseReader):
    """
    Load images from Backtrack as ImageDocuments.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackImageReader
        
        reader = BacktrackImageReader(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Load images
        image_docs = reader.load_data(query="screenshots")
        
        # Use with multi-modal index
        index = MultiModalVectorStoreIndex.from_documents(image_docs)
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def load_data(
        self,
        query: Optional[str] = None,
        limit: int = 50,
        spatial_query: Optional[Dict[str, str]] = None,
    ) -> List[ImageDocument]:
        """Load images as ImageDocuments."""
        if spatial_query:
            results = self._client.visual.spatial_query(
                user_id=self.user_id,
                subject=spatial_query["subject"],
                relation=spatial_query["relation"],
                target=spatial_query["target"],
                limit=limit,
            )
        else:
            results = self._client.visual.query(
                user_id=self.user_id,
                query=query or "",
                limit=limit,
            )
        
        documents = []
        
        for mem in results.results:
            if mem.visual_content_url:
                doc = ImageDocument(
                    text=mem.content or "",
                    doc_id=mem.id,
                    image_url=mem.visual_content_url,
                    metadata={
                        "memory_id": mem.id,
                        "source": "backtrack",
                        **(mem.metadata or {}),
                    },
                )
                documents.append(doc)
        
        return documents


class BacktrackVideoReader(BaseReader):
    """
    Load video moments from Backtrack.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackVideoReader
        
        reader = BacktrackVideoReader(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Load video moments
        docs = reader.load_data(
            video_id="vid_123",
            query="when the error occurred",
        )
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self._client = BacktrackClient(api_key=api_key)
    
    def load_data(
        self,
        video_id: Optional[str] = None,
        query: Optional[str] = None,
        limit: int = 20,
    ) -> List[Document]:
        """Load video moments as documents."""
        results = self._client.video.find_moments(
            user_id=self.user_id,
            query=query or "",
            video_id=video_id,
            limit=limit,
        )
        
        documents = []
        
        for moment in results.moments:
            # Format timestamp
            seconds = moment.timestamp_ms / 1000
            minutes = int(seconds // 60)
            secs = int(seconds % 60)
            timestamp = f"{minutes}:{secs:02d}"
            
            content = f"[{timestamp}] {moment.description}"
            
            doc = Document(
                text=content,
                doc_id=f"{moment.video_id}_{moment.timestamp_ms}",
                metadata={
                    "video_id": moment.video_id,
                    "timestamp_ms": moment.timestamp_ms,
                    "timestamp_str": timestamp,
                    "thumbnail_url": moment.thumbnail_url,
                    "source": "backtrack_video",
                },
            )
            documents.append(doc)
        
        return documents
