"""
LlamaIndex Integration for Backtrack

Provides VLM-native retrieval and indexing for LlamaIndex.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, TYPE_CHECKING
import logging
from dataclasses import dataclass

if TYPE_CHECKING:
    from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode
    from llama_index.core.callbacks import CallbackManager

logger = logging.getLogger(__name__)


class BacktrackVisualRetriever:
    """
    LlamaIndex Retriever for Backtrack visual memories.
    
    Retrieves relevant visual memories with scene graphs and cross-modal search.
    
    Example:
        from llama_index.core import VectorStoreIndex
        from backtrack.integrations.llamaindex import BacktrackVisualRetriever
        
        retriever = BacktrackVisualRetriever(
            api_key="bt_...",
            user_id="user_123",
            cross_modal=True,
            include_scene_graphs=True
        )
        
        query_engine = index.as_query_engine(retriever=retriever)
        response = query_engine.query("What charts showed declining revenue?")
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        cross_modal: bool = True,
        include_scene_graphs: bool = True,
        include_attention: bool = False,
        similarity_top_k: int = 10,
        score_threshold: float = 0.3,
        callback_manager: Optional[Any] = None,
    ):
        """
        Initialize Backtrack retriever.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: Default user ID for queries
            cross_modal: Enable cross-modal (text→visual) search
            include_scene_graphs: Include scene graph data in results
            include_attention: Include attention maps in results
            similarity_top_k: Number of results to retrieve
            score_threshold: Minimum similarity score
            callback_manager: LlamaIndex callback manager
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
        self.cross_modal = cross_modal
        self.include_scene_graphs = include_scene_graphs
        self.include_attention = include_attention
        self.similarity_top_k = similarity_top_k
        self.score_threshold = score_threshold
        self.callback_manager = callback_manager
    
    def _retrieve(
        self,
        query_bundle: Any,
    ) -> List[Any]:
        """
        Retrieve nodes from Backtrack.
        
        Args:
            query_bundle: LlamaIndex QueryBundle
            
        Returns:
            List of NodeWithScore objects
        """
        try:
            from llama_index.core.schema import NodeWithScore, TextNode
        except ImportError:
            raise ImportError("llama-index required: pip install llama-index")
        
        # Extract query string
        if hasattr(query_bundle, 'query_str'):
            query = query_bundle.query_str
        else:
            query = str(query_bundle)
        
        if not self.user_id:
            raise ValueError("user_id required")
        
        # Query Backtrack
        results = self._client.visual.query(
            user_id=self.user_id,
            text=query,
            top_k=self.similarity_top_k,
            score_threshold=self.score_threshold,
            include_scene_graph=self.include_scene_graphs,
        )
        
        # Convert to LlamaIndex nodes
        nodes = []
        for i, memory in enumerate(results.memories):
            # Build metadata
            metadata = {
                "memory_id": memory.id,
                "user_id": memory.user_id,
                "memory_type": memory.memory_type.value,
                "visual_content_url": memory.visual_content_url,
                "has_scene_graph": memory.has_scene_graph,
                "has_attention_map": memory.has_attention_map,
                "created_at": str(memory.created_at),
            }
            metadata.update(memory.metadata)
            
            # Add scene graph summary if available
            if results.scene_graphs and i < len(results.scene_graphs):
                sg = results.scene_graphs[i]
                metadata["scene_graph"] = {
                    "id": sg.id,
                    "node_count": len(sg.nodes),
                    "edge_count": len(sg.edges),
                    "objects": [
                        {"label": n.label, "confidence": n.confidence}
                        for n in sg.nodes[:20]  # Top 20 objects
                    ],
                    "relationships": [
                        {"source": e.source_id, "relation": e.relation, "target": e.target_id}
                        for e in sg.edges[:20]  # Top 20 relationships
                    ],
                }
            
            # Build content
            content = memory.content or ""
            if memory.visual_content_url:
                content += f"\n\n[Visual Content: {memory.visual_content_url}]"
            
            if memory.has_scene_graph and results.scene_graphs and i < len(results.scene_graphs):
                sg = results.scene_graphs[i]
                objects = ", ".join([n.label for n in sg.nodes[:10]])
                content += f"\n[Detected objects: {objects}]"
            
            # Create node
            node = TextNode(
                text=content,
                metadata=metadata,
                id_=memory.id,
            )
            
            score = memory.similarity or 0.0
            nodes.append(NodeWithScore(node=node, score=score))
        
        return nodes
    
    def retrieve(self, query: str) -> List[Any]:
        """
        Convenience method to retrieve with string query.
        
        Args:
            query: Search query string
            
        Returns:
            List of NodeWithScore objects
        """
        try:
            from llama_index.core.schema import QueryBundle
            return self._retrieve(QueryBundle(query_str=query))
        except ImportError:
            # Fallback without QueryBundle
            return self._retrieve(query)
    
    async def _aretrieve(self, query_bundle: Any) -> List[Any]:
        """Async retrieve implementation."""
        # TODO: Implement with AsyncBacktrackClient
        return self._retrieve(query_bundle)


class BacktrackVectorIndex:
    """
    LlamaIndex VectorStoreIndex backed by Backtrack.
    
    Provides full vector index interface with VLM-native features.
    
    Example:
        from backtrack.integrations.llamaindex import BacktrackVectorIndex
        from llama_index.core.schema import Document
        
        index = BacktrackVectorIndex(
            api_key="bt_...",
            user_id="user_123"
        )
        
        # Add documents
        documents = [Document(text="Revenue report Q3 2025")]
        index.add_documents(documents)
        
        # Query
        query_engine = index.as_query_engine()
        response = query_engine.query("What was in the Q3 report?")
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        tenant_id: str = "default",
        extract_scene_graphs: bool = True,
    ):
        """
        Initialize Backtrack index.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: Default user ID
            tenant_id: Tenant ID for multi-tenancy
            extract_scene_graphs: Generate scene graphs for visual content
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
    
    def add_documents(
        self,
        documents: List[Any],
        **kwargs,
    ) -> List[str]:
        """
        Add documents to the index.
        
        Args:
            documents: List of LlamaIndex Document objects
            
        Returns:
            List of memory IDs
        """
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        memory_ids = []
        for doc in documents:
            text = doc.text if hasattr(doc, 'text') else str(doc)
            metadata = doc.metadata if hasattr(doc, 'metadata') else {}
            metadata["tenant_id"] = self.tenant_id
            
            # Check for visual content in metadata
            visual_bytes = metadata.pop("visual_content", None)
            
            if visual_bytes:
                from backtrack.visual import VisualContent
                
                result = self._client.visual.store(
                    user_id=user_id,
                    visual_content=VisualContent.from_bytes(visual_bytes),
                    content=text,
                    extract_scene_graph=self.extract_scene_graphs,
                    metadata=metadata,
                )
                memory_ids.append(result.memory.id)
            else:
                result = self._client.store(
                    user_id=user_id,
                    content=text,
                    metadata=metadata,
                )
                memory_ids.append(result.get("memory_id", result.get("id", "")))
        
        return memory_ids
    
    def add_images(
        self,
        images: List[bytes],
        descriptions: Optional[List[str]] = None,
        metadatas: Optional[List[dict]] = None,
        **kwargs,
    ) -> List[str]:
        """
        Add images to the index.
        
        Args:
            images: List of image bytes
            descriptions: Optional descriptions for each image
            metadatas: Optional metadata for each image
            
        Returns:
            List of memory IDs
        """
        from backtrack.visual import VisualContent
        
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        memory_ids = []
        for i, image_bytes in enumerate(images):
            description = descriptions[i] if descriptions else ""
            metadata = metadatas[i] if metadatas else {}
            metadata["tenant_id"] = self.tenant_id
            
            result = self._client.visual.store(
                user_id=user_id,
                visual_content=VisualContent.from_bytes(image_bytes),
                content=description,
                extract_scene_graph=self.extract_scene_graphs,
                metadata=metadata,
            )
            memory_ids.append(result.memory.id)
        
        return memory_ids
    
    def delete(self, doc_ids: List[str], **kwargs) -> None:
        """Delete documents by ID."""
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        for memory_id in doc_ids:
            self._client.delete(user_id=user_id, memory_id=memory_id)
    
    def as_retriever(self, **kwargs) -> BacktrackVisualRetriever:
        """Get a retriever for this index."""
        return BacktrackVisualRetriever(
            api_key=self.api_key,
            user_id=self.user_id,
            **kwargs,
        )
    
    def as_query_engine(self, **kwargs) -> Any:
        """
        Get a query engine for this index.
        
        Returns:
            LlamaIndex RetrieverQueryEngine
        """
        try:
            from llama_index.core.query_engine import RetrieverQueryEngine
        except ImportError:
            raise ImportError("llama-index required: pip install llama-index")
        
        retriever = self.as_retriever(**kwargs)
        return RetrieverQueryEngine.from_args(retriever=retriever, **kwargs)


class BacktrackNodeParser:
    """
    LlamaIndex NodeParser that preserves visual metadata.
    
    Parses documents while preserving visual content references and scene graphs.
    """
    
    def __init__(
        self,
        chunk_size: int = 1024,
        chunk_overlap: int = 200,
        include_metadata: bool = True,
    ):
        """
        Initialize node parser.
        
        Args:
            chunk_size: Maximum chunk size
            chunk_overlap: Overlap between chunks
            include_metadata: Include metadata in nodes
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.include_metadata = include_metadata
    
    def get_nodes_from_documents(
        self,
        documents: List[Any],
        **kwargs,
    ) -> List[Any]:
        """
        Parse documents into nodes.
        
        Args:
            documents: List of documents
            
        Returns:
            List of nodes
        """
        try:
            from llama_index.core.schema import TextNode
        except ImportError:
            raise ImportError("llama-index required")
        
        nodes = []
        for doc in documents:
            text = doc.text if hasattr(doc, 'text') else str(doc)
            metadata = doc.metadata if hasattr(doc, 'metadata') else {}
            
            # Simple chunking
            chunks = self._chunk_text(text)
            
            for i, chunk in enumerate(chunks):
                node_metadata = metadata.copy() if self.include_metadata else {}
                node_metadata["chunk_index"] = i
                node_metadata["total_chunks"] = len(chunks)
                
                nodes.append(TextNode(
                    text=chunk,
                    metadata=node_metadata,
                ))
        
        return nodes
    
    def _chunk_text(self, text: str) -> List[str]:
        """Simple text chunking."""
        if len(text) <= self.chunk_size:
            return [text]
        
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            
            # Try to find a sentence boundary
            if end < len(text):
                for sep in ['. ', '.\n', '\n\n', '\n', ' ']:
                    last_sep = text[start:end].rfind(sep)
                    if last_sep > self.chunk_size * 0.5:
                        end = start + last_sep + len(sep)
                        break
            
            chunks.append(text[start:end].strip())
            start = end - self.chunk_overlap
        
        return chunks
