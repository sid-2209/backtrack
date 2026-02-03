"""
LangChain Integration for Backtrack

Provides VLM-native memory and retrieval for LangChain agents.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Type, TYPE_CHECKING
import logging
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings
    from langchain_core.callbacks import CallbackManagerForRetrieverRun

logger = logging.getLogger(__name__)


@dataclass
class BacktrackConfig:
    """Configuration for Backtrack LangChain integration."""
    api_key: str
    base_url: str = "https://api.backtrack.ai/v1"
    user_id: Optional[str] = None
    tenant_id: str = "default"
    auto_capture_attention: bool = True
    extract_scene_graphs: bool = True
    timeout: float = 30.0


class BacktrackVisualMemory:
    """
    LangChain Memory class for VLM-native memory with Backtrack.
    
    Automatically stores and retrieves visual memories with scene graphs,
    attention patterns, and cross-modal search.
    
    Example:
        from langchain_backtrack import BacktrackVisualMemory
        from langchain.agents import create_react_agent
        
        memory = BacktrackVisualMemory(
            api_key="bt_...",
            user_id="user_123",
            auto_capture_attention=True
        )
        
        agent = create_react_agent(
            llm=ChatOpenAI(model="gpt-4o"),
            tools=tools,
            memory=memory
        )
    """
    
    memory_key: str = "visual_history"
    human_prefix: str = "Human"
    ai_prefix: str = "AI"
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        tenant_id: str = "default",
        auto_capture_attention: bool = True,
        extract_scene_graphs: bool = True,
        k: int = 5,
        return_messages: bool = True,
    ):
        """
        Initialize Backtrack visual memory.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: Default user ID for memories
            tenant_id: Tenant ID for multi-tenancy
            auto_capture_attention: Capture VLM attention automatically
            extract_scene_graphs: Generate scene graphs for visual content
            k: Number of memories to retrieve
            return_messages: Return as chat messages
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
        self.auto_capture_attention = auto_capture_attention
        self.extract_scene_graphs = extract_scene_graphs
        self.k = k
        self.return_messages = return_messages
        
        # Track current context
        self._current_images: List[bytes] = []
        self._current_attention: Optional[bytes] = None
    
    @property
    def memory_variables(self) -> List[str]:
        """Memory variables exposed to the chain."""
        return [self.memory_key]
    
    def load_memory_variables(
        self,
        inputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Load relevant memories based on current input.
        
        Performs cross-modal search to find relevant visual memories.
        """
        query = inputs.get("input", inputs.get("question", ""))
        
        if not query:
            return {self.memory_key: []}
        
        user_id = inputs.get("user_id", self.user_id)
        if not user_id:
            return {self.memory_key: []}
        
        # Query memories with cross-modal search
        try:
            results = self._client.visual.query(
                user_id=user_id,
                text=query,
                top_k=self.k,
                include_scene_graph=self.extract_scene_graphs,
            )
            
            if self.return_messages:
                return {self.memory_key: self._format_as_messages(results)}
            else:
                return {self.memory_key: self._format_as_string(results)}
                
        except Exception as e:
            logger.warning(f"Failed to load Backtrack memories: {e}")
            return {self.memory_key: []}
    
    def save_context(
        self,
        inputs: Dict[str, Any],
        outputs: Dict[str, str],
    ) -> None:
        """
        Save the current interaction to memory.
        
        Stores visual content with scene graphs and attention.
        """
        user_id = inputs.get("user_id", self.user_id)
        if not user_id:
            return
        
        content = outputs.get("output", outputs.get("response", ""))
        
        # Store text memory
        self._client.store(
            user_id=user_id,
            content=f"{self.human_prefix}: {inputs.get('input', '')}\n{self.ai_prefix}: {content}",
            metadata={
                "tenant_id": self.tenant_id,
                "source": "langchain",
            },
        )
        
        # Store any captured visual content
        for image_bytes in self._current_images:
            try:
                from backtrack.visual import VisualContent
                
                self._client.visual.store(
                    user_id=user_id,
                    visual_content=VisualContent.from_bytes(image_bytes),
                    content=content,
                    extract_scene_graph=self.extract_scene_graphs,
                    attention_map=self._current_attention,
                    metadata={
                        "tenant_id": self.tenant_id,
                        "source": "langchain",
                    },
                )
            except Exception as e:
                logger.warning(f"Failed to store visual memory: {e}")
        
        # Clear captured content
        self._current_images = []
        self._current_attention = None
    
    def add_visual_content(self, image_bytes: bytes) -> None:
        """Add visual content to be stored with next interaction."""
        self._current_images.append(image_bytes)
    
    def set_attention(self, attention_bytes: bytes) -> None:
        """Set attention map to be stored with next interaction."""
        self._current_attention = attention_bytes
    
    def clear(self) -> None:
        """Clear memory state."""
        self._current_images = []
        self._current_attention = None
    
    def _format_as_messages(self, results) -> List[Any]:
        """Format results as LangChain messages."""
        try:
            from langchain_core.messages import AIMessage, HumanMessage
            
            messages = []
            for memory in results.memories:
                content = memory.content
                if memory.visual_content_url:
                    content += f"\n[Visual: {memory.visual_content_url}]"
                if memory.has_scene_graph:
                    content += "\n[Scene graph available]"
                
                # Parse into human/AI messages
                if self.ai_prefix in content:
                    parts = content.split(f"{self.ai_prefix}:")
                    if len(parts) > 1:
                        messages.append(HumanMessage(content=parts[0].replace(f"{self.human_prefix}:", "").strip()))
                        messages.append(AIMessage(content=parts[1].strip()))
                else:
                    messages.append(HumanMessage(content=content))
            
            return messages
        except ImportError:
            return self._format_as_string(results)
    
    def _format_as_string(self, results) -> str:
        """Format results as string."""
        lines = []
        for memory in results.memories:
            lines.append(memory.content)
            if memory.visual_content_url:
                lines.append(f"  [Visual: {memory.visual_content_url}]")
        return "\n".join(lines)


class BacktrackRetriever:
    """
    LangChain Retriever for Backtrack visual memories.
    
    Retrieves relevant visual memories as Documents with scene graph metadata.
    
    Example:
        from langchain_backtrack import BacktrackRetriever
        
        retriever = BacktrackRetriever(
            api_key="bt_...",
            user_id="user_123",
            cross_modal=True
        )
        
        docs = retriever.get_relevant_documents("revenue charts")
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        cross_modal: bool = True,
        include_scene_graphs: bool = True,
        k: int = 10,
        score_threshold: float = 0.3,
    ):
        """
        Initialize Backtrack retriever.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: Default user ID
            cross_modal: Enable cross-modal (text→visual) search
            include_scene_graphs: Include scene graph metadata
            k: Number of documents to retrieve
            score_threshold: Minimum similarity score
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
        self.k = k
        self.score_threshold = score_threshold
    
    def get_relevant_documents(
        self,
        query: str,
        *,
        user_id: Optional[str] = None,
        run_manager: Optional[Any] = None,
    ) -> List[Any]:
        """
        Retrieve relevant documents for a query.
        
        Args:
            query: Search query
            user_id: Override default user ID
            run_manager: LangChain callback manager
            
        Returns:
            List of Document objects
        """
        try:
            from langchain_core.documents import Document
        except ImportError:
            raise ImportError("langchain-core required: pip install langchain-core")
        
        user_id = user_id or self.user_id
        if not user_id:
            raise ValueError("user_id required")
        
        # Query Backtrack
        results = self._client.visual.query(
            user_id=user_id,
            text=query,
            top_k=self.k,
            score_threshold=self.score_threshold,
            include_scene_graph=self.include_scene_graphs,
        )
        
        # Convert to Documents
        documents = []
        for i, memory in enumerate(results.memories):
            metadata = {
                "memory_id": memory.id,
                "user_id": memory.user_id,
                "memory_type": memory.memory_type.value,
                "visual_content_url": memory.visual_content_url,
                "has_scene_graph": memory.has_scene_graph,
                "has_attention_map": memory.has_attention_map,
                "similarity": memory.similarity,
                "created_at": str(memory.created_at),
                **memory.metadata,
            }
            
            # Add scene graph if available
            if results.scene_graphs and i < len(results.scene_graphs):
                sg = results.scene_graphs[i]
                metadata["scene_graph"] = {
                    "node_count": len(sg.nodes),
                    "edge_count": len(sg.edges),
                    "objects": [n.label for n in sg.nodes[:10]],  # Top 10 objects
                }
            
            content = memory.content
            if memory.visual_content_url:
                content += f"\n\nVisual content: {memory.visual_content_url}"
            
            documents.append(Document(
                page_content=content,
                metadata=metadata,
            ))
        
        return documents
    
    async def aget_relevant_documents(
        self,
        query: str,
        *,
        user_id: Optional[str] = None,
        run_manager: Optional[Any] = None,
    ) -> List[Any]:
        """Async version of get_relevant_documents."""
        # For now, just call sync version
        # TODO: Implement with AsyncBacktrackClient
        return self.get_relevant_documents(query, user_id=user_id, run_manager=run_manager)


class BacktrackVectorStore:
    """
    LangChain VectorStore backed by Backtrack.
    
    Provides full vector store interface with VLM-native features.
    
    Example:
        from langchain_backtrack import BacktrackVectorStore
        
        vectorstore = BacktrackVectorStore(
            api_key="bt_...",
            user_id="user_123"
        )
        
        # Add documents
        vectorstore.add_texts(["Document 1", "Document 2"])
        
        # Similarity search
        results = vectorstore.similarity_search("query", k=5)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.backtrack.ai/v1",
        user_id: Optional[str] = None,
        tenant_id: str = "default",
        embedding: Optional[Any] = None,
    ):
        """
        Initialize Backtrack vector store.
        
        Args:
            api_key: Backtrack API key
            base_url: API base URL
            user_id: Default user ID
            tenant_id: Tenant ID
            embedding: Optional custom embedding model (uses Backtrack's by default)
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
        self._embedding = embedding
    
    def add_texts(
        self,
        texts: List[str],
        metadatas: Optional[List[dict]] = None,
        ids: Optional[List[str]] = None,
        **kwargs,
    ) -> List[str]:
        """
        Add texts to the vector store.
        
        Args:
            texts: List of texts to add
            metadatas: Optional metadata for each text
            ids: Optional IDs (generated if not provided)
            
        Returns:
            List of memory IDs
        """
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        memory_ids = []
        for i, text in enumerate(texts):
            meta = metadatas[i] if metadatas else {}
            meta["tenant_id"] = self.tenant_id
            
            result = self._client.store(
                user_id=user_id,
                content=text,
                metadata=meta,
            )
            memory_ids.append(result.get("memory_id", result.get("id", "")))
        
        return memory_ids
    
    def add_images(
        self,
        images: List[bytes],
        texts: Optional[List[str]] = None,
        metadatas: Optional[List[dict]] = None,
        **kwargs,
    ) -> List[str]:
        """
        Add images to the vector store.
        
        Args:
            images: List of image bytes
            texts: Optional descriptions for each image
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
            text = texts[i] if texts else ""
            meta = metadatas[i] if metadatas else {}
            meta["tenant_id"] = self.tenant_id
            
            result = self._client.visual.store(
                user_id=user_id,
                visual_content=VisualContent.from_bytes(image_bytes),
                content=text,
                extract_scene_graph=True,
                metadata=meta,
            )
            memory_ids.append(result.memory.id)
        
        return memory_ids
    
    def similarity_search(
        self,
        query: str,
        k: int = 4,
        **kwargs,
    ) -> List[Any]:
        """
        Search for similar documents.
        
        Args:
            query: Search query
            k: Number of results
            
        Returns:
            List of Document objects
        """
        try:
            from langchain_core.documents import Document
        except ImportError:
            raise ImportError("langchain-core required")
        
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        results = self._client.query(
            user_id=user_id,
            query=query,
            limit=k,
        )
        
        documents = []
        for memory in results.get("memories", []):
            documents.append(Document(
                page_content=memory.get("content", ""),
                metadata={
                    "memory_id": memory.get("id"),
                    "visual_content_url": memory.get("visual_content_url"),
                    "similarity": memory.get("similarity"),
                },
            ))
        
        return documents
    
    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        **kwargs,
    ) -> List[tuple]:
        """
        Search with similarity scores.
        
        Returns:
            List of (Document, score) tuples
        """
        docs = self.similarity_search(query, k=k, **kwargs)
        return [(doc, doc.metadata.get("similarity", 0.0)) for doc in docs]
    
    def delete(self, ids: List[str], **kwargs) -> None:
        """Delete documents by ID."""
        user_id = kwargs.get("user_id", self.user_id)
        if not user_id:
            raise ValueError("user_id required")
        
        for memory_id in ids:
            self._client.delete(user_id=user_id, memory_id=memory_id)
    
    @classmethod
    def from_texts(
        cls,
        texts: List[str],
        embedding: Optional[Any] = None,
        metadatas: Optional[List[dict]] = None,
        **kwargs,
    ) -> "BacktrackVectorStore":
        """Create a vector store from texts."""
        store = cls(embedding=embedding, **kwargs)
        store.add_texts(texts, metadatas=metadatas, **kwargs)
        return store
    
    def as_retriever(self, **kwargs) -> BacktrackRetriever:
        """Return a retriever for this vector store."""
        return BacktrackRetriever(
            api_key=self.api_key,
            user_id=self.user_id,
            **kwargs,
        )
