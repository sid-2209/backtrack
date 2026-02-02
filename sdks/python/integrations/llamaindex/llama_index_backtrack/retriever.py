"""
Backtrack Retrievers for LlamaIndex

Cross-modal retrieval with scene graph support.
"""

from typing import Any, List, Optional

from llama_index.core.base.base_retriever import BaseRetriever
from llama_index.core.schema import (
    NodeWithScore,
    TextNode,
    ImageNode,
    QueryBundle,
    QueryType,
)
from pydantic import Field, PrivateAttr

from backtrack import BacktrackClient


class BacktrackRetriever(BaseRetriever):
    """
    LlamaIndex retriever for Backtrack visual memories.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackRetriever
        
        retriever = BacktrackRetriever(
            api_key="bt_...",
            user_id="user_123",
        )
        
        nodes = retriever.retrieve("charts showing quarterly revenue")
        ```
    """
    
    api_key: str = Field(description="Backtrack API key")
    user_id: str = Field(description="User ID")
    top_k: int = Field(default=5)
    score_threshold: float = Field(default=0.3)
    include_scene_graph: bool = Field(default=True)
    include_images: bool = Field(default=True)
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        top_k: int = 5,
        score_threshold: float = 0.3,
        include_scene_graph: bool = True,
        include_images: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self.top_k = top_k
        self.score_threshold = score_threshold
        self.include_scene_graph = include_scene_graph
        self.include_images = include_images
        self._client = BacktrackClient(api_key=api_key)
    
    def _retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        """Retrieve nodes from Backtrack."""
        # Query Backtrack
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query_bundle.query_str,
            limit=self.top_k,
            score_threshold=self.score_threshold,
            include_scene_graph=self.include_scene_graph,
        )
        
        nodes_with_scores = []
        
        for mem in results.results:
            # Build node content
            content = mem.content or ""
            
            if mem.scene_graph and self.include_scene_graph:
                # Add scene graph information
                objects = [f"{obj.label} ({obj.confidence:.2f})" 
                          for obj in mem.scene_graph.objects[:10]]
                content += f"\n\nDetected Objects: {', '.join(objects)}"
                
                if mem.scene_graph.relationships:
                    rels = [f"{r.subject} {r.relation} {r.target}"
                           for r in mem.scene_graph.relationships[:5]]
                    content += f"\nSpatial Relations: {'; '.join(rels)}"
            
            # Create appropriate node type
            if self.include_images and mem.visual_content_url:
                node = ImageNode(
                    text=content,
                    image_url=mem.visual_content_url,
                    metadata={
                        "memory_id": mem.id,
                        "created_at": mem.created_at.isoformat() if mem.created_at else None,
                        "source": "backtrack",
                        **(mem.metadata or {}),
                    },
                )
            else:
                node = TextNode(
                    text=content,
                    metadata={
                        "memory_id": mem.id,
                        "visual_url": mem.visual_content_url,
                        "created_at": mem.created_at.isoformat() if mem.created_at else None,
                        "source": "backtrack",
                        **(mem.metadata or {}),
                    },
                )
            
            nodes_with_scores.append(
                NodeWithScore(node=node, score=mem.score)
            )
        
        return nodes_with_scores


class BacktrackMultiModalRetriever(BaseRetriever):
    """
    Multi-modal retriever supporting text and image queries.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackMultiModalRetriever
        
        retriever = BacktrackMultiModalRetriever(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Set reference image for similarity
        retriever.set_reference_image(image_bytes)
        
        nodes = retriever.retrieve("similar diagrams")
        ```
    """
    
    api_key: str
    user_id: str
    top_k: int = 5
    fusion_weight: float = Field(
        default=0.6,
        description="Text vs visual weight (0=visual only, 1=text only)",
    )
    
    _client: BacktrackClient = PrivateAttr()
    _reference_image: Optional[bytes] = PrivateAttr(default=None)
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        top_k: int = 5,
        fusion_weight: float = 0.6,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self.top_k = top_k
        self.fusion_weight = fusion_weight
        self._client = BacktrackClient(api_key=api_key)
    
    def set_reference_image(self, image: bytes) -> None:
        """Set reference image for visual similarity."""
        self._reference_image = image
    
    def _retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        """Multi-modal retrieval."""
        import base64
        
        image_b64 = None
        if self._reference_image:
            image_b64 = base64.b64encode(self._reference_image).decode()
        
        # Hybrid query
        results = self._client.visual.hybrid_query(
            user_id=self.user_id,
            text_query=query_bundle.query_str,
            image_base64=image_b64,
            limit=self.top_k,
            vector_weight=self.fusion_weight,
        )
        
        nodes_with_scores = []
        
        for mem in results.results:
            node = ImageNode(
                text=mem.content or "Visual memory",
                image_url=mem.visual_content_url,
                metadata={
                    "memory_id": mem.id,
                    "retrieval_type": "hybrid",
                    "source": "backtrack",
                },
            ) if mem.visual_content_url else TextNode(
                text=mem.content or "",
                metadata={"memory_id": mem.id},
            )
            
            nodes_with_scores.append(
                NodeWithScore(node=node, score=mem.score)
            )
        
        # Clear reference image
        self._reference_image = None
        
        return nodes_with_scores


class BacktrackSpatialRetriever(BaseRetriever):
    """
    Retriever using scene graph spatial queries.
    
    Example:
        ```python
        retriever = BacktrackSpatialRetriever(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Query with spatial relations
        nodes = retriever.retrieve("chart left_of table")
        ```
    """
    
    api_key: str
    user_id: str
    top_k: int = 10
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, api_key: str, user_id: str, top_k: int = 10, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.user_id = user_id
        self.top_k = top_k
        self._client = BacktrackClient(api_key=api_key)
    
    def _parse_spatial_query(self, query: str) -> dict:
        """Parse spatial query into components."""
        parts = query.lower().split()
        relations = ["left_of", "right_of", "above", "below", "contains", "near"]
        
        for i, part in enumerate(parts):
            if part in relations:
                return {
                    "subject": " ".join(parts[:i]),
                    "relation": part,
                    "target": " ".join(parts[i+1:]),
                }
        
        return {"text": query}
    
    def _retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        """Retrieve using spatial queries."""
        parsed = self._parse_spatial_query(query_bundle.query_str)
        
        if "text" in parsed:
            results = self._client.visual.query(
                user_id=self.user_id,
                query=parsed["text"],
                limit=self.top_k,
            )
        else:
            results = self._client.visual.spatial_query(
                user_id=self.user_id,
                subject=parsed["subject"],
                relation=parsed["relation"],
                target=parsed["target"],
                limit=self.top_k,
            )
        
        nodes_with_scores = []
        for mem in results.results:
            content = mem.content or "Spatial match"
            if mem.scene_graph:
                rels = [f"{r.subject} {r.relation} {r.target}"
                       for r in mem.scene_graph.relationships[:5]]
                content += f"\nRelations: {'; '.join(rels)}"
            
            node = TextNode(
                text=content,
                metadata={
                    "memory_id": mem.id,
                    "visual_url": mem.visual_content_url,
                    "query_type": "spatial",
                },
            )
            nodes_with_scores.append(
                NodeWithScore(node=node, score=mem.score if hasattr(mem, 'score') else 1.0)
            )
        
        return nodes_with_scores
