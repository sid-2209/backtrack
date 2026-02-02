"""
Backtrack Retrievers for LangChain

Cross-modal retrieval for RAG applications.
"""

from typing import Any, Dict, List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import Field, PrivateAttr

from backtrack import BacktrackClient


class BacktrackVisualRetriever(BaseRetriever):
    """
    LangChain retriever for Backtrack visual memories.
    
    Supports text-to-visual and visual-to-visual retrieval.
    
    Example:
        ```python
        from langchain_backtrack import BacktrackVisualRetriever
        
        retriever = BacktrackVisualRetriever(
            api_key="bt_...",
            user_id="user_123",
            include_scene_graphs=True,
        )
        
        # Use in RAG chain
        chain = RetrievalQA.from_chain_type(
            llm=llm,
            retriever=retriever,
        )
        ```
    """
    
    api_key: str = Field(description="Backtrack API key")
    user_id: str = Field(description="User ID")
    
    # Retrieval settings
    top_k: int = Field(default=5, description="Number of results")
    score_threshold: float = Field(default=0.3, description="Minimum similarity")
    include_scene_graphs: bool = Field(default=True)
    include_attention: bool = Field(default=False)
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        """Retrieve relevant visual memories."""
        # Query Backtrack
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query,
            limit=self.top_k,
            score_threshold=self.score_threshold,
            include_scene_graph=self.include_scene_graphs,
            include_attention=self.include_attention,
        )
        
        documents = []
        for mem in results.results:
            # Build document content
            content = mem.content or ""
            
            if mem.scene_graph and self.include_scene_graphs:
                content += f"\n\nScene Graph:\n{mem.scene_graph.to_text()}"
            
            # Build metadata
            metadata = {
                "memory_id": mem.id,
                "score": mem.score,
                "visual_url": mem.visual_content_url,
                "created_at": mem.created_at.isoformat() if mem.created_at else None,
                **(mem.metadata or {}),
            }
            
            if mem.scene_graph:
                metadata["objects"] = [obj.label for obj in mem.scene_graph.objects]
            
            documents.append(Document(
                page_content=content,
                metadata=metadata,
            ))
        
        return documents
    
    async def _aget_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        """Async retrieve."""
        # TODO: Implement async client
        return self._get_relevant_documents(query, run_manager=run_manager)


class BacktrackMultiModalRetriever(BaseRetriever):
    """
    Multi-modal retriever supporting text and image queries.
    
    Example:
        ```python
        retriever = BacktrackMultiModalRetriever(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Text query
        docs = retriever.get_relevant_documents("charts showing revenue")
        
        # Image query (via invoke with config)
        docs = retriever.invoke(
            "similar images",
            config={"configurable": {"reference_image": image_bytes}}
        )
        ```
    """
    
    api_key: str
    user_id: str
    top_k: int = 5
    score_threshold: float = 0.3
    include_scene_graphs: bool = True
    fusion_weight: float = Field(
        default=0.6,
        description="Weight for text vs visual similarity (0-1)",
    )
    
    _client: BacktrackClient = PrivateAttr()
    _reference_image: Optional[bytes] = PrivateAttr(default=None)
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def with_reference_image(self, image: bytes) -> "BacktrackMultiModalRetriever":
        """Set reference image for visual similarity."""
        self._reference_image = image
        return self
    
    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        """Multi-modal retrieval."""
        import base64
        
        # Prepare image if available
        image_b64 = None
        if self._reference_image:
            image_b64 = base64.b64encode(self._reference_image).decode()
        
        # Hybrid query
        results = self._client.visual.hybrid_query(
            user_id=self.user_id,
            text_query=query,
            image_base64=image_b64,
            limit=self.top_k,
            vector_weight=self.fusion_weight,
        )
        
        documents = []
        for mem in results.results:
            content = mem.content or ""
            
            if mem.scene_graph:
                content += f"\n\nObjects: {', '.join(obj.label for obj in mem.scene_graph.objects)}"
            
            documents.append(Document(
                page_content=content,
                metadata={
                    "memory_id": mem.id,
                    "score": mem.score,
                    "visual_url": mem.visual_content_url,
                    "retrieval_type": "hybrid",
                },
            ))
        
        # Clear reference image after use
        self._reference_image = None
        
        return documents


class BacktrackSceneGraphRetriever(BaseRetriever):
    """
    Retriever using scene graph spatial queries.
    
    Example:
        ```python
        retriever = BacktrackSceneGraphRetriever(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Spatial query
        docs = retriever.get_relevant_documents(
            "chart left_of table"
        )
        ```
    """
    
    api_key: str
    user_id: str
    top_k: int = 10
    
    _client: BacktrackClient = PrivateAttr()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._client = BacktrackClient(api_key=self.api_key)
    
    def _parse_spatial_query(self, query: str) -> Dict[str, str]:
        """Parse spatial query into components."""
        # Simple parsing: "subject relation target"
        parts = query.lower().split()
        
        relations = [
            "left_of", "right_of", "above", "below",
            "contains", "near", "overlaps", "adjacent_to",
        ]
        
        for i, part in enumerate(parts):
            if part in relations:
                return {
                    "subject": " ".join(parts[:i]),
                    "relation": part,
                    "target": " ".join(parts[i+1:]),
                }
        
        # Fallback: treat as text query
        return {"text": query}
    
    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        """Retrieve using spatial queries."""
        parsed = self._parse_spatial_query(query)
        
        if "text" in parsed:
            # Fallback to text query
            results = self._client.visual.query(
                user_id=self.user_id,
                query=parsed["text"],
                limit=self.top_k,
            )
        else:
            # Spatial query
            results = self._client.visual.spatial_query(
                user_id=self.user_id,
                subject=parsed["subject"],
                relation=parsed["relation"],
                target=parsed["target"],
                limit=self.top_k,
            )
        
        documents = []
        for mem in results.results:
            content = mem.content or f"Visual memory with spatial match"
            
            if mem.scene_graph:
                # Include relevant relationships
                rels = [
                    f"{r.subject} {r.relation} {r.target}"
                    for r in mem.scene_graph.relationships[:5]
                ]
                content += f"\nRelationships: {'; '.join(rels)}"
            
            documents.append(Document(
                page_content=content,
                metadata={
                    "memory_id": mem.id,
                    "visual_url": mem.visual_content_url,
                    "query_type": "spatial",
                },
            ))
        
        return documents
