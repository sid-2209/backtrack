"""
Backtrack Vector and Image Stores for LlamaIndex

Provides storage backends for visual memories.
"""

from typing import Any, Dict, List, Optional

from llama_index.core.schema import BaseNode, TextNode, ImageNode
from llama_index.core.vector_stores.types import (
    VectorStore,
    VectorStoreQuery,
    VectorStoreQueryResult,
)
from pydantic import PrivateAttr

from backtrack import BacktrackClient


class BacktrackVectorStore(VectorStore):
    """
    LlamaIndex vector store backed by Backtrack.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackVectorStore
        from llama_index.core import VectorStoreIndex
        
        vector_store = BacktrackVectorStore(
            api_key="bt_...",
            user_id="user_123",
        )
        
        index = VectorStoreIndex.from_vector_store(vector_store)
        ```
    """
    
    stores_text: bool = True
    is_embedding_query: bool = False
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        collection: str = "default",
        **kwargs,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.collection = collection
        self._client = BacktrackClient(api_key=api_key)
    
    @property
    def client(self) -> BacktrackClient:
        """Return Backtrack client."""
        return self._client
    
    def add(
        self,
        nodes: List[BaseNode],
        **add_kwargs: Any,
    ) -> List[str]:
        """Add nodes to the store."""
        ids = []
        
        for node in nodes:
            # Extract image if present
            image_b64 = None
            if isinstance(node, ImageNode) and node.image:
                import base64
                if isinstance(node.image, bytes):
                    image_b64 = base64.b64encode(node.image).decode()
                elif isinstance(node.image, str):
                    image_b64 = node.image
            
            # Store in Backtrack
            result = self._client.visual.store(
                user_id=self.user_id,
                content=node.get_content(),
                image_base64=image_b64,
                metadata={
                    "node_id": node.node_id,
                    "collection": self.collection,
                    **(node.metadata or {}),
                },
            )
            
            ids.append(result.id)
        
        return ids
    
    def delete(self, ref_doc_id: str, **delete_kwargs: Any) -> None:
        """Delete a document from the store."""
        self._client.delete(
            user_id=self.user_id,
            memory_id=ref_doc_id,
        )
    
    def query(
        self,
        query: VectorStoreQuery,
        **kwargs: Any,
    ) -> VectorStoreQueryResult:
        """Query the vector store."""
        # Query Backtrack
        results = self._client.visual.query(
            user_id=self.user_id,
            query=query.query_str or "",
            limit=query.similarity_top_k or 10,
            metadata_filter={"collection": self.collection},
        )
        
        nodes = []
        similarities = []
        ids = []
        
        for mem in results.results:
            node = TextNode(
                text=mem.content or "",
                id_=mem.id,
                metadata={
                    "visual_url": mem.visual_content_url,
                    **(mem.metadata or {}),
                },
            )
            nodes.append(node)
            similarities.append(mem.score)
            ids.append(mem.id)
        
        return VectorStoreQueryResult(
            nodes=nodes,
            similarities=similarities,
            ids=ids,
        )


class BacktrackImageStore:
    """
    Image store for LlamaIndex multi-modal pipelines.
    
    Example:
        ```python
        from llama_index_backtrack import BacktrackImageStore
        
        image_store = BacktrackImageStore(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Store image
        memory_id = image_store.add_image(
            image_bytes,
            description="Dashboard screenshot",
        )
        
        # Retrieve similar images
        similar = image_store.find_similar(
            reference_image,
            top_k=5,
        )
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        generate_scene_graphs: bool = True,
    ):
        self.api_key = api_key
        self.user_id = user_id
        self.generate_scene_graphs = generate_scene_graphs
        self._client = BacktrackClient(api_key=api_key)
    
    def add_image(
        self,
        image: bytes,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Add an image to the store."""
        import base64
        
        image_b64 = base64.b64encode(image).decode()
        
        result = self._client.visual.store(
            user_id=self.user_id,
            content=description or "",
            image_base64=image_b64,
            generate_scene_graph=self.generate_scene_graphs,
            metadata=metadata or {},
        )
        
        return result.id
    
    def add_images(
        self,
        images: List[bytes],
        descriptions: Optional[List[str]] = None,
    ) -> List[str]:
        """Add multiple images."""
        ids = []
        descriptions = descriptions or [None] * len(images)
        
        for image, desc in zip(images, descriptions):
            id_ = self.add_image(image, desc)
            ids.append(id_)
        
        return ids
    
    def get_image(self, memory_id: str) -> Optional[Dict[str, Any]]:
        """Get image by ID."""
        result = self._client.visual.get(
            user_id=self.user_id,
            memory_id=memory_id,
        )
        
        if result:
            return {
                "id": result.id,
                "url": result.visual_content_url,
                "content": result.content,
                "scene_graph": result.scene_graph,
                "metadata": result.metadata,
            }
        
        return None
    
    def find_similar(
        self,
        reference_image: bytes,
        top_k: int = 5,
        text_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Find images similar to reference."""
        import base64
        
        image_b64 = base64.b64encode(reference_image).decode()
        
        results = self._client.visual.query(
            user_id=self.user_id,
            query=text_query or "",
            image_base64=image_b64,
            limit=top_k,
        )
        
        return [
            {
                "id": mem.id,
                "url": mem.visual_content_url,
                "score": mem.score,
                "content": mem.content,
            }
            for mem in results.results
        ]
    
    def spatial_query(
        self,
        subject: str,
        relation: str,
        target: str,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """Query by spatial relationships."""
        results = self._client.visual.spatial_query(
            user_id=self.user_id,
            subject=subject,
            relation=relation,
            target=target,
            limit=top_k,
        )
        
        return [
            {
                "id": mem.id,
                "url": mem.visual_content_url,
                "content": mem.content,
                "scene_graph": mem.scene_graph,
            }
            for mem in results.results
        ]
    
    def delete(self, memory_id: str) -> bool:
        """Delete an image."""
        try:
            self._client.delete(
                user_id=self.user_id,
                memory_id=memory_id,
            )
            return True
        except Exception:
            return False
