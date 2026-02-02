"""
Backtrack Callbacks for LangChain

Capture VLM attention and log interactions.
"""

from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult
from pydantic import PrivateAttr

from backtrack import BacktrackClient


class BacktrackCallbackHandler(BaseCallbackHandler):
    """
    Callback handler that logs LangChain interactions to Backtrack.
    
    Example:
        ```python
        from langchain_backtrack import BacktrackCallbackHandler
        
        handler = BacktrackCallbackHandler(
            api_key="bt_...",
            user_id="user_123",
        )
        
        llm = ChatOpenAI(callbacks=[handler])
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        session_id: Optional[str] = None,
        log_prompts: bool = True,
        log_completions: bool = True,
        log_tools: bool = True,
    ):
        super().__init__()
        self.api_key = api_key
        self.user_id = user_id
        self.session_id = session_id
        self.log_prompts = log_prompts
        self.log_completions = log_completions
        self.log_tools = log_tools
        self._client = BacktrackClient(api_key=api_key)
        self._current_run: Dict[str, Any] = {}
    
    def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Log LLM start."""
        self._current_run[str(run_id)] = {
            "prompts": prompts,
            "model": serialized.get("name", "unknown"),
            "tags": tags,
        }
    
    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        """Log LLM completion."""
        run_data = self._current_run.pop(str(run_id), {})
        
        if self.log_completions:
            # Extract completion text
            completions = []
            for gen_list in response.generations:
                for gen in gen_list:
                    completions.append(gen.text)
            
            # Store interaction
            self._client.store(
                user_id=self.user_id,
                content=f"LLM Interaction:\nPrompt: {run_data.get('prompts', [''])[0][:500]}\nCompletion: {completions[0][:500] if completions else ''}",
                metadata={
                    "type": "llm_interaction",
                    "model": run_data.get("model"),
                    "session_id": self.session_id,
                    "tags": run_data.get("tags"),
                },
            )
    
    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        inputs: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Log tool invocation."""
        if self.log_tools:
            self._current_run[str(run_id)] = {
                "tool": serialized.get("name", "unknown"),
                "input": input_str[:500],
            }
    
    def on_tool_end(
        self,
        output: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        """Log tool result."""
        if self.log_tools:
            run_data = self._current_run.pop(str(run_id), {})
            
            self._client.store(
                user_id=self.user_id,
                content=f"Tool: {run_data.get('tool')}\nInput: {run_data.get('input')}\nOutput: {output[:500]}",
                metadata={
                    "type": "tool_invocation",
                    "tool": run_data.get("tool"),
                    "session_id": self.session_id,
                },
            )


class AttentionCaptureCallback(BaseCallbackHandler):
    """
    Callback that captures VLM attention patterns.
    
    Works with models that expose attention weights.
    
    Example:
        ```python
        from langchain_backtrack import AttentionCaptureCallback
        
        callback = AttentionCaptureCallback(
            api_key="bt_...",
            user_id="user_123",
        )
        
        # Use with vision model
        llm = ChatOpenAI(
            model="gpt-4o",
            callbacks=[callback],
        )
        ```
    """
    
    def __init__(
        self,
        api_key: str,
        user_id: str,
        capture_images: bool = True,
        model_name: str = "gpt-4o",
    ):
        super().__init__()
        self.api_key = api_key
        self.user_id = user_id
        self.capture_images = capture_images
        self.model_name = model_name
        self._client = BacktrackClient(api_key=api_key)
        self._pending_images: List[str] = []
    
    def on_chat_model_start(
        self,
        serialized: Dict[str, Any],
        messages: List[List[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Capture images from messages."""
        if not self.capture_images:
            return
        
        self._pending_images = []
        
        for msg_list in messages:
            for msg in msg_list:
                # Check for image content
                if hasattr(msg, "content") and isinstance(msg.content, list):
                    for item in msg.content:
                        if isinstance(item, dict) and item.get("type") == "image_url":
                            url = item.get("image_url", {}).get("url", "")
                            if url.startswith("data:image"):
                                # Base64 image
                                self._pending_images.append(url.split(",", 1)[-1])
    
    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        """Store visual interaction with attention placeholder."""
        if not self._pending_images:
            return
        
        # Extract response text
        response_text = ""
        for gen_list in response.generations:
            for gen in gen_list:
                response_text += gen.text
        
        # Store each image with the interaction
        for i, image_b64 in enumerate(self._pending_images):
            try:
                # Store visual memory with attention capture
                self._client.visual.store(
                    user_id=self.user_id,
                    content=f"VLM Analysis: {response_text[:500]}",
                    image_base64=image_b64,
                    metadata={
                        "type": "vlm_attention",
                        "model": self.model_name,
                        "image_index": i,
                    },
                )
            except Exception:
                pass  # Silently fail for callback
        
        self._pending_images = []
