"""
Attention Capture API

Automatically capture and store VLM attention patterns.
"""

from contextlib import contextmanager
from typing import Optional, Any, Generator
import base64
import io

from backtrack.config import BacktrackConfig
from backtrack.visual import VisualContent, VisualMemory


class AttentionCapture:
    """
    Capture VLM attention patterns and store with memories.
    
    Supports:
    - OpenAI GPT-4V/GPT-4o
    - Anthropic Claude 3
    - Google Gemini Pro Vision
    
    Example:
        from backtrack import BacktrackClient, AttentionCapture
        
        client = BacktrackClient(api_key="bt_...")
        
        with AttentionCapture(client, model="gpt-4o") as capture:
            response = openai.chat.completions.create(
                model="gpt-4o",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Analyze this chart"},
                        {"type": "image_url", "image_url": {"url": image_url}}
                    ]
                }]
            )
            
            memory = capture.store_with_attention(
                user_id="user_123",
                content=response.choices[0].message.content,
                visual_content=image_bytes
            )
    """
    
    def __init__(
        self,
        client: Any,  # BacktrackClient
        model: str = "gpt-4o",
        extract_attention: bool = True,
    ):
        self.client = client
        self.model = model
        self.extract_attention = extract_attention
        
        self._current_attention: Optional[bytes] = None
        self._current_context: Optional[str] = None
    
    def __enter__(self) -> "AttentionCapture":
        return self
    
    def __exit__(self, *args) -> None:
        self._current_attention = None
        self._current_context = None
    
    def set_attention(
        self,
        attention_map: bytes,
        context: Optional[str] = None,
    ) -> None:
        """
        Manually set attention map to store with next memory.
        
        Args:
            attention_map: Attention heatmap as image bytes
            context: Optional context about the task
        """
        self._current_attention = attention_map
        self._current_context = context
    
    def store_with_attention(
        self,
        user_id: str,
        visual_content: VisualContent,
        content: str,
        *,
        extract_scene_graph: bool = True,
        metadata: Optional[dict] = None,
    ):
        """
        Store visual memory with captured attention.
        
        Args:
            user_id: User identifier
            visual_content: Visual content
            content: Text content / VLM response
            extract_scene_graph: Extract scene graph
            metadata: Additional metadata
        
        Returns:
            VisualMemoryResult
        """
        meta = metadata or {}
        meta["vlm_model"] = self.model
        if self._current_context:
            meta["task_context"] = self._current_context
        
        return self.client.visual.store(
            user_id=user_id,
            visual_content=visual_content,
            content=content,
            extract_scene_graph=extract_scene_graph,
            attention_map=self._current_attention,
            metadata=meta,
        )
    
    @classmethod
    def extract_from_openai(
        cls,
        response: Any,
        image_size: tuple[int, int] = (384, 384),
    ) -> Optional[bytes]:
        """
        Extract attention from OpenAI response (if available).
        
        Note: OpenAI doesn't expose attention directly. This is a placeholder
        for when such functionality becomes available, or for custom models.
        
        Args:
            response: OpenAI API response
            image_size: Size to generate attention map
        
        Returns:
            Attention map as PNG bytes, or None
        """
        # OpenAI doesn't currently expose attention patterns
        # This would need to be implemented when/if that changes
        return None
    
    @classmethod
    def extract_from_anthropic(
        cls,
        response: Any,
        image_size: tuple[int, int] = (384, 384),
    ) -> Optional[bytes]:
        """
        Extract attention from Anthropic Claude response.
        
        Note: Anthropic doesn't expose attention directly.
        
        Args:
            response: Anthropic API response
            image_size: Size to generate attention map
        
        Returns:
            Attention map as PNG bytes, or None
        """
        return None
    
    @classmethod
    def generate_saliency_map(
        cls,
        image: VisualContent,
        focus_regions: list[dict],
    ) -> bytes:
        """
        Generate a synthetic attention/saliency map.
        
        Useful when VLM doesn't provide attention but you know
        which regions are important.
        
        Args:
            image: Original image
            focus_regions: List of {"bbox": {...}, "weight": 0.0-1.0}
        
        Returns:
            Attention map as PNG bytes
        """
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            raise ImportError("PIL and numpy required for saliency map generation")
        
        # Load original image to get dimensions
        pil_image = image.to_pil()
        width, height = pil_image.size
        
        # Create empty attention map
        attention = np.zeros((height, width), dtype=np.float32)
        
        # Add Gaussian blobs for each focus region
        for region in focus_regions:
            bbox = region.get("bbox", {})
            weight = region.get("weight", 1.0)
            
            # Get center of region
            cx = bbox.get("x", 0) + bbox.get("width", 0) / 2
            cy = bbox.get("y", 0) + bbox.get("height", 0) / 2
            
            # Gaussian standard deviation based on region size
            sigma_x = bbox.get("width", 50) / 2
            sigma_y = bbox.get("height", 50) / 2
            
            # Create coordinate grids
            y, x = np.ogrid[:height, :width]
            
            # Add Gaussian
            gaussian = np.exp(-((x - cx)**2 / (2 * sigma_x**2) + 
                               (y - cy)**2 / (2 * sigma_y**2)))
            attention += gaussian * weight
        
        # Normalize to 0-255
        if attention.max() > 0:
            attention = (attention / attention.max() * 255).astype(np.uint8)
        else:
            attention = attention.astype(np.uint8)
        
        # Convert to image (heatmap colormap)
        # Simple red-to-yellow gradient
        heatmap = np.zeros((height, width, 3), dtype=np.uint8)
        heatmap[:, :, 0] = 255  # Red channel
        heatmap[:, :, 1] = attention  # Green channel (yellow when combined with red)
        heatmap[:, :, 2] = 0  # Blue channel
        
        # Apply alpha based on attention value
        alpha = (attention / 255.0 * 0.7).astype(np.float32) + 0.1
        
        # Blend with semi-transparent overlay
        pil_attention = Image.fromarray(heatmap)
        alpha_channel = Image.fromarray((alpha * 255).astype(np.uint8))
        pil_attention.putalpha(alpha_channel)
        
        # Save to bytes
        buffer = io.BytesIO()
        pil_attention.save(buffer, format="PNG")
        return buffer.getvalue()


@contextmanager
def capture_attention(
    client: Any,
    model: str = "gpt-4o",
) -> Generator[AttentionCapture, None, None]:
    """
    Context manager for attention capture.
    
    Example:
        with capture_attention(client, model="gpt-4o") as capture:
            # Make VLM call
            response = ...
            
            # Store with attention
            memory = capture.store_with_attention(...)
    """
    capture = AttentionCapture(client, model=model)
    try:
        yield capture
    finally:
        pass
